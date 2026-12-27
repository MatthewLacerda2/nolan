"""Tests for the beds family. Run inside Blender:

    blender -b --factory-startup -P tests/test_beds.py

The plans, rules, sidecar and seed sweeps are in tests/pure_beds*.py. Exit code 0 means every test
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
from core.materials import COLOR_ATTR, hex_to_linear  # noqa: E402
from core.preview import render_preview  # noqa: E402
from core.rules import Validation  # noqa: E402
from families.beds.build import build_bed  # noqa: E402
from families.beds.kinds import COVERS, FRAMES, HEADBOARDS, KINDS  # noqa: E402
from families.beds.plan import plan_bed  # noqa: E402
from families.beds.rules import size_ranges  # noqa: E402
from families.beds.spec import BedSpec  # noqa: E402
from tests.glb import read_glb  # noqa: E402
from tests.temp import temp_dir  # noqa: E402

OUT = os.path.join(ROOT, "tests", "out")


def _fresh_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


class BuildTests(unittest.TestCase):
    def setUp(self):
        _fresh_scene()

    def test_every_option_keeps_the_rules_of_every_asset(self):
        """Closed, painted, on the ground, sized as told and under the ceiling, whatever it is made with. A caned headboard and
        footboard of a king are the heaviest there are: at the ceiling they are to be optimised, never trimmed."""
        cases = [{"frame": f} for f in FRAMES] + [{"headboard": h} for h in HEADBOARDS] + [{"cover": c, "kind": k} for c in COVERS for k in KINDS]
        cases += [{"bedding": "bare", "seed": s} for s in range(3)] + [{"headboard": "cane", "footboard": "low", "size": "king"}]
        for options in cases:
            _fresh_scene()
            plan = plan_bed(BedSpec(**{"seed": 2, **options}))
            told = Validation(plan.spec.kind, None, size_ranges(plan))
            self.assertIsNone(built_problem(build_bed(plan.spec, plan), told, plan.kind.triangle_ceiling), options)

    def test_objects_and_materials(self):
        plan = plan_bed(BedSpec(seed=2, frame="metal", headboard="bars", cover="folded"))
        objects = build_bed(plan.spec, plan)
        self.assertEqual([o.name for o in objects], [r.capitalize() for r in plan.finishes])
        for obj, (role, finish) in zip(objects, plan.finishes.items()):
            self.assertEqual([m.name for m in obj.data.materials], [f"Bed_{role}_{finish.surface}"])
            self.assertEqual(tuple(obj.location), (0.0, 0.0, 0.0))
            self.assertEqual((obj["bed_gen_kind"], obj["bed_gen_seed"]), ("double", 2))

    def test_a_cover_turned_back_shows_its_other_colour(self):
        plan = next(p for p in (plan_bed(BedSpec(seed=s, cover="folded")) for s in range(40)) if len(set(p.finishes["cover"].colours)) == 2)
        cover = next(o for o in build_bed(plan.spec, plan) if o.name == "Cover")
        found = {tuple(round(c, 3) for c in corner.color[:3]) for corner in cover.data.color_attributes[COLOR_ATTR].data}
        self.assertEqual(found, {tuple(round(c, 3) for c in hex_to_linear(h)) for h in plan.finishes["cover"].colours})

    def test_the_build_keeps_the_plans_faces(self):
        plan = plan_bed(BedSpec("single", 1))
        for obj, mesh in zip(build_bed(plan.spec, plan), plan.meshes().values()):
            self.assertEqual([tuple(p.vertices) for p in obj.data.polygons], list(mesh.faces))

    def test_time_budget(self):
        start = time.time()
        build_bed(BedSpec(seed=3))
        self.assertLess(time.time() - start, 15.0)

    def test_glb_structure(self):
        path = os.path.join(temp_dir(self), "b.glb")
        plan = plan_bed(BedSpec(seed=0))
        export_glb(path, build_bed(plan.spec, plan))
        doc = read_glb(path)[0]
        self.assertEqual({n["name"] for n in doc["nodes"]}, {r.capitalize() for r in plan.finishes})
        for mesh in doc["meshes"]:
            for prim in mesh["primitives"]:
                for attr in ("POSITION", "NORMAL", "TEXCOORD_0", "COLOR_0"):
                    self.assertIn(attr, prim["attributes"], mesh["name"])


class PreviewTests(unittest.TestCase):
    def test_each_kind_previews(self):
        for kind in KINDS:
            _fresh_scene()
            path = os.path.join(OUT, f"bed_{kind}.png")
            render_preview(path, build_bed(BedSpec(kind, 3)), width=320, height=240, samples=8)
            self.assertTrue(os.path.exists(path))


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
