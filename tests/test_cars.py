"""Tests for the cars family. Run inside Blender:

    blender -b --factory-startup -P tests/test_cars.py

The plans, sidecar and seed sweep are in tests/pure_cars.py. Exit code 0 means every test
passed. Previews land in tests/out/.
"""
import json
import os
import struct
import sys
import tempfile
import time
import unittest
from dataclasses import replace
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import bmesh  # noqa: E402
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402

from core.export import export_glb, triangle_counts  # noqa: E402
from core.materials import COLOR_ATTR, hex_to_linear  # noqa: E402
from core.preview import render_preview  # noqa: E402
from families.cars.build import build_car, build_shell  # noqa: E402
from families.cars.kinds import KINDS  # noqa: E402
from families.cars.mesh import triangles  # noqa: E402
from families.cars.plan import ROLES, plan_car, plan_to_dict  # noqa: E402
from families.cars.spec import WHEEL_STYLES, CarSpec  # noqa: E402
from tests.glb import colors_by_material  # noqa: E402

OUT = os.path.join(ROOT, "tests", "out")
os.makedirs(OUT, exist_ok=True)
WHEELS = ("Wheel_FL", "Wheel_FR", "Wheel_RL", "Wheel_RR")
TOL = 1e-4


def _fresh_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def _world_verts(obj):
    return [obj.matrix_world @ v.co for v in obj.data.vertices]


class GeometryTests(unittest.TestCase):
    def setUp(self):
        _fresh_scene()

    def test_every_kind_builds_its_objects(self):
        for kind in KINDS:
            for seed in range(3):
                _fresh_scene()
                plan = plan_car(CarSpec(kind, seed))
                objs = build_car(plan.spec, plan=plan)
                names = [o.name for o in objs]
                self.assertEqual(names[-4:], list(WHEELS), kind)
                for need in ("Body", "Glass", "Trim", "HeadLights", "TailLights", "Underside"):
                    self.assertIn(need, names, (kind, seed))
                for o in objs:
                    self.assertTrue(o.get("car_gen"), o.name)
                    self.assertEqual(o.get("car_gen_kind"), kind)
                    self.assertEqual(len(o.data.uv_layers), 1, o.name)
                    self.assertIn(COLOR_ATTR, o.data.color_attributes, o.name)
                for o in objs[:-4]:
                    self.assertEqual(len(o.data.materials), 1, o.name)
                    self.assertTrue(o.data.materials[0].name.startswith("CarGen_"), o.name)
                for o in objs[-4:]:
                    self.assertEqual([m.name for m in o.data.materials],
                                     ["CarGen_tyre", "CarGen_rim"])

    def test_build_is_deterministic(self):
        def fingerprint():
            _fresh_scene()
            objs = build_car(CarSpec("hatchback", 4))
            return [(o.name, len(o.data.vertices), len(o.data.polygons), tuple(o.location),
                     round(sum(v.co.x + 2 * v.co.y + 3 * v.co.z for v in o.data.vertices), 5))
                    for o in objs]
        self.assertEqual(fingerprint(), fingerprint())

    def test_cut_shell_is_closed_and_outward(self):
        for kind in KINDS:
            for seed in (0, 1, 8):    # hatchback 8 once broke a one-pass boolean
                _fresh_scene()
                plan = plan_car(CarSpec(kind, seed))
                coll = bpy.data.collections.new("t")
                bpy.context.scene.collection.children.link(coll)
                obj = build_shell(plan, coll)
                self.assertEqual(obj["skipped_cuts"], 0, (kind, seed))
                bm = bmesh.new()
                bm.from_mesh(obj.data)
                self.assertTrue(all(e.is_manifold for e in bm.edges), (kind, seed))
                self.assertGreater(bm.calc_volume(signed=True), 2.0, (kind, seed))
                smallest = min(f.calc_area() for f in bm.faces)
                self.assertGreater(smallest, 1e-7, (kind, seed))
                bm.free()

    def _shell_tree(self, plan):
        return BVHTree.FromPolygons([Vector(v) for v in plan.shell.verts],
                                    [list(f) for f in plan.shell.faces])

    def test_glass_is_framed_and_set_in(self):
        """All glass lies below the body's surface and none of it is folded over; a bright
        frame, where the seed fits one, is Chrome beside the side windows."""
        every = replace(KINDS["sedan"], options=dict.fromkeys(KINDS["sedan"].options, 1.0))
        cases = [(name, kind, seed) for name, kind in KINDS.items() for seed in range(3)]
        cases += [("sedan", every, seed) for seed in range(4)]
        for name, kind, seed in cases:
            _fresh_scene()
            with mock.patch.dict(KINDS, {name: kind}):
                plan = plan_car(CarSpec(name, seed))
            objs = {o.name: o for o in build_car(plan.spec, plan=plan)}
            tree = self._shell_tree(plan)
            for p in objs["Glass"].data.polygons:
                if p.area < 1e-5:
                    continue
                near, normal, _, _ = tree.find_nearest(p.center)
                depth = (near - p.center).dot(normal)
                self.assertGreater(depth, 0.003, (name, seed, tuple(p.center)))
                self.assertLess(depth, 0.012, (name, seed, tuple(p.center)))
                self.assertGreater(p.normal.dot(normal), 0.7, (name, seed, tuple(p.center)))
            if "window_chrome" in plan.variants.options:
                belt = plan.layout.belt.at(0.0)
                self.assertTrue(any(p.center.z > belt - 0.02 and abs(p.center.x) > 0.4
                                    for p in objs["Chrome"].data.polygons), (name, seed))

    def test_no_daylight_through_the_wheel_wells(self):
        """Looking along an axle through the gap beside a tyre, something stops the eye."""
        for kind in KINDS:
            _fresh_scene()
            plan = plan_car(CarSpec(kind, 1))
            objs = build_car(plan.spec, plan=plan)
            under = next(o for o in objs if o.name == "Underside")
            for w in plan.wheels[::2]:
                top = max(v[2] for v in plan.cutters[0 if w.steers else 1].verts)
                gap = 0.5 * (w.radius + (top - w.radius))
                for side in (-1, 1):
                    start = Vector((3.0, w.hub[1] + side * gap, w.radius))
                    self.assertTrue(under.ray_cast(start, Vector((-1, 0, 0)))[0], (kind, w.name))

    def test_ground_wheels_and_hubs(self):
        for kind in KINDS:
            for seed in range(3):
                _fresh_scene()
                plan = plan_car(CarSpec(kind, seed))
                objs = build_car(plan.spec, plan=plan)
                by_name = {o.name: o for o in objs}
                body_half = max(abs(v.co.x) for v in by_name["Body"].data.vertices)
                for w in plan.wheels:
                    o = by_name[w.name]
                    self.assertLess((o.location - Vector(w.hub)).length, 1e-5, w.name)
                    zs = [p.z for p in _world_verts(o)]
                    self.assertAlmostEqual(min(zs), 0.0, delta=TOL, msg=(kind, w.name))
                    xs = [abs(p.x) for p in _world_verts(o)]
                    self.assertLess(max(xs), body_half, (kind, w.name))
                for o in objs[:-4]:
                    self.assertGreater(min(p.z for p in _world_verts(o)), 0.05, (kind, o.name))

    def test_dimensions_match_the_mesh(self):
        for kind in KINDS:
            _fresh_scene()
            plan = plan_car(CarSpec(kind, 1))
            objs = build_car(plan.spec, plan=plan)
            pts = [p for o in objs for p in _world_verts(o)]
            d = plan.dims
            self.assertAlmostEqual(max(p.y for p in pts) - min(p.y for p in pts), d.length,
                                   delta=1e-3, msg=kind)
            self.assertAlmostEqual(max(p.z for p in pts), d.height, delta=1e-3, msg=kind)
            coll = bpy.data.collections.new("t")
            bpy.context.scene.collection.children.link(coll)
            shell_w = 2 * max(abs(v.co.x) for v in build_shell(plan, coll).data.vertices)
            self.assertLessEqual(shell_w, d.width + 1e-3, kind)       # flares may stand out
            self.assertLessEqual(d.width, shell_w + 0.06, kind)
            self.assertAlmostEqual(max(abs(p.x) for p in pts),
                                   plan_to_dict(plan)["width_with_mirrors"] / 2, delta=0.02)

    def test_built_body_is_symmetric(self):
        for kind in KINDS:
            _fresh_scene()
            objs = build_car(CarSpec(kind, 5))
            for o in objs[:-4]:
                if o.name == "Chrome":
                    continue       # holds the one-sided exhaust
                # the boolean may triangulate the two sides differently, so compare
                # each vertex's mirror image with the surface, not with the vertices
                verts = [v.co.copy() for v in o.data.vertices]
                tree = BVHTree.FromPolygons(verts, [p.vertices[:] for p in o.data.polygons])
                worst = max(tree.find_nearest(Vector((-v.x, v.y, v.z)))[3] for v in verts)
                self.assertLess(worst, 2e-3, (kind, o.name))

    def test_heaviest_spec_stays_under_the_ceiling(self):
        """Every roofline with the heaviest wheel style, over a few seeds. Reaching the
        ceiling means the car needs optimising, not a shape trimmed to fit."""
        for name, kind in KINDS.items():
            wheels = max(WHEEL_STYLES, key=lambda w: triangles(
                plan_car(CarSpec(name, 0, wheels=w)).wheel_mesh))
            for roof in sorted(set(kind.roofs)):
                for seed in range(3):
                    _fresh_scene()
                    tris = triangle_counts(build_car(CarSpec(name, seed, roof=roof, wheels=wheels)))
                    self.assertLess(sum(tris.values()), kind.triangle_ceiling,
                                    (name, roof, seed, tris))

    def test_materials_shared_between_cars(self):
        a = build_car(CarSpec("sedan", 1))
        b = build_car(CarSpec("suv", 2))
        names = sorted(m.name for m in bpy.data.materials if m.name.startswith("CarGen_"))
        self.assertTrue(all("." not in n for n in names), names)
        self.assertEqual(len(names), len(set(names)))
        used = {m.name for o in (*a, *b) for m in o.data.materials}
        self.assertEqual(used, set(names))
        self.assertTrue(set(names) <= {f"CarGen_{r}" for r in (*ROLES, "tyre", "rim")})

    def test_time_budget(self):
        for kind in KINDS:
            _fresh_scene()
            start = time.time()
            build_car(CarSpec(kind, 9))
            self.assertLess(time.time() - start, 10.0, kind)

    def test_glb_structure(self):
        objs = build_car(CarSpec("coupe", 2))
        path = os.path.join(tempfile.mkdtemp(prefix="cargen_"), "c.glb")
        export_glb(path, objs)
        with open(path, "rb") as f:
            magic, version, length = struct.unpack("<4sII", f.read(12))
            chunk_len, _ = struct.unpack("<II", f.read(8))
            doc = json.loads(f.read(chunk_len))
        self.assertEqual(magic, b"glTF")
        self.assertEqual(version, 2)
        self.assertEqual(length, os.path.getsize(path))
        nodes = {n["name"]: n for n in doc["nodes"]}
        self.assertEqual(set(nodes), {o.name for o in objs})
        for w in WHEELS:
            self.assertGreater(abs(nodes[w]["translation"][0]), 0.5, w)
        self.assertTrue(all(m["name"].startswith("CarGen_") for m in doc["materials"]))
        for mesh in doc["meshes"]:
            for prim in mesh["primitives"]:
                for attr in ("POSITION", "NORMAL", "TEXCOORD_0", "COLOR_0"):
                    self.assertIn(attr, prim["attributes"], mesh["name"])
        wheel_mesh = doc["meshes"][nodes["Wheel_FL"]["mesh"]]
        self.assertEqual(len(wheel_mesh["primitives"]), 2)   # tyre and rim

    def test_glb_carries_every_role_colour(self):
        """COLOR_0 of each primitive is the sidecar's colour for its role. The rim, a second
        material slot, also holds the dark recess where the wheel style has one."""
        recessed = set()
        for i, style in enumerate(WHEEL_STYLES):
            _fresh_scene()
            plan = plan_car(CarSpec(list(KINDS)[i % len(KINDS)], 3, wheels=style))
            path = os.path.join(tempfile.mkdtemp(prefix="cargen_"), "c.glb")
            export_glb(path, build_car(plan.spec, plan=plan))
            rgb = {role: tuple(round(c, 3) for c in hex_to_linear(h))
                   for role, h in plan_to_dict(plan)["colors"].items()}
            found = colors_by_material(path)
            self.assertEqual({mesh for mesh, material in found if material == "CarGen_rim"},
                             {"WheelLeft", "WheelRight"})
            for (mesh, material), rgbs in found.items():
                role = material.removeprefix("CarGen_")
                want = {rgb[role]}
                if role == "rim" and "rim_recess" in plan.wheel_mesh.roles:
                    want.add(rgb["rim_recess"])
                    recessed.add(style)
                self.assertEqual(rgbs, want, (style, mesh, material))
        self.assertTrue(recessed, "no wheel style has a recess: the test lost its case")


class PreviewTests(unittest.TestCase):
    def test_every_kind_previews(self):
        for kind in KINDS:
            _fresh_scene()
            objs = build_car(CarSpec(kind, 11))
            path = os.path.join(OUT, f"car_{kind}.png")
            render_preview(path, objs, width=480, height=320, samples=16)
            self.assertTrue(os.path.exists(path), kind)


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
