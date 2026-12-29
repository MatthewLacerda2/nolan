"""Tests for the potted plants and the cut flowers of the plants family, without Blender. Run with plain Python:

    make test-pure T=tests/pure_plants_potted.py

`FitTests` stands them in the planters and vases of families/vessels and measures them against the walls as those are made; the
plants family itself knows no more of a pot than its sidecar's `opening`.
"""
import functools
import json
import math
import unittest
from collections import Counter
from dataclasses import replace
from unittest import mock

from core.levels import detail_at
from core.mesh import Vec3, dot, face_area, face_normal
from core.rules import depth_inside
from core.vegetation.seasons import SEASONS
from families.plants import recipes
from families.plants.growth import Potted
from families.plants.measured import ratios, spans
from families.plants.plan import Plan, measure, plan_plant, plan_to_dict
from families.plants.potted.broad import OUTLINES, Broad, Sheets, broad
from families.plants.potted.kinds import POTTED
from families.plants.potted.opening import KEEP, SHAPES, Opening, soil_mesh
from families.plants.rules import plant_problem, size_ranges
from families.plants.spec import PlantSpec, spec_for
from families.vessels.footprint import coarser_shell
from families.vessels.pot import PotPlan, plan_pot, pot_to_dict
from families.vessels.spec import VesselSpec
from tests.measured import span_problem
from tests.sweep import sweep_problems

HUGE = (10 ** 9 + 7, 2 ** 63)
SEEDS = {"olive": 14, "echeveria": 24}      # of each species, by itself; those two take longest
# small nests whose longest leaf was shorter than a real one's; leaning monsteras that left a place in a row empty, or went through a
# post; olives whose twigs went through the next tree
EDGES = [{"kind": "snake_plant", "seed": seed} for seed in (63, 70, 96)]
EDGES += [{"kind": "monstera", "form": "spreading", "opening": 0.28, "opening_shape": "long", "opening_depth": 0.16, "seed": seed} for seed in (10, 1130, 1155)]
EDGES += [{"kind": "olive", "form": "twin", "opening": 1.2, "opening_shape": "long", "opening_depth": 0.2, "seed": seed} for seed in (2, 9)]
FIT = 44                # pots tried for each species
MORE = (1000, 2000)     # and seeds of other plants tried in each pot, past its own
# planters that reach furthest past their opening (necked jars, globe bowls) or close in furthest over the soil, of 40,000 seeds
WIDEST = (4131, 21968, 17527, 7313, 33397, 39183, 24766, 31138, 6358, 14192, 5021, 18301, 327)
IN_WALL = 0.0006        # what is this deep in a pot's wall is through it, m: rounds are made of chords


@functools.lru_cache(maxsize=None)
def planned(kind: str, seed: int = 1, **options) -> Plan:
    return plan_plant(PlantSpec(kind, seed, **options))


def _problem(run: dict) -> str | None:
    plan = plan_plant(PlantSpec(**run))
    problem = plant_problem(plan)
    if problem:
        return str(problem)
    for name, (mesh, colors) in plan.parts.items():
        if min(face_area(mesh, face) for face in mesh.faces) < 1e-10:
            return f"{name}: a face without area"
        if not all(0.0 <= c <= 1.0 for rgb in colors for c in rgb):
            return f"{name}: a colour that is none"
        if len(mesh.uvs) != len(mesh.faces) or not len(mesh.verts) % len(colors) == 0:
            return f"{name}: UVs or colours are missing"
        if name != "soil" and max(max(abs(p[0]), abs(p[1])) for p in mesh.verts) > size_ranges(plan)[0][1]:
            return f"{name}: wider than it is told"
    return span_problem(spans(plan.spec), ratios(plan))


def _forced(kind: str) -> list[dict]:
    """Every form in every shape of opening, at the least and the greatest that the species takes; long ones with two plants and with as
    many as can be. Of a species that takes a mouth, each of them again in the narrowest it grows in (a small round one six times), and
    in one on the way from that to the opening's own."""
    species, vase = POTTED[kind], kind == "cut_flowers"
    lo, hi = species.takes
    runs = [{"form": form, "seed": 300 + k, "opening": size, "opening_shape": shape}
            for k, form in enumerate(species.forms) for size in (lo, math.sqrt(lo * hi), hi) for shape in SHAPES if shape != "long"]
    if vase:
        return runs + [{"form": form, "seed": 7, "opening": size, "depth": depth, "neck": neck * size, "neck_height": high * depth}
                       for form in species.forms for size, depth in ((0.02, 0.1), (0.15, 0.35)) for neck, high in ((0.62, 0.9), (0.3, 0.4))]
    runs += [{"form": form, "seed": 400 + k, "opening": wide, "opening_shape": "long", "opening_depth": deep, "opening_height": 0.12}
             for k, form in enumerate(species.forms) for wide, deep in ((2 * lo, lo), (1.3, lo), (1.3, hi))]

    def closed(run: dict, share: float) -> dict:
        """The same with a mouth: the narrowest at 0, the opening's own at 1."""
        across = run.get("opening_depth", run["opening"])
        least = species.narrowest(across)
        return {**run, "opening_mouth": least + (across - least) * share}
    small = [{"form": form, "seed": seed, "opening": lo} for form in species.forms for seed in range(500, 506)]
    return runs + [closed(run, 0.0) for run in (*small, *runs)] + [closed(run, (k % 3 + 1) / 3) for k, run in enumerate(runs)]


# ---------- how a pot is made ----------------------------------------------

class Wall:
    """What a pot is made of at a level of detail, to ask how deep a point is in it."""

    def __init__(self, pot: PotPlan, level: int = 0) -> None:
        self.pot = pot
        wood = pot.joinery.thick + pot.joinery.proud if pot.joinery else 0.0
        profile, self.chords = pot.section.profile, None
        if level:
            mesh, profile = coarser_shell(profile, pot.footprint, pot.zones, detail_at(level, size_of(pot)), pot.section.wall_thickness, pot.waves)
            if pot.footprint.shape == "round":      # how many sides it then has, the first corner at the back
                self.chords = (len(mesh.verts) - 2) // (len(profile.outline) - 2)
        self.outline = [(q.r + wood * (k <= profile.top and q.r > 0.0), q.z) for k, q in enumerate(profile.outline)]
        self.sides = {"hexagon": 6, "octagon": 8}.get(pot.footprint.shape)
        self.near: dict[int, list[float]] = {}          # a 5 mm of height -> the least and the greatest radius of the outline near it
        for a, b in zip(self.outline, self.outline[1:]):
            for k in range(math.floor(min(a[1], b[1]) / 0.005) - 1, math.floor(max(a[1], b[1]) / 0.005) + 2):
                self.near.setdefault(k, []).extend((a[0], b[0]))
        self.near = {k: [min(rs) - 0.001, max(rs) + 0.001] for k, rs in self.near.items()}

    def deep(self, p: Vec3) -> float:
        """How deep a point is in it, m; negative or 0 out of it."""
        pot = self.pot
        x, y, z = abs(p[0]), abs(p[1]), p[2] - pot.rest_height - pot.lift
        if pot.footprint.shape == "round":
            r = math.hypot(x, y)
            if self.chords:         # a flat side lies further in than its corners
                step = 2 * math.pi / self.chords
                r *= math.cos((math.atan2(p[1], p[0]) - math.pi / 2) % step - step / 2) / math.cos(step / 2)
        elif self.sides:
            r = max(p[0] * math.cos(a) + p[1] * math.sin(a) for a in (math.pi / 2 + 2 * math.pi * k / self.sides for k in range(self.sides)))
        else:
            r = max(x - pot.section.longer, y)
        least, most = self.near.get(math.floor(z / 0.005), (1.0, 0.0))
        deep = depth_inside((r, z), self.outline) if least < r < most else -0.001
        if pot.variants.posts:          # at a tub's corners, up to their finials
            deep = max(deep, min(x - pot.opening.width / 2 + 0.028, pot.dims.width / 2 - x, y - pot.opening.depth / 2 + 0.028, pot.dims.depth / 2 - y,
                                   pot.dims.height - p[2]))
        if pot.handle:
            thick, wide = pot.handle.section[0] / 2, pot.handle.section[1] / 2
            near = min(math.dist((p[0], p[2] - pot.rest_height), at) for at in pot.handle.path)
            deep = max(deep, min(thick - near, wide - y))
        return deep


def size_of(pot: PotPlan) -> float:
    """What `PotPlan.parts` takes the pot's own detail from, m."""
    return max(pot.dims.height - pot.rest_height, pot.dims.max_width + 2 * pot.section.longer)


def _fit_problem(run: tuple) -> str | None:
    """What of a plant goes through the wall of a pot it is sized to by the sidecar alone. A pot it does not grow in, by its opening or by its mouth, is no problem.
    `run` is the species, the pot's seed, the plant's, and the plant's form if not its seed's."""
    kind, stood, seed, form = run
    pot = plan_pot(VesselSpec("vase" if kind == "cut_flowers" else "planter", stood))
    told = pot_to_dict(pot)["opening"]
    try:
        spec = spec_for(kind, seed, told, form=form)
    except ValueError:
        species, across = POTTED[kind], told["depth"]
        grows = species.takes[0] <= across <= species.takes[1] and told.get("mouth", across) >= species.narrowest(across)
        return f"refuses an opening of {told}" if grows else None
    plan = plan_plant(spec)
    problem = plant_problem(plan)
    if problem:
        return str(problem)
    return through_problem(plan, Wall(pot))


def through_problem(plan: Plan, wall: Wall, level: int = 0) -> str | None:
    """What of a plant at a level, but its soil, goes through the wall of the pot it stands in, or the ground."""
    pot = wall.pot
    up, top, soil = pot.opening.height, pot.dims.height, not plan.growth.potted.opening.vase
    meshes = {role: mesh for role, (mesh, _) in plan.parts_at(level).items() if role != "soil"}
    if plan.growth.branches:
        meshes["stems"] = plan.wood(level)[0]
    for role, mesh in meshes.items():
        edges = {(min(i, j), max(i, j)) for face in mesh.faces for i, j in zip(face, (*face[1:], face[0]))}
        for a, b in ((mesh.verts[i], mesh.verts[j]) for i, j in sorted(edges)):
            if min(a[2], b[2]) + up > top:
                continue
            steps = math.ceil(math.dist(a, b) / 0.004)
            for k in range(steps):
                p = tuple(s + (t - s) * k / steps for s, t in zip(a, b))
                if soil and p[2] < 0.0 and plan.growth.potted.opening.out(p) < 0.0:
                    continue        # rooted
                p = (p[0], p[1], p[2] + up)
                if p[2] < 0.0:
                    return f"{role} through the ground at {p}"
                if wall.deep(p) > IN_WALL:
                    return f"{role} {wall.deep(p):.4f} m into the wall at {tuple(round(c, 3) for c in p)}, {pot.variants}"
    return None


class SweepTests(unittest.TestCase):
    def _sweep(self, runs: list[dict]) -> None:
        found = sweep_problems(_problem, runs, chunk=2)
        self.assertFalse(found, f"{len(found)} of {len(runs)}: {found[:5]}")

    def test_every_seed_of_a_potted_plant_keeps_the_rules(self):
        self._sweep(EDGES + [{"kind": kind, "seed": s} for kind in POTTED for s in (*range(SEEDS.get(kind, 60)), *HUGE)])

    def test_every_seed_at_the_ends_of_its_openings_1_of_3(self):
        self._sweep(self._parted(0))

    def test_every_seed_at_the_ends_of_its_openings_2_of_3(self):
        self._sweep(self._parted(1))

    def test_every_seed_at_the_ends_of_its_openings_3_of_3(self):
        self._sweep(self._parted(2))

    @staticmethod
    def _parted(part: int) -> list[dict]:
        """A third of what is forced: all of it takes over a minute."""
        return [{"kind": kind, **run} for kind in POTTED for run in _forced(kind)][part::3]


class FitTests(unittest.TestCase):
    def test_every_plant_fits_the_planters_and_the_vases(self):
        """By the pots' sidecars, over their seeds: nothing goes through a wall, a post, a handle or the ground."""
        self._fits([(kind, s, s, None) for kind in POTTED for s in range(FIT * (3 if kind == "cut_flowers" else 1))])

    def test_other_plants_of_the_heavy_species_fit_the_same_pots(self):
        self._fits([(kind, s, s + more, None) for kind in SEEDS for s in range(FIT) for more in MORE])

    def test_other_plants_of_the_light_species_fit_the_same_pots(self):
        self._fits([(kind, s, s + more, None) for kind in POTTED if kind not in SEEDS for s in range(FIT) for more in MORE])

    def test_every_form_fits_the_pots_with_the_widest_bellies_and_the_narrowest_mouths(self):
        self._fits([(kind, pot, pot, form) for kind, form in self._forms() for pot in WIDEST])

    def test_other_plants_of_every_form_of_the_heavy_species_fit_the_widest_pots(self):
        self._fits([(kind, pot, k + more, form) for kind, form in self._forms() if kind in SEEDS for k, pot in enumerate(WIDEST) for more in MORE])

    def test_other_plants_of_every_form_of_the_light_species_fit_the_widest_pots(self):
        self._fits([(kind, pot, k + more, form) for kind, form in self._forms() if kind not in SEEDS for k, pot in enumerate(WIDEST) for more in MORE])

    @staticmethod
    def _forms() -> list[tuple[str, str]]:
        return [(kind, form) for kind, species in POTTED.items() if kind != "cut_flowers" for form in species.forms]

    def _fits(self, runs: list[tuple]) -> None:
        found = sweep_problems(_fit_problem, runs, chunk=2)
        self.assertFalse(found, f"{len(found)} of {len(runs)}: {found[:5]}")

    def test_the_band_holds_the_widest_pots(self):
        """What a plant takes the wall for is as wide as it, outside, and over the soil as far in; without the mouth told, a rim's bead."""
        for seed in (*WIDEST, *range(400)):
            pot = plan_pot(VesselSpec("planter", seed))
            told, up = pot_to_dict(pot)["opening"], pot.opening.height - pot.rest_height - pot.lift
            opening = Opening(told["shape"], told["width"], told["depth"], mouth=told["mouth"])
            bead = replace(opening, mouth=None) if pot.variants.form != "jar" and pot.variants.wall != "globe" else opening
            half = told["depth"] / 2
            outline = Wall(pot).outline
            self.assertLess(max(r for r, _ in outline) - half, opening.wall, seed)
            self._posts_are_in_the_band(pot, opening)
            for a, b in zip(outline, outline[1:]):
                for t in (0.0, 0.25, 0.5, 0.75):
                    r, z = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t - up
                    if z > 0.0:
                        self.assertLess(half - r, min(opening.inset(z), bead.inset(z)) + KEEP, (seed, z))

    def _posts_are_in_the_band(self, pot: PotPlan, opening: Opening) -> None:
        if pot.variants.posts:
            half, over, j = opening.depth / 2, pot.dims.height - pot.opening.height, pot.joinery
            self.assertLessEqual(over, opening.top, pot.spec)
            for out in (pot.section.wall_radius + j.thick + j.proud - j.post, pot.dims.depth / 2 - 0.001):
                self.assertTrue(opening.in_post((out + (opening.width - opening.depth) / 2, out, 0.5 * over)), pot.spec)

    def test_the_wall_is_found(self):
        """A point in the wall of each shape of pot, and one beside it on either side."""
        for form in ("classic", "cylinder", "tub", "trough"):
            for seed in range(6):
                pot = plan_pot(VesselSpec("planter", seed, form=form))
                wall = Wall(pot)
                half, up = pot.opening.depth / 2, pot.opening.height
                self.assertGreater(wall.deep((0.0, -half - 0.4 * pot.dims.wall, up)), 0.0, (form, seed))
                self.assertLess(wall.deep((0.0, -half + 0.004, up)), 0.0, (form, seed))
                self.assertLess(wall.deep((0.0, -half - 0.2, up)), 0.0, (form, seed))

    def test_a_spec_takes_a_vases_heights_from_its_floor(self):
        spec = spec_for("cut_flowers", 1, {"shape": "round", "width": 0.08, "depth": 0.08, "height": 0.25, "floor": 0.02, "neck": 0.05, "neck_height": 0.2})
        self.assertAlmostEqual(spec.depth, 0.23)
        self.assertAlmostEqual(spec.neck_height, 0.18)

    def test_a_sidecar_without_a_mouth_is_a_spec_without_one(self):
        told = {"shape": "round", "width": 0.3, "depth": 0.3, "height": 0.3}
        self.assertEqual(spec_for("monstera", 1, told), PlantSpec("monstera", 1, opening=0.3, opening_shape="round", opening_depth=0.3, opening_height=0.3))
        self.assertEqual(spec_for("monstera", 1, {**told, "mouth": 0.27}).opening_mouth, 0.27)

    def test_leaves_end_over_the_ground_the_pot_stands_on(self):
        size = {"form": "weeping", "opening": 0.3}
        low, free = (planned("boston_fern", 3, **size, **more).dims.below for more in ({"opening_height": 0.05}, {}))
        self.assertLess(low, 0.05)
        self.assertGreater(free, 0.07)


class PlanTests(unittest.TestCase):
    def test_same_spec_same_plan(self):
        for kind in POTTED:
            again = plan_plant(PlantSpec(kind, 1))
            self.assertEqual(again, planned(kind))
            self.assertEqual(again.parts, planned(kind).parts)

    def test_a_colour_seed_changes_colours_only(self):
        for kind in POTTED:
            others = [plan_plant(PlantSpec(kind, 1, color_seed=seed)) for seed in range(2, 8)]
            self.assertEqual({other.growth == planned(kind).growth for other in others}, {True})
            self.assertEqual({tuple((role, mesh) for role, (mesh, _) in other.parts.items()) == tuple((role, mesh) for role, (mesh, _) in planned(kind).parts.items())
                              for other in others[:2]}, {True}, kind)
            self.assertGreater(len({str(other.colors.skins) + other.colors.leaf for other in others}), 1, kind)

    def test_seeds_differ_in_structure(self):
        for kind, species in POTTED.items():
            recipe = recipes.RECIPES[type(species)]
            picked = [recipe.pick_variants(PlantSpec(kind, seed)) for seed in range(400)]
            self.assertEqual({v.form for v in picked}, set(species.forms))
            self.assertGreater(len(set(picked)), 11, kind)
            for name in vars(picked[0]):
                self.assertGreater(min(Counter(getattr(v, name) for v in picked).values()), 4, (kind, name))

    def test_no_two_leaves_of_a_plant_are_alike(self):
        for kind in ("snake_plant", "monstera", "rubber_plant", "fiddle_leaf_fig"):
            leaves = planned(kind).growth.potted.leaves
            self.assertEqual(len({(round(leaf.length, 5), round(leaf.width, 5), round(leaf.phase, 3)) for leaf in leaves}), len(leaves))

    def test_an_older_monsteras_leaf_is_cut_and_a_small_one_is_not(self):
        def depth(leaf: Broad) -> int:
            return sum(len(OUTLINES["monstera"].across) - 1 - cut for pair in leaf.cuts for cut in pair)
        leaves = [leaf for seed in range(12) for leaf in planned("monstera", seed, opening=0.36).growth.potted.leaves]
        self.assertGreater(min(depth(leaf) for leaf in leaves if leaf.length > 0.33), 8)
        small = [leaf for seed in range(12) for leaf in planned("monstera", seed, opening=0.16).growth.potted.leaves if leaf.length < 0.15]
        self.assertEqual({depth(leaf) for leaf in small}, {0})
        self.assertTrue(any(hole for leaf in leaves for pair in leaf.holes for hole in pair))

    def test_a_long_opening_has_plants_side_by_side(self):
        spots = Opening("long", 1.2, 0.25).cells()
        self.assertEqual(len(spots), 4)
        self.assertTrue(all(abs(x) + half <= 0.6 + 1e-9 for x, half in spots))
        one, row = (len(planned("snake_plant", 2, opening=wide, opening_shape=shape, opening_depth=0.25).growth.potted.leaves)
                    for wide, shape in ((0.25, "square"), (1.2, "long")))
        self.assertGreater(row, 2 * one)

    def test_every_sort_of_flower_is_in_a_mixed_bunch_somewhere(self):
        seen = {sort for seed in range(60) for sort in recipes.bunch.pick_variants(PlantSpec("cut_flowers", seed, form="mixed")).sorts}
        self.assertEqual(seen, {"tulip", "rose", "daisy", "eucalyptus"})

    def test_it_is_the_same_in_every_season(self):
        for kind in POTTED:
            plans = [planned(kind, 2, season=season) for season in SEASONS]
            self.assertEqual({(plan.growth == plans[0].growth, plan.colors == plans[0].colors) for plan in plans}, {(True, True)})

    def test_a_bad_spec_raises(self):
        fern, vase = {"kind": "boston_fern"}, {"kind": "cut_flowers", "opening": 0.08}
        for bad in ({"opening": 0.3}, {**fern, "opening": 0.05}, {**fern, "opening_shape": "round"}, {**fern, "opening": 0.3, "opening_shape": "oval"},
                    {**fern, "opening": 0.3, "opening_shape": "long"}, {**fern, "opening": 0.3, "opening_depth": 0.2},
                    {**fern, "opening": 0.3, "opening_shape": "long", "opening_depth": 0.4}, {**fern, "opening": 0.3, "depth": 0.2},
                    {**fern, "opening": 0.3, "opening_height": 0.0}, {**fern, "width": 0.5}, {**fern, "flower": "blue"}, {**vase, "neck": 0.05},
                    {**vase, "depth": 2.0}, {**vase, "depth": 0.2, "neck": 0.05, "neck_height": 0.3}, {**vase, "depth": 0.2, "neck": 0.09, "neck_height": 0.1},
                    {**vase, "opening_height": 0.2}, {**vase, "opening_mouth": 0.07}, {**vase, "opening": 0.2, "opening_shape": "long", "opening_depth": 0.1},
                    {**fern, "opening": 0.3, "opening_mouth": 0.1}, {**fern, "opening": 0.3, "opening_mouth": 0.31}, {**vase, "form": "lilies"}):
            with self.assertRaises(ValueError, msg=bad):
                PlantSpec(**bad)

    def test_a_mouth_a_species_does_not_grow_in_is_refused_by_name(self):
        for kind, species in POTTED.items():
            for across in () if kind == "cut_flowers" else species.takes:
                least = species.narrowest(across)
                self.assertEqual(PlantSpec(kind, opening=across, opening_mouth=least).opening_mouth, least)
                for mouth in (least - 0.001, across + 0.001):
                    with self.assertRaisesRegex(ValueError, species.label):
                        PlantSpec(kind, opening=across, opening_mouth=mouth)

    def test_a_small_jar_that_a_fern_is_said_to_take_is_refused_for_its_mouth_alone(self):
        jar = {"shape": "round", "width": 0.13, "depth": 0.13, "height": 0.12}
        self.assertEqual(spec_for("boston_fern", 1, {**jar, "mouth": 0.115}).opening, 0.13)
        with self.assertRaisesRegex(ValueError, "opening_mouth"):
            spec_for("boston_fern", 1, {**jar, "mouth": 0.1})

    def test_sidecar(self):
        for kind, species in POTTED.items():
            doc = json.loads(json.dumps(plan_to_dict(planned(kind))))
            self.assertEqual((doc["family"], doc["kind"], doc["species"]), ("plants", kind, species.label))
            self.assertEqual(doc["opening"]["in"], "vase" if kind == "cut_flowers" else "soil")
            self.assertGreater(doc["leaf_pieces"] + doc["stems"], 0)
            self.assertGreaterEqual(doc["dimensions"]["below"], 0.0)

    def test_the_sidecars_colours_and_counts_are_the_meshs(self):
        """It lists the colours that are in the mesh and no other: each one, changed, changes the mesh, and none of the mesh's own is missing."""
        for kind, species in POTTED.items():
            for form in species.forms:
                plan = planned(kind, 5, form=form)
                doc, potted, was = plan_to_dict(plan), plan.growth.potted, [colors for _, colors in plan.parts.values()]
                skins = doc["colors"]["skins"]
                for name, shades in skins.items():
                    for k in range(len(shades)):
                        other = {**plan.colors.skins, name: (*shades[:k], "#ff00ff", *shades[k + 1:])}
                        painted = replace(plan, colors=replace(plan.colors, skins=other))
                        self.assertNotEqual([colors for _, colors in painted.parts.values()], was, (kind, form, name, k))
                self.assertEqual({leaf.skin for leaf in (*potted.leaves, *potted.petals)} - set(skins), set())
                if skins:
                    worn = Counter(leaf.skin for leaf in potted.leaves)
                    self.assertIn(doc["colors"]["leaves"], [skins[name][0] for name in worn if worn[name] == max(worn.values())] or [skins["leaf" if potted.fronds else "stalk"][0]])
                else:
                    painted = replace(plan, colors=replace(plan.colors, leaf="#ff00ff"))
                    self.assertNotEqual([colors for _, colors in painted.parts.values()], was)
                sorts = getattr(plan.growth.variants, "sorts", ())
                self.assertEqual(doc["flower_heads"], sum(sorts[k % len(sorts)] != "eucalyptus" for k in range(doc["stems"])) if sorts else 0)
                if form == "pole":
                    self.assertEqual(doc["stems"], 1)


class SheetTests(unittest.TestCase):
    """A large leaf by itself."""

    @staticmethod
    def _flat(outline: str, **more) -> Sheets:
        sheets = Sheets()
        sheets.leaf(broad(outline, (0.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), 0.3, 0.2, **more), lambda *_: (0.1, 0.2, 0.1))
        return sheets

    def test_every_outline_is_one_sheet_seen_from_above(self):
        cut = {"cuts": ((3, 4), (4, 5), (5, 4), (4, 7), (5, 5), (7, 6)), "holes": ((0, 0), (1, 0), (1, 1), (0, 0), (0, 1), (0, 0))}
        for outline, more in [(name, {}) for name in OUTLINES] + [("monstera", cut)]:
            mesh, _ = self._flat(outline, **more).mesh()
            self.assertGreater(min(face_normal(mesh, face)[2] for face in mesh.faces), 0.0, outline)
            edges = Counter(pair for face in mesh.faces for pair in zip(face, (*face[1:], face[0])))
            self.assertEqual(max(edges.values()), 1, outline)
            self.assertTrue(all(0.0 <= c <= 1.0 for uvs in mesh.uvs for uv in uvs for c in uv), outline)

    def test_a_cut_takes_from_the_leaf(self):
        whole, cut = (sum(face_area(mesh, face) for face in mesh.faces) for mesh in
                      (self._flat("monstera", **more).mesh()[0] for more in ({}, {"cuts": ((3, 3),) * 6, "holes": ((0, 0),) * 6})))
        self.assertLess(cut, 0.85 * whole)

    def test_a_plump_leaf_is_closed_but_for_its_foot(self):
        mesh, _ = self._flat("spatula", plump=0.17).mesh()
        edges = Counter(frozenset(pair) for face in mesh.faces for pair in zip(face, (*face[1:], face[0])))
        self.assertEqual({count for edge, count in edges.items() if not all(mesh.verts[i][1] < 1e-9 for i in edge)}, {2})
        low = [face for face in mesh.faces if face_normal(mesh, face)[2] < 0.0]
        self.assertGreater(len(low), 0.4 * len(mesh.faces))

    def test_the_soil_reaches_every_wall_and_is_level_there(self):
        for opening in (Opening("round", 0.3, 0.3), Opening("square", 0.4, 0.4), Opening("long", 1.0, 0.2)):
            mesh, colors = soil_mesh(opening, 5)
            xs, ys, zs = zip(*mesh.verts)
            self.assertAlmostEqual(max(xs) - min(xs), opening.width, places=6)
            self.assertAlmostEqual(max(ys) - min(ys), opening.depth, places=6)
            self.assertTrue(0.001 < max(zs) < 0.01)
            self.assertEqual(len(colors), len(mesh.verts))
            top = [face_normal(mesh, face) for face in mesh.faces if min(mesh.verts[i][2] for i in face) > -1e-9]
            self.assertTrue(all(n[2] > 0.5 * math.sqrt(dot(n, n)) for n in top))
            if opening.shape != "round":
                self.assertTrue(any(math.dist(p, (opening.width / 2, opening.depth / 2, 0.0)) < 1e-6 for p in mesh.verts))


class RuleTests(unittest.TestCase):
    """Each rule flags the fault it is for, made by hand in a good plan."""

    def _rule(self, plan: Plan, **changes) -> str | None:
        growth = replace(plan.growth, potted=replace(plan.growth.potted, **changes))
        problem = plant_problem(replace(plan, growth=growth))
        return problem and problem.rule

    @staticmethod
    def _by(leaf: Broad, x: float, z: float) -> Broad:
        return leaf._replace(stalk=None, line=tuple((p[0] + x, p[1], p[2] + z) for p in leaf.line))

    def test_a_good_plan_passes(self):
        for kind in POTTED:
            self.assertIsNone(plant_problem(planned(kind)), kind)

    def test_a_plant_without_room_is_refused(self):
        """Whatever its recipe: no stem and no leaf clears a wall that stands everywhere, and the plan has nothing to measure."""
        with mock.patch.object(Opening, "inset", lambda self, z: 1.0), mock.patch.object(Opening, "brim", 9.0):
            for kind, species in POTTED.items():
                for form in species.forms if kind != "cut_flowers" else ():
                    problem = plant_problem(plan_plant(PlantSpec(kind, 1, form=form, opening=species.takes[0])))
                    # a pole and its stem stand whatever the room
                    self.assertEqual(problem.rule, "through the pot's wall" if form == "pole" else "nothing grows", (kind, form))
        for kind in POTTED:
            plan = planned(kind)
            none = replace(plan.growth, branches=(), foliage=(), potted=Potted(plan.growth.potted.opening))
            self.assertEqual(plant_problem(replace(plan, growth=none, dims=measure(none))).rule, "nothing grows", kind)

    def test_a_leaf_out_of_place(self):
        plan = planned("snake_plant", 1, opening=0.3)
        first, *rest = plan.growth.potted.leaves
        self.assertEqual(self._rule(plan, leaves=(self._by(first, 0.0, 0.6), *rest)), "floats")
        self.assertEqual(self._rule(plan, leaves=(self._by(first, 0.35, 0.0), *rest)), "floats")
        side = 0.147 - first.line[0][0]
        self.assertEqual(self._rule(plan, leaves=(self._by(first, side, 0.0), *rest)), "through the pot's wall")
        monstera = planned("monstera")
        first, *rest = monstera.growth.potted.leaves
        off = first._replace(line=tuple((x, y, z + 0.05) for x, y, z in first.line))
        self.assertEqual(self._rule(monstera, leaves=(off, *rest)), "floats")

    def test_a_leaf_that_starts_high_over_the_soil(self):
        """As far as a rosette's inner ones may, but this grows no rosette."""
        plan = planned("snake_plant", 1, opening=0.3)
        first, *rest = plan.growth.potted.leaves
        self.assertEqual(self._rule(plan, leaves=(self._by(first, 0.0, 0.05), *rest)), "floats")

    def test_a_stalk_through_a_pole(self):
        plan = planned("monstera", 1, form="pole")
        potted = plan.growth.potted
        pole, first, *rest = plan.growth.branches[potted.poles[0]], *potted.leaves
        x, y, z = first.foot
        through = tuple((x + (pole.points[0][0] - x) * t, y + (pole.points[0][1] - y) * t, z + 0.02 * t) for t in (0.0, 1.0, 2.0, 6.0))
        stalk = first.stalk._replace(points=through, halves=(0.004,) * 4)
        way = tuple(b - a for a, b in zip(first.line[0], through[-1]))
        moved = first._replace(stalk=stalk, line=tuple(tuple(p + d for p, d in zip(point, way)) for point in first.line))
        self.assertEqual(self._rule(plan, leaves=(moved, *rest)), "through a pole")

    def test_a_frond_that_hangs_too_low(self):
        plan = planned("boston_fern", 3, form="weeping", opening=0.3)
        low = replace(plan, spec=PlantSpec("boston_fern", 3, form="weeping", opening=0.3, opening_height=0.05))
        self.assertEqual(plant_problem(low).rule, "hangs too low")

    def test_a_flower_out_of_place(self):
        plan = planned("cut_flowers", 3, form="roses", opening=0.12, depth=0.25)
        potted = plan.growth.potted
        first, *rest = potted.stalks
        self.assertGreater(len(rest), 1)
        for x, z, rule in ((0.05, 0.0, "through the vase"), (0.0, -0.1, "through the vase")):
            moved = first._replace(points=tuple((p[0] + x, p[1], p[2] + z) for p in first.points))
            self.assertEqual(self._rule(plan, stalks=(moved, *rest), petals=(), leaves=()), rule)
        self.assertEqual(self._rule(plan, stalks=(first, first, *rest), petals=(), leaves=()), "runs through a stem")
        petal = potted.petals[0]
        self.assertEqual(self._rule(plan, petals=(self._by(petal, 0.0, 0.1), *potted.petals[1:])), "floats")


if __name__ == "__main__":
    unittest.main()
