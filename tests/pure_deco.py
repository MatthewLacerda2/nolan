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
from dataclasses import fields, replace
from unittest import mock

from families.buildings.deco import RHYTHMS, STEP_STOREYS, UPPER_MIN
from families.buildings.deco_crown import CROWN_FLOORS
from families.buildings.deco_wall import PARAPET, RIB_OUT
from families.buildings.face import FACES
from families.buildings.glazing import glaze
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


def _by_tag(plan):
    parts = {}
    for b in plan.parts:
        parts.setdefault(b.tag, []).append(b)
    return parts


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
            if under < (0.999 if tag == "mast" else 0.3) * area:        # a mast is open underneath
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


def _normal(b):
    """The axis a box laid on a wall faces along: the one it shows a single end of. Or None."""
    return next((i for i in (0, 1) if ("-" + "xy"[i] in b.faces) != ("+" + "xy"[i] in b.faces)), None)


def _out(b):
    return b.hi[_normal(b)] - b.lo[_normal(b)]


def _within(boxes, o):
    """(role, u0, u1, z0, z1) of the boxes in an opening, by its face."""
    axis = 0 if o.face in ("front", "back") else 1
    out = {"front": "-y", "back": "+y", "left": "-x", "right": "+x"}[o.face]
    back = {"-": "+", "+": "-"}[out[0]] + out[1]
    return {(b.role, *(round(x, 4) for x in (b.lo[axis], b.hi[axis], b.lo[2], b.hi[2]))) for b in boxes
            if out in b.faces and back not in b.faces and b.lo[axis] > o.u0 - EPS and b.hi[axis] < o.u1 + EPS
            and b.lo[2] > o.z0 - EPS and b.hi[2] < o.z1 + EPS}


def _shown(plan, parts):
    """What the parts, tiers and openings show of each field of `Variants` a deco tower has."""
    v, n, w, d = plan.variants, plan.spec.floors, plan.spec.width, plan.spec.depth
    roof = plan.storeys[-1][0] + plan.storeys[-1][1]
    shaft = [t for t in plan.tiers if t.lo[2] < roof - EPS]
    blocks = len(plan.tiers) - len(shaft)
    tags = {q.tag for q in plan.quads} | set(parts)
    full = "full" in plan.levels.values()
    windows, shops, doors = ([o for o in plan.openings if o.kind == kind]
                             for kind in ("window", "shopfront", "door"))
    rows = {(i, face): row for i, face, row in plan.bays}
    seen = {"ground_height": plan.storeys[0][1], "storey_height": plan.storeys[1][1] if n > 1 else 0.0,
            "bay_width": min(b - a for face in FACES for a, b in rows[0, face]),
            "ground_shops": bool(shops)}

    # the massing: where the tiers' plans change, not counting the foot of stepped corners
    top = shaft[-1].outline
    steps = [t for s, t in zip(shaft, shaft[1:]) if s.outline != t.outline]
    whole = [(t.lo[:2], t.hi[:2]) for t in shaft]
    shoulders = len(top) > 4 and len(steps) > 0 and v.massing == "shoulders" and len(set(whole)) == 1
    if len(top) > 4 and not shoulders:
        steps = [t for t in steps if t is not shaft[1]]
    seen["setback_count"] = len(steps)
    base = sum(z < shaft[0].hi[2] - EPS for z, _ in plan.storeys)
    # a shaft rises from a low block: one whose first step is higher up is a tower with a setback
    low = max(round((0.27 + v.setback_shift) * n), base + STEP_STOREYS)
    high = steps and v.massing == "shaft" and abs(plan.storeys[min(low, n - 1)][0] - steps[0].lo[2]) > EPS
    seen["massing"] = ("slab" if not steps else "shoulders" if shoulders else "setbacks" if high
                       else v.massing if v.massing in ("setbacks", "shaft") else "setbacks or shaft")
    ys = [(t.lo[1], t.hi[1]) for t in shaft]
    seen["rear_flat"] = ys[-1][0] > ys[0][0] + EPS and ys[-1][1] > ys[0][1] - EPS
    shares = (0.27, 0.8) if v.massing == "shaft" else [share for share, _ in STYLES[STYLE].setbacks]
    heights = [max(round((share + v.setback_shift) * n), base + STEP_STOREYS) for share in shares]
    fits = all(any(abs(plan.storeys[at][0] - t.lo[2]) < EPS for at in heights if at < n) for t in steps)
    seen["setback_shift"] = v.setback_shift if steps and fits else 0.0
    seen["corner"] = "stepped" if len(top) > 4 else "square"
    k = 0 if w <= d else 1
    ends = [min(p[k] for p in top), max(p[k] for p in top)]
    cuts = [min(abs(p[k] - end) for p in top if abs(p[1 - k] - side) < EPS)
            for end in ends for side in (min(p[1 - k] for p in top), max(p[1 - k] for p in top))]
    seen["corner_size"] = max(cuts) / min(w, d)

    # the top
    seen["crown"] = ("pyramid" if "spire" in tags else "lantern" if "cap" in tags else "parapet" if not blocks
                     else "ziggurat" if any(b.tag == "slot" and b.role == "trim" and b.lo[2] < roof + 3
                                            for b in plan.parts) else "fins")
    mast, bulkhead = parts.get("mast", ()), parts.get("bulkhead", ())
    if mast:
        seen["mast"] = (max(b.hi[2] for b in mast) - min(b.lo[2] for b in mast)) / roof
    seen["bulkhead"] = bool(bulkhead)
    if bulkhead:
        middles = [(b.lo[i] + b.hi[i]) / 2 - (row[0][0] + row[-1][1]) / 2 for b in bulkhead
                   for i, row in enumerate((rows[len(shaft) - 1, "front"], rows[len(shaft) - 1, "left"]))]
        seen["bulkhead_pos"] = (0.5, 0.5) if max(map(abs, middles)) < 0.01 else "off the middle"
    seen["raised_parapet"] = any(b.lo[2] <= roof + EPS and b.hi[2] > roof + PARAPET + EPS
                                 for b in parts.get("parapet", ()))

    # windows
    if windows:
        z, h = plan.storeys[-1]
        high = [o for o in windows if o.z0 > z]
        a_bay = {sum(o.face == face for o in high) / len(rows[len(shaft) - 1, face]) for face in FACES
                 if plan.levels[face] != "blank" and (n > 1 or plan.levels[face] == "plain")}
        seen["rhythm"] = next((name for name, r in RHYTHMS.items() if {r[0]} == a_bay), f"{a_bay} a bay")
        seen["window_width"] = min(o.u1 - o.u0 for o in windows)
        seen["sill"] = min(o.z0 for o in high) - z
        seen["head"] = z + h - max(o.z1 for o in high)
        framed = [o for o in windows if plan.levels[o.face] == "full"]
        if framed:
            o, half = framed[0], (w / 2, d / 2)
            want = _within(glaze((-half[0], -half[1], 0.0), (*half, roof), o, v.window), o)
            drawn = _within(parts["window"], o)
            seen["window"] = v.window if drawn == want and v.window in STYLES[STYLE].windows else "another"
    if shops:
        # a shop window has one piece of transom to each pane
        low = [b for b in parts["window"] if b.hi[2] < shops[0].z1 + EPS]
        seen["shopfront_panes"] = min(sum(role == "frame" and z0 > o.z0 + 0.5 and z1 < o.z1 - 0.1
                                          for role, _, _, z0, z1 in _within(low, o)) for o in shops)

    # stone and metal
    ribs = sorted((_normal(b), round(b.lo[_normal(b)], 4), b.lo[2], b.lo[1 - _normal(b)], b.hi[1 - _normal(b)])
                  for b in parts.get("pier", ()) if _normal(b) is not None and abs(_out(b) - RIB_OUT) < EPS)
    close = any(a[:3] == b[:3] and b[3] - a[4] < a[4] - a[3] for a, b in zip(ribs, ribs[1:]))
    seen["pier"] = ("prow" if any(q.tag == "pier" for q in plan.quads) else "fluted" if close
                    else "ribbed" if ribs else "flat" if full or blocks else "none")
    relief = {round(_out(b), 3) for b in parts.get("relief", ())}
    seen["spandrel"] = ("chevron" if any(q.tag == "relief" for q in plan.quads) else "panel" if len(relief) > 1
                        else "ribbed" if relief else "plain" if full else "none")
    if doors:
        jambs = sum(b.lo[2] == 0.0 for b in parts["portal"])
        flutes = sum(b.lo[2] == 0.5 for b in parts["portal"])
        seen["portal"] = "stepped" if jambs == 6 else "fluted" if flutes else "corbelled"
        pulls = [q for q in plan.quads if q.tag == "door" and {round(p[2], 2) for p in q.pts} == {0.85, 1.55}
                 and max(p[0] for p in q.pts) - min(p[0] for p in q.pts) > 0.03]
        seen["door"] = "double" if len(pulls) > 1 else "single"
        seen["lobby_doors"] = "swing" if pulls else "revolving"
    return seen


def _nothing(value):
    """What a field reads where the tower has no such part."""
    return tuple(map(_nothing, value)) if isinstance(value, tuple) else (
        "none" if isinstance(value, str) else type(value)(0))


def _variant_problem(plan, parts):
    """A field of `variants` that is not what was built, or None. A field no part here shows
    must be empty: a new one that a deco tower has is added to `_shown`."""
    if plan.variants.crown != "parapet" and plan.spec.floors < CROWN_FLOORS:
        return f"a {plan.variants.crown} on {plan.spec.floors} floors"
    seen = _shown(plan, parts)
    for f in fields(plan.variants):
        said = getattr(plan.variants, f.name)
        built = seen.get(f.name, _nothing(said))
        near = isinstance(said, float) and isinstance(built, (int, float)) and abs(said - built) < 1.1e-3
        if said != built and not near:
            return f"variants say {f.name} is {said}, the parts say {built}"
    return None


def deco_problem(plan):
    """The first rule a deco tower's plan breaks, or None."""
    parts = _by_tag(plan)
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
            or _open_problem(parts) or _gap_problem(plan, parts) or _crossing_problem(parts)
            or _entrance_problem(plan) or _variant_problem(plan, parts) or _plane_problem(bare))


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

    def test_a_shaft_without_its_low_block_is_a_setback(self):
        """A lot where only the high step of a shaft fits, and the rule on a plan that hides it."""
        st = STYLES[STYLE]
        with mock.patch.dict(STYLES, {STYLE: replace(st, massing=("shaft",))}):
            plans = [plan_building(BuildingSpec(STYLE, 9.46, 14.39, 29, seed)) for seed in range(24)]
        plan = next(p for p in plans if p.variants.massing == "setbacks")
        self.assertIsNone(deco_problem(plan))
        self.assertEqual(plan.variants.setback_count, 1)
        said = replace(plan.variants, massing="shaft", setback_shift=round(plan.variants.setback_shift + 0.02, 3))
        self.assertIn("massing", _variant_problem(replace(plan, variants=said), _by_tag(plan)) or "")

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
            parts = _by_tag(broken)
            found = (_standing_problem(broken, parts) or _open_problem(parts) or _crossing_problem(parts)
                     or _entrance_problem(broken))
            self.assertIn(words, found or "", bad)
        parts = _by_tag(plan)
        for f in fields(plan.variants):
            said = getattr(plan.variants, f.name)
            wrong = "wrong" if isinstance(said, str) else not said if isinstance(said, bool) else (
                (7, 7) if isinstance(said, tuple) else said + 3)
            self.assertIsNotNone(_variant_problem(
                replace(plan, variants=replace(plan.variants, **{f.name: wrong})), parts), f.name)

    def test_a_mast_fits_what_it_stands_on(self):
        """A narrow lantern: its cap is under 0.7 m wide."""
        plan = plan_building(BuildingSpec(STYLE, 24, 28, 16, 0))
        self.assertIn("mast", _by_tag(plan))
        self.assertIsNone(_standing_problem(plan, _by_tag(plan)))
        wide = tuple(replace(b, lo=(b.lo[0] - 0.2, *b.lo[1:]), hi=(b.hi[0] + 0.2, *b.hi[1:]))
                     if b.tag == "mast" else b for b in plan.parts)
        broken = replace(plan, parts=wide)
        self.assertIn("the mast", _standing_problem(broken, _by_tag(broken)) or "")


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
