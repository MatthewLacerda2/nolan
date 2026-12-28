"""Tests for the filing cabinets of the cabinets family, without Blender: their sweep, their labels and lock, and what they fit under.
Run with plain Python:

    make test-pure T=tests/pure_filing.py
"""
import unittest
from dataclasses import replace

from core.furniture.parts import named
from families.cabinets import standing
from families.cabinets.kinds import FILING
from families.tables.plan import plan_table
from families.tables.plan import plan_to_dict as desk_to_dict
from families.tables.spec import TableSpec
from tests.pure_cabinets import OPTIONS, SWEPT, as_they_come, at_their_ends, in_each_form, in_each_layout, planned, sweep, with_options

KIND = ("filing",)
FREE = 0.012            # between a cabinet and what is over it, the least, m


class SweepTests(unittest.TestCase):
    def test_every_seed_of_filing_keeps_the_rules_and_the_measured_sizes(self):
        sweep(self, as_they_come(KIND, 2 * SWEPT))

    def test_every_seed_of_filing_keeps_them_at_the_ends_of_its_sizes_and_with_each_option_form_and_layout(self):
        sweep(self, [*at_their_ends(KIND), *with_options(KIND, {**OPTIONS, "form": FILING}, 6), *in_each_layout(KIND), *in_each_form(KIND)])


class FilingTests(unittest.TestCase):
    def test_a_low_one_goes_under_every_desk(self):
        """Its height against the `room_under` of the desks, and its depth against that of their tops."""
        cabinets = [planned(s, kind="filing", form="mobile") for s in range(60)]
        tall, deep, wide = (max(p.size[k] for p in cabinets) for k in (2, 1, 0))
        for seed in range(60):
            desk = desk_to_dict(plan_table(TableSpec(kind="desk", seed=seed)))
            self.assertLess(tall + FREE, desk["room_under"]["height"], seed)
            self.assertLess(deep, desk["top"]["depth"] + 0.03, seed)
            if desk["room_under"]["width"]:
                self.assertLess(wide, desk["room_under"]["width"], seed)

    def test_every_one_has_a_lock_and_nearly_every_file_drawer_a_label(self):
        labels = files = 0
        for seed in range(120):
            plan = planned(seed, kind="filing")
            names = named(plan.parts)
            self.assertIn("lock", names, seed)
            for f in plan.made.fronts:
                if f.drawer and f.rect[3] - f.rect[2] > 0.22:
                    files += 1
                    labels += f"label {f.name.removeprefix('front ')}.0" in names
        self.assertGreater(labels, 0.95 * files)

    def test_its_drawers_lock_each_other(self):
        """Full drawers that tip it when all are out do not when one is at a time."""
        plan = planned(3, kind="filing", form="vertical")
        kg, _, y = plan.weight
        own = [standing.Drawer(f, 4.0, 25.0, -0.31, 0.60) for f in plan.made.fronts if f.drawer] * 3
        self.assertIn("every drawer", standing.tips(kg, y, -0.30, 0.70, own, []))
        self.assertIsNone(standing.tips(kg, y, -0.30, 0.70, own, [], one_out=True))
        self.assertIn("a drawer", standing.tips(kg, y, -0.30, 0.70, [replace(own[0], load=400.0)], [], one_out=True))


if __name__ == "__main__":
    unittest.main()
