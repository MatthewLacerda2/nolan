"""The levels of detail of the seats, without Blender: the shared sweep of tests/furniture_levels.py over every kind as its seeds come, with each
value of each option forced, and with every size at an end of its range. The family's own sweeps hold level 0 over many more.

    make test-pure T=tests/pure_seats_levels.py
"""
import unittest

from families.seats.makers import MAKERS as KINDS
from tests.furniture_levels import medians, runs_of, suggested, sweep


class LevelTests(unittest.TestCase):
    def test_every_level_of_a_chair(self):
        sweep(self, runs_of("seats", ["chair"], *(8, 1, 2)))

    def test_every_level_of_a_stool_a_bench_and_a_pillow(self):
        sweep(self, runs_of("seats", ["stool", "bench", "pillow"], *(6, 1, 1)))

    def test_every_level_of_a_sofa(self):
        sweep(self, runs_of("seats", ["sofa"], *(4, 1, 1)))

    def test_every_level_of_an_armchair(self):
        sweep(self, runs_of("seats", ["armchair"], *(4, 1, 1)))

    def test_every_level_of_an_office_chair(self):
        sweep(self, runs_of("seats", ["office"], *(4, 1, 1)))

    def test_the_suggestions_are_near_a_middling_seed(self):
        for kind in KINDS:
            for level, (count, told) in enumerate(zip(medians("seats", kind), suggested("seats", kind))):
                if level:
                    self.assertLess(abs(count / told - 1), 0.25, (kind, level, count))


if __name__ == "__main__":
    unittest.main()
