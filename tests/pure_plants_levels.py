"""The levels of detail of the plants, without Blender: every level is whole, coarser, the same plant in the picture, and as clear of its pot,
its vase, its wall and the ground as level 0 is.

    make test-pure T=tests/pure_plants_levels.py

`levels_problem` (tests/levels.py) is for closed meshes, which neither wood nor leaves are; what it holds is held here, and by the tool itself in
tests/test_plants.py. That a plant's objects meet at every mix of levels is in tests/pure_plants_meeting.py.
"""
import math
import unittest
from dataclasses import replace

from core.levels import LEVELS, Solid, detail_at, extent_of, outline_problem, solid_of
from core.mesh import Mesh, Vec3, face_area, triangles
from core.vegetation.cover import SIDES, WHOLE, cover_problem, tint
from families.plants.climbing.kinds import CLIMBERS
from families.plants.climbing.leaves import extent, kept_clear
from families.plants.climbing.rules import _leaf_problem
from families.plants.climbing.wall import OVERHANG, Wall
from families.plants.kinds import KINDS, Clipped
from families.plants.plan import Plan, plan_plant
from families.plants.potted.broad import COARSER as LARGE
from families.plants.potted.broad import OUTLINES, Sheets, broad
from families.plants.potted.held import hang_of, pot_problem
from families.plants.potted.kinds import POTTED
from families.plants.potted.opening import Opening
from families.plants.shapes import COARSER, SHAPES
from families.plants.spec import PlantSpec
from tests.pure_trees_levels import _broken
from tests.sweep import sweep_problems

ALL = range(len(LEVELS))
SHARES = {1: 0.62, 2: 0.37}     # the most of level 0's triangles that any one plant has: a third and a tenth are the aim for a kind, and small ones,
#                                 whose soil and stems cannot get much plainer, are furthest from it
TINT = 0.012            # the mean colour of an object of leaves or flowers stays this near, of 0 to 1
BARE = 0.12             # bare stems on a wall cover as much of the picture, to this: a tube of three sides is wider from one side than another
FEW = 0.08              # and so do a few flowers, of which each petal and stem shows
IN_WALL = 0.004         # a coarser stem's edge is this far in a ledge at most, m: it is cut straight beside the ledge's corner
IN_VASE = 0.0008        # and a cut one's in what the vase is surely wide, m
RIM = 0.03              # a cut flower is looked at from so far over its vase's mouth, m: under it a stem is as thin as it can be


def _runs(kinds, season_of=lambda k: "summer") -> list[dict]:
    return [{"kind": kind, "seed": 7 * k + seed, "form": form, "season": season_of(k)} for kind in kinds for k, form in enumerate(KINDS[kind].forms) for seed in (0, 100)]


def _clipped() -> list[dict]:
    """Every form at its least and near its greatest size; the longest hedges are only more of the same."""
    runs = []
    for kind, species in KINDS.items():
        if isinstance(species, Clipped):
            for k, (form, size) in enumerate(species.sizes.items()):
                for end, width in enumerate(size.width):
                    high = min(max(size.height[end], size.slender[0] * width), size.slender[1] * width)
                    run = {"kind": kind, "form": form, "width": width, "height": high, "season": ("summer", "winter")[end]}
                    more = {"length": max(size.length[0], 1.4 * width), "ends": ("clipped", "right")[end]} if form == "hedge" else {}
                    runs += [{**run, **more, "seed": seed + k} for seed in ((0, 10, 20, 30) if end == 0 else (40,))]
    return runs


def _climbing() -> list[dict]:
    """Every form in every season, on the seed's own wall; and on small walls with openings close together, over ledges, with little cover and much."""
    runs = [{"kind": kind, "seed": 3 * k + s, "form": form, "season": season} for kind in CLIMBERS for k, form in enumerate(KINDS[kind].forms)
            for s, season in enumerate(("summer", "autumn", "winter"))]
    tight = {"wall": (2.4, 3.2), "openings": ((-0.9, 0.5, -0.2, 1.6), (0.2, 0.0, 0.9, 2.0)), "ledges": ((-1.2, 2.3, 1.2, 2.5, 0.12),)}
    runs += [{"kind": kind, "seed": 40 + s, "cover": cover, **tight} for kind in CLIMBERS for s in (0, 1) for cover in (0.1, 0.9)]
    return runs + [{"kind": kind, "seed": 50, "cover": 0.5, "wall": (6.0, 9.0), "openings": ((-1.0, 3.0, 0.2, 4.6),), "ledges": ((-3.0, 2.0, 3.0, 2.3, 0.3),)}
                   for kind in CLIMBERS]


def _potted(kinds) -> list[dict]:
    """Every form in the least and the greatest opening its species takes, and in one with the narrowest mouth; a row in a long one."""
    runs = []
    for kind in kinds:
        species = POTTED[kind]
        lo, hi = species.takes
        for k, form in enumerate(species.forms):
            runs += [{"kind": kind, "form": form, "seed": 5 + k, "opening": lo}, {"kind": kind, "form": form, "seed": 15 + k, "opening": hi, "opening_shape": "square"},
                     {"kind": kind, "form": form, "seed": 25 + k}, {"kind": kind, "form": form, "seed": 35 + k}]
            if kind != "cut_flowers":
                deep = max(1.3 * lo, species.mouth / 0.75)
                runs += [{"kind": kind, "form": form, "seed": 45 + k + s, "opening": deep, "opening_mouth": species.narrowest(deep), "opening_height": 0.15} for s in (0, 10)]
        if kind == "cut_flowers":
            runs += [{"kind": kind, "seed": 7, "form": form, "opening": 0.15, "depth": 0.35, "neck": 0.05, "neck_height": 0.14} for form in species.forms]
        else:
            runs.append({"kind": kind, "seed": 9, "opening": 0.7, "opening_shape": "long", "opening_depth": 1.2 * lo})
    return runs


def _levels(plan: Plan) -> list[dict[str, tuple[Mesh, list[Vec3]]]]:
    """Each level's objects by role: (mesh, colours)."""
    return [{**({"stems": plan.wood(level)[:2]} if plan.growth.branches else {}), **plan.parts_at(level)} for level in ALL]


def _problem(run: dict) -> str | None:
    """What is wrong with the levels of one plant."""
    plan = plan_plant(PlantSpec(**run))
    levels = _levels(plan)
    counts = [sum(triangles(mesh) for mesh, _ in own.values()) for own in levels]
    for level, own in enumerate(levels):
        if own.keys() != levels[0].keys():
            return f"level {level} has {sorted(own)}, not {sorted(levels[0])}"
        for role, (mesh, colors) in own.items():
            if problem := _broken(mesh, colors) or _place_problem(plan, role, mesh):
                return f"{role} at level {level}: {problem}"
            if level and role in ("leaves", "flowers"):
                tints = [tint(*one[role])[0] for one in (levels[0], own)]
                if max(abs(a - b) for a, b in zip(*tints)) > TINT:
                    return f"{role} at level {level}: of the colour {tints[1]}, not {tints[0]}"
        if level and counts[level] > (SHARES[level] if len(own) > 1 else 0.9) * counts[0]:         # bare stems are all outline
            return f"level {level}: {counts[level]} triangles of {counts[0]}"
        if level and counts[level] >= counts[level - 1]:
            return f"level {level}: {counts[level]} triangles, no fewer than the {counts[level - 1]} of the level before"
    under = plan.dims.below + RIM
    solids = [solid_of([(mesh, under) for mesh, _ in own.values()]) for own in levels]
    if problem := outline_problem(solids, loose=True):
        return str(problem)
    if plan.growth.potted and plan.growth.potted.opening.vase:
        solids = [_over(solid, under + RIM) for solid in solids]
    # along its wall a climber is a thin sheet, of which no one sees more than a strip
    problem = cover_problem(solids, SIDES[::2] if plan.growth.climb else SIDES, _most(plan))
    return problem and str(problem)


def _most(plan: Plan) -> float:
    """How much more or less of the picture a level may cover."""
    if plan.growth.climb and not plan.growth.foliage:
        return BARE
    return FEW if plan.spec.kind == "cut_flowers" else WHOLE


def _over(solid: Solid, height: float) -> Solid:
    """What of it reaches over a height."""
    return solid._replace(triangles=[t for t in solid.triangles if max(solid.points[i][2] for i in t) > height])


def _place_problem(plan: Plan, role: str, mesh: Mesh) -> str | None:
    """Where an object is that it may not be: in the ground, the pot, the vase or the wall, or over an opening."""
    growth = plan.growth
    if growth.potted and role != "soil":
        opening = growth.potted.opening
        if problem := pot_problem(role, mesh, opening, hang_of(plan.spec, opening)):
            return str(problem)
        return _vase_problem(growth.potted.inside, mesh) if opening.vase else None
    if not growth.potted and min(z for _, _, z in mesh.verts) < 0.0:
        return "in the ground"
    return _wall_problem(growth.climb.wall, mesh, role) if growth.climb else None


def _vase_problem(inside: tuple[tuple[float, float], ...], mesh: Mesh) -> str | None:
    for x, y, z in mesh.verts:
        if z > 0.0:
            continue
        k = next((k for k, (at, _) in enumerate(inside) if at > -z - 1e-9), None)
        if k is None:
            return f"through the floor of the vase at z = {z:.3f}"
        (a, wide), (b, other) = inside[max(0, k - 1)], inside[k]
        room = wide + (other - wide) * ((-z - a) / (b - a) if b > a else 0.0)
        if math.hypot(x, y) > room + IN_VASE:
            return f"{math.hypot(x, y) - room:.4f} m into the vase at z = {z:.3f}"
    return None


def _wall_problem(wall: Wall, mesh: Mesh, role: str) -> str | None:
    """Of points along the edges: the leaves' own boxes are looked at in `test_every_level_of_a_climbers_leaves_...`."""
    if max(y for _, y, _ in mesh.verts) > 1e-6:
        return "in the wall"
    if role != "stems" or not (wall.ledges or wall.openings):
        return None
    for i, j in {(min(e), max(e)) for face in mesh.faces for e in zip(face, (*face[1:], face[0]))}:
        a, b = mesh.verts[i], mesh.verts[j]
        steps = math.ceil(math.dist(a, b) / 0.01)
        for k in range(steps + 1):
            x, y, z = (p + (q - p) * k / steps for p, q in zip(a, b))
            if y + wall.under((x, z, x, z)) > IN_WALL and y < -IN_WALL:
                return f"{y + wall.under((x, z, x, z)):.3f} m in a ledge at {x:.2f}, {z:.2f}"
            if wall.over((x, z, x, z)) > OVERHANG:
                return f"over an opening at {x:.2f}, {z:.2f}"
    return None


def _hang_problem(run: dict) -> str | None:
    """A leaf or a bract of a climber's level, by the plan's own rule."""
    plan = plan_plant(PlantSpec(**run))
    climb, depth = plan.growth.climb, plan.spec.species.depth
    parts = [(part.pieces, part.shape) for part in plan.growth.foliage] + ([(climb.bracts, "bracts")] if climb.bracts else [])
    for level in ALL[1:]:
        for pieces, name in parts:
            some, shape = plan._pieces(pieces, name, level)
            if len(some) < 0.97 * COARSER[name][level - 1][1] * len(pieces) - 2:
                return f"level {level}: {len(some)} of {len(pieces)} {name} are left"
            for leaf in some:
                if problem := _leaf_problem(name, leaf, shape, climb.wall, depth):
                    return f"level {level}: {problem}"
    return None


class LevelTests(unittest.TestCase):
    def test_every_level_of_a_clipped_plant_is_whole_and_as_full(self):
        self._sweep(_problem, _clipped())

    def test_every_level_of_a_loose_or_spreading_bush_is_whole_and_as_full(self):
        runs = [{**run, "season": season} for run in _runs(["hydrangea"]) for season in ("summer", "autumn", "winter")] + _runs(["juniper"], lambda k: ("summer", "winter")[k % 2])
        self._sweep(_problem, runs)

    def test_every_level_of_a_climber_is_whole_and_as_full(self):
        self._sweep(_problem, _climbing())

    def test_every_level_of_a_climbers_leaves_keeps_off_its_wall_and_its_openings(self):
        self._sweep(_hang_problem, [run for run in _climbing() if run["kind"] == "bougainvillea" or run.get("season") != "winter"])

    def test_every_level_of_a_potted_plant_is_whole_and_as_full(self):
        self._sweep(_problem, _potted(kind for kind in POTTED if kind not in ("olive", "echeveria", "cut_flowers")))

    def test_every_level_of_an_olive_an_echeveria_and_a_bunch_is_whole_and_as_full(self):
        self._sweep(_problem, _potted(("olive", "echeveria", "cut_flowers")))

    def _sweep(self, check, runs: list[dict]) -> None:
        found = sweep_problems(check, runs, chunk=1)
        self.assertFalse(found, f"{len(found)} of {len(runs)}: " + "\n".join(map(str, found[:8])))


class PieceTests(unittest.TestCase):
    def test_every_shape_has_a_plainer_one_at_each_level(self):
        for shapes, coarser in ((SHAPES, COARSER), (OUTLINES, LARGE)):
            self.assertEqual(set(shapes), set(coarser))
        for name, levels in COARSER.items():
            counts = [len(SHAPES[name].faces), *(len(shape.faces) * share for shape, share in levels)]
            self.assertLess(counts[1], 0.51 * counts[0], name)
            self.assertLess(counts[2], 0.26 * counts[0], name)
            self.assertLessEqual(levels[1][1], levels[0][1], name)      # what level 2 keeps is among what level 1 does

    def test_a_large_leaf_keeps_its_area_its_colour_and_its_foot(self):
        cut = {"cuts": ((3, 4), (4, 5), (5, 4), (4, 7), (5, 5), (7, 6)), "holes": ((0, 0), (1, 0), (1, 1), (0, 0), (0, 1), (0, 0))}

        def paint(_, out: float, along: float) -> Vec3:
            return 0.2 + 0.5 * abs(out), 0.3 + 0.4 * along, 0.9 if out == 0.0 else 0.2
        for name in OUTLINES:
            for more in ({}, *([{"plump": 0.17}] if name in ("sword", "spatula") else []), *([cut] if name == "monstera" else [])):
                leaf = broad(name, (0.0, 0.0, 0.0), (0.0, 1.0, 0.2), (0.0, 0.0, 1.0), 0.3, 0.2, sag=0.5, fold=0.2, curl=0.1, **more)
                seen = []
                for level in ALL:
                    sheets = Sheets(level=level)
                    sheets.leaf(leaf, paint)
                    mesh, colors = sheets.mesh()
                    self.assertIsNone(_broken(mesh, colors), (name, level))
                    seen.append((sum(face_area(mesh, face) for face in mesh.faces), tint(mesh, colors)[0], min(math.dist(p, leaf.line[0]) for p in mesh.verts), triangles(mesh)))
                for area, color, off, count in seen[1:]:
                    self.assertAlmostEqual(area / seen[0][0], 1.0, delta=0.02, msg=name)
                    self.assertLess(max(abs(a - b) for a, b in zip(color, seen[0][1])), 0.02, name)
                    self.assertLess(off, 0.5 * leaf.width, name)
                self.assertGreater(seen[0][3], 1.8 * seen[1][3], name)
                self.assertGreater(seen[1][3], seen[2][3], name)

    def test_a_potted_trunk_is_as_thick_at_every_level(self):
        """By the way round its foot: one that ran to a point from far under its end was drawn half as thick again to make up for that."""
        for kind, seeds in (("olive", (1, 8)), ("rubber_plant", (1, 3)), ("fiddle_leaf_fig", (1, 2))):
            for seed in seeds:
                plan = plan_plant(PlantSpec(kind, seed))
                trunk = replace(plan, growth=replace(plan.growth, branches=plan.growth.branches[:1]))
                wide = []
                for level in ALL:
                    mesh = trunk._wood(detail_at(level, extent_of(plan.wood()[0])))[0]
                    ring = [p for p in mesh.verts if p[2] == 0.0]
                    wide.append(sum(map(math.dist, ring, (*ring[1:], ring[0]))))
                self.assertLess(max(wide) / min(wide), 1.15, (kind, seed, wide))

    def test_what_a_level_draws_is_no_part_of_the_plan(self):
        for kind in ("boxwood", "ivy", "monstera", "cut_flowers"):
            plan, again = (plan_plant(PlantSpec(kind, 3)) for _ in range(2))
            _levels(plan)
            self.assertEqual(plan, again)


class PlaceTests(unittest.TestCase):
    """What larger leaves must not reach is flagged, and kept clear of."""

    def test_a_large_leaf_that_would_lie_in_the_rim_stays_finer(self):
        """Its rib goes over the brim in a bow, which fewer veins would cut through."""
        opening = Opening("round", 0.3, 0.3)
        leaf = broad("elliptic", (0.09, 0.0, 0.02), (1.0, 0.0, 1.5), (-1.0, 0.0, 1.0), 0.42, 0.09, sag=4.0)
        found = []
        for clear in (lambda _: True, lambda own: pot_problem("leaves", own, opening, 0.35) is None):
            sheets = Sheets(level=2, clear=clear)
            sheets.leaf(leaf, lambda *_: (0.2, 0.3, 0.2))
            found.append((pot_problem("leaves", sheets, opening, 0.35), len(sheets.faces)))
        self.assertIn("pot", found[0][0].rule)
        self.assertIsNone(found[1][0])
        self.assertGreater(found[1][1], found[0][1])

    def test_a_larger_leaf_over_an_opening_is_flagged_and_moved_off_it(self):
        plan = plan_plant(PlantSpec("ivy", 2, wall=(3.0, 3.0), openings=((-0.5, 0.8, 0.5, 2.0),), cover=0.8))
        wall, species = plan.growth.climb.wall, plan.spec.species
        shape = COARSER["ivy"][1][0]
        off = 0
        for leaf in plan.growth.foliage[0].pieces:
            larger = leaf._replace(width=1.5 * leaf.width)
            problem = _leaf_problem("ivy", larger, shape, wall, species.depth)
            off += problem is not None and problem.rule == "over an opening"
            clear = kept_clear(larger, shape, species, wall)
            self.assertIsNone(_leaf_problem("ivy", clear, shape, wall, species.depth))
            box, old = extent(clear, shape), extent(larger, shape)
            self.assertLess(max(abs(a - b) for a, b in zip(box, old)), 0.2)
        self.assertGreater(off, 5)

    def test_a_stem_cut_through_a_ledge_or_over_an_opening_is_flagged(self):
        wall = Wall(3.0, 3.0, ((-0.5, 0.8, 0.5, 2.0),), ((-1.5, 2.4, 1.5, 2.6, 0.2),))

        def bar(a: Vec3, b: Vec3) -> Mesh:
            return Mesh((a, b, (b[0], b[1], b[2] + 0.01)), ((0, 1, 2),), ("bark",))
        self.assertIsNone(_wall_problem(wall, bar((1.0, -0.01, 0.1), (1.0, -0.01, 2.3)), "stems"))
        self.assertRegex(_wall_problem(wall, bar((1.0, -0.01, 2.2), (1.0, -0.21, 2.45)), "stems"), "in a ledge")
        self.assertRegex(_wall_problem(wall, bar((-0.6, -0.01, 1.5), (0.0, -0.01, 2.1)), "stems"), "over an opening")
        self.assertRegex(_wall_problem(wall, bar((1.0, 0.01, 0.1), (1.0, -0.01, 2.3)), "stems"), "in the wall")

    def test_a_bunch_drawn_too_wide_for_its_vase_is_flagged(self):
        plan = plan_plant(PlantSpec("cut_flowers", 3, form="roses", opening=0.12, depth=0.25))
        mesh = plan.leaves(2)[0]
        inside = plan.growth.potted.inside
        self.assertIsNone(_vase_problem(inside, mesh))
        wide = replace(mesh, verts=tuple((1.3 * x, 1.3 * y, z) for x, y, z in mesh.verts))
        self.assertRegex(_vase_problem(inside, wide), "into the vase")


if __name__ == "__main__":
    unittest.main()
