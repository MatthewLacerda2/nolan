"""Tests for the bushes of the plants family, without Blender: their plans, meshes, sidecar and seed sweeps. Run with plain Python:

    make test-pure T=tests/pure_plants.py

What needs Blender is in tests/test_plants.py; what any plant's wood and leaves keep, in tests/pure_vegetation.py. A clipped plant
takes a few tenths of a second to plan, so the sweeps run over processes and the other tests share the plans of `planned`.
"""
import functools
import json
import math
import unittest
from collections import Counter
from dataclasses import replace

from core.mesh import Detail, Vec3, cross, dot, face_area, face_normal, signed_volume, sub
from core.vegetation.branches import STEM
from core.vegetation.leaf import Leaf, leaf_mesh
from core.vegetation.seasons import SEASONS
from core.vegetation.wood import wood_mesh
from families.plants.climbing.kinds import CLIMBERS
from families.plants.kinds import ENDS, KINDS, Clipped, Loose, Spreading
from families.plants.measured import SPANS, ratios, spans
from families.plants.plan import Plan, plan_plant, plan_to_dict
from families.plants.potted.kinds import POTTED
from families.plants.recipes import clipped, loose, spreading
from families.plants.rules import BARE, plant_problem, size_ranges
from families.plants.shapes import SHAPES
from families.plants.spec import PlantSpec
from tests.measured import span_problem
from tests.sweep import sweep_problems

# the rest: tests/pure_plants_climbing.py and tests/pure_plants_potted.py
BUSHES = {kind: species for kind, species in KINDS.items() if kind not in CLIMBERS and kind not in POTTED}
HUGE = (10 ** 6, 10 ** 9 + 7, 2 ** 31, 2 ** 63)
SWEPT = {Clipped: 40, Loose: 150, Spreading: 150}
FORCED = 3              # seeds of each form, and of each of its least and greatest sizes
# a hollow by the upper corner of a sharp block, or the tip of a leaning cone, which were left bare; a stem that showed in the hollow of a cone
EDGES = [{"kind": "yew", "seed": seed} for seed in (81, 726, 793, 803, 900, 852, 13)]
EDGES.append({"kind": "juniper", "seed": 10082})        # the densest found
PIECE = {"form": "hedge", "width": 0.45, "height": 0.75, "length": 1.0}


@functools.lru_cache(maxsize=None)
def planned(kind: str, seed: int = 1, **options) -> Plan:
    return plan_plant(PlantSpec(kind, seed, **options))


def _outside(p: Vec3, triangles: list[tuple[Vec3, Vec3, Vec3]]) -> float:
    """How far a point is outside a tube's mesh, m, to the nearest of its triangles; 0 in it, where they fill more than half of its view."""
    seen, nearest = 0.0, math.inf
    for triangle in triangles:
        a, b, c = (sub(q, p) for q in triangle)
        la, lb, lc = (math.sqrt(dot(q, q)) for q in (a, b, c))
        seen += 2.0 * math.atan2(dot(a, cross(b, c)), la * lb * lc + dot(a, b) * lc + dot(b, c) * la + dot(c, a) * lb)
        n = cross(sub(b, a), sub(c, a))
        if all(dot(cross(sub(t, s), n), s) >= 0.0 for s, t in ((a, b), (b, c), (c, a))):       # over the triangle
            nearest = min(nearest, abs(dot(a, n)) / math.sqrt(dot(n, n)))
            continue
        for s, t in ((a, b), (b, c), (c, a)):
            way = sub(t, s)
            share = min(1.0, max(0.0, -dot(s, way) / dot(way, way)))
            nearest = min(nearest, math.hypot(*(u + share * v for u, v in zip(s, way))))
    return 0.0 if abs(seen) > 2.0 * math.pi else nearest


def off_the_wood(plan: Plan) -> tuple[float, float]:
    """The furthest that a side branch starts outside the mesh of the stem that carries it, of its own radius, and a spray on a stem, m."""
    lateral = spray = 0.0
    for index, stem in enumerate(plan.growth.branches):
        if stem.parent >= 0:
            continue
        mesh = wood_mesh((stem,), plan.growth.root)[0]
        triangles = [tuple(mesh.verts[i] for i in (face[0], *pair)) for face in mesh.faces for pair in zip(face[1:], face[2:])]
        lateral = max([lateral, *(_outside(b.points[0], triangles) / b.radii[0] for b in plan.growth.branches if b.parent == index)])
        spray = max([spray, *(_outside(leaf.foot, triangles) for part in plan.growth.foliage for leaf in part.pieces if leaf.branch == index)])
    return lateral, spray


def _problem(kwargs: dict) -> str | None:
    """What is wrong with one plan of a sweep."""
    plan = plan_plant(PlantSpec(**kwargs))
    problem = plant_problem(plan)
    if problem:
        return str(problem)
    if not plan.dims.clear_radius <= max(plan.dims.spread, plan.dims.height):
        return f"a clear radius of {plan.dims.clear_radius:.2f} m"
    if not size_ranges(plan)[2][0] <= plan.dims.height <= size_ranges(plan)[2][1]:
        return f"{plan.dims.height:.2f} m high, outside {size_ranges(plan)[2]}"
    return span_problem(spans(plan.spec), ratios(plan))


def _sizes(kind: str, form: str) -> list[dict]:
    """The least and the greatest of each size of a clipped form, with the other its shape allows."""
    size = KINDS[kind].sizes[form]
    out = []
    for width in size.width:
        for slender in size.slender:
            height = min(max(width * slender, size.height[0]), size.height[1])
            if size.slender[0] <= height / width <= size.slender[1]:
                out.append({"width": width, "height": height})
    return out


class SweepTests(unittest.TestCase):
    def _sweep(self, kinds: list[str], more) -> None:
        runs = []
        for kind in kinds:
            some = [{"seed": s} for s in (*range(SWEPT[type(KINDS[kind])]), *HUGE)]
            runs += [{"kind": kind, **run} for run in some + more(kind)]
        found = sweep_problems(_problem, runs, chunk=2)
        self.assertFalse(found, f"{len(found)} of {len(runs)}: {found[:5]}")

    def test_every_seed_of_a_loose_plant_keeps_the_rules(self):
        """In every season and form."""
        self._sweep([kind for kind, species in BUSHES.items() if not isinstance(species, Clipped)],
                    lambda kind: [{"seed": s, "form": form, "season": season} for form in KINDS[kind].forms for season in SEASONS
                                  for s in range(5000, 5000 + 7 * FORCED)])

    def test_every_seed_of_a_clipped_plant_keeps_the_rules(self):
        self._sweep([kind for kind, species in BUSHES.items() if isinstance(species, Clipped)], lambda kind: [])

    def test_every_seed_at_its_least_and_greatest_size_keeps_the_rules(self):
        runs = list(EDGES)
        for kind, species in BUSHES.items():
            for form in species.forms if isinstance(species, Clipped) else ():
                for k, size in enumerate(_sizes(kind, form)):
                    more = {"length": species.sizes[form].length[0]} if form == "hedge" else {}
                    runs += [{"kind": kind, "seed": 100 * k + s, "form": form, **size, **more} for s in range(FORCED)]
                if form == "hedge":
                    runs += [{"kind": kind, "seed": s, "form": form, "ends": ends, "length": length} for s in range(2)
                             for ends in ENDS for length in (species.sizes[form].length[0], 1.5)]
                    runs.append({"kind": kind, "seed": 7, "form": form, "length": species.sizes[form].length[1]})
        found = sweep_problems(_problem, runs, chunk=1)
        self.assertFalse(found, f"{len(found)} of {len(runs)}: {found[:5]}")


class PlanTests(unittest.TestCase):
    def test_same_spec_same_plan(self):
        for kind in BUSHES:
            self.assertEqual(planned(kind), plan_plant(PlantSpec(kind, 1)))

    def test_every_species_has_measured_spans(self):
        self.assertEqual(set(SPANS), set(KINDS))

    def test_a_colour_seed_changes_colours_only(self):
        for kind in BUSHES:
            others = [plan_plant(PlantSpec(kind, 1, color_seed=seed)) for seed in range(2, 6)]
            self.assertEqual({other.growth == planned(kind).growth for other in others}, {True})
            self.assertGreater(len({other.colors.leaf for other in others}), 1)

    def test_seeds_differ_in_structure(self):
        """Every form and choice is drawn, and no two of 48 are of the same choices and size."""
        for kind, species in BUSHES.items():
            recipe = {Clipped: clipped, Loose: loose, Spreading: spreading}[type(species)]
            picked = [recipe.pick_variants(PlantSpec(kind, seed)) for seed in range(400)]
            self.assertEqual({v.form for v in picked}, set(species.forms))
            self.assertGreater(len(set(picked[:48])), 15, kind)
            for name in vars(picked[0]):
                self.assertGreater(min(Counter(getattr(v, name) for v in picked).values()), 4, (kind, name))

    def test_a_clipped_plant_has_the_size_asked_for(self):
        for kind in ("boxwood", "yew"):
            size = {"width": 0.55, "height": 0.6} if kind == "boxwood" else {"width": 0.6, "height": 1.2}
            outline = planned(kind, 3, form="hedge", length=1.7, **size).growth.outline
            self.assertEqual((2 * outline.half[0], 2 * outline.half[1]), (1.7, size["width"]))
            self.assertAlmostEqual(outline.top, size["height"], delta=0.02)
            for part in planned(kind, 3, form="hedge", length=1.7, **size).growth.foliage:
                if part.green == "leaf":
                    over = [leaf.base[2] + leaf.along[2] * leaf.width * SHAPES[part.shape].reach - size["height"] for leaf in part.pieces]
                    self.assertLess(max(over), 0.06)

    def test_an_evergreen_is_the_same_plant_all_year(self):
        for kind in ("boxwood", "yew", "juniper"):
            summer, autumn, winter = (planned(kind, 2, season=season) for season in SEASONS)
            self.assertEqual((autumn.growth, autumn.colors), (summer.growth, summer.colors))
            self.assertEqual(winter.growth, summer.growth)
            self.assertNotEqual(winter.colors, summer.colors)

    def test_a_hydrangea_turns_and_stands_bare(self):
        """Autumn and winter take leaves and heads from the summer's plant, and add nothing."""
        fewer = 0
        for seed in range(6):
            summer, autumn, winter = (planned("hydrangea", seed, season=season) for season in SEASONS)
            self.assertEqual(autumn.growth.branches, summer.growth.branches)
            self.assertEqual(winter.growth.branches, summer.growth.branches)
            self.assertLessEqual(set(autumn.growth.foliage[0].pieces), set(summer.growth.foliage[0].pieces))
            self.assertEqual((autumn.growth.heads, winter.growth.foliage), (summer.growth.heads, ()))
            self.assertLessEqual(set(winter.growth.heads), set(summer.growth.heads))
            fewer += len(summer.growth.heads) - len(winter.growth.heads)
            self.assertEqual(len({plan.colors.flowers for plan in (summer, autumn, winter)}), 3)
        self.assertGreater(fewer, 0)

    def test_a_hydrangeas_leaves_stand_in_pairs(self):
        leaves = planned("hydrangea").growth.foliage[0].pieces
        together = Counter(leaf.foot for leaf in leaves)
        self.assertGreater(sum(count == 2 for count in together.values()), 0.9 * len(together))

    def test_a_stray_stem_is_a_little_over_the_rest(self):
        """The seeds whose one stem stood a quarter of the plant over the others, and more of them."""
        strays = [seed for seed in range(48) if loose.pick_variants(PlantSpec("hydrangea", seed)).leader == "stray"]
        self.assertLessEqual({5, 10, 17, 23, 43}, set(strays))
        for seed in strays:
            growth = planned("hydrangea", seed).growth
            high: dict[int, float] = {}         # of each stem, with its shoots and heads
            for index, b in enumerate(growth.branches):
                stem = index if b.parent < 0 else b.parent
                florets = [f.base[2] for head in growth.heads if head.branch == index for f in head.florets]
                high[stem] = max(high.get(stem, 0.0), b.points[-1][2], *florets)
            tops = sorted(high.values(), reverse=True)
            self.assertLess(tops[0] - tops[2], 0.17 * tops[0], seed)

    def test_a_clear_radius_is_from_a_hedges_middle_line(self):
        """Of a piece shorter than it is thick too."""
        plan = planned("boxwood", 1, form="hedge", length=0.5, width=0.6)
        reach = SHAPES["box"].reach
        out = sorted(abs(leaf.base[1] + reach * leaf.width * leaf.along[1]) for leaf in plan.growth.foliage[0].pieces)
        self.assertAlmostEqual(plan.dims.clear_radius, out[int(0.9 * len(out))], delta=0.01)

    def test_a_juniper_lies_low(self):
        for seed in range(12):
            plan = planned("juniper", seed)
            self.assertLess(plan.dims.height, 0.95 * plan.dims.spread)
            self.assertGreater(sum(b.order == STEM for b in plan.growth.branches), 6)

    def test_the_colour_of_the_flowers_is_the_one_asked_for(self):
        for flower, shades in KINDS["hydrangea"].flowers.items():
            self.assertEqual(planned("hydrangea", flower=flower).colors.flowers, shades)

    def test_a_bad_spec_raises(self):
        for bad in ({"kind": "oak"}, {"seed": -1}, {"color_seed": -1}, {"season": "spring"}, {"form": "mounded"}, {"width": 0.5},
                    {"form": "ball", "width": 3.0}, {"form": "ball", "length": 1.0}, {"form": "ball", "ends": "joined"},
                    {"form": "hedge", "ends": "open"}, {"form": "ball", "width": 0.9, "height": 0.3}, {"flower": "blue"},
                    {"kind": "hydrangea", "flower": "red"}, {"kind": "hydrangea", "form": "mounded", "height": 1.0},
                    {"kind": "juniper", "form": "ball"}, {"kind": "juniper", "flower": "blue"}):
            with self.assertRaises(ValueError, msg=bad):
                PlantSpec(**bad)

    def test_sidecar(self):
        for kind, species in BUSHES.items():
            doc = json.loads(json.dumps(plan_to_dict(planned(kind))))
            self.assertEqual((doc["family"], doc["kind"], doc["species"], doc["season"]), ("plants", kind, species.label, "summer"))
            self.assertEqual(set(doc["dimensions"]), {"height", "spread", "clear_radius"})
            self.assertEqual(bool(doc["outline"]), isinstance(species, Clipped))
            self.assertGreater(doc["stems"], 0)
        for ends, joins in (("clipped", []), ("joined", ["left", "right"]), ("left", ["left"]), ("right", ["right"])):
            self.assertEqual(plan_to_dict(planned("boxwood", ends=ends, **PIECE))["outline"]["joins"], joins)


class MeshTests(unittest.TestCase):
    def test_a_piece_is_whole(self):
        """Every shape: no face without area, UVs from 0 to 1; what lies flat is seen from above."""
        for name, shape in SHAPES.items():
            mesh = leaf_mesh((Leaf(0, (0.0, -0.5, 0.0), (0.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), 1.0, 0.0),), shape)
            for face in mesh.faces:
                self.assertGreater(face_area(mesh, face), 1e-3, name)
                if name in ("broad", "scale", "floret"):
                    self.assertGreater(face_normal(mesh, face)[2], 0.0, name)
            self.assertTrue(all(0.0 <= c <= 1.0 for uvs in mesh.uvs for uv in uvs for c in uv), name)

    def test_colours_are_colours(self):
        for kind in BUSHES:
            for season in SEASONS:
                plan = planned(kind, 2, season=season)
                parts = [plan.wood()[:2]]
                if plan.growth.foliage:
                    parts.append(plan.leaves())
                if plan.growth.heads:
                    parts.append(plan.flowers())
                for mesh, colors in parts:
                    self.assertEqual(len(colors), len(mesh.verts))
                    self.assertEqual(len(mesh.uvs), len(mesh.faces))
                    self.assertTrue(all(0.0 <= c <= 1.0 for rgb in colors for c in rgb))

    def test_no_gap_shows_through_a_clipped_plant(self):
        """Its dark inside is closed, but for an end that goes on, and as far under the skin as its species says."""
        for form in KINDS["boxwood"].forms:
            outline = planned("boxwood", 5, form=form).growth.outline
            core = outline.core(KINDS["boxwood"].core, 0.07)
            self.assertGreater(signed_volume(core), 0.3 * 8 * outline.half[0] * outline.half[1] * 0.5 * outline.top * 0.3)
            self.assertGreater(min(outline.depth(p) for p in core.verts), 0.02 if form == "cone" else 0.044)
            edges = Counter(frozenset(tuple(round(c, 6) for c in core.verts[i]) for i in pair)
                            for face in core.faces for pair in zip(face, (*face[1:], face[0])))
            open_ = [edge for edge, count in edges.items() if count == 1 and len(edge) == 2 and math.dist(*edge) > 0.01]
            self.assertEqual(open_, [], form)

    def test_a_junipers_side_branches_and_sprays_stand_on_its_wood(self):
        """On the mesh, not the line: of a carpet too, whose branches hardly climb. 5 and 801 stood up to 13 mm beside it."""
        for form in KINDS["juniper"].forms:
            for seed in (5, 801, 1, 2):
                lateral, spray = off_the_wood(planned("juniper", seed, form=form))
                self.assertLess(lateral, 1.0, (form, seed))
                self.assertLess(spray, 1e-3, (form, seed))
        self.assertEqual({planned("juniper", seed).growth.variants.form for seed in (5, 801)}, {"carpet"})

    def test_a_coarser_detail_is_lighter(self):
        for kind in BUSHES:
            full, half = (len(planned(kind).wood(detail)[0].faces) for detail in (Detail(), Detail(0.5)))
            self.assertLess(half, full, kind)


class HedgeTests(unittest.TestCase):
    """Two pieces of other seeds, end to end."""

    def _pair(self, kind: str, seeds: tuple[int, int], **size) -> tuple[Plan, Plan]:
        return planned(kind, seeds[0], ends="right", **size), planned(kind, seeds[1], ends="left", **size)

    def test_two_pieces_meet_without_a_gap_or_a_doubled_skin(self):
        big = {"form": "hedge", "width": 0.6, "height": 1.2, "length": 1.2}
        for kind, size in (("boxwood", PIECE), ("yew", big)):
            half, under = size["length"] / 2, KINDS[kind].core
            for seeds in ((1, 2), (3, 4), (8, 5)):
                one, two = self._pair(kind, seeds, **size)
                # the insides have the same section where they meet, and no wall across it
                sections = []
                for plan, side in ((one, 1.0), (two, -1.0)):
                    core = plan.growth.outline.core(under, 0.07)
                    ends = {i for i, p in enumerate(core.verts) if abs(p[0] - side * half) < 1e-6}
                    sections.append(sorted((round(core.verts[i][1], 5), round(core.verts[i][2], 5)) for i in ends))
                    self.assertFalse([face for face in core.faces if set(face) <= ends])
                self.assertGreater(len(sections[0]), 10)
                self.assertEqual(*sections)
                # the skin is covered on both sides of the joint, and no denser there than elsewhere
                tips = []
                for plan, by in ((one, -half), (two, half)):
                    for part in plan.growth.foliage:
                        if part.green == "leaf":
                            reach = SHAPES[part.shape].reach
                            tips += [tuple(b + reach * leaf.width * a + (by if k == 0 else 0.0)
                                           for k, (b, a) in enumerate(zip(leaf.base, leaf.along))) for leaf in part.pieces]
                outline, near = one.growth.outline, [t for t in tips if abs(t[0]) < 0.25]
                self.assertTrue(all(abs(leaf.base[0]) < half + 0.04 for part in one.growth.foliage for leaf in part.pieces
                                    if part.green == "leaf" and leaf.base[0] > 0.0))
                for _, along, girth in outline.rows(0.05):
                    for back in (False, True):
                        x, y, z = outline.spot(along, 1.0, back).point
                        self.assertAlmostEqual(x, half)
                        self.assertLess(min(math.dist((0.0, y, z), t) for t in near), BARE)
                density = [sum(lo <= t[0] < lo + 0.1 for t in tips) for lo in (-0.05, -0.2, 0.1)]
                self.assertLess(density[0], 1.35 * (density[1] + density[2]) / 2)
                self.assertGreater(density[0], 0.65 * (density[1] + density[2]) / 2)

    def test_a_clipped_end_has_a_skin(self):
        plan = planned("boxwood", 1, ends="right", **PIECE)
        ends = [sum(side * leaf.along[0] > 0.8 for leaf in plan.growth.foliage[0].pieces) for side in (-1.0, 1.0)]
        self.assertGreater(ends[0], 4 * ends[1])


class RuleTests(unittest.TestCase):
    """Each rule flags the fault it is for, made by hand in a good plan."""

    def _rule(self, plan: Plan, **changes) -> str | None:
        problem = plant_problem(replace(plan, growth=replace(plan.growth, **changes)))
        return problem and problem.rule

    def _leaf(self, plan: Plan, change) -> str | None:
        part, *rest = plan.growth.foliage
        return self._rule(plan, foliage=(replace(part, pieces=(*part.pieces[:7], change(part.pieces[7]), *part.pieces[8:])), *rest))

    @staticmethod
    def _by(leaf: Leaf, x: float, z: float) -> Leaf:
        return leaf._replace(foot=(leaf.foot[0] + x, *leaf.foot[1:2], leaf.foot[2] + z), base=(leaf.base[0] + x, leaf.base[1], leaf.base[2] + z))

    def test_a_good_plan_passes(self):
        for kind in BUSHES:
            self.assertIsNone(plant_problem(planned(kind)))

    def test_a_piece_out_of_place(self):
        box = planned("boxwood", 1, form="ball")
        self.assertEqual(self._leaf(box, lambda leaf: self._by(leaf, 0.0, -0.4)), "below the ground")
        self.assertEqual(self._leaf(box, lambda leaf: self._by(leaf, 2.0, 0.0)), "floats")
        long = next(leaf for leaf in box.growth.foliage[0].pieces if leaf.base[2] > 0.5 * box.dims.height)
        self.assertEqual(self._leaf(box, lambda leaf: long._replace(width=8 * long.width)), "stands out of the outline")
        for kind in ("hydrangea", "juniper"):
            self.assertEqual(self._leaf(planned(kind), lambda leaf: self._by(leaf, 0.0, 0.3)), "floats")
            self.assertEqual(self._leaf(planned(kind), lambda leaf: leaf._replace(along=(0.0, 0.0, -1.0), face=(1.0, 0.0, 0.0), width=5.0)),
                             "below the ground")

    def test_a_bare_place_on_the_skin(self):
        box = planned("boxwood", 1, form="ball")
        part, *rest = box.growth.foliage
        middle = part.pieces[len(part.pieces) // 3].base
        some = tuple(leaf for leaf in part.pieces if math.dist(leaf.base, middle) > 0.15)
        self.assertEqual(self._rule(box, foliage=(replace(part, pieces=some), *rest)), "a bare place")

    def test_wood_out_of_place(self):
        box = planned("boxwood", 1, form="ball")
        stem, *others = box.growth.branches
        x, y, _ = stem.points[0]
        out = replace(stem, points=tuple((x, y, 0.3 * k) for k in range(len(stem.points))))
        self.assertEqual(self._rule(box, branches=(out,)), "ends outside the plant")
        end = box.growth.outline.half[1]
        bowed = replace(stem, points=tuple((0.0, -0.05 - 0.93 * (end - 0.05) * math.sin(math.pi * k / 7), 0.09 * k) for k in range(8)))
        self.assertEqual(self._rule(box, branches=(bowed,)), "shows through the skin")
        flat = replace(stem, points=((x, y, 0.0), *((x, y + 0.1 * k, 0.01) for k in range(1, len(stem.points)))))
        self.assertEqual(self._rule(box, branches=(flat,)), "does not rise from its foot")
        self.assertEqual(self._rule(box, branches=(stem, stem)), "runs through a stem")

    def test_a_flower_head_out_of_place(self):
        plan = planned("hydrangea")
        head, *rest = plan.growth.heads
        x, y, z = head.middle
        self.assertEqual(self._rule(plan, heads=(replace(head, middle=(x, y, z + 0.05)), *rest)), "floats")
        first, *florets = head.florets
        far = first._replace(base=(x, y, z + 0.5))
        self.assertEqual(self._rule(plan, heads=(replace(head, florets=(far, *florets)), *rest)), "a floret floats")
        self.assertEqual(self._rule(plan, heads=(replace(head, florets=()), *rest)), "bare")

    def test_a_plant_unlike_a_real_one(self):
        for kind in BUSHES:
            plan = planned(kind)
            problem = plant_problem(replace(plan, dims=replace(plan.dims, height=4.0)))
            self.assertEqual(problem.rule, "unlike a real one")
        part = planned("hydrangea").growth.foliage[0]
        self.assertEqual(self._rule(planned("hydrangea"), foliage=(replace(part, pieces=part.pieces[::8]),)), "unlike a real one")


if __name__ == "__main__":
    unittest.main()
