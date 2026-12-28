"""Tests for the kitchens of the cabinets family, without Blender: their sweep, how a run is divided, and what they are refused for.
Run with plain Python:

    make test-pure T=tests/pure_kitchens.py
"""
import itertools
import json
import math
import unittest
from dataclasses import replace

from core.furniture.parts import Tub
from core.furniture.rules import held_problem, side_problem
from core.rules import FLOOR, WALL
from families.cabinets.plan import Plan, plan_to_dict
from families.cabinets.rules import cabinet_problem
from families.cabinets.runs import GAPS, LENGTH, SINK_UNIT, TALL, WORKTOP, least, plan_run
from families.cabinets.spec import TONES, CabinetSpec
from families.cabinets.structure import seeded_by
from tests.cabinets_told import told_problem
from tests.pure_cabinets import ENDS, OPTIONS, SWEPT, as_they_come, at_their_ends, planned, sweep, with_options

KIND, PARTS, BODIES = ("kitchen",), ("both", "base", "wall"), ("wood", "paint", "metal")
SUBSETS = [some for n in range(len(GAPS) + 1) for some in itertools.combinations(GAPS, n)]


BOARDED = ((0, "shelves | drawers 3", "shelves | doors"), (5, "drawers 3 | shelves", "doors | shelves"), (226, "drawers 4 | drawers 3", "doors | drawers 3"))     # seed, its base without the rule, and with it
EACH = {**OPTIONS, "form": PARTS, "length": (LENGTH[0], 1.2, 2.4, LENGTH[1]), "gaps": SUBSETS, "tall": TALL, "tone": TONES, "worktop": WORKTOP}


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
            low = _shortest(gaps, tall)
            for n, length in enumerate((low, low + 0.2, (low + LENGTH[1]) / 2, LENGTH[1])):
                runs.append(({"kind": "kitchen", "seed": 9000 + 4 * k + n, "gaps": gaps, "tall": tall, "length": length}, (None, *ENDS)[(k + n) % 4]))
        sweep(self, runs)

    def test_every_seed_of_a_short_kitchen_keeps_them_with_each_gap_part_body_and_tone(self):
        """Where the least room is: each set of gaps with each tall unit, at the shortest length and a little over it."""
        runs, seed = [], 20000
        for gaps, tall, form, body, more in itertools.product(SUBSETS, TALL, PARTS, BODIES, (0.0, 0.3)):
            for tone in ({},) if form == "base" else ({"tone": "one"}, {"tone": "two"}):
                seed += 1
                runs.append(({"kind": "kitchen", "seed": seed, "gaps": gaps, "tall": tall, "form": form, "body": body, "length": _shortest(gaps, tall) + more, **tone}, None))
        sweep(self, runs)

    def test_every_seed_of_a_kitchen_keeps_them_with_any_two_options(self):
        sweep(self, _with_two_options(self)[::2])

    def test_every_seed_of_a_kitchen_keeps_them_with_the_other_two_options(self):
        sweep(self, _with_two_options(self)[1::2])


def _with_two_options(test: unittest.TestCase) -> list:
    """Every option with every other, but for those that are refused, by a message that names one of the two."""
    runs, seed = [], 40000
    for (one, some), (other, more) in itertools.combinations(EACH.items(), 2):
        for a, b in itertools.product(some, more):
            seed += 1
            asked = {"kind": "kitchen", "seed": seed, one: a, other: b}
            try:
                CabinetSpec(**asked)
            except ValueError as refusal:
                test.assertRegex(str(refusal), rf"\b({one}|{other})\b", asked)
            else:
                runs.append((asked, None))
    test.assertGreater(len(runs), 1000)
    return runs


def _shortest(gaps: tuple[str, ...], tall: str) -> float:
    """To the millimetre, as a refusal names it."""
    return max(LENGTH[0], math.ceil(1000 * least(gaps, tall != "none") - 1e-6) / 1000)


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

    def test_the_two_parts_are_the_whole_where_only_one_takes_an_option(self):
        """The worktop is the base part's and the tone the wall part's: the other matches without it."""
        for seed, worktop, tone in itertools.product(range(200, 208), WORKTOP, TONES):
            both = planned(seed, kind="kitchen", form="both", worktop=worktop, tone=tone)
            base, wall = planned(seed, kind="kitchen", form="base", worktop=worktop), planned(seed, kind="kitchen", form="wall", tone=tone)
            self.assertEqual({**base.solids, **wall.solids}, both.solids, seed)
            for part in (base, wall):
                self.assertLessEqual(part.finishes.items(), both.finishes.items())

    def test_the_two_parts_are_the_whole_with_a_top(self):
        """Each takes the `--top` that the whole does, whether or not the seed gives the base part a tall unit or a fridge to show it by."""
        shown = set()
        for seed, style, top in itertools.product(range(300, 308), (None, "farmhouse"), ("flush", "cornice")):
            for more in ({}, {"tall": "left"}, {"tall": "none"}, {"tall": "none", "gaps": ("fridge",)}):
                both, base, wall = (planned(seed, kind="kitchen", form=part, style=style, top=top, **more) for part in PARTS)
                self.assertEqual({**base.solids, **wall.solids}, both.solids, (seed, style, top, more))
                for part in (base, wall):
                    self.assertLessEqual(part.finishes.items(), both.finishes.items())
                shown.add((both.variants.run.tall != "none", "fridge" in both.variants.run.gaps))
            if style:                       # where it is refused for the base part, that is the same without it
                both = planned(seed, kind="kitchen", form="both", style=style, top=top, tall="none", gaps=("cooker",))
                base = planned(seed, kind="kitchen", form="base", style=style, tall="none", gaps=("cooker",))
                self.assertEqual(base.solids, {name: both.solids[name] for name in base.solids})
        self.assertEqual(len(shown), 4)

    def test_a_sink_unit_is_no_wider_than_a_real_one(self):
        """What is left over beside it goes to a unit, however short the run."""
        for seed, length in itertools.product(range(20), (0.6, 0.9, 1.0, 1.2, 1.24, 1.3)):
            floor = planned(seed, kind="kitchen", form="base", length=length, gaps=(), tall="none").variants.run.floor
            self.assertLessEqual(max((s.width for s in floor if s.what == "sink"), default=0.0), SINK_UNIT[1] + 1e-9)
            self.assertGreater(min(s.width for s in floor if s.what not in ("panel", "waterfall")), 0.30)

    def test_a_refused_length_names_one_that_is_taken(self):
        for gaps, tall in itertools.product(SUBSETS, TALL):
            low = _shortest(gaps, tall)
            if low > LENGTH[0]:
                with self.assertRaisesRegex(ValueError, rf"length .* at least {low:.3f} m, not "):
                    CabinetSpec(kind="kitchen", gaps=gaps, tall=tall, length=round(low - 0.001, 3))
            for seed in range(3):
                run = planned(seed, kind="kitchen", gaps=gaps, tall=tall, length=low).variants.run
                self.assertEqual((run.length, set(run.gaps), run.tall), (low, set(gaps), tall))

    def test_boarded_fronts_are_never_on_drawers_alone(self):
        """Such drawers are flat, so the first stack of a base that is all drawers is a drawer over doors, and nothing else of it changes."""
        for seed, drawers, doors in BOARDED:
            plan = planned(seed, kind="kitchen", form="base", front="boarded", length=1.2, gaps=(), tall="none")
            self.assertEqual(plan.variants.layout, doors)
            self.assertIn("boarded", {f.look for f in plan.made.fronts})
            v = plan.variants
            self.assertEqual(plan_run(seeded_by(plan.spec), 1.2, (), "none", v.fit, v.top_of, False).text("base"), drawers)

    def test_kitchens_differ(self):
        """Of 48 no two have one row of units, gaps and wall units, and every way to make each part of one is met."""
        runs = [planned(s, kind="kitchen", form="both").variants for s in range(48)]
        self.assertGreaterEqual(len({v.layout for v in runs}), 46)
        for name, count in (("tall", 3), ("cooker", 3), ("sink", 4), ("tap", 4), ("ends", 3), ("upstand", 3), ("uppers", 3), ("over_sink", 2), ("hood", 3)):
            self.assertEqual(len({getattr(v.run, name) for v in runs}), count, name)

    def test_what_does_not_go_together_is_refused(self):
        for bad in ({"length": 0.5}, {"length": 5.0}, {"length": 1.0, "gaps": ("cooker",)}, {"gaps": ("oven",)}, {"gaps": ("cooker", "cooker")}, {"tall": "middle"},
                    {"worktop": "gold"}, {"tone": "three"}, {"tone": "two", "form": "base"}, {"tone": "one", "form": "base"}, {"worktop": "stone", "form": "wall"}, {"base": "wall", "worktop": "stone"},
                    {"base": "wall", "form": "base"}, {"top": "flush", "form": "base", "tall": "none", "gaps": ("cooker",)}, {"length": 0.7, "tall": "left"}, {"kind": "dresser", "length": 1.0},
                    {"kind": "dresser", "gaps": ()}):
            with self.assertRaises(ValueError, msg=bad):
                CabinetSpec(**{"kind": "kitchen", **bad})
        for seed in range(20):              # and a seed picks no part in which it would not show
            self.assertNotEqual(planned(seed, kind="kitchen", worktop="stone").variants.form, "wall")
            self.assertNotEqual(planned(seed, kind="kitchen", tone="one").variants.form, "base")
            self.assertNotEqual(planned(seed, kind="kitchen", top="cornice").variants.form, "base")
        self.assertTrue(any("cornice" in p.name for p in planned(0, kind="kitchen", form="base", top="cornice", tall="left").parts))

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
        up = [p for p in off.parts if p.name in hung]
        self.assertEqual(held_problem(up, WALL).rule, "floats")
        self.assertIsNone(held_problem([p for p in parts if p.name in hung], WALL))
        self.assertEqual(held_problem([p for p in parts if p.name in hung], FLOOR).rule, "floats")           # the floor does not hold them
        self.assertEqual(cabinet_problem(self._moved(lambda p: isinstance(p, Tub), (0.0, 0.0, -0.01))).rule, "floats")

    def test_every_case_is_held_by_its_own_kick(self):
        """Neither the wall behind it, the worktop over it nor the panel beside it holds up a stretch without one."""
        plans = [self.plan, planned(5, kind="kitchen", form="base", length=4.5, gaps=("cooker", "dishwasher", "fridge"), tall="left")]
        for plan in plans:
            self.assertIsNone(cabinet_problem(plan))
            cases = {p.name.partition(" kick")[0] for p in plan.parts if " kick " in p.name}
            for case in cases:
                kickless = tuple(replace(p, joins=tuple(j for j in p.joins if not j.to.startswith(f"{case} kick"))) for p in plan.parts if not p.name.startswith(f"{case} kick"))
                found = cabinet_problem(replace(plan, parts=kickless))
                self.assertEqual((found.rule, found.part.startswith(case)), ("floats", True), case)
        self.assertGreater(len(cases), 1)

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
