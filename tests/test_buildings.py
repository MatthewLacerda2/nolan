"""Tests for the buildings family (City Gen). Run inside Blender:

    blender -b --factory-startup -P tests/test_buildings.py

Exit code 0 means every test passed. Previews land in tests/out/.
"""
import argparse
import json
import os
import struct
import sys
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import bmesh  # noqa: E402
import bpy  # noqa: E402

from core.export import export_glb, triangle_counts, write_sidecar  # noqa: E402
from core.materials import COLOR_ATTR, hex_to_linear  # noqa: E402
from core.preview import render_preview  # noqa: E402
from core.shapes import add_box  # noqa: E402
from families import buildings  # noqa: E402
from families.buildings import PREVIEW_SEE_THROUGH  # noqa: E402
from families.buildings.build import build_building  # noqa: E402
from families.buildings.plan import FACES, pick_variants, plan_building, plan_to_dict  # noqa: E402
from families.buildings.spec import DEPTH_RANGE, FLOORS_MIN, WIDTH_MIN, BuildingSpec  # noqa: E402
from families.buildings.styles import STYLES  # noqa: E402
from tests.glb import colors_by_material  # noqa: E402

OUT = os.path.join(ROOT, "tests", "out")
os.makedirs(OUT, exist_ok=True)


def _fresh_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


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
            shapes = {repr(plan_building(BuildingSpec(archetype=name, floors=5, seed=s)).parts)
                      for s in range(20)}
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


def _extents(plan):
    """Every box and quad of a plan as (role, lo, hi); tier solids have role "tier"."""
    out = [("tier", t.lo, t.hi) for t in plan.tiers]
    out += [(b.role, b.lo, b.hi) for b in plan.parts]
    for q in plan.quads:
        out.append((q.role, tuple(min(p[i] for p in q.pts) for i in range(3)),
                    tuple(max(p[i] for p in q.pts) for i in range(3))))
    return out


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
    for role, lo, hi in _extents(plan):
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
    return None


class LotTests(unittest.TestCase):
    def test_every_seed_plans_inside_its_lot(self):
        """The sweep: SWEEP_SEEDS of every style at the default spec, OVERRIDE_SEEDS of
        every style with each face at each level and with the smallest and largest width,
        depth and floors it allows, and a few huge seeds. Each plans without raising and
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
        seen_m, seen_c = set(), set()
        for seed in range(40):
            p = plan_building(BuildingSpec("glass_tower", 30, 30, 30, seed))
            seen_m.add(p.variants.massing)
            seen_c.add(p.variants.curtain)
            self.assertTrue(p.modules)
        self.assertEqual(seen_m, {"slab", "podium", "setbacks", "notch", "slot"})
        self.assertEqual(seen_c, {"glass", "spandrel", "ribbon", "fins"})

    def test_tower_module_fits_whole_numbers(self):
        for seed in range(10):
            spec = BuildingSpec("glass_tower", 31.3, 22.7, 20, seed)
            p = plan_building(spec)
            for face, size in (("front", spec.width), ("left", spec.depth)):
                self.assertAlmostEqual(size / p.modules[face], round(size / p.modules[face]),
                                       delta=0.01)
            self.assertAlmostEqual(p.modules["front"], 1.5, delta=0.45)


class GeometryTests(unittest.TestCase):
    def setUp(self):
        _fresh_scene()

    def test_box_normals_point_outward(self):
        """Every face of a built box must face away from the box centre."""
        bm = bmesh.new()
        lo, hi = (0.0, 0.0, 0.0), (2.0, 3.0, 4.0)
        add_box(bm, lo, hi)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        centre = [(a + b) / 2 for a, b in zip(lo, hi)]
        for f in bm.faces:
            to_face = [c - m for c, m in zip(f.calc_center_median(), centre)]
            self.assertGreater(sum(n * t for n, t in zip(f.normal, to_face)), 0)
        bm.free()

    def test_objects_and_footprint(self):
        spec = BuildingSpec(archetype="tenement", width=8.0, depth=16.0, floors=5)
        objs = build_building(spec)
        names = sorted(o.name for o in objs)
        self.assertEqual([n for n in names if n != "FireEscape"],
                         ["Door", "Facade", "Frame", "Glass", "Trim"])
        self.assertTrue(all(o.get("city_gen") for o in objs))
        facade = next(o for o in objs if o.name == "Facade")
        xs = [v.co.x for v in facade.data.vertices]
        # solid body spans the frontage exactly (cornice is in Trim)
        self.assertAlmostEqual(max(xs) - min(xs), 8.0, places=3)

    def test_every_variant_builds_watertight_with_uvs(self):
        """Solids (Facade, Base) are closed; detail meshes only build visible faces."""
        for name in STYLES:
            for seed in range(8):
                _fresh_scene()
                for o in build_building(BuildingSpec(archetype=name, floors=4, seed=seed)):
                    self.assertEqual(len(o.data.uv_layers), 1, o.name)
                    self.assertIn(COLOR_ATTR, o.data.color_attributes, o.name)
                    if o.name not in ("Facade", "Base", "Curtain"):
                        continue
                    bm = bmesh.new()
                    bm.from_mesh(o.data)
                    self.assertTrue(all(e.is_manifold for e in bm.edges), (name, seed, o.name))
                    bm.free()

    def test_windows_are_not_most_of_the_triangles(self):
        """Frames and glass stay cheap: glazing bars belong in the texture."""
        for name in ("brownstone", "tenement"):
            for seed in range(3):
                _fresh_scene()
                tris = triangle_counts(build_building(
                    BuildingSpec(archetype=name, width=10, floors=5, seed=seed)))
                share = (tris["Frame"] + tris["Glass"]) / sum(tris.values())
                self.assertLess(share, 0.5, (name, seed, tris))

    def test_row_buildings_stay_inside_side_planes(self):
        for name in ("brownstone", "tenement", "storefront"):
            for seed in range(6):
                _fresh_scene()
                spec = BuildingSpec(archetype=name, width=9.0, depth=16, floors=5, seed=seed)
                for o in build_building(spec):
                    xs = [v.co.x for v in o.data.vertices]
                    self.assertGreaterEqual(min(xs), -4.5 - 1e-4, (name, seed, o.name))
                    self.assertLessEqual(max(xs), 4.5 + 1e-4, (name, seed, o.name))

    def test_glass_tower_is_built_from_shared_modules(self):
        """The curtain wall is one module repeated, not geometry per window: twenty more
        storeys add fewer triangles than the module cells they add."""
        width, depth, bay = 30, 28, STYLES["glass_tower"].bay_width
        cells = 20 * 2 * (width + depth) / bay
        for seed in range(8):
            counts = []
            for floors in (20, 40):
                _fresh_scene()
                spec = BuildingSpec("glass_tower", width, depth, floors, seed)
                counts.append(sum(triangle_counts(build_building(spec)).values()))
            self.assertLess(counts[1] - counts[0], cells, (seed, counts))

    def test_every_archetype_declares_its_triangle_counts(self):
        """A suggestion below a ceiling, and the CLI reads the chosen archetype's."""
        parser = argparse.ArgumentParser()
        buildings.add_arguments(parser)
        for name, style in STYLES.items():
            self.assertLess(0, style.triangle_suggestion, name)
            self.assertLess(style.triangle_suggestion, style.triangle_ceiling, name)
            self.assertEqual(buildings.triangle_targets(parser.parse_args(["--archetype", name])),
                             (style.triangle_suggestion, style.triangle_ceiling), name)

    def test_largest_spec_stays_under_the_ceiling(self):
        """The widest, tallest, deepest lot the archetype accepts, every face full.
        Reaching the ceiling means the building needs optimising, not trimming."""
        for name, style in STYLES.items():
            for seed in range(2):
                _fresh_scene()
                spec = BuildingSpec(name, style.max_width, DEPTH_RANGE[1], style.max_floors, seed,
                                    front="full", back="full", left="full", right="full")
                total = sum(triangle_counts(build_building(spec)).values())
                self.assertLess(total, style.triangle_ceiling, (name, seed, total))

    def test_metal_is_double_sided_in_the_glb(self):
        for seed in range(30):
            spec = BuildingSpec("tenement", 10, 16, 5, seed)
            if plan_building(spec).escapes:
                break
        objs = build_building(spec)
        self.assertIn("FireEscape", [o.name for o in objs])
        path = os.path.join(tempfile.mkdtemp(prefix="citygen_"), "e.glb")
        export_glb(path, objs)
        with open(path, "rb") as f:
            f.read(12)
            chunk_len, _ = struct.unpack("<II", f.read(8))
            doc = json.loads(f.read(chunk_len))
        metal = next(m for m in doc["materials"] if m["name"] == "CityGen_metal")
        self.assertTrue(metal.get("doubleSided"))

    def test_corner_building_builds_with_a_second_dressed_face(self):
        objs = build_building(BuildingSpec("tenement", 10, 16, 5, 1, left="full"))
        trim = next(o for o in objs if o.name == "Trim")
        self.assertLess(min(v.co.x for v in trim.data.vertices), -5.0)   # left cornice wraps out

    def test_adjacent_lots_do_not_intersect_as_meshes(self):
        spans = []
        for i, name in enumerate(("brownstone", "tenement", "storefront")):
            for o in build_building(BuildingSpec(name, 8.0, 16, 5, i)):
                xs = [v.co.x + i * 8.0 for v in o.data.vertices]
                spans.append((i, min(xs), max(xs)))
        for i, lo, hi in spans:
            self.assertGreaterEqual(lo, i * 8.0 - 4.0 - 1e-4)
            self.assertLessEqual(hi, i * 8.0 + 4.0 + 1e-4)

    def test_materials_shared_between_buildings(self):
        build_building(BuildingSpec(archetype="brownstone", seed=1))
        build_building(BuildingSpec(archetype="brownstone", seed=2))
        names = sorted(m.name for m in bpy.data.materials if m.name.startswith("CityGen_"))
        self.assertEqual(len(names), 7, names)   # six roles + roof, no .001 copies
        self.assertTrue(all("." not in n for n in names), names)

    def test_build_is_deterministic(self):
        def fingerprint():
            _fresh_scene()
            objs = build_building(BuildingSpec(archetype="storefront", floors=4, seed=2))
            return [(o.name, len(o.data.vertices),
                     round(sum(v.co.x + 2 * v.co.y + 3 * v.co.z for v in o.data.vertices), 4))
                    for o in objs]

        self.assertEqual(fingerprint(), fingerprint())

    def test_deco_builds_within_budget(self):
        start = time.time()
        build_building(BuildingSpec(archetype="deco_setback", width=12, depth=24, floors=14))
        self.assertLess(time.time() - start, 60.0)

    def test_glb_export_roundtrip(self):
        objs = build_building(BuildingSpec(archetype="brownstone", floors=4, seed=1))
        path = os.path.join(tempfile.mkdtemp(prefix="citygen_"), "b.glb")
        export_glb(path, objs)
        with open(path, "rb") as f:
            magic, version, length = struct.unpack("<4sII", f.read(12))
            chunk_len, chunk_type = struct.unpack("<II", f.read(8))
            doc = json.loads(f.read(chunk_len))
        self.assertEqual(magic, b"glTF")
        self.assertEqual(version, 2)
        self.assertEqual(length, os.path.getsize(path))
        self.assertEqual(len(doc["meshes"]), 6)
        self.assertGreaterEqual(len(doc["materials"]), 7)
        for mesh in doc["meshes"]:
            for prim in mesh["primitives"]:
                self.assertIn("TEXCOORD_0", prim["attributes"])
                self.assertIn("COLOR_0", prim["attributes"])

    def test_glb_carries_every_role_colour(self):
        """COLOR_0 of each primitive is the sidecar's colour for its role, the roof, a
        second material slot, included."""
        for name in STYLES:
            _fresh_scene()
            plan = plan_building(BuildingSpec(archetype=name, floors=6, seed=3))
            path = os.path.join(tempfile.mkdtemp(prefix="citygen_"), "b.glb")
            export_glb(path, build_building(plan.spec))
            colors = plan_to_dict(plan)["colors"]
            found = colors_by_material(path)
            self.assertIn("CityGen_roof", {material for _, material in found}, name)
            for (mesh, material), rgbs in found.items():
                want = hex_to_linear(colors[material.removeprefix("CityGen_")])
                self.assertEqual(rgbs, {tuple(round(c, 3) for c in want)},
                                 (name, mesh, material))

    def test_plan_sidecar(self):
        plan = plan_building(BuildingSpec(archetype="storefront", floors=4, seed=3))
        path = os.path.join(tempfile.mkdtemp(prefix="citygen_"), "b.json")
        write_sidecar(path, plan_to_dict(plan))
        with open(path) as f:
            doc = json.load(f)
        self.assertEqual(doc["version"], 2)
        self.assertEqual(doc["levels"], {"front": "full", "back": "plain", "left": "blank",
                                         "right": "blank"})
        self.assertEqual(doc["allowance"], STYLES["storefront"].allowance)
        self.assertTrue(doc["bays"])
        self.assertEqual(len(doc["openings"]), len(plan.openings))
        self.assertEqual(len(doc["storeys"]), 4)
        self.assertIn(doc["variants"]["window"], STYLES["storefront"].windows)


class PreviewTests(unittest.TestCase):
    def setUp(self):
        _fresh_scene()

    def test_preview_renders_on_either_device(self):
        objs = build_building(BuildingSpec(archetype="deco_setback", floors=8, seed=4))
        for device in ("CPU", "GPU"):
            path = os.path.join(OUT, f"deco_{device.lower()}.png")
            used = render_preview(path, objs, width=320, height=240, samples=8, device=device,
                                  see_through=PREVIEW_SEE_THROUGH)
            self.assertTrue(os.path.exists(path))
            self.assertGreater(os.path.getsize(path), 1000)
            self.assertIn(used, ("CPU", "GPU"))
            # reuse the same objects; the helper removes its own temporary objects
            self.assertTrue(all(o.name in bpy.data.objects for o in objs))

    def test_every_archetype_previews(self):
        for name in STYLES:
            _fresh_scene()
            objs = build_building(BuildingSpec(archetype=name, floors=5, seed=11))
            path = os.path.join(OUT, f"{name}.png")
            render_preview(path, objs, width=480, height=360, samples=16,
                           see_through=PREVIEW_SEE_THROUGH)
            self.assertTrue(os.path.exists(path), name)


class AddonTests(unittest.TestCase):
    def test_addon_registers_generates_and_unregisters(self):
        _fresh_scene()
        from families.buildings import addon
        addon.register()
        try:
            bpy.context.scene.city_gen.archetype = "tenement"
            self.assertEqual(bpy.ops.citygen.generate(), {"FINISHED"})
            tagged = [o for o in bpy.context.scene.objects if o.get("city_gen")]
            self.assertIn("Facade", [o.name for o in tagged])
        finally:
            addon.unregister()
        self.assertFalse(hasattr(bpy.types.Scene, "city_gen"))


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
