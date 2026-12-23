"""Tests for the deco tower, without Blender: its own rules and its seed sweep.

    make test-pure T=tests/pure_deco.py

The lot rules every building keeps come from tests/pure_buildings.py, the rule on two
materials in one plane from tests/pure_glass_towers.py. A wide run by hand:

    python3 -m tests.pure_deco 3000     # that many drawn specs, on every core
"""
import json
import multiprocessing
import sys
import time
import unittest
from dataclasses import replace
from unittest import mock

from families.buildings.deco import RHYTHMS, STEP_STOREYS, UPPER_MIN
from families.buildings.deco_crown import CROWN_FLOORS
from families.buildings.plan import plan_building, plan_to_dict
from families.buildings.spec import DEPTH_RANGE, WIDTH_MIN, BuildingSpec
from families.buildings.styles import STYLES
from tests.pure_buildings import (EPS, LEVEL_CASES, _quad_problem, _sweep_problem, drawn_specs,
                                  sweep_specs)
from tests.pure_glass_towers import DOOR_MIN, _depth_inside, _edges, _overlap, _plane_problem

STYLE = "deco_setback"
SWEEP_SEEDS = 200           # at the default spec
DRAWN_SPECS = 220           # over every size and face level the tower accepts
WINDOW_MIN = 0.6            # narrowest and lowest window
STANDING = ("pier", "corner", "finial", "cap", "mast", "bulkhead", "plinth")
MASONRY = ("pier", "corner", "slim", "spandrel", "parapet", "coping", "finial")


def _shared(a, b):
    """The ground two boxes both cover, m2."""
    return (max(0.0, min(a.hi[0], b.hi[0]) - max(a.lo[0], b.lo[0]))
            * max(0.0, min(a.hi[1], b.hi[1]) - max(a.lo[1], b.lo[1])))


def _standing_problem(plan, parts):
    """A tier or a piece of masonry with nothing under it, or None."""
    for below, t in zip(plan.tiers, plan.tiers[1:]):
        if abs(t.lo[2] - below.hi[2]) > EPS:
            return f"the tier at {t.lo[2]} does not start on the roof at {below.hi[2]}"
        if any(_depth_inside(p, below.outline) < -EPS for p in t.outline):
            return f"the tier at {t.lo[2]} overhangs the one under it"
    solids = [*plan.tiers, *(b for tag in (*STANDING, "slim", "parapet", "coping", "portal", "peak")
                             for b in parts.get(tag, ()))]
    at = {}         # height -> what passes it or ends there
    for tag in STANDING:
        for b in parts.get(tag, ()):
            z, area = b.lo[2], _shared(b, b)
            if z < EPS:
                continue
            if z not in at:
                at[z] = [s for s in solids if s.lo[2] < z - EPS and s.hi[2] >= z - EPS]
            under = max((_shared(b, s) for s in at[z]), default=0.0)
            if tag == "pier" and under < 0.3 * area:      # a rib hangs on the pier behind it
                under = max((_shared(b, s) for s in _grown(parts["pier"] + parts["corner"], b)), default=0.0)
            if under < 0.3 * area:
                return f"the {tag} {b.lo} {b.hi} stands on nothing"
    for q in plan.quads:
        if q.tag == "spire" and any(p[2] < plan.tiers[-1].hi[2] - EPS or (
                _depth_inside(p, plan.tiers[-1].outline) < -0.2) for p in q.pts):
            return f"the spire's {q.pts} is off its block"
    return None


def _open_problem(parts):
    """A piece of masonry with no face at its top or, above the ground, at its foot, or None: one
    a little wider than what it meets there would show its hollow inside."""
    for tag in ("pier", "corner", "parapet", "finial"):
        for b in parts.get(tag, ()):
            if tag == "corner" and b.role == "base" and "-z" not in b.faces:
                continue                # the belt course lies on it
            if b.faces and ("+z" not in b.faces or "-z" not in b.faces and b.lo[2] > EPS and tag != "finial"):
                return f"the {tag} {b.lo} {b.hi} is open at an end"
    return None


def _gap_problem(plan, parts):
    """A parapet that stops short of what it should run into, or None."""
    solids = [b for tag in ("pier", "corner", "parapet") for b in parts.get(tag, ())] + list(plan.tiers)
    for b in parts.get("parapet", ()):
        k = 0 if b.hi[0] - b.lo[0] > b.hi[1] - b.lo[1] else 1
        z = b.lo[2] + 0.4
        for end in (b.lo[k] - 0.02, b.hi[k] + 0.02):
            p = [(b.lo[0] + b.hi[0]) / 2, (b.lo[1] + b.hi[1]) / 2, z]
            p[k] = end
            if any(all(s.lo[i] <= p[i] <= s.hi[i] for i in range(3)) for s in solids):
                continue
            if any(t.hi[2] >= b.lo[2] - EPS and _depth_inside(p, t.outline) > 0.0
                   for t in plan.tiers if t.lo[2] < b.lo[2] - EPS):
                return f"the parapet {b.lo} {b.hi} ends in the air at {end:.3f}"
    return None


def _grown(boxes, rib):
    """The boxes a rib is fixed to: as high as it is, a hair wider so that they touch."""
    for b in boxes:
        if b is not rib and b.lo[2] <= rib.lo[2] + EPS and b.hi[2] >= rib.hi[2] - EPS:
            yield replace(b, lo=(b.lo[0] - 0.2, b.lo[1] - 0.2, b.lo[2]), hi=(b.hi[0] + 0.2, b.hi[1] + 0.2, b.hi[2]))


def _crossing_problem(parts):
    """Masonry in front of a pane, or two piers that run into each other, or None."""
    groups = {}
    for b in parts.get("window", ()):
        if b.role in ("glass", "blind"):
            face = b.faces[0]
            axis, front = "xy".index(face[1]), face[0] == "+"
            plane = b.hi[axis] if front else b.lo[axis]
            groups.setdefault((axis, front, round(plane, 4)), {}).setdefault(
                (round(b.lo[1 - axis], 4), round(b.hi[1 - axis], 4)), []).append((b.lo[2], b.hi[2]))
    walls = [b for tag in MASONRY for b in parts.get(tag, ())]
    for (axis, front, plane), columns in groups.items():
        near, far = (plane, plane + 0.6) if front else (plane - 0.6, plane)
        ahead = [b for b in walls if b.lo[axis] < far - 1e-3 and b.hi[axis] > near + 1e-3]
        for (u0, u1), panes in columns.items():
            for b in ahead:
                if b.lo[1 - axis] < u1 - 1e-3 and b.hi[1 - axis] > u0 + 1e-3 and any(
                        b.lo[2] < z1 - 1e-3 and b.hi[2] > z0 + 1e-3 for z0, z1 in panes):
                    return f"the {b.tag} {b.lo} {b.hi} is in front of a window at {u0} to {u1}"
    piers = [(b.lo, b.hi) for tag in ("pier", "corner", "slim") for b in parts.get(tag, ())]
    piers.sort()
    for i, a in enumerate(piers):
        for b in piers[i + 1:]:
            if b[0][0] >= a[1][0] - EPS:
                break
            # a corner reaches 1 cm into the one that stands on it
            if _overlap(a, b) and min(a[1][2], b[1][2]) - max(a[0][2], b[0][2]) > 0.011:
                return f"two piers meet at {a} and {b}"
    return None


def _entrance_problem(plan):
    doors = [o for o in plan.openings if o.kind == "door"]
    if len(doors) != (plan.levels["front"] == "full") or bool(plan.entrance) != bool(doors):
        return f"{len(doors)} doors in a {plan.levels['front']} front"
    for o in doors:
        if o.u1 - o.u0 < DOOR_MIN or abs(o.u0 + o.u1) > 1e-3 or o.z0 or o.z1 < 2.0:
            return f"the doors {o} are too small or off the middle of the front"
        if o.u0 < o.bay_u0 or o.u1 > o.bay_u1:
            return f"the doors {o} are wider than the portal"
        y = -plan.spec.depth / 2
        way = (o.u0, y - 3.0, 0.02), (o.u1, y - o.recess + 0.2, o.z1)
        for b in plan.parts:
            if _overlap(way, (b.lo, b.hi)):
                return f"the {b.tag} {b.lo} {b.hi} is in the way of the doors"
    return None


def _variant_problem(plan, parts):
    """A name in `variants` that is not what the parts show, or None."""
    v, n = plan.variants, plan.spec.floors
    storeys = plan.storeys[-1][0] + plan.storeys[-1][1]
    shaft = [t for t in plan.tiers if t.lo[2] < storeys - EPS]
    blocks = len(plan.tiers) - len(shaft)
    tags = {q.tag for q in plan.quads} | set(parts)
    crown = ("pyramid" if "spire" in tags else "lantern" if "cap" in tags else "parapet" if not blocks
             else "ziggurat" if any(b.tag == "slot" and b.role == "trim" and b.lo[2] < shaft[-1].hi[2] + 3
                                    for b in plan.parts) else "fins")
    if v.crown != crown:
        return f"variants say the crown is {v.crown}, the parts say {crown}"
    if n < CROWN_FLOORS and crown != "parapet":
        return f"a {crown} on {n} floors"
    tower = [t for t in shaft if len(t.outline) > 4]
    if (v.corner == "stepped") != bool(tower):
        return f"variants say the corners are {v.corner}, {len(tower)} tiers have them cut"
    shapes = [t.outline for t in shaft]
    changes = sum(a != b for a, b in zip(shapes, shapes[1:]))
    if v.massing == "slab" and v.setback_count or v.massing != "slab" and not v.setback_count:
        return f"variants say {v.massing} with {v.setback_count} setbacks"
    if changes - v.setback_count not in ((0, 1) if v.corner == "stepped" else (0,)):
        return f"variants say {v.setback_count} setbacks, the tiers change {changes} times"
    full = "full" in plan.levels.values()
    relief = any("relief" == tag for tag in tags)
    if (v.spandrel == "none") == full or relief and v.spandrel in ("none", "plain"):
        return f"variants say the spandrels are {v.spandrel}"
    if (v.pier == "none") != (not full or n == 1):
        return f"variants say the piers are {v.pier}"
    if (v.portal == "none") == bool(plan.entrance):
        return f"variants say the portal is {v.portal}"
    windows = RHYTHMS[v.rhythm][0]
    bays = {(i, f): row for i, f, row in plan.bays}
    for face in ("front", "back", "left", "right"):
        first = [o for o in plan.openings if o.kind == "window" and o.face == face
                 and o.z0 > plan.storeys[-1][0] and n > 1]
        row = bays[len(shaft) - 1, face]
        if plan.levels[face] != "blank" and n > 1 and len(first) != windows * len(row):
            return f"{len(first)} windows in {len(row)} bays of {v.rhythm} on the {face}"
    return None


def deco_problem(plan):
    """The first rule a deco tower's plan breaks, or None."""
    parts = {}
    for b in plan.parts:
        parts.setdefault(b.tag, []).append(b)
    if "" in parts or any(not q.tag for q in plan.quads):
        return "a part has no tag"
    for t in plan.tiers:
        if any(abs(a[0] - b[0]) + abs(a[1] - b[1]) < 0.2 for a, b in _edges(t.outline)):
            return f"the outline {t.outline} has a sliver of a wall"
    for o in plan.openings:
        if min(o.u1 - o.u0, o.z1 - o.z0) < WINDOW_MIN:
            return f"{o} is a slit"
    # the panes and bars of a window stand in planes of their own behind the wall: one storey
    # of them is enough, as the rest are copies
    z = sum(plan.storeys[min(1, len(plan.storeys) - 1)])
    bare = replace(plan, parts=tuple(b for b in plan.parts if b.tag != "window" or b.lo[2] < z))
    return (_sweep_problem(bare) or _quad_problem(bare) or _standing_problem(plan, parts)
            or _open_problem(parts) or _gap_problem(plan, parts) or _crossing_problem(parts) or _entrance_problem(plan)
            or _variant_problem(plan, parts) or _plane_problem(bare))


def check(spec):
    """None, or how the plan or the sidecar of `spec` fails."""
    try:
        plan = plan_building(spec)
        json.dumps(plan_to_dict(plan), allow_nan=False)
        return deco_problem(plan)
    except Exception as e:  # noqa: BLE001 - any raise is a seed to report
        return f"raises {e!r}"


def _forced_towers():
    """(overrides, spec): every massing with every corner, crown and rhythm, the other
    choices and the size going round, and other face levels on some."""
    sizes = ((30.0, 28.0, 22), (WIDTH_MIN, DEPTH_RANGE[0], 9), (24.0, 20.0, 16), (12.0, 18.0, 9),
             (WIDTH_MIN, 40.0, 7), (40.0, DEPTH_RANGE[0], 5), (24.0, 24.0, 1), (15.0, 15.0, 2))
    st = STYLES[STYLE]
    k = 0
    for massing in dict.fromkeys(st.massing):
        for corner in st.corners:
            for crown in st.crowns:
                for rhythm in dict.fromkeys(st.rhythms):
                    w, d, floors = sizes[k % len(sizes)]
                    levels = LEVEL_CASES[k % len(LEVEL_CASES)] if k % 3 == 0 else {}
                    yield ({"massing": (massing,), "corners": (corner,), "crowns": (crown,),
                            "rhythms": (rhythm,), "piers": (st.piers[k % 4],),
                            "spandrels": (st.spandrels[k // 2 % 4],), "portals": (st.portals[k % 3],),
                            "windows": (st.windows[k % 3],)},
                           BuildingSpec(STYLE, w, d, floors, k, **levels))
                    k += 1


class DecoTests(unittest.TestCase):
    def test_every_seed_stands_and_keeps_to_its_walls(self):
        """The sweep: `sweep_specs`, DRAWN_SPECS `drawn_specs`, and every massing with every
        corner, crown and rhythm. Each plans without raising and keeps `deco_problem`'s rules."""
        start = time.time()
        specs = [*sweep_specs(STYLE, SWEEP_SEEDS), *drawn_specs(STYLE, DRAWN_SPECS)]
        for spec in specs:
            self.assertIsNone(check(spec), spec)
        forced_specs = list(_forced_towers())
        for forced, spec in forced_specs:
            with mock.patch.dict(STYLES, {STYLE: replace(STYLES[STYLE], **forced)}):
                self.assertIsNone(check(spec), (spec, forced))
        print(f"sweep: {len(specs) + len(forced_specs)} plans in {time.time() - start:.1f} s",
              file=sys.stderr)

    def test_forced_options_are_built(self):
        """On a lot with room for it, what the seed asks for is what it gets."""
        st = STYLES[STYLE]
        for field, name in (("massing", "massing"), ("corner", "corners"), ("crown", "crowns"),
                            ("rhythm", "rhythms"), ("pier", "piers"), ("spandrel", "spandrels"),
                            ("portal", "portals"), ("window", "windows")):
            for option in dict.fromkeys(getattr(st, name)):
                forced = {"massing": ("setbacks",), "corners": ("square",), "rhythms": ("single",)}
                with mock.patch.dict(STYLES, {STYLE: replace(st, **{**forced, name: (option,)})}):
                    for seed in range(3):
                        v = plan_building(BuildingSpec(STYLE, 34, 34, 26, seed)).variants
                        self.assertEqual(getattr(v, field), option, (field, seed))

    def test_setbacks_come_at_more_than_one_height(self):
        counts = [plan_building(BuildingSpec(STYLE, 32, 28, 24, s)).variants.setback_count for s in range(40)]
        self.assertGreater(sum(c >= 2 for c in counts), 16)
        self.assertGreater(sum(c >= 1 for c in counts), 34)

    def test_piers_rise_past_the_parapet(self):
        """Each main pier of a full face is one unbroken piece from its tier's foot to past
        the parapet's coping, where no tier stands on it."""
        for seed in range(12):
            plan = plan_building(BuildingSpec(STYLE, 24, 28, 16, seed))
            roof = plan.storeys[-1][0] + plan.storeys[-1][1]
            top = [t for t in plan.tiers if t.hi[2] < roof + EPS][-1]
            coping = max(b.hi[2] for b in plan.parts if b.tag == "coping" and b.lo[2] < roof + 1.0)
            piers = [b for b in plan.parts if b.tag in ("pier", "corner") and b.faces
                     and abs(b.lo[2] - top.lo[2]) < EPS]
            self.assertGreater(sum(b.hi[2] > coping for b in piers), 7, seed)

    def test_every_window_keeps_its_opening(self):
        """As many openings in the sidecar as windows built: each has one casing, whose four
        members are the first boxes of its window."""
        plan = plan_building(BuildingSpec(STYLE, 24, 28, 12, 3))
        doc = plan_to_dict(plan)
        openings = [o for o in doc["openings"] if o["kind"] == "window"]
        spots = {(o["face"], o["uc"], o["z0"]) for o in openings}
        self.assertEqual(len(spots), len(openings))
        panes = [b for b in plan.parts if b.tag == "window" and b.role in ("glass", "blind")]
        for o in openings:
            axis = 0 if o["face"] in ("front", "back") else 1
            self.assertTrue(any(o["u0"] < b.lo[axis] and b.hi[axis] < o["u1"]
                                and o["z0"] < b.lo[2] and b.hi[2] < o["z1"] for b in panes), o)
        for b in panes:
            self.assertTrue(any(o["z0"] - EPS < b.lo[2] and b.hi[2] < o["z1"] + EPS for o in doc["openings"]), b)

    def test_steps_leave_a_tower_of_a_believable_width(self):
        for seed in range(60):
            plan = plan_building(BuildingSpec(STYLE, 20, 24, 28, seed))
            roof = plan.storeys[-1][0] + plan.storeys[-1][1]
            for t in plan.tiers[1:]:
                if t.lo[2] < roof - EPS:
                    self.assertGreater(min(t.hi[0] - t.lo[0], t.hi[1] - t.lo[1]), UPPER_MIN - 1.0, seed)
            for a, b in zip(plan.tiers, plan.tiers[1:]):
                self.assertGreater(b.lo[2] - a.lo[2], STEP_STOREYS if b.lo[2] < roof else 0, seed)

    def test_the_rules_catch_what_they_are_for(self):
        """Each rule fails on a plan broken in its own way."""
        plan = plan_building(BuildingSpec(STYLE, 24, 28, 12, 3))
        pier = next(b for b in plan.parts if b.tag == "pier" and b.lo[2] > 5)
        up = replace(pier, lo=(pier.lo[0] + 40, pier.lo[1], 30.0), hi=(pier.hi[0] + 40, pier.hi[1], 32.0))
        pane = next(b for b in plan.parts if b.tag == "window" and b.role == "glass" and "-y" in b.faces)
        wide = replace(pane, role="facade", lo=(pane.lo[0], pane.lo[1] - 0.3, pane.lo[2]), tag="slim")
        door = replace(pier, lo=(-0.2, -14.3, 0.0), hi=(0.2, -13.9, 2.0), tag="portal")
        hollow = replace(pier, faces=("-x", "+x", "-y"))
        for bad, words in ((hollow, "open at an end"), (up, "stands on nothing"), (wide, "in front of a window"),
                           (door, "in the way of the doors")):
            broken = replace(plan, parts=(*plan.parts, bad))
            parts = {}
            for b in broken.parts:
                parts.setdefault(b.tag, []).append(b)
            found = (_standing_problem(broken, parts) or _open_problem(parts) or _crossing_problem(parts)
                     or _entrance_problem(broken))
            self.assertIn(words, found or "", bad)
        self.assertIn("crown", _variant_problem(
            replace(plan, variants=replace(plan.variants, crown="none")), parts))


def wide_run(count, seed):
    """`count` drawn specs, none of them the sweep's, on every core; the ones that fail."""
    specs = list(drawn_specs(STYLE, count, seed))
    with multiprocessing.Pool() as pool:
        return [(s, p) for s, p in zip(specs, pool.imap(check, specs, 8)) if p]


if __name__ == "__main__":
    failed = wide_run(int(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 1)
    for spec, problem in failed:
        print(problem[:300], spec)
    print(f"{len(failed)} of {sys.argv[1]} specs fail")
    sys.exit(bool(failed))
