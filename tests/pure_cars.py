"""Tests for the cars family, without Blender: its plans, sidecar and seed sweep. Run with
plain Python:

    make test-pure T=tests/pure_cars.py

Its rules are in families/cars/rules.py; here are the sweep that holds them and what each must
flag. What needs a built mesh is in tests/test_cars.py.
"""
import argparse
import ast
import functools
import itertools
import json
import math
import pathlib
import random
import re
import sys
import time
import unittest
from collections import Counter
from dataclasses import fields, replace
from unittest import mock

from core.mesh import (FULL, Detail, add, bounds, cross, dot, face_area, moved, norm, scale, signed_volume, sub,
                       triangles)
from core.rays import RayMesh
from families import cars
from families.cars import measured, parts, shape, tails
from families.cars.body import J_CREASE, J_ROCKER, Curve, Surface, half_section, wrap_lines
from families.cars.fittings import FILLS, FRAMES, badge, exhaust, wiper
from families.cars.kind import PAINTS, SHOULDERS
from families.cars.kinds import KINDS
from families.cars.laid import Place, area
from families.cars.lamps import UNITS, Shape, fog_lamp
from families.cars.parts import wheel_mesh
from families.cars.plan import pick_colors, pick_variants, plan_car, plan_to_dict
from families.cars.rules import (UNSEEN, _bridge_problem, _footprint_problem, _frame_problem, _glass_problem, _light_problem,
                                 _line_problem, _measure_problem, _part_problem, _pillar_problem, _rail_problem, _skid_problem, _spare_problem,
                                 _spoiler_problem, _tail_problem, _variant_problem, _wheel_problem, _winding_problem, car_problem,
                                 size_ranges)
from families.cars.spec import WHEEL_STYLES, CarSpec
from families.cars.tails import CELLS, _less_clear, _row, _stacked
from tests.measured import span_problem
from tests.sweep import pooled, sweep_problems


WHEELS = ("Wheel_FL", "Wheel_FR", "Wheel_RL", "Wheel_RR")
SWEEP_SEEDS = 40            # per kind at the default spec, in the sweep
DESIGN_SEEDS = 18           # and of each design, where it has several
OVERRIDE_SEEDS = 2          # per kind and forced roof or wheel style, in the sweep
DRAWN_SPECS = 12            # per kind and design, drawn over all it accepts (`drawn_runs`)


@functools.cache
def _plan(kind, seed):
    """The plan of a seed that several tests read."""
    return plan_car(CarSpec(kind, seed))


@functools.cache
def _car(kind, seed):
    """Its meshes."""
    return _plan(kind, seed).meshes()


def _plan_from(spec, row):
    """The plan of a spec, from `row` in place of its kind's, or of its design's where the kind has several."""
    kind = KINDS[spec.kind]
    with mock.patch.dict(KINDS, {spec.kind: replace(kind, designs={spec.design: row}) if kind.designs else row}):
        return plan_car(spec)


def _rows():
    """Every row a car can be made from: (kind, its design or None, the row)."""
    return [(name, design if kind.designs else None, row) for name, kind in KINDS.items()
            for design, row in kind.rows.items()]


def _designs():
    """The rows of the kinds that have several designs."""
    return [row for row in _rows() if row[1]]


def _run_problem(run):
    """Plan one car and hold the sweep's rules on it. `run` is its spec, the row to plan it
    from (`_plan_from`) or None, and an option the seed must have picked (or None)."""
    spec, row, option = run
    try:
        plan = _plan_from(spec, row) if row else plan_car(spec)
        if option and option not in plan.variants.options:
            return f"{option} was not fitted"
        return car_problem(plan) or span_problem(plan.kind.measured, measured.ratios(plan))
    except Exception as e:  # noqa: BLE001 - any raise is a seed to report
        return f"does not plan: {e!r}"


def _near_every_triangle(tris, ua, ub, box2):
    """`RayMesh.near` the slow way, every triangle tested: the reference it must match."""
    a0, a1, b0, b1 = box2
    kept = []
    for tri in tris:
        pa, pb = [dot(p, ua) for p in tri], [dot(p, ub) for p in tri]
        if max(pa) >= a0 and min(pa) <= a1 and max(pb) >= b0 and min(pb) <= b1:
            kept.append(tri)
    return kept


def _cast_every_triangle(tris, origin, direction):
    """`RayMesh.cast` the slow way, every triangle tested in list order: the reference."""
    best, hit = 1e30, None
    for a, b, c in tris:
        e1, e2 = sub(b, a), sub(c, a)
        pv = cross(direction, e2)
        det = dot(e1, pv)
        if abs(det) < 1e-12:
            continue
        inv = 1.0 / det
        tv = sub(origin, a)
        u = dot(tv, pv) * inv
        if u < -1e-9 or u > 1 + 1e-9:
            continue
        qv = cross(tv, e1)
        v = dot(direction, qv) * inv
        if v < -1e-9 or u + v > 1 + 1e-9:
            continue
        t = dot(e2, qv) * inv
        if 1e-6 < t < best:
            best = t
            n = norm(cross(e1, e2))
            hit = (add(origin, scale(direction, t)), n if dot(n, direction) < 0 else scale(n, -1))
    return hit


def _edges(faces):
    count = Counter()
    for f in faces:
        for a, b in zip(f, (*f[1:], f[0])):
            count[(min(a, b), max(a, b))] += 1
    return count


DIMENSIONS = ("width", "wheelbase")     # what `car_problem` measures
COUNTS = ("coarser_suggestions",)       # a pair of numbers that is no range


def _ranges(kind):
    """The plain ranges of a kind and of its design, by name, less its overall dimensions and its triangle counts."""
    found = {f.name: getattr(holder, f.name) for holder in (kind, kind.design) for f in fields(holder)}
    return {name: r for name, r in found.items() if name not in (*DIMENSIONS, *COUNTS) and isinstance(r, tuple)
            and len(r) == 2 and all(isinstance(x, (int, float)) for x in r)}


def _held(kind, **values):
    """The kind with these fields of its own and of its design."""
    design = {name: values.pop(name) for name in list(values) if hasattr(kind.design, name)}
    return replace(kind, design=replace(kind.design, **design), **values)


def _choices(kind):
    """The names of a kind's lists of structures for a seed to pick from."""
    return [f.name for f in fields(kind) if isinstance(getattr(kind, f.name), tuple)
            and all(isinstance(x, str) for x in getattr(kind, f.name))]


def drawn_runs(count, seed=0):
    """`count` runs of every kind, and of each of its designs, drawn over all it accepts, not as its seeds would: each
    range held at one end or somewhere between, each list at one entry, each option on or
    off. Roof and wheels come from the spec."""
    runs = []
    for name, design, base in _rows():
        rng = random.Random(f"{name}:{design}:{seed}")
        for _ in range(count):
            held = {}
            for key, (lo, hi) in _ranges(base).items():
                held[key] = (rng.choice((lo, hi, rng.uniform(lo, hi))),) * 2
            for key in _choices(base):
                held[key] = (rng.choice(getattr(base, key)),)
            held["options"] = {o: float(rng.random() < 0.5) for o in base.options}
            spec = CarSpec(name, rng.randrange(10 ** 6), roof=held["roofs"][0], design=design,
                           wheels=rng.choice(WHEEL_STYLES))
            runs.append((spec, _held(base, **held), None))
    return runs


OVER_BED = {"bed_cover", "bed_cap"}     # with either of them a bed holds nothing else
OUTLINE_SEEDS = 48          # of each design, in the measure of their outlines


def _outline(spec):
    """A car's side view as numbers, over its length: the height of the line over it and of its window line
    at 41 places from nose to tail. The layout has all of it, so the plan is left there, before it is dressed."""
    class Settled(Exception):
        """Carries the keys and the layout out of the recipe."""

    def stop(k, layout):
        raise Settled(*was(k, layout))
    was = shape.settled
    with mock.patch.object(shape, "settled", stop):
        try:
            plan_car(spec)
        except Settled as found:
            k, lay = found.args
    length, glass = k.y1 - k.y0, (lay.zones.side_windows[0][0], lay.zones.side_windows[-1][1])
    ys = [k.y0 + length * i / 40 for i in range(41)]
    return [lay.top.at(y) / length for y in ys] + [
        (lay.belt.at(y) if glass[0] < y < glass[1] else lay.top.at(y)) / length for y in ys]


def _apart(one, two):
    """The root mean square of what lies between two outlines."""
    return math.sqrt(sum((a - b) ** 2 for a, b in zip(one, two)) / len(one))


def _deeper(mesh, by):
    """What of a spare wheel stands away from the tail, further out."""
    far = sum(y for _, y, _ in mesh.verts) / len(mesh.verts)
    return replace(mesh, verts=tuple((x, y + by * (y > far), z) for x, y, z in mesh.verts))


def _mean(outlines):
    return [sum(c) / len(c) for c in zip(*outlines)]


KIND_EXCUSED = re.compile(r"#\s*kind-ok:\s*\S")


def kind_tests(source, where):
    """The lines of a module that name a kind of car or one of its rooflines or designs, one sentence each: a
    string that is one, or a word of one compared with or looked for (`startswith`), or a name
    like `k.pickup`. A test that names none (`doors == 2`, `deck > 0`) is not seen."""
    names = {n.lower() for key, kind in KINDS.items() for n in (key, kind.label, *kind.rooflines, *kind.designs)}
    lines, found = source.splitlines(), set()
    for node in ast.walk(ast.parse(source, where)):
        words, whole = [], True
        if isinstance(node, ast.Constant):
            words = [node.value]
        elif isinstance(node, ast.Compare):
            words, whole = [getattr(n, "value", "") for n in ast.walk(node)], False
        elif isinstance(node, ast.Call) and getattr(node.func, "attr", "") in ("startswith", "endswith"):
            words, whole = [getattr(n, "value", "") for a in node.args for n in ast.walk(a)], False
        elif isinstance(node, (ast.Attribute, ast.Name, ast.arg)):
            words = [getattr(node, "attr", getattr(node, "id", getattr(node, "arg", "")))]
        words = [w.lower().strip("_") for w in words if isinstance(w, str)]
        if any(w in names or not whole and len(w) > 2 and any(n.startswith(w) or w in n.split("_") for n in names)
               for w in words) \
                and not KIND_EXCUSED.search(lines[node.lineno - 1]):
            found.add(node.lineno)
    return [f"{where} line {n} asks for a kind of car or a roofline: let the recipe in families/cars/kinds/ "
            f"ask for what differs, or say why not on that line (`# kind-ok: <why>`)" for n in sorted(found)]


def _flat_made(made):
    """The meshes of a part as its function gives them, the cutter among them."""
    cutter, meshes = made
    return [*([cutter] if cutter else []), *meshes]


class PlanTests(unittest.TestCase):
    def _sweep(self, runs):
        start = time.time()
        problems = sweep_problems(_run_problem, runs)
        print(f"sweep: {len(runs)} plans in {time.time() - start:.1f} s", file=sys.stderr)
        self.assertFalse(problems, "\n".join(f"{p} ({spec}, {option})\n    {row or ''}"
                                             for (spec, row, option), p in problems[:9]))

    def test_every_seed_plans_and_every_part_sits_on_the_car(self):
        """The sweep: SWEEP_SEEDS of every kind, or DESIGN_SEEDS of each of its designs, at the default spec,
        OVERRIDE_SEEDS of each with every roof forced that the seed does not pick, and every wheel
        style (on two designs of a kind: a wheel asks nothing of the rest), and two huge seeds. Each plans without raising and puts every part where it can be
        (`car_problem`). A seed that cannot plan is a range to fix, never one to skip."""
        runs = []
        for name, design, kind in _rows():
            overrides = ([{"roof": r} for r in sorted(set(kind.roofs))]
                         + [{"wheels": w} for w in WHEEL_STYLES
                            if design in (None, *list(KINDS[name].rows)[:2])])
            seeds = [*range(DESIGN_SEEDS if design else SWEEP_SEEDS), 10 ** 9, 2 ** 31 - 1]
            runs += [CarSpec(name, seed, design=design) for seed in seeds]
            for seed in range(OVERRIDE_SEEDS):
                own = pick_variants(CarSpec(name, seed, design=design))
                runs += [CarSpec(name, seed, design=design, **o) for o in overrides
                         if any(getattr(own, key) != value for key, value in o.items())]
        self._sweep([(spec, None, None) for spec in runs])

    def test_named_seeds_reach_the_rare_cases(self):
        """A case no seed of the sweep reaches. A seed is held to reaching its case, so a
        change of its draws fails here instead of leaving the case untested."""
        lost = "{} no longer reaches {}: name another seed that does (try a few thousand)"
        with self.subTest("a reversing light that the lamp's outline leaves more room than the red beside it"):
            for seed in (370, 2142, 2278):
                spec, narrowed = CarSpec("suv", seed), []

                def less(cells):
                    narrowed.append(cells)
                    return _less_clear(cells)
                with mock.patch.object(tails, "_less_clear", less):
                    self.assertIsNone(_run_problem((spec, None, None)))
                self.assertTrue(narrowed, lost.format(spec, "a lamp whose reversing light is made smaller"))
        with self.subTest("two spokes of a pair whose corners meet"):
            spec = CarSpec("coupe", 6784)
            self.assertIsNone(_run_problem((spec, None, None)))
            with mock.patch.object(parts, "PAIR_STEP", 0.0):
                self.assertIn("wound", str(_run_problem((spec, None, None))), lost.format(spec, "such a wheel"))
        for seed, limit, without, rule in ((9819, "GLASS_RUN", 0.0, "a slit"), (1564, "PILLAR_MOST", 1.0, "a blank panel")):
            with self.subTest(f"leaning side glass that needs {limit}"):
                spec = CarSpec("suv", seed)
                self.assertIsNone(_run_problem((spec, None, None)))
                with mock.patch.object(shape, limit, without):
                    self.assertIn(rule, str(_run_problem((spec, None, None))), lost.format(spec, limit))
        with self.subTest("a rear glass whose foot the tail's corner takes back"):
            taken = []

            def keys(k, layout):
                settled, lay = was(k, layout)
                taken.append(k.y_rg1 - settled.y_rg1)
                return settled, lay
            was = shape.settled
            with mock.patch.object(shape, "settled", keys):
                self.assertIsNone(_run_problem((CarSpec("van", 726), None, None)))
            self.assertGreater(taken[0], 0.02, lost.format("van 726", "a rear glass that the corner cuts"))

    def test_the_sweep_flags_parts_laid_across_others(self):
        """What `_footprint_problem` must flag: each part moved onto a window, a shut line, a
        wheel arch or another part."""
        plan, car = _plan("sedan", 8), _car("sedan", 8)     # with a strip along its bumpers
        prints = {f.name: f for f in plan.footprints if f.outline[0][0] > 0 or f.name == "plate"}

        def moved(name, dy, dz):
            f = prints[name]
            return replace(f, outline=tuple(
                (plan.surface.side(y + dy, z + dz) if name == "handle" else x, y + dy, z + dz)
                for x, y, z in f.outline))
        self.assertIsNone(_footprint_problem(plan, car))
        hub, (_, y, z) = plan.wheels[2].hub, prints["handle"].outline[0]
        for bad, words in ((moved("handle", -0.5, 0.25), "a window"),
                           (moved("handle", 0.07, 0.0), "the line door"),
                           (moved("handle", hub[1] - y, hub[2] - z), "wheel arch"),
                           (moved("headlight_main", 0.0, -0.12), "headlight_main"),
                           (moved("taillight_main", 0.0, -0.25), "taillight_main")):
            found = _footprint_problem(replace(plan, footprints=(
                *(f for f in plan.footprints if f is not prints[bad.name]), bad)), car)
            self.assertIn(words, str(found))
        flared = _plan_from(CarSpec("suv", 1, design="crossover"),
                            replace(KINDS["suv"].designs["crossover"], options={"arch_flares": 1.0}, repeaters=("wing",)))
        self.assertIsNone(_footprint_problem(flared, flared.meshes()))
        light = next(f for f in flared.footprints if f.name == "repeater" and f.outline[0][0] > 0)
        under = replace(light, outline=tuple((x, y, z - 0.04) for x, y, z in light.outline))
        self.assertIn("flare", str(_footprint_problem(replace(flared, footprints=(under,)), flared.meshes())))
        truck = plan_car(CarSpec("pickup", 97, design="offroad"))       # and a head lamp ends ahead of it
        self.assertIsNone(_footprint_problem(truck, truck.meshes()))
        lamp = next(f for f in truck.footprints if f.name == "headlight_main" and f.outline[0][0] > 0)
        arch = truck.wheels[0].hub[1] - bounds([truck.meshes().cutters[0][1]])[0][1]
        gap = arch + parts.FLARE - 0.01 - (truck.wheels[0].hub[1] - max(y for _, y, _ in lamp.outline))
        back = replace(lamp, outline=tuple((x, y - gap, truck.wheels[0].radius) for x, y, z in lamp.outline))
        self.assertIn("flare", str(_footprint_problem(replace(truck, footprints=(back,), lines=()), truck.meshes())))
        van = _plan("van", 0)
        self.assertIsNone(_line_problem(van))
        self.assertIn("twin rear doors", str(_line_problem(replace(van, lines=tuple(
            line for line in van.lines if line.name != "doors_rear")))))
        lens = next(p for p in car.parts if p.name == "taillight")
        joint = next(n for n in plan.lines if n.name == "rear").path
        x, y, z = min((p for p, _ in joint if p[0] > 0 and p[2] > 0.8), key=lambda p: p[2])
        half = len(lens.mesh.verts) // 2
        c = [sum(v[i] for v in lens.mesh.verts[:half]) / half for i in range(3)]
        shift = (x - c[0], y - c[1], z - c[2])
        verts = tuple(tuple(a + b for a, b in zip(v, shift)) for v in lens.mesh.verts[:half])
        bridge = replace(lens, mesh=replace(lens.mesh, verts=(*verts, *lens.mesh.verts[half:])))
        self.assertIn("bridges", str(_bridge_problem(plan, replace(car, parts=(*car.parts, bridge)))))

    def test_the_sweep_flags_a_part_that_floats_or_is_missing(self):
        """And names it; a rack stands on its rails, not on the body."""
        plan = next(p for p in (_plan("suv", s) for s in range(80)) if "roof_rack" in p.variants.options)
        car = plan.meshes()
        self.assertIsNone(_part_problem(plan, car))

        def without(name):
            return replace(car, parts=tuple(p for p in car.parts if p.name != name))

        def lifted(name, by):
            return replace(car, parts=tuple(replace(p, mesh=moved(p.mesh, by)) if p.name == name else p
                                            for p in car.parts))
        for broken, part, rule in ((without("handle"), "handle", "missing"),
                                   (lifted("rack", (0.0, 0.0, 0.3)), "rack", "floats"),
                                   (lifted("exhaust", (0.0, 3.0, 0.0)), "exhaust", "floats")):
            found = _part_problem(plan, broken)
            self.assertEqual((found.part, found.rule), (part, rule))

    def test_the_sweep_flags_a_car_of_the_wrong_size_or_off_its_wheels(self):
        plan, car = _plan("sedan", 1), _car("sedan", 1)
        wheel, light = plan.wheels[0], plan.lights[0]
        x, y, z = wheel.hub
        for bad, part, rule in (((x + 0.3, y, z), "Wheel_FL", "stands out"),
                                ((x, y, z + 0.1), "Wheel_FL", "does not stand on the ground"),
                                ((x, y + 0.2, z), "Wheel_FL", "does not fit")):
            found = _wheel_problem(replace(plan, wheels=(replace(wheel, hub=bad), *plan.wheels[1:])))
            self.assertEqual(found.part, part)
            self.assertIn(rule, found.rule)
        self.assertEqual(_measure_problem(replace(plan, dims=replace(plan.dims, length=9.0))).part, "length")
        self.assertIsNone(_light_problem(plan, car))
        for centre, rule in (((0.5, -9.0, 0.6), "off the body"), ((0.5, 1.0, 0.6), "wrong end")):
            found = _light_problem(replace(plan, lights=(replace(light, centre=centre),)), car)
            self.assertIn(rule, found.rule)
        for kind in KINDS:
            plan = _plan(kind, 2)
            wide = size_ranges(plan)[0]
            self.assertTrue(wide[0] < 2 * plan.points["mirror_left"][0] < wide[1] - 0.05, kind)

    def test_the_sweep_flags_a_car_unlike_the_measured_ones(self):
        """Each number a design leads or derives, moved out of the span its kind was measured in."""
        for kind, ratio, change in (
                ("sedan", "windscreen foot behind the front axle", {"cowl": (0.8, 0.8)}),
                ("sedan", "beltline", {"belt": (0.72, 0.72)}),
                ("suv", "windscreen angle", {"screen": (24.0, 24.0)}),
                ("coupe", "wheel / height", {"wheel": (0.52, 0.52)}),
                ("hatchback", "rear overhang / wheelbase", {"front_share": (0.7, 0.7)}),
                ("pickup", "tyre width / wheel", {"tyre": (0.4, 0.4)}),
                ("van", "clearance", {"clearance": (0.22, 0.22)})):
            design, row = next(iter(KINDS[kind].rows.items()))
            found = measured.ratios(_plan_from(CarSpec(kind, 1, design=design if KINDS[kind].designs else None),
                                               _held(row, **change)))
            self.assertIn(ratio, str(span_problem({ratio: KINDS[kind].measured[ratio]}, found)), (kind, change))

    def test_a_design_is_held_inside_the_span_of_its_kind(self):
        """A class of real cars is some of its kind's, so it narrows a span and never widens one."""
        for name, design, row in _designs():
            for number, (low, high) in row.measured.items():
                least, most = KINDS[name].measured[number]
                self.assertTrue(least <= low < high <= most, f"{name} {design}: {number} {low} to {high} reaches out of "
                                f"{least} to {most}: narrow it to the kind's `MEASURED`")

    def test_no_low_roof_meets_a_high_beltline(self):
        """The beltline follows the height: the glass keeps its share of every car."""
        for kind, design, _ in _rows():
            plans = [plan_car(CarSpec(kind, s, design=design)) for s in range(6)]
            shares = [plan.layout.belt.at(0.0) / plan.dims.height for plan in plans]
            self.assertLess(max(shares) - min(shares), 0.06, (kind, design))

    def test_the_front_door_clears_the_wheel_arch_with_its_glass_inside_it(self):
        """Wherever the windscreen's foot is: a window ahead of the door is a fixed one."""
        fixed = Counter()
        for kind in KINDS:
            for seed in range(16):
                plan = _plan(kind, seed)
                door = next(d for d in plan.doors if d.name == "front_right")
                zones, arch = plan.layout.zones, plan.wheels[0].hub[1] + plan.dims.wheel_radius
                self.assertGreater(min(y for y, _ in door.outline), arch + 0.05, (kind, seed))
                self.assertGreater(zones.side_windows[zones.fixed_ahead][0], min(y for y, _ in door.outline))
                fixed[kind] += zones.fixed_ahead
        self.assertGreater(fixed["van"], 0)
        self.assertEqual(fixed["pickup"], 0)

    def test_the_sweep_flags_a_blank_panel_and_a_short_front_window(self):
        """Behind the last side glass stands a pillar, and where there is more room a quarter window."""
        for kind, seed in (("suv", 4), ("coupe", 3), ("sedan", 7)):
            plan = _plan(kind, seed)
            self.assertIsNone(_pillar_problem(plan))
            zones = plan.layout.zones
            self.assertTrue(zones.quarter and plan.variants.quarter_window)

            def problem(**change):
                return _pillar_problem(replace(plan, layout=replace(plan.layout, zones=replace(zones, **change))))
            self.assertEqual(problem(side_windows=zones.side_windows[:-1]).rule, "a blank panel")
            if len(zones.doors) > 1:
                (a, b), (c, d), *rest = zones.side_windows
                short = ((a, b - 0.2), (c - 0.2, d), *rest)
                self.assertEqual(problem(side_windows=short).part, "front door")
                (front, middle), (rear, end) = zones.doors
                late = (front, middle + 0.25), (rear, end)
                self.assertIn("longer", problem(doors=late).rule)

    def test_the_sweep_flags_a_long_door_that_ends_early(self):
        """The one door of a two-door has the larger window and ends near the rear wheel; a slit of a rear glass
        is flagged too."""
        for kind, design, roof in (("coupe", "muscular", None), ("suv", "offroader", "suv_3door"),
                                   ("hatchback", "squareback", "hatch_3door")):
            plan = plan_car(CarSpec(kind, 1, design=design, roof=roof))
            zones = plan.layout.zones
            self.assertIsNone(_pillar_problem(plan))

            def problem(**change):
                return str(_pillar_problem(replace(plan, layout=replace(plan.layout, zones=replace(zones, **change)))))
            (a, b), (c, d) = zones.side_windows
            self.assertIn("no larger", problem(side_windows=((a, b - 0.4), (c - 0.4, d))))
            ((start, end),) = zones.doors
            self.assertIn("ahead of the rear wheel", problem(doors=((start, end - 0.45),)))
            head, foot = zones.rear_glass
            short = replace(plan, layout=replace(plan.layout, zones=replace(zones, rear_glass=(head, head + 0.4 * (foot - head)))))
            self.assertIsNone(_glass_problem(plan, plan.meshes()))
            self.assertIn("a slit", str(_glass_problem(short, plan.meshes())))

    def test_the_sweep_flags_a_leaning_window_without_room_for_its_frame(self):
        """A column of faces where the frame reaches into a sharp corner folds there; beside an upright edge
        the same column has room."""
        plan = plan_car(CarSpec("sedan", 1, design="streamline"))
        self.assertIsNone(_frame_problem(plan))
        edge = plan.layout.zones.side_windows[-1][1]
        close = replace(plan.layout, stations=(*plan.layout.stations, edge - 0.04))
        self.assertIn("leaning", _frame_problem(replace(plan, layout=close)).detail)
        upright = replace(close, rake=Curve(((-3.0, 0.0), (3.0, 0.0))))
        self.assertIsNone(_frame_problem(replace(plan, layout=upright)))

    def test_a_rear_door_ends_where_its_own_draw_says(self):
        """No one place takes most of them."""
        for kind in ("sedan", "suv", "hatchback"):
            plans = [p for p in (_plan(kind, seed) for seed in range(48)) if p.layout.zones.doors[-1][0] == "rear"]
            ends = Counter(round(p.layout.zones.doors[-1][1] - p.dims.wheelbase / 2, 2) for p in plans)
            self.assertLess(max(ends.values()), len(plans) / 4, kind)

    def test_the_sweep_flags_a_piece_that_is_inside_out(self):
        plan, car = _plan("sedan", 1), _car("sedan", 1)
        self.assertIsNone(_winding_problem(plan, car))
        for name in ("mirror", "badge", "taillight", "well_core"):
            parts = [replace(p, mesh=replace(p.mesh, faces=tuple(f[::-1] for f in p.mesh.faces)))
                     if p.name == name else p for p in car.parts]
            self.assertEqual(_winding_problem(plan, replace(car, parts=parts)).part, name)
        one = next(i for i, p in enumerate(car.parts) if p.name == "mirror")
        mesh = car.parts[one].mesh         # the housing's sides alone, as they once were
        parts = list(car.parts)
        parts[one] = replace(parts[one], mesh=replace(mesh, faces=tuple(
            f[::-1] if len(f) == 4 else f for f in mesh.faces)))
        self.assertEqual(_winding_problem(plan, replace(car, parts=parts)).part, "mirror")

    def test_spokes_that_all_but_touch_stay_apart(self):
        """Two spokes whose corners would be 0.01 mm apart: the weld of a rim's rings must not join them, and a
        wider one would, but for the step between the rings of a pair."""
        size = "split5", 0.40981153651289687, 0.2615974647528224, 0.6334901567385847
        plan, car = _plan("pickup", 0), _car("pickup", 0)
        with mock.patch.object(parts, "PAIR_STEP", 0.0):
            close = wheel_mesh(*size)
        self.assertIsNone(_winding_problem(plan, replace(car, wheel=close)))
        with mock.patch("families.cars.rules.WELD", 1e-5):
            self.assertEqual(_winding_problem(plan, replace(car, wheel=close)).part, "wheel")
            self.assertIsNone(_winding_problem(plan, replace(car, wheel=wheel_mesh(*size))))

    def test_the_sweep_flags_a_large_reversing_light(self):
        plan, car = _plan("sedan", 1), _car("sedan", 1)
        swap = {"taillight": "reverse", "reverse": "taillight"}
        parts = [replace(p, mesh=replace(p.mesh, roles=tuple(swap.get(r, r) for r in p.mesh.roles)))
                 if p.name == "taillight" else p for p in car.parts]
        self.assertIsNone(_tail_problem(plan, car))
        self.assertIsNotNone(_tail_problem(plan, replace(car, parts=parts)))

    def test_round_units_fill_a_tail_lamp_of_any_shape(self):
        """In one row or over one another, whichever covers more of it; a small lamp has its row."""
        face = _plan("suv", 146).surface.face(Place((0.5, 2.0, 1.0), (0.0, -1.0, 0.0)))

        def units(a, b):
            lamp = [(-a, -b), (a, -b), (a, b), (-a, b)]
            row, stack = [[u for u, _ in found] for found in (
                _row(face, [lamp], 1.0, (0.0, 1.0))[1], _stacked(face, lamp, 1.0, (0.0, 1.0)))]
            return len(stack), sum(map(area, stack)) > sum(map(area, row)), sum(map(area, stack)) / area(lamp)
        for a, b, count in ((0.1, 0.1, 4), (0.15, 0.25, 3), (0.12, 0.22, 2)):
            stacked, more, share = units(a, b)
            self.assertEqual((stacked, more), (count, True))
            self.assertGreater(share, 0.55)
        self.assertFalse(units(0.2, 0.08)[1])
        self.assertEqual(units(0.05, 0.05)[0], 0)
        eyes = Counter(role for p in _car("suv", 146).parts if p.name == "taillight" for role in set(p.mesh.roles))
        self.assertTrue(eyes["reverse"] and eyes["indicator"] and eyes["taillight"])

    def test_the_sweep_flags_a_variant_that_was_not_built(self):
        plan, car = _plan("sedan", 1), _car("sedan", 1)
        self.assertIsNone(_variant_problem(plan, car))
        for f in fields(plan.variants):
            if f.name not in UNSEEN:
                said = getattr(plan.variants, f.name)
                wrong = not said if isinstance(said, bool) else said + 1 if isinstance(said, int) \
                    else "wrong"
                self.assertEqual(_variant_problem(
                    replace(plan, variants=replace(plan.variants, **{f.name: wrong})), car).part, f.name)

    def test_every_seed_plans_with_each_crease_option_forced(self):
        """The sweep's rules on every design with each shoulder style alone, every option
        fitted, none fitted, and every range at its smallest and at its largest."""
        runs = []
        for name, design, base in _designs():
            forced = [replace(base, shoulders=(s,)) for s in SHOULDERS]
            forced += [replace(base, options={o: p for o in base.options}) for p in (0.0, 1.0)]
            if OVER_BED & set(base.options):        # what stands in an open bed, all at once
                forced.append(replace(base, options={o: float(o not in OVER_BED) for o in base.options}))
            for end in (0, 1):
                forced.append(_held(
                    base, shelf=tuple((r[end], r[end]) for r in base.shelf),
                    **{key: (r[end],) * 2 for key, r in _ranges(base).items()}))
            runs += [(CarSpec(name, seed, roof=roof, design=design), row, None) for row in forced
                     for seed, roof in enumerate(sorted(set(row.roofs)))]
        self._sweep(runs)

    def test_every_seed_plans_with_each_structure_of_a_face_forced(self):
        """The sweep's rules on every design with every lamp, grille, bumper and fitting it can have: each run
        forces one entry of every list, and two turns through the lists pair them differently."""
        runs, forced = [], Counter()
        for name, design, base in _designs():
            lists = {key: sorted(set(getattr(base, key))) for key in _choices(base) if key not in ("roofs", "wheels", "shoulders")}
            most = max(map(len, lists.values()))
            for i in range(2 * most):
                held = {key: (values[(i + i // most * k) % len(values)],) for k, (key, values) in enumerate(lists.items())}
                forced.update((name, design, key, value) for key, (value,) in held.items())
                runs.append((CarSpec(name, i, design=design), replace(base, **held), None))
            self.assertFalse([(key, v) for key, values in lists.items() for v in values if not forced[name, design, key, v]])
        self._sweep(runs)

    def test_every_seed_plans_with_specs_drawn_over_all_a_kind_accepts(self):
        self._sweep(drawn_runs(DRAWN_SPECS))

    def test_a_design_is_picked_by_its_own_stream_or_asked_for(self):
        """Every one of them comes up, a roofline that is asked for changes only one without it, and the
        sidecar names it."""
        for name in dict.fromkeys(name for name, _, _ in _designs()):
            designs = KINDS[name].designs
            self.assertGreaterEqual(len(designs), 4, name)
            picked = Counter(pick_variants(CarSpec(name, s)).design for s in range(48))
            self.assertEqual(set(picked), set(designs))
            self.assertGreaterEqual(min(picked.values()), 4)
            for seed in range(12):
                own = pick_variants(CarSpec(name, seed)).design
                for roof in {roof for row in designs.values() for roof in row.roofs}:
                    asked = pick_variants(CarSpec(name, seed, roof=roof)).design
                    self.assertIn(roof, designs[asked].roofs)
                    self.assertTrue(asked == own or roof not in designs[own].roofs, (name, seed, roof))
        self.assertEqual(plan_to_dict(plan_car(CarSpec("sedan", 1, design="executive")))["variants"]["design"], "executive")

    def test_two_designs_differ_more_in_outline_than_two_seeds_of_one(self):
        """The measure of variety: the line over the car, the window line and the screens, all scaled to one
        length. The mean outlines of any two designs, of one kind or of two, lie further apart than two seeds of
        one design and roofline do on average (a van with windows to its tail and one without are no two of a sort). OUTLINE_SEEDS of each are enough that it does not depend on which they are."""
        designs = [(name, design) for name, design, _ in _designs()]
        again = ("sedan", "compact")            # and as many more of one
        lines = pooled(_outline, [CarSpec(name, s + (k == len(designs)) * OUTLINE_SEEDS, design=design)
                                  for k, (name, design) in enumerate([*designs, again]) for s in range(OUTLINE_SEEDS)])
        *each, same = [lines[i:i + OUTLINE_SEEDS] for i in range(0, len(lines), OUTLINE_SEEDS)]
        within = [_apart(lines[a], lines[b]) for (name, design), lines in zip(designs, each)
                  for a, b in itertools.combinations(range(12), 2)
                  if len({pick_variants(CarSpec(name, s, design=design)).roof for s in (a, b)}) == 1]
        usual = sum(within) / len(within)
        typical = {design: _mean(lines) for design, lines in zip(designs, each)}
        kinds = {(name,): _mean([line for (n, _), line in typical.items() if n == name]) for name, _ in designs}
        for what, outlines in (("designs", typical), ("kinds", kinds)):
            between = {(a, b): _apart(outlines[a], outlines[b]) for a, b in itertools.combinations(outlines, 2)}
            print(f"outlines, % of the length: two seeds {100 * usual:.2f}; the nearest {what} "
                  + ", ".join(f"{' '.join(a)}-{' '.join(b)} {100 * d:.2f}"
                              for (a, b), d in sorted(between.items(), key=lambda p: p[1])[:9]), file=sys.stderr)
            if what == "designs":       # a kind's mean blurs what sets its designs apart, so it is only told
                nearest = min(between, key=between.get)
                self.assertGreater(between[nearest], usual, f"{nearest} have nearly one outline: move their ranges apart")
        self.assertLess(_apart(typical[again], _mean(same)), usual)

    def test_twelve_seeds_differ_at_the_face(self):
        """Design, lamps, grille and intake make a face of its own for nearly every one of twelve seeds."""
        for name in dict.fromkeys(name for name, _, _ in _designs()):
            plans = [pick_variants(CarSpec(name, s)) for s in range(12)]
            faces = {(v.design, v.headlights, v.headlight_units, v.grille, v.grille_fill, v.intake) for v in plans}
            self.assertGreaterEqual(len(faces), 10, name)
            self.assertGreaterEqual(len({(v.headlights, v.grille) for v in plans}), 8, name)

    def test_every_tailgate_has_a_grip_and_a_spare_wheel_sits_against_it(self):
        """On all that lift and all that swing. What the rule must flag: a wheel moved off the tail, or into it."""
        seen = Counter()
        for name, design, base in _designs():
            if "rear_wiper" not in {o for row in KINDS[name].designs.values() for o in row.options}:
                continue                        # a boot, whose lid is lifted by its edge
            for seed in range(6):
                plan = plan_car(CarSpec(name, seed, design=design))
                car, spare = plan.meshes(), "spare_wheel" in plan.variants.options
                self.assertTrue(any(p.name == "grip" for p in car.parts), (name, design, seed))
                self.assertIsNone(_spare_problem(plan, car))
                seen[spare] += 1
                for change, rule in ((lambda m: moved(m, (0.0, 0.05, 0.0)), "floats"),
                                     (lambda m: moved(m, (0.0, -0.25, 0.0)), "sunk"),
                                     (lambda m: _deeper(m, 0.15), "deep")) if spare else ():
                    off = replace(car, parts=tuple(replace(p, mesh=change(p.mesh))
                                                   if p.name == "spare_wheel" else p for p in car.parts))
                    self.assertIn(rule, _spare_problem(plan, off).rule)
        self.assertGreater(min(seen[True], seen[False]), 3)

    def test_a_bed_is_hollow_between_its_wheel_houses_and_parted_from_the_cab(self):
        """At each design's own depth, over a floor below the top of the tyres; the slot reaches down past the
        sills' height and the bed starts behind it."""
        for design in KINDS["pickup"].designs:
            for seed in range(4):
                plan = _plan_from(CarSpec("pickup", seed, design=design), replace(KINDS["pickup"].designs[design], options={}))
                cut = dict(plan.meshes().cutters)
                (x0, y0, floor), (x1, y1, _) = bounds([cut["bed"]])
                (_, a, low), (_, b, _) = bounds([cut["cab_gap"]])
                self.assertAlmostEqual(plan.points["bed_floor"][2], floor, places=3)
                self.assertLess(floor, 2 * plan.dims.wheel_radius)
                self.assertTrue(b + 0.03 < y0 < plan.points["bed_gate"][1] <= y1 + 1e-3)
                self.assertLess(low, plan.dims.clearance + 0.12)
                self.assertGreater(a, plan.layout.zones.rear_glass[1])
                house = next(p for p in cut["bed"].verts if floor < p[2] < plan.layout.belt.at(0.0) and 0 < p[0] < x1 - 0.02)
                well = min(abs(x) for x, _, _ in cut["arch_rear"].verts)
                self.assertLess(house[0], well - 0.01, "the wheel well opens into the bed")

    def test_lamps_across_a_bed_gate_are_parted_at_its_line(self):
        """A gate is told from a boot by nothing but its line: a lens that reaches over it is cut there."""
        for design, base in KINDS["pickup"].designs.items():
            for seed, shape in enumerate(("wrap", "rect", "block", "blade", "split", "fin")):
                row = replace(base, taillights=(shape,), taillight_cells=("stacked",))
                self.assertIsNone(_run_problem((CarSpec("pickup", seed, design=design), row, None)), (design, shape))

    def test_a_head_lamp_ends_ahead_of_the_arch_and_its_flare(self):
        """Seeds whose lamps once ran into it, of about one pickup in 600; and a slim lamp runs as far back as its design says."""
        for seed in (938, 1411, 1974, 2245, 2337, 3324):
            self.assertIsNone(_run_problem((CarSpec("pickup", seed), None, None)), seed)
        base = replace(KINDS["pickup"].designs["offroad"], headlights=("slim",), options={})
        ends = [max(y for f in _plan_from(CarSpec("pickup", 3, design="offroad"), replace(base, lamp_wrap=wrap)).footprints
                    if f.name == "headlight_main" for _, y, _ in f.outline) for wrap in ((0.0, 0.0), (0.08, 0.08))]
        self.assertAlmostEqual(ends[1] - ends[0], 0.08, delta=0.03)

    def test_a_skid_plate_shows_from_ahead_and_from_below(self):
        """On every truck that has one. What the rule must flag: a plate drawn up into the body, or one that hangs lower
        than the clearance."""
        seen = 0
        for seed in range(12):
            plan = plan_car(CarSpec("pickup", seed, design="offroad"))
            car = plan.meshes()
            self.assertIsNone(_skid_problem(plan, car))
            if "skid_plate" not in plan.variants.options:
                continue
            seen += 1
            for by, rule in (((0.0, 0.05, 0.0), "buried"), ((0.0, 0.0, 0.05), "buried"), ((0.0, 0.0, -0.05), "clearance")):
                off = replace(car, parts=tuple(replace(p, mesh=moved(p.mesh, by)) if p.name == "skid_plate" else p for p in car.parts))
                self.assertIn(rule, _skid_problem(plan, off).rule)
        self.assertGreater(seen, 5)

    def test_a_skid_plate_ends_under_the_number_plate(self):
        """On trucks where it, or its middle rib, once stood before that: as high as it comes on the others, the rule flags it."""
        for spec in (*(CarSpec("pickup", s) for s in (19, 23, 80095, 80108)), *(CarSpec("pickup", s, design="offroad") for s in (80009, 80256))):
            plan = plan_car(spec)
            car = plan.meshes()
            self.assertIsNone(_skid_problem(plan, car), spec)
            part = next(p for p in plan.parts if p.name == "skid_plate")
            row = wrap_lines(plan.layout, True)[J_ROCKER + 1]
            _, (high,) = part.make(plan.surface, **{**part.size, "top": row[len(row) // 2][2] + 0.075})
            off = replace(car, parts=tuple(replace(p, mesh=high) if p.name == "skid_plate" else p for p in car.parts))
            self.assertIn("number plate", str(_skid_problem(plan, off)), spec)

    def test_a_high_roof_climbs_in_its_own_way_over_doors_as_high_as_the_screen(self):
        """In a step, in a slope or as a cap on a low roof: a step is all up sooner than a slope, and under each the doors
        end where the windscreen does, not at the roof."""
        base, up = KINDS["van"].designs["highroof"], {}
        for climb in ("step", "slope", "cap"):
            for seed in range(4):
                plan = _plan_from(CarSpec("van", seed, design="highroof"), replace(base, climbs=(climb,)))
                self.assertIsNone(car_problem(plan), (climb, seed))
                self.assertEqual(plan.variants.roof_climb, climb)
                self.assertEqual("roof_cap" in {p.name for p in plan.meshes().parts}, climb == "cap")
                head = plan.surface.top(0.0, plan.layout.zones.windscreen[1])
                door = max(z for d in plan.doors if d.name == "front_right" for _, z in d.outline)
                self.assertLess(abs(door - head), 0.15, (climb, seed))
                self.assertGreater(plan.dims.height - door, 0.25, (climb, seed))
                top, ys = plan.layout.top, [plan.layout.zones.windscreen[1] + 0.02 * i for i in range(120)]
                if climb != "cap":
                    half = (head + plan.dims.height) / 2
                    up.setdefault(climb, []).append((next(y for y in ys if top.at(y) > half) - ys[0]) / (plan.dims.height - head))
        self.assertLess(sum(up["step"]), 0.85 * sum(up["slope"]))

    def test_a_tail_without_glass_has_its_doors_all_the_same(self):
        """The line between them runs from the bumper to the roof, with no post, and what is no window is no slit."""
        for design in ("cargo", "highroof"):
            plan = plan_car(CarSpec("van", 2, design=design, roof="van_blind"))
            self.assertIsNone(car_problem(plan))
            self.assertIsNone(plan.layout.zones.rear_glass)
            middle = [p for n in plan.lines if n.name == "doors_rear" for p, _ in n.path]
            top = max(p[2] for n in plan.lines if n.name == "rear" for p, _ in n.path)
            self.assertAlmostEqual(max(p[2] for p in middle), top, delta=0.03)
            names = {p.name for p in plan.meshes().parts}
            self.assertNotIn("door_post", names)
            self.assertLessEqual({"hinge", "handle_rear", "door_rail"}, names)
            door = next(d for d in plan.doors if d.kind == "twin_rear")
            self.assertGreater(max(z for _, z in door.outline), plan.layout.belt.at(0.0) + 0.5)

    def test_a_boot_spoiler_is_as_wide_as_its_lid_and_a_rail_follows_its_roof(self):
        """On every design that can carry one; what the rules must flag is the same part narrower, tilted or on
        down the tail."""
        def with_part(car, name, change):
            return replace(car, parts=tuple(replace(p, mesh=replace(p.mesh, verts=tuple(change(*v) for v in p.mesh.verts)))
                                            if p.name == name else p for p in car.parts))
        seen = Counter()
        for name, design, base in _rows():
            for option in base.options:
                if option not in ("spoiler_lip", "spoiler_wing", "roof_rails", "roof_rack"):
                    continue
                plan = _plan_from(CarSpec(name, 3, design=design), replace(base, options={option: 1.0}))
                car = plan.meshes()
                rail = option.startswith("roof")
                rule = _rail_problem if rail else _spoiler_problem
                self.assertIsNone(rule(plan, car), (name, design, option))
                part = "rails" if rail else "spoiler"
                self.assertTrue(any(p.name == part for p in car.parts), (name, design, option))
                bad = with_part(car, part, (lambda x, y, z: (x, y, z + 0.03 * y)) if rail
                                else (lambda x, y, z: (0.75 * x, y, z)))
                self.assertIn("follow" if rail else "as wide", str(rule(plan, bad)), (name, design, option))
                seen[part] += 1
        self.assertGreater(min(seen["rails"], seen["spoiler"]), 3)

    def test_cladding_is_black_from_arch_to_arch_and_no_other_car_has_it(self):
        """On both sides, under the sill, with a flare round each wheel; the same car without it is painted there."""
        base = KINDS["suv"].designs["crossover"]
        for on in (True, False):
            row = replace(base, options={"cladding": float(on)})
            plan = _plan_from(CarSpec("suv", 1, design="crossover"), row)
            shell, (sill, _) = plan.surface.shell, plan.layout.z_bumper
            low = {role for f, role in zip(shell.faces, shell.roles) for x, y, z in [shell.verts[f[0]]]
                   if abs(x) > 0.8 and abs(y) < 0.7 and z < sill}
            self.assertEqual("trim" in low, on)
            self.assertEqual("arch_flares" in plan.variants.options, on)

    def test_only_a_recipe_asks_for_a_kind(self):
        """Every module of the family but those in kinds/, and what `kind_tests` must flag and pass."""
        problems = [p for path in sorted(pathlib.Path(cars.__file__).parent.glob("*.py"))
                    for p in kind_tests(path.read_text(encoding="utf-8"), path.name)]
        self.assertFalse(problems, "\n".join(problems))
        for bad in ('if roof.startswith("van"): pass', 'x = kind.label == "Van"', "x = 1 if k.pickup else 2",
                    'x = "hatch" in v.roof', 'x = {"suv": 0.2}.get(kind, 0.1)', "def f(van): pass"):
            self.assertTrue(kind_tests(bad, "bad"), bad)
        for good in ('x = door.kind == "sliding"', 'x = d.side == "right"', 'x = "spare_wheel" in options', "x = roof.doors",
                     'DEFAULT = "sedan"  # kind-ok: what the command line builds unasked'):
            self.assertFalse(kind_tests(good, "good"), good)

    def test_a_coarser_car_is_whole_and_its_sidecar_the_same(self):
        """Every kind at its coarsest level: fewer triangles, no part or cut that level 0 has not, and a plan that did not
        change. How its parts meet at each level is in tests/pure_cars_levels.py."""
        for kind in KINDS:
            for seed in (1, 2):
                plan, full = _plan(kind, seed), _car(kind, seed)
                before, car = plan_to_dict(plan), plan.meshes(2)
                self.assertEqual(plan_to_dict(plan), before)
                self.assertLessEqual({n for n, _ in car.cutters}, {n for n, _ in full.cutters})
                self.assertLessEqual({p.name for p in car.parts}, {p.name for p in full.parts})
                self.assertLess(sum(map(triangles, (car.fittings, car.wheel))),
                                0.3 * sum(map(triangles, (full.fittings, full.wheel))), (kind, seed))

    def test_kinds_name_only_what_the_parts_know(self):
        for name, _, kind in _rows():
            self.assertLessEqual(set(kind.headlight_units), set(UNITS), name)
            self.assertLessEqual(set(kind.taillight_cells), set(CELLS), name)
            self.assertLessEqual(set(kind.grille_fills), set(FILLS), name)
            self.assertLessEqual(set(kind.grille_frames), set(FRAMES), name)

    def test_a_coarser_detail_makes_every_round_part_coarser_and_leaves_it_whole(self):
        plan, coarse = _plan("suv", 3), Detail(0.4, 0.004)
        r = plan.dims.wheel_radius
        ra = r + 0.05
        made = {
            "wheel": lambda d: [wheel_mesh(style, r, 0.2, 0.65, d) for style in WHEEL_STYLES],
        }
        for name, make, size in (
                ("arch", parts.arch, (0.0, r, ra, 2.0, 1.2)), ("core", parts.well_core, (0.0, r, ra, 2.5, 0.5, 0.25)),
                ("lip", parts.arch_lip, (plan.wheels[2].hub[1], r, ra, 2.0, 0.3)),
                ("spare wheel", parts.spare_wheel, ((0.0, 2.0, 1.0), 0.35, 0.24, 0.1, "trim")),
                ("exhaust", exhaust, ((0.4, 2.0, 0.3), 0.4, "oval")),
                ("wiper", wiper, ([(0.1 * k, 0.0, 1.0) for k in range(5)], [(0.0, 0.0, 1.0)] * 5,
                                  (0.2, -0.2, 0.9)))):
            made[name] = lambda d, make=make, size=size: _flat_made(
                make(Surface(plan.surface.shell, d), *size))

        def lamps_at(detail):
            face = Surface(plan.surface.shell, detail).face(Place((0.5, -2.0, 0.6), (0.0, 1.0, 0.0)))
            return _flat_made(fog_lamp(face, Shape("round", 0.05, 0.05))) + _flat_made(badge(face, 0.2))
        made["fog lamp and badge"] = lamps_at
        for name, make in made.items():
            full, less = make(FULL), make(coarse)
            self.assertLess(sum(map(triangles, less)), 0.8 * sum(map(triangles, full)), name)
            for mesh in less:
                if name == "wheel":     # its rings are open, and at last its spokes are flat
                    runs = [e for f in mesh.faces for e in zip(f, (*f[1:], f[0]))]
                    self.assertEqual(len(runs), len(set(runs)))
                elif name not in ("fog lamp and badge", "core", "lip"):     # which are open where no one sees
                    self.assertTrue(all(n == 2 for n in _edges(mesh.faces).values()), name)
                    self.assertGreater(signed_volume(mesh), 0.0, name)

    def test_a_ray_view_matches_the_ray_queries(self):
        """`Skin.view`, a grid of the triangles that face the view, gives the hit `cast`
        gives, wherever the body is in the nearer half."""
        for kind in ("sedan", "pickup"):
            rays = _plan(kind, 3).surface.skin
            for d in ((0.0, 1.0, 0.0), norm((-0.4, -1.0, 0.0)), (0.0, 0.0, -1.0)):
                view = rays.view(d)
                compared = 0
                for i in range(-3, 4):
                    for j in range(8):
                        a, b = 0.27 * i, -1.9 + 0.5 * j if d[2] else 0.2 + 0.17 * j
                        hit = rays.cast(add(add(scale(view.ua, a), scale(view.ub, b)),
                                            scale(d, -9.0)), d)
                        seen = view.hit(a, b)
                        if hit and seen:
                            compared += 1
                            self.assertAlmostEqual(dot(hit[0], d), seen[0], places=6)
                self.assertGreater(compared, 15, (kind, d))

    def test_every_seed_plans_with_each_spoiler_and_the_sunroof_forced(self):
        """The sweep's rules on every kind and roof that can carry one, that option alone."""
        self._sweep([(CarSpec(name, seed, roof=roof, design=design),
                      replace(base, options={o: float(o == option) for o in base.options}), option)
                     for name, design, base in _rows() for option in base.options
                     if option.startswith("spoiler") or option == "sunroof"
                     for roof in sorted(set(base.roofs)) for seed in range(2 if design else 8)])

    def test_a_sharp_shoulder_turns_the_body_and_a_soft_one_does_not(self):
        """The crease is in the section itself: the body's lean changes at its row pair."""
        def turn(style):
            row = replace(KINDS["sedan"].designs["sporty"], shoulders=(style,))
            lay = _plan_from(CarSpec("sedan", 3, design="sporty"), row).layout
            sec = half_section(lay, 0.0)
            (x0, z0), (x1, z1), (x2, z2), (x3, z3) = sec[J_CREASE - 1:J_CREASE + 3]
            return math.degrees(math.atan2(x2 - x3, z3 - z2) + math.atan2(x1 - x0, z1 - z0))
        self.assertGreater(turn("full"), 15.0)
        self.assertLess(turn("soft"), 8.0)

    def test_every_shoulder_style_is_reached(self):
        seen = {pick_variants(CarSpec("sedan", s)).shoulder for s in range(40)}
        self.assertEqual(seen, set(SHOULDERS))

    def test_ray_queries_match_testing_every_triangle(self):
        """`RayMesh.near` and `cast` skip triangles for speed and must still give, float
        for float, what testing every triangle gives: the same subset in the same order,
        the same hit and normal. Rays run through shell vertices (an exact tie between
        triangles) and on a grid, along the axes the decals use and off them."""
        for kind in KINDS:
            rm = RayMesh(_plan(kind, 3).surface.shell)
            verts = sorted({p for tri in rm.tris for p in tri})
            for d in ((0.0, -1.0, 0.0), (1.0, 0.0, 0.0), norm((-0.6, 1.0, 0.05))):
                ua = norm(cross(d, (0.0, 0.0, 1.0)))
                ub = cross(ua, d)
                for centre in verts[::max(1, len(verts) // 4)]:
                    ca, cb = dot(centre, ua), dot(centre, ub)
                    box2 = (ca - 0.3, ca + 0.3, cb - 0.2, cb + 0.2)
                    near = rm.near(ua, ub, box2)
                    self.assertEqual(near.tris, _near_every_triangle(rm.tris, ua, ub, box2))
                    origins = [sub(p, scale(d, 4.0)) for p in verts
                               if abs(dot(p, ua) - ca) < 0.25 and abs(dot(p, ub) - cb) < 0.15]
                    origins = origins[::max(1, len(origins) // 8)]
                    origins += [add(sub(centre, scale(d, 4.0)),
                                    add(scale(ua, 0.1 * i), scale(ub, 0.07 * j)))
                                for i in range(-2, 3) for j in range(-2, 3)]
                    for o in origins:
                        for direction in (d, norm(add(d, (0.0, 0.0, 0.3)))):
                            self.assertEqual(near.cast(o, direction),
                                             _cast_every_triangle(near.tris, o, direction),
                                             (kind, o, direction))
                self.assertEqual(rm.cast(origins[0], d), _cast_every_triangle(rm.tris, origins[0], d))

    def test_every_kind_plans_a_closed_outward_shell(self):
        for kind in KINDS:
            for seed in range(4):
                car = _car(kind, seed)
                edges = _edges(car.shell.faces)
                self.assertTrue(all(n == 2 for n in edges.values()), (kind, seed))
                self.assertGreater(signed_volume(car.shell), 2.0, (kind, seed))
                for _, cutter in car.cutters:
                    self.assertGreater(signed_volume(cutter), 0.0, (kind, seed))

    def test_shell_has_no_degenerate_faces(self):
        for kind in KINDS:
            for seed in range(4):
                shell = _car(kind, seed).shell
                smallest = min(face_area(shell, f) for f in shell.faces)
                self.assertGreater(smallest, 1e-5, (kind, seed))

    def test_plan_is_deterministic(self):
        spec = CarSpec("pickup", 7)
        a, b = plan_car(spec), plan_car(spec)
        self.assertEqual(a, b)
        self.assertEqual(plan_to_dict(a), plan_to_dict(b))

    def test_seed_changes_geometry(self):
        for kind in KINDS:
            shells = {_car(kind, s).shell.verts for s in range(6)}
            self.assertEqual(len(shells), 6, kind)

    def test_seed_changes_structure(self):
        """Twelve seeds of a kind must differ in structure, not just proportions."""
        for kind in KINDS:
            looks = set()
            roofs = set()
            for s in range(12):
                v = pick_variants(CarSpec(kind, s))
                roofs.add(v.roof)
                looks.add((v.roof, v.quarter_window, v.shoulder, v.headlights, v.taillights, v.grille,
                           v.intake, v.bumper, v.wheels, v.options))
            self.assertGreaterEqual(len(looks), 11, kind)
            self.assertGreaterEqual(len(roofs), 2, kind)

    def test_seed_streams_differ_per_kind(self):
        def wheels(kind):
            return [pick_variants(CarSpec(kind, s)).wheels for s in range(12)]
        self.assertNotEqual(wheels("sedan"), wheels("coupe"))

    def test_color_seed_changes_paint_only(self):
        base = plan_car(CarSpec("sedan", 3))
        paints = set()
        for cs in range(10):
            other = plan_car(CarSpec("sedan", 3, color_seed=cs))
            self.assertEqual(other.layout, base.layout)
            self.assertEqual(other.parts, base.parts)
            self.assertEqual(other.variants, base.variants)
            paints.add(other.colors["body"])
        self.assertGreaterEqual(len(paints), 4)

    def test_paint_odds_are_realistic(self):
        neutral = {"#f2f2ef", "#e8e6df", "#d9dadb", "#0d0e10", "#1b1c1f", "#5d6166", "#44484d",
                   "#7b7f83", "#b6b9bc", "#a3a7aa"}
        kind = KINDS["sedan"]
        specs = [CarSpec("sedan", 0, color_seed=c) for c in range(300)]
        picks = [pick_colors(kind, s, pick_variants(s))["body"] for s in specs]
        share = sum(p in neutral for p in picks) / len(picks)
        self.assertGreater(share, 0.62)
        self.assertLess(share, 0.9)
        self.assertTrue(set(picks) <= {c for c, _ in PAINTS})

    def test_planned_geometry_is_symmetric(self):
        for kind in KINDS:
            car = _car(kind, 2)
            pts = {(round(x, 5), round(y, 5), round(z, 5)) for x, y, z in car.shell.verts}
            self.assertTrue(all((round(-x, 5), y, z) in pts for x, y, z in pts), kind)
            for part in car.parts:      # one-sided parts apart, a part is its mirror image
                if part.mirrored:
                    half = len(part.mesh.verts) // 2
                    self.assertEqual(part.mesh.verts[half:],
                                     tuple((-x, y, z) for x, y, z in part.mesh.verts[:half]))
            one_sided = {"exhaust", "wipers", "wiper_rear", "handle", "door_rail", "handle_rear"}     # a van slides one door only
            if "spare_wheel" in _plan(kind, 2).variants.options:
                one_sided.add("grip")           # beside the wheel
            for name in sorted({p.name for p in car.parts} - one_sided):
                pts = [v for p in car.parts if p.name == name for v in p.mesh.verts]
                rough = {tuple(round(c * 1e4) + d for c, d in zip(v, step)) for v in pts
                         for step in itertools.product((-1, 0, 1), repeat=3)}
                lost = [v for v in pts
                        if (round(-v[0] * 1e4), *(round(c * 1e4) for c in v[1:])) not in rough]
                self.assertFalse(lost, (kind, name, lost[:3]))

    def test_wheels_sit_inside_the_body_and_on_the_ground(self):
        for kind in KINDS:
            for seed in range(6):
                plan = _plan(kind, seed)
                half = plan.dims.width / 2
                self.assertEqual([w.name for w in plan.wheels], list(WHEELS))
                for w in plan.wheels:
                    self.assertLessEqual(abs(w.hub[0]) + w.width / 2, half + 1e-6, (kind, w))
                    self.assertAlmostEqual(w.hub[2], w.radius, places=4)
                    self.assertEqual(w.steers, w.name.startswith("Wheel_F"))
                    self.assertEqual(w.side, "left" if w.hub[0] > 0 else "right")
                lo = min(p[2] for m in (_car(kind, seed).shell, _car(kind, seed).fittings) for p in m.verts)
                self.assertGreater(lo, 0.05, kind)

    def test_invalid_specs_rejected(self):
        for bad in ({"kind": "tank"}, {"seed": -1}, {"color_seed": -2},
                    {"kind": "sedan", "roof": "crew_cab"}, {"design": "boxy"}, {"kind": "van", "design": "compact"},
                    {"design": "streamline", "roof": "notchback"}, {"wheels": "wire"},
                    {"paint": "red"}):
            with self.assertRaises(ValueError, msg=bad):
                CarSpec(**bad)
        CarSpec("pickup", roof="crew_cab", wheels="steel", paint="#123456")

    def test_overrides_apply(self):
        plan = plan_car(CarSpec("van", 4, roof="van_windowed", wheels="spoke7", paint="#123456"))
        self.assertEqual(plan.variants.roof, "van_windowed")
        self.assertEqual(plan.variants.wheels, "spoke7")
        self.assertEqual(plan.colors["body"], "#123456")
        self.assertGreater(len(plan.layout.zones.side_windows), 2)

    def test_sidecar_content(self):
        plan = plan_car(CarSpec("suv", 5))
        doc = json.loads(json.dumps(plan_to_dict(plan)))
        self.assertEqual(doc["version"], 1)
        self.assertEqual(doc["spec"]["kind"], "suv")
        for key in ("length", "width", "height", "wheelbase", "track", "clearance",
                    "wheel_radius", "front_overhang", "rear_overhang"):
            self.assertGreater(doc["dimensions"][key], 0, key)
        self.assertGreater(doc["width_with_mirrors"], doc["dimensions"]["width"])
        self.assertEqual([w["name"] for w in doc["wheels"]], list(WHEELS))
        self.assertEqual(sum(w["steers"] for w in doc["wheels"]), 2)
        roles = {li["role"] for li in doc["lights"]}
        self.assertLessEqual({"headlight", "taillight"}, roles)
        sides = {d["side"] for d in doc["doors"]}
        self.assertEqual(sides, {"left", "right", "rear"})
        for d in doc["doors"]:
            self.assertGreaterEqual(len(d["outline"]), 4)
        for key in ("fuel_filler", "exhaust", "plate_front", "plate_rear", "mirror_left"):
            self.assertEqual(len(doc["points"][key]), 3, key)
        self.assertIn(doc["variants"]["roof"], KINDS["suv"].roofs)
        self.assertEqual(len(doc["glass"]["side"]), len(doc["glass"]["side_door"]))
        for kind, carried in (("suv", ["front", "rear", None]), ("van", ["front", "sliding", None])):
            glazed = next(p for p in (_plan(kind, s) for s in range(16))
                          if kind == "suv" or p.variants.roof == "van_windowed")
            self.assertEqual(plan_to_dict(glazed)["glass"]["side_door"][:3], carried)
        ahead = plan_to_dict(plan_car(CarSpec("van", 1, design="highroof", roof="van_crew")))["glass"]
        self.assertEqual((ahead["side_door"], ahead["rear"]), ([None, "front", "sliding"], None))

    def test_every_kind_declares_its_triangle_counts(self):
        """A suggestion below a ceiling, and the CLI reads the chosen kind's."""
        parser = argparse.ArgumentParser()
        cars.add_arguments(parser)
        for name, kind in KINDS.items():
            self.assertLess(0, kind.triangle_suggestion, name)
            self.assertLess(kind.triangle_suggestion, kind.triangle_ceiling, name)
            self.assertEqual(cars.triangle_targets(parser.parse_args(["--kind", name])),
                             (kind.triangle_suggestion, kind.triangle_ceiling), name)
