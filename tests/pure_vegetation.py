"""Tests for core/vegetation, with no family: a small plant of several stems, about a metre high, grown from it alone and
passed through each season and every rule. Run with plain Python:

    make test-pure T=tests/pure_vegetation.py

What holds the wood, the leaves and their colours over many seeds is in tests/pure_trees.py.
"""
import math
import unittest
from collections import Counter
from dataclasses import replace

from core.mesh import FULL, Detail, Vec3, add, cross, dot, face_area, face_normal, norm, scale, triangles
from core.rules import Problem
from core.streams import Streams, streams
from core.vegetation.branches import STEM, TWIG, Branch, Root, crossing
from core.vegetation.foliage import Habit, along_shoots, on_spurs, shoot, thinned
from core.vegetation.frond import BLADES, OUTLINES, Blade, Fan, Foliage, Ray, Rib, bent, blade_line
from core.vegetation.leaf import SHAPES, Leaf, leaf_mesh, lowest
from core.vegetation.paint import furrowed, leaf_colors, turned_colors
from core.vegetation.rules import leaf_problem, through_problem, wood_problem
from core.vegetation.seasons import MOST_FALLEN, pick_autumn
from core.vegetation.wood import wood_mesh

SEEDS = range(12)
STEMS, HIGH = 5, 0.9                    # m
ROOT = Root(0.3, 0.02, 0.06, 5, 0.2, 0.0)
SHAPE = SHAPES["oval"]
HABIT = Habit((0.02, 0.03), (0.004, 0.008), (0.0, 0.0, 0.4), 0.6)
PATCH = 0.25                            # m: a bush of this width has several
LEAVES = 600
BARK = {"foot": "#4d4338", "old": "#5b5044", "pale": "#8d8171", "twig": "#6d5a3c"}


def _line(start: Vec3, way: Vec3, length: float, count: int) -> tuple[Vec3, ...]:
    return tuple(add(start, scale(norm(way), length * k / count)) for k in range(count + 1))


def skeleton(seeded: Streams) -> tuple[Branch, ...]:
    """Stems that rise from the ground side by side and spread, each with twigs to its outer side."""
    stems, twigs = [], []
    for k in range(STEMS):
        dice, turn = seeded("stem", k), 2 * math.pi * k / STEMS
        out = (math.cos(turn), math.sin(turn), 0.0)
        points = _line(scale(out, 0.08), add(scale(out, dice.draw((0.3, 0.5))), (0.0, 0.0, 1.0)), HIGH * dice.draw((0.8, 1.0)), 10)
        stems.append(Branch(STEM, -1, 0, points, tuple(0.012 - 0.0009 * i for i in range(11)), (k,)))
        for node in range(2, 10):
            side = seeded("twig", k, node).draw((-1.0, 1.0))
            way = add(out, (-side * out[1], side * out[0], 0.6))
            twigs.append(Branch(TWIG, k, node, _line(points[node], way, 0.2, 4), (0.003,) * 5, (k, node)))
    return (*stems, *twigs)


def leaves_of(branches: tuple[Branch, ...], seeded: Streams) -> tuple[Leaf, ...]:
    shoots = [shoot(index, branch) for index, branch in enumerate(branches) if branch.order == TWIG]
    return along_shoots(branches, shoots, LEAVES, HABIT, seeded)


def problem(branches: tuple[Branch, ...], leaves: tuple[Leaf, ...]) -> Problem | None:
    return (wood_problem(branches, ROOT.top) or through_problem(branches, 0.1)
            or leaf_problem(leaves, branches, HABIT.petiole[1], SHAPE.reach, SHAPE.points))


class PlantTests(unittest.TestCase):
    def setUp(self):
        self.seeded = streams("a test", "plant", 1)
        self.branches = skeleton(self.seeded)
        self.leaves = leaves_of(self.branches, self.seeded)

    def _with(self, index: int, **changes) -> tuple[Branch, ...]:
        return tuple(replace(b, **changes) if k == index else b for k, b in enumerate(self.branches))

    def test_plants_of_several_stems_keep_the_rules(self):
        for seed in SEEDS:
            seeded = streams("a test", "plant", seed)
            branches = skeleton(seeded)
            leaves = leaves_of(branches, seeded)
            self.assertIsNone(problem(branches, leaves), seed)
            self.assertAlmostEqual(len(leaves), LEAVES, delta=0.1 * LEAVES)

    def test_each_rule_names_the_part(self):
        stem = self.branches[1].points
        lifted, sunk = (tuple((x, y, z + by) for x, y, z in stem) for by in (0.01, -0.01))
        other = self.branches[3].points[5]
        through = _line(self.branches[1].points[5], tuple(b - a for a, b in zip(self.branches[1].points[5], other)),
                        math.dist(self.branches[1].points[5], other) + 0.05, 4)
        across = Branch(TWIG, 1, 5, through, (0.003,) * 5, (1, 5, 1))
        for branches, name, rule in ((self._with(1, points=lifted), "stem 1", "floats"),
                                     (self._with(1, points=sunk), "stem 1", "below the ground"),
                                     (self._with(STEMS, parent=len(self.branches)), f"twig {STEMS}", "floats"),
                                     (self._with(STEMS, parent=-1), f"twig {STEMS}", "floats"),
                                     (self._with(STEMS, radii=(0.02,) * 5), f"twig {STEMS}", "thicker than what carries it"),
                                     ((*self.branches, across), f"twig {len(self.branches)}", "runs through a stem")):
            self.assertEqual(problem(branches, ())[:2], (name, rule))
        leaf = self.leaves[4]
        for bad, rule in ((leaf._replace(foot=add(leaf.foot, (0.0, 0.0, 0.05))), "floats"),
                          (leaf._replace(base=add(leaf.foot, (0.0, 0.0, 0.02))), "floats")):
            self.assertEqual(problem(self.branches, (*self.leaves[:4], bad))[:2], ("leaf 4", rule))

    def test_a_stem_that_does_not_rise_is_found(self):
        """Level from its start, dipping in its foot, or too short to clear it: `wood_mesh` could not lay those."""
        x, y, _ = self.branches[1].points[0]
        for line in (((x, y, 0.0), (x + 0.1, y, 0.0), (x + 0.2, y, 0.3)), ((x, y, 0.0), (x, y, 0.05), (x + 0.1, y, 0.04), (x, y, 0.4)),
                     ((x, y, 0.0), (x, y, ROOT.top + 0.04))):
            bad = (Branch(STEM, -1, 0, line, (0.01,) * len(line), (1,)),)
            self.assertEqual(wood_problem(bad, ROOT.top)[:2], ("stem 0", "does not rise from its foot"))
        self.assertIsNone(wood_problem(self.branches, ROOT.top))

    def test_stems_on_the_ground_that_cross_are_found(self):
        """Over the foot; under it they may touch."""
        def stem(x0: float, x1: float, k: int) -> Branch:
            return Branch(STEM, -1, 0, _line((x0, 0.0, 0.0), (x1 - x0, 0.0, 0.8), 0.8, 8), (0.01,) * 9, (k,))
        self.assertEqual(through_problem((stem(-0.1, 0.1, 0), stem(0.1, -0.1, 1)), 0.1)[:2], ("stem 1", "runs through a stem"))
        clump = (stem(-0.008, -0.3, 0), stem(0.008, 0.3, 1))
        self.assertIsNone(through_problem(clump, 0.1))
        self.assertEqual(through_problem(clump).part, "stem 1")

    def test_a_crossing_is_found_wherever_a_stems_points_are(self):
        """Two stems of one piece each, from the ground up, that cross halfway: over the foot, and under a higher one."""
        def stem(x: float, k: int) -> Branch:
            return Branch(STEM, -1, 0, ((x, 0.0, 0.0), (-x, 0.0, 1.0)), (0.02, 0.02), (k,))
        pair = stem(-0.3, 0), stem(0.3, 1)
        self.assertEqual(through_problem(pair, 0.06)[:2], ("stem 1", "runs through a stem"))
        self.assertAlmostEqual(crossing(*pair, 0.06), 0.04)
        self.assertIsNone(through_problem(pair, 0.6))

    def test_a_slow_stems_wood_follows_its_line(self):
        """One that climbs to 8 cm over 90, bowed to the side: every point of its line past the foot is the middle of a ring."""
        line = tuple((0.9 * t, 0.1 * math.sin(math.pi * t), 0.085 * (1.0 - (1.0 - t) ** 2)) for t in (k / 12 for k in range(13)))
        low = Root(0.3, 0.006, 0.018, 5, 0.2, 0.0)
        slow = Branch(STEM, -1, 0, line, (0.006,) * 13, (0,))
        self.assertIsNone(wood_problem((slow,), low.top))
        verts = wood_mesh((slow,), low)[0].verts
        for p in line[2:-1]:
            self.assertGreaterEqual(sum(abs(math.dist(p, q) - 0.006) < 1e-6 for q in verts), 3, p)

    def test_a_slow_stem_does_not_twist_where_its_foot_ends(self):
        """Whichever way it leans, each point of its last level ring goes on in the one that the ring's lean over brings it to."""
        low = Root(0.0, 0.006, 0.018, 5, 0.0, 0.0)
        for turn in range(12):
            x, y = math.cos(0.5236 * turn), math.sin(0.5236 * turn)
            line = tuple((0.9 * t * x, 0.9 * t * y, 0.085 * (1.0 - (1.0 - t) ** 2)) for t in (k / 12 for k in range(13)))
            verts = wood_mesh((Branch(STEM, -1, 0, line, (0.006,) * 13, (0,)),), low)[0].verts
            level = max(k for k, p in enumerate(verts) if abs(p[2] - low.top) < 1e-9) + 1
            sides = sum(abs(p[2] - low.top) < 1e-9 for p in verts)
            rings = [verts[level - sides:level], verts[level:level + sides]]
            ways = [[norm(tuple(a - b for a, b in zip(p, scale(tuple(map(sum, zip(*ring))), 1.0 / sides)))) for p in ring] for ring in rings]
            axis = norm(cross(ways[1][0], ways[1][1]))
            for one, two in zip(*ways):
                lean = tuple(a - dot(one, axis) / (1.0 + axis[2]) * b for a, b in zip(one, add(axis, (0.0, 0.0, 1.0))))
                self.assertGreater(dot(lean, two), 0.99, turn)

    def test_a_stub_of_a_stem_has_wood(self):
        """One that ends within two radii of its foot, which `wood_problem` passes."""
        stub = Branch(STEM, -1, 0, ((0.0, 0.0, 0.0), (0.0, 0.0, 0.04), (0.0, 0.0, 0.07)), (0.045,) * 3, (0,))
        self.assertIsNone(wood_problem((stub,), 0.01))
        mesh = wood_mesh((stub,), Root(0.3, 0.004, 0.01, 5, 0.2, 0.0))[0]
        self.assertEqual((min(p[2] for p in mesh.verts), max(p[2] for p in mesh.verts)), (0.0, 0.07))
        self.assertGreater(min(face_area(mesh, face) for face in mesh.faces), 1e-8)

    def test_a_blades_corners_count_against_the_ground(self):
        """A leaf that lies on its side, its middle line over the ground; over a pot it may hang so."""
        foot = self.branches[0].points[1]
        leaf = Leaf(0, foot, foot, (0.0, 1.0, 0.0), (1.0, 0.0, 0.0), 2.5 * foot[2], 0.5)
        self.assertIsNone(leaf_problem((leaf,), self.branches, 0.01, SHAPE.reach))
        self.assertEqual(leaf_problem((leaf,), self.branches, 0.01, SHAPE.reach, SHAPE.points).rule, "below the ground")
        self.assertIsNone(leaf_problem((leaf,), self.branches, 0.01, SHAPE.reach, SHAPE.points, -0.2))
        for one in self.leaves[:40]:
            self.assertAlmostEqual(lowest(one, SHAPE.points), min(p[2] for p in leaf_mesh((one,), SHAPE).verts))

    def test_no_shoots_and_no_spurs_bear_no_leaves(self):
        self.assertEqual(on_spurs(self.branches, [], 10, HABIT, self.seeded), ())
        self.assertEqual(along_shoots(self.branches, [], 10, HABIT, self.seeded), ())
        self.assertEqual(along_shoots(self.branches, [shoot(0, self.branches[0])], 0, HABIT, self.seeded), ())

    def test_a_thin_stems_foot_is_light_and_follows_the_detail(self):
        faces = [len(wood_mesh(self.branches[:1], ROOT, detail)[0].faces) for detail in (FULL, Detail(0.25))]
        self.assertLess(faces[0], 60)
        self.assertLess(faces[1], 0.7 * faces[0])

    def test_the_wood_of_several_stems_is_whole(self):
        """Every stem has a flared foot on the ground and bark of its own; each branch is open at its start alone."""
        mesh, thick, grain, normals = wood_mesh(self.branches, ROOT)
        colors = furrowed(mesh.verts, thick, grain, BARK, 0.5, 3, 0.1)
        self.assertEqual(len(colors), len(mesh.verts))
        self.assertTrue(all(0.0 <= c <= 1.0 for rgb in colors for c in rgb))
        self.assertTrue(all(abs(dot(n, n) - 1.0) < 1e-6 for n in normals.values()))
        self.assertGreater(min(face_area(mesh, face) for face in mesh.faces), 1e-10)
        feet = [i for i, p in enumerate(mesh.verts) if p[2] == 0.0]
        self.assertEqual(min(p[2] for p in mesh.verts), 0.0)
        self.assertEqual(len({grain[i][2] for i in feet}), STEMS)
        for stem in self.branches[:STEMS]:
            own = [math.dist(mesh.verts[i], stem.points[0]) for i in feet if math.dist(mesh.verts[i], stem.points[0]) < 0.04]
            self.assertGreater(min(own, default=0.0), stem.radii[0])
        edges = Counter(frozenset(pair) for face in mesh.faces for pair in zip(face, (*face[1:], face[0])))
        self.assertLessEqual(max(edges.values()), 2)
        ends = Counter(i for edge, count in edges.items() if count == 1 for i in edge)
        self.assertEqual(set(ends.values()), {2})

    def test_it_turns_and_falls_by_patches_of_the_size_given(self):
        """With patches of its own size the plant is of many colours at once; with a tree's it turns all together."""
        for seed in SEEDS:
            autumn = pick_autumn(streams("a test", "plant", seed))
            self.assertTrue(0.0 < autumn.turned <= 1.0 and 0.0 <= autumn.fallen <= MOST_FALLEN)
            left = thinned(self.leaves, autumn.fallen, autumn.salt, PATCH)
            self.assertEqual(len(left), len(self.leaves) - round(autumn.fallen * len(self.leaves)))
            self.assertLessEqual(set(left), set(self.leaves))

        def spread(patch: float) -> float:
            """How far apart the leaves' colours are, red over green, over a few salts."""
            total = 0.0
            for salt in range(8):
                ratio = sorted(r / g for r, g, _ in turned_colors(self.leaves, "#557733", ("#b39b3c", "#8a6836"), 0.45, salt, patch))
                total += ratio[-len(ratio) // 10] - ratio[len(ratio) // 10]
            return total
        self.assertGreater(spread(PATCH), 1.2 * spread(8.0))

    def test_leaves_on_spurs_are_of_the_role_asked_for(self):
        """As flowers at the twigs' ends are, beside the leaves."""
        spurs = [index for index, branch in enumerate(self.branches) if branch.order == TWIG]
        some = on_spurs(self.branches, spurs, 3 * len(spurs), HABIT, self.seeded)
        self.assertEqual({leaf.branch for leaf in some}, set(spurs))
        self.assertIsNone(leaf_problem(some, self.branches, HABIT.petiole[1], SHAPE.reach))
        mesh = leaf_mesh(some, SHAPE, "flowers")
        self.assertEqual((set(mesh.roles), len(mesh.verts)), ({"flowers"}, SHAPE.corners * len(some)))
        self.assertEqual(set(leaf_mesh(some, SHAPE).roles), {"leaves"})
        self.assertEqual(len(leaf_colors(some, "#557733")), len(some))

    def test_a_pale_leaf_is_no_brighter_than_white(self):
        for colors in (leaf_colors(self.leaves, "#ffffff"),
                       turned_colors(self.leaves, "#ffffff", ("#ffffff", "#ffffff"), 0.5, 3, PATCH)):
            self.assertEqual(max(c for rgb in colors for c in rgb), 1.0)

    def test_leaves_at_a_branchs_end_alone(self):
        stem = self.branches[0]
        length = math.dist(stem.points[0], stem.points[-1])
        for most, run in ((0.1, 0.1), (5.0, 0.6 * length)):
            _, first, got = shoot(0, stem, most)
            self.assertAlmostEqual(got, run)
            self.assertAlmostEqual(first + got, length)


class LeafTests(unittest.TestCase):
    def test_a_leaf_is_whole_and_faces_one_way(self):
        """Every shape: no face without area, every one seen from above, and UVs from 0 to 1."""
        for name, shape in SHAPES.items():
            leaf = Leaf(0, (0.0, -0.5, 0.0), (0.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), 1.0, 0.0)
            mesh = leaf_mesh((leaf,), shape)
            for face in mesh.faces:
                self.assertGreater(face_area(mesh, face), 1e-3, name)
                self.assertGreater(face_normal(mesh, face)[2], 0.0, name)
            self.assertTrue(all(0.0 <= c <= 1.0 for uvs in mesh.uvs for uv in uvs for c in uv), name)


class FrondTests(unittest.TestCase):
    """A large leaf: a level rib along +Y, blades to its sides and a fan at its end."""
    GREEN = ((0.1, 0.2, 0.05), (0.2, 0.3, 0.1))

    def _rib(self, **how) -> Rib:
        points, ups = bent((0.0, 0.0, 1.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), 2.0, 10, **{"sag": 0.0, **how})
        return Rib(points, ups, (0.02,) * 11)

    def test_a_rib_bends_by_its_weight_and_keeps_its_length(self):
        ends = []
        for sag in (0.0, 0.5, 1.5, 6.0):
            rib = self._rib(sag=sag, twist=0.7)
            self.assertAlmostEqual(sum(map(math.dist, rib.points, rib.points[1:])), 2.0)
            for k in range(1, 11):
                self.assertAlmostEqual(dot(rib.ups[k], rib.ups[k]), 1.0)
                self.assertAlmostEqual(dot(rib.ups[k], tuple(b - a for a, b in zip(rib.points[k - 1], rib.points[k]))), 0.0)
            ends.append(rib.points[-1][2])
        self.assertEqual(ends, sorted(ends, reverse=True))
        self.assertEqual(ends[0], 1.0)
        # one that hangs already does not swing past straight down, nor does a stem that stands upright fall
        for way in ((0.0, 0.0, -1.0), (0.0, 0.0, 1.0)):
            points, _ = bent((0.0, 0.0, 9.0), way, (0.0, 1.0, 0.0), 2.0, 10, 3.0)
            self.assertAlmostEqual(math.dist(points[0], points[-1]), 2.0)

    def test_an_arch_bends_it_to_its_upper_side_whichever_way_it_points(self):
        self.assertGreater(self._rib(arch=1.0).points[-1][2], 1.5)
        points, ups = bent((0.0, 0.0, 9.0), (0.0, 0.0, -1.0), (0.0, 1.0, 0.0), 2.0, 40, 0.0, arch=math.pi / 2)
        self.assertAlmostEqual(points[-1][1], 4.0 / math.pi, delta=0.05)       # a quarter of a circle 2 m long
        self.assertAlmostEqual(ups[-1][2], 1.0, places=6)

    def test_it_turns_to_its_left(self):
        self.assertLess(self._rib(turn=0.5).points[-1][0], -0.1)

    def test_a_blade_is_folded_the_way_asked_and_seen_from_above(self):
        for cuts in OUTLINES:
            for fold in (-0.5, 0.5):
                leaf = Foliage()
                leaf.blade(Blade((0.0, 0.0, 1.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), 0.5, 0.05, 0.0), cuts, fold, self.GREEN)
                mesh, colors = leaf.mesh()
                self.assertEqual(triangles(mesh), 4 * cuts)
                self.assertEqual((colors[0], colors[-1]), self.GREEN)
                self.assertTrue(all(face_normal(mesh, face)[2] > 0.0 for face in mesh.faces))
                self.assertEqual(mesh.verts[1][2] > 1.0, fold > 0)
        self.assertLess(blade_line(Blade((0.0, 0.0, 1.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), 0.5, 0.05, 1.5), 2)[-1][0][2], 0.8)

    def test_blades_have_the_area_of_all_at_every_level_however_they_hang(self):
        """A blade of two triangles spans no bow: neither a stiff one, nor a narrow strand that hangs."""
        for length, width, sag, fold in ((0.4, 0.035, 0.0, 0.55), (0.4, 0.035, 0.3, 0.55), (0.9, 0.05, 1.5, -0.45), (0.4, 0.015, 1.5, 0.0)):
            blades = tuple(Blade((0.05 * k, 0.0, 1.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), length, width, sag) for k in range(60))
            for cuts in BLADES:
                areas = []
                for level in (0, 1, 2):
                    leaf = Foliage(level=level)
                    leaf.blades(blades, cuts, fold, self.GREEN)
                    mesh, _ = leaf.mesh()
                    self.assertTrue(all(face_normal(mesh, face)[2] > 0.0 for face in mesh.faces))
                    areas.append(sum(face_area(mesh, face) for face in mesh.faces))
                for area in areas[1:]:
                    self.assertAlmostEqual(area / areas[0], 1.0, delta=0.2, msg=(length, sag, cuts))

    def test_a_whole_leaf_is_one_sheet_wound_one_way(self):
        rib = self._rib(sag=0.8)
        middle, way, up = rib.at(0.7)
        across = cross(way, up)
        rays = tuple(Ray(add(scale(way, math.cos(a)), scale(across, math.sin(a))), 0.5, 1.0) for a in (0.2 * k - 1.4 for k in range(15)))
        for detail in (FULL, Detail(0.3)):
            leaf = Foliage(detail)
            leaf.rib(rib, self.GREEN)
            leaf.fan(Fan(middle, up, rays, 0.5, 0.3), self.GREEN)
            for share in (0.2, 0.4):
                p, on, over = rib.at(share)
                leaf.blade(Blade(p, cross(on, over), over, 0.4, 0.04, 0.5), 2, -0.4, self.GREEN)
            mesh, colors = leaf.mesh()
            self.assertEqual((len(colors), len(mesh.uvs)), (len(mesh.verts), len(mesh.faces)))
            self.assertGreater(min(face_area(mesh, face) for face in mesh.faces), 1e-8)
            edges = Counter(pair for face in mesh.faces for pair in zip(face, (*face[1:], face[0])))
            self.assertEqual(max(edges.values()), 1)
            self.assertTrue(all(0.0 <= c <= 1.0 for uvs in mesh.uvs for uv in uvs for c in uv))
            self.assertLessEqual({frozenset(edge) for edge in mesh.sharp}, {frozenset(edge) for edge in edges})


if __name__ == "__main__":
    unittest.main()
