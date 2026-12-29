"""The levels of detail of the furniture families and the lamps as the tool makes them. Run inside Blender:

    blender -b --factory-startup -P tests/test_furniture_levels.py

The sweeps, on the meshes before Blender has them, are in tests/pure_<family>_levels.py.
"""
import math
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import bpy  # noqa: E402

from core.built import shaded_of  # noqa: E402
from core.light import creased, shaded  # noqa: E402
from core.objects import weighed_object  # noqa: E402
from tests.furniture_levels import planned  # noqa: E402
from tests.levels import built_problem_of  # noqa: E402
from tools import contract  # noqa: E402

SEEDS = 2


class LevelTests(unittest.TestCase):
    def _takes(self, name: str) -> None:
        for kind in contract.kinds(contract.families()[name]):
            for seed in range(3, 3 + SEEDS):
                self.assertIsNone(built_problem_of(name, "--kind", kind, "--seed", str(seed)), (kind, seed))

    def test_the_tool_takes_the_levels_of_every_seat(self):
        self._takes("seats")
        for more in (("--kind", "chair", "--back", "woven", "--seat", "woven"), ("--kind", "sofa", "--place", "outdoor", "--corner", "left"), ("--kind", "pillow", "--edge", "fringed")):
            self.assertIsNone(built_problem_of("seats", *more), more)

    def test_the_tool_takes_the_levels_of_every_table(self):
        self._takes("tables")

    def test_the_tool_takes_the_levels_of_every_cabinet(self):
        self._takes("cabinets")

    def test_the_tool_takes_the_levels_of_every_bed(self):
        self._takes("beds")

    def test_the_tool_takes_the_levels_of_every_lamp(self):
        """What hangs and what is on a wall among them."""
        self._takes("lamps")

    def test_blender_shades_as_the_sweeps_do(self):
        """Hard past the angle and at the sharp edges, not at the soft ones, by the faces' areas: the sweeps judge the light by it."""
        for run in (("seats", {"kind": "armchair", "seed": 3}, None), ("cabinets", {"kind": "dresser", "handle": "ring", "seed": 2}, None), ("lamps", {"kind": "table", "seed": 0}, None)):
            plan, _ = planned(run)
            for level in range(3):
                for role, mesh in plan.meshes(level).items():
                    bpy.ops.wm.read_factory_settings(use_empty=True)
                    made = shaded_of(weighed_object(role, mesh, bpy.context.scene.collection, plan.hard(role)))
                    told = shaded(creased(mesh, plan.hard(role)), by_area=True)
                    want = {}
                    for t, normals in zip(told.triangles, told.normals):
                        for i, n in zip(t, normals):
                            want.setdefault(i, []).append(n)
                    off = [i for t, normals in zip(made.triangles, made.normals) for i, n in zip(t, normals)
                           if min(math.dist(n, w) for w in want[i]) > 0.05]
                    self.assertLess(len(off), 0.01 * 3 * len(made.triangles) + 1, (run, level, role))


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
