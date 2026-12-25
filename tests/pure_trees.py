"""Tests for the trees family, without Blender: its plans, meshes, sidecar and seed sweep. Run with
plain Python:

    make test-pure T=tests/pure_trees.py

What needs Blender is in tests/test_trees.py. A plan takes a good part of a second, so the sweep runs
over processes, most of it on bare trees (their wood is a leafy one's), and the other tests share the
plans of `planned`.
"""
import functools
import json
import math
import unittest
from dataclasses import replace

from core.mesh import Detail, dot, face_area, triangles
from families.trees.growth import LIMB, STEM, TWIG
from families.trees.kinds import FORMS, KINDS
from families.trees.leaf import leaf_mesh
from families.trees.measured import SPANS, ratios
from families.trees.plan import Plan, plan_to_dict, plan_tree
from families.trees.rules import size_ranges, tree_problem
from families.trees.spec import TreeSpec
from families.trees.structure import STEMS, pick_variants
from tests.measured import span_problem
from tests.sweep import sweep_problems

SEEDS = range(6)
SWEPT, LEAFY = 400, 40           # seeds of the sweep: bare, and with their leaves
FORCED = 25                     # per form
HUGE = (10 ** 6, 10 ** 9 + 7, 2 ** 31, 2 ** 63)


@functools.lru_cache(maxsize=None)
def planned(seed: int, foliage: str = "leafy") -> Plan:
    return plan_tree(TreeSpec(seed=seed, foliage=foliage))


def _problem(kwargs: dict) -> str | None:
    """What is wrong with one plan of the sweep."""
    plan = plan_tree(TreeSpec(**kwargs))
    problem = tree_problem(plan)
    if problem:
        return str(problem)
    points = [p for b in plan.branches for p in b.points]
    points += [p for leaf in plan.leaves for p in (leaf.base, leaf.foot)]
    size = [max(p[k] for p in points) - min(p[k] for p in points) for k in range(3)]
    for axis, value, (lo, hi) in zip("XYZ", size, size_ranges(plan)):
        if not 0 < lo < value < hi:
            return f"{value:.2f} m along {axis}, outside {lo:.2f} to {hi:.2f}"
    if len([b for b in plan.branches if b.order == STEM]) != plan.variants.stems:
        return "a stem is missing"
    return span_problem({k: v for k, v in SPANS[plan.spec.kind].items() if plan.leaves or "leaf" not in k},
                        ratios(plan))


class PlanTests(unittest.TestCase):
    def test_every_seed_keeps_the_rules_and_the_measured_sizes(self):
        lo, hi = KINDS["london_plane"].dbh
        runs = [{"seed": s, "foliage": "bare"} for s in range(SWEPT)] + [{"seed": s} for s in range(LEAFY)]
        runs += [{"seed": s} for s in HUGE]
        for form in FORMS:
            runs += [{"seed": s, "form": form, "foliage": "bare", "dbh": lo + (hi - lo) * (s % 5) / 4}
                     for s in range(5000, 5000 + FORCED)]
            runs += [{"seed": 9, "form": form, "dbh": dbh} for dbh in (lo, hi)]
        found = sweep_problems(_problem, runs)
        self.assertFalse(found, f"{len(found)} of {len(runs)}: {found[:5]}")

    def test_every_species_has_measured_spans(self):
        self.assertEqual(set(SPANS), set(KINDS))

    def test_same_spec_same_plan(self):
        self.assertEqual(planned(3), plan_tree(TreeSpec(seed=3)))

    def test_leaves_and_colours_leave_the_wood_alone(self):
        for seed in SEEDS:
            bare = planned(seed, "bare")
            self.assertEqual(planned(seed).branches, bare.branches)
            self.assertEqual(bare.leaves, ())
            other = plan_tree(TreeSpec(seed=seed, color_seed=seed + 1, foliage="bare"))
            self.assertEqual(replace(other, spec=bare.spec, colors=bare.colors), bare)
            self.assertNotEqual(other.colors, bare.colors)

    def test_seeds_differ_in_structure(self):
        picked = [pick_variants(TreeSpec(seed=s)) for s in range(300)]
        self.assertEqual({v.form for v in picked}, set(FORMS))
        self.assertEqual({(v.form, v.stems) for v in picked}, {(f, n) for f, some in STEMS.items() for n in some})
        self.assertGreater(len(set(picked)), 40)
        limbs = {len([b for b in planned(s, "bare").branches if b.order == LIMB]) for s in SEEDS}
        self.assertGreater(len(limbs), 2)

    def test_the_trunk_leads(self):
        """Height, crown and wood all follow the trunk's diameter."""
        small, large = (plan_tree(TreeSpec(seed=4, dbh=d, foliage="bare")).dims for d in (0.4, 0.8))
        self.assertGreater(large.height, 1.25 * small.height)
        self.assertGreater(large.crown_width, 1.4 * small.crown_width)

    def test_the_radii_follow_da_vinci(self):
        """Up a stem, what a fork takes off is what leaves there, about: the wood has no step."""
        plan = planned(2, "bare")
        for branch in plan.branches[1:]:
            self.assertLessEqual(branch.radii[0], plan.branches[branch.parent].radii[branch.node] + 1e-9)
        self.assertAlmostEqual(plan.branches[0].radii[3] * 2, plan.dims.trunk_diameter, delta=0.02)

    def test_a_bad_spec_raises(self):
        for bad in ({"kind": "oak"}, {"seed": -1}, {"color_seed": -1}, {"form": "bush"}, {"dbh": 0.1}, {"dbh": 2.0},
                    {"foliage": "autumn"}):
            with self.assertRaises(ValueError, msg=bad):
                TreeSpec(**bad)

    def test_sidecar(self):
        plan = planned(1)
        doc = json.loads(json.dumps(plan_to_dict(plan)))
        self.assertEqual((doc["family"], doc["kind"], doc["species"]), ("trees", "london_plane", "London plane"))
        self.assertEqual(doc["variants"]["form"], plan.variants.form)
        self.assertEqual(set(doc["dimensions"]), {"height", "trunk_diameter", "crown_width", "crown_base"})
        lowest = min([p[2] for b in plan.branches[1:] for p in b.points] + [leaf.base[2] for leaf in plan.leaves])
        self.assertLessEqual(doc["dimensions"]["crown_base"], lowest + 1e-3)


class RuleTests(unittest.TestCase):
    """Each rule flags the fault it is for, made by hand in a good plan."""

    def setUp(self):
        self.plan = planned(1)

    def _rule(self, **changes) -> str | None:
        problem = tree_problem(replace(self.plan, **changes))
        return problem and problem.rule

    def _branches(self, index: int, **changes):
        branches = list(self.plan.branches)
        branches[index] = replace(branches[index], **changes)
        return tuple(branches)

    def test_a_good_plan_passes(self):
        self.assertIsNone(tree_problem(self.plan))

    def test_a_floating_branch(self):
        twig = self.plan.branches[-1]
        moved = tuple((x + 0.05, y, z) for x, y, z in twig.points)
        self.assertEqual(self._rule(branches=self._branches(-1, points=moved)), "floats")

    def test_a_branch_thicker_than_what_carries_it(self):
        twig = self.plan.branches[-1]
        self.assertEqual(self._rule(branches=self._branches(-1, radii=(0.2,) * len(twig.radii))),
                         "thicker than what carries it")
        self.assertEqual(self._rule(branches=self._branches(-1, radii=(0.003,) * (len(twig.radii) - 1) + (0.2,))),
                         "thicker further out")

    def test_a_branch_below_the_ground(self):
        twig = self.plan.branches[-1]
        self.assertEqual(self._rule(branches=self._branches(-1, points=(*twig.points[:-1], (0.0, 0.0, -0.1)))),
                         "below the ground")

    def test_a_stem_out_of_the_crown(self):
        trunk = self.plan.branches[0]
        points = trunk.points[:-3] + tuple((x + 30.0, y, z) for x, y, z in trunk.points[-3:])
        self.assertIn(self._rule(branches=(replace(trunk, points=points),)),
                      ("cuts the crown's envelope", "folds back"))
        wide = replace(self.plan.frame, crown=replace(self.plan.frame.crown, radius=0.5))
        self.assertEqual(self._rule(frame=wide), "cuts the crown's envelope")

    def test_a_limb_through_a_stem(self):
        index, limb = next((k, b) for k, b in enumerate(self.plan.branches) if b.order == LIMB and b.parent == 0)
        there = self.plan.branches[1].points[5]
        points = (*limb.points[:3], there, *limb.points[4:])
        self.assertIn(self._rule(branches=self._branches(index, points=points)),
                      ("runs through a stem", "folds back", "floats"))

    def test_a_floating_leaf(self):
        leaf = self.plan.leaves[7]
        x, y, z = leaf.foot
        for bad in (leaf._replace(foot=(x + 0.1, y, z)), leaf._replace(base=(x, y, z + 0.4))):
            self.assertEqual(self._rule(leaves=(*self.plan.leaves[:7], bad, *self.plan.leaves[8:])), "floats")

    def test_a_tree_unlike_a_measured_one(self):
        for dims in ({"height": 45.0}, {"crown_width": 60.0}, {"crown_base": 1.8}):
            self.assertEqual(self._rule(dims=replace(self.plan.dims, **dims)), "unlike a measured one")


class MeshTests(unittest.TestCase):
    def test_the_wood_is_whole(self):
        for seed in SEEDS:
            plan = planned(seed, "bare")
            mesh, colors, normals = plan.wood()
            self.assertEqual(len(colors), len(mesh.verts))
            self.assertTrue(all(0.0 <= c <= 1.0 for rgb in colors for c in rgb))
            self.assertEqual(min(v[2] for v in mesh.verts), 0.0)
            self.assertTrue(all(abs(dot(n, n) - 1.0) < 1e-6 for n in normals.values()))
            self.assertGreater(len(normals), 200)
            self.assertGreater(min(face_area(mesh, f) for f in mesh.faces), 1e-9)
            self.assertTrue(all(len(c) == len(f) for c, f in zip(mesh.uvs, mesh.faces)))
            self.assertEqual({i for f in mesh.faces for i in f}, set(range(len(mesh.verts))))

    def test_a_coarser_mesh_is_the_same_tree(self):
        plan = planned(2, "bare")
        fine, coarse = plan.wood()[0], plan.wood(Detail(0.5))[0]
        self.assertLess(triangles(coarse), 0.75 * triangles(fine))
        for k in range(3):
            for end in (min, max):
                self.assertAlmostEqual(end(v[k] for v in fine.verts), end(v[k] for v in coarse.verts), delta=0.05)

    def test_leaves_hang_on_their_twigs_and_face_up(self):
        plan = planned(0)
        mesh = leaf_mesh(plan.leaves[:200])
        self.assertEqual((len(mesh.verts), len(mesh.faces)), (1600, 1000))
        for k, leaf in enumerate(plan.leaves[:200]):
            self.assertLess(math.dist(mesh.verts[8 * k], leaf.foot), 0.005)
        up = sum(leaf.face[2] > 0.3 for leaf in plan.leaves) / len(plan.leaves)
        self.assertGreater(up, 0.95)
        self.assertGreater(sum(plan.branches[leaf.branch].order == TWIG for leaf in plan.leaves), len(plan.leaves) / 2)


if __name__ == "__main__":
    unittest.main()
