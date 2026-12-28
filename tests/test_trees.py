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
from core.export import export_glb  # noqa: E402
from core.preview import render_preview  # noqa: E402
from core.rules import Validation  # noqa: E402
from families.trees import OPEN  # noqa: E402
from families.trees.build import build_tree  # noqa: E402
from families.trees.kinds import KINDS  # noqa: E402
from families.trees.palms.kinds import PALMS  # noqa: E402
from families.trees.recipes import recipe_of, spec_of  # noqa: E402
from families.trees.plan import plan_tree  # noqa: E402
from families.trees.rules import size_ranges  # noqa: E402
from families.trees.spec import TreeSpec  # noqa: E402
from tests.glb import read_glb  # noqa: E402
from tests.levels import built_problem_of  # noqa: E402
from tests.temp import temp_dir  # noqa: E402
from tests.test_repeat import differing  # noqa: E402
from tools import generate  # noqa: E402

OUT = os.path.join(ROOT, "tests", "out")


def _fresh_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


class BuildTests(unittest.TestCase):
    def setUp(self):
        _fresh_scene()

    def test_the_heaviest_trees_keep_the_rules_of_every_asset(self):
        """The thickest trunk of every species and form, in the park and the street by turns: whole, sized as told, and under the ceiling. Reaching the
        ceiling means optimising, never trimming the shape."""
        for kind, species in KINDS.items():
            for k, form in enumerate(species.forms):
                _fresh_scene()
                plan = plan_tree(TreeSpec(kind, 5, form=form, dbh=species.dbh[1], site=("park", "street")[k % 2]))
                objects = build_tree(plan.spec, plan)
                told = Validation(kind, None, size_ranges(plan), OPEN)
                self.assertIsNone(built_problem(objects, told, species.triangle_ceiling), (kind, form))

    def test_the_heaviest_palms_keep_them_too(self):
        """The tallest trunk with the most fronds, a skirt where it has one and fruit: seeds of the fullest crown."""
        for kind, palm in PALMS.items():
            fullest = max(palm.crowns, key=lambda name: palm.crowns[name].count)
            options = {"height": palm.trunk.height[1], "dead": tuple(palm.dead)[-1], "fruit": True if palm.fruit else None}
            recipe = recipe_of(kind)
            plans = [recipe.plan(spec_of(kind, seed, **options)) for seed in range(8)]
            for plan in [plan for plan in plans if plan.variants.crown == fullest][:2]:
                _fresh_scene()
                told = Validation(kind, None, recipe.size_ranges(plan), OPEN)
                self.assertIsNone(built_problem(build_tree(plan.spec, plan), told, palm.triangle_ceiling), plan.spec)

    def test_the_tool_takes_every_level_of_every_kind(self):
        """Its rules on what is built, at all levels: the thinnest trunk of a species in leaf, a bare one, and a palm."""
        runs = [(kind, "--trunk-diameter", str(species.dbh[0]), "--season", season) for season, kinds in
                (("summer", KINDS), ("winter", ("ginkgo", "london_plane"))) for kind, species in KINDS.items() if kind in kinds]
        for kind, *options in (*runs, *((palm,) for palm in PALMS)):
            _fresh_scene()
            self.assertIsNone(built_problem_of("trees", "--kind", kind, "--seed", "6", *options), (kind, options))

    def test_the_levels_of_a_branching_tree_repeat_in_another_process(self):
        """tests/test_repeat.py leaves these to us, as most take long: a thin one stands for all, which share a recipe."""
        folders = [os.path.join(temp_dir(self), name) for name in ("here", "there")]
        for folder, jobs in zip(folders, "12"):
            generate.main(["trees", "--kind", "ginkgo", "--trunk-diameter", "0.25", "--count", "2", "--no-sheet", "--jobs", jobs,
                           "--lod", "0", "1", "2", "--out-dir", folder])
        self.assertEqual(len(os.listdir(folders[0])), 5)
        self.assertEqual(differing(*folders), [])

    def test_a_palm_has_the_objects_and_materials_of_a_tree(self):
        for kind in PALMS:
            _fresh_scene()
            objects = build_tree(spec_of(kind, 1))
            self.assertEqual([(o.name, [m.name for m in o.data.materials]) for o in objects],
                             [("Bark", ["Tree_bark"]), ("Leaves", ["Tree_leaves"])])
            self.assertEqual({(tuple(o.location), o["tree_gen_kind"]) for o in objects}, {((0.0, 0.0, 0.0), kind)})

    def test_objects_and_materials(self):
        leafy, bare = build_tree(TreeSpec(seed=1, season="autumn")), build_tree(TreeSpec(seed=2, season="winter"))
        self.assertEqual([[m.name for m in o.data.materials] for o in leafy], [["Tree_bark"], ["Tree_leaves"]])
        self.assertEqual([m.name for m in bare[0].data.materials], ["Tree_bark"])
        self.assertEqual(len(bare), 1)
        for obj in (*leafy, *bare):
            self.assertEqual(tuple(obj.location), (0.0, 0.0, 0.0))
            self.assertEqual(obj["tree_gen_kind"], "london_plane")

    def test_a_blend_has_the_normals_of_its_surface(self):
        """They reach the mesh, and every other point keeps those of its faces."""
        plan = plan_tree(TreeSpec(seed=1, season="winter"))
        _, _, normals = plan.wood()
        bark = build_tree(plan.spec, plan)[0]
        off = 0
        for loop, normal in zip(bark.data.loops, bark.data.corner_normals):
            wanted = normals.get(loop.vertex_index)
            if wanted:
                off += normal.vector.dot(wanted) < 0.99
        self.assertEqual(off, 0)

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
