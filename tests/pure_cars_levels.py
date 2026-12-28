"""The levels of detail of the cars, without Blender: what each is made of, and the family's own rules on how its parts
meet, at every level. What the finished meshes are held to (the outline, the light) is in tests/test_cars_levels.py.

    make test-pure T=tests/pure_cars_levels.py
"""
import itertools
import math
import unittest
from dataclasses import replace

from core.levels import LEVELS, detail_at
from core.mesh import FULL, Detail, MeshBuilder, add, bounds, face_normal, lerp, moved as shifted, norm, scale, triangles
from core.rays import RayMesh
from families.cars import geometry, parts
from families.cars.body import Surface
from families.cars.fittings import DARK_DEPTH, PLATE
from families.cars.kinds import KINDS
from families.cars.laid import Skin
from families.cars.lines import WIDTH
from families.cars.parts import ARCH_SEGMENTS, WELD, wheel_mesh
from families.cars.plan import plan_car, plan_to_dict
from families.cars.rules import _face_problem, _Inside, _piece_problem, _pieces, _winding_problem, floating_problem
from families.cars.spec import WHEEL_STYLES, CarSpec
from tests.levels import mesh_problem
from tests.pure_cars import _plan_from, _rows, drawn_runs
from tests.sweep import sweep_problems

ALL = range(len(LEVELS))
SEEDS = 2               # of every design, beside DRAWN with every range held at an end or between, and every option on or off,
DRAWN = 2               # and one with every option it can have at once
LONGEST = {"sedan": 4, "hatchback": 21, "coupe": 34, "suv": 27, "pickup": 11, "van": 6}     # of each kind's seeds 0 to 39: the longer a car,
#                         the more its parts leave out, and a plate's holder goes sooner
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


SHEET = 0.05                # an open piece looks one way where its faces' normals add up to this much of their area


def turned_problem(name, part, inside):
    """Whether a piece of a part is wound against itself or turned: a closed one, or one open on two sides alike, by its volume, and an
    open sheet, as most of a coarser part is, by where it looks as a whole: out of the body, a wheel's to +X, an end of a well to its wheel."""
    for faces in _pieces(part.faces):
        runs = {e for f in faces for e in zip(f, (*f[1:], f[0]))}
        if len(runs) < sum(map(len, faces)):
            return f"wound against itself at {part.verts[faces[0][0]]}"
        rim = [part.verts[a] for a, b in runs if (b, a) not in runs]
        normals = [face_normal(part, f) for f in faces]
        whole = tuple(map(sum, zip(*normals)))
        if not rim or math.hypot(*whole) < SHEET * sum(math.hypot(*n) for n in normals):
            if problem := _piece_problem("wheel", part.verts, faces, inside):      # by its volume alone
                return str(problem)
            continue
        at, way = tuple(sum(c) / len(rim) for c in zip(*rim)), norm(whole)
        if way[0] <= 0 if name == "wheel" else way[0] * at[0] <= 0 if name == "well_core" else inside(add(at, scale(way, 0.15))):
            return f"it looks into the car at {at}"
    return None


def _by_name(car):
    """Each part of a car, all its pieces in one mesh, and its wheel, the rings of which are welded as the build does."""
    out = {}
    for part in car.parts:
        out.setdefault(part.name, MeshBuilder()).add(part.mesh)
    first = {}
    same = [first.setdefault(tuple(round(c / WELD) for c in v), i) for i, v in enumerate(car.wheel.verts)]
    wheel = replace(car.wheel, faces=tuple(tuple(same[i] for i in f) for f in car.wheel.faces))
    return {**{name: mb.mesh() for name, mb in out.items()}, "wheel": wheel}


def winding_problem(plan, car):
    """The first part of a coarser car of which a piece is turned (`turned_problem`)."""
    inside = _Inside(plan.surface.skin)
    return next((f"{name}: {p}" for name, mesh in _by_name(car).items() if (p := turned_problem(name, mesh, inside))), None)


def mix_problem(plan, cars):
    """A part that floats where a car's objects are each at a level of its own: the body at one, what is bright, a rail's rack
    lies on among it, at another and the rest at a third. The body is the largest, so no other is finer, but one that a level
    left as it was at 1."""
    for body, bright, rest in itertools.product(ALL, ALL, ALL):
        if min(bright, rest) < min(body, 1):
            continue
        def other(part):
            return part.name == "rails" or part.mesh.roles[0] == "chrome"
        parts = (*(p for p in cars[bright].parts if other(p)), *(p for p in cars[rest].parts if not other(p)))
        if problem := floating_problem(replace(cars[body], parts=parts), Skin(cars[body].shell), plan.surface.skin):
            return f"the body at level {body}, the bright parts at {bright}, the rest at {rest}: {problem}"
    return None


def paint_problem(cars):
    """A grille or an intake whose floor the body itself comes through, as a bumper's ledge does through a shallow one."""
    for level, car in enumerate(cars):
        skin = Surface(car.shell)
        for name, mesh in car.cutters:
            if name not in ("grille", "intake"):
                continue
            floor, (lo, hi) = RayMesh(mesh), bounds([mesh])
            for i, j in itertools.product(range(1, 20), range(1, 40)):
                x, z = lo[0] + (hi[0] - lo[0]) * i / 20, lo[2] + (hi[2] - lo[2]) * j / 40
                hit = floor.near((1.0, 0.0, 0.0), (0.0, 0.0, 1.0), (x, x, z, z)).cast((x, 0.0, z), (0.0, -1.0, 0.0))
                if hit and hit[0][1] < skin.nose(x, z) + 0.002:
                    return f"the paint comes through the {name} at level {level}, at {(x, z)}"
    return None


def opening_problem(cars):
    """A bar, or a frame, of a grille or an intake that the floor of its opening comes through, at any mix of their levels; or a
    grille that has lost its frame or its brightness: its bright bars cover as much of it at every level."""
    floors = [{name: RayMesh(mesh) for name, mesh in car.cutters if name in ("grille", "intake")} for car in cars]
    cover = []
    for level, car in enumerate(cars):
        bright = 0.0
        for part in car.parts:
            mesh = part.mesh
            if part.name not in floors[0]:
                continue
            for f in mesh.faces:
                n = face_normal(mesh, f)
                if n[1] > -0.5 * math.hypot(*n):
                    continue
                bright -= n[1] / 2 * (part.name == "grille" and mesh.roles[0] == "chrome")
                bodies = [(level, floors[level])] if mesh.roles[0] == "trim" else list(enumerate(floors))      # one object with its floor
                corners = [mesh.verts[i] for i in f]
                for t in (0.05, 0.35, 0.65, 0.95):
                    x, y, z = lerp(lerp(corners[0], corners[1], t), lerp(corners[-1], corners[-2], t), 0.5)
                    for body, floor in bodies:
                        # from inside the car to the front: the first it meets is the opening's floor
                        hit = floor[part.name].near((1.0, 0.0, 0.0), (0.0, 0.0, 1.0), (x, x, z, z)).cast((x, 0.0, z), (0.0, -1.0, 0.0))
                        if hit and hit[0][1] < y + 0.001:
                            return f"the floor of the {part.name} at level {body} comes through its bars at level {level}, at {(x, y, z)}"
        cover.append(bright)
        frames = [m for m in (p.mesh for p in car.parts if p.name == "grille") if _is_frame(m)]
        if "grille" in floors[0] and len(frames) != 1:
            return f"{len(frames)} frames round the grille at level {level}"
    if any(abs(c - cover[0]) > BRIGHT_OFF * cover[0] for c in cover):
        return f"the bright parts of its grille cover {[round(c, 4) for c in cover]} m2"
    return None


BRIGHT_OFF = 0.12           # what the bright parts of a grille cover may change by / what they cover at level 0


def _is_frame(mesh):
    """Whether a piece of a grille runs round it: its middle is empty."""
    lo, hi = bounds([mesh])
    x, z = (lo[0] + hi[0]) / 2, (lo[2] + hi[2]) / 2
    return hi[2] - lo[2] > 0.06 and hi[0] - lo[0] > 0.2 and not any(
        min(mesh.verts[i][0] for i in f) < x < max(mesh.verts[i][0] for i in f)
        and min(mesh.verts[i][2] for i in f) < z < max(mesh.verts[i][2] for i in f) for f in mesh.faces)


def plate_problem(plan, cars):
    """A number plate that is not where its level 1 is at level 2, or a body at any level, its hollow cut, that comes nearer than
    a millimetre to its face."""
    faces = {name: [min((p.mesh for p in car.parts if p.name == name and p.mesh.roles[0] == "plate"),
                        key=lambda m: len(m.verts)) for car in cars] for name in ("plate_front", "plate_rear")}
    for name, meshes in faces.items():
        x, y, z = plan.points[name]
        way = -1.0 if name == "plate_front" else 1.0
        hollows = [RayMesh(next(mesh for n, mesh in car.cutters if n == name)) if name in {n for n, _ in car.cutters} else None for car in cars]
        fronts = [max(way * v[1] for v in m.verts) for m in meshes]
        if abs(fronts[1] - fronts[2]) > 1e-6:
            return f"{name} moves from level 1 to 2 by {fronts[2] - fronts[1]}"
        for body, car in enumerate(cars):
            shell = Surface(car.shell)
            for i, j in itertools.product(range(-8, 9), range(-6, 7)):
                at = (x + PLATE[0] * i / 8, z + PLATE[1] * j / 6)
                skin = -shell.nose(*at) if way < 0 else shell.tail(*at)
                if hollows[body]:       # its floor, met from inside the car
                    hit = hollows[body].cast((at[0], 0.0, at[1]), (0.0, way, 0.0))
                    skin = min(skin, way * hit[0][1]) if hit else skin
                for level, front in enumerate(fronts):
                    if front < skin + 0.001:
                        return f"{name} at level {level} is {1000 * (skin - front):.1f} mm in the body at level {body}, at {at}"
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
        problem = (_face_problem(car) or floating_problem(car, Skin(car.shell), plan.surface.skin) or well_problem(plan, car)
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


def _planned(run):
    spec, row, _ = run
    plan = _plan_from(spec, row) if row else plan_car(spec)
    return plan, [plan.meshes(level) for level in ALL]


def _meeting(run):
    plan, cars = _planned(run)
    return mix_problem(plan, cars) or opening_problem(cars) or plate_problem(plan, cars)


def _painted(run):
    return paint_problem(_planned(run)[1])


def _winding(run):
    plan, cars = _planned(run)
    return next((f"level {level}: {p}" for level in ALL[1:] if (p := winding_problem(plan, cars[level]))), None)


def _longest():
    return [(CarSpec(kind, seed), None, None) for kind, seed in LONGEST.items()]


def _laden():
    """A car of every design with every option it can have at once."""
    return [(CarSpec(kind, 1, design=design), replace(row, options=dict.fromkeys(row.options, 1.0)), None) for kind, design, row in _rows()]


def _runs():
    runs = [(CarSpec(kind, seed, design=design), None, None) for kind, design, _ in _rows() for seed in range(SEEDS)]
    return runs + _laden() + _longest() + drawn_runs(DRAWN, seed=140)


def _at_share(plan, share):
    """The car with this share of the segments of every round thing, and nothing left out."""
    detail = Detail(share)
    return geometry.make(Surface(plan.surface.shell, detail), plan.parts, plan.wheel, lambda name: detail)


class CarLevelTests(unittest.TestCase):
    def test_every_level_is_the_same_car_and_its_wheels_turn(self):
        self._sweep(_problem, _runs())

    def _sweep(self, check, runs):
        found = sweep_problems(check, runs, chunk=2)
        self.assertFalse(found, f"{len(found)} of {len(runs)}: " + "\n".join(f"{problem} ({spec})" for (spec, _, _), problem in found[:8]))

    def test_what_lies_on_a_car_does_at_every_mix_of_levels(self):
        """What stands on another part, the bars and the frame of a grille over its floor, and the plates over the body."""
        self._sweep(_meeting, _runs())

    def test_no_paint_comes_through_an_opening(self):
        """And with it cars whose grilles go down over the bumper's edge."""
        self._sweep(_painted, _laden() + _longest() + [(CarSpec(*car), None, None) for car in (("suv", 4), ("suv", 10), ("suv", 29), ("sedan", 34))])

    def test_every_piece_of_a_coarser_part_looks_out(self):
        """Piece by piece, at the levels as the tool makes them."""
        self._sweep(_winding, _laden() + _longest())

    def test_a_part_that_is_turned_is_flagged(self):
        """Each part of three cars in turn, one of its pieces wound the other way."""
        names = set()
        for spec in (CarSpec("van", 6), CarSpec("pickup", 4), CarSpec("suv", 3)):
            plan = plan_car(spec)
            inside = _Inside(plan.surface.skin)
            for level in ALL[1:]:
                for name, mesh in _by_name(plan.meshes(level)).items():
                    with self.subTest(spec=spec, level=level, part=name):
                        self.assertIsNone(turned_problem(name, mesh, inside))
                        one = set(_pieces(mesh.faces)[-1])
                        turned = replace(mesh, faces=tuple(f[::-1] if f in one else f for f in mesh.faces))
                        self.assertIsNotNone(turned_problem(name, turned, inside))
                    names.add(name)
        self.assertGreater(len(names), 18)

    def test_what_does_not_lie_on_a_car_is_flagged(self):
        """A rack off its rails, a floor before its bars, a grille that lost its frame or its bars, a plate in the bumper."""
        def moved(car, name, by, role=None):
            return replace(car, parts=tuple(replace(p, mesh=shifted(p.mesh, by)) if p.name == name and role in (None, p.mesh.roles[0]) else p
                                            for p in car.parts))
        plan = plan_car(CarSpec("van", 1015, design="cargo"))
        self.assertIn("rack", {p.name for p in plan.parts})
        cars = [plan.meshes(level) for level in ALL]
        self.assertIsNone(mix_problem(plan, cars))
        self.assertIn("rack", mix_problem(plan, [*cars[:2], moved(cars[2], "rack", (0.0, 0.0, 0.012))]))
        plan = plan_car(CarSpec("sedan", 7))
        self.assertEqual((plan.variants.grille_frame, plan.variants.grille_fill), ("chrome", "slats"))
        cars = [plan.meshes(level) for level in ALL]
        self.assertIsNone(opening_problem(cars))
        self.assertIn("comes through", opening_problem([*cars[:2], moved(cars[2], "grille", (0.0, 0.04, 0.0))]))
        for lost, words in ((lambda m: _is_frame(m), "0 frames"), (lambda m: not _is_frame(m), "cover")):
            less = replace(cars[2], parts=tuple(p for p in cars[2].parts if p.name != "grille" or not lost(p.mesh)))
            self.assertIn(words, opening_problem([*cars[:2], less]))
        out = replace(cars[2], cutters=tuple((name, shifted(m, (0.0, -0.06, 0.0)) if name == "grille" else m) for name, m in cars[2].cutters))
        self.assertIn("paint comes through", paint_problem([out]))
        self.assertIsNone(plate_problem(plan, cars))
        both = [cars[0], *(moved(car, "plate_front", (0.0, 0.012, 0.0)) for car in cars[1:])]
        self.assertIn("in the body", plate_problem(plan, both))
        self.assertIn("moves", plate_problem(plan, [*both[:2], cars[2]]))

    def test_less_is_left_out_of_what_is_eased(self):
        """The parts of a role, the wheel, or the shell with all that is cut from it, and nothing else."""
        plan = plan_car(CarSpec("coupe", 1))
        base = plan.meshes(2)

        def counts(car):
            return {name: triangles(mesh) for name, mesh in (*_by_name(car).items(), ("shell", car.shell))}
        for role, finer in (("headlight", "headlight"), ("wheel", "wheel"), ("body", "shell")):
            eased = plan.meshes(2, {role: 0.25})
            more = {name for name, n in counts(eased).items() if n > counts(base).get(name, 0)}
            self.assertIn(finer, more)
            if role != "body":
                self.assertLessEqual(more, {finer, "fog"}, role)
            self.assertEqual(eased, plan.meshes(2, {role: 0.25}))

    def test_the_faults_that_coarser_cars_had(self):
        """Each at the share of the segments that showed it: a gap round the wheel well, a bull bar's lower tube that floats,
        a tail lamp wound against itself and a head lamp that could not be made."""
        for share in (0.5, 0.25):
            plan = plan_car(CarSpec("sedan", 0))
            self.assertIsNone(well_problem(plan, _at_share(plan, share)), share)
        plan = plan_car(CarSpec("suv", 26))
        self.assertIn("bull_bar", plan.variants.options)
        self.assertIsNone(floating_problem(_at_share(plan, 0.5), plan.surface.skin))
        for seed, share in ((15, 0.15), (6, 0.1)):
            plan = plan_car(CarSpec("sedan", seed))
            car = _at_share(plan, share)
            self.assertIsNone(_winding_problem(plan, replace(car, parts=tuple(p for p in car.parts if "light" in p.name))), seed)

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
                laid = [[(p.name, roles) for p in plan.meshes(level).parts if p.name in ("headlight", "taillight", "fog")
                         and (roles := set(p.mesh.roles) - {"chrome", "trim"})] for level in ALL]
                self.assertEqual(laid[1], laid[0], (kind, seed))
                self.assertEqual(laid[2], laid[0], (kind, seed))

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

    def test_a_wheel_keeps_its_round_and_its_vents(self):
        """At every level a tyre has 20 sides or more and a point on the ground, and a vent stands where it does at level 0."""
        for style in WHEEL_STYLES:
            wheels = [wheel_mesh(style, 0.32, 0.21, 0.65, detail_at(level, 0.64) if level else FULL) for level in ALL]
            self.assertEqual(sorted({triangles(w) for w in wheels}, reverse=True), [triangles(w) for w in wheels], style)
            dark = []
            for wheel in wheels:
                self.assertAlmostEqual(min(z for _, _, z in wheel.verts), -0.32, places=6)
                tyre = {i for f, role in zip(wheel.faces, wheel.roles) if role == "tyre" for i in f}
                round_ = {round(math.atan2(wheel.verts[i][1], wheel.verts[i][2]), 4) for i in tyre if math.hypot(*wheel.verts[i][1:]) > 0.3199}
                self.assertGreaterEqual(len(round_), parts.TYRE_LEAST, style)
                # the floor of each vent, dark, flat and off the axle
                dark.append(sorted(math.degrees(math.atan2(*(sum(wheel.verts[i][k] for i in f) for k in (1, 2))))
                                   for f, role in zip(wheel.faces, wheel.roles) if role == "rim_recess" and len(f) == 4
                                   and abs(norm(face_normal(wheel, f))[0]) > 0.9))
            if style in ("steel", "hubcap"):
                for level in ALL:
                    self.assertEqual(len(dark[level]), parts.VENTS, (style, level))
                    self.assertTrue(all(abs(a - b) < 0.5 for a, b in zip(dark[level], dark[0])), (style, level, dark))
