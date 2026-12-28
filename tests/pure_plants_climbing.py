"""Tests for the climbers of the plants family, without Blender: walls, stems, leaves, rules and seed sweeps. Run with plain Python:

    make test-pure T=tests/pure_plants_climbing.py
"""
import functools
import json
import math
import unittest
from collections import Counter
from dataclasses import replace
from unittest import mock

from core.mesh import Detail, Vec3
from core.streams import streams
from core.vegetation.branches import BRANCH, STEM
from core.vegetation.rules import through_problem
from core.vegetation.seasons import SEASONS
from families.plants.climbing import stems
from families.plants.climbing.kinds import CLIMBERS, FORMS
from families.plants.climbing.wall import CLEAR, MOST_OPENINGS, OVERHANG, Wall
from families.plants.measured import LAYERS, ratios, spans
from families.plants.plan import Plan, plan_plant, plan_to_dict
from families.plants.recipes.climber import pick_variants
from families.plants.rules import plant_problem
from families.plants.shapes import SHAPES
from families.plants.spec import PlantSpec
from tests.measured import span_problem
from tests.sweep import sweep_problems

HUGE = (10 ** 6, 10 ** 9 + 7, 2 ** 31, 2 ** 63)
SWEPT = 60
# a yard's wall with a window and a door
YARD = {"wall": (5.0, 4.0), "openings": ((-1.8, 0.9, -0.7, 2.4), (0.6, 0.0, 1.7, 2.1))}

# walls that leave little room: a low sill, narrow feet, openings over the edges, and what is grown over
TIGHT = (
    {"wall": (4.0, 3.0), "openings": ((-1.5, 0.3, 1.5, 2.0),)},
    {"wall": (4.0, 3.0), "openings": ((-1.9, 0.6, 1.9, 2.4),)},
    {"wall": (3.0, 3.0), "openings": ((-1.5, 0.0, -0.085, 2.0), (0.085, 0.0, 1.5, 2.0))},
    {"wall": (5.0, 6.0), "openings": ((-2.4, 0.0, -0.1, 2.5), (0.1, 0.0, 2.4, 2.5), (-1.2, 2.9, 1.2, 4.5))},
    {"wall": (4.0, 4.0), "openings": ((-3.0, 0.0, -1.5, 2.2), (1.6, 0.8, 2.6, 2.4), (-0.5, 3.0, 0.5, 5.0))},
    {"wall": (4.0, 5.0), "openings": (), "ledges": ((-2.0, 0.5, 2.0, 0.65, 0.13), (-2.0, 2.8, 2.0, 3.1, 0.3))},
    {"wall": (6.0, 5.0), "openings": ((-2.6, 0.0, -0.3, 2.9), (0.3, 0.0, 2.6, 2.9)),
     "ledges": ((-0.2, 0.0, 0.2, 0.35, 0.15), (-0.18, 0.35, 0.18, 3.3, 0.09), (-3.0, 3.3, 3.0, 3.6, 0.23))},
)


@functools.lru_cache(maxsize=None)
def planned(kind: str, seed: int = 1, **options) -> Plan:
    return plan_plant(PlantSpec(kind, seed, **options))


def grid_of(width: float, height: float, count: int) -> tuple:
    """So many openings in rows over a wall, the lowest on the ground, a tenth of it left between them."""
    if not count:
        return ()
    columns = min(count, max(min(count, 2), round(width / 1.6)))
    rows = math.ceil(count / columns)
    bay, storey = width / columns, height / rows
    return tuple((-width / 2 + (c + 0.2) * bay, r * storey, -width / 2 + (c + 0.8) * bay, (r + 0.7) * storey)
                 for r in range(rows) for c in range(columns))[:count]


def _problem(kwargs: dict) -> str | None:
    """What is wrong with one plan of a sweep, its wood's mesh included."""
    plan = plan_plant(PlantSpec(**kwargs))
    problem = plant_problem(plan)
    if problem:
        return str(problem)
    verts = plan.wood()[0].verts
    if max(y for _, y, _ in verts) > 0.0:
        return f"its wood goes {max(y for _, y, _ in verts):.4f} m into the wall"
    if min(z for *_, z in verts) < 0.0:
        return "its wood goes into the ground"
    return span_problem(spans(plan.spec), ratios(plan))


class SweepTests(unittest.TestCase):
    def _sweep(self, runs: list[dict]) -> None:
        found = sweep_problems(_problem, runs, chunk=2)
        self.assertFalse(found, f"{len(found)} of {len(runs)}: {found[:5]}")

    def test_every_seed_keeps_the_rules(self):
        """In every form and season."""
        self._sweep([{"kind": kind, **run} for kind in CLIMBERS for run in
                     [{"seed": s} for s in (*range(SWEPT), *HUGE)]
                     + [{"seed": 5000 + s, "form": form, "season": season} for form in FORMS for season in SEASONS for s in range(3)]])

    def test_every_seed_on_the_smallest_walls_keeps_the_rules(self):
        self._sweep([{"kind": kind, "seed": s, "wall": wall, "openings": grid_of(*wall, count), "cover": cover} for kind in CLIMBERS
                     for wall in ((1.0, 2.0), (8.0, 2.0)) for count in (0, 1, 20) for cover in (0.05, 0.95) for s in range(3)])

    def test_every_seed_on_the_largest_walls_keeps_the_rules(self):
        self._sweep([{"kind": kind, "seed": s, "wall": wall, "openings": grid_of(*wall, count), "cover": cover} for kind in CLIMBERS
                     for wall in ((1.0, 15.0), (8.0, 15.0)) for count, cover, s in ((0, 0.05, 1), (1, 0.95, 2), (20 if wall[0] < 2.0 else MOST_OPENINGS, 0.95, 3))])


    def test_every_seed_on_a_tight_wall_keeps_the_rules(self):
        self._sweep([{"kind": kind, "seed": s, "cover": cover, **wall} for kind in CLIMBERS for wall in TIGHT
                     for cover in (0.05, 0.3, 0.95) for s in range(3)])


class PlanTests(unittest.TestCase):
    def test_same_spec_same_plan(self):
        for kind in CLIMBERS:
            self.assertEqual(planned(kind), plan_plant(PlantSpec(kind, 1)))

    def test_a_colour_seed_changes_colours_only(self):
        for kind in CLIMBERS:
            others = [plan_plant(PlantSpec(kind, 1, color_seed=seed)) for seed in range(2, 6)]
            self.assertEqual({other.growth == planned(kind).growth for other in others}, {True})
            self.assertGreater(len({other.colors.leaf for other in others}), 1)

    def test_seeds_differ_in_structure(self):
        for kind in CLIMBERS:
            picked = [pick_variants(PlantSpec(kind, seed)) for seed in range(400)]
            self.assertEqual({v.form for v in picked}, set(FORMS))
            self.assertGreater(len(set(picked[:48])), 24, kind)
            for name in vars(picked[0]):
                self.assertGreater(min(Counter(getattr(v, name) for v in picked).values()), 40, (kind, name))

    def test_the_cover_is_the_one_asked_for(self):
        for kind in CLIMBERS:
            for cover in (0.1, 0.5, 0.95):
                climb = planned(kind, 2, cover=cover, **YARD).growth.climb
                self.assertAlmostEqual(len(climb.taken) / climb.within, cover, delta=0.03, msg=kind)

    def test_a_leaning_growth_goes_the_way_it_says(self):
        """From roots near the other side of its wall."""
        for kind in CLIMBERS:
            ways = Counter()
            for seed in range(12):
                growth = planned(kind, seed, form="leaning", cover=0.4, wall=(6.0, 5.0), openings=()).growth
                way = 1.0 if growth.variants.toward == "right" else -1.0
                roots = [b.points[0][0] for b in growth.branches if b.parent < 0]
                self.assertTrue(all(way * x < 0.0 for x in roots), (kind, seed))
                high = [x for x, z in growth.climb.taken if z > 1.0]
                self.assertGreater(way * (sum(high) / len(high) - sum(roots) / len(roots)), 0.1, (kind, seed))
                ways[way] += 1
            self.assertEqual(len(ways), 2)

    def test_a_wall_where_nothing_is_reached_is_refused_and_does_not_crash(self):
        with mock.patch.object(stems, "_scattered", return_value=([], {})):
            for kind in CLIMBERS:
                self.assertEqual(plant_problem(plan_plant(PlantSpec(kind, 1, **YARD))).rule, "nothing grows")

    def test_a_growth_goes_over_a_ledge(self):
        """Stems and leaves are in front of it, and there are some over it."""
        for kind in CLIMBERS:
            growth = planned(kind, 1, form="curtain", cover=0.9, wall=(4.0, 4.0), openings=(), ledges=((-2.0, 1.0, 2.0, 1.2, 0.2),)).growth
            before = [p for b in growth.branches for p in b.points if 1.0 < p[2] < 1.2]
            self.assertGreater(len(before), 10)
            self.assertTrue(all(y < -0.2 for _, y, _ in before))
            self.assertGreater(max(z for _, z in growth.climb.taken), 3.0)

    def test_stems_keep_their_distance(self):
        """No two places a growth takes are nearer than the smoothing of its lines brings them."""
        for kind, species in CLIMBERS.items():
            taken = planned(kind, 2, cover=0.8, **YARD).growth.climb.taken
            near = [min(math.dist(p, q) for q in taken if q != p) for p in taken]
            self.assertGreater(min(near), 0.3 * species.apart, kind)
            self.assertGreater(sorted(near)[len(near) // 10], 0.75 * species.apart, kind)

    def test_two_roots_whose_stems_would_touch_become_one(self):
        """One seed in some thousands has such roots, so they are put side by side here."""
        wall, species, seeded = Wall(6.0, 6.0), CLIMBERS["boston_ivy"], streams("plants", "boston_ivy", 1)
        rest = (species, "curtain", False, "none", 0.9, 1.3, seeded)
        both = stems._from_roots([0.0, 0.03], set(), wall, *rest)[0]
        self.assertEqual(through_problem(both.branches).rule, "runs through a stem")
        with mock.patch.object(stems, "_roots", return_value=[0.0, 0.03]):
            one = stems.grow_vines(wall, *rest)
        self.assertEqual(sum(branch.order == STEM for branch in one.branches), 1)
        self.assertIsNone(through_problem(one.branches))
        self.assertAlmostEqual(len(one.taken) / one.within, 0.9, delta=0.02)

    def test_a_side_stem_goes_round_a_thick_one(self):
        """One of ivy 3797's would run through a trunk; without that step the growth reaches the same share of its wall."""
        self.assertIsNone(plant_problem(planned("ivy", 3797)))
        with mock.patch.object(stems, "BARRED", 0):
            self.assertEqual(plant_problem(plan_plant(PlantSpec("ivy", 3797))).rule, "not what was asked")

    def test_a_growth_thins_with_age(self):
        """More leaf on the wall by the roots than at the edge, and thicker stems."""
        for kind in CLIMBERS:
            growth = planned(kind, 2, form="fan", cover=0.9, wall=(4.0, 6.0), openings=()).growth
            leaves = [leaf.foot for part in growth.foliage for leaf in part.pieces]
            low, high = (sum(a < z <= a + 1.0 for *_, z in leaves) / max(1, sum(a < z <= a + 1.0 for _, z in growth.climb.taken))
                         for a in (1.2, 4.6))
            self.assertGreater(low, 1.1 * high, kind)
            for branch in growth.branches:
                self.assertEqual(tuple(sorted(branch.radii, reverse=True)), branch.radii)

    def test_a_bare_foot_and_gaps_leave_most_of_a_growth_its_leaves(self):
        """798 is a low ivy that had both, and so few leaves that it was refused."""
        plan = planned("ivy", 798)
        self.assertEqual((plan.growth.variants.foot, plan.growth.variants.growth), ("bare", "gaps"))
        taken = plan.growth.climb.taken
        self.assertLess(sum(z < plan.growth.climb.bare for _, z in taken), 0.34 * len(taken))
        self.assertIsNone(plant_problem(plan))

    def test_leaves_face_out_and_hang(self):
        for kind in ("ivy", "boston_ivy"):
            pieces = [leaf for part in planned(kind).growth.foliage for leaf in part.pieces]
            self.assertTrue(all(leaf.face[1] < -0.5 for leaf in pieces))
            self.assertTrue(all(leaf.along[2] < 0.0 for leaf in pieces))

    def test_the_seasons_take_from_the_summers_plant(self):
        for kind, species in CLIMBERS.items():
            summer, autumn, winter = (planned(kind, 3, season=season) for season in SEASONS)
            self.assertEqual({plan.growth.branches for plan in (autumn, winter)}, {summer.growth.branches})
            for one, two in ((summer, autumn), (autumn, winter)):
                self.assertLessEqual(set(two.growth.climb.bracts), set(one.growth.climb.bracts))
            if species.autumn:
                self.assertEqual(winter.growth.foliage, ())
                self.assertIsNotNone(autumn.growth.autumn)
            else:
                self.assertEqual(winter.growth.foliage, summer.growth.foliage)
                self.assertNotEqual(winter.colors.leaf, summer.colors.leaf)
            self.assertEqual(winter.growth.climb.bracts, ())

    def test_a_bad_spec_raises(self):
        for bad in ({"wall": (0.5, 3.0)}, {"wall": (3.0, 16.0)}, {"openings": ((0.0, 0.0, 1.0, 1.0),)}, {"cover": 0.0}, {"cover": 1.0},
                    {"wall": (3.0, 3.0), "openings": ((1.0, 1.0, 0.0, 2.0),)}, {"wall": (3.0, 3.0), "openings": ((0.0, 1.0, 0.01, 2.0),)},
                    {"wall": (3.0, 3.0), "openings": ((-1.5, 0.0, 1.5, 1.0),)}, {"wall": (8.0, 9.0), "openings": ((0.0, 1.0, 1.0, 2.0),) * (MOST_OPENINGS + 1)},
                    {"wall": (4.0, 3.0), "openings": ((5.0, 0.0, 6.0, 2.0),)}, {"wall": (4.0, 3.0), "openings": ((0.0, 3.0, 1.0, 4.0),)},
                    {"wall": (2.0, 3.0), "openings": ((-1.5, 0.3, 1.5, 2.0),)}, {"ledges": ((0.0, 1.0, 1.0, 1.1, 0.1),)},
                    {"wall": (3.0, 3.0), "ledges": ((0.0, 1.0, 1.0, 1.1, 0.5),)}, {"wall": (3.0, 3.0), "ledges": ((2.0, 1.0, 3.0, 1.1, 0.1),)},
                    {"kind": "yew", "ledges": ((0.0, 1.0, 1.0, 1.1, 0.1),)},
                    {"kind": "boxwood", "wall": (3.0, 3.0)}, {"kind": "hydrangea", "cover": 0.5}, {"width": 2.0}, {"flower": "red"},
                    {"kind": "bougainvillea", "flower": "blue"}, {"form": "ball"}):
            with self.assertRaises(ValueError, msg=bad):
                PlantSpec(**{"kind": "ivy", **bad})

    def test_a_wall_without_a_foot_is_refused_with_the_opening_in_the_way(self):
        with self.assertRaisesRegex(ValueError, "the opening -1.5,0.3,1.5,2 leaves no wall"):
            PlantSpec("ivy", wall=(3.0, 3.0), openings=((-1.5, 0.3, 1.5, 2.0),))
        with self.assertRaisesRegex(ValueError, "the opening 5,0,6,2 is not on the wall"):
            PlantSpec("ivy", wall=(4.0, 3.0), openings=((5.0, 0.0, 6.0, 2.0),))

    def test_colours_are_colours(self):
        for kind, species in CLIMBERS.items():
            for season in SEASONS:
                plan = planned(kind, 2, season=season, **YARD)
                parts = [plan.wood()[:2]]
                parts += [plan.leaves()] if plan.growth.foliage else []
                parts += [plan.flowers()] if plan.growth.climb.bracts else []
                self.assertEqual(len(parts), 1 + (not species.autumn or season != "winter") + (bool(species.flowers) and season != "winter"))
                for mesh, colors in parts:
                    self.assertEqual(len(colors), len(mesh.verts))
                    self.assertTrue(all(0.0 <= c <= 1.0 for color in colors for c in color), (kind, season))

    def test_a_coarser_detail_is_lighter(self):
        for kind in CLIMBERS:
            full, half = (len(planned(kind, 2, **YARD).wood(detail)[0].faces) for detail in (Detail(), Detail(0.5)))
            self.assertLess(half, full, kind)

    def test_sidecar(self):
        for kind, species in CLIMBERS.items():
            doc = json.loads(json.dumps(plan_to_dict(planned(kind, 2, **YARD))))
            self.assertEqual((doc["family"], doc["kind"], doc["species"]), ("plants", kind, species.label))
            self.assertEqual((doc["wall"]["width"], doc["wall"]["height"]), YARD["wall"])
            self.assertEqual(tuple(map(tuple, doc["wall"]["openings"])), YARD["openings"])
            self.assertEqual(doc["flower_heads"] > 0, bool(species.flowers))
        self.assertIsNone(plan_to_dict(planned("juniper"))["wall"])

    def test_an_edge_of_the_wall_is_uneven(self):
        """The top of a growth differs from one part of its width to the next."""
        for kind in CLIMBERS:
            taken = planned(kind, 4, form="curtain", cover=0.5, wall=(6.0, 6.0), openings=()).growth.climb.taken
            tops = [max((z for x, z in taken if a <= x < a + 0.75), default=0.0) for a in (-3.0 + 0.75 * k for k in range(8))]
            self.assertGreater(max(tops) - min(tops), 0.5, kind)


class WallTests(unittest.TestCase):
    def test_a_stem_does_not_cut_a_corner(self):
        wall = Wall(4.0, 4.0, ((-1.0, 1.0, 1.0, 2.0),))
        self.assertFalse(wall.passes((-1.2, 1.5), (1.2, 1.6)))
        self.assertFalse(wall.passes((-1.2, 1.9), (-0.8, 2.2)))
        self.assertTrue(wall.passes((-1.2, 1.5), (-1.2, 3.0)))
        self.assertTrue(wall.passes((-1.2, 2.2), (1.2, 2.2)))

    def test_what_hangs_over_an_edge_is_measured(self):
        wall = Wall(4.0, 4.0, ((-1.0, 1.0, 1.0, 2.0),))
        self.assertEqual(wall.over((1.1, 1.0, 1.3, 1.2)), 0.0)
        self.assertAlmostEqual(wall.over((0.9, 1.0, 1.3, 1.2)), 0.1)
        self.assertAlmostEqual(wall.over((1.9, 3.0, 2.3, 3.2)), 0.3)

    def test_a_root_needs_wall_at_the_ground(self):
        self.assertEqual(len(Wall(4.0, 3.0, ((-0.5, 0.0, 0.5, 2.0),)).feet()), 2)
        self.assertEqual(len(Wall(4.0, 3.0, ((-0.5, 1.0, 0.5, 2.0),)).feet()), 1)
        self.assertIsNotNone(Wall(4.0, 3.0, ((-2.0, 0.0, 2.0, 2.0),)).problem())

    def test_a_foot_has_a_way_up(self):
        """None under a sill too low to pass, nor between two doors with a window right over them; and none off the wall."""
        low = Wall(4.0, 3.0, ((-1.5, 0.3, 1.5, 2.0),)).feet()
        self.assertEqual([(round(a, 2), round(b, 2)) for a, b in low], [(-1.95, -1.55), (1.55, 1.95)])
        self.assertEqual(len(Wall(4.0, 3.0, ((-1.5, 0.7, 1.5, 2.0),)).feet()), 1)
        doors = ((-1.5, 0.0, -0.085, 2.0), (0.085, 0.0, 1.5, 2.0))
        self.assertEqual(len(Wall(3.0, 3.0, doors).feet()), 1)
        self.assertRegex(Wall(3.0, 3.0, (*doors, (-1.0, 0.7, 1.0, 2.2))).problem(), "no wall at the ground")
        self.assertEqual(Wall(4.0, 3.0, ((1.9, 0.0, 6.0, 2.0),)).feet(), ((-1.95, 1.9 - CLEAR),))

    def test_a_root_is_on_a_pier_or_beside_it(self):
        feet = Wall(4.0, 3.0, (), ((-0.2, 0.0, 0.2, 2.9, 0.1),)).feet()
        self.assertEqual([(round(a, 2), round(b, 2)) for a, b in feet], [(-1.95, -0.25), (-0.15, 0.15), (0.25, 1.95)])

    def test_a_stem_in_a_ledge_is_found(self):
        wall = Wall(4.0, 4.0, (), ((-2.0, 1.0, 2.0, 1.1, 0.1),))
        self.assertAlmostEqual(wall.sunk((0.0, -0.02, 0.5), (0.0, -0.02, 1.5), 0.01, 0.01), 0.09)
        self.assertLess(wall.sunk((0.0, -0.12, 0.5), (0.0, -0.12, 1.5), 0.01, 0.01), 0.0)
        self.assertLess(wall.sunk((0.0, -0.02, 0.5), (0.0, -0.02, 0.9), 0.01, 0.01), 0.0)
        self.assertEqual((wall.under((0.0, 0.9, 0.1, 1.05)), wall.under((0.0, 0.8, 0.1, 0.9))), (0.1, 0.0))


class RuleTests(unittest.TestCase):
    """Each rule flags the fault it is for, made by hand in a good plan."""

    def _rule(self, plan: Plan, **changes) -> str | None:
        problem = plant_problem(replace(plan, growth=replace(plan.growth, **changes)))
        return problem and problem.rule

    def _leaf(self, plan: Plan, change) -> str | None:
        part, *rest = plan.growth.foliage
        middle = next(k for k, leaf in enumerate(part.pieces) if leaf.base[2] > 1.0 and leaf.base[1] < -0.07)
        pieces = (*part.pieces[:middle], change(part.pieces[middle]), *part.pieces[middle + 1:])
        return self._rule(plan, foliage=(replace(part, pieces=pieces), *rest))

    def test_a_good_plan_passes(self):
        for kind in CLIMBERS:
            self.assertIsNone(plant_problem(planned(kind, 2, **YARD)))

    def test_a_leaf_out_of_place(self):
        for kind in CLIMBERS:
            plan = planned(kind, 2, **YARD)
            self.assertEqual(self._leaf(plan, lambda leaf: leaf._replace(base=(leaf.base[0], leaf.base[1], leaf.base[2] + 1.0))), "floats")
            self.assertEqual(self._leaf(plan, lambda leaf: leaf._replace(base=leaf.foot, along=(0.0, 1.0, 0.0), face=(0.0, 0.0, 1.0))), "goes into the wall")
            long = 1.2 * CLIMBERS[kind].depth / SHAPES[plan.growth.foliage[0].shape].reach
            self.assertEqual(self._leaf(plan, lambda leaf: leaf._replace(along=(0.0, -1.0, 0.0), face=(0.0, 0.0, 1.0), width=long)),
                             "stands off the wall")

    def test_a_leaf_over_an_opening(self):
        """The same growth, held to a wall with one more window where its leaves are."""
        plan = planned("ivy", 2, **YARD)
        x, _, z = plan.growth.foliage[0].pieces[40].base
        climb = plan.growth.climb
        wall = replace(climb.wall, openings=(*climb.wall.openings, (x - 0.3, z - 0.3, x + 0.3, z + 0.3)))
        self.assertEqual(self._rule(plan, climb=replace(climb, wall=wall)), "over an opening")
        small = replace(climb.wall, width=climb.wall.width - 4 * OVERHANG)
        self.assertEqual(self._rule(planned("ivy", 2, form="curtain", cover=0.95, **YARD), climb=replace(climb, wall=small)), "over an opening")

    def test_a_stem_out_of_place(self):
        plan = planned("boston_ivy", 2, season="winter", **YARD)
        for index, stem in enumerate(plan.growth.branches):
            if stem.order == BRANCH and not any(b.parent == index for b in plan.growth.branches):
                break

        def with_end(p: Vec3) -> str | None:
            moved = replace(stem, points=(*stem.points[:-1], p))
            return self._rule(plan, branches=(*plan.growth.branches[:index], moved, *plan.growth.branches[index + 1:]))
        x, y, z = stem.points[-1]
        self.assertIsNone(with_end((x, y, z)))
        self.assertEqual(with_end((x, 0.0, z)), "goes into the wall")
        self.assertEqual(with_end((x, -0.5, z)), "stands off the wall")
        loose = replace(stem, points=tuple((a, b - 0.02, c) for a, b, c in stem.points))
        self.assertEqual(self._rule(plan, branches=(*plan.growth.branches[:index], loose, *plan.growth.branches[index + 1:])), "floats")
        self.assertEqual(plan.growth.branches[0].order, STEM)

    def test_a_cover_that_is_not_the_one_asked(self):
        plan = planned("ivy", 2, cover=0.5, **YARD)
        self.assertEqual(self._rule(plan, climb=replace(plan.growth.climb, cover=0.7)), "not what was asked")
        self.assertEqual(self._rule(plan, climb=replace(plan.growth.climb, within=0, taken=())), "nothing grows")

        least = planned("ivy", 2, cover=0.05, **YARD)
        climb = least.growth.climb
        self.assertIsNone(plant_problem(least))
        self.assertEqual(self._rule(least, climb=replace(climb, taken=climb.taken * 2)), "not what was asked")

    def test_a_foot_that_flares_into_the_wall(self):
        plan = planned("ivy", 2, **YARD)
        stem = plan.growth.branches[0]
        r = stem.radii[0]
        near = replace(stem, points=((stem.points[0][0], -1.1 * r, 0.0), *stem.points[1:]))
        self.assertEqual(self._rule(plan, branches=(near, *plan.growth.branches[1:])), "goes into the wall")

    def test_a_bract_off_its_shoot(self):
        plan = planned("bougainvillea", 2, **YARD)
        one, *rest = plan.growth.climb.bracts
        for moved in (one._replace(base=(one.base[0], one.base[1], one.base[2] + 0.2)),
                      one._replace(foot=(one.foot[0], one.foot[1], one.foot[2] + 0.2), base=(one.base[0], one.base[1], one.base[2] + 0.2))):
            self.assertEqual(self._rule(plan, climb=replace(plan.growth.climb, bracts=(moved, *rest))), "floats")

    def test_a_ledge_through_a_growth(self):
        """The same growth, held to a wall with a course across it."""
        for kind in CLIMBERS:
            plan = planned(kind, 2, **YARD)
            wall = replace(plan.growth.climb.wall, ledges=((-2.5, 0.5, 2.5, 0.7, 0.15),))
            self.assertEqual(self._rule(plan, climb=replace(plan.growth.climb, wall=wall)), "goes into the wall")

    def test_stems_without_leaves(self):
        plan = next(p for p in (planned("ivy", s, **YARD) for s in range(9)) if not p.growth.climb.gaps)
        few = tuple(replace(part, pieces=tuple(leaf for leaf in part.pieces if leaf.foot[0] < 0.0)) for part in plan.growth.foliage)
        self.assertEqual(self._rule(plan, foliage=few), "bare stems")
        self.assertIn(LAYERS, ratios(plan))


if __name__ == "__main__":
    unittest.main()
