"""Tests for the stools and benches of the seats family, without Blender. Run with plain Python:

    make test-pure T=tests/pure_seats_stools.py

What every kind of seat shares, and the chairs, are in tests/pure_seats.py.
"""
import json
import math
import unittest
from collections import Counter
from dataclasses import replace
from unittest import mock

from core.furniture import styles
from core.furniture.parts import Bar, Slab
from core.mesh import bounds, face_area, signed_volume
from families.seats.back import SPLATS
from families.seats.kinds import KINDS
from families.seats.plan import Plan, plan_seat, plan_to_dict
from families.seats.rules import seat_problem
from families.seats.spec import SeatSpec
from families.seats.structure import pick_variants
from tests.pure_seats import ENDS, HUGE, offered
from tests.pure_seats import _problem as problem_of
from tests.sweep import sweep_problems

SEEDS = range(20)
SWEPT, EDGES, FORCED = 700, 130, 16     # seeds as they come, with every size at an end, and of each option forced


ONCE_REFUSED = {"stool": ({"seed": 1347, "place": "outdoor"}, {"seed": 1107, "place": "outdoor"}),
                "bench": ({"seed": 50053, "style": "traditional", "legs": "cast", "arms": True}, {"seed": 30120}, {"seed": 30141})}


def planned(kind: str, seed: int, **options) -> Plan:
    return plan_seat(SeatSpec(kind, seed, **options))


class SweepTests(unittest.TestCase):
    def _sweep(self, kind: str, extra: tuple = ()) -> None:
        runs = [({"seed": s}, None) for s in (*range(SWEPT), *HUGE)]
        runs += [({"seed": s}, end) for end in ENDS for s in range(EDGES)]
        options = [{name: value} for name, field in (("legs", "legs"), ("back", "backs"), ("seat", "seats"))
                   for value in sorted(offered(kind, field))]
        options += [{"place": "outdoor", "legs": legs, "seat": seat} for legs in sorted({n for d in KINDS[kind].designs for n in d.legs})
                    for seat in ("solid", "slatted") if any("outdoor" in d.places and legs in d.legs and seat in d.seats
                                                            for d in KINDS[kind].designs)]
        options += [{"style": style} for style in styles.STYLES] + [{"place": place} for place in styles.PLACES]
        ends = (None, *ENDS)
        runs += [(o, end) for o in ONCE_REFUSED[kind] for end in ends]
        runs += [({"seed": s, **some}, ends[s % 4]) for some in (*options, *extra) for s in range(5000, 5000 + FORCED)]
        found = sweep_problems(problem_of, [({"kind": kind, **some}, end, SPLATS) for some, end in runs])
        self.assertFalse(found, f"{len(found)} of {len(runs)}: {found[:5]}")

    def test_every_seed_of_a_stool_keeps_the_rules(self):
        self._sweep("stool", tuple({"height": h, "legs": legs} for h in KINDS["stool"].heights for legs in sorted(offered("stool", "legs"))
                                   if any(legs in d.legs and h in (d.heights or KINDS["stool"].heights) for d in KINDS["stool"].designs)))

    def test_every_seed_of_a_bench_keeps_the_rules(self):
        self._sweep("bench", tuple({"arms": arms, "legs": legs} for arms in (True, False) for legs in sorted(offered("bench", "legs"))
                                   if not arms or any(legs in d.legs and d.arms for d in KINDS["bench"].designs)))


class StoolTests(unittest.TestCase):
    def test_a_height_is_the_one_asked_for(self):
        for height, (low, high) in {"low": (0.43, 0.50), "counter": (0.60, 0.68), "bar": (0.72, 0.80)}.items():
            for seed in SEEDS:
                plan = planned("stool", seed, height=height)
                size = plan_to_dict(plan)["dimensions"]
                self.assertTrue(low <= size["seat_height"] <= high, (height, seed))
                rest = size["footrest_height"]
                if height == "low":
                    self.assertIsNone(rest)
                else:
                    self.assertTrue(0.249 <= size["seat_height"] - rest <= 0.321, (height, seed))

    def test_seeds_differ_in_structure(self):
        for kind in ("stool", "bench"):
            picked = [pick_variants(SeatSpec(kind, s))[0] for s in range(1500)]
            for name, field in (("legs", "legs"), ("back", "backs"), ("seat", "seats")):
                self.assertEqual({getattr(v, name) for v in picked}, offered(kind, field), (kind, name))
            self.assertEqual({v.build for v in picked}, set(KINDS[kind].builds))
            shapes = {(v.build, v.legs, v.back, v.seat, v.arms, v.stretchers, v.outline, v.height, v.persons) for v in picked[:48]}
            self.assertGreater(len(shapes), 32, kind)
            if kind == "stool":
                self.assertGreater(Counter(v.back for v in picked)["none"], len(picked) / 2)
                self.assertEqual({v.height for v in picked}, set(KINDS[kind].heights))

    def test_a_low_one_has_no_back(self):
        for seed in SEEDS:
            self.assertEqual(planned("stool", seed, height="low").variants.back, "none")
            self.assertNotEqual(planned("stool", seed, back="ladder").variants.height, "low")
        with self.assertRaises(ValueError):
            SeatSpec("stool", height="low", back="ladder")

    def test_a_sheet_of_outdoor_ones_repeats_little(self):
        """Without counting a height, a colour, a surface or a weave as a difference."""
        shapes = []
        for seed in range(480):
            v = pick_variants(SeatSpec("stool", seed, place="outdoor"))[0]
            shapes.append((v.legs, v.back, v.seat, v.stretchers, v.outline, v.build))
        sheets = [len(set(shapes[k:k + 48])) for k in range(0, 480, 48)]
        self.assertGreaterEqual(sheets[0], 35)
        self.assertGreaterEqual(sum(sheets) / len(sheets), 32, sheets)

    def test_a_saddle_is_sat_on_in_its_middle(self):
        found = 0
        for seed in range(120):
            plan = planned("stool", seed, back="none")
            if plan.variants.outline != "saddle" or plan.variants.seat == "pad":
                continue
            found += 1
            high = max(v[2] for p in plan.parts if p.role == "seat" for m in plan.solids[p.name] for v in m.verts if abs(v[0]) < 0.04)
            self.assertAlmostEqual(plan.sitting[0][2], high, delta=0.002)
        self.assertGreater(found, 3)

    def test_a_sheet_metal_stool_stacks(self):
        plans = [planned("stool", s, legs="sheet") for s in SEEDS]
        self.assertGreater(sum(p.stack is not None for p in plans), len(plans) / 2)
        for p in plans:
            self.assertTrue(2.0 < p.weight[0] < 7.5, p.weight)

    def test_what_turns_is_apart_from_what_stands(self):
        """The seat, its pad and its back turn: no object but the frame and its feet touches the floor, and the seat
        stands over the axis."""
        found = 0
        for seed in range(60):
            plan = planned("stool", seed, place="indoor")
            if not plan.variants.swivels:
                continue
            found += 1
            standing = {p.role for p in plan.parts if p.box[0][2] < 1e-6}
            self.assertLessEqual(standing, {"frame", "feet"})
            turning = [p for p in plan.parts if p.name.startswith(("post ", "crest", "low rail", "panel", "seat", "pad"))]
            self.assertFalse([p.name for p in turning if p.role in ("frame", "feet")], seed)
        self.assertGreater(found, 5)

    def test_who_leans_on_the_edge_tips_a_narrow_one(self):
        plan = next(p for p in (planned("stool", s, height="bar", legs="round", back="none") for s in SEEDS))
        parts = tuple(replace(p, path=((0.6 * p.path[0][0], 0.6 * p.path[0][1], 0.0), *p.path[1:])) if p.name.startswith("leg ") else p
                      for p in plan.parts)
        with mock.patch("families.seats.rules.joint_problem", lambda *_: None), \
                mock.patch("families.seats.rules.crossing_problem", lambda *_: None):
            self.assertIsNone(seat_problem(plan))
            self.assertEqual(seat_problem(replace(plan, parts=parts)).rule, "tips over")

    def test_a_high_stool_without_a_footrest(self):
        plan = planned("stool", 3, height="bar", legs="rod")
        parts = tuple(p for p in plan.parts if p.name != "lower ring")
        problem = seat_problem(replace(plan, parts=parts))
        self.assertEqual(problem.rule, "unlike a measured one")
        self.assertIn("footrest", problem.detail)


class BenchTests(unittest.TestCase):
    def test_who_sits_where(self):
        for seed in SEEDS:
            plan = planned("bench", seed)
            doc = json.loads(json.dumps(plan_to_dict(plan)))
            places, width = doc["sit_at"], doc["dimensions"]["seat_width"]
            self.assertEqual(len(places), doc["persons"])
            self.assertTrue(2 <= len(places) <= 4)
            self.assertAlmostEqual(sum(x for x, _, _ in places), 0.0, places=2)
            if "arm middle" in plan.solids:
                self.assertEqual([x < 0 for x, _, _ in places].count(True), len(places) / 2)
            for (a, *_), (b, *_) in zip(places, places[1:]):
                self.assertGreater(b - a, 0.40)
            self.assertLess(places[-1][0], width / 2 - 0.19)

    def test_a_cast_or_strap_support_is_solid(self):
        """So it weighs what its meshes do, and more than a bench of tube does."""
        for legs, least in (("cast", 30.0), ("strap", 25.0)):
            for seed in SEEDS:
                plan = planned("bench", seed, legs=legs)
                iron = sum(signed_volume(m) for p in plan.parts if p.role == "frame" for m in plan.solids[p.name]) * 7850
                self.assertTrue(all(p.solid == (p.role == "frame") for p in plan.parts))
                self.assertGreater(plan.weight[0], iron)
                self.assertGreater(plan.weight[0], least, (legs, seed))

    def test_one_person_at_its_end_tips_one_whose_legs_stand_far_in(self):
        plan = next(p for p in (planned("bench", s, legs="plank") for s in SEEDS) if p.variants.persons == 3)
        parts = tuple(replace(p, origin=(0.4 * p.origin[0], *p.origin[1:])) if p.name.startswith("end ") else p for p in plan.parts)
        with mock.patch("families.seats.rules.joint_problem", lambda *_: None), \
                mock.patch("families.seats.rules.crossing_problem", lambda *_: None):
            self.assertEqual(seat_problem(replace(plan, parts=parts)).rule, "tips over")

    def test_a_wide_seat_is_held_between_its_ends(self):
        """Slats longer than 0.8 m lie on something between the two sides, but for a folding bench's."""
        for seed in range(60):
            plan = planned("bench", seed)
            if plan.variants.seat == "slatted" and plan.variants.build in ("joined", "tube") and plan.sizes.width > 0.8:
                self.assertTrue(any(p.name.startswith("bearer") for p in plan.parts), seed)


class SharedTests(unittest.TestCase):
    def test_a_stool_belongs_with_the_chair(self):
        """One style, place and colour seed: the same colours in every surface they share."""
        shared = 0
        for style in styles.STYLES:
            for place in styles.PLACES:
                found = {}
                for kind in KINDS:
                    for seed in range(4):
                        for f in planned(kind, seed, style=style, place=place, color_seed=5).finishes.values():
                            self.assertEqual(found.setdefault(f.surface, f.colours), f.colours, (style, place, kind))
                            shared += 1
        self.assertGreater(shared, 150)

    def test_every_part_is_a_closed_mesh_where_the_part_is(self):
        for kind, options in (("stool", {}), ("bench", {}), *(("stool", {"legs": n}) for n in sorted(offered("stool", "legs"))),
                              *(("bench", {"legs": n}) for n in sorted(offered("bench", "legs")))):
            for seed in SEEDS if not options else range(2):
                plan = planned(kind, seed, **options)
                parts = {p.name: p for p in plan.parts}
                for name, meshes in plan.solids.items():
                    for mesh in meshes:
                        at = (kind, options, seed, name)
                        self.assertGreater(signed_volume(mesh), 0.0, at)
                        self.assertGreater(min(face_area(mesh, f) for f in mesh.faces), 1e-10, at)
                        edges = Counter(e for f in mesh.faces for e in zip(f, (*f[1:], f[0])))
                        self.assertEqual(set(edges.values()), {1}, at)
                        self.assertTrue(all((b, a) in edges for a, b in edges), at)
                        if type(parts[name]) in (Bar, Slab):
                            self.assertGreater(min(parts[name].depth(v) for v in mesh.verts), -1.5e-3, at)

    def test_a_colour_seed_changes_colours_only(self):
        for kind in ("stool", "bench"):
            for seed in SEEDS:
                one, two = planned(kind, seed), planned(kind, seed, color_seed=seed + 50)
                self.assertEqual((one.variants, one.sizes, one.parts), (two.variants, two.sizes, two.parts))

    def test_dimensions_are_the_meshes(self):
        for kind in ("stool", "bench"):
            for seed in SEEDS:
                plan = planned(kind, seed)
                lo, hi = bounds([m for some in plan.solids.values() for m in some])
                self.assertAlmostEqual(lo[2], 0.0, places=6)
                self.assertTrue(math.isclose(plan.dims.height, hi[2]) and math.isclose(plan.dims.width, hi[0] - lo[0]))


if __name__ == "__main__":
    unittest.main()
