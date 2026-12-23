"""Tests for the buildings family (City Gen), without Blender: its plans, sidecar and seed
sweep. Run with plain Python:

    make test-pure T=tests/pure_buildings.py

The towers' own rules and sweeps are in tests/pure_glass_towers.py and tests/pure_deco.py and those of
shops, doors, stoops and cornices in tests/pure_street.py, so that they run at once. What needs a built mesh is in tests/test_buildings.py.
"""
import argparse
import json
import multiprocessing
import random
import sys
import time
import unittest
from dataclasses import replace
from unittest import mock

from families import buildings
from families.buildings.fire_escape import BRACE_DROP, ESC_LADDER_STOP, ESC_RAIL, ESC_SLAB
from families.buildings.glazing import AC_OUT, glaze
from families.buildings.plan import FACES, pick_variants, plan_building, plan_to_dict
from families.buildings.spec import DEPTH_RANGE, FLOORS_MIN, WIDTH_MIN, BuildingSpec
from families.buildings.styles import STYLES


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
        shops = [o for o in plan.openings if o.kind == "shopfront"]
        self.assertEqual({o.face for o in shops}, {"front"})
        self.assertEqual([(round(o.u0, 4), o.variant) for o in shops], [(s.u0, s.layout) for s in plan.shops])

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
            self.assertIn(door.z0, STYLES["brownstone"].base_heights)
            self.assertAlmostEqual(plan.stoop.height, door.z0)
            self.assertGreater(abs(door.uc), 1.0)   # not the centre bay

    def test_tall_buildings_get_a_lobby(self):
        plan = plan_building(BuildingSpec(archetype="deco_setback", width=16, floors=12))
        self.assertEqual(plan.entrance, "lobby")
        door = next(o for o in plan.openings if o.kind == "door")
        self.assertGreater(door.u1 - door.u0, 1.8)      # a pair of leaves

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
    """Every box and quad of a plan as (role, lo, hi); tier solids have role "tier", metal that is
    not a fire escape's "iron"."""
    out = [("tier", t.lo, t.hi) for t in plan.tiers]
    out += [(b.role, b.lo, b.hi) for b in plan.parts]
    for q in plan.quads:
        a, b, c, d = q.pts
        role = "iron" if q.role == "metal" and q.tag != "escape" else q.role
        out.append((role, tuple(map(min, a, b, c, d)), tuple(map(max, a, b, c, d))))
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

DRAWN_SPECS = 400           # per style, specs drawn from the whole range it accepts
SWEEP_SEEDS = 2000          # per style at the default spec, in the sweep
OVERRIDE_SEEDS = 12         # per style and forced option, in the sweep
FORCED_SEEDS = 4            # per forced glazing pattern, escape and size, in the sweep
SWEEP_PROCESSES = 4         # the sweep's plans are shared out over this many
_U = {"front": 0, "back": 0, "left": 1, "right": 1}
EPS = 1e-6


def drawn_specs(name, count, seed=26):
    """`count` specs drawn over everything a style accepts, the same ones every run: sizes
    spread evenly by ratio, so small lots are as common as large ones, and any face levels."""
    rng, st = random.Random(f"{name}:{seed}"), STYLES[name]

    def size(lo, hi):
        return lo * (hi / lo) ** rng.random()

    for _ in range(count):
        levels = {f: rng.choice((None, None, "full", "plain", "blank")) for f in FACES}
        yield BuildingSpec(name, round(size(WIDTH_MIN, st.max_width), 2),
                           round(size(*DEPTH_RANGE), 2), round(size(FLOORS_MIN, st.max_floors)),
                           rng.randrange(10 ** 7), **levels)


def sweep_specs(name, seeds):
    """`seeds` specs of a style at the default size, two huge seeds, and OVERRIDE_SEEDS at each
    level of each face and at the smallest and largest width, depth and floors."""
    st = STYLES[name]
    overrides = [{face: level} for face in FACES for level in ("full", "plain", "blank")]
    overrides += [{"width": WIDTH_MIN}, {"width": st.max_width},
                  {"depth": DEPTH_RANGE[0]}, {"depth": DEPTH_RANGE[1]},
                  {"floors": FLOORS_MIN}, {"floors": st.max_floors}]
    for seed in [*range(seeds), 10 ** 9, 2 ** 31 - 1]:
        yield BuildingSpec(archetype=name, seed=seed)
    for kwargs in overrides:
        for seed in range(OVERRIDE_SEEDS):
            yield BuildingSpec(archetype=name, seed=seed, **kwargs)


def _cross(ax, ay, az, bx, by, bz):
    return ay * bz - az * by, az * bx - ax * bz, ax * by - ay * bx


def _quad_problem(plan):
    """The first box without a size or quad that is a line, folds over or crosses itself, or
    None: seen from its normal, a sound quad turns the same way at all four corners."""
    for b in plan.parts:
        if not all(lo < hi - EPS for lo, hi in zip(b.lo, b.hi)):
            return f"{b} has no size"
    for q in plan.quads:
        a, b, c, d = q.pts
        n = _cross(c[0] - a[0], c[1] - a[1], c[2] - a[2], d[0] - b[0], d[1] - b[1], d[2] - b[2])
        size = (n[0] * n[0] + n[1] * n[1] + n[2] * n[2]) ** 0.5
        sound = size > 1e-6
        if sound and max(abs(a[0] + c[0] - b[0] - d[0]), abs(a[1] + c[1] - b[1] - d[1]),
                         abs(a[2] + c[2] - b[2] - d[2])) > 1e-9:      # not a parallelogram
            for p, o, r in ((d, a, b), (a, b, c), (b, c, d), (c, d, a)):
                t = _cross(o[0] - p[0], o[1] - p[1], o[2] - p[2], r[0] - o[0], r[1] - o[1], r[2] - o[2])
                sound &= t[0] * n[0] + t[1] * n[1] + t[2] * n[2] > -1e-6 * size
        if not sound:
            return f"{q} has no area or crosses itself"
    return None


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
    return _escape_problem(plan, extents) or _glazing_problem(plan)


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
    iron = [q.pts for q in plan.quads if q.tag == "escape" and q.pts[0][1] * side > 0]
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


def _run_problem(run):
    """What is wrong with one plan of the sweep, or None. A run is (spec, a style to put in
    place of its archetype's, or None); quads are checked on the styles as they are."""
    spec, style = run
    try:
        with mock.patch.dict(STYLES, {spec.archetype: style or STYLES[spec.archetype]}):
            plan = plan_building(spec)
            return _sweep_problem(plan) or (None if style else _quad_problem(plan))
    except Exception as e:  # noqa: BLE001 - any raise is a seed to report
        return f"does not plan: {e!r}"


class LotTests(unittest.TestCase):
    def test_every_seed_plans_inside_its_lot(self):
        """The sweep: `sweep_specs` and DRAWN_SPECS `drawn_specs` of every style, and every
        glazing pattern and the fire escapes forced on at the smallest and largest widths and
        floors. Each plans without raising and keeps the lot's rules (`_sweep_problem`). A
        seed that cannot plan is a range to fix, never one to skip."""
        start = time.time()
        # tests/pure_glass_towers.py and tests/pure_deco.py sweep the other layouts
        runs = [(spec, None) for name, st in STYLES.items() if st.layout == "row"
                for spec in [*sweep_specs(name, SWEEP_SEEDS), *drawn_specs(name, DRAWN_SPECS)]]
        sizes = [(w, f) for w in (WIDTH_MIN, None) for f in (FLOORS_MIN, 2, None)]
        runs += [(BuildingSpec(name, width or st.max_width, 14.0, floors or st.max_floors, seed), st)
                 for name, st in _forced_styles() for width, floors in sizes
                 for seed in range(FORCED_SEEDS)]
        with multiprocessing.Pool(SWEEP_PROCESSES) as pool:
            problems = [(run, p) for run, p in zip(runs, pool.imap(_run_problem, runs, 16)) if p]
        print(f"sweep: {len(runs)} plans in {time.time() - start:.1f} s", file=sys.stderr)
        if problems:
            self.fail(f"{len(problems)} plans:\n" + "\n".join(
                f"{spec}{f' with {st.windows}, escapes {st.escape_chance}' if st else ''}: {p}"
                for (spec, st), p in problems[:9]))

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
        """Every opening is centred in a bay or a run of whole bays; one that a window round the corner
        pushes over stops where it is clear of that, 0.3 to 0.4 m from the corner."""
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
                    corner = [abs(abs(u) - spec.width / 2) for u in (lo, hi)] if face in ("front", "back") else []
                    if kind == "window" and STYLES[spec.archetype].layout == "row" and any(0.29 < c < 0.36 for c in corner) and (
                            {plan.levels["left"], plan.levels["right"]} != {"blank"}):
                        continue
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
