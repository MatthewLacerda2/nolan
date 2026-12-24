"""Tests for a vessel's profile (families/vessels/profile.py) turned into a Blender mesh by
core/objects.py. Run inside Blender:

    blender -b --factory-startup -P tests/test_vessels_profile.py

The profile and its solid are in tests/pure_vessels_profile.py. Exit code 0 means every test
passed.
"""
import math
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import bmesh  # noqa: E402
import bpy  # noqa: E402

from core.mesh import FULL, Detail  # noqa: E402
from core.objects import mesh_object  # noqa: E402
from families.vessels.profile import SEGMENTS, Point, Profile, solid, solid_volume  # noqa: E402
from tests.pure_vessels_profile import PROFILES  # noqa: E402


def _fresh_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def _bmesh(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    return bm


class BuildTests(unittest.TestCase):
    def setUp(self):
        _fresh_scene()

    def test_closed_manifold_outward_and_on_the_ground(self):
        cases = [(name, profile, FULL) for name, profile in PROFILES.items()]
        cases += [  # the edges: fewest segments, fillets clamped, the coarsest arcs
            ("goblet-3", PROFILES["goblet"], Detail(3 / SEGMENTS)),
            ("clamped", Profile(outer=(Point(0, 0), Point(0.04, 0, round=1), Point(0.04, 0.09, round=1)),
                                wall=0.003), Detail(16 / SEGMENTS)),
            ("coarse", Profile(outer=(Point(0, 0), Point(0.04, 0, round=0.01), Point(0.04, 0.09, round=0.0015)),
                               wall=0.003, arc_step=math.pi / 2), Detail(8 / SEGMENTS)),
        ]
        for name, profile, detail in cases:
            obj = mesh_object(name, solid(profile, detail=detail), smooth=True)
            bm = _bmesh(obj)
            self.assertTrue(all(e.is_manifold for e in bm.edges), name)
            self.assertTrue(all(v.is_manifold for v in bm.verts), name)
            self.assertGreaterEqual(min(v.co.z for v in bm.verts), -1e-9, name)
            before = [f.normal.copy() for f in bm.faces]
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            flipped = sum(1 for f, n in zip(bm.faces, before) if f.normal.dot(n) < 0)
            self.assertEqual(flipped, 0, f"{name}: faces wound inward")
            self.assertGreater(bm.calc_volume(signed=True), 0, name)
            bm.free()

    def test_volume_matches_the_solid_of_revolution(self):
        for name, profile in PROFILES.items():
            obj = mesh_object(name, solid(profile), smooth=True)
            bm = _bmesh(obj)
            mesh_v, exact = bm.calc_volume(signed=True), solid_volume(profile)
            bm.free()
            self.assertAlmostEqual(mesh_v / exact, 1.0, delta=0.03, msg=name)

    def test_uv_map_and_sharp_edges_reach_blender(self):
        cup = Profile(outer=(Point(0, 0), Point(0.04, 0), Point(0.04, 0.09, round=0.0015)), wall=0.003)
        mesh = solid(cup)
        obj = mesh_object("Cup", mesh, smooth=True)
        me = obj.data
        self.assertEqual(len(me.uv_layers), 1)
        self.assertEqual(len(me.polygons), len(mesh.faces))
        layer = me.uv_layers[0].data
        for poly, uvs in zip(me.polygons, mesh.uvs):
            for li, uv in zip(poly.loop_indices, uvs):
                self.assertAlmostEqual(layer[li].uv[0], uv[0], places=5)
                self.assertAlmostEqual(layer[li].uv[1], uv[1], places=5)
        sharp = me.attributes["sharp_edge"].data
        self.assertEqual(sum(1 for s in sharp if s.value), len(mesh.sharp))
        self.assertTrue(all(p.use_smooth for p in me.polygons))

    def test_deterministic_mesh(self):
        a = mesh_object("A", solid(PROFILES["goblet"]))
        b = mesh_object("B", solid(PROFILES["goblet"]))
        self.assertEqual([tuple(v.co) for v in a.data.vertices], [tuple(v.co) for v in b.data.vertices])

if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
