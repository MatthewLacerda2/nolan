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
from collections import Counter
from dataclasses import replace

from core.mesh import FULL, Detail, dot, face_area, face_normal, lerp, norm, sub, triangles
from families.trees.foliage import leaf_count, thinned
from families.trees.growth import BRANCH, LIMB, OVER, STEM, TWIG, Branch, _toward
from families.trees.kinds import KINDS, PARK, SITES
from families.trees.leaf import SHAPES, Leaf, leaf_mesh
from families.trees.measured import AREA, SPANS, ratios, spans
from families.trees.paint import bark_colors, leaf_colors, turned_colors
from families.trees.plan import Plan, plan_to_dict, plan_tree
from families.trees.rules import COIL, _crown_problem, size_ranges, tree_problem
from families.trees.spec import TreeSpec
from families.trees.structure import MOST_FALLEN, STEMS, pick_variants, plan_frame, seeded_by
from families.trees.wood import Tube, Wood, _trunk, wood_mesh
from tests.measured import span_problem
from tests.sweep import sweep_problems

SEEDS = range(6)
PLANE = "london_plane"
SWEPT, LEAFY = 38, 2            # seeds of the sweep, per species and site: bare, and with their leaves
THIN = 60                       # and bare, of its thinnest trunk: the crowns with the fewest shoots
FORCED = 6                      # and per form
STEP = 0.08                     # the most a trunk's slope changes from one ring to the next
# good trees at the edge of what is allowed: the thinnest crowns known, and a shoot high over its crown (393)
EDGES = (*({"seed": s} for s in (393, 498, 509, 2815, 3008, 5180)), {"seed": 7, "form": "fork", "dbh": 0.4},
         # shallow crowns on few limbs, which had too few leaves
         *({"kind": "pin_oak", "seed": s} for s in (417, 559, 569, 1257, 1284, 2067, 100027, 100440)),
         *({"kind": "pin_oak", "seed": s, "dbh": 0.3} for s in (5053, 5083, 5095, 5117, 5177)),
         {"kind": "honey_locust", "seed": 5084, "dbh": 0.2}, {"kind": "american_elm", "seed": 10160},
         {"kind": "american_elm", "seed": 5206, "dbh": 0.4},
         # a ginkgo with few spurs, and a wide one
         {"kind": "ginkgo", "seed": 2692}, {"kind": "ginkgo", "seed": 90060, "dbh": 0.5},
         # ginkgos whose limbs all happened to be short, which were too narrow
         *({"kind": "ginkgo", "seed": s, "season": "winter"} for s in (30298, 31738)),
         *({"kind": "ginkgo", "seed": s, "season": "winter", "site": "park"} for s in (20209, 31286)))
LEAST_PLANTED = 0.92            # the leaves planned have at least this share of the area that `leaf_count` promises
SHORT_LIMB = TreeSpec("honey_locust", 913972, dbh=0.2, season="winter")      # a limb whose goal is where it starts, nearly
# a limb sets off steeply, or away from its end, and used to loop over the crown or to circle its end
STEEP = {PLANE: (31625, 30908, 30469, 30226, 30457, 203), "honey_locust": (655, 852, 910), "pin_oak": (350, 351, 658),
         "ginkgo": (12, 14, 30, 32, 36), "american_elm": (282, 388, 843, 342)}
# the trees that REFERENCES.md draws a species' lines through: trunk, height and crown width, m
PARK_MEASURED = {"honey_locust": ((0.88, 22.6, 24.1), (1.41, 27.4, 23.8), (1.44, None, 24.4)),
                 "pin_oak": ((0.97, 26.7, 21.0), (1.33, 38.7, 26.5), (1.41, 31.7, 29.9), (1.7, 32.0, 29.3)),
                 "ginkgo": ((0.69, None, 18.3), (1.47, 21.7, 18.9), (1.52, 25.6, 23.5), (1.5, 27.4, 26.2), (1.54, 26.2, 29.0),
                            (2.07, 29.6, 32.0)),
                 "american_elm": ((0.27, None, 11.9), (0.34, None, 16.6), (0.62, 17.0, 21.3), (1.84, 24.4, 26.5),
                                  (2.03, 33.5, 35.4), (2.1, 34.1, 25.7)),
                 "london_plane": ((1.95, 35.0, 33.0),)}
# heavy limbs near the top that turned back over the crown at an elbow
ELBOWS = {"honey_locust": (1, 3, 5), "american_elm": (2, 8, 10)}
MEASURED = {"honey_locust": ((0.88, 22.6, 24.1), (1.41, 27.4, 23.8)),
            "pin_oak": ((0.36, 9.9, None), (0.97, 26.7, 21.0), (1.41, 31.7, 29.9), (1.7, 32.0, 29.3)),
            "ginkgo": ((1.09, 21.6, None), (1.5, 27.4, 26.2), (1.54, 26.2, 29.0), (1.65, 26.0, None), (2.07, 29.6, 32.0)),
            "american_elm": ((0.27, None, 11.9), (0.34, None, 16.6), (1.84, 24.4, 26.5), (2.03, 33.5, 35.4),
                             (2.1, 34.1, 25.7))}      # but for one 2.61 m thick, far past any that is drawn
HUGE = (10 ** 6, 10 ** 9 + 7, 2 ** 31, 2 ** 63)


@functools.lru_cache(maxsize=None)
def planned(seed: int, season: str = "summer", kind: str = PLANE, site: str = "street") -> Plan:
    return plan_tree(TreeSpec(kind, seed, site=site, season=season))


def _promised_area(plan: Plan) -> float:
    """The leaf area over the crown's ground that a tree would have, from its bare wood: no leaf is planned."""
    species = plan.spec.species
    each = SHAPES[species.leaf].area * (sum(species.leaf_width) / 2) ** 2
    return leaf_count(plan.branches, species, seeded_by(plan.spec)) * each / (math.pi * plan.dims.crown_width ** 2 / 4)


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
    if not plan.leaves and LEAST_PLANTED * _promised_area(plan) < SPANS[plan.spec.kind][AREA][0]:
        return f"too few leaves: {_promised_area(plan):.2f} of its crown's ground at most"
    return span_problem({k: v for k, v in spans(plan.spec).items() if plan.leaves or "leaf" not in k},
                        ratios(plan))


class PlanTests(unittest.TestCase):
    def test_every_seed_keeps_the_rules_and_the_measured_sizes(self):
        runs = list(EDGES)
        for kind, species in KINDS.items():
            lo, hi = species.dbh
            for site, leafy in (("street", "summer"), ("park", "autumn")):
                some = [{"seed": s, "season": "winter"} for s in range(SWEPT)] + [{"seed": s, "season": leafy} for s in range(LEAFY)]
                some += [{"seed": s, "season": "winter"} for s in HUGE]
                some += [{"seed": s, "season": "winter", "dbh": lo} for s in range(6000, 6000 + THIN)]
                for form in species.forms:
                    some += [{"seed": s, "form": form, "season": "winter", "dbh": lo + (hi - lo) * (s % 5) / 4}
                             for s in range(5000, 5000 + FORCED)]
                    some.append({"seed": 9, "form": form, "season": leafy, "dbh": lo if site == "street" else hi})
                runs += [{"kind": kind, "site": site, **run} for run in some]
        found = sweep_problems(_problem, runs, chunk=2)
        self.assertFalse(found, f"{len(found)} of {len(runs)}: {found[:5]}")

    def test_every_species_has_measured_spans(self):
        self.assertEqual(set(SPANS), set(KINDS))

    def test_the_reference_trees_would_pass(self):
        """A species' lines pass within the span of every tree they are drawn through."""
        lines = [(KINDS[kind], kind, trees) for kind, trees in MEASURED.items()]
        for species, kind, trees in lines + [(PARK[kind], kind, trees) for kind, trees in PARK_MEASURED.items()]:
            for dbh, *sizes in trees:
                for size, name, value in zip((species.height, species.crown_width),
                                             ("height for its trunk", "crown width for its trunk"), sizes):
                    if value:
                        low, high = (size.at(dbh, share) for share in SPANS[kind][name])
                        self.assertTrue(low < value < high, f"{kind} {dbh}: {name} {value}, not {low:.1f} to {high:.1f}")

    def test_same_spec_same_plan(self):
        for kind in KINDS:
            self.assertEqual(planned(3, kind=kind), plan_tree(TreeSpec(kind, 3)))

    def test_leaves_and_colours_leave_the_wood_alone(self):
        for seed in SEEDS:
            bare = planned(seed, "winter")
            self.assertEqual(planned(seed).branches, bare.branches)
            self.assertEqual(bare.leaves, ())
            other = plan_tree(TreeSpec(seed=seed, color_seed=seed + 1, season="winter"))
            self.assertEqual(replace(other, spec=bare.spec, colors=bare.colors), bare)
            self.assertNotEqual(other.colors, bare.colors)

    def test_an_autumn_tree_is_its_summer_one_turned(self):
        """The same wood, and the same leaves but for those that are down; `color_seed` moves none."""
        shares = []
        for kind, seed in [(kind, 1) for kind in KINDS] + [(PLANE, 0), (PLANE, 2)]:
            summer, autumn = (planned(seed, season, kind) for season in ("summer", "autumn"))
            self.assertEqual(autumn.branches, summer.branches)
            self.assertLessEqual(set(autumn.leaves), set(summer.leaves))
            share = 1.0 - len(autumn.leaves) / len(summer.leaves)
            self.assertAlmostEqual(share, autumn.autumn.fallen, places=3)
            self.assertLessEqual(share, MOST_FALLEN)
            shares.append(share)
        self.assertTrue(min(shares) == 0.0 and max(shares) > 0.1, shares)
        other = plan_tree(replace(planned(0, "autumn").spec, color_seed=7))
        self.assertEqual((other.leaves, other.autumn), (planned(0, "autumn").leaves, planned(0, "autumn").autumn))
        self.assertNotEqual(other.colors, planned(0, "autumn").colors)

    def test_a_park_tree_is_lower_and_wider(self):
        for kind in KINDS:
            street, park = ([planned(seed, "winter", kind, site) for seed in SEEDS] for site in SITES)
            for a, b in zip(street, park):
                self.assertEqual(a.dims.trunk_diameter, b.dims.trunk_diameter)
                self.assertLess(b.dims.crown_base, a.dims.crown_base, b.spec)
            across = [sum(plan.dims.crown_width / plan.dims.height for plan in some) for some in (street, park)]
            self.assertGreater(across[1], 1.08 * across[0], kind)
            low = [sum(max(b.radii[0] for b in [b for b in plan.branches if b.order == LIMB][:3]) for plan in some)
                   for some in (street, park)]
            self.assertGreater(low[1], 1.05 * low[0], f"{kind}: its low limbs are no heavier")

    def test_no_crown_is_flatter_than_its_species_grows(self):
        for kind in KINDS:
            for site in SITES:
                for seed in range(300):
                    spec = TreeSpec(kind, seed, site=site)
                    crown = plan_frame(spec, pick_variants(spec)).crown
                    self.assertGreaterEqual((crown.top - crown.base) / (2 * crown.radius), spec.species.squattest - 1e-9, spec)

    def test_no_heavy_limb_turns_back(self):
        """A limb that starts away from the axis ends no nearer to it, and one that takes its stem's place goes on
        the stem's way."""
        for kind, seeds in ELBOWS.items():
            for plan in (planned(seed, "winter", kind) for seed in seeds):
                for limb in (b for b in plan.branches if b.order == LIMB and b.radii[0] > 0.07):
                    out = [math.hypot(*p[:2]) for p in limb.points]
                    self.assertLess(max(out) - out[-1], 1.0, (plan.spec, limb.place))
                    stem = plan.branches[limb.parent]
                    if limb.radii[0] > stem.radii[min(limb.node + 2, len(stem.radii) - 1)]:
                        before, after = stem.points[limb.node - 3], limb.points[min(4, len(limb.points) - 1)]
                        way = [norm(sub(b, a)) for a, b in ((before, limb.points[0]), (limb.points[0], after))]
                        self.assertGreater(dot(*way), math.cos(math.radians(75)), (plan.spec, limb.place))

    def test_seeds_differ_in_structure(self):
        for kind, species in KINDS.items():
            picked = [pick_variants(TreeSpec(kind, s)) for s in range(300)]
            self.assertEqual({(v.form, v.stems) for v in picked}, {(f, n) for f in species.forms for n in STEMS[f]})
            self.assertEqual({v.crown for v in picked}, set(species.crowns))
            self.assertGreater(len(set(picked)), 15, kind)
        limbs = {len([b for b in planned(s, "winter").branches if b.order == LIMB]) for s in SEEDS}
        self.assertGreater(len(limbs), 2)

    def test_each_species_has_an_outline_of_its_own(self):
        """How high its crown is widest, how slender it is, and which way its low limbs go."""
        widest, slender = {}, {}
        for kind in KINDS:
            shapes = []
            for seed in range(8):
                plan = planned(seed, "winter", kind)
                points = [p for b in plan.branches if b.order > LIMB for p in b.points]
                low, high = min(p[2] for p in points), max(p[2] for p in points)
                far = [max([math.hypot(p[0], p[1]) for p in points
                            if k <= 5 * (p[2] - low) / (high - low) <= k + 1], default=0.0) for k in range(5)]
                shapes.append((far.index(max(far)), plan.dims.height / plan.dims.crown_width))
            widest[kind], slender[kind] = (sorted(column)[4] for column in zip(*shapes))
        self.assertLessEqual(widest["pin_oak"], 1)              # a pyramid
        self.assertGreaterEqual(widest["american_elm"], 2)      # a vase
        self.assertEqual(max(slender, key=slender.get), "ginkgo")
        self.assertLess(slender["honey_locust"], slender["london_plane"])

    def test_a_pin_oaks_low_limbs_droop_and_its_high_ones_rise(self):
        for seed in SEEDS:
            limbs = [b for b in planned(seed, "winter", "pin_oak").branches if b.order == LIMB]
            falls = [b.points[-1][2] - b.points[0][2] for b in sorted(limbs, key=lambda b: b.points[0][2])]
            self.assertLess(max(falls[:4]), 0.0)
            self.assertGreater(min(falls[-4:]), 0.0)

    def test_an_elm_divides_low_and_hangs_at_its_ends(self):
        for seed in SEEDS:
            plan = planned(seed, "winter", "american_elm")
            self.assertGreaterEqual(plan.variants.stems, 3)
            self.assertLess(plan.frame.fork, 0.45 * plan.dims.height)
            twigs = [b for b in plan.branches if b.order == TWIG]
            self.assertGreater(sum(b.points[-1][2] < b.points[0][2] for b in twigs), 0.6 * len(twigs))

    def test_a_ginkgos_leaves_stand_together_on_its_spurs(self):
        plan = planned(1, kind="ginkgo")
        each = Counter(leaf.branch for leaf in plan.leaves)
        self.assertLessEqual(max(each.values()), KINDS["ginkgo"].cluster)
        self.assertGreater(sum(each.values()) / len(each), 2.0)
        for index in each:
            self.assertEqual(plan.branches[index].order, TWIG)
            self.assertLess(math.dist(plan.branches[index].points[0], plan.branches[index].points[-1]), 0.05)

    def test_the_trunk_leads(self):
        """Height, crown and wood all follow the trunk's diameter."""
        small, large = (plan_tree(TreeSpec(seed=4, dbh=d, season="winter")).dims for d in (0.4, 0.8))
        self.assertGreater(large.height, 1.25 * small.height)
        self.assertGreater(large.crown_width, 1.4 * small.crown_width)

    def test_no_limb_loops_over_the_crown(self):
        """A limb rises little over the end it heads for and over the crown's top, and goes there without a coil."""
        self.assertEqual(set(STEEP), set(KINDS))
        for kind, seeds in STEEP.items():
            for plan in (planned(seed, "winter", kind) for seed in seeds):
                for limb in (b for b in plan.branches if b.order == LIMB):
                    peak = max(p[2] for p in limb.points)
                    self.assertLess(peak, max(limb.points[0][2], limb.points[-1][2] + KINDS[kind].arch) + 0.4, plan.spec)
                    self.assertLess(peak, plan.frame.crown.top + OVER + 0.4, plan.spec)
                    length = sum(math.dist(p, q) for p, q in zip(limb.points, limb.points[1:]))
                    self.assertLess(length, 1.6 * math.dist(limb.points[0], limb.points[-1]), plan.spec)

    def test_a_line_to_a_goal_at_hand_has_two_points(self):
        """However near its goal, a limb is a line that can be drawn."""
        plan = plan_tree(SHORT_LIMB)
        self.assertGreater(min(len(b.points) for b in plan.branches), 1)
        self.assertIsNone(tree_problem(plan))
        plan.wood()
        species, start = KINDS["honey_locust"], (0.0, 0.0, 5.0)
        for near in (0.01, 0.1, 0.5):
            line = _toward(start, (1.0, 0.0, 0.0), (near, 0.0, 5.0), 0.4, 0.2, plan.frame.crown, species,
                           seeded_by(plan.spec)("a test's line"))
            self.assertGreater(len(line), 1, near)

    def test_the_leaves_planned_have_the_area_promised(self):
        """What the sweep judges a bare tree's leaves by is what its leafy twin has."""
        for kind in KINDS:
            for seed in range(3):
                share = ratios(planned(seed, kind=kind))[AREA] / _promised_area(planned(seed, "winter", kind))
                self.assertTrue(LEAST_PLANTED < share < 1.03, f"{kind} {seed}: {share:.3f}")

    def test_the_radii_follow_da_vinci(self):
        """Up a stem, what a fork takes off is what leaves there, about: the wood has no step."""
        plan = planned(2, "winter")
        for branch in plan.branches[1:]:
            self.assertLessEqual(branch.radii[0], plan.branches[branch.parent].radii[branch.node] + 1e-9)
        self.assertAlmostEqual(plan.branches[0].radii[3] * 2, plan.dims.trunk_diameter, delta=0.02)

    def test_a_bad_spec_raises(self):
        for bad in ({"kind": "oak"}, {"seed": -1}, {"color_seed": -1}, {"form": "bush"}, {"form": "vase"}, {"dbh": 0.1}, {"dbh": 2.0},
                    {"season": "spring"}, {"site": "forest"}):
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

    def test_a_branch_that_coils(self):
        twig = self.plan.branches[-1]
        x, y, z = twig.points[0]
        for turn, wanted in ((1.5 * math.pi, "coils"), (0.5 * math.pi, None)):      # three quarters of a circle, and one
            ring = tuple((x + 0.1 * math.sin(turn * k / 12), y, z + 0.1 - 0.1 * math.cos(turn * k / 12)) for k in range(13))
            self.assertEqual(turn / (2 * math.sin(turn / 2)) > COIL, bool(wanted))
            branches = self._branches(-1, points=ring, radii=(0.003,) * 13)
            self.assertEqual(self._rule(branches=branches, leaves=()), wanted)

    def test_a_branch_below_the_ground(self):
        twig = self.plan.branches[-1]
        self.assertEqual(self._rule(branches=self._branches(-1, points=(*twig.points[:-1], (0.0, 0.0, -0.1)))),
                         "below the ground")

    def test_a_stem_out_of_the_crown(self):
        trunk = self.plan.branches[0]
        slant = tuple((1.5 * z, 0.0, z) for _, _, z in trunk.points)
        self.assertEqual(self._rule(branches=(replace(trunk, points=slant),)), "cuts the crown's envelope")
        narrow = replace(self.plan.frame, crown=replace(self.plan.frame.crown, radius=0.5))
        self.assertEqual(self._rule(frame=narrow), "cuts the crown's envelope")

    def test_a_branch_through_a_stem(self):
        """A limb of one stem, and a branch of a limb, each drawn straight through the other stem, alone on
        their tree. The limb's own stem is no fault."""
        stems = self.plan.branches[:self.plan.variants.stems]
        limb = next(b for b in self.plan.branches if b.order == LIMB and b.parent == 0)
        self.assertIsNone(_crown_problem(replace(self.plan, branches=(*stems, limb))))
        out = replace(limb, points=self._through(limb.points[0], stems[1], len(limb.points)))
        self.assertEqual(self._rule(branches=(*stems, out), leaves=()), "runs through a stem")
        at = len(limb.points) // 2
        for order in (BRANCH, TWIG):
            points = self._through(limb.points[at], stems[1], 6)
            thin = replace(limb, order=order, parent=len(stems), node=at, points=points, radii=(0.004,) * 6)
            self.assertEqual(self._rule(branches=(*stems, limb, thin), leaves=()), "runs through a stem")

    @staticmethod
    def _through(start, stem, count: int) -> tuple:
        """A straight line of `count` points from `start` to a metre past a stem's middle, at its own height."""
        there = min(stem.points, key=lambda p: abs(p[2] - start[2]))
        far = 1.0 + 1.0 / math.dist(start, there)
        return tuple(lerp(start, there, far * k / (count - 1)) for k in range(count))

    def test_a_floating_leaf(self):
        leaf = self.plan.leaves[7]
        x, y, z = leaf.foot
        for bad in (leaf._replace(foot=(x + 0.1, y, z)), leaf._replace(base=(x, y, z + 0.4))):
            self.assertEqual(self._rule(leaves=(*self.plan.leaves[:7], bad, *self.plan.leaves[8:])), "floats")

    def test_a_crown_that_looks_bare(self):
        self.assertEqual(self._rule(leaves=self.plan.leaves[::2]), "unlike a measured one")

    def test_a_tree_unlike_a_measured_one(self):
        for dims in ({"height": 45.0}, {"crown_width": 60.0}, {"crown_base": 1.8}):
            self.assertEqual(self._rule(dims=replace(self.plan.dims, **dims)), "unlike a measured one")


def _loops(edges) -> int:
    """How many separate runs some edges make."""
    root = {}

    def find(i):
        while root.setdefault(i, i) != i:
            i = root[i]
        return i
    for a, b in edges:
        root[find(a)] = find(b)
    return len({find(i) for i in list(root)})


def _broken_wood(run: tuple) -> str | None:
    kind, seed = run
    mesh, colors, normals = planned(seed, "winter", kind).wood()
    whole = {
        "a colour per vertex": len(colors) == len(mesh.verts),
        "colours from 0 to 1": all(0.0 <= c <= 1.0 for rgb in colors for c in rgb),
        "it stands on the ground": min(v[2] for v in mesh.verts) == 0.0,
        "normals of length 1": all(abs(dot(n, n) - 1.0) < 1e-6 for n in normals.values()),
        "branches blended into what carries them": len(normals) > 150,
        "no face without area": min(face_area(mesh, f) for f in mesh.faces) > 1e-9,
        "a UV per corner": all(len(c) == len(f) for c, f in zip(mesh.uvs, mesh.faces)),
        "every vertex on a face": {i for f in mesh.faces for i in f} == set(range(len(mesh.verts)))}
    return next((f"not so: {what}" for what, so in whole.items() if not so), None)


def _foot_step(run: tuple) -> str | None:
    kind, seed, dbh = run
    plan, wood = plan_tree(TreeSpec(kind, seed, dbh=dbh, season="winter")), Wood()
    rings = [ring for ring in _trunk(wood, Tube(plan.branches[0], FULL), plan.frame.root, FULL) if ring.middle[2] < 2.0]
    across = [math.sqrt(sum(math.dist(wood.verts[i], ring.middle) ** 2 for i in ring.ids) / len(ring.ids))
              for ring in rings]
    slopes = [(b - a) / (two.middle[2] - one.middle[2])
              for a, b, one, two in zip(across, across[1:], rings, rings[1:])]
    if len(slopes) <= 15:
        return f"only {len(slopes)} rings"
    # the first few are the flare itself, at the ground
    return next((f"a step at z = {rings[k].middle[2]:.2f}" for k in range(3, len(slopes))
                 if abs(slopes[k] - slopes[k - 1]) >= STEP), None)


def _turned_over(run: tuple) -> str | None:
    kind, seed = run
    mesh, _, normals = planned(seed, "winter", kind).wood()
    over = 0
    for face in mesh.faces:
        out = [normals[i] for i in face if i in normals]
        for k in range(len(face) if out else 0):
            way = face_normal(mesh, (face[k - 1], face[k], face[(k + 1) % len(face)]))
            over += sum(dot(way, normal) for normal in out) < 0.0
    return f"{over} turned over" if over else None


class MeshTests(unittest.TestCase):
    """What builds many meshes is checked over processes, as the sweep is."""

    def _all_pass(self, check, runs: list) -> None:
        self.assertEqual(sweep_problems(check, runs, chunk=1), [])

    def test_the_wood_is_whole(self):
        self._all_pass(_broken_wood, [(PLANE, seed) for seed in SEEDS] + [(kind, 1) for kind in KINDS if kind != PLANE])

    def test_furrows_run_along_the_branch(self):
        """On a level limb and on the trunk, the colour changes far less along the wood than round it."""
        up = Branch(STEM, -1, 0, tuple((0.0, 0.0, 0.5 * k) for k in range(13)), (0.2,) * 13, (0,))
        for tilt in (0.0, 0.7):
            out = tuple((0.5 * k * math.cos(tilt), 0.0, 3.0 + 0.5 * k * math.sin(tilt)) for k in range(8))
            limb = Branch(LIMB, 0, 6, out, (0.12,) * 8, (0, 6))
            mesh, thick, grain, _ = wood_mesh((up, limb), planned(1, "winter").frame.root)
            for name, species in KINDS.items():
                if species.flaking:
                    continue
                colors = bark_colors(mesh.verts, thick, grain, species, 0.5, 7)
                for radius in (0.2, 0.12):
                    along, around = [], []
                    for a, b, c, d in (f for f in mesh.faces if len(f) == 4 and all(thick[i] == radius for i in f)):
                        if min(mesh.verts[a][2], mesh.verts[d][2]) > 1.3:       # over the foot's own colour
                            around.append(math.dist(colors[a], colors[b]) / math.dist(mesh.verts[a], mesh.verts[b]))
                            along.append(math.dist(colors[a], colors[d]) / math.dist(mesh.verts[a], mesh.verts[d]))
                    self.assertGreater(len(along), 100)
                    self.assertLess(sum(along), 0.5 * sum(around), (name, radius, tilt))

    def test_the_foot_has_no_step(self):
        """From ring to ring up the trunk's foot, its slope changes little: thin trunk or thick."""
        self._all_pass(_foot_step, [(kind, seed, dbh) for kind in KINDS for dbh in KINDS[kind].dbh for seed in SEEDS]
                       + [(PLANE, seed, 0.6) for seed in SEEDS])

    def test_no_blend_turns_a_face_over(self):
        """Every triangle at a corner of a face on a blend looks out, as the surface there does."""
        self._all_pass(_turned_over, [(PLANE, 0), (PLANE, 40)] + [(kind, 3) for kind in KINDS if kind != PLANE])

    def test_every_level_is_free_of_slits(self):
        """The only open edges are the ring each branch starts with, which is inside what carries it."""
        plan = planned(0, "winter")
        for share in (1.0, 0.75, 0.4, 0.15):
            edges = Counter()
            for face in plan.wood(Detail(share))[0].faces:
                edges.update(frozenset(pair) for pair in zip(face, (*face[1:], face[0])))
            self.assertLessEqual(max(edges.values()), 2)
            ends = Counter(i for edge, count in edges.items() if count == 1 for i in edge)
            self.assertEqual(set(ends.values()), {2}, share)
            self.assertEqual(_loops(edge for edge, count in edges.items() if count == 1), len(plan.branches), share)

    def test_a_coarser_mesh_is_the_same_tree(self):
        plan = planned(2, "winter")
        fine, coarse = plan.wood()[0], plan.wood(Detail(0.5))[0]
        self.assertLess(triangles(coarse), 0.75 * triangles(fine))
        for k in range(3):
            for end in (min, max):
                self.assertAlmostEqual(end(v[k] for v in fine.verts), end(v[k] for v in coarse.verts), delta=0.05)

    def test_leaves_hang_on_their_twigs_and_face_up(self):
        for kind, species in KINDS.items():
            plan, shape = planned(0, kind=kind), SHAPES[species.leaf]
            some = plan.leaves[:200]
            mesh = leaf_mesh(some, shape)
            self.assertEqual((len(mesh.verts), len(mesh.faces)), (200 * shape.corners, 200 * len(shape.faces)))
            blades = sum(face_area(mesh, face) for k, face in enumerate(mesh.faces)
                         if k % len(shape.faces) or not shape.stalk)
            self.assertAlmostEqual(blades, shape.area * sum(leaf.width ** 2 for leaf in some), places=6)
            for k, leaf in enumerate(some):
                self.assertLess(math.dist(mesh.verts[shape.corners * k], leaf.foot), 0.009)
            up = sum(leaf.face[2] > 0.3 for leaf in plan.leaves) / len(plan.leaves)
            self.assertGreater(up, 0.95, kind)
            self.assertGreater(sum(plan.branches[leaf.branch].order == TWIG for leaf in plan.leaves),
                               len(plan.leaves) / 2)

    def test_an_autumn_crown_is_uneven_and_of_its_species_colours(self):
        """Neighbours differ less than the two ends of the crown may, and red over green tells the season."""
        for kind, species in KINDS.items():
            plan = planned(1, "autumn", kind)
            green = leaf_colors(plan.leaves, plan.colors.green)
            now = turned_colors(plan.leaves, plan.colors.green, plan.colors.autumn, 0.6, 5)
            self.assertIn(plan.colors.autumn, species.autumn)
            self.assertTrue(all(0.0 <= c <= 1.0 for rgb in now for c in rgb), kind)
            ratio = [sorted(r / g for r, g, _ in colors) for colors in (green, now)]
            self.assertGreater(ratio[1][len(now) // 2], 1.3 * ratio[0][-1], kind)
            self.assertGreater(ratio[1][-1 - len(now) // 20], 1.2 * ratio[1][len(now) // 20], kind)

    def test_leaves_come_down_whole_patches_first(self):
        leaves = planned(1).leaves
        self.assertEqual(thinned(leaves, 0.0, 3), leaves)
        left = thinned(leaves, 0.4, 3)
        self.assertEqual(len(left), len(leaves) - round(0.4 * len(leaves)))
        kept = set(left)
        self.assertEqual([leaf for leaf in leaves if leaf in kept], list(left))

    def test_a_leaf_is_whole_and_faces_one_way(self):
        """Every shape: no face without area, every one seen from above, and UVs from 0 to 1."""
        for name, shape in SHAPES.items():
            leaf = Leaf(0, (0.0, -0.5, 0.0), (0.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), 1.0, 0.0)
            mesh = leaf_mesh((leaf,), shape)
            for face in mesh.faces:
                self.assertGreater(face_area(mesh, face), 1e-3, name)
                self.assertGreater(face_normal(mesh, face)[2], 0.0, name)
            self.assertTrue(all(0.0 <= c <= 1.0 for uvs in mesh.uvs for uv in uvs for c in uv), name)


if __name__ == "__main__":
    unittest.main()
