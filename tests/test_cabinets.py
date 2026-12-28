"""Tests for the cabinets family. Run inside Blender:

    blender -b --factory-startup -P tests/test_cabinets.py

The plans, rules, sidecar and seed sweep are in tests/pure_cabinets.py. Exit code 0 means every test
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
from families.cabinets.build import build_cabinet  # noqa: E402
from families.cabinets.kinds import BASES, FRONTS, HANDLES, KINDS, TOPS  # noqa: E402
from families.cabinets.plan import plan_cabinet  # noqa: E402
from families.cabinets.rules import size_ranges  # noqa: E402
from families.cabinets.spec import CabinetSpec  # noqa: E402
from tests.glb import read_glb  # noqa: E402
from tests.temp import temp_dir  # noqa: E402

OUT = os.path.join(ROOT, "tests", "out")


def _fresh_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def _made(kind, options):
    try:
        return bool(CabinetSpec(kind=kind, **options))
    except ValueError:
        return False


class BuildTests(unittest.TestCase):
    def setUp(self):
        _fresh_scene()

    def test_every_option_keeps_the_rules_of_every_asset(self):
        """Closed, painted, on the ground, sized as told and under the ceiling, whatever it is made with."""
        options = [{name: value} for name, values in (("base", BASES), ("top", TOPS), ("front", FRONTS), ("handle", HANDLES)) for value in values]
        options += [{"form": form} for form in sorted({f for k in KINDS.values() for f in k.forms})]
        cases = [(kind, some) for kind in KINDS for some in options if _made(kind, some)]
        self.assertGreater(len(cases), 60)
        for kind, some in cases:
            _fresh_scene()
            plan = plan_cabinet(CabinetSpec(kind=kind, seed=1, **some))
            told = Validation(kind, None, size_ranges(plan), side=plan.side)
            self.assertIsNone(built_problem(build_cabinet(plan.spec, plan), told, plan.kind.triangle_ceiling), (kind, some))

    def test_objects_and_materials(self):
        plan = plan_cabinet(CabinetSpec(seed=2, style="bistro", front="cane", kind="sideboard"))
        objects = build_cabinet(plan.spec, plan)
        self.assertEqual([o.name for o in objects], [r.capitalize() for r in plan.finishes])
        for obj, (role, finish) in zip(objects, plan.finishes.items()):
            self.assertEqual([m.name for m in obj.data.materials], [f"Cabinet_{role}_{finish.surface}"])
            self.assertEqual(tuple(obj.location), (0.0, 0.0, 0.0))
            self.assertEqual((obj["cabinet_gen_kind"], obj["cabinet_gen_seed"]), ("sideboard", 2))

    def test_the_build_keeps_the_plans_faces(self):
        plan = plan_cabinet(CabinetSpec(kind="dresser", seed=1))
        for obj, mesh in zip(build_cabinet(plan.spec, plan), plan.meshes().values()):
            self.assertEqual([tuple(p.vertices) for p in obj.data.polygons], list(mesh.faces))

    def test_time_budget(self):
        start = time.time()
        build_cabinet(CabinetSpec(kind="dresser", seed=3))
        self.assertLess(time.time() - start, 15.0)

    def test_glb_structure(self):
        path = os.path.join(temp_dir(self), "t.glb")
        plan = plan_cabinet(CabinetSpec(seed=0))
        export_glb(path, build_cabinet(plan.spec, plan))
        doc = read_glb(path)[0]
        self.assertEqual({n["name"] for n in doc["nodes"]}, {r.capitalize() for r in plan.finishes})
        for mesh in doc["meshes"]:
            for prim in mesh["primitives"]:
                for attr in ("POSITION", "NORMAL", "TEXCOORD_0", "COLOR_0"):
                    self.assertIn(attr, prim["attributes"], mesh["name"])


class PreviewTests(unittest.TestCase):
    def test_a_cabinet_previews(self):
        _fresh_scene()
        path = os.path.join(OUT, "cabinet_dresser.png")
        render_preview(path, build_cabinet(CabinetSpec(kind="dresser", seed=3)), width=320, height=240, samples=8)
        self.assertTrue(os.path.exists(path))


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
