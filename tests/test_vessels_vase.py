"""Tests for the vases of the vessels family. Run inside Blender:

    blender -b --factory-startup -P tests/test_vessels_vase.py

The plans, sidecar and seed sweep are in tests/pure_vessels_vase.py. Exit code 0 means every test passed.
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
from core.materials import COLOR_ATTR  # noqa: E402
from core.rules import Validation  # noqa: E402
from families.vessels.build import build_vessel  # noqa: E402
from families.vessels.kinds import KINDS  # noqa: E402
from families.vessels.pot import plan_pot, pot_triangles  # noqa: E402
from families.vessels.pot_rules import pot_size_ranges  # noqa: E402
from families.vessels.spec import VesselSpec  # noqa: E402
from families.vessels.vases import VASES  # noqa: E402
from tests.temp import temp_dir  # noqa: E402

CEILING = KINDS["vase"].triangle_ceiling


def _build(**kwargs):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    plan = plan_pot(VesselSpec(kind="vase", **kwargs))
    return plan, build_vessel(plan.spec, plan)


class BuildTests(unittest.TestCase):
    def test_every_form_feature_material_and_handle_passes_what_an_export_is_held_to(self):
        for name, form in VASES.items():
            runs = [{"seed": s} for s in range(8)]
            runs += [{"seed": 1, "material": m, "feature": f, "handle": h} for m in form.materials for f in form.features_in(m)
                     for h in sorted(set(form.handles))]
            for run in runs:
                plan, objects = _build(form=name, **run)
                told = Validation("vase", None, pot_size_ranges(plan))
                self.assertIsNone(built_problem(objects, told, CEILING), (name, run))
                self.assertEqual(sum(triangle_counts(objects).values()), pot_triangles(plan))

    def test_a_vase_is_one_object_of_the_shared_material(self):
        for form, material in (("cylinder", "glass"), ("jug", "stoneware"), ("bottle", "porcelain")):
            _, (vase,) = _build(form=form, material=material, seed=4)
            self.assertEqual(vase.name, "Vase")
            self.assertEqual([m.name for m in vase.data.materials], [f"Vessel_{material}"])
            self.assertIn(COLOR_ATTR, vase.data.color_attributes)
            self.assertIn("UVMap", vase.data.uv_layers)
            self.assertEqual((vase["vessel_gen_kind"], vase["vessel_gen_form"]), ("vase", form))

    def test_time_and_file_size_of_a_heavy_one(self):
        start = time.time()
        _, objects = _build(form="bellied", feature="ribs", seed=4)
        path = os.path.join(temp_dir(self), "vase.glb")
        export_glb(path, objects)
        self.assertLess(time.time() - start, 5.0)
        self.assertLess(os.path.getsize(path), 4e6)


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
