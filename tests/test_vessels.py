"""Tests for the vessels family. Run inside Blender:

    blender -b --factory-startup -P tests/test_vessels.py

The plans, sidecar and seed sweep are in tests/pure_vessels.py. Exit code 0 means every test
passed. Previews land in tests/out/.
"""
import json
import math
import os
import struct
import sys
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import bmesh  # noqa: E402
import bpy  # noqa: E402

from core.built import built_problem  # noqa: E402
from core.export import export_glb, triangle_counts  # noqa: E402
from core.materials import COLOR_ATTR  # noqa: E402
from core.preview import render_preview  # noqa: E402
from core.rules import Validation  # noqa: E402
from families.vessels.build import PREFIX, build_vessel  # noqa: E402
from families.vessels.kinds import FORMS, KINDS  # noqa: E402
from families.vessels.plan import pick_variants, plan_vessel, triangles  # noqa: E402
from families.vessels.rules import size_ranges  # noqa: E402
from families.vessels.spec import VesselSpec  # noqa: E402
from tests.pure_vessels import handled  # noqa: E402
from tests.levels import built_problem_of  # noqa: E402
from tests.temp import temp_dir  # noqa: E402

OUT = os.path.join(ROOT, "tests", "out")
os.makedirs(OUT, exist_ok=True)


def _fresh_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def _closed(obj) -> tuple[int, float]:
    """(non-manifold edges, signed volume) of a mesh object, in its own space."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    open_edges = sum(not e.is_manifold for e in bm.edges)
    bm.normal_update()
    volume = bm.calc_volume(signed=True)
    bm.free()
    return open_edges, volume


def _cavity_radius(plan, z: float) -> float | None:
    """The inner wall's radius at height z (between the floor and the rim), from the
    resolved outline: the cavity a handle must never reach into."""
    pts = plan.profile.outline
    top = max(range(len(pts)), key=lambda i: (pts[i].z, -i))
    inner = [(p.r, p.z) for p in pts[top:]]
    for a, b in zip(inner, inner[1:]):
        if min(a[1], b[1]) <= z <= max(a[1], b[1]) and a[1] != b[1]:
            return a[0] + (b[0] - a[0]) * (z - a[1]) / (b[1] - a[1])
    return None


class BuildTests(unittest.TestCase):
    def setUp(self):
        _fresh_scene()

    def test_every_handle_on_every_form_joins_as_one_closed_surface(self):
        """One closed, outward mesh that holds more than the body alone, and the handle never
        reaches into the cup."""
        for form, shape in handled():
            for seed in range(4):
                _fresh_scene()
                spec = VesselSpec(form=form, seed=seed, handle=shape)
                plan = plan_vessel(spec)
                cup = build_vessel(spec, plan)[0]
                open_edges, volume = _closed(cup)
                where = (form, shape, seed)
                self.assertEqual(open_edges, 0, where)
                from families.vessels.profile import solid_volume
                self.assertGreater(volume, solid_volume(plan.profile) * 1.01, where)
                for vert in cup.data.vertices:
                    co = vert.co
                    if plan.dims.floor_z + 0.001 < co.z < plan.dims.height - 0.004:
                        inner = _cavity_radius(plan, co.z)
                        if inner is not None:
                            self.assertGreater(math.hypot(co.x, co.y), inner - 2e-4,
                                               (*where, tuple(co)))

    def test_mug_679_has_no_sliver_where_its_handle_joins(self):
        """The smallest join a seed has made: its built mesh passes what each export is held to."""
        spec = VesselSpec(form="mug", seed=679)
        plan = plan_vessel(spec)
        _fresh_scene()
        checks = Validation("cup", None, size_ranges(plan))
        self.assertIsNone(built_problem(build_vessel(spec, plan), checks, KINDS["cup"].triangle_ceiling))

    def test_plain_cups_are_closed_and_on_the_ground(self):
        for form in FORMS:
            for seed in range(4):
                _fresh_scene()
                plan = plan_vessel(VesselSpec(form=form, seed=seed))
                objs = build_vessel(plan.spec, plan)
                told = Validation("cup", None, size_ranges(plan))
                self.assertIsNone(built_problem(objs, told, KINDS["cup"].triangle_ceiling), (form, seed))
                lowest = min((o.matrix_world @ v.co).z for o in objs for v in o.data.vertices)
                self.assertAlmostEqual(lowest, 0.0, places=6)

    def test_cup_stands_on_its_saucer(self):
        spec = VesselSpec(form="espresso", seed=2, saucer=True)
        plan = plan_vessel(spec)
        cup, saucer = build_vessel(spec, plan)
        self.assertEqual((cup.name, saucer.name), ("Cup", "Saucer"))
        self.assertEqual(tuple(saucer.location), (0.0, 0.0, 0.0))
        self.assertAlmostEqual(cup.location.z, plan.rest_height)
        self.assertAlmostEqual(min(v.co.z for v in cup.data.vertices), 0.0, places=6)
        top = max(v.co.z for v in saucer.data.vertices
                  if math.hypot(v.co.x, v.co.y) < plan.dims.resting_radius)
        self.assertAlmostEqual(top, plan.rest_height, places=5)

    def test_sharp_rings_survive_the_join(self):
        """A rolled rim's crease is a sharp ring; joining the handle must keep it."""
        for seed in range(200):
            spec = VesselSpec(form="mug", seed=seed)
            if pick_variants(spec).rim == "rolled":
                break
        cup = build_vessel(spec)[0]
        sharp = sum(e.use_edge_sharp for e in cup.data.edges)
        self.assertGreaterEqual(sharp, 40)

    def test_objects_materials_and_colours(self):
        a = build_vessel(VesselSpec(form="mug", seed=1, material="ceramic"))
        b = build_vessel(VesselSpec(form="goblet", seed=2, material="metal"))
        c = build_vessel(VesselSpec(form="mug", seed=5, material="ceramic"))
        names = sorted(m.name for m in bpy.data.materials if m.name.startswith(PREFIX))
        self.assertEqual(names, ["Vessel_ceramic", "Vessel_metal"])
        for obj in (*a, *b, *c):
            self.assertEqual(len(obj.data.materials), 1, obj.name)
            self.assertIn(COLOR_ATTR, obj.data.color_attributes)
            self.assertIn("UVMap", obj.data.uv_layers)
            self.assertEqual(obj["vessel_gen_kind"], "cup")

    def test_heaviest_spec_stays_under_the_ceiling(self):
        """Every form with every handle and every feature, and a saucer where it takes one.
        Reaching the ceiling means optimising, never trimming the shape."""
        ceiling = KINDS["cup"].triangle_ceiling
        for form_name, form in FORMS.items():
            options = [{"handle": h} for h in sorted(set(form.handles))] + [{"feature": f} for f in form.features]
            for option in options:
                for seed in range(3):
                    _fresh_scene()
                    spec = VesselSpec(form=form_name, seed=seed, saucer=True if form.saucer else None, **option)
                    total = sum(triangle_counts(build_vessel(spec)).values())
                    self.assertEqual(total, triangles(plan_vessel(spec)))
                    self.assertLess(total, ceiling, (form_name, option, seed, total))

    def test_every_level_of_every_form_passes_what_an_export_is_held_to(self):
        for kind, row in KINDS.items():
            for form in row.rows:
                self.assertIsNone(built_problem_of("vessels", "--kind", kind, "--form", form, "--seed", "5"), (kind, form))

    def test_time_budget(self):
        for form in FORMS:
            _fresh_scene()
            start = time.time()
            build_vessel(VesselSpec(form=form, seed=9))
            self.assertLess(time.time() - start, 3.0, form)

    def test_glb_structure(self):
        objs = build_vessel(VesselSpec(form="teacup", seed=4, saucer=True))
        path = os.path.join(temp_dir(self), "c.glb")
        export_glb(path, objs)
        with open(path, "rb") as f:
            magic, version, length = struct.unpack("<4sII", f.read(12))
            chunk_len, _ = struct.unpack("<II", f.read(8))
            doc = json.loads(f.read(chunk_len))
        self.assertEqual((magic, version, length), (b"glTF", 2, os.path.getsize(path)))
        nodes = {n["name"]: n for n in doc["nodes"]}
        self.assertEqual(set(nodes), {"Cup", "Saucer"})
        self.assertGreater(nodes["Cup"]["translation"][1], 0.0)    # glTF is Y up
        for mesh in doc["meshes"]:
            for prim in mesh["primitives"]:
                for attr in ("POSITION", "NORMAL", "TEXCOORD_0", "COLOR_0"):
                    self.assertIn(attr, prim["attributes"], mesh["name"])


class PreviewTests(unittest.TestCase):
    def test_every_form_previews(self):
        for form in FORMS:
            _fresh_scene()
            objs = build_vessel(VesselSpec(form=form, seed=11))
            path = os.path.join(OUT, f"vessel_{form}.png")
            render_preview(path, objs, width=320, height=240, samples=8, ground_size=3)
            self.assertTrue(os.path.exists(path), form)


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
