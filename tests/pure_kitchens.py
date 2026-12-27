"""Tests for the kitchens of the cabinets family, without Blender: their sweep, how a run is divided, and what they are refused for.
Run with plain Python:

    make test-pure T=tests/pure_kitchens.py
"""
import itertools
import json
import unittest
from dataclasses import replace

from core.furniture.parts import Tub
from core.furniture.rules import joint_problem, side_problem
from core.rules import FLOOR, WALL
from families.cabinets.plan import Plan, plan_to_dict
from families.cabinets.rules import cabinet_problem
from families.cabinets.runs import GAPS, LENGTH, TALL, WORKTOP, least
from families.cabinets.spec import TONES, CabinetSpec
from tests.cabinets_told import told_problem
from tests.pure_cabinets import ENDS, OPTIONS, SWEPT, as_they_come, at_their_ends, planned, sweep, with_options

KIND, PARTS = ("kitchen",), ("both", "base", "wall")
SUBSETS = [some for n in range(len(GAPS) + 1) for some in itertools.combinations(GAPS, n)]


class SweepTests(unittest.TestCase):
    """The sweep, in parts that CI can share out."""

    def test_every_seed_of_a_kitchen_keeps_the_rules_and_the_measured_sizes(self):
        sweep(self, as_they_come(KIND, SWEPT))

    def test_every_seed_of_a_kitchen_keeps_them_at_the_ends_of_its_sizes(self):
        sweep(self, at_their_ends(KIND, 35))

    def test_every_seed_of_a_kitchen_keeps_them_with_each_option(self):
        sweep(self, with_options(KIND, {**OPTIONS, "form": PARTS, "tall": TALL, "tone": TONES, "worktop": WORKTOP}))

    def test_every_seed_of_a_kitchen_keeps_them_at_each_length_with_each_gap(self):
        """The shortest that each set of gaps goes in, the longest, and some between."""
        runs = []
        for k, (gaps, tall) in enumerate(itertools.product(SUBSETS, TALL)):
            low = max(LENGTH[0], round(least(gaps, tall != "none") + 0.0005, 3))
            for n, length in enumerate((low, low + 0.2, (low + LENGTH[1]) / 2, LENGTH[1])):
                runs.append(({"kind": "kitchen", "seed": 9000 + 4 * k + n, "gaps": gaps, "tall": tall, "length": length}, (None, *ENDS)[(k + n) % 4]))
        sweep(self, runs)


class RunTests(unittest.TestCase):
    def test_the_slots_fill_the_length(self):
        for seed in range(80):
            r = planned(seed, kind="kitchen").variants.run
            self.assertAlmostEqual(r.floor[0].x0, -r.length / 2, places=9)
            self.assertAlmostEqual(r.floor[-1].x1, r.length / 2, places=9)
            for a, b in zip(r.floor, r.floor[1:]):
                self.assertAlmostEqual(a.x1, b.x0, places=9)
            for s in r.floor:
                if s.what.split()[0] in GAPS:
                    self.assertAlmostEqual(s.width, GAPS[s.what.split()[0]], places=9)

    def test_what_is_asked_for_is_there(self):
        for seed in range(12):
            plan = planned(seed, kind="kitchen", form="base", length=3.6, gaps=("cooker", "fridge"), tall="left", worktop="laminate")
            doc = plan_to_dict(plan)
            self.assertEqual((doc["length"], {g["what"] for g in doc["gaps"]}, doc["variants"]["tall"], doc["materials"]["top"]["surface"]),
                             (3.6, {"cooker", "fridge"}, "left", "laminate"))
            self.assertEqual(plan_to_dict(planned(seed, kind="kitchen", gaps=()))["gaps"], [])
            self.assertNotEqual(planned(seed, kind="kitchen", tone="two").variants.upper_of, "same")

    def test_the_two_parts_are_the_whole(self):
        """The base units and the wall units of a seed, made apart, are the kitchen it makes whole, so that they stand right together."""
        for seed in range(24):
            both, base, wall = (planned(seed, kind="kitchen", form=part) for part in PARTS)
            self.assertEqual({**base.solids, **wall.solids}, both.solids, seed)
            self.assertEqual({f.name for f in both.made.fronts}, {f.name for p in (base, wall) for f in p.made.fronts})

    def test_kitchens_differ(self):
        """Of 48 no two have one row of units, gaps and wall units, and every way to make each part of one is met."""
        runs = [planned(s, kind="kitchen", form="both").variants for s in range(48)]
        self.assertGreaterEqual(len({v.layout for v in runs}), 46)
        for name, count in (("tall", 3), ("cooker", 3), ("sink", 4), ("tap", 4), ("ends", 3), ("upstand", 3), ("uppers", 3), ("over_sink", 2), ("hood", 3)):
            self.assertEqual(len({getattr(v.run, name) for v in runs}), count, name)

    def test_what_does_not_go_together_is_refused(self):
        for bad in ({"length": 0.5}, {"length": 5.0}, {"length": 1.0, "gaps": ("cooker",)}, {"gaps": ("oven",)}, {"gaps": ("cooker", "cooker")}, {"tall": "middle"},
                    {"worktop": "gold"}, {"tone": "three"}, {"tone": "two", "form": "base"}, {"length": 0.7, "tall": "left"}, {"kind": "dresser", "length": 1.0},
                    {"kind": "dresser", "gaps": ()}):
            with self.assertRaises(ValueError, msg=bad):
                CabinetSpec(**{"kind": "kitchen", **bad})

    def test_sidecar(self):
        for seed in range(16):
            for part in PARTS:
                plan = planned(seed, kind="kitchen", form=part)
                doc = json.loads(json.dumps(plan_to_dict(plan)))
                self.assertEqual((doc["hangs"], plan.side, doc["fixed_to_wall"]), (part == "wall", WALL if part == "wall" else FLOOR, True))
                self.assertEqual(doc["sink"] is None, part == "wall" or doc["variants"]["sink"] == "none")
                self.assertTrue(all(f["pulls"] for f in doc["fronts"]))
                if part == "wall":
                    self.assertGreater(min(f["z"][0] for f in doc["fronts"] or [{"z": [2.0]}]), 1.3)


class RuleTests(unittest.TestCase):
    def setUp(self):
        self.plan = planned(1, kind="kitchen", form="both", length=3.0, gaps=("cooker", "dishwasher"), tall="none", worktop="stone")

    def _moved(self, chosen, by) -> Plan:
        parts = tuple(replace(p, origin=tuple(a + b for a, b in zip(p.origin, by))) if chosen(p) and hasattr(p, "origin") else p for p in self.plan.parts)
        return replace(self.plan, parts=parts)

    def test_each_rule_flags_its_fault(self):
        self.assertIsNone(cabinet_problem(self.plan))
        hung = self.plan.made.run.hung
        parts = tuple(p for p in self.plan.parts if p.name not in hung or p.role != "handle")
        off = replace(self.plan, parts=tuple(replace(p, origin=(p.origin[0], p.origin[1] - 0.05, p.origin[2])) if p.name in hung else p for p in parts))
        self.assertEqual(joint_problem(off.parts, "kitchen", FLOOR, (WALL,)).rule, "floats")
        self.assertIsNone(joint_problem(parts, "kitchen", FLOOR, (WALL,)))
        self.assertEqual(joint_problem(parts, "kitchen", FLOOR).rule, "floats")             # the floor alone does not hold them
        self.assertEqual(cabinet_problem(self._moved(lambda p: isinstance(p, Tub), (0.0, 0.0, -0.01))).rule, "floats")

    def test_nothing_goes_into_the_wall(self):
        behind = self._moved(lambda p: True, (0.0, 0.05, 0.0))
        only = replace(behind, parts=tuple(p for p in behind.parts if hasattr(p, "origin") and p.role in ("body", "top")))
        self.assertEqual(side_problem(only.solids, WALL).rule, "behind the wall")
        self.assertIsNone(side_problem(self.plan.solids, WALL))

    def test_a_sidecar_that_tells_what_is_not_there_is_caught(self):
        def fault(change) -> str:
            told = json.loads(json.dumps(plan_to_dict(self.plan)))
            self.assertIsNone(told_problem(self.plan, told))
            change(told)
            return told_problem(self.plan, told) or ""
        self.assertIn("is in it", fault(lambda d: d["gaps"][0].update(x=[a + 0.3 for a in d["gaps"][0]["x"]])))
        self.assertIn("no floor", fault(lambda d: d["sink"]["bowls"][0].update(z=d["sink"]["bowls"][0]["z"] + 0.02)))
        self.assertIn("told 0 times", fault(lambda d: d.update(shelves=[h for h in d["shelves"] if "before" not in h["cell"] and "left of" not in h["cell"]])))


if __name__ == "__main__":
    unittest.main()
