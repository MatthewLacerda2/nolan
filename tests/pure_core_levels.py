"""Tests for the levels of detail (core/levels.py, `Detail` in core/mesh.py) and for the checks that every family's
levels are held to (tests/levels.py), without Blender:

    make test-pure T=tests/pure_core_levels.py
"""
import math
import random
import unittest
from dataclasses import replace

from core.levels import LEVELS, _picture, by_level, detail_at, level_name, outline_problem, ranges_at, shown, size_of, solid_of
from core.mesh import FULL, Detail, box, moved, revolve, signed_volume
from core.rules import CEILING
from tests.levels import levels_problem, mesh_problem

DRUM = ((0.0, 0.0), (0.5, 0.0), (0.5, 1.0), (0.0, 1.0))


def drum(segments: int):
    return revolve(DRUM, segments, "a", sharp=(1, 2))


def beside(mesh, *more):
    """Several meshes as a level's objects."""
    return {f"part {i}": (m, 0.0) for i, m in enumerate((mesh, *more))}


class DetailTests(unittest.TestCase):
    def test_full_detail_leaves_nothing_out(self):
        line = [[(0.0, 0.0, float(k))] for k in range(5)]
        self.assertEqual(FULL.kept(line), [0, 1, 2, 3, 4])
        self.assertEqual(detail_at(0, 3.0), FULL)

    def test_a_level_keeps_the_rings_that_stand_out_by_more_than_its_slack(self):
        line = [[(x, 0.0, float(z))] for z, x in enumerate((0.0, 0.05, 0.0, 0.3, 0.0, 0.0))]
        self.assertEqual(Detail(0.5, 0.1).kept(line), [0, 2, 3, 4, 5])
        self.assertEqual(Detail(0.5, 0.4).kept(line), [0, 5])
        self.assertEqual(Detail(0.5, 0.4).kept(line, fixed=(1,)), [0, 1, 5])
        two = [[(0.0, 0.0, float(z)), (1.0, y, float(z))] for z, y in enumerate((0.0, 0.3, 0.0))]
        self.assertEqual(Detail(0.5, 0.1).kept(two), [0, 1, 2])         # any of a ring's points

    def test_no_ring_left_out_is_farther_off_than_the_slack(self):
        arc = [[(math.cos(a), 0.0, math.sin(a))] for a in (math.pi * k / 60 for k in range(61))]
        kept = Detail(1.0, 0.01).kept(arc)
        self.assertLess(len(kept), 20)
        for i, j in zip(kept, kept[1:]):        # the sagitta of the arc between two that stay
            self.assertLess(1 - math.cos(math.pi * (j - i) / 120), 0.01 + 1e-9)

    def test_at_most_never_adds_slack(self):
        self.assertEqual(Detail(0.5, 0.2).at_most(0.1), Detail(0.5, 0.1))
        self.assertEqual(Detail(0.5, 0.2).at_most(0.3), Detail(0.5, 0.2))
        with self.assertRaises(ValueError):
            Detail(0.5, -0.1)


class NameTests(unittest.TestCase):
    def test_an_object_with_nothing_left_keeps_its_last_level(self):
        names = ["Wall_LOD0", "Wall_LOD1", "Wall_LOD2", "Bolt_LOD0", "Sill_LOD0.001", "Sill_LOD1.001"]
        self.assertEqual(by_level(names, (0, 1, 2)), {
            0: ["Wall_LOD0", "Bolt_LOD0", "Sill_LOD0.001"], 1: ["Wall_LOD1", "Bolt_LOD0", "Sill_LOD1.001"],
            2: ["Wall_LOD2", "Bolt_LOD0", "Sill_LOD1.001"]})
        self.assertEqual(shown({"Bolt": (0, 1), "Late": (2,)}, 1), {"Bolt": 1})
        self.assertEqual(level_name("Wall", 2), "Wall_LOD2")


class OutlineTests(unittest.TestCase):
    def test_an_asset_may_measure_less_where_its_outline_may_stray(self):
        """A round top of 11 sides is narrower than one of 48 by more than a rounding, and within the outline's tolerance."""
        across = [max(x for x, _, _ in drum(n).verts) - min(x for x, _, _ in drum(n).verts) for n in (48, 11)]
        self.assertLess(across[1], across[0] - 0.005)
        (least, most), = ranges_at(2, ((across[0], across[0]),), 1.0)
        self.assertTrue(least <= across[1] <= most)
        self.assertGreater(least, 0.95)

    def test_fewer_segments_keep_the_outline(self):
        levels = [solid_of([(drum(n), 0.0)]) for n in (48, 32, 20)]
        self.assertAlmostEqual(size_of(levels[0]), 1.0)
        self.assertIsNone(outline_problem(levels))

    def test_too_few_do_not(self):
        problem = outline_problem([solid_of([(drum(n), 0.0)]) for n in (48, 32, 5)])
        self.assertEqual(problem.rule, "lost at a coarser level")
        self.assertIn("level 2", problem.detail)

    def test_a_part_lost_or_added_is_flagged_and_a_slight_one_is_not(self):
        """From every side: a knob on one is behind the drum from another."""
        for level in (1, 2):
            for size, flagged in ((3.0 * LEVELS[level].outline, True), (0.5 * LEVELS[level].outline, False)):
                for x, y, z in ((0.5, 0.0, 0.5), (0.0, -0.5, 0.5), (0.0, 0.0, 1.0)):
                    knob = box((x - size, y - size, z - size), (x + size, y + size, z + size), "a")
                    bare, knobbed = solid_of([(drum(48), 0.0)]), solid_of([(drum(48), 0.0), (knob, 0.0)])
                    for full, coarse, rule in ((knobbed, bare, "lost"), (bare, knobbed, "added")):
                        problem = outline_problem([full, *[full] * (level - 1), coarse])
                        self.assertEqual(problem is not None, flagged, (level, size, x, y, z, rule))
                        if problem:
                            self.assertIn(rule, problem.rule)

    def test_a_crown_may_lose_a_leafs_tip_and_not_a_branch(self):
        """A stray too far for any other asset passes under a loose outline where it is a thin bit of the picture, and no wider one does."""
        for width, passes in ((0.004, True), (0.1, False)):
            tip = box((0.5, -width / 2, 0.5), (0.56, width / 2, 0.5 + width), "a")
            for levels in ((beside(drum(48), tip), beside(drum(40))), (beside(drum(48)), beside(drum(40), tip))):
                solids = [solid_of(own.values()) for own in levels]
                self.assertIsNotNone(outline_problem(solids), width)
                self.assertEqual(outline_problem(solids, loose=True) is None, passes, width)

    def test_a_picture_holds_every_cell_a_triangle_touches_and_few_more(self):
        dice = random.Random(1)
        for _ in range(500):
            xs, ys = ([dice.choice((dice.uniform(1, 12), float(dice.randint(1, 12)))) for _ in range(3)] for _ in range(2))
            rows = _picture(xs, ys, [(0, 1, 2)], 14)
            for i in range(11):
                for j in range(11 - i):
                    x, y = (at[0] * i / 10 + at[1] * j / 10 + at[2] * (10 - i - j) / 10 for at in (xs, ys))
                    self.assertTrue(any(rows[int(y + e)] >> int(x + d) & 1 for d in (-1e-9, 1e-9) for e in (-1e-9, 1e-9)))
            area = abs((xs[1] - xs[0]) * (ys[2] - ys[0]) - (xs[2] - xs[0]) * (ys[1] - ys[0])) / 2
            self.assertLessEqual(sum(row.bit_count() for row in rows), area + 2 * (max(xs) - min(xs) + max(ys) - min(ys)) + 4)

    def test_the_tolerance_goes_with_the_size(self):
        """The same drum and the same knob, ten times as large."""
        def grown(mesh):
            return replace(mesh, verts=tuple((10 * x, 10 * y, 10 * z) for x, y, z in mesh.verts))
        knob = box((0.45, -0.03, 0.45), (0.53, 0.03, 0.55), "a")
        for change in (lambda mesh: mesh, grown):
            full = solid_of([(change(drum(48)), 0.0), (change(knob), 0.0)])
            self.assertIsNotNone(outline_problem([full, solid_of([(change(drum(48)), 0.0)])]))


class SharedCheckTests(unittest.TestCase):
    """What tests/levels.py flags, and what it passes."""

    def test_one_object_that_gets_heavier_is_flagged_though_the_asset_does_not(self):
        plain, finer = drum(12), drum(20)
        levels = [{"A": (drum(48), 0.0), "B": (plain, 0.0)}, {"A": (drum(32), 0.0), "B": (finer, 0.0)}]
        self.assertIn("B at level 1", levels_problem(levels))

    def test_a_surface_that_may_be_lit_another_way_loosens_no_outline(self):
        tip, gone = (box((0.45, -0.002, 0.5), (x, 0.002, 0.504), "a") for x in (0.56, 0.46))
        levels = [beside(drum(48), tip), beside(drum(40), gone)]
        self.assertIn("outline: lost", levels_problem(levels, relit=["part 0", "part 1"]) or "nothing")
        self.assertIsNone(levels_problem(levels, relit=["part 0", "part 1"], loose=True))

    def test_what_hangs_is_held_to_the_ceiling(self):
        levels = [{"A": (drum(n), -1.0)} for n in (48, 32, 20)]
        self.assertIn("below the ground", levels_problem(levels))
        self.assertIsNone(levels_problem(levels, sides=(CEILING,)))
        self.assertIn("above the ceiling", levels_problem([{"A": (mesh, -0.9)} for own in levels for mesh, _ in own.values()], sides=(CEILING,)))

    def test_good_levels_pass(self):
        self.assertIsNone(levels_problem([beside(drum(n)) for n in (48, 32, 20)]))
        bolt = box((0.0, -0.505, 0.5), (0.01, -0.45, 0.51), "a")     # nothing is left of it at level 1
        self.assertIsNone(levels_problem([beside(drum(48), bolt), beside(drum(32))]))

    def test_bad_ones_are_flagged(self):
        full, half = drum(48), drum(32)
        for coarse, words in (
                (beside(replace(half, faces=half.faces[1:])), "part 0 at level 1: not closed"),
                (beside(replace(half, faces=tuple(f[::-1] for f in half.faces))), "inside out"),
                (beside(moved(half, (0.0, 0.0, -0.001))), "below the ground"),
                (beside(half, half), "part 1 at level 1: not in level 0"),
                ({"part 0": (moved(half, (0.0, 0.0, -0.1)), 0.1)}, "part 0 at level 1: another origin"),
                (beside(replace(half, sharp=())), "part 0: lit another way"),
                (beside(full), "192 triangles, and [192] at the levels before it"),
                (beside(drum(5)), "outline: lost")):
            self.assertIn(words, levels_problem([beside(full), coarse]) or "nothing", words)

    def test_a_level_may_repeat_the_last_but_not_the_first_or_grow(self):
        full, half, coarse = (beside(drum(n)) for n in (48, 32, 24))
        self.assertIsNone(levels_problem([full, half, half]))
        self.assertIn("level 2: 128 triangles, and [192, 96]", levels_problem([full, coarse, half]))

    def test_a_piece_inside_out_is_flagged_beside_a_good_one(self):
        good, bad = drum(16), moved(drum(16), (2.0, 0.0, 0.0))
        self.assertGreater(signed_volume(good), 0)
        both = replace(good, verts=good.verts + bad.verts, roles=good.roles * 2, uvs=(), sharp=(),
                       faces=good.faces + tuple(tuple(i + len(good.verts) for i in f[::-1]) for f in bad.faces))
        self.assertIsNone(mesh_problem(good))
        self.assertIn("inside out", mesh_problem(both))
