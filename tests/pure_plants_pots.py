"""Plants in the planters and vases of `families/vessels`, both at each level of detail against each other at each level, without Blender.

    make test-pure T=tests/pure_plants_pots.py

The pot is measured as it is made at its level: a coarser one has fewer sides, which come in between their corners. tests/pure_plants_potted.py
has both at level 0.
"""
import math
import unittest

from core.levels import LEVELS, detail_at, extent_of
from core.mesh import FULL, Mesh
from families.plants.kinds import KINDS
from families.plants.plan import plan_plant
from families.plants.potted.kinds import POTTED
from families.plants.potted.opening import SKIRT, Opening, soil_mesh
from families.plants.spec import spec_for
from families.vessels.pot import PotPlan, plan_pot, pot_to_dict
from families.vessels.pots import PLANTERS
from families.vessels.spec import VesselSpec
from tests.pure_plants_potted import WIDEST, Wall, size_of, through_problem
from tests.sweep import sweep_problems

ALL = range(len(LEVELS))
AROUND = 720            # directions from the middle that a wall and the soil in it are compared along
SAME = 1e-5             # m
THIN = ("metal", "coated")
# round pots of bare metal, the thinnest wall there is: the seeds that come nearest to openings of 0.12, 0.30, 0.36, 0.42 and 0.52 m
ROUND = (40, 20, 27, 35, 11)

Ring = tuple[list[float], list[float]]      # the nearest and the farthest that something is along each direction, m; far and 0 where nothing is


def _ring(pieces) -> Ring:
    """Of pieces of line, each two points seen from above."""
    near, far, step = [math.inf] * AROUND, [0.0] * AROUND, 2 * math.pi / AROUND
    for a, b in pieces:
        turn = a[0] * b[1] - a[1] * b[0]
        if abs(turn) < 1e-14:
            continue
        if turn < 0.0:
            a, b = b, a
        first, last = (math.atan2(y, x) / step for x, y in (a, b))
        last += AROUND * (last < first)
        dx, dy = b[0] - a[0], b[1] - a[1]
        for k in range(math.ceil(first - 1e-9), math.floor(last + 1e-9) + 1):
            r = abs(turn) / (math.cos(k * step) * dy - math.sin(k * step) * dx)
            near[k % AROUND], far[k % AROUND] = min(near[k % AROUND], r), max(far[k % AROUND], r)
    return near, far


def _cut(mesh: Mesh, z: float) -> Ring:
    """A mesh where a level plane cuts it."""
    z += 1.3e-6             # beside its points
    out = []
    for face in mesh.faces:
        corners = [mesh.verts[i] for i in face]
        if min(p[2] for p in corners) < z < max(p[2] for p in corners):
            for one, two in zip(corners[1:], corners[2:]):
                ends = [tuple(a + (b - a) * (z - p[2]) / (q[2] - p[2]) for a, b in zip(p[:2], q)) for p, q in ((corners[0], one), (one, two), (two, corners[0]))
                        if (p[2] < z) != (q[2] < z)]
                out += [ends] if ends else []
    return _ring(out)


def _edges(soil: Mesh) -> list[list[float]]:
    """How far out the soil's edge is along each direction, and the end of its side under that."""
    low = min(z for _, _, z in soil.verts)
    sides = sum(z < low + SAME for _, _, z in soil.verts)
    rings = soil.verts[-2 * sides:-sides], soil.verts[-sides:]
    return [_ring((p[:2], q[:2]) for p, q in zip(ring, (*ring[1:], ring[0])))[1] for ring in rings]


def _soils(opening: Opening) -> list[Mesh]:
    full = soil_mesh(opening, 1)[0]
    return [soil_mesh(opening, 1, detail_at(level, extent_of(full)) if level else FULL)[0] for level in ALL]


def _soil_problem(pot: PotPlan, soils: list[Mesh]) -> str | None:
    """Soil that is seen from outside, or a gap beside it that is not there at level 0. The sidecar does not say how round the corners of a square or a long pot are, so
    that even at level 0 the soil's may stand out of a thin one: there a coarser level's go no farther than that one's."""
    height = pot.opening.height - pot.rest_height
    walls = []
    for level in ALL:
        mesh = pot.mesh(detail_at(level, size_of(pot)))
        walls.append([_cut(mesh, height - down) for down in (0.0, SKIRT)])
    edges = [_edges(soil) for soil in soils]
    boxy = pot.opening.shape != "round"
    for level, own in enumerate(edges):
        if (off := max(abs(a - b) for a, b in zip(own[0], edges[0][0]))) > SAME:
            return f"the soil's edge at level {level} is {off * 1000:.1f} mm off level 0's"
        for other, wall in enumerate(walls):
            for part, soil, full, (_, outside) in zip(("edge", "side"), own, edges[0], wall):
                if part == "side" and not level:        # that of level 0 is seen through a thin bowl's
                    continue
                out = max(r - (max(most, r0) if boxy else most) for r, r0, most in zip(soil, full, outside))
                if out > SAME:
                    return f"the soil's {part} at level {level} is {out * 1000:.1f} mm out of the pot at level {other}"
    return None


def _problem(run: tuple) -> str | None:
    """`run`: the species, its form if not its seed's, the plant's seed, and the pot's spec."""
    kind, form, seed, stood = run
    pot = plan_pot(stood)
    told = pot_to_dict(pot)["opening"]
    try:
        plan = plan_plant(spec_for(kind, seed, told, form=form))
    except ValueError:
        return None             # it does not grow in this one: tests/pure_plants_potted.py
    walls = [Wall(pot, level) for level in ALL]
    for level in ALL:
        for other, wall in enumerate(walls):
            if (level or other) and (problem := through_problem(plan, wall, level)):
                return f"at level {level}, the pot at {other}: {problem}"
    return None if plan.growth.potted.opening.vase else _soil_problem(pot, [plan.parts_at(level)["soil"][0] for level in ALL])


def _filled(stood: VesselSpec) -> str | None:
    """The same of a pot with its soil alone."""
    pot = plan_pot(stood)
    told = pot_to_dict(pot)["opening"]
    return _soil_problem(pot, _soils(Opening(told["shape"], told["width"], told["depth"], mouth=told["mouth"])))


class PotTests(unittest.TestCase):
    def test_every_level_of_the_soil_is_inside_every_level_of_every_sort_of_pot(self):
        """Each form in each of its materials, those with thin walls more often."""
        runs = [VesselSpec("planter", seed, form=form, material=material) for form, row in PLANTERS.items() for material in row.materials
                for seed in range(30 if material in THIN else 6)]
        wide = [plan_pot(run).opening.depth for run in runs if run.material == "metal"]
        self.assertLess(min(wide), 0.125)
        self.assertGreater(max(wide), 0.55)
        self._holds(_filled, runs)

    def test_every_level_of_a_plant_is_inside_every_level_of_a_thin_round_pot(self):
        self._holds(_problem, [(kind, None, k, VesselSpec("planter", seed, form="cylinder", material="metal")) for kind in POTTED if kind != "cut_flowers"
                               for k, seed in enumerate(ROUND)])

    def test_every_level_of_a_plant_is_inside_every_level_of_the_widest_and_the_narrowest_pots(self):
        self._holds(_problem, [(kind, form, k, VesselSpec("planter", WIDEST[(j + 5 * k) % len(WIDEST)])) for kind in POTTED if kind != "cut_flowers"
                               for j, form in enumerate(KINDS[kind].forms) for k in range(2)])

    def test_every_level_of_a_bunch_is_inside_every_level_of_its_vase(self):
        self._holds(_problem, [("cut_flowers", form, seed, VesselSpec("vase", 10 * k + seed)) for k, form in enumerate(KINDS["cut_flowers"].forms) for seed in range(8)])

    def _holds(self, check, runs: list) -> None:
        found = sweep_problems(check, runs, chunk=1)
        self.assertFalse(found, f"{len(found)} of {len(runs)}: " + "\n".join(map(str, found[:8])))

    def test_soil_out_of_its_pot_or_short_of_its_wall_is_flagged(self):
        pot = plan_pot(VesselSpec("planter", ROUND[-1], form="cylinder", material="metal"))
        full, *coarse = _soils(Opening("round", pot.opening.width, pot.opening.depth))
        self.assertIsNone(_soil_problem(pot, [full, *coarse]))

        def wider(soil: Mesh, by: float) -> Mesh:
            return Mesh(tuple((by * x, by * y, z) for x, y, z in soil.verts), soil.faces, soil.roles, soil.uvs)
        for by in (0.99, 1.02):
            self.assertRegex(_soil_problem(pot, [full, coarse[0], wider(coarse[1], by)]), "edge at level 2 is .* off level 0's")
        self.assertRegex(_soil_problem(pot, [wider(soil, 1.02) for soil in (full, *coarse)]), "edge at level 0 is .* out of the pot")

    def test_a_coarser_pots_flat_side_is_found_where_it_is(self):
        pot = plan_pot(VesselSpec("planter", ROUND[-1], form="cylinder", material="metal"))
        fine, coarse = Wall(pot), Wall(pot, 2)
        half, up, turn = pot.opening.width / 2, pot.opening.height, math.pi / 2 + math.pi / coarse.chords
        p = ((half - 0.0004) * math.cos(turn), (half - 0.0004) * math.sin(turn), up)
        self.assertLess(fine.deep(p), 0.0)
        self.assertGreater(coarse.deep(p), 0.0)


if __name__ == "__main__":
    unittest.main()
