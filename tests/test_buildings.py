"""Tests for the buildings family (City Gen). Run inside Blender:

    blender -b --factory-startup -P tests/test_buildings.py

The plans, sidecar and seed sweep are in tests/pure_buildings.py. Exit code 0 means every
test passed. Previews land in tests/out/.
"""
import json
import os
import struct
import sys
import time
import unittest
from collections import Counter
from dataclasses import replace
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import bmesh  # noqa: E402
import bpy  # noqa: E402

from core.built import built_problem  # noqa: E402
from core.export import export_glb, triangle_counts  # noqa: E402
from core.materials import hex_to_linear  # noqa: E402
from core.preview import render_preview  # noqa: E402
from core.rules import Validation  # noqa: E402
from core.shapes import add_box  # noqa: E402
from families.buildings.build import ROLE_NAMES, SOLID_ROLES, build_building  # noqa: E402
from families.buildings.plan import plan_building, plan_to_dict  # noqa: E402
from families.buildings.rules import OPEN, size_ranges  # noqa: E402
from families.buildings.side_wall import RELIEF  # noqa: E402
from families.buildings.spec import DEPTH_RANGE, BuildingSpec  # noqa: E402
from families.buildings.styles import STYLES  # noqa: E402
from tests.glb import colors_by_material  # noqa: E402
from tests.temp import temp_dir  # noqa: E402

OUT = os.path.join(ROOT, "tests", "out")
os.makedirs(OUT, exist_ok=True)


def _fresh_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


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
        some = ("Awning", "Shutter", "Blind", "AirConditioner", "Wood", "OldWall")      # on some seeds
        self.assertEqual([n for n in names if n not in some],
                         ["Brick", "Door", "Facade", "Frame", "Glass", "Ironwork", "Trim"])
        self.assertTrue(all(o.get("city_gen") for o in objs))
        facade = next(o for o in objs if o.name == "Facade")
        xs = [v.co.x for v in facade.data.vertices]
        # solid body spans the frontage exactly (cornice is in Trim)
        self.assertAlmostEqual(max(xs) - min(xs), 8.0, places=3)

    def test_every_variant_keeps_the_rules_on_built_objects(self):
        """Solids (Facade, Base, Curtain) are closed; detail meshes only build visible faces.
        A tower's piers, bands and parapets are open boxes joined into them, so its tiers
        are looked at without."""
        for name, style in STYLES.items():
            for seed in range(8):
                _fresh_scene()
                spec = BuildingSpec(archetype=name, floors=4, seed=seed)
                if style.layout != "row":
                    spec = (replace(spec, width=30.0, depth=26.0, floors=24) if style.layout == "glass"
                            else replace(spec, width=16.0, depth=18.0, floors=8))
                    build_building(spec)
                    _fresh_scene()
                    plan = replace(plan_building(spec), parts=(), quads=())
                else:
                    plan = plan_building(spec)
                told = Validation(name, None, tuple((0.0, most) for _, most in size_ranges(plan)), OPEN)
                self.assertIsNone(built_problem(build_building(spec, plan=plan), told, style.triangle_ceiling),
                                  (name, seed))

    def test_row_buildings_stay_inside_side_planes(self):
        for name in ("brownstone", "tenement", "storefront"):
            for seed in range(6):
                _fresh_scene()
                spec = BuildingSpec(archetype=name, width=9.0, depth=16, floors=5, seed=seed)
                for o in build_building(spec):
                    xs = [v.co.x for v in o.data.vertices]
                    self.assertGreaterEqual(min(xs), -4.5 - 1e-4, (name, seed, o.name))
                    self.assertLessEqual(max(xs), 4.5 + 1e-4, (name, seed, o.name))

    def test_blank_sides_are_cut_and_every_solid_of_a_roof_is_closed(self):
        """A side wall has its relief, on a tall building and a low one; a part of the roof has no open
        edge, which the joined objects cannot show because railings are open."""
        for name in ("brownstone", "tenement", "storefront"):
            for floors in (3, 9):
                _fresh_scene()
                plan = plan_building(BuildingSpec(name, 9, 16, floors, 5))
                facade = next(o for o in build_building(plan.spec, plan=plan) if o.name == "Facade")
                sunk = [p for p in facade.data.polygons if abs(p.normal.x) > 0.99
                        and abs(abs(p.center.x) - 4.5 + RELIEF) < 1e-3]
                self.assertGreaterEqual(len(sunk), 2, plan.spec)
                for solid in plan.solids:
                    if solid.tag != "tank":     # its hoops are bands without an inside
                        sides = Counter(e for f in solid.mesh.faces for e in zip(f, (*f[1:], f[0])))
                        self.assertTrue(all(sides[b, a] == n for (a, b), n in sides.items()), (plan.spec, solid.tag))

    def test_glass_tower_is_built_from_shared_modules(self):
        """The curtain wall is lines the length of a wall, not geometry per window: more
        storeys add fewer triangles than the module cells they add, or, on a plan with more
        than four walls (a slot, a notch, cut corners), than one quad a cell. Both heights
        have one plant floor."""
        width, depth, bay = 30, 28, STYLES["glass_tower"].bay_width
        cells = 19 * 2 * (width + depth) / bay
        for seed in range(8):
            counts = []
            for floors in (20, 39):
                _fresh_scene()
                spec = BuildingSpec("glass_tower", width, depth, floors, seed)
                plan = plan_building(spec)
                self.assertEqual(len(plan.mechanical), 1)
                counts.append(sum(triangle_counts(build_building(spec, plan=plan)).values()))
            v = plan.variants
            plain = v.corner == "square" and v.massing not in ("notch", "slot")
            self.assertLess(counts[1] - counts[0], cells if plain else 2 * cells, (seed, counts))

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
        self.assertIn("Ironwork", [o.name for o in objs])
        path = os.path.join(temp_dir(self), "e.glb")
        export_glb(path, objs)
        with open(path, "rb") as f:
            f.read(12)
            chunk_len, _ = struct.unpack("<II", f.read(8))
            doc = json.loads(f.read(chunk_len))
        metal = next(m for m in doc["materials"] if m["name"] == "CityGen_metal")
        self.assertTrue(metal.get("doubleSided"))

    def test_every_street_part_builds(self):
        """Each shop layout, awning, railing, surround, cornice and part of the roof becomes a mesh:
        the faces of each object are the plan's, none lost."""
        for name, options in (("storefront", {"awnings": ("open", "closed", "shallow")}),
                              ("tenement", {"shops_chance": 1.0, "shutter_chance": 0.5}), ("brownstone", {})):
            with mock.patch.dict(STYLES, {name: replace(STYLES[name], **options)}):
                for seed in range(6):
                    _fresh_scene()
                    plan = plan_building(BuildingSpec(name, 9, 14, 3, seed))
                    built = {o.name: len(o.data.polygons) for o in build_building(plan.spec, plan=plan)}
                    want = {}
                    for q in plan.quads:
                        want[ROLE_NAMES[q.role]] = want.get(ROLE_NAMES[q.role], 0) + 1
                    for b in plan.parts:
                        if b.role not in SOLID_ROLES:
                            want[ROLE_NAMES[b.role]] = want.get(ROLE_NAMES[b.role], 0) + len(b.faces or range(6))
                    for role in (role for solid in plan.solids for role in solid.mesh.roles):
                        want[ROLE_NAMES[role]] = want.get(ROLE_NAMES[role], 0) + 1
                    for role, count in want.items():
                        self.assertEqual(built[role], count, (plan.spec, role))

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
        roles = {"roof"}
        for seed in (1, 2):
            roles |= {o.name.partition(".")[0] for o in build_building(BuildingSpec("brownstone", seed=seed))}
        names = sorted(m.name for m in bpy.data.materials if m.name.startswith("CityGen_"))
        self.assertEqual(len(names), len(roles), names)   # one a role, no .001 copies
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
        path = os.path.join(temp_dir(self), "b.glb")
        export_glb(path, objs)
        with open(path, "rb") as f:
            magic, version, length = struct.unpack("<4sII", f.read(12))
            chunk_len, chunk_type = struct.unpack("<II", f.read(8))
            doc = json.loads(f.read(chunk_len))
        self.assertEqual(magic, b"glTF")
        self.assertEqual(version, 2)
        self.assertEqual(length, os.path.getsize(path))
        self.assertEqual({m["name"] for m in doc["meshes"]}, {o.name for o in objs})
        self.assertLessEqual({"Facade", "Base", "Trim", "Frame", "Glass", "Door", "Ironwork", "Brick"},
                             {m["name"] for m in doc["meshes"]})
        self.assertEqual(len(doc["materials"]), len(objs) + 1)   # one a mesh, and the roof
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
            path = os.path.join(temp_dir(self), "b.glb")
            export_glb(path, build_building(plan.spec))
            colors = plan_to_dict(plan)["colors"]
            found = colors_by_material(path)
            self.assertIn("CityGen_roof", {material for _, material in found}, name)
            for (mesh, material), rgbs in found.items():
                want = hex_to_linear(colors[material.removeprefix("CityGen_")])
                self.assertEqual(rgbs, {tuple(round(c, 3) for c in want)},
                                 (name, mesh, material))

class PreviewTests(unittest.TestCase):
    def setUp(self):
        _fresh_scene()

    def test_preview_renders_on_either_device(self):
        objs = build_building(BuildingSpec(archetype="deco_setback", floors=8, seed=4))
        for device in ("CPU", "GPU"):
            path = os.path.join(OUT, f"deco_{device.lower()}.png")
            used = render_preview(path, objs, width=320, height=240, samples=8, device=device)
            self.assertTrue(os.path.exists(path))
            self.assertGreater(os.path.getsize(path), 1000)
            self.assertEqual(used.engine, "cycles" if device == "CPU" else used.engine)
            self.assertIn(used.device, ("CPU", "GPU"))
            # reuse the same objects; the helper removes its own temporary objects
            self.assertTrue(all(o.name in bpy.data.objects for o in objs))

    def test_every_archetype_previews(self):
        for name in STYLES:
            _fresh_scene()
            objs = build_building(BuildingSpec(archetype=name, floors=5, seed=11))
            path = os.path.join(OUT, f"{name}.png")
            render_preview(path, objs, width=480, height=360, samples=16)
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
            panel = bpy.context.scene.city_gen
            for name in ("glass_tower", "brownstone"):
                panel.archetype = name
                self.assertEqual((panel.width, panel.depth, panel.floors), STYLES[name].typical_lot)
        finally:
            addon.unregister()
        self.assertFalse(hasattr(bpy.types.Scene, "city_gen"))


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
