"""The levels of detail of the beds, without Blender: the shared sweep of tests/furniture_levels.py over every kind as its seeds come, with each
value of each option forced, and with every size at an end of its range. The family's own sweeps hold level 0 over many more.

    make test-pure T=tests/pure_beds_levels.py
"""
import unittest

from families.beds.kinds import KINDS
from tests.furniture_levels import medians, planned, runs_of, suggested, sweep, through_problem
from tests.sweep import sweep_problems

CLOTHS = ("sheet", "cover", "throw")


def _cloth_problem(options: dict) -> str | None:
    plan = planned(("beds", options, None))[0]
    return through_problem([{role: mesh for role, mesh in plan.meshes(level).items() if role in CLOTHS} for level in range(3)], 240, 0.0, CLOTHS)


class LevelTests(unittest.TestCase):
    def test_every_level_of_a_single_bed(self):
        sweep(self, runs_of("beds", ["single"], *(6, 1, 1)))

    def test_every_level_of_a_double_bed(self):
        sweep(self, runs_of("beds", ["double"], *(4, 1, 1)))

    def test_no_cloth_comes_through_the_one_over_it(self):
        """Looked at more closely than a whole bed is, at any mix of levels: single seed 15 is tucked in behind a rail, where its cover is pressed thin."""
        runs = [{"kind": kind, "seed": seed} for kind in KINDS for seed in range(16)]
        found = sweep_problems(_cloth_problem, runs, chunk=1)
        self.assertFalse(found, found[:3])

    def test_the_suggestions_are_near_a_middling_seed(self):
        for kind in KINDS:
            for level, (count, told) in enumerate(zip(medians("beds", kind), suggested("beds", kind))):
                if level:
                    self.assertLess(abs(count / told - 1), 0.25, (kind, level, count))


if __name__ == "__main__":
    unittest.main()
