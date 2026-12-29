"""Tests for the bedclothes of the beds family by themselves (families/beds/cloth.py), without Blender:

    make test-pure T=tests/pure_beds_cloth.py
"""
import math
import unittest
from collections import Counter

from core.levels import detail_at
from core.mesh import bounds, signed_volume, triangles
from core.streams import streams
from families.beds.cloth import QUARTER, Bed, Bump, Cloth, creases, folds

HX, HY, TOP, ROUND = 0.76, 1.01, 0.60, 0.06


def cloth(seed: int = 0, drop: float = 0.34, tucked: bool = False, **more) -> Cloth:
    seeded = streams("beds", "test", seed)
    reach, foot = HX - ROUND + ROUND * QUARTER + drop - ROUND, ROUND - HY
    bed = Bed((HX, HY), TOP, 0.34, (0.03, 0.03), tucked)
    return Cloth("cover", "cover", bed, (-reach, reach, foot - ROUND * QUARTER - (0.07 if tucked else drop - ROUND), 0.45), 0.03, round=ROUND,
                 folds=folds(seeded("folds"), HY - foot, 2 * (HX - ROUND), 0.04), creases=creases(seeded("creases"), HX, -HY, 0.45, 1.0), **more)


class ClothTests(unittest.TestCase):
    def test_it_lies_on_the_mattress_and_hangs_to_its_drop(self):
        for seed in range(6):
            for tucked in (False, True):
                me = cloth(seed, tucked=tucked)
                lo, hi = bounds(me.meshes())
                self.assertAlmostEqual(me.under(0.1, 0.1)[2], TOP, delta=0.004)
                self.assertTrue(TOP < hi[2] < TOP + 0.07, hi)
                sides = [me.under(p, 0.0)[2] for p in me.ends[:2]]
                for z in sides:                 # folds draw the hem up a little
                    self.assertTrue(TOP - 0.36 < z < TOP - 0.27, z)

    def test_nothing_of_it_is_inside_the_mattress(self):
        for seed in range(6):
            for tucked in (False, True):
                for row in cloth(seed, tucked=tucked)._faces[0]:
                    for x, y, z in row:
                        corner = abs(x) > HX - ROUND and -y > HY - ROUND       # where the mattress is round, seen from above
                        self.assertFalse(abs(x) < HX - 0.001 and -y < HY - 0.001 and z < TOP - ROUND - 0.001 and not corner, (seed, tucked, x, y, z))

    def test_a_corner_hangs_a_little_lower_than_the_sides(self):
        for seed in range(6):
            me = cloth(seed)
            corner = me.under(me.ends[0], me.ends[2])[2]
            self.assertLess(corner, me.under(me.ends[0], 0.0)[2])
            self.assertGreater(corner, TOP - 0.34 * 1.3)

    def test_two_seeds_fold_unlike_and_one_the_same(self):
        self.assertEqual(cloth(1).meshes(), cloth(1).meshes())
        self.assertNotEqual(cloth(1).meshes(), cloth(2).meshes())

    def test_it_is_closed_however_it_is_quilted(self):
        for more in ({}, {"quilting": "boxes"}, {"quilting": "channels", "pitch": 0.24}, {"quilting": "diamonds", "pitch": 0.12}, {"band": 0.3, "band_thick": 0.02}):
            for detail in (detail_at(level, 2.0) for level in (0, 1, 2)):
                mesh = cloth(3, **more).meshes(detail)[0]
                edges = Counter(e for f in mesh.faces for e in zip(f, (*f[1:], f[0])))
                self.assertEqual(set(edges.values()), {1}, more)
                self.assertTrue(all((b, a) in edges for a, b in edges), more)
                self.assertGreater(signed_volume(mesh), 0.0)

    def test_less_detail_takes_fewer_triangles(self):
        me = cloth(3)
        self.assertLess(triangles(me.meshes(detail_at(2, 2.0))[0]), 0.4 * triangles(me.meshes()[0]))

    def test_a_band_turned_back_shows_the_other_side(self):
        mesh = cloth(3, band=0.3, band_thick=0.02).meshes()[0]
        self.assertEqual(set(mesh.roles), {"cover", "cover 2"})
        for face, role in zip(mesh.faces, mesh.roles):
            if role == "cover 2":
                self.assertGreater(min(mesh.verts[i][1] for i in face), 0.45 - 0.33)

    def test_how_far_out_of_it_a_point_is(self):
        me = cloth(4)
        for p, q in ((0.0, 0.0), (0.4, -0.5), (0.85, 0.0), (0.2, -1.1), (-0.9, -0.3)):
            i, j = (min(range(len(some)), key=lambda k: abs(some[k] - at)) for some, at in zip(me.lines, (p, q)))
            at, way = me._faces[1][j][i], me._outward[j][i]
            for off in (-0.012, 0.0, 0.015, 0.03):
                self.assertAlmostEqual(me.beyond(tuple(a + off * b for a, b in zip(at, way))), off, delta=0.003)
        self.assertIsNone(me.beyond((0.0, 0.0, TOP + 0.5)))         # far off
        self.assertIsNone(me.beyond((HX, 0.0, TOP - 0.42)))         # and lower than its hem

    def test_a_pillow_under_it_lifts_it(self):
        me = cloth(5, bumps=(Bump(-0.3, 0.3, 0.1, 1.0, 0.15),))
        self.assertGreater(me.under(0.0, 0.4)[2], TOP + 0.12)
        self.assertAlmostEqual(me.under(0.0, -0.3)[2], TOP, delta=0.004)

    def test_one_that_lies_on_another_bridges_its_seams(self):
        under = cloth(6, quilting="boxes")
        over = Cloth("throw", "throw", under.bed, (-0.9, 0.9, -0.7, -0.2), 0.012, on=under)
        self.assertLessEqual(set(over.lines[0][1:-1]), set(under.lines[0]))
        for p in over.covers():
            off = over.beyond(p)
            self.assertTrue(off is None or off < 0.002, off)

    def test_folds_go_all_the_way_round(self):
        for seed in range(20):
            f = folds(streams("beds", "test", seed)("folds"), 1.9, 1.4, 0.04)
            self.assertEqual(len(f.knots), len(f.ridges) + 1)
            self.assertEqual(sorted(f.knots), list(f.knots))
            self.assertTrue(all(0.0 <= f.at(k * 0.05, 0.3) <= 2.2 * 0.04 for k in range(140)))
            self.assertLess(math.fabs(f.at(f.knots[-1], 0.0)), 1e-9)


if __name__ == "__main__":
    unittest.main()
