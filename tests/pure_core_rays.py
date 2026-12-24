"""Tests for core/rays.py, without Blender: which faces of a part lie buried in another. Run
with plain Python:

    make test-pure T=tests/pure_core_rays.py

The rays themselves are tested on a car's shell, in tests/pure_cars.py.
"""
import math
import random
import unittest

from core.mesh import Mesh, box, ellipse, extrude, revolve, signed_volume, sweep
from core.rays import Inside, buried_faces

UNIT = box((0.0, 0.0, 0.0), (1.0, 1.0, 1.0), "a")
SIDES = {side: side for side in ("-z", "+z", "-y", "+x", "+y", "-x")}
CUP = revolve(((0.0, 0.0), (0.5, 0.0), (0.5, 1.0), (0.4, 1.0), (0.4, 0.1), (0.0, 0.1)), 48, "a")


def _buried(lo, hi, solid=UNIT):
    mesh = box(lo, hi, SIDES)
    return {mesh.roles[k] for k in buried_faces(mesh, Inside(solid))}


class BuriedTests(unittest.TestCase):
    def test_a_part_apart_or_through_shows_all_its_faces(self):
        self.assertEqual(_buried((2.0, 0.0, 0.0), (3.0, 1.0, 1.0)), set())
        self.assertEqual(_buried((0.4, 0.4, -1.0), (0.6, 0.6, 2.0)), set())

    def test_a_part_inside_shows_none(self):
        self.assertEqual(_buried((0.2, 0.2, 0.2), (0.7, 0.7, 0.7)), set(SIDES))

    def test_the_end_sunk_in_the_other_is_buried(self):
        self.assertEqual(_buried((0.4, 0.4, 0.8), (0.6, 0.6, 1.5)), {"-z"})

    def test_a_side_that_lies_on_the_other_is_buried_and_one_flush_with_it_is_not(self):
        self.assertEqual(_buried((0.2, 0.2, 1.0), (0.8, 0.8, 1.5)), {"-z"})
        self.assertEqual(_buried((0.2, 0.2, 0.5), (0.8, 0.8, 1.0)), {"-z", "-y", "+x", "+y", "-x"})
        self.assertEqual(_buried((0.2, 0.2, 1.0), (1.8, 0.8, 1.5)), set())      # it hangs over

    def test_the_hollow_of_a_cup_is_outside_it(self):
        self.assertEqual(_buried((-0.1, -0.1, 0.4), (0.1, 0.1, 0.6), CUP), set())
        self.assertEqual(_buried((-0.1, -0.1, 0.05), (0.1, 0.1, 0.6), CUP), {"-z"})

    def test_a_concave_cap_does_not_mislead_it(self):
        ell = extrude([(0, 0, 0), (1, 0, 0), (1, 0.2, 0), (0.2, 0.2, 0), (0.2, 1, 0), (0, 1, 0)],
                      (0, 0, 1), "a")
        for turn in range(6):       # a cap may start at any corner
            cap = ell.faces[-1]
            solid = type(ell)(ell.verts, (*ell.faces[:-1], cap[turn:] + cap[:turn]), ell.roles)
            self.assertEqual(_buried((0.5, 0.5, 0.4), (0.7, 0.7, 0.6), solid), set())
            self.assertEqual(_buried((0.05, 0.05, 0.4), (0.15, 0.15, 0.6), solid), set(SIDES))

    def test_a_face_in_the_open_between_its_corners_is_seen(self):
        """A trough with a rib down its middle: a box through both walls and the rib shows the two
        stretches between them, though its corners and its middle are all inside."""
        trough = extrude([(0, 0, 0), (0, 0, 1), (0.2, 0, 1), (0.2, 0, 0.2), (0.9, 0, 0.2), (0.9, 0, 1),
                          (1.1, 0, 1), (1.1, 0, 0.2), (1.8, 0, 0.2), (1.8, 0, 1), (2, 0, 1), (2, 0, 0)],
                         (0, 1, 0), "a")
        self.assertEqual(_buried((0.1, 0.3, 0.5), (1.9, 0.7, 0.7), trough), {"-x", "+x"})
        self.assertEqual(_buried((0.1, 0.3, 0.05), (1.9, 0.7, 0.15), trough), set(SIDES))
        self.assertEqual(_buried((0.1, 0.3, 0.1), (1.9, 0.7, 0.2), trough), set(SIDES) - {"+z"})

    def test_a_hole_in_the_middle_of_a_face_shows_it(self):
        """A shaft down a block, clear of a plate's corners and sides."""
        n, ring = 8, [(0.5 + 0.1 * math.cos(t), 0.5 + 0.1 * math.sin(t)) for t in
                      (2 * math.pi * k / 8 for k in range(8))]
        square = [(0, 0), (1, 0), (1, 1), (0, 1)]
        verts = [(x, y, z) for z in (0, 1) for x, y in (*square, *ring)]
        near = [min(range(4), key=lambda i: math.dist(square[i], ring[k])) for k in range(n)]
        faces = [(i, (i + 1) % 4, (i + 1) % 4 + 12, i + 12) for i in range(4)]
        faces += [(4 + (k + 1) % n, 4 + k, 16 + k, 16 + (k + 1) % n) for k in range(n)]
        for k in range(n):
            j = (k + 1) % n
            top = [(near[k], 4 + j, 4 + k)] + ([(near[k], near[j], 4 + j)] if near[k] != near[j] else [])
            faces += [tuple(i + 12 for i in f) for f in top] + [f[::-1] for f in top]
        block = Mesh(tuple(verts), tuple(faces), ("a",) * len(faces))
        self.assertAlmostEqual(signed_volume(block), 1 - 8 * 0.5 * 0.01 * math.sin(math.pi / 4))
        self.assertEqual(_buried((0.2, 0.2, 0.4), (0.9, 0.9, 0.6), block), {"-y", "+x", "+y", "-x"})
        self.assertEqual(_buried((0.7, 0.2, 0.4), (0.9, 0.9, 0.6), block), set(SIDES))

    def test_inside_agrees_with_the_shape_at_random_points(self):
        """A bent bar: a point is in it when it is near its centre line."""
        path = [(math.cos(t), math.sin(t), 0.0) for t in (math.pi * k / 60 for k in range(61))]
        inside = Inside(sweep(path, ellipse(0.2, 0.2, 48), [(0.0, 0.0, 1.0)] * 61, "a"))
        rng, counts = random.Random(5), [0, 0]
        for _ in range(400):
            p = tuple(rng.uniform(lo, hi) for lo, hi in ((-1.3, 1.3), (0.05, 1.3), (-0.3, 0.3)))
            off = math.hypot(math.hypot(p[0], p[1]) - 1.0, p[2])
            if abs(off - 0.2) > 0.005:
                self.assertEqual(inside(p), off < 0.2, p)
                counts[off < 0.2] += 1
        self.assertGreater(min(counts), 50)
