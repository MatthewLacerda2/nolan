"""Tests for the lamps family. Run inside Blender:

    blender -b --factory-startup -P tests/test_lamps.py

The plans, rules, lights, sidecar and seed sweep are in tests/pure_lamps.py. Exit code 0 means every test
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
from core.rules import CEILING, Validation  # noqa: E402
from families.lamps.build import build_lamp  # noqa: E402
from families.lamps.finishes import CLEAR  # noqa: E402
from families.lamps.kinds import BASES, KINDS, SHADES  # noqa: E402
from families.lamps.plan import plan_lamp  # noqa: E402
from families.lamps.rules import size_ranges  # noqa: E402
from families.lamps.spec import LampSpec  # noqa: E402
from tests.glb import read_glb  # noqa: E402
from tests.temp import temp_dir  # noqa: E402

OUT = os.path.join(ROOT, "tests", "out")


def _fresh_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def _made(kind, options):
    try:
        return bool(LampSpec(kind=kind, **options))
    except ValueError:
        return False


class BuildTests(unittest.TestCase):
    def setUp(self):
        _fresh_scene()

    def test_every_option_keeps_the_rules_of_every_asset(self):
        """Closed, painted, on its side of the floor, the ceiling or the wall, sized as told and under the ceiling of triangles."""
        options = [{name: value} for name, values in (("base", BASES), ("shade", SHADES)) for value in values]
        cases = [(kind, some) for kind in KINDS for some in options if _made(kind, some)]
        self.assertGreater(len(cases), 60)
        for kind, some in cases:
            for seed in range(2):
                _fresh_scene()
                plan = plan_lamp(LampSpec(kind=kind, seed=seed, **some))
                told = Validation(kind, None, size_ranges(plan), side=plan.side)
                self.assertIsNone(built_problem(build_lamp(plan.spec, plan), told, plan.kind.triangle_ceiling), (kind, seed, some))

    def test_the_heaviest_is_under_the_ceiling(self):
        """The longest chain, and the most lights."""
        for base, lights in (("chandelier", 8), ("bar", 5), ("cluster", 7), ("hoop", 8)):
            plan = plan_lamp(LampSpec(kind="pendant", base=base, lights=lights, drop=4.0))
            self.assertIsNone(built_problem(build_lamp(plan.spec, plan), Validation("pendant", None, size_ranges(plan), side=plan.side), plan.kind.triangle_ceiling), base)

    def test_what_glows_is_an_object_and_a_material_of_its_own(self):
        plan = plan_lamp(LampSpec(seed=0, base="vase", shade="drum"))
        objects = {o.name: o for o in build_lamp(plan.spec, plan)}
        self.assertEqual(set(objects), {"Frame", "Body", "Shade", "Bulb"})
        for name, material in (("Shade", "Lamp_shade_linen"), ("Bulb", "Lamp_bulb_bulb")):
            self.assertEqual([m.name for m in objects[name].data.materials], [material])
        for obj in objects.values():
            self.assertEqual(tuple(obj.location), (0.0, 0.0, 0.0))
            self.assertEqual((obj["lamp_gen_kind"], obj["lamp_gen_seed"]), ("table", 0))

    def test_a_metal_shade_is_paler_inside(self):
        plan = next(p for p in (plan_lamp(LampSpec(kind="desk", seed=s, base="jointed", shade="cone")) for s in range(20)) if p.finishes["shade"].colours[0] != p.finishes["shade"].colours[1])
        shade = next(o for o in build_lamp(plan.spec, plan) if o.name == "Shade")
        colours = {tuple(round(c, 3) for c in d.color[:3]) for d in shade.data.color_attributes["COLOR_0"].data}
        self.assertEqual(len(colours), 2)

    def test_clear_glass_is_seen_through_and_no_other_is(self):
        """Its alpha is in the GLB, and what is inside it is there."""
        seeds = (plan_lamp(LampSpec(kind="pendant", base="single", shade="globe", seed=s)) for s in range(40))
        found = {}
        for plan in seeds:
            found.setdefault(plan.variants.cover, plan)
        for cover, plan in found.items():
            _fresh_scene()
            path = os.path.join(temp_dir(self), "g.glb")
            export_glb(path, build_lamp(plan.spec, plan))
            material = next(m for m in read_glb(path)[0]["materials"] if m["name"] == f"Lamp_shade_{cover}")
            alpha = material["pbrMetallicRoughness"].get("baseColorFactor", (1, 1, 1, 1))[3]
            if cover == "clear":
                self.assertEqual(material["alphaMode"], "BLEND")
                self.assertAlmostEqual(alpha, CLEAR, places=3)
                self.assertIn("bulb", plan.finishes)
            else:
                self.assertEqual((material.get("alphaMode", "OPAQUE"), alpha), ("OPAQUE", 1))
        self.assertEqual(set(found), {"clear", "milk", "tinted"})

    def test_the_build_keeps_the_plans_faces(self):
        plan = plan_lamp(LampSpec(kind="wall", seed=1))
        for obj, mesh in zip(build_lamp(plan.spec, plan), plan.meshes().values()):
            self.assertEqual([tuple(p.vertices) for p in obj.data.polygons], list(mesh.faces))

    def test_time_budget(self):
        start = time.time()
        build_lamp(LampSpec(kind="pendant", seed=1, base="chandelier"))
        self.assertLess(time.time() - start, 15.0)

    def test_glb_structure(self):
        path = os.path.join(temp_dir(self), "l.glb")
        plan = plan_lamp(LampSpec(seed=0))
        export_glb(path, build_lamp(plan.spec, plan))
        doc = read_glb(path)[0]
        self.assertEqual({n["name"] for n in doc["nodes"]}, {r.capitalize() for r in plan.finishes})
        for mesh in doc["meshes"]:
            for prim in mesh["primitives"]:
                for attr in ("POSITION", "NORMAL", "TEXCOORD_0", "COLOR_0"):
                    self.assertIn(attr, prim["attributes"], mesh["name"])


class PreviewTests(unittest.TestCase):
    def test_a_lamp_that_hangs_previews(self):
        _fresh_scene()
        path = os.path.join(OUT, "lamp_pendant.png")
        render_preview(path, build_lamp(LampSpec(kind="pendant", seed=7)), width=320, height=240, samples=8, side=CEILING)
        self.assertTrue(os.path.exists(path))


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
