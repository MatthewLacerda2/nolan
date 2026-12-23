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
from concurrent.futures import ProcessPoolExecutor
from dataclasses import fields, replace
from unittest import mock

from families import cars
from families.cars.body import J_CREASE, Surface, half_section, roof_y, stations
from families.cars.kinds import KINDS, PALETTES, SHOULDERS
from families.cars.mesh import (RayMesh, add, bounds, cross, dot, face_area, norm, scale,
                                signed_volume, sub)
from families.cars.parts import ARCH_SEGMENTS
from families.cars.plan import pick_colors, pick_variants, plan_car, plan_to_dict
from families.cars.spec import WHEEL_STYLES, CarSpec


WHEELS = ("Wheel_FL", "Wheel_FR", "Wheel_RL", "Wheel_RR")
TOL = 1e-4
# the sweep's seeds per kind at the default spec: what about a minute of planning buys;
# raise it when the planner gets faster
SWEEP_SEEDS = 120
# seeds that once broke a rule the range above does not reach
NAMED_SEEDS = {"van": (171,)}       # its rear glass lay past the tail's tip
MIN_COLUMN = 0.03           # least width of the faces beside a window edge: twice its frame
MAX_DOOR_FRAME = 0.14       # from a side window's rear edge to its door's, at most, m
MIN_LAMP_FACE = 1e-6        # square metres
SWEEP_PROCESSES = 4
OVERRIDE_SEEDS = 2          # per kind and forced roof or wheel style, in the sweep


def _sweep_problem(plan):
    """The first way `plan` puts a part where it cannot be, or None: a dimension outside
    the kind's range, anything below z = 0, a wheel outside the body's width or its arch
    (`plan.cutters[0]` and `[1]`, the front and rear arch cylinders), a light off the
    body or at the wrong end, a window edge whose frame has no room, a lamp face without
    area, a spoiler off the body, or a sidecar that disagrees with the shell."""
    kind, d = KINDS[plan.spec.kind], plan.dims
    for value, (lo, hi), what in ((d.length, kind.length, "length"), (d.width, kind.width, "width"),
                                  (d.height, kind.height, "height"),
                                  (d.wheelbase, kind.wheelbase, "wheelbase"),
                                  (2 * d.wheel_radius, kind.wheel_diameter, "wheel diameter")):
        if not lo - 1e-3 <= value <= hi + 1e-3:
            return f"{what} {value} is outside the kind's {lo}-{hi}"
    blo, bhi = bounds([plan.shell, plan.parts])
    if problem := (_frame_problem(plan.layout) or _lamp_problem(plan) or _spoiler_problem(plan)
                   or _sidecar_problem(plan)):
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


def _pieces(mesh, keep):
    """The connected pieces of the faces whose role passes `keep`, each a list of faces."""
    faces = [f for f, role in zip(mesh.faces, mesh.roles) if keep(role)]
    parent = list(range(len(mesh.verts)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for f in faces:
        for i in f[1:]:
            parent[root(i)] = root(f[0])
    found = {}
    for f in faces:
        found.setdefault(root(f[0]), []).append(f)
    return list(found.values())


def _points(mesh, faces):
    return [mesh.verts[i] for i in sorted({i for f in faces for i in f})]


def _lamp_problem(plan):
    for f, role in zip(plan.parts.faces, plan.parts.roles):
        if role in ("headlight", "taillight") and face_area(plan.parts, f) < MIN_LAMP_FACE:
            return f"a {role} face without area at {plan.parts.verts[f[0]]}"
    return None


def _spoiler_problem(plan):
    """The first spoiler that floats or hangs past the tail. A spoiler's pieces are the
    body-coloured ones high on the back half of the car, behind the mirrors; narrow ones
    are a wing's struts."""
    if not any(o.startswith("spoiler") for o in plan.variants.options):
        return None
    pieces = [p for p in (_points(plan.parts, f)
                          for f in _pieces(plan.parts, lambda role: role == "body"))
              if min(y for _, y, _ in p) > 0.5
              and min(z for _, _, z in p) > plan.dims.clearance + 0.5]
    if not pieces:
        return "a spoiler is fitted but none is there"
    shell = Surface(plan.shell)

    def struts(p):
        return max(x for x, _, _ in p) - min(x for x, _, _ in p) < 0.1
    # the tail face just under a boot spoiler; a roof spoiler may overhang the rear glass
    foot = min(z for p in pieces for _, _, z in p)
    heights = [plan.dims.height * k / 20 for k in range(5, 20)] \
        if "spoiler_roof" in plan.variants.options else [foot - 0.02 * k for k in range(1, 6)]
    wing = [p for p in pieces if not struts(p)] if any(map(struts, pieces)) else []
    for p in pieces:
        for x in {x for x, _, _ in p}:
            at_x = [(y, z) for xx, y, z in p if xx == x]
            behind = [shell.cast(1, x, z) for z in heights]
            tail = max((hit[1] for hit in behind if hit), default=-9.0)
            if max(y for y, _ in at_x) > tail + 0.01:
                return f"a spoiler hangs {max(y for y, _ in at_x) - tail:.3f} m past the tail"
            if p in wing:
                continue
            # a foot is the underside: at least its front edge is in the body, both on a strut
            feet = sorted((min(z for yy, z in at_x if yy == y), y) for y in {y for y, _ in at_x})
            gaps = [z - hit[2] if (hit := shell.cast(2, x, y)) else 1.0 for z, y in feet]
            gap = max(gaps) if struts(p) else min(gaps)
            if gap > 0.0:
                return f"a spoiler floats {gap:.3f} m above the body at x = {x:.2f}"
    if wing and min(max(z for _, _, z in p) for p in pieces if struts(p)) < \
            min(z for _, _, z in wing[0]):
        return "a wing stands clear of its struts"
    return None


def _outside(p, polygon):
    """How far point `p` lies outside `polygon`; 0 inside it."""
    y, z = p
    inside, near = False, 1e30
    for (y0, z0), (y1, z1) in zip(polygon, (*polygon[1:], polygon[0])):
        if (z0 > z) != (z1 > z) and y < y0 + (z - z0) * (y1 - y0) / (z1 - z0):
            inside = not inside
        length = (y1 - y0) ** 2 + (z1 - z0) ** 2
        t = min(1.0, max(0.0, ((y - y0) * (y1 - y0) + (z - z0) * (z1 - z0)) / max(length, 1e-12)))
        near = min(near, math.hypot(y - y0 - t * (y1 - y0), z - z0 - t * (z1 - z0)))
    return 0.0 if inside else near


def _sidecar_problem(plan):
    doc = json.loads(json.dumps(plan_to_dict(plan)))
    return _glass_problem(plan) or _screen_problem(plan, doc) or _door_problem(plan, doc)


def _glass_problem(plan):
    """The first glass the plan announces that the shell does not have, or has besides."""
    zones = plan.layout.zones
    screens = len(_pieces(plan.shell, lambda role: role == "glass"))
    want = [n for n in ("windscreen", "rear_glass", "sunroof") if getattr(zones, n)]
    if screens != len(want):
        return f"the plan has {want}, the shell {screens} of them"
    sides = len(_pieces(plan.shell, lambda role: role == "window"))
    if sides != 2 * len(zones.side_windows):
        return f"the plan has {len(zones.side_windows)} windows a side, the shell {sides} in all"
    return None


def _screen_problem(plan, doc):
    """The first screen or sunroof that is not where the sidecar says, on the centreline."""
    screens = sorted([y for x, y, _ in _points(plan.shell, faces) if abs(x) < 1e-9]
                     for faces in _pieces(plan.shell, lambda role: role == "glass"))
    names = [n for n in ("windscreen", "sunroof", "rear") if doc["glass"][n]]
    if len(screens) != len(names):
        return f"the shell has {len(screens)} screens, the sidecar {names}"
    for name, ys in zip(names, screens):
        if max(abs(a - b) for a, b in zip(doc["glass"][name], (min(ys), max(ys)))) > 1e-3:
            return f"the sidecar's {name} is not at {min(ys):.3f} to {max(ys):.3f}"
    return None


def _door_problem(plan, doc):
    """The first side door whose outline does not hold its window, or stands off it."""
    windows = sorted([(y, z) for x, y, z in _points(plan.shell, faces)]
                     for faces in _pieces(plan.shell, lambda role: role == "window")
                     if plan.shell.verts[faces[0][0]][0] < 0)
    doors = [d for d in doc["doors"] if d["side"] == "right"]
    for window, door in zip(windows, doors):        # any more windows are fixed
        out = max(_outside(p, door["outline"]) for p in window)
        if out > 1e-3:
            return f"{door['name']}: {out:.3f} m of its window lies outside its outline"
        y, z = max(window, key=lambda p: p[0] + 1.5 * p[1])     # the window's top rear corner
        if _outside((y + MAX_DOOR_FRAME, z - 0.05), door["outline"]) == 0.0:
            return f"{door['name']} ends more than {MAX_DOOR_FRAME} m behind its window"
    return None


def _run_problem(run):
    """Plan one car and hold the sweep's rules on it. `run` is its spec, the row to plan it
    from in place of its kind's (or None) and an option the seed must have picked (or None)."""
    spec, kind, option = run
    try:
        with mock.patch.dict(KINDS, {spec.kind: kind or KINDS[spec.kind]}):
            plan = plan_car(spec)
        if option and option not in plan.variants.options:
            return f"{option} was not fitted"
        return _sweep_problem(plan)
    except Exception as e:  # noqa: BLE001 - any raise is a seed to report
        return f"does not plan: {e!r}"


def sweep_problems(runs, processes=SWEEP_PROCESSES):
    """(run, problem) of every run that has one; the runs are shared out over processes."""
    with ProcessPoolExecutor(processes) as pool:
        return [(run, p) for run, p in zip(runs, pool.map(_run_problem, runs, chunksize=8)) if p]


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
    def _sweep(self, runs):
        start = time.time()
        problems = sweep_problems(runs)
        print(f"sweep: {len(runs)} plans in {time.time() - start:.1f} s", file=sys.stderr)
        self.assertFalse(problems, "\n".join(f"{run[0]}, {run[2]}: {p}" for run, p in problems[:9]))

    def test_every_seed_plans_and_every_part_sits_on_the_car(self):
        """The sweep: SWEEP_SEEDS of every kind at the default spec, OVERRIDE_SEEDS of
        every kind with each roof and wheel style it allows forced, and a few more seeds,
        huge ones among them. Each plans without raising and puts every part where it can be
        (`_sweep_problem`). A seed that cannot plan is a range to fix, never one to skip."""
        runs = []
        for name, kind in KINDS.items():
            overrides = ([{"roof": r} for r in sorted(set(kind.roofs))]
                         + [{"wheels": w} for w in WHEEL_STYLES])
            seeds = [*range(SWEEP_SEEDS), *NAMED_SEEDS.get(name, ()), 10 ** 9, 2 ** 31 - 1]
            runs += [CarSpec(name, seed) for seed in seeds]
            runs += [CarSpec(name, seed, **o) for o in overrides for seed in range(OVERRIDE_SEEDS)]
        self._sweep([(spec, None, None) for spec in runs])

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
        self._sweep([(CarSpec("sedan", seed, roof=roof), kind, None) for kind in forced
                     for roof in sorted(set(kind.roofs)) for seed in range(3)])

    def test_every_seed_plans_with_each_spoiler_and_the_sunroof_forced(self):
        """The sweep's rules on every kind and roof that can carry one, that option alone."""
        self._sweep([(CarSpec(name, seed, roof=roof),
                      replace(base, options={o: float(o == option) for o in base.options}), option)
                     for name, base in KINDS.items() for option in base.options
                     if option.startswith("spoiler") or option == "sunroof"
                     for roof in sorted(set(base.roofs)) for seed in range(8)])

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
        kind = KINDS["sedan"]
        specs = [CarSpec("sedan", 0, color_seed=c) for c in range(300)]
        picks = [pick_colors(kind, s, pick_variants(kind, s))["body"] for s in specs]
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
