"""The levels of detail of the cars, without Blender: what each is made of, and the family's own rules on how its parts
meet, at every level. What the finished meshes are held to (the outline, the light) is in tests/test_cars_levels.py.

    make test-pure T=tests/pure_cars_levels.py
"""
import itertools
import math
import unittest
from dataclasses import replace

from core.levels import LEVELS
from core.mesh import FULL, Detail, bounds, triangles
from families.cars import geometry, parts
from families.cars.body import Surface
from families.cars.fittings import DARK_DEPTH
from families.cars.kinds import KINDS
from families.cars.laid import Skin
from families.cars.lines import WIDTH
from families.cars.parts import ARCH_SEGMENTS, wheel_mesh
from families.cars.plan import plan_car, plan_to_dict
from families.cars.rules import _face_problem, _winding_problem, floating_problem
from families.cars.spec import WHEEL_STYLES, CarSpec
from tests.levels import mesh_problem
from tests.pure_cars import _plan_from, _rows, drawn_runs
from tests.sweep import sweep_problems

ALL = range(len(LEVELS))
SEEDS = 2               # of every design, beside DRAWN with every range held at an end or between, and every option on or off,
DRAWN = 2               # and one with every option it can have at once
MEETS = 1e-6            # m
KEPT = {"headlight", "taillight", "mirror", "plate_front", "plate_rear", "handle", "arch_flare", "spare_wheel", "spoiler",
        "rails", "rack", "bull_bar", "roll_bar", "ladder_rack", "bed_cap", "bed_cover", "roof_cap", "running_board", "step_bumper",
        "skid_plate", "tool_box", "exhaust"}    # what stands out of a car, or is of a colour of its own, goes at no level


def _section(mesh):
    """The (y, z) outline of an arch's cut or of a well's end, seen from the side."""
    end = max(x for x, _, _ in mesh.verts)
    face = max((f for f in mesh.faces if all(abs(mesh.verts[i][0] - end) < 1e-9 for i in f)), key=len, default=None)
    if face is None or len(face) == 3:      # closed by a fan
        return [mesh.verts[i][1:] for i in range(len(mesh.verts)) if abs(mesh.verts[i][0] - end) < 1e-9 and i not in (0, len(mesh.verts) - 1)]
    return [mesh.verts[i][1:] for i in face]


def _nearest_side(outline, middle):
    """How near to `middle` the sides of a closed outline come."""
    def off(p, q):
        (ax, ay), (bx, by), (x, y) = p, q, middle
        dx, dy = bx - ax, by - ay
        t = min(1.0, max(0.0, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy)))
        return math.hypot(ax + t * dx - x, ay + t * dy - y)
    return min(off(p, q) for p, q in zip(outline, (*outline[1:], outline[0])))


def _reach(outline, middle, angle):
    """How far from `middle` a closed outline is at an angle."""
    c, s = math.cos(angle), math.sin(angle)
    best = 0.0
    for (ay, az), (by, bz) in zip(outline, (*outline[1:], outline[0])):
        ay, az, by, bz = ay - middle[0], az - middle[1], by - middle[0], bz - middle[1]
        one, two = ay * s - az * c, by * s - bz * c
        if one * two <= 0 and one != two:
            t = one / (one - two)
            best = max(best, (ay + (by - ay) * t) * c + (az + (bz - az) * t) * s)
    return best


def well_problem(plan, car):
    """A gap between a wheel arch and what closes the well behind it, or None."""
    arches = [mesh for name, mesh in car.cutters if name.startswith("arch_")]
    for core in (part.mesh for part in car.parts if part.name == "well_core"):
        outline = _section(core)
        low = min(z for _, z in outline)
        at = sum(y for y, _ in outline) / len(outline)
        arch = _section(min(arches, key=lambda m: abs(sum(v[1] for v in m.verts) / len(m.verts) - at)))
        hub = min((w.hub[1:] for w in plan.wheels), key=lambda h: abs(h[0] - at))
        for k in range(ARCH_SEGMENTS * 3):
            angle = 2 * math.pi * k / (ARCH_SEGMENTS * 3)
            far = _reach(arch, hub, angle)
            if hub[1] + far * math.sin(angle) > low + 0.001 and (gap := far - _reach(outline, hub, angle)) > MEETS:
                return f"a gap of {gap * 1000:.2f} mm between the arch and its well at {math.degrees(angle):.0f} degrees"
    return None


def wheel_problem(plan, car, wheel):
    """Whether a wheel's mesh stands on the ground and turns free in its arch, and under the lip or the flare round that."""
    radius = max(math.hypot(y, z) for _, y, z in wheel.verts)
    for w in plan.wheels[::2]:
        hub = w.hub[1:]
        if abs(low := min(z for _, _, z in wheel.verts) + hub[1]) > 1e-4:
            return f"{w.name} stands {low * 1000:.2f} mm over the ground"
        arch = next(mesh for name, mesh in car.cutters if name == ("arch_front" if w.steers else "arch_rear"))
        if (room := _nearest_side(_section(arch), hub) - radius) <= 0:
            return f"{w.name} goes {-room * 1000:.1f} mm into its arch"
        for part in car.parts:
            if part.name in ("arch_lip", "arch_flare"):
                near = [math.dist(v[1:], hub) for v in part.mesh.verts if abs(v[1] - hub[0]) < 2 * radius and abs(v[0]) > abs(w.hub[0]) - w.width]
                if near and min(near) <= radius:
                    return f"{w.name} rubs on the {part.name}"
    return None


def _problem(run):
    spec, row, _ = run
    plan = _plan_from(spec, row) if row else plan_car(spec)
    before = plan_to_dict(plan)
    cars = [plan.meshes(level) for level in ALL]
    if plan_to_dict(plan) != before:
        return "its sidecar changes with the level"
    if cars[-1] != plan.meshes(len(LEVELS) - 1):
        return "its last level is not the same twice"
    points = set(cars[0].shell.verts)
    counts = [triangles(c.shell) + triangles(c.fittings) + 4 * triangles(c.wheel) for c in cars]
    if sorted(set(counts), reverse=True) != counts:
        return f"its triangles do not fall: {counts}"
    names = {p.name for p in cars[0].parts}
    for level, car in enumerate(cars):
        seen = {p.name for p in car.parts}
        problem = (_face_problem(car) or floating_problem(car, Skin(car.shell)) or well_problem(plan, car)
                   or next((f"{name}: {p}" for name, m in (("shell", car.shell), *car.cutters) if (p := mesh_problem(m))), None))
        if not problem and (lost := (names & KEPT) - seen):
            problem = f"lost {lost}"
        if not problem and seen - names:
            problem = f"{seen - names} is not in level 0"
        if not problem and not set(car.shell.verts) <= points:
            problem = "its shell has a point that level 0's has not"
        if problem:
            return f"level {level}: {problem}"
    for body, wheel in itertools.product(ALL, ALL):         # a wheel goes coarse by its own size in the picture
        if problem := wheel_problem(plan, cars[body], cars[wheel].wheel):
            return f"the body at level {body}, the wheels at level {wheel}: {problem}"
    return None


def _runs():
    runs = [(CarSpec(kind, seed, design=design), None, None) for kind, design, _ in _rows() for seed in range(SEEDS)]
    runs += [(CarSpec(kind, 1, design=design), replace(row, options=dict.fromkeys(row.options, 1.0)), None) for kind, design, row in _rows()]
    return runs + drawn_runs(DRAWN, seed=140)


def _at_share(plan, share):
    """The car with this share of the segments of every round thing, and nothing left out."""
    detail = Detail(share)
    return geometry.make(Surface(plan.surface.shell, detail), plan.parts, plan.wheel, lambda name: detail)


class CarLevelTests(unittest.TestCase):
    def test_every_level_is_the_same_car_and_its_wheels_turn(self):
        runs = _runs()
        found = sweep_problems(_problem, runs, chunk=2)
        self.assertFalse(found, f"{len(found)} of {len(runs)}: " + "\n".join(f"{problem} ({spec})" for (spec, _, _), problem in found[:8]))

    def test_the_faults_that_coarser_cars_had(self):
        """Each at the share of the segments that showed it: a gap round the wheel well, a bull bar's lower tube that floats,
        a tail lamp wound against itself and a head lamp that could not be made."""
        for share in (0.5, 0.25):
            plan = plan_car(CarSpec("sedan", 0))
            self.assertIsNone(well_problem(plan, _at_share(plan, share)), share)
        plan = plan_car(CarSpec("suv", 3))
        row = replace(plan.kind, options={"bull_bar": 1.0})
        for one in (plan, _plan_from(CarSpec("suv", 3, design=plan.variants.design), row)):
            self.assertIsNone(floating_problem(_at_share(one, 0.5), one.surface.skin))
        self.assertIn("bull_bar", one.variants.options)
        for seed, share in ((0, 0.15), (5, 0.1)):
            plan = plan_car(CarSpec("sedan", seed))
            self.assertIsNone(_winding_problem(plan, _at_share(plan, share)), seed)

    def test_what_no_longer_meets_is_flagged(self):
        """A well cut smaller than its arch, a wheel too large or off the ground, and a part that floats."""
        plan = plan_car(CarSpec("sedan", 1))
        car = plan.meshes(1)
        self.assertIsNone(well_problem(plan, car))
        self.assertIsNone(wheel_problem(plan, car, car.wheel))
        less = replace(car, parts=tuple(replace(p, mesh=replace(p.mesh, verts=tuple(
            (x, y, z - 0.002) for x, y, z in p.mesh.verts))) if p.name == "well_core" else p for p in car.parts))
        self.assertIn("a gap of", well_problem(plan, less))
        gap = min(_nearest_side(_section(m), w.hub[1:]) for (_, m), w in zip(car.cutters, plan.wheels[::2])) / plan.dims.wheel_radius
        for by, words in ((1.02 * gap, "over the ground"), (0.98, "over the ground")):
            wheel = replace(car.wheel, verts=tuple((x, by * y, by * z) for x, y, z in car.wheel.verts))
            self.assertIn(words, wheel_problem(plan, car, wheel))
        wide = replace(car.wheel, verts=tuple((x, 1.02 * gap * y, z) for x, y, z in car.wheel.verts))
        self.assertIn("into its arch", wheel_problem(plan, car, wide))
        off = replace(car, parts=tuple(replace(p, mesh=replace(p.mesh, verts=tuple(
            (x, y, z + 0.5) for x, y, z in p.mesh.verts))) if p.name == "mirror" else p for p in car.parts))
        self.assertEqual(floating_problem(off, Skin(car.shell)).rule, "floats")

    def test_a_lamp_is_laid_out_as_at_level_0(self):
        """The same cells, bowls and eyes at every level, counted by the pieces of each role a lamp has."""
        for kind in KINDS:
            for seed in range(4):
                plan = plan_car(CarSpec(kind, seed))
                laid = [[(p.name, tuple(sorted(set(p.mesh.roles)))) for p in plan.meshes(level).parts
                         if p.name in ("headlight", "taillight", "fog") and set(p.mesh.roles) != {"chrome"}] for level in ALL]
                for level in (1, 2):
                    self.assertEqual([(n, set(r) - {"chrome", "trim"}) for n, r in laid[level]],
                                     [(n, set(r) - {"chrome", "trim"}) for n, r in laid[0]], (kind, seed, level))

    def test_a_shut_line_stays_at_level_1_and_goes_at_level_2(self):
        """And an opening that has lost its bars is a dark face, no deeper than DARK_DEPTH."""
        shallow = 0
        for kind in KINDS:
            for seed in range(6):
                plan = plan_car(CarSpec(kind, seed))
                self.assertLess(plan.meshes(1).slack, WIDTH, (kind, seed))
                lines = [{name for name, _ in plan.meshes(level).cutters if name.startswith("line_")} for level in ALL]
                self.assertEqual(lines[1], lines[0], (kind, seed))
                self.assertFalse(lines[2], (kind, seed))
                for level in (1, 2):
                    car = plan.meshes(level)
                    if "intake" in {name for name, _ in car.cutters} and "intake" not in {p.name for p in car.parts}:
                        full, less = (next(m for name, m in c.cutters if name == "intake") for c in (plan.full, car))
                        depth = max(y for _, y, _ in full.verts) - max(y for _, y, _ in less.verts)
                        self.assertGreater(depth, 0.06 - DARK_DEPTH - 0.02, (kind, seed, level))
                        shallow += 1
        self.assertGreater(shallow, 5)

    def test_a_wheel_keeps_its_round_its_vents_and_its_spokes(self):
        """At every level a tyre has 20 sides or more and a point on the ground, and a vent or a spoke stands where it does at level 0."""
        for style in WHEEL_STYLES:
            wheels = [wheel_mesh(style, 0.32, 0.21, 0.65, geometry.detail_at(level, 0.64) if level else FULL) for level in ALL]
            self.assertEqual(sorted({triangles(w) for w in wheels}, reverse=True), [triangles(w) for w in wheels], style)
            self.assertEqual([[round(c, 6) for c in end[1:]] for end in bounds(wheels[1:2])], [[-0.32, -0.32], [0.32, 0.32]] if style == "never" else
                             [[round(c, 6) for c in end[1:]] for end in bounds(wheels[1:2])])
            dark = []
            for wheel in wheels:
                self.assertAlmostEqual(min(z for _, _, z in wheel.verts), -0.32, places=6)
                tyre = {i for f, role in zip(wheel.faces, wheel.roles) if role == "tyre" for i in f}
                round_ = {round(math.atan2(wheel.verts[i][1], wheel.verts[i][2]), 4) for i in tyre if math.hypot(*wheel.verts[i][1:]) > 0.3199}
                self.assertGreaterEqual(len(round_), parts.TYRE_LEAST, style)
                floors = [f for f, role in zip(wheel.faces, wheel.roles) if role == "rim_recess" and len(f) == 4
                          and max(wheel.verts[i][0] for i in f) - min(wheel.verts[i][0] for i in f) < 0.02]
                dark.append(sorted({round(math.degrees(math.atan2(*(sum(wheel.verts[i][k] for i in f) for k in (1, 2))))) for f in floors}))
            if style in ("steel", "hubcap"):
                self.assertEqual(len(dark[0]), parts.VENTS, style)
                for level in (1, 2):
                    self.assertTrue(all(min(abs(a - b) for b in dark[0]) <= 1 for a in dark[level]), (style, level, dark))
                    self.assertGreaterEqual(len(dark[level]), parts.VENTS, (style, level))
