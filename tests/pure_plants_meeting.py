"""Where a plant's objects meet, without Blender: each of them at each level of detail against each other at each level, as rusty switches every
object by its own size (the README's *Levels of detail in a family*, step 5).

    make test-pure T=tests/pure_plants_meeting.py
"""
import math
import unittest
from collections.abc import Sequence
from dataclasses import replace

from core.levels import detail_at, extent_of
from core.mesh import Mesh, Vec3
from core.vegetation.leaf import Leaf, Shape
from core.vegetation.wood import APART, wood_mesh
from families.plants.climbing.kinds import CLIMBERS
from families.plants.kinds import KINDS
from families.plants.plan import CORE_CELL, NEAR_WALL, Plan, plan_plant
from families.plants.potted.broad import Sheets
from families.plants.potted.kinds import POTTED
from families.plants.potted.opening import SKIRT, UNEVEN
from families.plants.potted.rules import OFF
from families.plants.shapes import SHAPES
from families.plants.spec import PlantSpec
from tests.pure_trees_levels import ALL, _middle
from tests.pure_trees_meeting import _away, _start
from tests.sweep import sweep_problems

LOOKED_AT = 120         # leaves of each plant, spread over it
MOVED = 0.04            # a leaf moved off an opening, or the top of its pot, is this much further from its stem at the most, m
SAME = 1e-6             # two points this near are one, m
JOINT = 0.03            # the insides of two hedges, some centimetres under their skins, are this near where they meet at the most, m


def _wood_near(plan: Plan, level: int) -> dict[int, list]:
    """The triangles of each stem at a level, by its index: `wood_mesh` puts them down one after another."""
    detail, stay = plan.wood_detail(detail_at(level, extent_of(plan.wood()[0])))
    mesh, _, grain, _ = wood_mesh(plan.growth.branches, plan.growth.root, detail, stay=stay)
    out: dict[int, list] = {}
    for f in mesh.faces:
        own = out.setdefault(int((min(grain[i][2] for i in f) + SAME) // APART), [])
        own += [(mesh.verts[f[0]], mesh.verts[a], mesh.verts[b]) for a, b in zip(f[1:], f[2:])]
    return out


def _stem_problem(plan: Plan) -> str | None:
    """The middle of every piece looked at is no farther from its stem than at level 0, but for the slacks of both levels, half the stem's thickness and what
    it was moved to keep clear; a climber's bracts are pieces too. A large leaf's stalk starts at one place at every level, on its stem's line."""
    growth = plan.growth
    size = extent_of(plan.wood()[0])
    slacks = [min(detail_at(level, size).slack, NEAR_WALL) for level in ALL]
    starts: list[tuple[str, int, list[Vec3]]] = []          # what it is, on which stem, and where its middle, or its foot, is at each level
    for pieces, name in [(part.pieces, part.shape) for part in growth.foliage] + ([(growth.climb.bracts, "bracts")] if growth.climb else []):
        full = {(leaf.foot, leaf.along): leaf for leaf in pieces}
        crowns = [plan._pieces(pieces, name, level) for level in ALL]
        drawn = [{(leaf.foot, leaf.along): _middle(leaf, shape) for leaf in leaves} for leaves, shape in crowns]
        for key in list(full)[::max(1, len(full) // LOOKED_AT)]:
            starts.append((name, full[key].branch, [own[key] for own in drawn if key in own]))
    for k, leaf in enumerate(growth.potted.leaves if growth.potted else ()):
        starts.append((f"leaf {k}", leaf.carrier, [leaf.foot]))
    stems = [_wood_near(plan, level) for level in ALL]
    for name, branch, places in starts:
        spare = OFF if name.startswith("leaf ") else _away(places[0], stems[0][branch]) + MOVED
        for level, wood in enumerate(stems):
            for p in places:
                far = _away(p, wood[branch])
                most = spare + growth.branches[branch].radii[0] + max(slacks) + slacks[level]
                if far > most:
                    return f"{name} is {far:.3f} m from stem {branch} at level {level}, more than {most:.3f} m"
    return None


def _head_problem(heads: Sequence[Vec3], woods: Sequence[Mesh]) -> str | None:
    """A flower head off the end of its shoot."""
    for level, wood in enumerate(woods):
        for k, middle in enumerate(heads):
            if min(math.dist(middle, p) for p in wood.verts) > SAME:
                return f"flower head {k} is on no shoot's end at level {level}"
    return None


def _soil_problem(plan: Plan) -> str | None:
    """Stems and leaves start at the height where the soil is lowest or under it, and the soil is no higher than its crumbs."""
    if plan.growth.branches:
        for level in ALL:
            if (low := min(z for _, _, z in plan.wood(level)[0].verts)) > SAME:
                return f"the stems stand {low:.4f} m over the soil at level {level}"
    for level in ALL:
        inner = [p for p in plan.parts_at(level)["soil"][0].verts if plan.growth.potted.opening.out(p) < -SAME and p[2] > SAME - SKIRT]      # but its side
        if not all(-SAME <= z <= UNEVEN + SAME for _, _, z in inner):
            return f"the soil is at another height at level {level}"
    return None


def _problem(run: dict) -> str | None:
    plan = plan_plant(PlantSpec(**run))
    growth = plan.growth
    return ((_stem_problem(plan) if growth.branches and (growth.foliage or growth.potted) else None)
            or _head_problem([head.middle for head in growth.heads], [plan.wood(level)[0] for level in ALL] if growth.heads else ())
            or (_soil_problem(plan) if growth.potted and not growth.potted.opening.vase else None))


class MeetingTests(unittest.TestCase):
    def test_every_level_of_the_leaves_and_flowers_sits_on_every_level_of_the_stems(self):
        """Of a clipped plant the sprays stand on no stem but in its dark inside: the next test."""
        runs = [{"kind": kind, "seed": k + 60, "form": form} for kind in ("hydrangea", "juniper", *CLIMBERS) for k, form in enumerate(KINDS[kind].forms)]
        runs += [{"kind": kind, "seed": 65, "cover": 0.5, "wall": (2.4, 3.2), "openings": ((-0.9, 0.5, -0.2, 1.6), (0.2, 0.0, 0.9, 2.0)),
                  "ledges": ((-1.2, 2.3, 1.2, 2.5, 0.12),)} for kind in CLIMBERS]
        runs += [{"kind": kind, "seed": 70 + k, "form": form, "opening": size} for kind, species in POTTED.items() if kind != "cut_flowers"
                 for k, form in enumerate(species.forms) for size in species.takes]
        found = sweep_problems(_problem, runs, chunk=1)
        self.assertFalse(found, f"{len(found)} of {len(runs)}: " + "\n".join(map(str, found[:8])))

    def test_every_level_of_a_clipped_plants_sprays_starts_by_every_level_of_its_inside(self):
        """No spray floats before the dark inside further than one of level 0 may, but for what fewer cuts take from that."""
        for kind, form in (("boxwood", "ball"), ("boxwood", "hedge"), ("yew", "cone")):
            plan = plan_plant(PlantSpec(kind, 4, form=form))
            outline, under = plan.growth.outline, plan.spec.species.core
            for level in ALL:
                for p in outline.core(under, CORE_CELL / detail_at(level, 1.0).share).verts:
                    self.assertGreater(outline.depth(p), 0.3 * under, (kind, form, level))
                for part in plan.growth.foliage:
                    leaves, shape = plan._pieces(part.pieces, part.shape, level)
                    for leaf in leaves[::max(1, len(leaves) // LOOKED_AT)]:
                        self.assertLess(-outline.inside(_start(leaf, shape), under), 0.8 * under, (kind, form, level))

    def test_two_pieces_of_hedge_meet_at_every_mix_of_levels(self):
        """Their dark insides, in the section where they do: neither stands so far out of the other's that it would show between the sprays."""
        for kind, size in (("boxwood", {"width": 0.45, "height": 0.75}), ("yew", {"width": 0.6, "height": 1.2})):
            under, sections = KINDS[kind].core, {}
            for seed, ends, side in ((1, "right", 1.0), (2, "left", -1.0)):
                outline = plan_plant(PlantSpec(kind, seed, form="hedge", length=1.2, ends=ends, **size)).growth.outline
                for level in ALL:
                    core = outline.core(under, CORE_CELL / detail_at(level, 1.0).share)
                    at = {i for i, p in enumerate(core.verts) if abs(p[0] - side * outline.half[0]) < SAME}
                    sections[ends, level] = [(core.verts[a], core.verts[b]) for face in core.faces for a, b in zip(face, (*face[1:], face[0])) if a in at and b in at]
            for one in ALL:
                for two in ALL:
                    for a, _ in sections["right", one]:
                        off = min(_off_line(a[1:], b[1:], c[1:]) for b, c in sections["left", two])
                        self.assertLess(off, JOINT, (kind, one, two))

    def test_a_flowers_stem_ends_and_a_leafs_starts_where_the_plan_says_at_every_level(self):
        """A stalk is part of the leaves, and the petals are another object: they meet in that point."""
        for spec in (PlantSpec("cut_flowers", 3, form="mixed", opening=0.12), PlantSpec("monstera", 3)):
            potted = plan_plant(spec).growth.potted
            for stalk in (*potted.stalks, *(leaf.stalk for leaf in potted.leaves if leaf.stalk)):
                for level in ALL:
                    sheets = Sheets(detail=detail_at(level, 0.5), level=level)
                    sheets.stalk(stalk, (0.0,) * 3, (0.0,) * 3)
                    sides = len(sheets.faces[-1])
                    for ring, p in ((sheets.verts[:sides], stalk.points[0]), (sheets.verts[-sides:], stalk.points[-1])):
                        self.assertLess(math.dist([sum(c) / sides for c in zip(*ring)], p), SAME)
            for petal in potted.petals:
                for level in ALL:
                    sheets = Sheets(level=level)
                    sheets.leaf(petal, lambda *_: (0.2, 0.2, 0.2))
                    self.assertLess(min(math.dist(p, petal.line[0]) for p in sheets.verts), 0.3 * petal.width)


def _off_line(p: tuple[float, float], a: tuple[float, float], b: tuple[float, float]) -> float:
    way = b[0] - a[0], b[1] - a[1]
    t = min(1.0, max(0.0, ((p[0] - a[0]) * way[0] + (p[1] - a[1]) * way[1]) / max(1e-18, way[0] ** 2 + way[1] ** 2)))
    return math.dist(p, (a[0] + t * way[0], a[1] + t * way[1]))


class FlaggedTests(unittest.TestCase):
    """What came apart is found."""

    def test_leaves_that_left_their_stems(self):
        plan = plan_plant(PlantSpec("juniper", 3))
        self.assertIsNone(_stem_problem(plan))
        pieces = plan._pieces

        def slid(leaves: tuple[Leaf, ...], name: str, level: int) -> tuple[tuple[Leaf, ...], Shape]:
            some, shape = pieces(leaves, name, level)
            return tuple(leaf._replace(base=(leaf.base[0], leaf.base[1], leaf.base[2] + 0.15 * (level == 2))) for leaf in some), shape
        object.__setattr__(plan, "_pieces", slid)
        self.assertRegex(_stem_problem(plan), "scale is .* from stem")

    def test_a_large_leaf_whose_stem_is_elsewhere(self):
        plan = plan_plant(PlantSpec("rubber_plant", 3))
        self.assertIsNone(_stem_problem(plan))
        potted = plan.growth.potted
        bud, first, *rest = potted.leaves         # which has no stalk yet
        x, y, z = first.stalk.points[0]
        moved = first._replace(stalk=first.stalk._replace(points=((x + 0.1, y, z), *first.stalk.points[1:])))
        growth = replace(plan.growth, potted=replace(potted, leaves=(bud, moved, *rest)))
        self.assertRegex(_stem_problem(replace(plan, growth=growth)), "leaf 1 is .* from stem")

    def test_bracts_that_left_their_shoots(self):
        plan = plan_plant(PlantSpec("bougainvillea", 3))
        self.assertIsNone(_stem_problem(plan))
        pieces = plan._pieces

        def slid(leaves: tuple[Leaf, ...], name: str, level: int) -> tuple[tuple[Leaf, ...], Shape]:
            some, shape = pieces(leaves, name, level)
            return tuple(leaf._replace(base=(leaf.base[0], leaf.base[1] - 0.3 * (level == 2 and name == "bracts"), leaf.base[2])) for leaf in some), shape
        object.__setattr__(plan, "_pieces", slid)
        self.assertRegex(_stem_problem(plan), "bracts is .* from stem")

    def test_stems_over_the_soil_and_soil_at_another_height(self):
        plan = plan_plant(PlantSpec("rubber_plant", 3))
        self.assertIsNone(_soil_problem(plan))
        wood, parts = plan.wood, plan.parts_at

        def up(mesh: Mesh, by: float) -> Mesh:
            return replace(mesh, verts=tuple((x, y, z + by) for x, y, z in mesh.verts))
        object.__setattr__(plan, "wood", lambda level=0: (up(wood(level)[0], 0.03 * (level == 1)), *wood(level)[1:]))
        self.assertRegex(_soil_problem(plan), "the stems stand .* over the soil at level 1")
        object.__setattr__(plan, "wood", wood)
        for by in (0.01, -0.01):
            object.__setattr__(plan, "parts_at", lambda level, by=by: {"soil": (up(parts(level)["soil"][0], by * (level == 2)), ())})
            self.assertRegex(_soil_problem(plan), "the soil is at another height at level 2")

    def test_a_flower_head_off_its_shoot(self):
        plan = plan_plant(PlantSpec("hydrangea", 3))
        heads, woods = [head.middle for head in plan.growth.heads], [plan.wood(level)[0] for level in ALL]
        self.assertIsNone(_head_problem(heads, woods))
        x, y, z = heads[0]
        self.assertRegex(_head_problem([(x, y, z + 0.01), *heads[1:]], woods), "flower head 0")


if __name__ == "__main__":
    unittest.main()
