"""Tests for core/mesh.py, without Blender: each operation gives a closed mesh, outward,
whichever way its input is drawn, or refuses it. Run with plain Python:

    make test-pure T=tests/pure_core_mesh.py
"""
import math
import unittest
from collections import Counter

from core.mesh import (BOX_FACES, FULL, Detail, Mesh, MeshBuilder, bounds, box, cut, ellipse, extrude, face_area,
                       flipped, loft, mirror_x, moved, outward, revolve, signed_volume, sweep, triangles,
                       turned, with_mirror)

UP = (0.0, 0.0, 1.0)
COARSE = (Detail(0.5), Detail(0.2), Detail(0.01))
CUP = ((0.0, 0.0), (0.04, 0.0), (0.04, 0.09), (0.037, 0.09), (0.037, 0.003), (0.0, 0.003))
ELL = ((0.0, 0.0), (0.05, 0.0), (0.05, 0.02), (0.02, 0.02), (0.02, 0.06), (0.0, 0.06))    # concave
ELL_AREA = 0.05 * 0.02 + 0.02 * 0.04
ARC = [(math.cos(t), math.sin(t), 0.0) for t in (math.pi * k / 40 for k in range(41))]
CIRCLE = [(math.cos(t), math.sin(t), 0.0) for t in (2 * math.pi * k / 80 for k in range(80))]


def _at(outline, z):
    return [(x, y, z) for x, y in outline]


def _both(points):
    return points, points[::-1]


def solids(detail=FULL):
    """(name, mesh, its exact volume or None) of every operation, its input drawn both ways."""
    out = [("box", box((1.0, 2.0, 3.0), (1.1, 2.2, 3.3), "a"), 0.006),
           ("box from the other corner", box((1.1, 2.0, 3.3), (1.0, 2.2, 3.0), "a"), 0.006)]
    for outline in _both(ELL):
        for along in (0.3, -0.3):
            out.append(("extrude", extrude(_at(outline, 5.0), (0.0, 0.0, along), "a"), 0.3 * ELL_AREA))
        half = [(x / 2, y / 2) for x, y in outline]
        for rings in _both([_at(outline, 0.0), _at(half, 0.3)]):
            out += [("loft", loft(rings, "a", fan=fan), 0.3 * ELL_AREA * 7 / 12) for fan in (False, True)]
    for outline in _both(CUP):
        out.append(("revolve", revolve(outline, 48, "a", detail),
                    math.pi * (0.04 ** 2 * 0.09 - 0.037 ** 2 * 0.087)))
    round_ = ellipse(0.03, 0.02, 24, detail)
    area = math.pi * 0.03 * 0.02
    for section in _both(round_):
        for path in _both(ARC):
            out.append(("sweep", sweep(path, section, [UP] * 41, "a"), area * math.pi))
        for path in _both(CIRCLE):
            out.append(("closed sweep", sweep(path, section, [UP] * 80, "a", closed=True),
                        area * 2 * math.pi))
        ring = [[(math.cos(t) * (1 + u), math.sin(t) * (1 + u), v) for u, v in section]
                for t in (2 * math.pi * k / 80 for k in range(80))]
        out.append(("closed loft", loft(ring, "a", closed=True), area * 2 * math.pi))
    return out


def problem(mesh):
    """What keeps a mesh from being closed and outward, or None."""
    edges = Counter((a, b) for f in mesh.faces for a, b in zip(f, (*f[1:], f[0])))
    if any(n != 1 or edges[b, a] != 1 for (a, b), n in list(edges.items())):
        return "open, or neighbours wound against each other"
    if {i for f in mesh.faces for i in f} != set(range(len(mesh.verts))):
        return "a vertex no face uses"
    if signed_volume(mesh) <= 0:
        return "inside out"
    if min(face_area(mesh, f) for f in mesh.faces) < 1e-12:
        return "a face without area"
    if len(mesh.roles) != len(mesh.faces):
        return "a face without a role"
    if mesh.uvs and [len(c) for c in mesh.uvs] != [len(f) for f in mesh.faces]:
        return "a corner without UVs"
    return None


class OperationTests(unittest.TestCase):
    def test_every_solid_is_closed_outward_and_as_large_as_it_should_be(self):
        for name, mesh, volume in solids():
            self.assertIsNone(problem(mesh), name)
            self.assertAlmostEqual(signed_volume(mesh) / volume, 1.0, delta=0.015, msg=name)

    def test_every_solid_is_closed_and_outward_at_a_coarser_detail(self):
        for detail in COARSE:
            for name, mesh, _ in solids(detail):
                self.assertIsNone(problem(mesh), (name, detail))
        full, coarse = ({n: triangles(m) for n, m, _ in solids(d)} for d in (FULL, COARSE[0]))
        for name in ("revolve", "sweep", "closed sweep"):
            self.assertLess(coarse[name], 0.6 * full[name], name)

    def test_copies_keep_the_solid(self):
        for name, mesh, _ in solids():
            volume = signed_volume(mesh)
            for copy in (mirror_x(mesh), turned(mesh, "x"), turned(mesh, "y"),
                         moved(mesh, (3.0, -2.0, 1.0)), outward(flipped(mesh))):
                self.assertIsNone(problem(copy), name)
                self.assertAlmostEqual(signed_volume(copy) / volume, 1.0, places=6, msg=name)
        pair = with_mirror(box((1.0, 0.0, 0.0), (2.0, 1.0, 1.0), "a"))
        self.assertIsNone(problem(pair))
        self.assertAlmostEqual(signed_volume(pair), 2.0)
        cup = moved(revolve(CUP, 16, "a", sharp=(1, 4)), (0.2, 0.0, 0.0))
        pair = with_mirror(cup)         # with its UVs and its sharp edges
        self.assertIsNone(problem(pair))
        self.assertEqual((pair.uvs[:len(cup.uvs)], len(pair.uvs)), (cup.uvs, len(pair.faces)))
        self.assertEqual(len(pair.sharp), 64)
        self.assertTrue(all(any({a, b} <= set(f) for f in pair.faces) for a, b in pair.sharp))

    def test_turned_lays_the_top_along_the_axis_and_the_front_down(self):
        stick = box((-0.1, -0.3, 0.0), (0.1, 0.2, 5.0), "a")
        for axis, at in (("x", 0), ("y", 1)):
            lo, hi = bounds([turned(stick, axis)])
            self.assertEqual((lo[at], hi[at]), (0.0, 5.0))
            self.assertEqual((lo[2], hi[2]), (-0.3, 0.2))
        with self.assertRaises(ValueError):
            turned(stick, "z")

    def test_roles_go_where_they_are_asked(self):
        mesh = box((0, 0, 0), (1, 1, 1), {side: side for side in BOX_FACES})
        for f, side in zip(mesh.faces, mesh.roles):
            at = {mesh.verts[i]["xyz".index(side[1])] for i in f}
            self.assertEqual(at, {1 if side[0] == "+" else 0}, side)
        mesh = revolve(((0, 0), (1, 0), (1, 1), (0, 1)), 8, ("under", "side", "top"))
        for f, role in zip(mesh.faces, mesh.roles):
            self.assertEqual({mesh.verts[i][2] for i in f},
                             {"under": {0}, "side": {0, 1}, "top": {1}}[role])
        mesh = loft([_at(((0, 0), (1, 0), (1, 1), (0, 1)), z) for z in (0, 1)], ("s", "e", "n", "w"))
        sides = {role: f for f, role in zip(mesh.faces[:4], mesh.roles)}
        self.assertEqual({mesh.verts[i][0] for i in sides["e"]}, {1})

    def test_a_mitred_bend_keeps_its_thickness(self):
        path = ((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (1.0, 0.0, 1.0))
        square = ((-0.1, -0.1), (0.1, -0.1), (0.1, 0.1), (-0.1, 0.1))
        mesh = sweep(path, square, [(0.0, 1.0, 0.0)] * 3, "a", mitre=True)
        corner = {(round(x, 6), round(z, 6)) for x, _, z in mesh.verts[4:8]}
        self.assertEqual(corner, {(0.9, 0.1), (1.1, -0.1)})
        self.assertAlmostEqual(signed_volume(mesh), 0.04 * 2.0)
        for lengths in ((3.0, 0.5), (0.3, 2.0)):    # sides of two lengths meet in the same corner
            path = ((-lengths[0], 0.0, 0.0), (0.0, 0.0, 0.0), (0.0, 0.0, lengths[1]))
            mesh = sweep(path, square, [(0.0, 1.0, 0.0)] * 3, "a", mitre=True)
            corner = {(round(x, 6), round(z, 6)) for x, _, z in mesh.verts[4:8]}
            self.assertEqual(corner, {(-0.1, 0.1), (0.1, -0.1)}, lengths)
            self.assertAlmostEqual(signed_volume(mesh), 0.04 * sum(lengths), msg=lengths)

    def test_uvs_are_metres(self):
        mesh = revolve(CUP, 48, "a")
        walls = [uv for f, c in zip(mesh.faces, mesh.uvs) if len(f) == 4 for uv in c]
        self.assertAlmostEqual(max(v for _, v in walls), 0.04 + 0.09 + 0.003 + 0.087)
        self.assertAlmostEqual(max(u for u, _ in walls), 2 * math.pi * 0.0385, delta=2e-4)
        mesh = sweep(((0, 0, 0), (0, 0, 2), (0, 0, 5)), ELL, [(0, 1, 0)] * 3, "a")
        sides = [uv for f, c in zip(mesh.faces, mesh.uvs) if len(f) == 4 for uv in c]
        self.assertAlmostEqual(max(v for _, v in sides), 5.0)
        self.assertAlmostEqual(max(u for u, _ in sides), 0.22)

    def test_sharp_points_mark_their_ring(self):
        mesh = revolve(CUP, 16, "a", sharp=(0, 1, 4, 5))    # the two ends have no ring
        self.assertEqual(len(mesh.sharp), 32)
        self.assertEqual({round(mesh.verts[i][2], 6) for e in mesh.sharp for i in e}, {0.0, 0.003})
        self.assertTrue(all(any({a, b} <= set(f) for f in mesh.faces) for a, b in mesh.sharp))

    def test_what_cannot_be_built_is_refused(self):
        line = ((0, 0, 0), (0, 0, 1))
        ups = [(0, 1, 0)] * 2
        eight = ((0, 0), (1, 1), (1, 0), (0, 1.5))
        bad = {
            "a flat box": lambda: box((0, 0, 0), (1, 1, 0), "a"),
            "an outline pushed along itself": lambda: extrude(_at(ELL, 0), (0.1, 0.0, 0.0), "a"),
            "one ring": lambda: loft([_at(ELL, 0)], "a"),
            "a closed loft of two rings": lambda: loft([_at(ELL, 0), _at(ELL, 1)], "a", closed=True),
            "rings of other sizes": lambda: loft([_at(ELL, 0), _at(ELL[1:], 1)], "a"),
            "a ring twice": lambda: loft([_at(ELL, 0), _at(ELL, 0), _at(ELL, 1)], "a"),
            "too few roles": lambda: loft([_at(ELL, 0), _at(ELL, 1)], ("a", "b")),
            "an outline that crosses itself": lambda: sweep(line, eight, ups, "a"),
            "an extruded one": lambda: extrude(_at(eight, 0), (0, 0, 1), "a"),
            "an extruded one on edge": lambda: extrude([(x, x, y) for x, y in eight], (1, -1, 0), "a"),
            "a loft's second ring": lambda: loft([_at(ELL[:4], 0), _at(eight, 1)], "a"),
            "a point twice": lambda: sweep(line, (*ELL, ELL[-1]), ups, "a"),
            "an up along the path": lambda: sweep(line, ELL, [UP] * 2, "a"),
            "a path that stops": lambda: sweep((line[0],) * 2, ELL, ups, "a"),
            "ups for another path": lambda: sweep(line, ELL, ups[:1], "a"),
            "an open outline": lambda: revolve(CUP[1:], 8, "a"),
            "an outline that touches the axis": lambda: revolve(
                ((0, 0), (1, 0), (0, 1), (1, 2), (0, 2)), 8, "a"),
            "an outline across the axis": lambda: revolve(((0, 0), (1, 0), (-1, 1), (0, 2)), 8, "a"),
            "a flat outline": lambda: revolve(((0, 0), (1, 0), (2, 0), (0, 0)), 8, "a"),
            "a turn of two segments": lambda: revolve(CUP, 2, "a"),
            "a turned outline that crosses itself": lambda: revolve(
                ((0, 0), (2, 0), (1, 2), (1, -1), (2, 3), (0, 3)), 8, "a"),
        }
        for why, make in bad.items():
            with self.assertRaises(ValueError, msg=why):
                make()


class DetailTests(unittest.TestCase):
    def test_full_detail_gives_what_a_part_asks(self):
        self.assertEqual([FULL.turn(n) for n in (3, 6, 40, 48)], [3, 6, 40, 48])
        self.assertEqual((FULL.turn(32, 4), FULL.steps(24)), (32, 24))

    def test_a_coarser_one_gives_fewer_but_a_shape(self):
        for share in (0.7, 0.5, 0.2, 0.01):
            detail = Detail(share)
            for asked in range(3, 65):
                self.assertTrue(3 <= detail.turn(asked) <= asked)
                self.assertTrue(1 <= detail.steps(asked) <= asked)
            for groups in (2, 4, 6):
                turn = detail.turn(48, groups)
                self.assertTrue(turn % groups == 0 and 3 <= turn <= 48, (share, groups))

    def test_a_share_outside_its_range_is_refused(self):
        for share in (0.0, -1.0, 1.5, math.nan):
            with self.assertRaises(ValueError):
                Detail(share)


class CutTests(unittest.TestCase):
    def test_a_face_with_a_hollow_is_cut_within_itself(self):
        """Whichever corner comes first, whichever way it looks and in whichever plane: a fan would cover the hollow too."""
        comb = [p for k in range(12) for p in ((k, 0.0), (k + 0.4, 0.0), (k + 0.5, 1.0), (k + 0.9, 1.0))] + [(12.0, 3.0), (0.0, 3.0)]
        for outline in (ELL, comb):
            for lie in (lambda x, y: (x, y, 0.3), lambda x, y: (0.3, x, y), lambda x, y: (x, 0.3, y), lambda x, y: (x, y, x + 2 * y)):
                for start in (0, 1, 3):
                    for way in (1, -1):
                        face = tuple(range(start, len(outline))) + tuple(range(start))
                        mesh = Mesh(tuple(lie(*p) for p in outline), (face[::way],), ("a",))
                        corners = [tuple(mesh.faces[0][k] for k in some) for some in cut(mesh, mesh.faces[0])]
                        self.assertEqual(len(corners), len(outline) - 2)
                        self.assertAlmostEqual(sum(face_area(mesh, c) for c in corners), face_area(mesh, mesh.faces[0]))

    def test_one_without_is_a_fan(self):
        mesh = Mesh(tuple(CIRCLE), (tuple(range(len(CIRCLE))),), ("a",))
        self.assertEqual(cut(mesh, mesh.faces[0]), [(0, k, k + 1) for k in range(1, len(CIRCLE) - 1)])

    def test_one_that_crosses_itself_is_cut_all_the_same(self):
        star = [(math.cos(4 * math.pi * k / 5), math.sin(4 * math.pi * k / 5), 0.0) for k in range(5)]
        self.assertEqual(len(cut(Mesh(tuple(star), ((0, 1, 2, 3, 4),), ("a",)), (0, 1, 2, 3, 4))), 3)


class BuilderTests(unittest.TestCase):
    def test_open_rings_join_into_a_closed_solid(self):
        """What a wheel does: bands that end where the next starts, and a fan over the last."""
        mb = MeshBuilder()
        mb.spin(((0.0, 0.0), (1.0, 0.0), (1.0, 1.0)), 12, "a")
        mb.fan(list(range(13, 25)), "b")
        self.assertIsNone(problem(mb.mesh()))
        self.assertEqual(Counter(mb.roles), {"a": 24, "b": 12})
