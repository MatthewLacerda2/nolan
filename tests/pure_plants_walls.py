"""Tests for climbers on the walls of real buildings, without Blender: `wall_of`, and the growths on it held against the building's own
parts. Run with plain Python:

    make test-pure T=tests/pure_plants_walls.py
"""
import functools
import json
import math
import random
import unittest
from collections import Counter
from collections.abc import Iterator

from core.mesh import bounds, lerp
from families.buildings.face import FACES, NORMAL_AXIS, U_AXIS
from families.buildings.plan import Plan as House
from families.buildings.plan import plan_building
from families.buildings.plan import plan_to_dict as building_sidecar
from families.buildings.spec import BuildingSpec
from families.buildings.styles import STYLES
from families.plants.climbing.kinds import CLIMBERS
from families.plants.climbing.leaves import extent
from families.plants.climbing.wall import AIR, GROWN_OVER, MOST_OPENINGS, Wall, wall_of
from families.plants.plan import Plan, plan_plant
from families.plants.rules import plant_problem
from families.plants.shapes import SHAPES
from families.plants.spec import PlantSpec
from tests.sweep import sweep_problems

ROWS = [name for name, style in STYLES.items() if style.layout == "row"]
KINDS = tuple(CLIMBERS)
CELL = 0.25
CORNER = {"back": "full", "left": "full", "right": "plain"}


@functools.lru_cache(maxsize=4)
def house_of(archetype: str, seed: int) -> tuple[House, dict]:
    """A house of a drawn size, one in three of them on a corner, and its sidecar as a file has it."""
    dice = random.Random(seed)
    levels = CORNER if seed % 3 == 0 else {}
    plan = plan_building(BuildingSpec(archetype, dice.choice((5.0, 6.5, 7.5, 9.0, 12.0)), dice.choice((8.0, 14.0)),
                                      dice.choice((1, 3, 4, 5, 6)), seed, **levels))
    return plan, json.loads(json.dumps(building_sidecar(plan)))


def grown(wall: Wall, kind: str, seed: int, **options) -> Plan:
    return plan_plant(PlantSpec(kind, seed, wall=(wall.width, wall.height), openings=wall.openings, ledges=wall.ledges, **options))


def parts_on(house: House, face: str) -> dict[tuple[int, int], list]:
    """The building's own boxes, quads and solids that stand out of a face, and its openings, by the cells of the wall they are in: x0, z0,
    x1, z1 as seen from outside, how far out, and what it is."""
    across, along = NORMAL_AXIS[face], U_AXIS[face]
    turn, half = -1.0 if face in ("back", "left") else 1.0, (house.spec.width / 2, house.spec.depth / 2)[across]
    boxes = [(b.lo, b.hi, b.tag or b.role) for b in house.parts]
    boxes += [(tuple(map(min, *q.pts)), tuple(map(max, *q.pts)), q.tag or q.role) for q in house.quads]
    boxes += [(*bounds([s.mesh]), s.tag) for s in house.solids]
    found = [(lo[along], lo[2], hi[along], hi[2], (-lo[across] if face in ("front", "left") else hi[across]) - half, tag) for lo, hi, tag in boxes]
    found = [part for part in found if part[4] > 1e-6]
    found += [(o.u0, o.z0, o.u1, o.z1, math.inf, o.kind) for o in house.openings if o.face == face]
    cells: dict[tuple[int, int], list] = {}
    for u0, z0, u1, z1, out, tag in found:
        x0, x1 = sorted((turn * u0, turn * u1))
        for i in range(math.floor(x0 / CELL), math.floor(x1 / CELL) + 1):
            for j in range(math.floor(z0 / CELL), math.floor(z1 / CELL) + 1):
                cells.setdefault((i, j), []).append((x0, z0, x1, z1, out, tag))
    return cells


def boxes_of(plan: Plan) -> Iterator[tuple[str, float, float, float, float, float]]:
    """What a growth fills: x0, z0, x1, z1 and the nearest it comes to the wall, for each leaf and each centimetre of stem."""
    pieces = [(part.shape, leaf) for part in plan.growth.foliage for leaf in part.pieces]
    for shape, leaf in (*pieces, *(("bracts", leaf) for leaf in plan.growth.climb.bracts)):
        box = extent(leaf, SHAPES[shape])
        yield shape, box.x0, box.z0, box.x1, box.z1, box.y1
    for branch in plan.growth.branches:
        for a, b, wide, thin in zip(branch.points, branch.points[1:], branch.radii, branch.radii[1:]):
            count = math.ceil(math.dist(a, b) / 0.01)
            for k in range(count + 1):
                (x, y, z), r = lerp(a, b, k / count), wide + (thin - wide) * k / count
                yield "stem", x - r, z - r, x + r, z + r, y + r


def into_building(plan: Plan, parts: dict) -> str | None:
    """The first leaf or piece of stem that goes into a part of the building, or is before one of its openings."""
    for name, x0, z0, x1, z1, near in boxes_of(plan):
        for i in range(math.floor(x0 / CELL), math.floor(x1 / CELL) + 1):
            for j in range(math.floor(z0 / CELL), math.floor(z1 / CELL) + 1):
                for a, b, c, d, out, tag in parts.get((i, j), ()):
                    if x0 < c - 1e-4 and a < x1 - 1e-4 and z0 < d - 1e-4 and b < z1 - 1e-4 and near > 1e-4 - out:
                        return f"a {name} at {x0:.2f}, {z0:.2f} goes {near + out:.3f} m into its {tag}"
    return None


def _problem(kwargs: dict) -> str | None:
    archetype, seed, face = kwargs["archetype"], kwargs["seed"], kwargs["face"]
    house, sidecar = house_of(archetype, seed)
    wall = wall_of(sidecar, face)
    plan = grown(wall, KINDS[seed % 3], seed, season=("summer", "winter")[seed // 3 % 2])
    problem = plant_problem(plan)
    if problem:
        return str(problem)
    if plan.growth.climb.taken and max(z for _, z in plan.growth.climb.taken) > house.tiers[-1].hi[2] - AIR:
        return "it goes over the roof"
    return into_building(plan, parts_on(house, face))


class SweepTests(unittest.TestCase):
    def _sweep(self, faces: tuple[str, ...], seeds: range) -> None:
        runs = [{"archetype": a, "seed": s, "face": face} for a in ROWS for s in seeds for face in faces]
        found = sweep_problems(_problem, runs, chunk=2)
        self.assertFalse(found, f"{len(found)} of {len(runs)}: {found[:5]}")

    def test_every_seed_of_a_front_keeps_clear_of_the_building(self):
        """Its door's stone, stoop, fire escape, signs, awnings and windows."""
        self._sweep(("front",), range(24))

    def test_every_seed_of_the_other_faces_keeps_clear_of_the_building(self):
        self._sweep(("back", "left", "right"), range(100, 106))


class WallTests(unittest.TestCase):
    def test_a_growth_through_a_part_is_found(self):
        """The check of the sweeps, on the bare openings alone: the stone, the escape and the signs are in the way."""
        found = Counter()
        for archetype, seed in (("brownstone", 5), ("tenement", 3), ("storefront", 1)):
            house, sidecar = house_of(archetype, seed)
            bare = {**sidecar, "fittings": []}
            wall = wall_of(bare, "front")
            problem = into_building(grown(wall, "ivy", 1, cover=0.9), parts_on(house, "front"))
            found[problem and problem.rpartition(" ")[2]] += 1
        self.assertNotIn(None, found)

    def test_the_walls_of_row_buildings_can_be_climbed(self):
        """Of some hundred walls one or two at the most have no foot: a stoop from side to side, windows down to the pavement."""
        most, refused = 0, []
        for archetype in ROWS:
            for seed in range(200, 260):
                for face in FACES:
                    try:
                        most = max(most, len(wall_of(house_of(archetype, seed)[1], face).openings))
                    except ValueError as err:
                        self.assertRegex(str(err), f"the {face} of this {archetype}: the opening .* no wall at the ground")
                        refused.append((archetype, seed, face))
        self.assertLess(len(refused), 8, refused)
        self.assertGreater(most, 0.6 * MOST_OPENINGS)

    def test_a_tower_is_refused_by_name(self):
        for archetype, style in STYLES.items():
            if style.layout != "row":
                doc = building_sidecar(plan_building(BuildingSpec(archetype, 24.0, 24.0, 20, 1)))
                with self.assertRaisesRegex(ValueError, f"front of this {archetype}"):
                    wall_of(doc)

    def test_a_face_without_a_foot_is_refused_by_name(self):
        _, sidecar = house_of("brownstone", 1)
        shut = {"kind": "door", "face": "back", "u0": -9.0, "u1": 9.0, "z0": 0.0, "z1": 2.0}
        with self.assertRaisesRegex(ValueError, "back of this brownstone.*root by"):
            wall_of({**sidecar, "openings": [shut]}, "back")

    def test_it_stops_under_the_cornice(self):
        for archetype in ROWS:
            house, sidecar = house_of(archetype, 1)
            top = min(15.0, house.tiers[-1].hi[2] - AIR)
            self.assertAlmostEqual(wall_of(sidecar).height, top, places=3)
        self.assertEqual(wall_of(sidecar, height=2.5).height, 2.5)

    def test_a_building_has_what_a_wall_asks_it_for(self):
        """The kinds of fitting that `wall_of` names, and those the sweeps are there for."""
        kinds = {f["kind"] for archetype in ROWS for seed in range(30) for f in house_of(archetype, seed)[1]["fittings"]}
        self.assertLessEqual({*GROWN_OVER, "escape", "sign", "awning", "surround", "stoop", "dressing"}, kinds)

    def test_a_back_wall_is_seen_from_outside(self):
        """Turned to stand on the building's back, the growth's openings are the building's."""
        _, house = house_of("brownstone", 1)
        for face, side in (("front", 1.0), ("back", -1.0), ("left", -1.0), ("right", 1.0)):
            box = {"face": face, "u0": 1.0, "u1": 2.0, "z0": 1.0, "z1": 2.0}
            wall = wall_of({**house, "openings": [{**box, "kind": "window"}], "fittings": [{**box, "kind": "course", "z0": 3.0, "z1": 3.1, "out": 0.1}]}, face)
            low, high = (1.0, 2.0) if side > 0 else (-2.0, -1.0)
            self.assertEqual(wall.openings, ((low - AIR, 1.0 - AIR, high + AIR, 2.0 + AIR),))
            self.assertEqual(wall.ledges, ((low, 3.0, high, 3.1, 0.1),))


if __name__ == "__main__":
    unittest.main()
