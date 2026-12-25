"""Tests for the trees family. Run inside Blender:

    blender -b --factory-startup -P tests/test_trees.py

The plans, rules, sidecar and seed sweep are in tests/pure_trees.py. Exit code 0 means every test
passed. Previews land in tests/out/.
"""
import os
import sys
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import bpy  # noqa: E402

from core.built import built_problem  # noqa: E402
from core.export import export_glb, triangle_counts  # noqa: E402
from core.preview import render_preview  # noqa: E402
from core.rules import Validation  # noqa: E402
from families.trees import OPEN  # noqa: E402
from families.trees.build import build_tree  # noqa: E402
from families.trees.kinds import FORMS, KINDS  # noqa: E402
from families.trees.plan import plan_tree  # noqa: E402
from families.trees.rules import size_ranges  # noqa: E402
from families.trees.spec import TreeSpec  # noqa: E402
from tests.glb import read_glb  # noqa: E402
from tests.temp import temp_dir  # noqa: E402

OUT = os.path.join(ROOT, "tests", "out")
CEILING = KINDS["london_plane"].triangle_ceiling


def _fresh_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


class BuildTests(unittest.TestCase):
    def setUp(self):
        _fresh_scene()

    def test_built_trees_keep_the_rules_of_every_asset(self):
        for form in FORMS:
            _fresh_scene()
            plan = plan_tree(TreeSpec(seed=2, form=form))
            objects = build_tree(plan.spec, plan)
            told = Validation(plan.spec.kind, None, size_ranges(plan), OPEN)
            self.assertIsNone(built_problem(objects, told, CEILING), form)

    def test_objects_and_materials(self):
        leafy, bare = build_tree(TreeSpec(seed=1)), build_tree(TreeSpec(seed=2, foliage="bare"))
        self.assertEqual([[m.name for m in o.data.materials] for o in leafy], [["Tree_bark"], ["Tree_leaves"]])
        self.assertEqual([m.name for m in bare[0].data.materials], ["Tree_bark"])
        self.assertEqual(len(bare), 1)
        for obj in (*leafy, *bare):
            self.assertEqual(tuple(obj.location), (0.0, 0.0, 0.0))
            self.assertEqual(obj["tree_gen_kind"], "london_plane")

    def test_a_blend_has_the_normals_of_its_surface(self):
        """They reach the mesh, and every other point keeps those of its faces."""
        plan = plan_tree(TreeSpec(seed=1, foliage="bare"))
        _, _, normals = plan.wood()
        bark = build_tree(plan.spec, plan)[0]
        off = 0
        for loop, normal in zip(bark.data.loops, bark.data.corner_normals):
            wanted = normals.get(loop.vertex_index)
            if wanted:
                off += normal.vector.dot(wanted) < 0.99
        self.assertEqual(off, 0)

    def test_the_heaviest_tree_stays_under_the_ceiling(self):
        """The thickest trunk with every form. Reaching the ceiling means optimising, never trimming the shape."""
        for form in FORMS:
            _fresh_scene()
            total = sum(triangle_counts(build_tree(TreeSpec(seed=5, form=form, dbh=0.9))).values())
            self.assertLess(total, CEILING, (form, total))

    def test_time_budget(self):
        start = time.time()
        build_tree(TreeSpec(seed=3))
        self.assertLess(time.time() - start, 40.0)

    def test_glb_structure(self):
        path = os.path.join(temp_dir(self), "t.glb")
        export_glb(path, build_tree(TreeSpec(seed=0)))
        doc = read_glb(path)[0]
        self.assertEqual({n["name"] for n in doc["nodes"]}, {"Bark", "Leaves"})
        materials = {m["name"]: m for m in doc["materials"]}
        self.assertEqual(set(materials), {"Tree_bark", "Tree_leaves"})
        self.assertTrue(materials["Tree_leaves"]["doubleSided"])
        for mesh in doc["meshes"]:
            for prim in mesh["primitives"]:
                for attr in ("POSITION", "NORMAL", "TEXCOORD_0", "COLOR_0"):
                    self.assertIn(attr, prim["attributes"], mesh["name"])


class PreviewTests(unittest.TestCase):
    def test_a_tree_previews(self):
        _fresh_scene()
        path = os.path.join(OUT, "tree_london_plane.png")
        render_preview(path, build_tree(TreeSpec(seed=3)), width=320, height=240, samples=8)
        self.assertTrue(os.path.exists(path))


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
