"""The levels of detail of the tables, without Blender: the shared sweep of tests/furniture_levels.py over every kind as its seeds come, with each
value of each option forced, and with every size at an end of its range. The family's own sweeps hold level 0 over many more.

    make test-pure T=tests/pure_tables_levels.py
"""
import unittest

from families.tables.kinds import KINDS
from tests.furniture_levels import medians, runs_of, suggested, sweep


class LevelTests(unittest.TestCase):
    def test_every_level_of_a_table_people_sit_round(self):
        sweep(self, runs_of("tables", ["cafe", "dining", "bar"], *(6, 1, 2)))

    def test_every_level_of_a_desk_and_a_coffee_table(self):
        small = ("tables", {"kind": "coffee", "base": "drum", "seed": 5050}, "low")        # nothing of it is under the slack of level 1
        sweep(self, [*runs_of("tables", ["desk", "coffee"], *(6, 1, 2)), small])

    def test_the_suggestions_are_near_a_middling_seed(self):
        for kind in KINDS:
            for level, (count, told) in enumerate(zip(medians("tables", kind), suggested("tables", kind))):
                if level:
                    self.assertLess(abs(count / told - 1), 0.25, (kind, level, count))


if __name__ == "__main__":
    unittest.main()
