"""Tests for core/rays.py, without Blender: which faces of a part lie buried in another. Run
with plain Python:

    make test-pure T=tests/pure_core_rays.py

The rays themselves are tested on a car's shell, in tests/pure_cars.py.
"""
import math
import random
import unittest

from core.mesh import box, ellipse, extrude, revolve, sweep
from core.rays import RayMesh, buried_faces

UNIT = box((0.0, 0.0, 0.0), (1.0, 1.0, 1.0), "a")
SIDES = {side: side for side in ("-z", "+z", "-y", "+x", "+y", "-x")}
CUP = revolve(((0.0, 0.0), (0.5, 0.0), (0.5, 1.0), (0.4, 1.0), (0.4, 0.1), (0.0, 0.1)), 48, "a")


def _buried(lo, hi, solid=UNIT):
    mesh = box(lo, hi, SIDES)
    return {mesh.roles[k] for k in buried_faces(mesh, solid)}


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

    def test_inside_agrees_with_the_shape_at_random_points(self):
        """A bent bar: a point is in it when it is near its centre line."""
        path = [(math.cos(t), math.sin(t), 0.0) for t in (math.pi * k / 60 for k in range(61))]
        rays = RayMesh(sweep(path, ellipse(0.2, 0.2, 48), [(0.0, 0.0, 1.0)] * 61, "a"))
        rng, counts = random.Random(5), [0, 0]
        for _ in range(400):
            p = tuple(rng.uniform(lo, hi) for lo, hi in ((-1.3, 1.3), (0.05, 1.3), (-0.3, 0.3)))
            off = math.hypot(math.hypot(p[0], p[1]) - 1.0, p[2])
            if abs(off - 0.2) > 0.005:
                inside = rays.depth_in(p, (0.31, 0.17, 0.94))
                self.assertEqual(inside, int(off < 0.2), p)
                counts[inside] += 1
        self.assertGreater(min(counts), 50)
