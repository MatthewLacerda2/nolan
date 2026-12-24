"""Tests for the tests that several families' rules share (core/rules.py), without Blender:

    make test-pure T=tests/pure_core_rules.py
"""
import unittest

from core.rules import Problem, bound, box_of, boxes_meet, depth_inside, unheld


def _cube(x, y=0.0, z=0.0, size=1.0):
    return (x, y, z), (x + size, y + size, z + size)


class SharedTests(unittest.TestCase):
    def test_boxes_meet_past_an_allowance(self):
        one = _cube(0.0)
        self.assertTrue(boxes_meet(one, _cube(0.9), 0.05))
        self.assertFalse(boxes_meet(one, _cube(0.9), 0.15))
        self.assertFalse(boxes_meet(one, _cube(1.0), 0.0))             # they touch
        self.assertTrue(boxes_meet(one, _cube(1.05), -0.1))            # a gap that counts as touching
        self.assertFalse(boxes_meet(one, _cube(0.5, z=2.0), 0.0))      # apart along one axis alone
        flat = (0.2, 0.2, 0.5), (0.8, 0.8, 0.5)
        self.assertTrue(boxes_meet(one, flat, 0.001))
        self.assertFalse(boxes_meet(one, ((0.2, 0.2, 1.0), (0.8, 0.8, 1.0)), 0.001))

    def test_what_floats_is_what_no_chain_holds(self):
        """A piece may hang on another that is held, whatever order they come in."""
        chain = [_cube(3.0), _cube(2.0), _cube(1.0)]
        self.assertEqual(unheld([_cube(0.0)], chain, -0.01), [])
        self.assertEqual(unheld([_cube(0.0)], [*chain, _cube(5.0)], -0.01), [_cube(5.0)])
        self.assertEqual(unheld([], chain[:1], -0.01), chain[:1])
        self.assertEqual(unheld([_cube(0.0)], [], -0.01), [])

    def test_depth_inside_an_outline(self):
        square = ((0.0, 0.0), (4.0, 0.0), (4.0, 4.0), (0.0, 4.0))
        notched = ((0.0, 0.0), (4.0, 0.0), (4.0, 4.0), (2.0, 4.0), (2.0, 2.0), (0.0, 2.0))
        self.assertAlmostEqual(depth_inside((1.0, 2.0), square), 1.0)
        self.assertAlmostEqual(depth_inside((-3.0, -4.0), square), -5.0)
        self.assertAlmostEqual(depth_inside((1.0, 3.0), notched), -1.0)
        self.assertAlmostEqual(depth_inside((3.0, 3.0), notched[::-1]), 1.0)

    def test_the_box_round_things(self):
        points = ((1.0, 5.0, -1.0), (0.0, 2.0, 3.0))
        self.assertEqual(box_of(points), ((0.0, 2.0, -1.0), (1.0, 5.0, 3.0)))
        self.assertEqual(bound([_cube(0.0), _cube(4.0, z=-1.0)]), ((0.0, 0.0, -1.0), (5.0, 1.0, 1.0)))

    def test_a_problem_reads_as_one_line(self):
        self.assertEqual(str(Problem("leg", "floats", "at 3")), "leg: floats: at 3")


if __name__ == "__main__":
    unittest.main()
