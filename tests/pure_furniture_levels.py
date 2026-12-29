"""What each shared part of core/furniture becomes at a coarser level, and what the checks of tests/furniture_levels.py flag and pass. The
families' own sweeps, each in its file, hold whole pieces.

    make test-pure T=tests/pure_furniture_levels.py
"""
import math
import unittest
from collections import Counter
from dataclasses import replace
from types import SimpleNamespace
from unittest import mock

from core.furniture.boards import board as plank
from core.furniture.coarser import fewer_rings, fluted, kept_grid, kept_round, lost, section_of, shaded_edges, softened
from core.furniture.handles import KNOBS
from core.furniture.lines import oval
from core.furniture.members import SHAPES, basket, leg
from core.furniture.parts import FIRST, Bar, Rush, Slab, Weave, sunk
from core.furniture.soft import Folds, Quilt, Soft, Wrap, bowed, folds, squared
from core.furniture.solids import joined, part_mesh, relit, role_meshes
from core.levels import LEVELS, detail_at
from core.light import _mixed, _nearest, creased, light_problem, shaded
from core.mesh import FULL, bounds, box, cut, dot, face_normal, norm, triangles
from core.streams import streams
from tests.furniture_levels import forced_values, planned, small_problem, through_problem
from tests.levels import mesh_problem

UP, X, Y = (0.0, 0.0, 1.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)
SIZE = 1.0          # of the object that each part is taken to be in, m
HARD = math.radians(50)


def rectangle(a: float, b: float) -> tuple:
    return (-a, -b), (a, -b), (a, b), (-a, b)


def cushion(**more) -> Soft:
    outline = bowed(0.6, 0.55, 0.05, (0.01, 0.008))
    made = {"crown": (0.0, 0.035), "folds": folds(streams("levels", "cushion", 1)("folds")), "full": 0.012, "edge": 0.012, "blind": ("under",), "grid": squared(outline)}
    return Soft("cushion", "cushion", (0.0, 0.0, 0.4), X, Y, outline, 0.09, **{**made, **more})


ROUND_TOP = Slab("top", "top", (0.0, 0.0, 0.7), X, Y, oval(0.7, 0.7, 2.0), 0.03, edge=0.003)
LEG = leg("leg", (0.0, 0.0, 0.0), (0.0, 0.0, 0.7), 0.04, SHAPES["round"], (), False)
WOVEN = Weave("seat", "seat", (0.0, 0.0, 0.4), X, Y, oval(0.4, 0.4, 2.4), 0.006, curve=(-0.004, 0.0))
PARTS = {
    "a turned leg": LEG, "a square leg": leg("leg", (0.0, 0.0, 0.0), (0.0, 0.0, 0.7), 0.04, SHAPES["tapered"], (), True),
    "a round top": ROUND_TOP, "a dished seat": replace(ROUND_TOP, dish=0.012), "a board": plank("side", "body", (0.0, 0.0, 0.0), (0.02, 0.4, 0.9), "x"),
    "a bent back": Slab("back", "back", (0.0, 0.0, 0.6), X, UP, rectangle(0.2, 0.15), 0.012, curve=(-0.03, 0.0)),
    "a hoop": Bar("hoop", "frame", tuple((0.2 * math.cos(a), 0.2 * math.sin(a), 0.5) for a in (math.pi * k / 24 for k in range(48))), 0.02, 0.02, UP, closed=True),
    "a cushion": cushion(), "one in rings": cushion(grid=None), "a piped one": cushion(piped=("under", "top"), buttons=((0.0, 0.0),)),
    "a fringed one": cushion(fringe=0.03), "a flanged one": cushion(flange=0.03), "a weave": WOVEN, "a checked weave": replace(WOVEN, checks=True),
    "an open weave": replace(WOVEN, pitch=0.013, strand=0.55), "cords": replace(WOVEN, pitch=0.026, strand=0.31, ways=(0,)),
    "a tufted panel": Quilt("quilt", "body", (0.0, 0.0, 0.7), X, UP, bowed(0.8, 0.3, 0.02), 0.024, pitch=(0.16, 0.14), rows=3),
    "a channelled one": Quilt("quilt", "body", (0.0, 0.0, 0.7), X, UP, bowed(0.8, 0.3, 0.02), 0.024, pitch=(0.10, 0.14), pattern="channels"),
    "a rush seat": Rush("seat", "seat", (0.0, 0.0, 0.4), X, Y, rectangle(0.2, 0.18), 0.03, corners=rectangle(0.2, 0.18)),
    "a shell": Wrap("shell", "body", tuple((0.35 * math.cos(a), 0.35 * math.sin(a)) for a in (math.pi * k / 20 for k in range(21))), 0.1, (0.7,) * 21, 0.08, full=0.01),
    "a basket": basket("base", "body", (0.0, 0.0, 0.1), X, Y, (0.7, 0.6, 0.3), 0.03),
}


class PartTests(unittest.TestCase):
    def test_every_part_is_closed_at_every_level_and_takes_fewer_triangles(self):
        for name, part in PARTS.items():
            counts = []
            for level in range(len(LEVELS)):
                meshes = part_mesh(part, detail_at(level, SIZE))
                for mesh in meshes:
                    self.assertIsNone(mesh_problem(mesh), (name, level))
                    self.assertEqual([len(f) for f in mesh.faces], [len(c) for c in mesh.uvs], (name, level))
                counts.append(sum(map(triangles, meshes)))
            if name != "cords":             # which are as plain as they can be
                self.assertGreater(counts[0], counts[2], (name, counts))
            self.assertEqual(counts, sorted(counts, reverse=True), name)

    def test_full_detail_leaves_nothing_out(self):
        for name, part in PARTS.items():
            self.assertEqual(part_mesh(part), part_mesh(part, detail_at(0, SIZE)), name)

    def test_a_broken_edge_goes_and_a_board_is_a_box(self):
        side = PARTS["a board"]
        mesh, = part_mesh(side, detail_at(1, SIZE))
        self.assertEqual((len(mesh.verts), triangles(mesh)), (8, 12))
        self.assertEqual(bounds([mesh]), bounds(part_mesh(side)))
        self.assertGreater(triangles(part_mesh(side, detail_at(1, 0.2))[0]), 12)     # in a small object it is still seen

    def test_a_cushion_keeps_its_plumpness(self):
        """How far its middle stands out, and how far out its wall."""
        full, = part_mesh(PARTS["a cushion"])
        for level in (1, 2):
            for some, was in zip(bounds(part_mesh(PARTS["a cushion"], detail_at(level, 2.0))), bounds([full])):
                self.assertLess(math.dist(some, was), 2.5 * detail_at(level, 2.0).slack, level)

    def test_seams_and_buttons_go_when_they_are_under_the_slack(self):
        piped = PARTS["a piped one"]
        self.assertEqual([len(part_mesh(piped, detail_at(level, size))) for level, size in ((0, 1.0), (1, 1.0), (1, 6.0), (2, 1.0), (2, 2.0))], [4, 4, 1, 4, 1])

    def test_piping_lies_on_its_cushion(self):
        """The middle of a cord is about as near the cloth as at level 0, on which it lies half sunk: were it to stand clear, a dark groove would run
        beside it."""
        arm = Soft("arm", "body", (0.0, 0.0, 0.4), X, UP, bowed(0.12, 0.45, 0.024), 0.7, edge=0.012, crown=(0.0, 0.010), full=0.006, puff=0.7, blind=("under",))
        for part in (cushion(), cushion(grid=None), arm, replace(arm, grid=squared(arm.outline))):
            for level in (0, 1, 2):
                cloth, cord = part_mesh(replace(part, piped=("top",)), detail_at(level, SIZE))
                faces = [tuple(cloth.verts[f[k]] for k in corners) for f in cloth.faces for corners in cut(cloth, f)]
                middles = [tuple(sum(c) / 5 for c in zip(*cord.verts[i:i + 5])) for i in range(0, len(cord.verts), 5)]
                off = [min(math.dist(p, _mixed(_nearest(p, *some), some)) for some in faces) for p in middles[::max(1, len(middles) // 12)]]
                self.assertLess(sum(off) / len(off), 0.5 * part.cord, (part.name, part.grid, level))

    def test_a_close_weave_is_a_sheet_and_an_open_one_strands(self):
        self.assertEqual(len(part_mesh(WOVEN, detail_at(1, SIZE))), 1)
        self.assertGreater(len(part_mesh(PARTS["an open weave"], detail_at(1, SIZE))), 30)
        self.assertEqual(len(part_mesh(PARTS["an open weave"], detail_at(2, SIZE))), 1)

    def test_a_checked_weave_keeps_its_two_colours(self):
        """Side by side, each about half of the sheet."""
        for level in (1, 2):
            mesh, = part_mesh(PARTS["a checked weave"], detail_at(level, SIZE))
            shares = Counter()
            for f, role in zip(mesh.faces, mesh.roles):
                shares[role] += max(0.0, face_normal(mesh, f)[2])
            self.assertEqual(set(shares), {"seat", "seat 2"})
            self.assertLess(abs(shares["seat"] / shares["seat 2"] - 1), 0.1)

    def test_a_weave_faces_as_its_sheet_does(self):
        """The check of light is not asked of a weave (`relit`): here the way its broad faces look."""
        for name in ("a weave", "a checked weave", "an open weave"):
            for level in (1, 2):
                for mesh in part_mesh(PARTS[name], detail_at(level, SIZE)):
                    faces = [face_normal(mesh, f) for f in mesh.faces]
                    broad = max(math.sqrt(dot(n, n)) for n in faces)
                    for n in faces:
                        if math.sqrt(dot(n, n)) > 0.9 * broad:
                            self.assertGreater(abs(norm(n)[2]), math.cos(math.radians(10)), (name, level))

    def test_the_tufts_of_a_fringe_stay_as_far_apart(self):
        """All round it, its corners too, at a level where two and two are one: each gap between two next to each other is within those of level 0."""
        def gaps(level: int) -> list[float]:
            tufts = part_mesh(replace(PARTS["a fringed one"], folds=Folds()), detail_at(level, SIZE))[1:]
            roots = [tuple(sum(c) / 4 for c in zip(*m.verts[:4])) for m in tufts]
            wide = [math.dist(m.verts[0], m.verts[1]) for m in tufts]
            self.assertEqual(level == 2, max(wide) > 1.5 * min(wide))
            return [math.dist(roots[k - 1], roots[k]) - (wide[k - 1] + wide[k]) / 2 for k in range(1, len(roots))]
        full = gaps(0)
        for level in (1, 2):
            some = gaps(level)
            self.assertGreater(min(some), min(full) - 5e-4, level)
            self.assertLess(max(some), max(full) + 5e-4, level)

    def test_a_pleat_shades_hard_and_nothing_else_of_a_tufted_panel(self):
        """The padding stands higher to both sides of the middle of each edge that is told to be hard, and each two buttons next to each other
        are joined by such edges, as an outer one is to the edge."""
        for rows, tall in ((1, 0.10), (2, 0.12), (3, 0.16), (4, 0.20), (5, 0.25)):
            quilt = replace(PARTS["a tufted panel"], outline=bowed(0.8, 2 * tall, 0.02), rows=rows)
            for level, size in ((1, 0.8), (1, 2.0), (2, 1.0), (2, 2.0)):
                mesh, half = part_mesh(quilt, detail_at(level, size))[0], set()
                for ends in mesh.sharp:
                    (u, z), (p, q) = ((mesh.verts[i][0], mesh.verts[i][2] - 0.7) for i in ends)
                    a, b, long = (u + p) / 2, (z + q) / 2, math.dist((u, z), (p, q))
                    x, y = 0.006 * (q - z) / long, 0.006 * (u - p) / long
                    low, *beside = (quilt.stands(a + k * x, b + k * y) for k in (0, 1, -1))
                    self.assertTrue(low < 0.01 and min(beside) > 0.05, (rows, level, size, (u, z), (p, q), low, beside))
                    half.add((round(a, 3), round(b, 3)))
                studs = [(u, v) for u, v in quilt.studs]
                pairs = [(s, t) for s in studs for t in studs if abs(t[0] - s[0] - 0.08) < 1e-6 and abs(abs(t[1] - s[1]) - 0.07) < 1e-6]
                self.assertEqual(bool(pairs), rows > 1)
                for s, t in pairs:
                    way = [abs((a - s[0]) * (t[1] - s[1]) - (b - s[1]) * (t[0] - s[0])) < 1e-4 and s[0] < a < t[0] for a, b in half]
                    self.assertTrue(any(way), (rows, level, size, s, t))
                for u, v in studs:              # and from an outer one straight on, past the last row
                    if rows > 1 and abs(v) > max(abs(b) for _, b in studs) - 1e-6:
                        self.assertTrue(any(abs(a - u) < 1e-3 and b / v > 1 for a, b in half), (rows, level, size, u, v))

    def test_the_cords_of_a_rush_seat_are_shaded_by_how_far_their_sides_reach(self):
        seat, detail = PARTS["a rush seat"], detail_at(1, SIZE)
        with mock.patch("core.furniture.solids.shaded_edges", wraps=shaded_edges) as told:
            cords = part_mesh(seat, detail)[1:]
        self.assertGreater(len(cords), 100)
        self.assertEqual({call.args[-1] for call in told.call_args_list}, {section_of(seat.cord / 2, seat.cord / 2, 6, detail, HARD)[2]})

    def test_a_wound_seat_loses_its_cords_and_no_height(self):
        seat = PARTS["a rush seat"]
        (low, high), some = bounds(part_mesh(seat)), part_mesh(seat, detail_at(2, SIZE))
        self.assertEqual(len(some), 1)
        for one, two in zip((low, high), bounds(some)):
            self.assertLess(math.dist(one, two), 0.006)

    def test_a_plain_basket_that_stands_in_another_is_not_in_the_plane_of_its_side(self):
        """The arm of a wicker sofa, sunk by 15 mm: two flat sheets in one plane would flicker."""
        arm = basket("arm", "body", (0.285, 0.0, 0.385), X, Y, (0.13, 0.5, 0.3), 0.03)
        [mesh] = part_mesh(arm, detail_at(2, 3.0))
        self.assertLess(triangles(mesh), 100)
        for _, y, z in mesh.verts:
            self.assertTrue(z > 0.4 or abs(y) < 0.247, (y, z))

    def test_a_foot_and_a_runner_stay_on_the_floor(self):
        runner = replace(PARTS["a hoop"], path=tuple((x, y, 0.01) for x, y, _ in PARTS["a hoop"].path))
        for part in (LEG, runner):
            for level in (1, 2):
                self.assertAlmostEqual(bounds(part_mesh(part, detail_at(level, SIZE)))[0][2], 0.0, places=9)


class LineTests(unittest.TestCase):
    def test_a_round_keeps_enough_places_and_those_furthest_out(self):
        ring = [[(math.cos(a), math.sin(a), 0.0)] for a in (2 * math.pi * k / 48 for k in range(48))]
        for size in (0.5, 5.0, 500.0):
            keep = kept_round(ring, detail_at(2, size))
            self.assertGreaterEqual(len(keep), 4)
            self.assertLessEqual({0, 12, 24, 36}, set(keep))
        self.assertEqual(kept_round(ring, FULL), list(range(48)))

    def test_the_opposite_sides_of_a_grid_keep_as_many(self):
        outline = bowed(0.6, 0.5, 0.05, (0.02, 0.0))
        nu, nv = squared(outline)
        first = 2 + nv + nu + nv            # the front left corner's
        ring = [outline[(first + k) % len(outline)] for k in range(len(outline))]
        keep, across = kept_grid([[(*p, 0.0)] for p in ring], nu, detail_at(1, SIZE))
        self.assertEqual(len(keep) % 2, 0)
        self.assertLess(len(keep), len(outline))
        self.assertLess(math.dist(ring[keep[across]], (0.3, -0.25)), 0.03)
        self.assertLess(math.dist(ring[keep[len(keep) // 2]], (0.3, 0.25)), 0.03)

    def test_a_corner_of_a_round_shades_soft_and_a_square_one_hard(self):
        ring = [(math.cos(a), math.sin(a), 0.0) for a in (2 * math.pi * k / 12 for k in range(12))]
        self.assertEqual(softened(ring, [0, 3, 6, 9], HARD), [0, 1, 2, 3])
        square = [(x, y, 0.0) for x, y in ((-1, -1), (0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0))]
        self.assertEqual(softened(square, [0, 2, 4, 6], HARD), [])

    def test_a_thin_rod_of_hard_sides_is_a_prism_of_every_other_one(self):
        """Its sides look the ways that some of the full one's do; a thicker one keeps them all, and one of many is a smooth round."""
        def ways(section):
            return {round(math.degrees(math.atan2(a[0] - b[0], b[1] - a[1]))) % 360 for a, b in zip(section, (*section[1:], section[0]))}
        full = section_of(0.0016, 0.0016, 6, FULL, HARD)[0]
        thin, soft, _ = section_of(0.0016, 0.0016, 6, detail_at(1, SIZE), HARD)
        self.assertEqual((len(thin), soft), (3, False))
        self.assertLess(ways(thin), ways(full))
        self.assertEqual(len(section_of(0.01, 0.01, 6, detail_at(1, SIZE), HARD)[0]), 6)
        self.assertEqual(section_of(0.02, 0.02, 16, detail_at(1, SIZE), HARD)[1], True)

    def test_a_ring_that_shades_hard_does_with_fewer_rings_too(self):
        rings = [[(r * math.cos(a), r * math.sin(a), z) for a in (math.pi * k / 4 for k in range(8))] for r, z in ((1, 0), (1, 1), (0.99, 1.02), (0.5, 1.2), (0.4, 2))]
        hard, soft = shaded_edges(rings, [0, 1, 3, 4], False, HARD, True)
        self.assertEqual({a // 8 for a, _ in hard}, {0, 1, 2, 3})            # both ends, the shoulder and the neck
        self.assertTrue(all(b - a == 8 for a, b in soft))
        self.assertEqual(shaded_edges(rings, [0, 1, 3, 4], False, math.radians(100), True)[0], ())

    def test_fewer_rings_stay_where_they_are_and_so_do_their_uvs(self):
        hoop = PARTS["a hoop"]
        for part, closed in ((LEG, False), (hoop, True)):
            full = part_mesh(part)[0]
            n = 12
            section = section_of(part.width / 2, part.height / 2, n, FULL, HARD)[0]
            keep = [0, 1, *range(3, len(part.path), 2)] if closed else [0, len(part.path) // 2, len(part.path) - 1]
            left = fewer_rings(full, section, part.path, keep, closed)
            self.assertIsNone(mesh_problem(left))
            self.assertLessEqual(set(left.verts), set(full.verts))
            was = {(full.verts[i], tuple(round(c, 6) for c in uv)) for f, corners in zip(full.faces, full.uvs) for i, uv in zip(f, corners)}
            for f, corners in zip(left.faces, left.uvs):
                for i, uv in zip(f, corners):
                    self.assertIn((left.verts[i], tuple(round(c, 6) for c in uv)), was)

    def test_what_goes_in_and_out_is_fluted(self):
        waves = [(math.cos(a) * (1 + 0.1 * (k % 2)), math.sin(a) * (1 + 0.1 * (k % 2)), 0.0) for k, a in ((k, math.pi * k / 12) for k in range(24))]
        self.assertTrue(fluted(waves))
        self.assertFalse(fluted([(*p, 0.0) for p in oval(1.0, 0.6, 3.0)]))

    def test_a_part_smaller_than_what_is_made_is_gone(self):
        stud = Bar("stud", "handle", ((0.0, 0.0, 0.0), (0.0, 0.0, 0.004)), 0.004, 0.004)
        self.assertEqual([lost(stud, detail_at(level, SIZE)) for level in (0, 1, 2)], [False, False, True])
        self.assertEqual(part_mesh(stud, detail_at(2, SIZE)), [])


class PieceTests(unittest.TestCase):
    def roles(self, parts, level: int, mesh_of=part_mesh):
        return role_meshes(parts, {p.name: mesh_of(p) for p in parts}, [r for r in ("frame", "handle") if any(p.role == r for p in parts)], level, lambda role: HARD, mesh_of)

    def test_a_role_with_nothing_left_is_not_there(self):
        stud = Bar("stud", "handle", ((0.0, 0.0, 0.0), (0.0, 0.0, 0.004)), 0.004, 0.004)
        far = replace(stud, name="far", path=tuple((x + 1.5, y, z) for x, y, z in stud.path))
        self.assertEqual(set(self.roles([LEG, stud, far], 0)), {"frame", "handle"})
        self.assertEqual(set(self.roles([LEG, stud, far], 2)), {"frame"})

    def test_a_level_that_would_be_heavier_is_as_the_one_before(self):
        def mesh_of(part, detail=FULL, angle=HARD):
            return part_mesh(part, detail_at(1, SIZE) if detail == detail_at(1, 0.7) else FULL)
        lighter = self.roles([LEG], 1, mesh_of)["frame"]
        self.assertLess(triangles(lighter), triangles(self.roles([LEG], 0, mesh_of)["frame"]))
        self.assertEqual(self.roles([LEG], 2, mesh_of)["frame"], lighter)

    def test_only_what_is_woven_both_ways_is_excepted_from_the_check_of_light(self):
        self.assertEqual(set(relit([LEG, WOVEN, PARTS["cords"], PARTS["a basket"]])), {"Seat", "Body"})
        self.assertEqual(relit([LEG, PARTS["cords"]]), {})


class CheckTests(unittest.TestCase):
    """What tests/furniture_levels.py flags and what it passes."""

    def test_an_option_is_forced_or_it_fails(self):
        """Each of several names by itself and none of them, both ends of a number, and what no kind takes is not left out without a word."""
        def family(*names: str, **more):
            def add_arguments(parser) -> None:
                parser.add_argument("--kind", default="a", choices=("a", "b"))
                parser.add_argument(*names, default=None, **more)

            def spec_from_args(args) -> None:
                if getattr(args, "gaps", None) == ["oven"] or getattr(args, "lights", None) in (1, 9, 10, 11, 12) or getattr(args, "lights", None) and args.kind == "b":
                    raise ValueError
            return SimpleNamespace(add_arguments=add_arguments, spec_from_args=spec_from_args)
        self.assertEqual(forced_values(family("--gaps", nargs="*", choices=("cooker", "fridge")), ["b"]), [("b", "gaps", v) for v in ([], ["cooker"], ["fridge"])])
        self.assertEqual(forced_values(family("--lights", type=int), ["a", "b"]), [("a", "lights", 2), ("a", "lights", 8)])
        self.assertEqual(forced_values(family("--color-seed", type=int), ["a"]), [])
        for wrong, told in ((family("--gaps", nargs="*", choices=("cooker", "oven")), "no kind takes"), (family("--width", type=float), "say in SPANS")):
            with self.assertRaisesRegex(AssertionError, told):
                forced_values(wrong, ["a"])

    def test_what_comes_through_or_apart_is_flagged_at_any_mix_of_levels(self):
        front, behind = box((-0.5, -0.02, 0.0), (0.5, 0.0, 1.0), "a"), box((-0.45, 0.0, 0.05), (0.45, 0.3, 0.95), "b")
        proud = box((-0.45, -0.03, 0.05), (0.45, 0.3, 0.95), "b")
        narrow = box((-0.5, -0.02, 0.0), (0.1, 0.0, 1.0), "a")
        good = {"Front": front, "Behind": behind}
        self.assertIsNone(through_problem([good, good, good]))
        self.assertIn("Behind shows through Front at level 0", through_problem([good, good, {**good, "Behind": proud}]))
        self.assertIn("shows through Front at level 1", through_problem([good, {**good, "Front": narrow}, good]))

    def test_a_thin_thing_that_was_there_is_no_fault(self):
        """A wire before a board, thinner than a cell: at level 0 it may fall between two places that are looked at."""
        board, size = box((-0.5, 0.0, 0.0), (0.5, 0.02, 1.0), "a"), 1 / 110
        wire, wider = (box((-0.0045 - by, -0.02, 0.0), (-0.0045 + by, -0.01, 1.0), "b") for by in (0.0001, 0.6 * size))
        self.assertIsNone(through_problem([{"Board": board, "Wire": wire}, {"Board": board, "Wire": wider}]))
        self.assertIn("Wire shows through", through_problem([{"Board": board, "Wire": wire}, {"Board": board, "Wire": box((0.2, -0.02, 0.0), (0.25, -0.01, 1.0), "b")}]))

    def test_a_small_sort_that_is_lit_wrong_is_flagged_by_itself(self):
        plan, _ = planned(("cabinets", {"kind": "dresser", "handle": "knob", "seed": 3}, None))
        self.assertIsNone(small_problem(plan))

        def flat(part, detail=FULL, angle=HARD):        # the knobs as cones
            meshes = part_mesh(part, detail, angle)
            if detail == FULL or not part.name.startswith("handle"):
                return meshes
            cone = replace(part, path=(part.path[0], part.path[-1]), sizes=(0.3, 1.0))
            return part_mesh(cone, detail, angle)
        with mock.patch("tests.furniture_levels.part_mesh", flat), mock.patch("families.cabinets.plan.mesh_of", flat, create=True):
            self.assertIn("by itself, handle", small_problem(plan))

    def test_a_knob_keeps_its_light(self):
        for name, profile in KNOBS.items():
            knob = Bar("knob", "handle", tuple((0.0, 0.0, 0.025 * t) for t, _ in profile), 0.03, 0.03, Y, (sunk("front", FIRST),), sizes=tuple(s for _, s in profile))
            far = box((1.2, 0.0, 0.0), (1.21, 0.01, 0.01), "handle")       # the object is a row of drawers wide
            full = shaded(creased(joined([*part_mesh(knob), replace(far, uvs=((),) * 6)]), HARD), by_area=True)
            for level in (1, 2):
                some = shaded(creased(part_mesh(knob, detail_at(level, 1.2))[0], HARD), by_area=True)
                self.assertIsNone(light_problem([{"a": full}] * level + [{"a": some}]), (name, level))


if __name__ == "__main__":
    unittest.main()
