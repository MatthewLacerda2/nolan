"""Tests for the palms of the trees family, without Blender: their plans, meshes, sidecar and seed sweep. Run with plain Python:

    make test-pure T=tests/pure_palms.py

The branching trees are in tests/pure_trees.py, a leaf along a rib in tests/pure_vegetation.py, what needs Blender in
tests/test_trees.py.
"""
import functools
import json
import math
import unittest
from collections import Counter
from dataclasses import replace

from core.mesh import Detail, face_area, triangles
from families.trees.kinds import KINDS, RECIPES
from families.trees.palms.kinds import PALMS
from families.trees.palms.plan import Plan, plan_palm, plan_to_dict
from families.trees.palms.rules import palm_problem, size_ranges
from families.trees.palms.spec import PalmSpec
from families.trees.palms.structure import pick_variants
from families.trees.recipes import spec_of
from tests.sweep import sweep_problems

SWEPT, FORCED = 24, 3           # seeds of the sweep per species, and per option forced
HUGE = (10 ** 6, 10 ** 9 + 7, 2 ** 31, 2 ** 63)
COCONUT, DATE, FAN = "coconut_palm", "date_palm", "fan_palm"


@functools.lru_cache(maxsize=None)
def planned(kind: str = COCONUT, seed: int = 2, **options) -> Plan:
    return plan_palm(PalmSpec(kind, seed, **options))


def _problem(kwargs: dict) -> str | None:
    """What is wrong with one plan of the sweep, or with its meshes."""
    plan = plan_palm(PalmSpec(**kwargs))
    problem = palm_problem(plan)
    if problem:
        return str(problem)
    verts = plan.wood()[0].verts + plan.foliage()[0].verts
    for axis, line, (lo, hi) in zip("XYZ", zip(*verts), size_ranges(plan)):
        if not 0 < lo < max(line) - min(line) < hi:
            return f"{max(line) - min(line):.2f} m along {axis}, outside {lo:.2f} to {hi:.2f}"
    return None if min(v[2] for v in verts) == 0.0 else "it does not stand on the ground"


def _broken_mesh(run: tuple) -> str | None:
    """What is wrong with a palm's two meshes at one level of detail."""
    kind, options, share = run
    plan = plan_palm(PalmSpec(kind, 3, **options))
    for name, (mesh, colors) in (("wood", plan.wood(Detail(share))[:2]), ("foliage", plan.foliage(Detail(share)))):
        edges = Counter(pair for f in mesh.faces for pair in zip(f, (*f[1:], f[0])))
        whole = {
            "a colour per vertex": len(colors) == len(mesh.verts),
            "colours from 0 to 1": all(0.0 <= c <= 1.0 for rgb in colors for c in rgb),
            "no face without area": min(face_area(mesh, f) for f in mesh.faces) > 1e-9,
            "a UV per corner": all(len(c) == len(f) for c, f in zip(mesh.uvs, mesh.faces)),
            "every vertex on a face": {i for f in mesh.faces for i in f} == set(range(len(mesh.verts))),
            "neighbours wound alike": max(edges.values()) == 1}
        for what, so in whole.items():
            if not so:
                return f"{name}, not so: {what}"
    return None


class PlanTests(unittest.TestCase):
    def test_every_seed_keeps_the_rules_and_the_measured_sizes(self):
        runs = []
        for kind, palm in PALMS.items():
            lo, hi = palm.trunk.height
            some = [{"seed": s} for s in (*range(SWEPT), *HUGE)]
            for dead in palm.dead:
                for fruit in (True, False) if palm.fruit else (False,):
                    some += [{"seed": s, "dead": dead, "fruit": fruit, "height": lo + (hi - lo) * (s % FORCED) / (FORCED - 1)}
                             for s in range(5000, 5000 + FORCED)]
            runs += [{"kind": kind, **run} for run in some]
        found = sweep_problems(_problem, runs, chunk=4)
        self.assertFalse(found, f"{len(found)} of {len(runs)}: {found[:5]}")

    def test_every_kind_has_a_recipe(self):
        self.assertEqual(set(RECIPES), {*KINDS, *PALMS})
        self.assertFalse(set(KINDS) & set(PALMS))

    def test_same_spec_same_plan_and_colours_alone_by_the_colour_seed(self):
        for kind in PALMS:
            one, other = plan_palm(PalmSpec(kind, 3)), plan_palm(PalmSpec(kind, 3, color_seed=4))
            self.assertEqual(one, plan_palm(PalmSpec(kind, 3)))
            self.assertNotEqual(one.colors, other.colors)
            self.assertEqual(replace(other, spec=one.spec, colors=one.colors), one)
            self.assertEqual(one.wood()[0], other.wood()[0])

    def test_seeds_differ_in_structure(self):
        for kind, palm in PALMS.items():
            picked = [pick_variants(PalmSpec(kind, s)) for s in range(400)]
            for name, options in (("trunk", palm.trunk.stances), ("crown", palm.crowns), ("dead", palm.dead), ("boots", palm.boots)):
                self.assertEqual({getattr(v, name) for v in picked}, set(options), (kind, name))
            self.assertEqual({v.fruit for v in picked}, {True, False} if palm.fruit else {False})
            self.assertGreaterEqual(len(set(picked)), 12, kind)

    def test_fronds_open_from_upright_to_hanging_by_the_golden_angle(self):
        for kind in PALMS:
            living = [f for f in planned(kind).fronds if not f.dead]
            rises = [math.degrees(math.asin((q[2] - p[2]) / math.dist(p, q))) for p, q in (f.rib.points[:2] for f in living)]
            self.assertGreater(rises[0], 75.0, kind)
            third = len(rises) // 3
            self.assertGreater(sum(rises[:third]) / third, sum(rises[-third:]) / third + 40.0, kind)
            bends = {round(f.rib.points[-1][2] - f.rib.points[0][2], 4) for f in living}
            self.assertEqual(len(bends), len(living))

    def test_a_coconut_palm_leans_and_comes_up_again(self):
        seeds = [s for s in range(60) if pick_variants(PalmSpec(COCONUT, s)).trunk == "bowed"]
        for seed in seeds[:4]:
            stem = planned(COCONUT, seed).stem
            foot, top = (math.degrees(math.atan2(math.dist(p[:2], q[:2]), q[2] - p[2])) for p, q in (stem.points[:2], stem.points[-2:]))
            self.assertGreater(foot, top + 15.0)

    def test_leaflets_lie_flat_on_a_coconut_and_in_several_planes_on_a_date(self):
        def spread(kind):
            """How far neighbours point apart, degrees."""
            blades = next(f for f in planned(kind).fronds if 0.3 < f.age < 0.4).blades[20::2]
            return sum(math.degrees(math.acos(min(1.0, sum(a * b for a, b in zip(p.along, q.along))))) for p, q in zip(blades, blades[1:]))
        self.assertGreater(spread(DATE), 2 * spread(COCONUT))

    def test_a_short_palm_holds_its_fronds_over_a_person(self):
        for seed in range(4):
            self.assertGreater(plan_palm(PalmSpec(COCONUT, seed, height=5.5)).dims.crown_base, 1.9)

    def test_options_that_are_not_a_palms_are_refused(self):
        self.assertEqual(spec_of(COCONUT, 1, site="street", season="summer", form=None, dbh=None), PalmSpec(COCONUT, 1))
        for kind, option in ((COCONUT, {"season": "winter"}), (DATE, {"season": "autumn"}), (FAN, {"site": "park"}),
                             (FAN, {"form": "leader"}), (DATE, {"dbh": 0.4}), ("ginkgo", {"height": 9.0}),
                             ("ginkgo", {"fruit": False}), ("ginkgo", {"dead": "none"})):
            with self.assertRaises(ValueError, msg=(kind, option)):
                spec_of(kind, 1, **option)

    def test_a_bad_spec_raises(self):
        for bad in ({"kind": "ginkgo"}, {"seed": -1}, {"color_seed": -1}, {"height": 2.0}, {"height": 40.0}, {"dead": "skirt"},
                    {"kind": FAN, "fruit": True}):
            with self.assertRaises(ValueError, msg=bad):
                PalmSpec(**bad)

    def test_sidecar(self):
        plan = planned(COCONUT, 2)
        doc = json.loads(json.dumps(plan_to_dict(plan)))
        self.assertEqual((doc["family"], doc["kind"], doc["species"]), ("trees", COCONUT, "coconut palm"))
        self.assertEqual(set(doc["dimensions"]), {"height", "trunk_height", "trunk_diameter", "crown_width", "crown_base"})
        self.assertAlmostEqual(doc["dimensions"]["crown_base"], min(v[2] for v in plan.foliage()[0].verts), places=3)
        self.assertAlmostEqual(doc["dimensions"]["trunk_height"], doc["crown_center"][2], places=3)
        self.assertEqual(doc["leaves"], len(plan.fronds))
        self.assertGreater(doc["fruit"]["nuts"], 0)


class RuleTests(unittest.TestCase):
    """Each rule flags the fault it is for, made by hand in a good plan."""

    def _rule(self, plan: Plan, **changes) -> str | None:
        problem = palm_problem(replace(plan, **changes))
        return problem and problem.rule

    def _frond(self, plan: Plan, index: int, shift) -> tuple:
        fronds = list(plan.fronds)
        rib = fronds[index].rib
        fronds[index] = fronds[index]._replace(rib=rib._replace(points=tuple(shift(k, p) for k, p in enumerate(rib.points))))
        return tuple(fronds)

    def test_a_good_plan_passes(self):
        for kind in PALMS:
            self.assertIsNone(palm_problem(planned(kind)))

    def test_a_frond_off_the_trunk_through_it_or_under_the_ground(self):
        plan = planned()
        x, y, z = plan.stem.top
        for shift, rule in ((lambda k, p: (p[0] + 1.0, p[1], p[2]), "floats"),
                            (lambda k, p: (p[0], p[1], p[2] if k < 9 else -0.1), "below the ground"),
                            (lambda k, p: p if k < 6 else plan.stem.at(plan.stem.length - 0.4 * (k - 4))[0], "runs through the trunk")):
            self.assertEqual(self._rule(plan, fronds=self._frond(plan, 25, shift)), rule)
        lifted = replace(plan.stem, points=tuple((a, b, c + 0.1) for a, b, c in plan.stem.points))
        self.assertEqual(self._rule(plan, stem=lifted), "off the ground")

    def test_nuts_in_the_trunk_or_in_each_other(self):
        plan = planned()
        bunch = plan.bunches[0]
        first, second, *rest = bunch.nuts
        for nut, rule in ((second._replace(middle=first.middle), "runs into another"),
                          (second._replace(middle=plan.stem.at(plan.stem.length - 0.5)[0]), "runs into the trunk")):
            self.assertEqual(self._rule(plan, bunches=(bunch._replace(nuts=(first, nut, *rest)), *plan.bunches[1:])), rule)

    def test_a_palm_unlike_a_measured_one(self):
        plan = planned()
        self.assertEqual(self._rule(plan, fronds=plan.fronds[:15]), "unlike a measured one")
        self.assertEqual(self._rule(plan, stem=replace(plan.stem, breast=0.5)), "unlike a measured one")


class MeshTests(unittest.TestCase):
    def test_the_meshes_are_whole_at_every_level(self):
        runs = [(kind, {"dead": dead}, share) for kind, palm in PALMS.items() for dead in palm.dead for share in (1.0, 0.5, 0.2)]
        self.assertEqual(sweep_problems(_broken_mesh, runs, chunk=1), [])

    def test_a_coarser_mesh_is_the_same_palm(self):
        for kind in PALMS:
            plan = planned(kind)
            for one, other in ((plan.wood()[0], plan.wood(Detail(0.5))[0]), (plan.foliage()[0], plan.foliage(Detail(0.5))[0])):
                self.assertLess(triangles(other), 0.93 * triangles(one), kind)
                for k in range(3):
                    for end in (min, max):
                        self.assertAlmostEqual(end(v[k] for v in one.verts), end(v[k] for v in other.verts), delta=0.2)


if __name__ == "__main__":
    unittest.main()
