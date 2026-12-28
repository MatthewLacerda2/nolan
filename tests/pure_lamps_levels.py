"""The levels of detail of the lamps, without Blender: the shared sweep of tests/furniture_levels.py over every kind as its seeds come, with each
value of each option forced, and with every size at an end of its range. The family's own sweeps hold level 0 over many more.

    make test-pure T=tests/pure_lamps_levels.py
"""
import unittest

from families.lamps.kinds import KINDS
from tests.furniture_levels import medians, runs_of, suggested, sweep


class LevelTests(unittest.TestCase):
    def test_every_level_of_a_lamp_that_stands(self):
        sweep(self, runs_of("lamps", ["table", "floor", "desk"], *(6, 1, 2)))

    def test_every_level_of_a_lamp_that_hangs_or_is_on_a_wall(self):
        sweep(self, runs_of("lamps", ["pendant", "wall"], *(6, 1, 2)))

    def test_the_suggestions_are_near_a_middling_seed(self):
        for kind in KINDS:
            for level, (count, told) in enumerate(zip(medians("lamps", kind), suggested("lamps", kind))):
                if level:
                    self.assertLess(abs(count / told - 1), 0.25, (kind, level, count))


if __name__ == "__main__":
    unittest.main()
