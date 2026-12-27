"""What a bed's sidecar says and what its cloths do, measured on the finished meshes, without Blender:

    make test-pure T=tests/pure_beds_measured.py
"""
import math
import unittest
from dataclasses import replace
from functools import lru_cache
from unittest import mock

from core.mesh import Mesh
from families.beds.cloth import Cloth
from families.beds.kinds import COVERS, KINDS
from families.beds.plan import SMALLEST, Plan, plan_bed, plan_to_dict
from families.beds.rules import POKE, bed_problem
from families.beds.seen import FINE, STEP, clear_of, from_front, height, place, seen, through
from families.beds.spec import BedSpec
from families.seats.makers import plan_of
from families.seats.upholstered.pillow import PillowSpec
from tests.sweep import sweep_problems

SOFT = ("sheet", "mattress", "cover", "throw", "pillow")
MOST = 0.035            # how far a throw pillow may be off what it leans on or stands on, or into it, m


def _meshes(plan: Plan, *roles: str) -> list[Mesh]:
    return [m for p in plan.parts if p.role in roles for m in plan.solids[p.name]]


def _through(plan: Plan) -> str | None:
    """A cloth of which something else than its upper face or its hem is met first from straight above."""
    for cloth in plan.cloths:
        over, under = (seen([half], step=FINE) for half in cloth.split(plan.solids[cloth.name][0]))
        far = through(over, under)
        if far > POKE:
            return f"the underside of the {cloth.name} is {far * 1000:.1f} mm over its top"
    return None


def _lying(plan: Plan, doc: dict) -> str | None:
    bed, bare = seen(_meshes(plan, *SOFT)), seen(_meshes(plan, *SOFT[:-1]))
    leans = plan.variants.pillows in ("leaning", "double")
    for at in doc["lie_at"]:
        if at["pillow"] != ("none" if plan.variants.bedding == "bare" else "leans" if leans else "lies"):
            return f"its pillow {at['pillow']}, of {plan.variants.pillows}"
        x, y, z = at["position"]
        if abs(z - height(bare, x, y)) > 0.012:
            return f"someone lies at z = {z}, the bed is {height(bare, x, y):.3f} high there"
        x, y, z = at["head"]
        if not leans and abs(z - height(bed, x, y)) > 0.012:
            return f"a head at z = {z}, what is under it is {height(bed, x, y):.3f} high"
        if leans:           # their pillow is not there yet: the head is as high as one, over the mattress under one
            own = max(_meshes(plan, "pillow"), key=lambda m: -abs(sum(v[0] for v in m.verts) / len(m.verts) - x))
            tall = max(v[0] for v in own.verts) - min(v[0] for v in own.verts)
            if not (0.09 < z - plan.sizes.top < 0.20 and plan.sizes.length / 2 - y < 0.30 and tall > 0.6):
                return f"a head at {at['head']}, not on a pillow that lies"
    return None


def _clearance(plan: Plan, doc: dict) -> str | None:
    """The lowest that is met from the floor up, inside the frame, of what does not stand on the floor itself."""
    (hx, hy), out = plan.bed.half, plan.bed.out
    hung = [m for p in plan.parts if p.role not in SOFT for m in plan.solids[p.name] if min(v[2] for v in m.verts) > 0.02]
    low = min(z for at, (z, _) in seen(hung, below=True, step=FINE).items() for x, y in [place(at, FINE)]
              if abs(x) < hx + out[0] and -hy - out[1] < y < hy)
    said = doc["dimensions"]["clear_height"]
    closed = plan.variants.frame == "storage" or plan.variants.frame != "upholstered" and plan.variants.feet in ("plinth", "skirt")
    if (said == 0.0) != closed or said and abs(said - low) > 0.006:
        return f"a clear height of {said}, {low:.3f} on its meshes"
    return None


def _measured(options: dict) -> str | None:
    plan = plan_bed(BedSpec(**options))
    doc = plan_to_dict(plan)
    top = max(v[2] for m in _meshes(plan, "mattress", "sheet") for v in m.verts)
    if abs(doc["mattress"]["top_height"] - top) > 0.012:
        return f"a top at {doc['mattress']['top_height']}, {top:.3f} on its mesh"
    return _through(plan) or _lying(plan, doc) or _clearance(plan, doc)


@lru_cache(None)
def _pillows(lean: float, wide: float, tall: float) -> list:
    """Throw pillows of the seats family that lean so: the smallest, one between and the largest that go there."""
    found: dict = {}
    for seed in range(60):
        spec = PillowSpec(seed=seed, shape=("square", "round")[seed % 2], edge="plain", pose="leaning", lean=lean)
        plan = plan_of(spec)
        if plan.sizes.width <= wide and plan.sizes.height <= tall:
            found.setdefault(round(plan.sizes.height, 2), plan)
    sizes = sorted(found)
    return [found[k] for k in (sizes[0], sizes[len(sizes) // 2], sizes[-1])]


def _thrown(options: dict) -> str | None:
    """A throw pillow that floats or sinks at a place the sidecar gives, by the meshes of both."""
    plan = plan_bed(BedSpec(**options))
    v, spots = plan.variants, plan_to_dict(plan)["pillow_at"]
    if len(spots) != (0 if v.headboard == v.pillows == "none" else plan.kind.persons):
        return f"{len(spots)} places"
    stands = [m for p in plan.parts for m in plan.solids[p.name]
              if p.role == "pillow" or p.role != "sheet" and p.box[0][1] > 0.0 or p.role == "cover" and v.cover == "coverlet"]
    behind, below = from_front(clear_of(m, 0.0) for m in stands), seen(_meshes(plan, *SOFT[:-1]))
    for spot in spots:
        at, (wide, tall) = spot["position"], spot["largest"]
        if min(wide, tall) < SMALLEST:
            return f"no room at {at}"
        for pillow in _pillows(spot["lean_degrees"], wide, tall):
            mesh = pillow.solids["pillow"][0]
            mesh = replace(mesh, verts=tuple(tuple(a + b for a, b in zip(p, at)) for p in mesh.verts))
            rear = {k: -z for k, (z, _) in seen([replace(mesh, verts=tuple((x, z, -y) for x, y, z in mesh.verts))], below=True, step=FINE).items()}
            back = min(behind[k][0] - y for k, y in rear.items() if k in behind and place(k, FINE)[1] > at[2] + 0.04)
            down = min(z - below[k][0] for k, (z, _) in seen([mesh], below=True, step=STEP).items() if k in below and z < at[2] + 0.03)
            if max(abs(back), abs(down)) > MOST:
                return f"a pillow of {pillow.sizes.height:.2f} m at {at}: {back * 1000:.0f} mm off what it leans on, {down * 1000:.0f} off what it stands on"
    return None


class MeasuredTests(unittest.TestCase):
    def _sweep(self, check, runs: list[dict]) -> None:
        wrong = sweep_problems(check, runs)
        self.assertFalse(wrong, f"{len(wrong)} of {len(runs)}: {wrong[:5]}")

    def test_every_seed_is_as_its_sidecar_says(self):
        self._sweep(_measured, [{"kind": kind, "seed": s, "bedding": ("made", "made", "bare")[s % 3]} for kind in KINDS for s in range(60)])

    def test_every_seed_of_each_cover_keeps_its_underside_down(self):
        self._sweep(_measured, [{"kind": kind, "seed": 100 + s, "cover": cover} for kind in KINDS for cover in COVERS for s in range(12)])

    def test_every_seed_of_a_winged_headboard_says_what_is_clear_under_it(self):
        self._sweep(_measured, [{"seed": s, "headboard": "winged", "bedding": "bare"} for s in (*range(12), 1343)])

    def test_every_seed_has_room_for_a_throw_pillow(self):
        self._sweep(_thrown, [{"kind": kind, "seed": s, "bedding": ("made", "bare")[s % 2]} for kind in KINDS for s in range(60)])

    def test_an_underside_that_runs_straight_across_a_hollow_is_found(self):
        def straight(cloth: Cloth, keep_q: list[int], keep_p: list[int]) -> dict:
            return {(j, i): cloth._faces[0][j][i] for j in keep_q for i in keep_p}
        with mock.patch.object(Cloth, "_lowered", straight):
            plan = plan_bed(BedSpec(seed=0, cover="coverlet"))
            self.assertIn("over its top", _through(plan))
            self.assertIn("comes through itself", str(bed_problem(plan)))

    def test_a_height_is_the_highest_there(self):
        low = Mesh(((0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)), ((0, 1, 2, 3),), ("",))
        high = Mesh(((0, 0, 1), (0.5, 0, 2), (0.5, 1, 2), (0, 1, 1)), ((3, 2, 1, 0),), ("",))
        both = seen([low, high])
        self.assertAlmostEqual(height(both, 0.25, 0.5), 1.5, delta=0.03)
        self.assertEqual(height(both, 0.75, 0.5), 1.0)
        self.assertEqual({up > 0 for _, up in both.values()}, {True, False})    # the second is seen from its inside
        self.assertAlmostEqual(max(abs(up) for _, up in both.values()), 1.0)
        self.assertAlmostEqual(min(abs(up) for _, up in both.values()), math.cos(math.atan(2.0)))
        self.assertAlmostEqual(through(seen([low]), seen([high])), 0.95 * math.cos(math.atan(2.0)), delta=0.05)
        self.assertEqual({z for z, _ in seen([low, high], below=True).values()} & {1.0}, {1.0})
        self.assertTrue(math.isclose(min(z for z, _ in seen([high], below=True).values()), 1.0, abs_tol=0.05))


if __name__ == "__main__":
    unittest.main()
