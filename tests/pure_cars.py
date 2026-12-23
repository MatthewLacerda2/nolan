"""Tests for the cars family, without Blender: its plans, sidecar and seed sweep. Run with
the system's Python:

    make test-pure T=tests/pure_cars.py

What needs a built mesh is in tests/test_cars.py.
"""
import argparse
import json
import math
import sys
import time
import unittest
from collections import Counter
from dataclasses import fields, replace
from unittest import mock

from families import cars
from families.cars.body import J_CREASE, half_section, roof_y, stations
from families.cars.kinds import KINDS, PALETTES, SHOULDERS
from families.cars.mesh import (RayMesh, add, bounds, cross, dot, face_area, norm, scale,
                                signed_volume, sub)
from families.cars.parts import ARCH_SEGMENTS
from families.cars.plan import pick_variants, plan_car, plan_to_dict
from families.cars.spec import WHEEL_STYLES, CarSpec


WHEELS = ("Wheel_FL", "Wheel_FR", "Wheel_RL", "Wheel_RR")
TOL = 1e-4
# the sweep's seeds per kind at the default spec: what about a minute of planning buys;
# raise it when the planner gets faster
SWEEP_SEEDS = 120
MIN_COLUMN = 0.03           # least width of the faces beside a window edge: twice its frame
OVERRIDE_SEEDS = 2          # per kind and forced roof or wheel style, in the sweep


def _sweep_problem(plan):
    """The first way `plan` puts a part where it cannot be, or None: a dimension outside
    the kind's range, anything below z = 0, a wheel outside the body's width or its arch
    (`plan.cutters[0]` and `[1]`, the front and rear arch cylinders), a light off the
    body or at the wrong end, or a window edge whose frame has no room."""
    kind, d = KINDS[plan.spec.kind], plan.dims
    for value, (lo, hi), what in ((d.length, kind.length, "length"), (d.width, kind.width, "width"),
                                  (d.height, kind.height, "height"),
                                  (d.wheelbase, kind.wheelbase, "wheelbase"),
                                  (2 * d.wheel_radius, kind.wheel_diameter, "wheel diameter")):
        if not lo - 1e-3 <= value <= hi + 1e-3:
            return f"{what} {value} is outside the kind's {lo}-{hi}"
    blo, bhi = bounds([plan.shell, plan.parts])
    if problem := _frame_problem(plan.layout):
        return problem
    if blo[2] < 0.0:
        return f"the body reaches {blo[2]:.4f} m below the ground"
    for w in plan.wheels:
        if abs(w.hub[0]) + w.width / 2 > d.width / 2 + 1e-6:
            return f"{w.name} stands out of the body's width"
        if abs(w.hub[2] - w.radius) > TOL:
            return f"{w.name} does not stand on the ground"
        alo, ahi = bounds([plan.cutters[0 if w.steers else 1]])
        centre = ((alo[1] + ahi[1]) / 2, (alo[2] + ahi[2]) / 2)
        inner = (ahi[1] - alo[1]) / 2 * math.cos(math.pi / ARCH_SEGMENTS)   # the apothem
        if math.dist(centre, w.hub[1:]) + w.radius > inner + 1e-6:
            return f"{w.name} does not fit inside its wheel arch"
    for light in plan.lights:
        x, y, z = light.centre
        if not (abs(x) <= d.width / 2 + 0.02 and blo[1] - 0.02 <= y <= bhi[1] + 0.02
                and 0.0 < z <= bhi[2]):
            return f"{light} is off the body"
        if (y < 0) != (light.role == "headlight"):
            return f"{light} is at the wrong end of the car"
    return None


def _frame_problem(lay):
    """The first window edge that leaves its frame no room (a column of faces beside it
    narrower than the frame folds over), or a grid that slides back over itself, or None."""
    ys = stations(lay)
    roof = [roof_y(lay, y) for y in ys]
    if any(b <= a for a, b in zip(roof, roof[1:])):
        return "the leaning windows fold the roof's stations over"
    zones = lay.zones
    spans = [s for s in (zones.windscreen, zones.rear_glass, zones.sunroof, *zones.side_windows)
             if s]
    last = lay.rear.y - lay.rear.radius     # a hatch's glass runs into the rounded tail
    for edge in (y for s in spans for y in s if y < last - 0.02):
        k = min(range(len(ys)), key=lambda i: abs(ys[i] - edge))
        if abs(ys[k] - edge) > 1e-9:
            return f"no station at the window edge {edge:.3f}"
        near = min(abs(y - edge) for i, y in enumerate(ys) if i != k and y < last)
        if near < MIN_COLUMN:
            return f"a column {near:.4f} m wide beside the window edge {edge:.3f}"
    return None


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


class PlanTests(unittest.TestCase):
    def test_every_seed_plans_and_every_part_sits_on_the_car(self):
        """The sweep: SWEEP_SEEDS of every kind at the default spec, OVERRIDE_SEEDS of
        every kind with each roof and wheel style it allows forced, and a few huge seeds.
        Each plans without raising and puts every part where it can be
        (`_sweep_problem`). A seed that cannot plan is a range to fix, never one to skip."""
        start = time.time()
        count = 0
        for name, kind in KINDS.items():
            overrides = ([{"roof": r} for r in sorted(set(kind.roofs))]
                         + [{"wheels": w} for w in WHEEL_STYLES])
            runs = [({}, seed) for seed in [*range(SWEEP_SEEDS), 10 ** 9, 2 ** 31 - 1]]
            runs += [(o, seed) for o in overrides for seed in range(OVERRIDE_SEEDS)]
            for kwargs, seed in runs:
                spec = CarSpec(kind=name, seed=seed, **kwargs)
                try:
                    plan = plan_car(spec)
                except Exception as e:  # noqa: BLE001 - any raise is a seed to report
                    self.fail(f"{spec} does not plan: {e!r}")
                self.assertIsNone(_sweep_problem(plan), spec)
                count += 1
        print(f"sweep: {count} plans in {time.time() - start:.1f} s", file=sys.stderr)

    def test_every_seed_plans_with_each_crease_option_forced(self):
        """The sweep's rules on the sedan with each shoulder style alone, every option
        fitted, none fitted, and every range at its smallest and at its largest."""
        base = KINDS["sedan"]
        ranges = [f.name for f in fields(base) if isinstance(getattr(base, f.name), tuple)
                  and len(getattr(base, f.name)) == 2
                  and all(isinstance(x, (int, float)) for x in getattr(base, f.name))]
        forced = [replace(base, shoulders=(s,)) for s in SHOULDERS]
        forced += [replace(base, options={o: p for o in base.options}) for p in (0.0, 1.0)]
        for end in (0, 1):
            forced.append(replace(
                base, shelf=tuple((r[end], r[end]) for r in base.shelf),
                **{name: (getattr(base, name)[end],) * 2 for name in ranges
                   if name not in ("length", "width", "height", "wheelbase")}))
        for i, kind in enumerate(forced):
            for roof in sorted(set(kind.roofs)):
                for seed in range(3):
                    spec = CarSpec("sedan", seed, roof=roof)
                    with mock.patch.dict(KINDS, sedan=kind):
                        plan = plan_car(spec)
                    self.assertIsNone(_sweep_problem(plan), (i, spec))

    def test_a_sharp_shoulder_turns_the_body_and_a_soft_one_does_not(self):
        """The crease is in the section itself: the body's lean changes at its row pair."""
        def turn(style):
            with mock.patch.dict(KINDS, sedan=replace(KINDS["sedan"], shoulders=(style,))):
                lay = plan_car(CarSpec("sedan", 3)).layout
            sec = half_section(lay, 0.0)
            (x0, z0), (x1, z1), (x2, z2), (x3, z3) = sec[J_CREASE - 1:J_CREASE + 3]
            return math.degrees(math.atan2(x2 - x3, z3 - z2) + math.atan2(x1 - x0, z1 - z0))
        self.assertGreater(turn("full"), 15.0)
        self.assertLess(turn("soft"), 8.0)

    def test_every_shoulder_style_is_reached(self):
        seen = {plan_car(CarSpec("sedan", s)).variants.shoulder for s in range(40)}
        self.assertEqual(seen, set(KINDS["sedan"].shoulders))

    def test_ray_queries_match_testing_every_triangle(self):
        """`RayMesh.near` and `cast` skip triangles for speed and must still give, float
        for float, what testing every triangle gives: the same subset in the same order,
        the same hit and normal. Rays run through shell vertices (an exact tie between
        triangles) and on a grid, along the axes the decals use and off them."""
        for kind in KINDS:
            rm = RayMesh(plan_car(CarSpec(kind, 3)).shell)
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
                plan = plan_car(CarSpec(kind, seed))
                edges = _edges(plan.shell.faces)
                self.assertTrue(all(n == 2 for n in edges.values()), (kind, seed))
                self.assertGreater(signed_volume(plan.shell), 2.0, (kind, seed))
                for cutter in plan.cutters:
                    self.assertGreater(signed_volume(cutter), 0.0, (kind, seed))

    def test_shell_has_no_degenerate_faces(self):
        for kind in KINDS:
            for seed in range(4):
                shell = plan_car(CarSpec(kind, seed)).shell
                smallest = min(face_area(shell, f) for f in shell.faces)
                self.assertGreater(smallest, 1e-5, (kind, seed))

    def test_plan_is_deterministic(self):
        spec = CarSpec("pickup", 7)
        a, b = plan_car(spec), plan_car(spec)
        self.assertEqual(a, b)
        self.assertEqual(plan_to_dict(a), plan_to_dict(b))

    def test_seed_changes_geometry(self):
        for kind in KINDS:
            shells = {plan_car(CarSpec(kind, s)).shell.verts for s in range(12)}
            self.assertEqual(len(shells), 12, kind)

    def test_seed_changes_structure(self):
        """Twelve seeds of a kind must differ in structure, not just proportions."""
        for kind in KINDS:
            looks = set()
            roofs = set()
            for s in range(12):
                v = plan_car(CarSpec(kind, s)).variants
                roofs.add(v.roof)
                looks.add((v.roof, v.quarter_window, v.shoulder, v.headlights, v.taillights, v.grille,
                           v.intake, v.bumper, v.wheels, v.options))
            self.assertGreaterEqual(len(looks), 11, kind)
            self.assertGreaterEqual(len(roofs), 2, kind)

    def test_seed_streams_differ_per_kind(self):
        def wheels(kind):
            return [pick_variants(KINDS[kind], CarSpec(kind, s)).wheels for s in range(12)]
        self.assertNotEqual(wheels("sedan"), wheels("coupe"))

    def test_color_seed_changes_paint_only(self):
        base = plan_car(CarSpec("sedan", 3))
        paints = set()
        for cs in range(10):
            other = plan_car(CarSpec("sedan", 3, color_seed=cs))
            self.assertEqual(other.shell, base.shell)
            self.assertEqual(other.parts.verts, base.parts.verts)
            self.assertEqual(other.variants, base.variants)
            paints.add(other.colors["body"])
        self.assertGreaterEqual(len(paints), 4)

    def test_paint_odds_are_realistic(self):
        neutral = {"#f2f2ef", "#e8e6df", "#d9dadb", "#0d0e10", "#1b1c1f", "#5d6166", "#44484d",
                   "#7b7f83", "#b6b9bc", "#a3a7aa"}
        picks = [plan_car(CarSpec("sedan", 0, color_seed=c)).colors["body"] for c in range(300)]
        share = sum(p in neutral for p in picks) / len(picks)
        self.assertGreater(share, 0.62)
        self.assertLess(share, 0.9)
        self.assertTrue(set(picks) <= {c for c, _ in PALETTES["car"]})

    def test_dimensions_inside_the_kind_ranges(self):
        for name, kind in KINDS.items():
            for seed in range(10):
                plan = plan_car(CarSpec(name, seed))
                d = plan.dims
                for value, (lo, hi), what in ((d.length, kind.length, "length"),
                                              (d.width, kind.width, "width"),
                                              (d.height, kind.height, "height"),
                                              (d.wheelbase, kind.wheelbase, "wheelbase"),
                                              (2 * d.wheel_radius, kind.wheel_diameter, "wheel")):
                    self.assertGreaterEqual(value, lo - 1e-3, (name, seed, what))
                    self.assertLessEqual(value, hi + 1e-3, (name, seed, what))

    def test_planned_geometry_is_symmetric(self):
        for kind in KINDS:
            plan = plan_car(CarSpec(kind, 2))
            pts = {(round(x, 5), round(y, 5), round(z, 5)) for x, y, z in plan.shell.verts}
            self.assertTrue(all((round(-x, 5), y, z) in pts for x, y, z in pts), kind)
            ex = plan.points["exhaust"]
            pts = {(round(x, 5), round(y, 5), round(z, 5)) for x, y, z in plan.parts.verts
                   if abs(abs(x) - abs(ex[0])) > 0.06 or abs(z - ex[2]) > 0.06}
            missing = [p for p in pts if (round(-p[0], 5), p[1], p[2]) not in pts]
            self.assertFalse(missing, (kind, missing[:3]))

    def test_wheels_sit_inside_the_body_and_on_the_ground(self):
        for kind in KINDS:
            for seed in range(6):
                plan = plan_car(CarSpec(kind, seed))
                half = plan.dims.width / 2
                self.assertEqual([w.name for w in plan.wheels], list(WHEELS))
                for w in plan.wheels:
                    self.assertLessEqual(abs(w.hub[0]) + w.width / 2, half + 1e-6, (kind, w))
                    self.assertAlmostEqual(w.hub[2], w.radius, places=4)
                    self.assertEqual(w.steers, w.name.startswith("Wheel_F"))
                    self.assertEqual(w.side, "left" if w.hub[0] > 0 else "right")
                lo = min(min(p[2] for p in plan.shell.verts), min(p[2] for p in plan.parts.verts))
                self.assertGreater(lo, 0.05, kind)

    def test_invalid_specs_rejected(self):
        for bad in ({"kind": "tank"}, {"seed": -1}, {"color_seed": -2},
                    {"kind": "sedan", "roof": "crew_cab"}, {"wheels": "wire"},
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
        self.assertEqual(roles, {"headlight", "taillight"})
        sides = {d["side"] for d in doc["doors"]}
        self.assertEqual(sides, {"left", "right", "rear"})
        for d in doc["doors"]:
            self.assertGreaterEqual(len(d["outline"]), 4)
        for key in ("fuel_filler", "exhaust", "plate_front", "plate_rear", "mirror_left"):
            self.assertEqual(len(doc["points"][key]), 3, key)
        self.assertIn(doc["variants"]["roof"], KINDS["suv"].roofs)
        self.assertTrue(doc["glass"]["side"])

    def test_every_kind_declares_its_triangle_counts(self):
        """A suggestion below a ceiling, and the CLI reads the chosen kind's."""
        parser = argparse.ArgumentParser()
        cars.add_arguments(parser)
        for name, kind in KINDS.items():
            self.assertLess(0, kind.triangle_suggestion, name)
            self.assertLess(kind.triangle_suggestion, kind.triangle_ceiling, name)
            self.assertEqual(cars.triangle_targets(parser.parse_args(["--kind", name])),
                             (kind.triangle_suggestion, kind.triangle_ceiling), name)
