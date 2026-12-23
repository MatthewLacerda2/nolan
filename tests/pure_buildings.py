"""Tests for the buildings family (City Gen), without Blender: its plans, sidecar and seed
sweep. Run with the system's Python:

    make test-pure T=tests/pure_buildings.py

What needs a built mesh is in tests/test_buildings.py.
"""
import argparse
import json
import sys
import time
import unittest
from dataclasses import replace
from unittest import mock

from families import buildings
from families.buildings.fire_escape import BRACE_DROP, ESC_LADDER_STOP, ESC_RAIL, ESC_SLAB
from families.buildings.glazing import AC_OUT, glaze
from families.buildings.outline import cut_corners, inset, points, rectangle, ring
from families.buildings.plan import FACES, pick_variants, plan_building, plan_to_dict
from families.buildings.spec import DEPTH_RANGE, FLOORS_MIN, WIDTH_MIN, BuildingSpec
from families.buildings.styles import STYLES
from families.buildings.tower import CURTAINS, KERB


class PlanTests(unittest.TestCase):
    def test_every_archetype_plans(self):
        for name in STYLES:
            plan = plan_building(BuildingSpec(archetype=name, floors=5))
            self.assertTrue(plan.tiers, name)
            self.assertTrue(plan.openings, name)
            for t in plan.tiers:
                for lo, hi in zip(t.lo, t.hi):
                    self.assertLess(lo, hi, name)

    def test_plan_is_deterministic(self):
        spec = BuildingSpec(archetype="deco_setback", floors=9, seed=7)
        self.assertEqual(plan_building(spec), plan_building(spec))

    def test_seed_changes_palette_only_within_style(self):
        colours = {plan_building(BuildingSpec(seed=s)).colors["facade"] for s in range(12)}
        self.assertGreaterEqual(len(colours), 2)
        self.assertLessEqual(len(colours), len(STYLES["brownstone"].facade_colors))

    def test_seed_changes_geometry(self):
        for name in STYLES:
            plans = [plan_building(BuildingSpec(archetype=name, floors=5, seed=s)) for s in range(20)]
            shapes = {repr((p.parts, p.quads)) for p in plans}
            self.assertEqual(len(shapes), 20, name)

    def test_shopfronts_only_on_front(self):
        plan = plan_building(BuildingSpec(archetype="storefront", width=14))
        shops = [o for o in plan.openings if o.kind in ("shopfront", "shopdoor")]
        self.assertEqual({o.kind for o in shops}, {"shopfront", "shopdoor"})
        self.assertEqual({o.face for o in shops}, {"front"})

    def test_deco_steps_back(self):
        plan = plan_building(BuildingSpec(archetype="deco_setback", width=12, depth=20, floors=10))
        widths = [t.hi[0] - t.lo[0] for t in plan.tiers]
        self.assertGreater(widths[0], widths[-1])
        self.assertGreaterEqual(len(plan.tiers), 3)

    def test_seed_changes_massing(self):
        """Tower styles vary in silhouette; row styles vary in trim and storey layout
        (real row houses came in runs, so their silhouette stays flat)."""
        for name, wanted in (("deco_setback", 4), ("glass_tower", 5)):
            shapes = set()
            for s in range(24):
                p = plan_building(BuildingSpec(archetype=name, width=24, depth=24, floors=24,
                                               seed=s))
                v = p.variants
                shapes.add((len(p.tiers), v.massing, v.crown, v.cornice, v.rear_flat, v.curtain))
            self.assertGreaterEqual(len(shapes), wanted, name)
        for name, wanted in (("brownstone", 6), ("tenement", 8), ("storefront", 8)):
            shapes = set()
            for s in range(16):
                p = plan_building(BuildingSpec(archetype=name, width=12, depth=18, floors=5, seed=s))
                v = p.variants
                shapes.add((v.lintel, v.cornice, v.courses, v.window, v.attic, v.ground_shops,
                            tuple(round(h, 2) for _, h in p.storeys)))
            self.assertGreaterEqual(len(shapes), wanted, name)

    def test_seed_streams_differ_per_archetype(self):
        """The same seed must not make the same choices in every archetype."""
        def ratios(name):
            st = STYLES[name]
            return [round(pick_variants(st, BuildingSpec(archetype=name, seed=s)).bay_width
                          / st.bay_width, 4) for s in range(10)]
        self.assertNotEqual(ratios("tenement"), ratios("storefront"))

    def test_brownstone_has_stoop_and_side_door(self):
        for seed in range(6):
            plan = plan_building(BuildingSpec(archetype="brownstone", width=6.5, seed=seed))
            door = next(o for o in plan.openings if o.kind == "door")
            self.assertAlmostEqual(door.z0, STYLES["brownstone"].base_height)
            self.assertGreater(abs(door.uc), 1.0)   # not the centre bay

    def test_tall_buildings_get_a_lobby(self):
        plan = plan_building(BuildingSpec(archetype="deco_setback", width=16, floors=12))
        self.assertEqual(plan.entrance, "lobby")
        door = next(o for o in plan.openings if o.kind == "door")
        self.assertGreater(door.u1 - door.u0, 2.5)

    def test_invalid_specs_rejected(self):
        with self.assertRaises(ValueError):
            BuildingSpec(archetype="castle")
        with self.assertRaises(ValueError):
            BuildingSpec(width=1.0)
        with self.assertRaises(ValueError):
            BuildingSpec(floors=0)
        with self.assertRaises(ValueError):
            BuildingSpec(archetype="brownstone", floors=31)     # per-style limit
        BuildingSpec(archetype="glass_tower", width=80, depth=60, floors=60)
        with self.assertRaises(ValueError):
            BuildingSpec(front="open")

    def test_door_on_ground_front(self):
        for name in STYLES:
            plan = plan_building(BuildingSpec(archetype=name, floors=3))
            doors = [o for o in plan.openings if o.kind == "door"]
            self.assertEqual(len(doors), 1, name)
            self.assertEqual(doors[0].face, "front", name)

    def test_every_archetype_declares_its_triangle_counts(self):
        """A suggestion below a ceiling, and the CLI reads the chosen archetype's."""
        parser = argparse.ArgumentParser()
        buildings.add_arguments(parser)
        for name, style in STYLES.items():
            self.assertLess(0, style.triangle_suggestion, name)
            self.assertLess(style.triangle_suggestion, style.triangle_ceiling, name)
            self.assertEqual(buildings.triangle_targets(parser.parse_args(["--archetype", name])),
                             (style.triangle_suggestion, style.triangle_ceiling), name)

    def test_plan_sidecar(self):
        plan = plan_building(BuildingSpec(archetype="storefront", floors=4, seed=3))
        doc = json.loads(json.dumps(plan_to_dict(plan)))
        self.assertEqual(doc["version"], 2)
        self.assertEqual(doc["levels"], {"front": "full", "back": "plain", "left": "blank",
                                         "right": "blank"})
        self.assertEqual(doc["allowance"], STYLES["storefront"].allowance)
        self.assertTrue(doc["bays"])
        self.assertEqual(len(doc["openings"]), len(plan.openings))
        self.assertEqual(len(doc["storeys"]), 4)
        self.assertIn(doc["variants"]["window"], STYLES["storefront"].windows)


def _extents(plan):
    """Every box and quad of a plan as (role, lo, hi); tier solids have role "tier"."""
    out = [("tier", t.lo, t.hi) for t in plan.tiers]
    out += [(b.role, b.lo, b.hi) for b in plan.parts]
    for q in plan.quads:
        out.append((q.role, tuple(min(p[i] for p in q.pts) for i in range(3)),
                    tuple(max(p[i] for p in q.pts) for i in range(3))))
    return out


def _role_bounds(extents):
    """[(role, lo, hi)] of `_extents` with one box round everything of a role: what reaches
    furthest is the same, and a sweep has far fewer of them to look at."""
    groups = {}
    for role, lo, hi in extents:
        groups.setdefault(role, []).append((lo, hi))
    return [(role, tuple(map(min, zip(*(lo for lo, _ in g)))), tuple(map(max, zip(*(hi for _, hi in g)))))
            for role, g in groups.items()]


def _projection(lo, hi, face, spec):
    """How far a box reaches past the plane of a face (negative = inside it)."""
    w2, d2 = spec.width / 2, spec.depth / 2
    return {"front": -d2 - lo[1], "back": hi[1] - d2, "left": -w2 - lo[0], "right": hi[0] - w2}[face]


LEVEL_CASES = (
    {},                                                    # style defaults
    {"front": "full", "left": "full", "back": "plain", "right": "blank"},   # corner building
    {"front": "plain", "back": "blank", "left": "blank", "right": "blank"},
    {"front": "full", "back": "full", "left": "full", "right": "full"},
)

SWEEP_SEEDS = 2000          # per style at the default spec, in the sweep
OVERRIDE_SEEDS = 12         # per style and forced option, in the sweep
FORCED_SEEDS = 4            # per forced glazing pattern, escape and size, in the sweep
_U = {"front": 0, "back": 0, "left": 1, "right": 1}
EPS = 1e-6


def _sweep_problem(plan):
    """The first way `plan` breaks the lot's rules, or None: something below z = 0, a
    tier outside the lot, the wrong storey count, a box past a face that is not full or
    past a full face's allowance, or an opening that is not inside the wall of a tier."""
    spec = plan.spec
    w2, d2 = spec.width / 2, spec.depth / 2
    if len(plan.storeys) != spec.floors:
        return f"{len(plan.storeys)} storeys for {spec.floors} floors"
    for t in plan.tiers:
        if not (-w2 - EPS <= t.lo[0] < t.hi[0] <= w2 + EPS
                and -d2 - EPS <= t.lo[1] < t.hi[1] <= d2 + EPS and 0 <= t.lo[2] < t.hi[2]):
            return f"tier {t.lo} {t.hi} is not inside the {spec.width} x {spec.depth} lot"
    extents = _extents(plan)
    for role, lo, hi in _role_bounds(extents):
        if lo[2] < -EPS:
            return f"{role} {lo} {hi} reaches below the ground"
        for face, level in plan.levels.items():
            reach = _projection(lo, hi, face, spec)
            limit = plan.allowance if level == "full" or (role == "metal" and level == "plain") else 0.0
            if reach > limit + EPS:
                return f"{role} {lo} {hi} reaches {reach:.3f} m past the {level} {face} face"
    for o in plan.openings:
        ua = _U[o.face]
        if not any(t.lo[ua] - EPS <= o.u0 < o.u1 <= t.hi[ua] + EPS
                   and t.lo[2] - EPS <= o.z0 < o.z1 <= t.hi[2] + EPS for t in plan.tiers):
            return f"{o} is not inside the wall of any tier"
    return _escape_problem(plan, extents) or _glazing_problem(plan) or _tower_problem(plan)


def _escape_problem(plan, extents):
    """A side of the building whose metal is not within its escape's bays and heights, or None."""
    for face, side in (("front", -1), ("back", 1)):
        metal = [x for x in extents if x[0] == "metal" and x[1][1] * side + x[2][1] * side > 0]
        escape = next((e for e in plan.escapes if e.face == face), None)
        if bool(metal) != bool(escape):
            return f"{len(metal)} metal parts on the {face} for the escape {escape}"
        if metal:
            _, lo, hi = _role_bounds(metal)[0]
            foot = escape.platforms[0] - BRACE_DROP
            foot = min(foot, ESC_LADDER_STOP) if escape.ladder else foot
            if (lo[0] < escape.u0 - 1e-3 or hi[0] > escape.u1 + 1e-3 or lo[2] < foot - 1e-3
                    or hi[2] > escape.platforms[-1] + ESC_RAIL + 1e-3):
                return f"metal {lo} {hi} leaves the {escape}"
            problem = _bracket_problem(plan, escape, side)
            if problem:
                return problem
    return None


def _bracket_problem(plan, escape, side):
    """A bracket under a hatch or through a flight, or None. A bracket carries the floor,
    so every row of slats runs unbroken over its bearer; and no sloping bar (a stair's
    string or handrail) passes it between the brace's foot and the floor."""
    iron = [q.pts for q in plan.quads if q.pts[0][1] * side > 0]
    level = [p for p in iron if len({c[2] for c in p}) == 1]
    sloping = [p for p in iron if p[0][1] == p[1][1] and p[0][2] != p[1][2]]
    wall = plan.spec.depth / 2
    bearers = [b for b in plan.parts if b.role == "metal" and b.lo[1] * side > 0
               and b.hi[2] - b.lo[2] < 0.031 and b.hi[1] - b.lo[1] > 0.8 * escape.depth
               and min(abs(b.lo[1]), abs(b.hi[1])) < wall + EPS and b.lo[2] < escape.platforms[-1]
               and any(abs(b.hi[2] + ESC_SLAB - z) < 1e-3 for z in escape.platforms)]
    if len(bearers) < 2 * len(escape.platforms):
        return f"{len(bearers)} brackets under the {len(escape.platforms)} platforms of {escape}"
    for z in escape.platforms:
        rows = {}
        for p in level:
            if abs(p[0][2] - (z - 0.01)) < 1e-3:
                us = [c[0] for c in p]
                rows.setdefault(round(p[0][1], 4), []).append((min(us), max(us)))
        for b in (b for b in bearers if abs(b.hi[2] + ESC_SLAB - z) < 1e-3):
            for strips in rows.values():
                if not any(s0 <= b.lo[0] and b.hi[0] <= s1 for s0, s1 in strips):
                    return f"the bracket {b} is under a hatch"
            for a, c, d, e in sloping:
                for u in (b.lo[0], b.hi[0]):
                    if min(a[0], e[0]) <= u <= c[0] or c[0] <= u <= max(a[0], e[0]):
                        low, high = (p[2] + (q[2] - p[2]) * (u - p[0]) / (q[0] - p[0])
                                     for p, q in ((a, c), (e, d)))
                        if low < z and high > z - BRACE_DROP:
                            return f"a stair passes through the bracket {b}"
    return None


def _glazing_problem(plan):
    """The first modelled window with a part outside its hole, panes that overlap or leave
    under half of it glazed, or an air conditioner under a fire escape, or None."""
    st = STYLES[plan.spec.archetype]
    if not st.glazing:
        return None
    w2, d2 = plan.spec.width / 2, plan.spec.depth / 2
    lo, hi = (-w2, -d2, 0.0), (w2, d2, 1.0)
    seen = set()
    for o in plan.openings:
        if o.kind != "window" or plan.levels[o.face] != "full":
            if o.blind or o.air_conditioner:
                return f"{o} has a blind or an air conditioner without modelled glazing"
            continue
        if o.air_conditioner and any(e.face == o.face and e.u0 < o.u1 and o.u0 < e.u1
                                     for e in plan.escapes):
            return f"{o} has an air conditioner inside a fire escape"
        # windows of one size and dressing are the same boxes moved along the wall
        shape = (o.face, round(o.u1 - o.u0, 6), round(o.z1 - o.z0, 6), o.blind, o.air_conditioner)
        if shape in seen:
            continue
        seen.add(shape)
        ua, panes = _U[o.face], []
        for b in glaze(lo, hi, o, plan.variants.window):
            if not (o.u0 - EPS <= b.lo[ua] < b.hi[ua] <= o.u1 + EPS
                    and o.z0 - EPS <= b.lo[2] < b.hi[2] <= o.z1 + EPS):
                return f"{b} is outside its window {o}"
            reach = _projection(b.lo, b.hi, o.face, plan.spec)
            if reach > (AC_OUT if b.role == "ac" else 0.0) + EPS:
                return f"{b} stands {reach:.3f} m out of its window {o}"
            if b.hi[1 - ua] - b.lo[1 - ua] <= 0 or reach - (b.hi[1 - ua] - b.lo[1 - ua]) < -o.recess:
                return f"{b} has no depth or reaches past the back of {o}"
            if b.role in ("glass", "blind"):
                panes.append((b.lo[ua], b.hi[ua], b.lo[2], b.hi[2]))
        for i, p in enumerate(panes):
            for q in panes[:i]:
                if (min(p[1], q[1]) - max(p[0], q[0]) > EPS
                        and min(p[3], q[3]) - max(p[2], q[2]) > EPS):
                    return f"two panes overlap in {o}"
        glazed = sum((b - a) * (d - c) for a, b, c, d in panes)
        if glazed < (0.35 if o.air_conditioner else 0.5) * (o.u1 - o.u0) * (o.z1 - o.z0):
            return f"only {glazed:.2f} m2 of {o} is glazed"
    return None


def _edges(outline):
    return list(zip(outline, outline[1:] + outline[:1]))


def _depth_inside(p, outline):
    """Metres from `p` to the nearest edge of an outline, negative outside it."""
    inside, nearest = False, 1e9
    for (ax, ay), (bx, by) in _edges(outline):
        dx, dy = bx - ax, by - ay
        t = min(1.0, max(0.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / (dx * dx + dy * dy)))
        nearest = min(nearest, ((ax + t * dx - p[0]) ** 2 + (ay + t * dy - p[1]) ** 2) ** 0.5)
        if (ay > p[1]) != (by > p[1]) and p[0] < ax + (p[1] - ay) / dy * dx:
            inside = not inside
    return nearest if inside else -nearest


def _area(outline):
    return sum(a[0] * b[1] - a[1] * b[0] for a, b in _edges(outline)) / 2


def _overlap(a, b):
    return all(a[0][k] < b[1][k] - EPS and b[0][k] < a[1][k] - EPS for k in range(3))


def _bound(boxes):
    return tuple(map(min, zip(*(lo for lo, _ in boxes)))), tuple(map(max, zip(*(hi for _, hi in boxes))))


WALL_REACH = 0.8        # a corner fin's mitred edge is this far from the wall at most


def _tower_problem(plan):
    """The first way a glass tower's parts come apart, or None: a tier that does not stand
    on the one below, a column that misses the ground or the slab or is in the way of the
    entrance, a line of the grid off its wall or past its tier, a parapet or a piece of
    plant that stands on no roof, or plant that overlaps."""
    if not STYLES[plan.spec.archetype].curtain:
        return None
    lobby, slab = plan.tiers[:2]
    n = plan.spec.floors
    if not all(2 <= m <= n - 3 for m in plan.mechanical) or bool(plan.mechanical) != (n >= 20):
        return f"mechanical floors {plan.mechanical} in {n} storeys"
    below, shaft = slab, [slab]
    plant_floors = {round(plan.storeys[m][0], 6) for m in plan.mechanical}
    for t in plan.tiers:
        if t is not lobby and _area(t.outline) <= 0 or any(
                abs(a[0] - b[0]) + abs(a[1] - b[1]) < 0.2 for a, b in _edges(t.outline)):
            return f"the outline {t.outline} is turned inside out or has a sliver of a wall"
    for t in plan.tiers[2:]:
        if all(abs(t.lo[2] - s.hi[2]) > EPS for s in shaft[-2:]):
            return f"the tier at {t.lo[2]} stands on nothing"
        if any(_depth_inside(p, below.outline) < -EPS for p in t.outline):
            return f"the tier at {t.lo[2]} overhangs the one under it"
        shaft.append(t)
        if round(t.lo[2], 6) not in plant_floors:       # plant floors are set in from the shaft
            below = t
    parts = {}
    for b in plan.parts:
        parts.setdefault(b.tag, []).append((b.lo, b.hi))
    for q in plan.quads:
        parts.setdefault(q.tag, []).append((tuple(map(min, zip(*q.pts))), tuple(map(max, zip(*q.pts)))))
    if "" in parts:
        return f"{len(parts[''])} parts have no tag"

    soffit = lobby.hi[2]
    columns = parts.get("column", [])
    if columns:
        for lo, hi in columns:
            shoe = lo[2] == 0 and hi[2] < 0.5
            if not (shoe or hi[2] == soffit) or lo[2] > 0.5:
                return f"the column {lo} {hi} does not reach from the ground to {soffit}"
            if any(_depth_inside(p, slab.outline) < -EPS for p in (lo[:2], hi[:2])):
                return f"the column {lo} {hi} is not under the slab"
    if any(level == "full" for level in plan.levels.values()) != bool(columns):
        return f"{len(columns)} columns for the levels {plan.levels}"
    if bool(plan.entrance) != (plan.levels["front"] == "full"):
        return "a full front without an entrance"
    if plan.entrance:
        canopy, doors = _bound(parts["canopy"]), _bound(parts["door"])
        if doors[1][2] > canopy[0][2] or canopy[1][2] > soffit:
            return f"the canopy {canopy} is not between the doors {doors} and the slab"
        for c in columns:
            if _overlap(c, canopy) or _overlap(c, doors):
                return f"the column {c} is in the entrance"
        o = plan.openings[0]
        if o.u0 < canopy[0][0] - EPS or o.u1 > canopy[1][0] + EPS:
            return f"the doors {o} are wider than the canopy {canopy}"
    for lo, hi in parts.get("hall", []):
        if lo[2] < -EPS or hi[2] > soffit + EPS:
            return f"{lo} {hi} leaves the lobby's height"

    roof = plan.storeys[-1][0] + plan.storeys[-1][1]
    seen = {}
    for q in plan.quads:
        if q.tag not in ("mullion", "fin", "line", "pane", "louvre"):
            continue
        z0, z1 = min(p[2] for p in q.pts), max(p[2] for p in q.pts)
        if z0 >= roof - EPS and q.tag != "louvre":
            continue             # up a parapet, a screen or a wedge's side
        # a mullion's top cap lies on the plane between two tiers: either may be its own
        own = [i for i, t in enumerate(shaft) if t.lo[2] - EPS <= z0
               and (z1 <= t.hi[2] + EPS or abs(t.hi[2] - roof) < EPS)]
        off = 1e9
        for i in own:
            for p in q.pts:
                key = (i, round(p[0], 4), round(p[1], 4))
                if key not in seen:
                    seen[key] = _depth_inside(p, shaft[i].outline)
            depths = [seen[i, round(p[0], 4), round(p[1], 4)] for p in q.pts]
            off = min(off, max(max(depths), -min(depths) - WALL_REACH))
        if off > 1e-4:
            return f"a {q.tag} {q.pts} is off the wall of every tier it could be on"
    tops = {round(t.hi[2], 5) for t in plan.tiers}
    for lo, hi in parts.get("kerb", []):
        if round(lo[2], 5) not in tops and round(lo[2] - KERB, 5) not in tops:
            return f"the kerb {lo} {hi} stands on no roof"
    if any(lo[2] < roof - EPS for tag in ("parapet", "crown") for lo, _ in parts.get(tag, [])):
        return "a parapet or a crown starts below the roof"
    return _plant_problem(plan, parts, shaft[-1])


def _plant_problem(plan, parts, top):
    """Cooling units and the mast stand on the highest roof, inside it and clear of each other."""
    units = [(b.lo, b.hi) for b in plan.parts if b.tag == "plant" and b.role == "ac"]
    pieces = parts.get("plant", []) + parts.get("mast", [])
    if not pieces:
        return None
    if top.slope or abs(_bound(pieces)[0][2] - top.hi[2]) > EPS:
        return f"the plant stands at {_bound(pieces)[0][2]}, the roof is at {top.hi[2]}"
    if any(_depth_inside(p[:2], top.outline) < 0.3 for piece in pieces for p in piece):
        return "plant hangs over the edge of its roof"
    solids = units + ([_bound(parts["mast"])] if "mast" in parts else [])
    for i, a in enumerate(solids):
        if any(_overlap(a, b) for b in solids[:i]):
            return f"plant overlaps at {a}"
    return None


def _forced_towers():
    """(overrides, spec) of glass towers: every massing with every corner and every top, the
    facade, the columns and the size going round, and party walls on some."""
    sizes = ((30.0, 28.0, 34), (WIDTH_MIN, DEPTH_RANGE[0], 9), (90.0, DEPTH_RANGE[1], 60),
             (18.0, 40.0, 20), (WIDTH_MIN, DEPTH_RANGE[1], 23), (90.0, DEPTH_RANGE[0], 5),
             (24.0, 24.0, 1))
    st = STYLES["glass_tower"]
    k = 0
    for massing in dict.fromkeys(st.massing):
        for corner in dict.fromkeys(st.corners):
            for crown in st.crowns:
                for curtain in st.curtains:
                    w, d, floors = sizes[k % len(sizes)]
                    levels = LEVEL_CASES[k % len(LEVEL_CASES)] if k % 3 == 0 else {}
                    yield ({"massing": (massing,), "corners": (corner,), "crowns": (crown,),
                            "curtains": (curtain,), "grounds": (st.grounds[k // 2 % 2],)},
                           BuildingSpec("glass_tower", w, d, floors, k, **levels))
                    k += 1


def _forced_styles():
    """(style name, style) with each glazing pattern forced on, with and without an escape
    on both faces, every window blinded and an air conditioner wherever one fits."""
    for name, st in STYLES.items():
        if st.glazing:
            for pattern in dict.fromkeys(st.windows):
                for escape in (0.0, 1.0):
                    yield name, replace(st, windows=(pattern,), blind_share=(1.0, 1.0),
                                        ac_share=(1.0, 1.0), escape_chance=escape,
                                        escape_rear_chance=escape)


class LotTests(unittest.TestCase):
    def test_every_seed_plans_inside_its_lot(self):
        """The sweep: SWEEP_SEEDS of every style at the default spec, OVERRIDE_SEEDS of
        every style with each face at each level and with the smallest and largest width,
        depth and floors it allows, a few huge seeds, every glazing pattern and the fire
        escapes forced on at the smallest and largest widths and floors, and every glass
        tower massing with every corner, top and facade. Each plans without raising and
        keeps the lot's rules (`_sweep_problem`). A seed that cannot plan is a range to
        fix, never one to skip."""
        start = time.time()
        count = 0
        for name, st in STYLES.items():
            overrides = [{face: level} for face in FACES for level in ("full", "plain", "blank")]
            overrides += [{"width": WIDTH_MIN}, {"width": st.max_width},
                          {"depth": DEPTH_RANGE[0]}, {"depth": DEPTH_RANGE[1]},
                          {"floors": FLOORS_MIN}, {"floors": st.max_floors}]
            runs = [({}, seed) for seed in [*range(SWEEP_SEEDS), 10 ** 9, 2 ** 31 - 1]]
            runs += [(o, seed) for o in overrides for seed in range(OVERRIDE_SEEDS)]
            for kwargs, seed in runs:
                spec = BuildingSpec(archetype=name, seed=seed, **kwargs)
                try:
                    plan = plan_building(spec)
                except Exception as e:  # noqa: BLE001 - any raise is a seed to report
                    self.fail(f"{spec} does not plan: {e!r}")
                self.assertIsNone(_sweep_problem(plan), spec)
                count += 1
        sizes = [(w, f) for w in (WIDTH_MIN, None) for f in (FLOORS_MIN, 2, None)]
        for name, st in _forced_styles():
            with mock.patch.dict(STYLES, {name: st}):
                for width, floors in sizes:
                    for seed in range(FORCED_SEEDS):
                        spec = BuildingSpec(name, width or st.max_width, 14.0,
                                            floors or st.max_floors, seed)
                        self.assertIsNone(_sweep_problem(plan_building(spec)),
                                          (spec, st.windows, st.escape_chance))
                        count += 1
        for forced, spec in _forced_towers():
            with mock.patch.dict(STYLES, {"glass_tower": replace(STYLES["glass_tower"], **forced)}):
                self.assertIsNone(_sweep_problem(plan_building(spec)), (spec, forced))
                count += 1
        print(f"sweep: {count} plans in {time.time() - start:.1f} s", file=sys.stderr)

    def specs(self, seeds=range(6), floors=(3, 9)):
        for name in STYLES:
            for levels in LEVEL_CASES:
                for fl in floors:
                    for seed in seeds:
                        w = 30 if name == "glass_tower" else 10
                        yield BuildingSpec(name, w, 18, fl, seed, **levels)

    def test_nothing_crosses_a_face_that_is_not_full(self):
        """Party planes are hard limits. (A fire escape may hang off a plain rear.)"""
        for spec in self.specs():
            plan = plan_building(spec)
            for role, lo, hi in _extents(plan):
                for face, level in plan.levels.items():
                    if level == "full" or (role == "metal" and level == "plain"):
                        continue
                    self.assertLessEqual(_projection(lo, hi, face, spec), 1e-6, (spec, role, face))

    def test_projection_from_full_faces_stays_inside_allowance(self):
        for spec in self.specs():
            plan = plan_building(spec)
            for role, lo, hi in _extents(plan):
                for face, level in plan.levels.items():
                    self.assertLessEqual(_projection(lo, hi, face, spec),
                                         plan.allowance + 1e-6, (spec, role, face))

    def test_trim_stays_off_faces_that_are_not_full(self):
        for spec in self.specs():
            plan = plan_building(spec)
            for b in plan.parts:
                if b.role != "trim":
                    continue
                for face, level in plan.levels.items():
                    if level != "full":
                        self.assertLessEqual(_projection(b.lo, b.hi, face, spec), 1e-6, (spec, face))
            for o in plan.openings:   # only a flush sill on a plain face
                if plan.levels[o.face] == "plain":
                    self.assertIn(o.variant, ("plain", "none"), (spec, o))

    def test_blank_faces_have_no_openings_or_cutters(self):
        for spec in self.specs():
            plan = plan_building(spec)
            blank = [f for f, lv in plan.levels.items() if lv == "blank"]
            self.assertFalse([o for o in plan.openings if o.face in blank], spec)
            if spec.archetype == "glass_tower":
                continue   # a notch or slot may cut through the corner of a blank face
            for t in plan.tiers:
                for c in t.cutters:
                    for face in blank:
                        reach = _projection(c.lo, c.hi, face, spec)
                        # a cutter on a blank face would poke out past its plane
                        self.assertLess(reach, 0.2, (spec, face))

    def test_corner_building_has_a_second_dressed_face(self):
        spec = BuildingSpec("tenement", 10, 18, 5, 2, left="full")
        plan = plan_building(spec)
        self.assertTrue([o for o in plan.openings if o.face == "left" and o.variant != "plain"])
        self.assertFalse([o for o in plan.openings if o.face == "right"])
        self.assertEqual([o.face for o in plan.openings if o.kind == "door"], ["front"])
        self.assertEqual(plan.levels["left"], "full")

    def test_no_entrance_without_a_full_front(self):
        plan = plan_building(BuildingSpec("brownstone", front="plain"))
        self.assertEqual(plan.entrance, "")
        self.assertFalse([o for o in plan.openings if o.kind == "door"])

    def test_openings_sit_on_the_bay_grid(self):
        """Every opening is centred in a bay or a run of whole bays."""
        for spec in self.specs(seeds=range(4)):
            plan = plan_building(spec)
            rows = {}
            for i, face, bays in plan.bays:
                rows.setdefault(face, []).append((i, bays))
            for face in FACES:
                tiers = {i: plan.tiers[i] for i, _ in rows[face]}
                groups = {}
                for o in (o for o in plan.openings if o.face == face):
                    zc = (o.z0 + o.z1) / 2
                    hits = [bays for i, bays in rows[face] if tiers[i].lo[2] - 1e-6 <= zc <= tiers[i].hi[2] + 1e-6
                            and bays and bays[0][0] - 1e-3 <= o.u0 and o.u1 <= bays[-1][1] + 1e-3]
                    self.assertTrue(hits, (spec, o))
                    bays = hits[0]
                    first = next(k for k, b in enumerate(bays) if o.u0 < b[1] - 1e-4)
                    last = max(k for k, b in enumerate(bays) if o.u1 > b[0] + 1e-4)
                    run = (bays[first][0], bays[last][1])
                    groups.setdefault((run, round(o.z0, 3), o.kind), []).append(o)
                for (run, _, kind), group in groups.items():
                    lo, hi = min(o.u0 for o in group), max(o.u1 for o in group)
                    self.assertAlmostEqual((lo + hi) / 2, (run[0] + run[1]) / 2, delta=2e-3,
                                           msg=(spec, face, kind))

    def test_each_tier_keeps_the_bays_of_the_tier_below(self):
        for name in ("deco_setback", "glass_tower", "storefront", "brownstone"):
            for seed in range(12):
                spec = BuildingSpec(name, 26 if name == "glass_tower" else 15, 22, 16, seed)
                plan = plan_building(spec)
                for face in FACES:
                    rows = [bays for _, f, bays in plan.bays if f == face]
                    for below, above in zip(rows, rows[1:]):
                        lower = [b[0] for b in below] + [below[-1][1]]
                        for u in [b[0] for b in above] + [above[-1][1]]:
                            self.assertTrue(any(abs(u - w) < 2e-3 for w in lower), (spec, face, u))

    def test_row_styles_never_project_or_recess_bays(self):
        for name in ("brownstone", "tenement", "storefront"):
            for seed in range(20):
                spec = BuildingSpec(name, 9 + seed % 5, 16, 3 + seed % 4, seed)
                for t in plan_building(spec).tiers:
                    self.assertEqual((t.lo[0], t.hi[0], t.lo[1], t.hi[1]),
                                     (-spec.width / 2, spec.width / 2, -8.0, 8.0), spec)

    def test_color_seed_changes_paint_not_shape(self):
        base = plan_building(BuildingSpec("tenement", 10, 16, 5, 3))
        same = plan_building(BuildingSpec("tenement", 10, 16, 5, 3, color_seed=3))
        self.assertEqual(same.colors, base.colors)
        palettes = set()
        for cs in range(8):
            p = plan_building(BuildingSpec("tenement", 10, 16, 5, 3, color_seed=cs))
            self.assertEqual((p.tiers, p.parts, p.quads, p.openings),
                             (base.tiers, base.parts, base.quads, base.openings))
            palettes.add(tuple(sorted(p.colors.items())))
        self.assertGreaterEqual(len(palettes), 2)

    def test_fire_escape_rules(self):
        found = 0
        for name in ("tenement", "storefront"):
            for seed in range(30):
                for levels in LEVEL_CASES:
                    spec = BuildingSpec(name, 10, 18, 5, seed, **levels)
                    plan = plan_building(spec)
                    for e in plan.escapes:
                        found += 1
                        self.assertNotEqual(plan.levels[e.face], "blank")
                        self.assertEqual(len(e.platforms), 4)            # second storey up
                        bays = next(b for _, f, b in plan.bays if f == e.face)
                        starts = {round(b[0], 3) for b in bays}
                        ends = {round(b[1], 3) for b in bays}
                        self.assertIn(round(e.u0, 3), starts)             # whole bays
                        self.assertIn(round(e.u1, 3), ends)
                        door = [o for o in plan.openings if o.kind == "door"]
                        for o in door:
                            if e.face == "front":
                                self.assertTrue(o.uc < e.u0 or o.uc > e.u1)   # never over the entrance
        self.assertGreater(found, 20)
        for name in ("brownstone", "deco_setback", "glass_tower"):
            for seed in range(20):
                self.assertFalse(plan_building(BuildingSpec(name, 12, 18, 10, seed)).escapes, name)

    def test_fire_escape_railing_is_open(self):
        """The strips of the front railing cover a small share of it, so the wall shows."""
        seen = 0
        for seed in range(20):
            plan = plan_building(BuildingSpec("tenement", 10, 18, 5, seed))
            for e in (e for e in plan.escapes if e.face == "front"):
                z0, z1 = e.platforms[0], e.platforms[0] + ESC_RAIL
                area = sum((hi[0] - lo[0]) * (hi[2] - lo[2]) for role, lo, hi in _extents(plan)
                           if role == "metal" and lo[2] >= z0 and hi[2] <= z1 + EPS
                           and lo[1] < -9 - e.depth + 0.05)
                self.assertLess(area, 0.4 * (e.u1 - e.u0) * ESC_RAIL, seed)
                self.assertGreater(area, 0.05 * (e.u1 - e.u0) * ESC_RAIL, seed)
                seen += 1
        self.assertGreater(seen, 5)

    def test_blinds_and_air_conditioners_vary(self):
        """Some windows of a style have a blind and some have none; air conditioners are
        the odd window of a tenement and of no other style."""
        for name in ("brownstone", "tenement", "storefront"):
            windows = [o for seed in range(40)
                       for o in plan_building(BuildingSpec(name, 10, 16, 5, seed)).openings
                       if o.kind == "window" and o.face == "front"]
            blinds = sum(o.blind > 0 for o in windows) / len(windows)
            units = sum(o.air_conditioner for o in windows) / len(windows)
            self.assertTrue(0.15 < blinds < 0.7, (name, blinds))
            self.assertTrue(0.01 < units < 0.15 if name == "tenement" else units == 0, (name, units))

    def test_wall_to_wall_buildings_do_not_intersect(self):
        """Row buildings on adjacent lots stay inside their own lot, so they never meet."""
        for a, b in (("brownstone", "tenement"), ("tenement", "storefront"),
                     ("storefront", "brownstone")):
            for seed in range(10):
                pa = plan_building(BuildingSpec(a, 7.0, 16, 5, seed))
                pb = plan_building(BuildingSpec(b, 9.0, 16, 4, seed + 1))
                xmax_a = max(hi[0] for _, _, hi in _extents(pa)) + 0.0        # lot A: -3.5 .. 3.5
                xmin_b = min(lo[0] for _, lo, _ in _extents(pb)) + 3.5 + 4.5  # lot B starts at 3.5
                self.assertLessEqual(xmax_a, 3.5 + 1e-6, (a, seed))
                self.assertGreaterEqual(xmin_b, 3.5 - 1e-6, (b, seed))

    def test_tower_massing_and_facades_vary(self):
        seen_m, seen_c, seen_t, seen_k = set(), set(), set(), set()
        for seed in range(40):
            p = plan_building(BuildingSpec("glass_tower", 30, 30, 30, seed))
            seen_m.add(p.variants.massing)
            seen_c.add(p.variants.curtain)
            seen_t.add(p.variants.crown)
            seen_k.add(p.variants.corner)
            self.assertTrue(p.modules)
        self.assertEqual(seen_m, {"slab", "podium", "setbacks", "notch", "slot"})
        self.assertEqual(seen_t, set(STYLES["glass_tower"].crowns))
        self.assertEqual(seen_k, {"square", "stepped", "chamfer"})
        self.assertEqual(seen_c, {"glass", "spandrel", "ribbon", "fins"})

    def test_forced_tower_options_are_built(self):
        """On a lot with room for it, a massing, corner, top or facade the seed asks for is
        the one it gets: nothing falls back in silence, but a wedge over a void."""
        st = STYLES["glass_tower"]
        for field, options in (("massing", st.massing), ("corner", st.corners),
                               ("crown", st.crowns), ("curtain", st.curtains), ("ground", st.grounds)):
            forced = {"massing": ("slab",), "corners": ("square",)}
            for option in options:
                name = {"massing": "massing"}.get(field, field + "s")
                with mock.patch.dict(STYLES, {"glass_tower": replace(st, **{**forced, name: (option,)})}):
                    for seed in range(6):
                        v = plan_building(BuildingSpec("glass_tower", 40, 36, 40, seed)).variants
                        self.assertEqual(getattr(v, field), option, (field, seed))

    def test_storeys_can_be_counted_on_every_facade(self):
        """Every facade has a line on the front at each floor of the shaft but the plant's."""
        st = STYLES["glass_tower"]
        for curtain in st.curtains:
            forced = replace(st, curtains=(curtain,), massing=("slab",), corners=("square",))
            with mock.patch.dict(STYLES, {"glass_tower": forced}):
                plan = plan_building(BuildingSpec("glass_tower", 30, 28, 30, 4))
            below, above, _ = CURTAINS[curtain].line
            lines = [(min(p[2] for p in q.pts), max(p[2] for p in q.pts)) for q in plan.quads
                     if q.tag == "line" and max(p[1] for p in q.pts) < -14]
            for k, (z, _) in enumerate(plan.storeys):
                if k > 0 and k not in plan.mechanical and k - 1 not in plan.mechanical:
                    self.assertTrue(any(z - below - EPS <= a and z < b <= z + above + EPS
                                        for a, b in lines), (curtain, k))

    def test_a_ring_is_closed_and_faces_out(self):
        """A closed profile swept round an outline holds exactly the volume between two
        outlines: every mitre meets, at any corner, and every quad faces out."""
        rect = rectangle((-15.0, 15.0, -12.0, 12.0), (True,) * 4, 1.5, 1.5)
        step, cut = ("stepped", 2, 3), ("chamfer", 2, 3)
        for shape in (rect, cut_corners(rect, {0: step, 2: cut}),
                      cut_corners(rect, {i: cut for i in range(4)}, (1, 9.0, 13.5, 3.0)),
                      cut_corners(rect, {i: step for i in range(4)}, (0, 12.0, 18.0, 4.5))):
            profile = (-0.3, 1.0), (0.4, 1.0), (0.4, 3.0), (-0.3, 3.0), (-0.3, 1.0)
            volume = 0.0
            for q in ring(shape, lambda w: profile, "trim", "line"):
                for a, b, c in ((q.pts[0], q.pts[1], q.pts[2]), (q.pts[0], q.pts[2], q.pts[3])):
                    volume += (a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0])
                               + a[2] * (b[0] * c[1] - b[1] * c[0])) / 6
            outer, inner = (_area(points(inset(shape, lambda w: d))) for d in (-0.4, 0.3))
            self.assertAlmostEqual(volume, 2.0 * (outer - inner), places=6)

    def test_wedge_ribs_face_out(self):
        """A wedge's ribs, five quads each, are convex: each quad faces away from the middle."""
        forced = replace(STYLES["glass_tower"], crowns=("wedge",), massing=("slab",))
        leans = set()
        with mock.patch.dict(STYLES, {"glass_tower": forced}):
            for seed in range(16):
                plan = plan_building(BuildingSpec("glass_tower", 30, 28, 30, seed))
                leans.add(plan.variants.lean)
                ribs = [q.pts for q in plan.quads if q.tag == "crown"]
                for k in range(0, len(ribs), 5):
                    corners = [p for q in ribs[k:k + 5] for p in q]
                    mid = [sum(p[i] for p in corners) / 20 for i in range(3)]
                    for a, b, c, d in ribs[k:k + 5]:
                        u, w = [b[i] - a[i] for i in range(3)], [d[i] - a[i] for i in range(3)]
                        normal = (u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2],
                                  u[0] * w[1] - u[1] * w[0])
                        self.assertGreater(sum(normal[i] * (a[i] - mid[i]) for i in range(3)), 0, seed)
        self.assertEqual(leans, {0, 1, 2, 3})

    def test_tower_module_fits_whole_numbers(self):
        for seed in range(10):
            spec = BuildingSpec("glass_tower", 31.3, 22.7, 20, seed)
            p = plan_building(spec)
            for face, size in (("front", spec.width), ("left", spec.depth)):
                self.assertAlmostEqual(size / p.modules[face], round(size / p.modules[face]),
                                       delta=0.01)
            self.assertAlmostEqual(p.modules["front"], 1.5, delta=0.45)
