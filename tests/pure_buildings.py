"""Tests for the buildings family (City Gen), without Blender: its plans, sidecar and seed
sweep. Run with plain Python:

    make test-pure T=tests/pure_buildings.py

The towers' own rules and sweeps are in tests/pure_glass_towers.py and tests/pure_deco.py and those of
shops, doors, stoops and cornices in tests/pure_street.py, so that they run at once. What needs a built mesh is in tests/test_buildings.py.
"""
import argparse
import json
import random
import sys
import time
import unittest
from dataclasses import replace
from unittest import mock

from core.rules import bound
from core.streams import streams
from families import buildings
from families.buildings import fire_escape, measured, shopfront, stoop
from families.buildings.face import Bay
from families.buildings.fire_escape import ESC_RAIL
from families.buildings.plan import FACES, pick_variants, plan_building, plan_to_dict
from families.buildings.rules import size_ranges
from families.buildings.rules.lot import EPS, extents, lot_problem, projection, quad_problem
from families.buildings.spec import DEPTH_RANGE, FLOORS_MIN, WIDTH_MIN, BuildingSpec
from families.buildings.styles import STYLES
from tests.measured import span_problem
from tests.sweep import sweep_problems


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

    def test_a_size_not_given_is_the_archetypes_typical_one(self):
        """Each of the three by itself, from the command line too; the towers' is a tower's."""
        parser = argparse.ArgumentParser()
        buildings.add_arguments(parser)
        parser.add_argument("--seed", type=int, default=0)
        for name, style in STYLES.items():
            width, depth, floors = style.typical_lot
            for argv, size in (([], (width, depth, floors)), (["--floors", "9"], (width, depth, 9)),
                               (["--width", "8"], (8.0, depth, floors)), (["--depth", "17"], (width, 17.0, floors))):
                spec = buildings.spec_from_args(parser.parse_args(["--archetype", name, *argv]))
                self.assertEqual((spec.width, spec.depth, spec.floors), size, (name, argv))
            self.assertEqual(BuildingSpec(name), BuildingSpec(name, width, depth, floors))
            if style.layout != "row":
                self.assertGreaterEqual(floors, 20, name)
                self.assertGreaterEqual(min(width, depth), 20.0, name)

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


def size_problem(plan):
    """How the parts measure outside `size_ranges`, or None: core/built.py would refuse the building."""
    lo, hi = bound(box[1:] for box in extents(plan))
    for low, high, (least, most) in zip(lo, hi, size_ranges(plan)):
        if not least - 1e-3 <= high - low <= most + 1e-3:
            return f"measures {high - low:.3f} m, not {least:.3f} to {most:.3f}"
    return None


def _run_problem(run):
    """What is wrong with one plan of the sweep, or None. A run is (spec, a style to put in
    place of its archetype's, or None); quads are checked on the styles as they are."""
    spec, style = run
    try:
        with mock.patch.dict(STYLES, {spec.archetype: style or STYLES[spec.archetype]}):
            plan = plan_building(spec)
            return (lot_problem(plan) or size_problem(plan) or (None if style else quad_problem(plan))
                    or span_problem(measured.spans(plan), measured.ratios(plan)))
    except Exception as e:  # noqa: BLE001 - any raise is a seed to report
        return f"does not plan: {e!r}"


class LotTests(unittest.TestCase):
    def test_every_seed_plans_inside_its_lot(self):
        """The sweep: `sweep_specs` and DRAWN_SPECS `drawn_specs` of every style, and every
        glazing pattern and the fire escapes forced on at the smallest and largest widths and
        floors. Each plans without raising and keeps the lot's rules (`lot_problem`). A
        seed that cannot plan is a range to fix, never one to skip."""
        start = time.time()
        # tests/pure_glass_towers.py and tests/pure_deco.py sweep the other layouts
        runs = [(spec, None) for name, st in STYLES.items() if st.layout == "row"
                for spec in [*sweep_specs(name, SWEEP_SEEDS), *drawn_specs(name, DRAWN_SPECS)]]
        sizes = [(w, f) for w in (WIDTH_MIN, None) for f in (FLOORS_MIN, 2, None)]
        runs += [(BuildingSpec(name, width or st.max_width, 14.0, floors or st.max_floors, seed), st)
                 for name, st in _forced_styles() for width, floors in sizes
                 for seed in range(FORCED_SEEDS)]
        problems = sweep_problems(_run_problem, runs)
        print(f"sweep: {len(runs)} plans in {time.time() - start:.1f} s", file=sys.stderr)
        if problems:
            self.fail(f"{len(problems)} plans:\n" + "\n".join(
                f"{spec}{f' with {st.windows}, escapes {st.escape_chance}' if st else ''}: {p}"
                for (spec, st), p in problems[:9]))

    def test_the_sweep_flags_a_building_unlike_the_measured_ones(self):
        """Each number the sweep holds, moved out of what was found on real ones."""
        def problem(spec, target, **values):
            with mock.patch.multiple(target, **values):
                plan = plan_building(spec)
            return str(span_problem(measured.spans(plan), measured.ratios(plan)))
        row = BuildingSpec("brownstone", seed=1)
        iron = next(s for s in (BuildingSpec("tenement", seed=n) for n in range(40)) if plan_building(s).escapes)
        for spec, name, target, values in (
                (row, "stoop riser", stoop, {"RISER": 0.26}), (row, "stoop tread", stoop, {"TREAD": 0.2}),
                (iron, "balcony", fire_escape, {"ESC_DEPTH": 0.9}), (iron, "tread", fire_escape, {"TREAD": 0.15}),
                (iron, "rise", fire_escape, {"RISER": 0.26}), (iron, "brackets", fire_escape, {"BRACKET_GAP": 1.5})):
            self.assertIn(name, problem(spec, target, **values), values)
        for name, value in (("stoop landing", {"landing": 0.55}), ("upper storey", {"storey_height": 3.6})):
            with mock.patch.dict(STYLES, {"brownstone": replace(STYLES["brownstone"], **value)}):
                plan = plan_building(row)
            self.assertIn(name, str(span_problem(measured.spans(plan), measured.ratios(plan))))
        self.assertIsNone(_run_problem((row, None)))
        self.assertIsNone(_run_problem((iron, None)))

    def test_a_brownstones_windows_get_shorter_going_up(self):
        for seed in range(40):
            plan = plan_building(BuildingSpec("brownstone", seed=seed))
            tall = {}
            for o in plan.openings:
                if o.face == "front" and o.kind == "window" and o.z0 > plan.storeys[0][0]:
                    storey = max(i for i, (z, _) in enumerate(plan.storeys) if z < o.z0)
                    tall.setdefault(storey, set()).add(round(o.z1 - o.z0, 3))
            heights = [min(tall[i]) for i in sorted(tall)]
            self.assertEqual(heights, sorted(heights, reverse=True), seed)
            self.assertGreater(heights[1] - heights[-1], 0.3, seed)

    def test_a_shop_keeps_its_choices_whatever_stands_beside_it(self):
        """Its streams are named after the bay it starts at, not after how many shops come before."""
        bays = [Bay(2.0 * n, 2.0 * n + 2.0, 1) for n in range(7)]
        for seed in range(20):
            seeded = streams("buildings", "storefront", seed)
            alone = shopfront.group(bays, [bays[3:]], (0.0, 14.0), seeded)
            beside = shopfront.group(bays, [bays[:2], bays[3:]], (0.0, 14.0), seeded)
            self.assertEqual(alone, {place: shop for place, shop in beside.items() if place >= 3}, seed)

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
            for role, lo, hi in extents(plan):
                for face, level in plan.levels.items():
                    if level == "full" or (role == "metal" and level == "plain"):
                        continue
                    self.assertLessEqual(projection(lo, hi, face, spec), 1e-6, (spec, role, face))

    def test_projection_from_full_faces_stays_inside_allowance(self):
        for spec in self.specs():
            plan = plan_building(spec)
            for role, lo, hi in extents(plan):
                for face, level in plan.levels.items():
                    self.assertLessEqual(projection(lo, hi, face, spec),
                                         plan.allowance + 1e-6, (spec, role, face))

    def test_trim_stays_off_faces_that_are_not_full(self):
        for spec in self.specs():
            plan = plan_building(spec)
            for b in plan.parts:
                if b.role != "trim":
                    continue
                for face, level in plan.levels.items():
                    if level != "full":
                        self.assertLessEqual(projection(b.lo, b.hi, face, spec), 1e-6, (spec, face))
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
                        reach = projection(c.lo, c.hi, face, spec)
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

    def test_a_fire_escape_keeps_off_the_sills_and_heads_of_the_windows(self):
        """Under every lintel and beside a triple window."""
        for name in ("tenement", "storefront"):
            for lintel in ("flat", "hood", "keystone", "surround"):
                forced = replace(STYLES[name], lintels=(lintel,), escape_chance=1.0, escape_rear_chance=1.0,
                                 shops_chance=0.0)
                with mock.patch.dict(STYLES, {name: forced}):
                    for seed in range(24):
                        plan = plan_building(BuildingSpec(name, 5.5 + seed % 8, 12.0, 3 + seed % 4, seed, back="full"))
                        self.assertIsNone(lot_problem(plan), (lintel, seed))
        # a stair that knows nothing of the hoods goes through them
        with mock.patch("families.buildings.plan.DRESS_OUT", {}), \
                mock.patch.dict(STYLES, tenement=replace(STYLES["tenement"], lintels=("hood",), escape_chance=1.0)):
            found = [lot_problem(plan_building(BuildingSpec("tenement", 8.0, 12.0, 5, seed))) for seed in range(8)]
        self.assertIn("runs through the dressing of a window", {p.rule for p in found if p})

    def test_fire_escape_railing_is_open(self):
        """The strips of the front railing cover a small share of it, so the wall shows."""
        seen = 0
        for seed in range(20):
            plan = plan_building(BuildingSpec("tenement", 10, 18, 5, seed))
            for e in (e for e in plan.escapes if e.face == "front"):
                z0, z1 = e.platforms[0], e.platforms[0] + ESC_RAIL
                area = sum((hi[0] - lo[0]) * (hi[2] - lo[2]) for role, lo, hi in extents(plan)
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
                xmax_a = max(hi[0] for _, _, hi in extents(pa)) + 0.0        # lot A: -3.5 .. 3.5
                xmin_b = min(lo[0] for _, lo, _ in extents(pb)) + 3.5 + 4.5  # lot B starts at 3.5
                self.assertLessEqual(xmax_a, 3.5 + 1e-6, (a, seed))
                self.assertGreaterEqual(xmin_b, 3.5 - 1e-6, (b, seed))
