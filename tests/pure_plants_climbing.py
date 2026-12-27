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

from core.mesh import Vec3
from core.streams import streams
from core.vegetation.branches import BRANCH, STEM
from core.vegetation.rules import through_problem
from core.vegetation.seasons import SEASONS
from families.buildings.plan import plan_building
from families.buildings.plan import plan_to_dict as building_sidecar
from families.buildings.spec import BuildingSpec
from families.plants.climbing import stems
from families.plants.climbing.kinds import CLIMBERS, FORMS
from families.plants.climbing.leaves import extent
from families.plants.climbing.wall import MOST_OPENINGS, OVERHANG, Wall, wall_of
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
                     for wall in ((1.0, 2.0), (8.0, 2.0)) for count in (0, 1, MOST_OPENINGS) for cover in (0.05, 0.95) for s in range(3)])

    def test_every_seed_on_the_largest_walls_keeps_the_rules(self):
        self._sweep([{"kind": kind, "seed": s, "wall": wall, "openings": grid_of(*wall, count), "cover": cover} for kind in CLIMBERS
                     for wall in ((1.0, 15.0), (8.0, 15.0)) for count, cover, s in ((0, 0.05, 1), (1, 0.95, 2), (MOST_OPENINGS, 0.95, 3))])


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
                    {"wall": (3.0, 3.0), "openings": ((-1.5, 0.0, 1.5, 1.0),)}, {"wall": (8.0, 9.0), "openings": ((0.0, 1.0, 1.0, 2.0),) * 21},
                    {"kind": "boxwood", "wall": (3.0, 3.0)}, {"kind": "hydrangea", "cover": 0.5}, {"width": 2.0}, {"flower": "red"},
                    {"kind": "bougainvillea", "flower": "blue"}, {"form": "ball"}):
            with self.assertRaises(ValueError, msg=bad):
                PlantSpec(**{"kind": "ivy", **bad})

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

    def test_a_brownstones_front_keeps_its_openings_free(self):
        """Every species, made from the building's sidecar: nothing over the glass, the doors or the stoop, trim included."""
        house = json.loads(json.dumps(building_sidecar(plan_building(BuildingSpec("brownstone", 6.5, 12.0, 3, 5)))))
        wall = wall_of(house, height=11.4)
        openings = [(o["u0"], o["z0"], o["u1"], o["z1"]) for o in house["openings"] if o["face"] == "front"]
        self.assertGreater(len(openings), 8)
        for kind in CLIMBERS:
            growth = planned(kind, 1, wall=(wall.width, wall.height), openings=wall.openings, cover=0.7).growth
            self.assertIsNone(plant_problem(planned(kind, 1, wall=(wall.width, wall.height), openings=wall.openings, cover=0.7)))
            bare = Wall(wall.width + 1.0, wall.height + 1.0, tuple(openings))
            pieces = [(leaf, SHAPES[part.shape]) for part in growth.foliage for leaf in part.pieces]
            pieces += [(leaf, SHAPES["bracts"]) for leaf in growth.climb.bracts]
            for box in (extent(*piece) for piece in pieces):
                self.assertEqual(bare.over((box.x0, box.z0, box.x1, box.z1)), 0.0)

    def test_a_back_wall_is_seen_from_outside(self):
        """Turned to stand on the building's back, the growth's openings are the building's."""
        house = building_sidecar(plan_building(BuildingSpec("brownstone", 6.5, 12.0, 3, 5)))
        for face, side in (("front", 1.0), ("back", -1.0), ("left", -1.0), ("right", 1.0)):
            faked = {**house, "openings": [{"face": face, "u0": 1.0, "u1": 2.0, "z0": 1.0, "z1": 2.0}], "stoop": None}
            (box,) = wall_of(faked, face, trim=(0.0, 0.0, 0.0)).openings
            self.assertEqual(box, (1.0, 1.0, 2.0, 2.0) if side > 0 else (-2.0, 1.0, -1.0, 2.0))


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

    def test_stems_without_leaves(self):
        plan = next(p for p in (planned("ivy", s, **YARD) for s in range(9)) if not p.growth.climb.gaps)
        few = tuple(replace(part, pieces=tuple(leaf for leaf in part.pieces if leaf.foot[0] < 0.0)) for part in plan.growth.foliage)
        self.assertEqual(self._rule(plan, foliage=few), "bare stems")
        self.assertIn(LAYERS, ratios(plan))


if __name__ == "__main__":
    unittest.main()
