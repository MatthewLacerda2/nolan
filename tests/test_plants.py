"""Tests for the plants family. Run inside Blender:

    blender -b --factory-startup -P tests/test_plants.py

The plans, rules, sidecar and seed sweeps are in tests/pure_plants.py. Exit code 0 means every test
passed. Previews land in tests/out/.
"""
import json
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
from core.rules import WALL, Validation  # noqa: E402
from families.plants import OPEN  # noqa: E402
from families.plants.build import build_plant  # noqa: E402
from families.plants.climbing.kinds import CLIMBERS  # noqa: E402
from families.plants.kinds import KINDS, Clipped  # noqa: E402
from families.plants.plan import plan_plant  # noqa: E402
from families.plants.potted.kinds import POTTED  # noqa: E402
from families.plants.rules import side_of, size_ranges  # noqa: E402
from families.plants.spec import PlantSpec  # noqa: E402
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

    def _holds(self, spec: PlantSpec) -> None:
        _fresh_scene()
        plan = plan_plant(spec)
        told = Validation(spec.kind, None, size_ranges(plan), OPEN, side_of(plan), (WALL,) if spec.kind in CLIMBERS else ())
        self.assertIsNone(built_problem(build_plant(spec, plan), told, spec.species.triangle_ceiling), spec)

    def test_the_heaviest_plants_keep_the_rules_of_every_asset(self):
        """The largest hedge of each clipped species: whole, sized as told, and under the ceiling. Reaching the ceiling means
        optimising, never trimming the shape."""
        for kind, species in KINDS.items():
            if isinstance(species, Clipped):
                size = species.sizes["hedge"]
                self._holds(PlantSpec(kind, 5, form="hedge", width=size.width[1], length=size.length[1],
                                      height=min(size.height[1], size.width[1] * size.slender[1])))

    def test_the_largest_walls_keep_the_rules_of_every_asset(self):
        for kind in CLIMBERS:
            self._holds(PlantSpec(kind, 1, form="curtain", wall=(8.0, 15.0), cover=0.95, ledges=((-4.0, 3.0, 4.0, 3.3, 0.23),)))

    def test_every_form_and_season_keeps_the_rules_of_every_asset(self):
        for kind, species in KINDS.items():
            for form in species.forms if kind not in POTTED else ():
                for k, season in enumerate(("summer", "autumn", "winter")):
                    self._holds(PlantSpec(kind, 11 + k, form=form, season=season, ends="right" if form == "hedge" else None))

    def test_every_potted_plant_keeps_the_rules_of_every_asset(self):
        """Each form, at the least and the greatest opening it takes, round and square; and a long one full of them, the heaviest."""
        for kind, species in POTTED.items():
            vase = kind == "cut_flowers"
            for k, form in enumerate(species.forms):
                self._holds(PlantSpec(kind, 21 + k, form=form))
                self._holds(PlantSpec(kind, 31 + k, form=form, opening=species.takes[0]))
                self._holds(PlantSpec(kind, 41 + k, form=form, opening=species.takes[1], opening_shape="square"))
            if not vase:
                self._holds(PlantSpec(kind, 51, opening=1.25, opening_shape="long", opening_depth=species.takes[0]))

    def test_the_tool_takes_every_level_of_each_kind(self):
        """One of each, with the light, the sizes, the origins and the sidecar, which the tests outside Blender do not see; and as heavy a
        kind as tests/test_repeat.py leaves out, small."""
        for kind in KINDS:
            small = ("--form", "ball", "--width", "0.5") if isinstance(KINDS[kind], Clipped) else ()
            self.assertIsNone(built_problem_of("plants", "--kind", kind, "--seed", "4", *small), kind)

    def test_the_levels_of_a_heavy_kind_repeat_in_another_process(self):
        folder = temp_dir(self)
        for name in ("here", "there"):
            generate.main(["plants", "--kind", "yew", "--form", "ball", "--width", "0.5", "--count", "2", "--no-sheet", "--jobs", "1" if name == "here" else "2",
                           "--lod", "0", "1", "2", "--out-dir", os.path.join(folder, name)])
        self.assertEqual(len(os.listdir(os.path.join(folder, "here"))), 5)
        self.assertEqual(differing(os.path.join(folder, "here"), os.path.join(folder, "there")), [])

    def test_one_object_per_role(self):
        for spec, wanted in ((PlantSpec("boxwood"), ["Stems", "Leaves"]), (PlantSpec("juniper"), ["Stems", "Leaves"]),
                             (PlantSpec("hydrangea", 3), ["Stems", "Leaves", "Flowers"]),
                             (PlantSpec("hydrangea", 3, season="winter"), ["Stems", "Flowers"]),
                             (PlantSpec("bougainvillea", 3), ["Stems", "Leaves", "Flowers"]),
                             (PlantSpec("boston_ivy", 3, season="winter"), ["Stems"]), (PlantSpec("olive"), ["Stems", "Leaves", "Soil"]),
                             (PlantSpec("snake_plant"), ["Leaves", "Soil"]), (PlantSpec("cut_flowers", form="roses"), ["Leaves", "Flowers"])):
            _fresh_scene()
            objects = build_plant(spec)
            self.assertEqual([obj.name for obj in objects], wanted)
            names = {"Stems": "Plant_stem", "Leaves": "Plant_leaves", "Flowers": "Plant_flowers", "Soil": "Plant_soil"}
            for obj in objects:
                self.assertEqual([m.name for m in obj.data.materials], [names[obj.name]])
                self.assertEqual(tuple(obj.location), (0.0, 0.0, 0.0))
                self.assertEqual(obj["plant_gen_kind"], spec.kind)

    def test_a_wall_and_its_openings_from_the_command_line(self):
        """An opening left of the wall's middle starts with a minus."""
        out = os.path.join(temp_dir(self), "ivy.glb")
        generate.main(["plants", "--kind", "ivy", "--wall", "4", "3", "--openings", "-1.5,0.8,-0.5,2.2", "0.5,0,1.5,2.1",
                       "--ledges", "-2,2.4,2,2.6,0.1", "--cover", "0.5", "--out", out])
        with open(out[:-4] + ".json") as f:
            wall = json.load(f)["wall"]
        self.assertEqual(wall["openings"], [[-1.5, 0.8, -0.5, 2.2], [0.5, 0.0, 1.5, 2.1]])
        self.assertEqual(wall["ledges"], [[-2.0, 2.4, 2.0, 2.6, 0.1]])
        self.assertAlmostEqual(wall["cover"], 0.5, delta=0.05)

    def test_time_budget(self):
        start = time.time()
        build_plant(PlantSpec("yew", 1, form="hedge", length=2.0))
        self.assertLess(time.time() - start, 30.0)

    def test_glb_structure(self):
        path = os.path.join(temp_dir(self), "p.glb")
        export_glb(path, build_plant(PlantSpec("hydrangea", 3)))
        doc = read_glb(path)[0]
        self.assertEqual({n["name"] for n in doc["nodes"]}, {"Stems", "Leaves", "Flowers"})
        materials = {m["name"]: m for m in doc["materials"]}
        for name in ("Plant_leaves", "Plant_flowers"):
            self.assertTrue(materials[name]["doubleSided"])
        for mesh in doc["meshes"]:
            for prim in mesh["primitives"]:
                for attr in ("POSITION", "NORMAL", "TEXCOORD_0", "COLOR_0"):
                    self.assertIn(attr, prim["attributes"], mesh["name"])


class PreviewTests(unittest.TestCase):
    def test_a_plant_previews(self):
        _fresh_scene()
        path = os.path.join(OUT, "plant_hydrangea.png")
        render_preview(path, build_plant(PlantSpec("hydrangea", 3)), width=320, height=240, samples=8)
        self.assertTrue(os.path.exists(path))


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
