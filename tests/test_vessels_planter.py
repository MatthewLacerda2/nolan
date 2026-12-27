"""Tests for the planters of the vessels family. Run inside Blender:

    blender -b --factory-startup -P tests/test_vessels_planter.py

The plans, sidecar and seed sweep are in tests/pure_vessels_planter.py. Exit code 0 means every test
passed.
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
from families.vessels.pots import PLANTERS  # noqa: E402
from families.vessels.spec import VesselSpec  # noqa: E402
from tests.temp import temp_dir  # noqa: E402

CEILING = KINDS["planter"].triangle_ceiling


def _build(**kwargs):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    plan = plan_pot(VesselSpec(kind="planter", **kwargs))
    return plan, build_vessel(plan.spec, plan)


class BuildTests(unittest.TestCase):
    def test_every_form_feature_and_material_passes_what_an_export_is_held_to(self):
        for name, form in PLANTERS.items():
            runs = [{"seed": s} for s in range(8)]
            runs += [{"seed": 1, "material": m, "feature": f} for m in form.materials for f in form.features_in(m)]
            for run in runs:
                plan, objects = _build(form=name, **run)
                told = Validation("planter", None, pot_size_ranges(plan))
                self.assertIsNone(built_problem(objects, told, CEILING), (name, run))
                self.assertEqual(sum(triangle_counts(objects).values()), pot_triangles(plan))

    def test_the_pot_stands_on_its_saucer_and_its_stand(self):
        for under, runs in (("Saucer", [{"form": "classic", "saucer": True, "seed": 3}]),
                            ("Stand", [{"form": "bowl", "seed": s} for s in range(30)])):
            plan, objects = next((p, o) for p, o in (_build(**run) for run in runs) if len(o) == 2)
            self.assertEqual([o.name for o in objects], ["Planter", under])
            self.assertAlmostEqual(objects[0].location.z, plan.rest_height)
            self.assertEqual(objects[1].location.z, 0.0)
            self.assertAlmostEqual(min(v.co.z for v in objects[0].data.vertices), 0.0, places=6)
            self.assertAlmostEqual(min(v.co.z for v in objects[1].data.vertices), 0.0, places=6)

    def test_objects_share_a_material_for_what_they_are_made_of(self):
        plan, objects = _build(form="tub", material="wood", seed=4)
        self.assertEqual([m.name for o in objects for m in o.data.materials], ["Vessel_wood"])
        for obj in objects:
            self.assertIn(COLOR_ATTR, obj.data.color_attributes)
            self.assertIn("UVMap", obj.data.uv_layers)
            self.assertEqual((obj["vessel_gen_kind"], obj["vessel_gen_form"]), ("planter", "tub"))

    def test_time_and_file_size_of_the_heaviest(self):
        start = time.time()
        _, objects = _build(form="urn", feature="flutes", seed=0)
        path = os.path.join(temp_dir(self), "urn.glb")
        export_glb(path, objects)
        self.assertLess(time.time() - start, 5.0)
        self.assertLess(os.path.getsize(path), 4e6)


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
