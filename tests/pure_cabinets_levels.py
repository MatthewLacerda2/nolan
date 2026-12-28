"""The levels of detail of the cabinets, without Blender: the shared sweep of tests/furniture_levels.py over every kind as its seeds come, with each
value of each option forced, and with every size at an end of its range. The family's own sweeps hold level 0 over many more.

    make test-pure T=tests/pure_cabinets_levels.py
"""
import unittest

from families.cabinets.kinds import KINDS
from tests.furniture_levels import medians, runs_of, suggested, sweep


class LevelTests(unittest.TestCase):
    def test_every_level_of_a_small_cabinet(self):
        sweep(self, runs_of("cabinets", ["bedside", "bookcase", "sideboard"], *(4, 1, 1)))

    def test_every_level_of_a_tall_cabinet(self):
        sweep(self, runs_of("cabinets", ["dresser", "filing", "wardrobe"], *(4, 1, 1)))

    def test_every_level_of_a_kitchen(self):
        sweep(self, runs_of("cabinets", ["kitchen"], *(5, 1, 1)))

    def test_the_suggestions_are_near_a_middling_seed(self):
        for kind in KINDS:
            for level, (count, told) in enumerate(zip(medians("cabinets", kind), suggested("cabinets", kind))):
                if level:
                    self.assertLess(abs(count / told - 1), 0.25, (kind, level, count))


if __name__ == "__main__":
    unittest.main()
