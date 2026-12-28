"""Tests for how a level of detail catches the light (core/light.py), without Blender:

    make test-pure T=tests/pure_core_light.py
"""
import math
import random
import unittest
from dataclasses import replace
from unittest import mock

from core.light import ALONE, LEAST, POINTS, REACH, TURNED, _mixed, _nearest, _spots, _Surface, corner_normals, creased, light_problem, shaded
from core.levels import LEVELS
from core.mesh import Mesh, box, moved, revolve
from families.vessels.trim import joined

DRUM = ((0.0, 0.0), (0.5, 0.0), (0.5, 1.0), (0.0, 1.0))


def drum(segments: int, outline=DRUM, sharp=(1, 2)):
    return revolve(outline, segments, "a", sharp=sharp)


def edges_of(mesh):
    return tuple(e for f in mesh.faces for e in zip(f, (*f[1:], f[0])))


def crowd(count: int, right, wrong=None, at=lambda n: True):
    """Many small pieces, each 0.04 of the 1 m cube that they stand in: `right` ones, and `wrong` ones where `at` says."""
    return joined([moved(wrong if wrong and at(n) else right, (n % 10 / 10, n // 10 % 10 / 10, n // 100 / 10)) for n in range(count)])


def small(mesh, hard: bool = False):
    return replace(mesh, verts=tuple((0.04 * x, 0.04 * y, 0.04 * z) for x, y, z in mesh.verts), sharp=edges_of(mesh) if hard else mesh.sharp)


def sheet(steps: int, back: bool = False):
    """An open sheet, 1 m square and slightly arched, that looks up, or down."""
    at = [k / steps for k in range(steps + 1)]
    verts = tuple((x, y, 0.1 * math.sin(math.pi * x)) for x in at for y in (0.0, 1.0))
    faces = tuple((2 * k, 2 * k + 2, 2 * k + 3, 2 * k + 1) for k in range(steps))
    return Mesh(verts, tuple(f[::-1] for f in faces) if back else faces, ("a",) * steps)


def problem(full, coarse, level: int = 2, smooth: bool = True):
    return light_problem([*[{"a": shaded(full)}] * level, {"a": shaded(coarse, smooth)}])


class NormalTests(unittest.TestCase):
    def test_a_smooth_corner_is_the_mean_of_its_faces_and_a_hard_one_its_own(self):
        cube = box((-1.0, -1.0, -1.0), (1.0, 1.0, 1.0), "a")
        for f, own in zip(cube.faces, corner_normals(cube)):
            for i, n in zip(f, own):
                for c, v in zip(n, cube.verts[i]):
                    self.assertAlmostEqual(c, v / math.sqrt(3))
        hard = replace(cube, sharp=tuple(e for f in cube.faces for e in zip(f, (*f[1:], f[0]))))
        self.assertEqual(corner_normals(hard), corner_normals(cube, smooth=False))
        self.assertEqual({max(map(abs, n)) for own in corner_normals(hard) for n in own}, {1.0})

    def test_a_hard_ring_parts_the_wall_from_the_ends(self):
        mesh = drum(12)
        for f, own in zip(mesh.faces, corner_normals(mesh)):
            for i, n in zip(f, own):
                x, y, _ = mesh.verts[i]
                want = (2 * x, 2 * y, 0.0) if len(f) == 4 else (0.0, 0.0, math.copysign(1.0, own[0][2]))
                self.assertLess(math.dist(n, want), 1e-9)

    def test_the_nearest_place_of_a_triangle(self):
        dice = random.Random(2)
        for _ in range(300):
            p, *corners = [tuple(dice.uniform(-1, 1) for _ in range(3)) for _ in range(4)]
            shares = _nearest(p, *corners)
            self.assertAlmostEqual(sum(shares), 1.0)
            self.assertGreaterEqual(min(shares), -1e-9)
            least = min(math.dist(p, _mixed((i / 20, j / 20, 1 - (i + j) / 20), corners)) for i in range(21) for j in range(21 - i))
            away = math.dist(p, _mixed(shares, corners))
            self.assertTrue(least - 0.1 < away <= least + 1e-9, (away, least))


    def test_a_weight_by_area_leans_to_the_wide_face(self):
        """A board, whose broad face takes nearly all of a corner shared with its edge."""
        board = box((0.0, 0.0, 0.0), (1.0, 1.0, 0.01), "a")
        up = max(n[2] for own in corner_normals(board, by_area=True) for n in own)
        self.assertGreater(up, 0.999)
        self.assertLess(max(n[2] for own in corner_normals(board) for n in own), 0.6)

    def test_an_angle_makes_edges_hard_but_for_the_soft_ones(self):
        """The sides of a drum of six turn by 60 degrees."""
        mesh = drum(6, sharp=())
        sides = tuple(e for f in mesh.faces for e in zip(f, (*f[1:], f[0])) if mesh.verts[e[0]][2] != mesh.verts[e[1]][2] and 0.4 < math.hypot(*mesh.verts[e[0]][:2]) and 0.4 < math.hypot(*mesh.verts[e[1]][:2]))
        hard = {frozenset(e) for e in creased(mesh, math.radians(50)).sharp}
        self.assertLessEqual({frozenset(e) for e in sides}, hard)
        softly = {frozenset(e) for e in creased(replace(mesh, soft=sides), math.radians(50)).sharp}
        self.assertEqual(softly, hard - {frozenset(e) for e in sides})
        self.assertIn((1, 2), creased(replace(mesh, sharp=((1, 2),)), math.radians(170)).sharp)


class LightTests(unittest.TestCase):
    def test_what_few_points_refuse_is_looked_at_again(self):
        """One of two pieces, of 150 points each, with 20 wrong at first: on more of them it is under the share, or as wrong as before."""
        full, coarse = (joined([drum(n), moved(drum(n), (2.0, 0.0, 0.0))]) for n in (48, 20))
        for wrong, passes in ((20, True), (10 ** 6, False)):
            turns = iter([1.0] * wrong)
            with mock.patch.object(_Surface, "turn", lambda *told: next(turns, 0.0)):
                self.assertEqual(problem(full, coarse, 1) is None, passes)

    def test_fewer_sides_that_shade_smooth_pass(self):
        for level, sides in ((1, 32), (2, 20), (2, 12)):
            self.assertIsNone(problem(drum(48), drum(sides), level), sides)

    def test_a_round_that_became_a_prism_is_flagged(self):
        found = problem(drum(48), drum(8), smooth=False)
        self.assertEqual((found.part, found.rule), ("a", "lit another way at a coarser level"))
        self.assertIsNone(problem(drum(48), drum(48), smooth=False))    # whose sides turn by less than what is allowed
        self.assertLess(math.pi / 48, TURNED)

    def test_a_wall_that_leans_into_a_step_is_flagged(self):
        """The wall ends in a narrow shoulder. Its light is even where a row ends it, or an edge; not where neither does."""
        rounded = (*DRUM[:2], (0.5, 0.93), (0.5, 0.95), (0.45, 0.96), (0.45, 1.0), (0.0, 1.0))
        full, bare = drum(48, rounded, (1, 4, 5)), (*rounded[:2], *rounded[3:])
        self.assertIsNone(problem(full, drum(20, bare, (1, 2, 3, 4))))
        self.assertIn("lit another way", str(problem(full, drum(20, bare, (1, 3, 4)))))

    def test_what_is_left_out_passes(self):
        """A groove round the wall, and a broken edge."""
        grooved = (*DRUM[:2], (0.5, 0.5), (0.497, 0.505), (0.5, 0.51), *DRUM[2:])
        self.assertIsNone(problem(drum(48, grooved, (1, 2, 4, 5)), drum(20)))
        self.assertIsNone(problem(drum(48, (*DRUM[:2], (0.5, 0.996), (0.496, 1.0), DRUM[3]), (1, 2, 3)), drum(20)))

    def test_a_small_piece_is_judged_by_itself(self):
        """Its share of the whole object's surface is slight."""
        def feet(sides: int, **hard):
            foot = replace(drum(sides), **hard)
            return [moved(replace(foot, verts=tuple((0.1 * x, 0.1 * y, 0.1 * z) for x, y, z in foot.verts)), (x, 0.0, 1.0)) for x in (-0.3, 0.3)]
        full, prism = drum(48), drum(6)
        edges = edges_of(prism)
        self.assertIsNone(problem(joined([full, *feet(16)]), joined([drum(20), *feet(6)])))
        self.assertIsNotNone(problem(joined([full, *feet(16)]), joined([drum(20), *feet(6, sharp=edges)])))

    def test_many_small_pieces_are_judged_together(self):
        """However many: each by itself would have no point, or one, which by itself is over what a piece may have."""
        cube = box((0.0, 0.0, 0.0), (1.0, 1.0, 1.0), "a")
        for level, full, right, wrong in ((1, small(drum(16)), small(drum(6)), small(drum(6), hard=True)),      # prisms for rounds
                                          (2, small(cube, hard=True), small(cube, hard=True), small(cube))):    # boxes shaded round
            self.assertIsNotNone(problem(crowd(1000, full), crowd(1000, wrong), level), level)
            was, some = crowd(300, full), crowd(300, right, wrong, at=lambda n: n % 20 == 7)
            self.assertIsNotNone(problem(was, crowd(300, wrong), level), level)
            self.assertIsNone(problem(was, some, level), level)
            near, far = REACH * LEVELS[level].slack, LEVELS[level].outline
            surface, (spots,) = _Surface(shaded(was), LEVELS[-1].outline), _spots(shaded(some), 1.0)
            self.assertTrue(any(surface.turn(p, *how, near, far) > TURNED for p, *how in spots), level)     # it lets some spots pass

    def test_an_open_piece_that_faces_away_is_flagged(self):
        full = sheet(24)
        self.assertIsNone(problem(full, sheet(10)))
        found = problem(full, sheet(10, back=True))
        self.assertEqual((found.part, found.rule), ("a", "faces away from level 0's surface"))
        both = joined([full, moved(sheet(24, back=True), (0.0, 0.0, -0.002))])     # a sheet with a back of its own may lose either
        self.assertIsNone(problem(both, sheet(10, back=True)))
        self.assertIsNone(problem(full, moved(sheet(10, back=True), (0.0, 0.0, -0.05))))    # it lies on no surface of level 0

    def test_an_object_may_be_excepted(self):
        full, prism = ({"a": shaded(drum(48)), "b": shaded(drum(48))}, {"a": shaded(drum(8), False), "b": shaded(drum(20))})
        self.assertIsNone(light_problem([full, full, prism], {"a": "a reason"}))
        self.assertEqual(light_problem([full, full, prism], {"b": "a reason"}).part, "a")

    def test_the_work_is_bounded(self):
        """However many pieces an object has, and however large a triangle is."""
        most = POINTS + (ALONE + 1) * (LEAST + 1)
        for size in (1.0, 0.5):     # the pieces are small ones beside it, and are not
            self.assertLessEqual(sum(map(len, _spots(shaded(crowd(400, small(drum(6)))), size))), most)
        slant = shaded(Mesh(((0.0, 0.0, 1.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)), ((0, 1, 2),), ("a",)))
        self.assertLess(len(_Surface(slant, 0.02).cells), 4 * 51 ** 2)
