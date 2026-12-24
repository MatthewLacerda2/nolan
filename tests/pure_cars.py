"""Tests for the cars family, without Blender: its plans, sidecar and seed sweep. Run with
plain Python:

    make test-pure T=tests/pure_cars.py

What needs a built mesh is in tests/test_cars.py.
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

from core.mesh import (FULL, Detail, add, bounds, cross, dot, face_area, face_normal, lerp, norm, scale,
                       signed_volume, sub, triangles)
from core.rays import RayMesh
from families import cars
from families.cars import parts, shape
from families.cars.body import J_CREASE, Surface, glass_columns, half_section, roof_y, stations
from families.cars.fittings import FILLS, FRAMES, badge, exhaust, wiper
from families.cars.kind import PAINTS, SHOULDERS
from families.cars.kinds import KINDS
from families.cars.laid import Place, across
from families.cars.lamps import UNITS, Shape, fog_lamp
from families.cars.parts import ARCH_SEGMENTS, WELD, wheel_mesh
from families.cars.plan import pick_colors, pick_variants, plan_car, plan_to_dict
from families.cars.spec import WHEEL_STYLES, CarSpec
from families.cars.tails import CELLS
from tests.sweep import sweep_problems


WHEELS = ("Wheel_FL", "Wheel_FR", "Wheel_RL", "Wheel_RR")
TOL = 1e-4
SWEEP_SEEDS = 40            # per kind at the default spec, in the sweep
MIN_COLUMN = 0.03           # least width of the faces beside a window edge: twice its frame
MAX_DOOR_FRAME = 0.14       # from a side window's rear edge to its door's, at most, m
MIN_FACE = 1e-8             # of any part, square metres
MIN_LAMP_FACE = 1e-6        # of a lamp
OVERRIDE_SEEDS = 2          # per kind and forced roof or wheel style, in the sweep
DRAWN_SPECS = 12            # per kind, drawn over all it accepts (`drawn_runs`)
ALWAYS = {"sill", "headlight", "taillight", "plate_front", "plate_rear", "handle", "mirror", "wipers",
          "exhaust"}        # parts every car wears
OPTION_PARTS = {"roof_rails": "rails", "roof_rack": "rack", "bull_bar": "bull_bar",
                "spare_wheel": "spare_wheel", "running_boards": "running_board",
                "arch_flares": "arch_flare", "bed_cover": "bed_cover"}
LAID_OVER = {("grille", "plate"), ("intake", "plate")}      # pockets a plate may stand before
# (line, footprint): a line that runs under or round the part
LINE_UNDER = {("rear", "taillight_main"),       # `_bridge_problem` holds the panes apart
              ("bumper_front", "grille")}       # a tall grille hangs over it
BOTH_SIDES = {"door_front", "door_rear", "tailgate"}        # lines drawn on the left only


def _sweep_problem(plan):
    """The first way `plan` puts a part where it cannot be, or None: a dimension outside
    the kind's range, anything below z = 0, a wheel outside the body's width or its arch
    (the first two cutters, the arch cylinders), a light off the body or at the wrong end, a
    window edge whose frame has no room, a part that is missing, loose, without area or
    across another, a spoiler off the body, or a sidecar that disagrees with the shell."""
    kind, d, car = KINDS[plan.spec.kind], plan.dims, plan.meshes()
    for value, (lo, hi), what in ((d.length, kind.length, "length"), (d.width, kind.width, "width"),
                                  (d.height, kind.height, "height"),
                                  (d.wheelbase, kind.wheelbase, "wheelbase"),
                                  (2 * d.wheel_radius, kind.wheel_diameter, "wheel diameter")):
        if not lo - 1e-3 <= value <= hi + 1e-3:
            return f"{what} {value} is outside the kind's {lo}-{hi}"
    blo, bhi = bounds([car.shell, *(part.mesh for part in car.parts)])
    if problem := (_frame_problem(plan.layout) or _part_problem(plan, car)
                   or _footprint_problem(plan, car) or _line_problem(plan)
                   or _winding_problem(plan, car) or _tail_problem(plan, car)
                   or _variant_problem(plan, car) or _spoiler_problem(plan, car)
                   or _sidecar_problem(plan, car)):
        return problem
    if blo[2] < 0.0:
        return f"the body reaches {blo[2]:.4f} m below the ground"
    for w in plan.wheels:
        if abs(w.hub[0]) + w.width / 2 > d.width / 2 + 1e-6:
            return f"{w.name} stands out of the body's width"
        if abs(w.hub[2] - w.radius) > TOL:
            return f"{w.name} does not stand on the ground"
        alo, ahi = bounds([car.cutters[0 if w.steers else 1][1]])
        centre = ((alo[1] + ahi[1]) / 2, (alo[2] + ahi[2]) / 2)
        inner = (ahi[1] - alo[1]) / 2 * math.cos(math.pi / ARCH_SEGMENTS)   # the apothem
        if math.dist(centre, w.hub[1:]) + w.radius > inner + 1e-6:
            return f"{w.name} does not fit inside its wheel arch"
    for light in plan.lights:
        x, y, z = light.centre
        if not (abs(x) <= d.width / 2 + 0.02 and blo[1] - 0.02 <= y <= bhi[1] + 0.02
                and 0.0 < z <= bhi[2]):
            return f"{light} is off the body"
        if (y < 0) != (light.role != "taillight"):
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


@functools.cache
def _plan(kind, seed):
    """The plan of a seed that several tests read."""
    return plan_car(CarSpec(kind, seed))


@functools.cache
def _car(kind, seed):
    """Its meshes."""
    return _plan(kind, seed).meshes()


class _Inside:
    """Whether a point is in the uncut body, seen from its sides, its ends and above."""

    def __init__(self, rays):
        self.views = [rays.view(d) for d in ((0.0, 1.0, 0.0), (0.0, -1.0, 0.0), (-1.0, 0.0, 0.0),
                                             (0.0, 0.0, -1.0))]

    def __call__(self, p):
        p = (abs(p[0]), *p[1:])
        for view in self.views:
            hit = view.hit(dot(p, view.ua), dot(p, view.ub))
            if hit is None and view.d[1]:
                continue            # an end's view keeps to its own half of the body
            if hit is None or dot(p, view.d) < hit[0] + 5e-4:
                return False
        return True


def _expected(v):
    """The names of the parts and shut lines a car with these variants has."""
    names, opts = set(ALWAYS), set(v.options)
    names |= {"grille"} if v.grille != "none" else set()
    names |= {"intake"} if v.intake != "none" else set()
    if "fog_lights" in opts:
        names.add("fog")
    elif v.intake == "trio":
        names.add("intake_side")
    names |= {"strip"} if v.bumper.startswith("strip") else set()
    names |= {"repeater"} if v.repeater == "wing" else set()
    names |= {part for option, part in OPTION_PARTS.items() if option in opts}
    names |= {"spoiler"} if any(o.startswith("spoiler") for o in opts) else set()
    lines = {"door_front", "bonnet", "bumper_front", "bumper_rear", "fuel_filler"}
    return names, lines


def _part_problem(plan, car):
    """The first part the variants name that is not there, the first face without area, and
    the first piece that touches neither the body nor a piece of its own part that does."""
    names, lines = _expected(plan.variants)
    if missing := (names - {p.name for p in car.parts}) | (lines - {n.name for n in plan.lines}):
        return f"no {sorted(missing)[0]}, though the car has one"
    inside = _Inside(plan.surface.skin)
    held, loose = {}, []
    for part in car.parts:
        mesh = part.mesh
        for f in mesh.faces[:len(mesh.faces) // (2 if part.mirrored else 1)]:
            if face_area(mesh, f) < (MIN_LAMP_FACE if "light" in part.name else MIN_FACE):
                return f"a {part.name} face without area at {mesh.verts[f[0]]}"
        verts = mesh.verts[:len(mesh.verts) // 2] if part.mirrored else mesh.verts
        box = bounds([replace(mesh, verts=verts)])
        if any(inside(p) for p in verts[::3]) or any(inside(p) for p in verts):
            held.setdefault(part.name, []).append(box)
        else:
            loose.append((part.name, box))
    while loose:        # what stands on a held piece holds the next: a rack on its rails
        rest = []
        for name, box in loose:
            on = [b for n in (name, "rails" if name == "rack" else name) for b in held.get(n, ())]
            if any(all(a0 <= b1 + 1e-3 and b0 <= a1 + 1e-3 for a0, a1, b0, b1 in
                       zip(*box, *other)) for other in on):
                held.setdefault(name, []).append(box)
            else:
                rest.append((name, box))
        if len(rest) == len(loose):
            return f"a piece of {rest[0][0]} floats at {rest[0][1]}"
        loose = rest
    return None


def _crosses(one, two):
    """Whether two convex outlines overlap: no edge of either has the other all outside."""
    for a, b in ((one, two), (two, one)):
        turn = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(a, (*a[1:], a[0])))
        for p, q in zip(a, (*a[1:], a[0])):
            nx, nz = (q[1] - p[1]) * turn, (p[0] - q[0]) * turn
            if nx == nz == 0:
                continue
            edge = nx * p[0] + nz * p[1]
            if all(nx * x + nz * z >= edge for x, z in b):
                return False
    return True


def _seen_from(toward):
    """(ua, ub) of the plane seen along `toward`, a direction that is not upright."""
    ua = norm(cross(toward, (0.0, 0.0, 1.0)))
    return ua, cross(ua, toward)


def _flat(points, axes):
    return [(dot(p, axes[0]), dot(p, axes[1])) for p in points]


def _box(points):
    xs, ys, zs = zip(*points)
    return min(xs), min(ys), min(zs), max(xs), max(ys), max(zs)


def _meet(a, b, slack=0.0):
    """Whether two boxes meet."""
    return (a[0] <= b[3] + slack and b[0] <= a[3] + slack and a[1] <= b[4] + slack
            and b[1] <= a[4] + slack and a[2] <= b[5] + slack and b[2] <= a[5] + slack)


def _overlap(one, two):
    """Whether two footprints cover the same place of the body: seen along both directions."""
    return (dot(one.toward, two.toward) > 0.1
            and all(_crosses(_flat(one.outline, axes), _flat(two.outline, axes))
                    for axes in map(_seen_from, (one.toward, two.toward))))


def _footprint_problem(plan, car):
    """The first two parts that cover the same place, or a part across a window, a shut line
    or the bonnet's or a bumper's edge, or in a wheel arch; or a lens that bridges the line
    of the boot."""
    prints = [(f, _box(f.outline)) for f in plan.footprints]
    for i, (one, box) in enumerate(prints):
        for two, other in prints[i + 1:]:
            if (_meet(box, other, 0.02) and (one.name, two.name) not in LAID_OVER
                    and _overlap(one, two)):
                return f"{one.name} crosses {two.name}"
    glass = [tuple(car.shell.verts[i] for i in f) for f, role in
             zip(car.shell.faces, car.shell.roles) if role in ("glass", "window", "window_pillar")]
    glass = [(face, _box(face)) for face in glass]
    drawn = []          # (line's name, a piece's ends and middle, its box)
    for line in plan.lines:
        path = [p for p, _ in line.path]
        closed = math.dist(path[0], path[-1]) < 0.06
        for p, q in zip(path, (*path[1:], path[0]) if closed else path[1:]):
            for side in (1, -1) if line.name in BOTH_SIDES else (1,):
                ends = [(side * x, y, z) for x, y, z in (p, lerp(p, q, 0.5), q)]
                drawn.append((line.name, ends, _box(ends)))
    ledge = plan.layout.z_bumper[1]
    arches = [(w.hub[1], w.radius, max(v[2] for v in arch.verts) - w.radius)
              for w, (_, arch) in zip(plan.wheels[::2], car.cutters)]
    for f, box in prints:
        axes = _seen_from(f.toward)
        outline = _flat(f.outline, axes)
        for face, other in glass:
            if (_meet(box, other) and dot(_normal(face), f.toward) < -0.1
                    and _crosses(outline, _flat(face, axes))):
                return f"{f.name} crosses a window"
        for name, ends, other in drawn:
            if (_meet(box, other) and name != f.name and (name, f.name) not in LINE_UNDER
                    and any(_outside(e, outline) == 0.0 for e in _flat(ends, axes))):
                return f"{f.name} crosses the line {name}"
        low, high = min(p[2] for p in f.outline), max(p[2] for p in f.outline)
        if f.name.startswith(("headlight_main", "taillight")) and low < ledge < high:
            return f"{f.name} crosses the bumper's edge"
        for x, y, z in f.outline:
            if abs(x) > 0.3 * plan.dims.width:
                for hub, height, radius in arches:
                    if math.hypot(y - hub, z - height) < radius:
                        return f"{f.name} hangs in a wheel arch"
    return _bridge_problem(plan, car)


def _normal(face):
    a, b, c = face[:3]
    return norm(cross(sub(b, a), sub(c, a)))


def _hull(points):
    """The convex outline round points in a plane."""
    ordered, chains = sorted(set(points)), []
    for line in (ordered, ordered[::-1]):
        out = []
        for p in line:
            while len(out) > 1 and ((out[-1][0] - out[-2][0]) * (p[1] - out[-2][1])
                                    <= (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0])):
                out.pop()
            out.append(p)
        chains += out[:-1]
    return chains


def _bridge_problem(plan, car):
    """A piece of a tail lamp on both sides of the rear opening's line, or None."""
    line = next((n for n in plan.lines if n.name in ("rear", "tailgate")))
    drawn = [p for p, _ in line.path if p[0] > 0]
    drawn += [scale(add(p, q), 0.5) for p, q in zip(drawn, drawn[1:]) if math.dist(p, q) < 0.2]
    for mesh in _halves(car, "taillight"):
        for faces in _pieces(mesh, lambda role: True):
            points = _points(mesh, faces)
            box = _box(points)
            near = [p for p in drawn if _meet((*p, *p), box)]
            if not near:
                continue
            # seen the way the lamp is laid, along which its lenses go into the body
            toward = min((f for f in plan.footprints if f.name == "taillight_main"),
                         key=lambda f: math.dist(f.outline[0], points[0])).toward
            axes = _seen_from(toward)
            hull = _hull(_flat(points, axes))
            if any(_outside(p, hull) == 0.0 for p in _flat(near, axes)):
                return "a lens bridges the line of the rear opening"
    return None


def _halves(car, name):
    """The +X half of each mesh of a part."""
    out = []
    for part in car.parts:
        if part.name == name:
            m, n = part.mesh, 2 if part.mirrored else 1
            out.append(replace(m, verts=m.verts[:len(m.verts) // n], faces=m.faces[:len(m.faces) // n],
                               roles=m.roles[:len(m.roles) // n]))
    return out


def _line_problem(plan):
    """The filler's line across a door's, or twin rear doors with no line between them from
    the bumper to the glass, or None."""
    if any(d.kind == "twin_rear" for d in plan.doors):
        between = [p for line in plan.lines if line.name == "doors_rear" for p, _ in line.path]
        if not between or any(abs(p[0]) > 1e-6 for p in between):
            return "no line down the middle of the twin rear doors"
        low, high = min(p[2] for p in between), max(p[2] for p in between)
        if low > plan.layout.z_bumper[1] + 0.02 or high < plan.layout.belt.at(2):
            return "the twin rear doors' line stops short"
    doors = [p for line in plan.lines if line.name.startswith("door") for p, _ in line.path]
    filler = next(line.path for line in plan.lines if line.name == "fuel_filler")
    for (_, y, z), _ in filler:
        if min(math.hypot(y - p[1], z - p[2]) for p in doors) < 0.02:
            return "the fuel filler crosses a door's line"
    return None


# ---------- the variants, read back from what was made ----------------------

def _built(plan, car):
    """What the parts, cutters, lights and lines show of the fields of `Variants`."""
    seen, spread = {}, {}
    pieces = {name: [(mesh, faces) for mesh in _halves(car, name)
                     for faces in _pieces(mesh, lambda role: True)]
              for name in ("headlight", "taillight", "grille", "intake", "intake_side", "handle",
                           "sill", "exhaust")}
    for name, found in pieces.items():
        spread[name] = [(bounds([replace(m, verts=tuple(_points(m, f)))]), {m.roles[m.faces.index(g)]
                                                                           for g in f[:1] + f[-1:]},
                         len(_points(m, f)), m, f) for m, f in found]
    floors = {name: {r for n, m in car.cutters if n == name for r in m.roles}
              for name in ("headlight", "taillight")}
    roof, doors = KINDS[plan.spec.kind].rooflines.get(plan.variants.roof), [d for d in plan.doors if d.side == "left"]
    if roof and roof.doors == len(doors):
        seen["roof"] = plan.variants.roof
    seen["doors"] = len(doors)
    seen["quarter_window"] = (all(d.kind != "sliding" for d in plan.doors)
                              and len(plan.layout.zones.side_windows) > len(doors))

    # lamps
    for role, key in (("headlight", "headlights"), ("taillight", "taillights")):
        lights = [n for n in plan.lights if n.role == role and n.kind == "main" and n.centre[0] >= 0]
        shapes = {n.shape for n in lights}
        shape = lights[0].shape if len(shapes) == 1 else "bar" if "bar" in shapes else str(shapes)
        if len(lights) == 2 and shapes == {"round"}:
            shape = "round_pair" if role == "headlight" else "round"
        elif role == "taillight" and len(lights) == 2 and shapes == {"rect"}:
            shape = "split"
        seen[key] = shape
    cups = [n for _, _, n, _, _ in spread["headlight"]]
    seen["headlight_housing"] = "chrome" if "chrome" in floors["headlight"] else "trim"
    bowls, eyes = cups.count(7 * 28 + 1), sum(
        n == 7 * 20 + 1 and "headlight" in roles for _, roles, n, _, _ in spread["headlight"])
    pair = seen["headlights"] == "round_pair"
    if pair:
        seen["headlight_units"] = "projector" if eyes else "bowls"
    elif bowls:
        seen["headlight_units"] = "projector" if eyes else "bowls" if bowls > 1 else "fluted"
    else:
        seen["headlight_units"] = "strip" if eyes else "quad"
    amber = [box for box, roles, _, _, _ in spread["headlight"] if roles == {"indicator"}]
    lamp = [box for box, _, _, _, _ in spread["headlight"]]
    above = [box for box in lamp if amber and box[0][2] > amber[0][1][2] - 0.006
             and box[0][0] < amber[0][1][0] and box[1][0] > amber[0][0][0]]
    seen["headlight_corner"] = ("none" if pair else "clear" if not amber else
                                "amber" if above else "stripe")
    seen["taillight_surround"] = "chrome" if "chrome" in floors["taillight"] else "trim"
    lenses = [(box, roles) for box, roles, _, _, _ in spread["taillight"]
              if min(x for x in (box[0][0], box[1][0])) > -1e-6]
    clear = [box for box, roles in lenses if roles == {"reverse"}]
    if len({r for _, roles in lenses for r in roles} & {"chrome"}):
        beads = any(n % 7 == 0 and roles == {"taillight"} and box[0][0] > 0.0
                    for box, roles, n, _, _ in spread["taillight"])
        seen["taillight_cells"] = "hoop" if beads else "rounds"
    elif clear:
        low, high = min(b[0][2] for b, _ in lenses), max(b[1][2] for b, _ in lenses)
        z0, z1 = ((v - low) / (high - low) for v in (min(b[0][2] for b in clear),
                                                     max(b[1][2] for b in clear)))
        signal = [((b[0][2] + b[1][2]) / 2 - low) / (high - low) for b, roles in lenses
                  if roles == {"indicator"}]
        upright = any(b[1][2] - b[0][2] > 0.7 * (high - low) for b, roles in lenses
                      if roles == {"indicator"})        # the signal a column of its own
        seen["taillight_cells"] = ("columns" if upright or min(signal, default=0) > 0.8 else
                                   "band" if (z0 + z1) / 2 > 0.4 else "stacked")

    # grille and intakes
    outline = [f.outline for f in plan.footprints if f.name == "grille"]
    if not outline:
        seen["grille"] = seen["grille_fill"] = seen["grille_frame"] = "none"
    else:
        flat = [(x, z) for x, _, z in outline[0]]
        foot, top = min(z for _, z in flat), max(z for _, z in flat)
        end, low, high = (across(flat, 1, foot + t * (top - foot))[1] for t in (0.1, 0.4, 0.6))
        frame = max(spread["grille"], key=lambda p: (p[0][1][0] - p[0][0][0], p[2]))
        body = [p for p in spread["grille"] if p[1] == {"body"} and p[3:] != frame[3:]]
        seen["grille"] = ("tall" if foot < plan.layout.z_bumper[1] - 0.02 else
                          "split" if body else
                          "oval" if end < 0.75 * low else
                          "arch" if low < 0.98 * high else
                          "wide" if high < 0.992 * low else "slot")
        width = max(p[2] for p in outline[0]) - max(
            v[2] for n, m in car.cutters if n == "grille" for v in m.verts)
        role = next(iter(frame[1]))
        seen["grille_frame"] = {"chrome": "chrome" if width > 0.012 else "slim", "trim": "black",
                                "body": "body"}[role]
        seen["grille_fill"] = _fill([p for p in spread["grille"]
                                     if p[3:] != frame[3:] and p[1] != {"body"}])
    middle, aside = spread["intake"], spread["intake_side"]
    fog = [n for n in plan.lights if n.kind == "fog" and n.centre[0] > 0]
    trio = aside or (fog and fog[0].size[0] > 0.12)
    ranges = {"slot": 0.42, "wide": 0.62}
    if middle:
        half = max(hi[0] for (_, hi), *_ in middle) / plan.layout.half_width.at(
            plan.layout.front.y + 0.3)
        seen["intake"] = "trio" if trio else plan.variants.intake if fog and half < 0.6 and \
            plan.variants.intake in ranges else min(ranges, key=lambda n: abs(ranges[n] - half))
    else:
        seen["intake"] = "none"
    seen["intake_fill"] = _fill(middle or aside) if middle or aside else "none"

    # bumpers, wheels and the sides
    names = {p.name for p in car.parts}
    low = {role for f, role in zip(car.shell.faces, car.shell.roles)
           if max(car.shell.verts[i][1] for i in f) < plan.layout.front.y + 0.05
           and max(car.shell.verts[i][2] for i in f) < plan.layout.z_bumper[1] - 0.005}
    strips = [v[1] for m in _halves(car, "strip") for v in m.verts]
    along = any(plan.wheels[0].hub[1] + 0.5 < y < plan.wheels[2].hub[1] - 0.5 for y in strips)
    seen["bumper"] = ("strip_side" if along else "strip" if strips else "chrome" if "chrome" in low
                      else "black" if "trim" in low else "painted")
    pulls = {n for _, _, n, _, _ in spread["handle"]}
    seen["handles"] = "pull" if 50 in pulls else "flap"
    seen["handle_finish"] = next(iter(sorted({r for m in _halves(car, "handle") for r in m.roles}
                                             - {"chrome"})), "chrome")
    seen["sill"] = next(iter(spread["sill"][0][1]))
    seen["repeater"] = "wing" if "repeater" in names else "none"
    seen["rear_plate"] = "boot" if plan.points["plate_rear"][2] > plan.layout.z_bumper[1] else "bumper"
    pipes = spread["exhaust"]
    box = pipes[0][0]
    seen["exhaust"] = ("twin" if len(pipes) > 1 else
                       "oval" if box[1][0] - box[0][0] > 1.3 * (box[1][2] - box[0][2]) else "round")
    seen["exhaust_side"] = "left" if box[0][0] > 0 else "right"
    return seen


def _fill(pieces):
    """The name of what fills an opening, from its bars."""
    boxes = [tuple(b - a for a, b in zip(*box)) for box, *_ in pieces]
    level = [z for x, _, z in boxes if x > 1.5 * z]
    upright = [x for x, _, z in boxes if x <= 1.5 * z]
    if level and len(upright) > 2:
        return "mesh"
    return "bars" if len(upright) > 2 else "blades" if sorted(level)[len(level) // 2] > 0.017 else "slats"


UNSEEN = {"shoulder", "wheels", "rim_finish", "options"}    # held by tests of their own


def _tail_problem(plan, car):
    """A tail lamp whose clear section is larger than its red one, seen from behind."""
    area = {"reverse": [0.0], "taillight": [0.0]}
    for mesh in _halves(car, "taillight"):
        for faces in _pieces(mesh, lambda role: role in area):
            role = mesh.roles[mesh.faces.index(faces[0])]
            area[role].append(sum(max(0.0, face_normal(mesh, f)[1]) for f in faces) / 2)
    for size in (sum, max):
        if size(area["reverse"]) > size(area["taillight"]):
            return "the reversing light is larger than the red one"
    return None


def _winding_problem(plan, car):
    """The first piece of the car whose faces do not point outward: a neighbour wound the other
    way, or no volume once the openings of an open one (a lens, a bowl) are closed; or an
    open one on the body that looks into it."""
    wheel, first = car.wheel, {}      # the build welds its rings, so they count as one
    same = [first.setdefault(tuple(round(c / WELD) for c in v), i) for i, v in enumerate(wheel.verts)]
    wheel = replace(wheel, faces=tuple(tuple(same[i] for i in f) for f in wheel.faces))
    inside = _Inside(plan.surface.skin)
    for name, mesh in (("shell", car.shell), ("wheel", wheel), *car.cutters,
                       *((p.name, p.mesh) for p in car.parts)):
        for faces in _pieces(mesh, lambda role: True):
            edges = [(a, b) for f in faces for a, b in zip(f, (*f[1:], f[0]))]
            once = set(edges)
            if len(once) < len(edges):
                return f"a piece of {name} has neighbours wound against each other"
            rim = {a: b for a, b in edges if (b, a) not in once}
            verts, caps, openings = list(mesh.verts), [], []
            while rim:
                loop = [next(iter(rim))]
                while loop[-1] in rim:
                    loop.append(rim.pop(loop[-1]))
                points = [mesh.verts[i] for i in loop[1:]]
                openings.append(tuple(sum(c) / len(points) for c in zip(*points)))
                verts.append(openings[-1])
                caps += [(len(verts) - 1, b, a) for a, b in zip(loop, loop[1:])]
            at = verts[faces[0][0]]
            near = replace(mesh, verts=tuple(sub(v, at) for v in verts), faces=(*faces, *caps))
            if signed_volume(near) <= 0.0:
                return f"a piece of {name} is inside out"
            if len(openings) == 1 and name not in ("wheel", "mirror"):
                out = norm(tuple(sum(c) for c in zip(*(face_normal(mesh, f) for f in faces))))
                if inside(add(openings[0], scale(out, 0.15))):
                    return f"a piece of {name} looks into the body"
    return None


def _variant_problem(plan, car):
    """A field of `variants` that is not what was built, or None."""
    seen = _built(plan, car)
    for f in fields(plan.variants):
        said = getattr(plan.variants, f.name)
        if f.name not in UNSEEN and said != seen.get(f.name, "not shown"):
            return f"variants say {f.name} is {said}, the parts say {seen.get(f.name, 'nothing')}"
    return None


def _spoiler_problem(plan, car):
    """The first spoiler that floats or hangs past the tail; narrow pieces are a wing's
    struts."""
    if not any(o.startswith("spoiler") for o in plan.variants.options):
        return None
    pieces = [_points(part.mesh, f) for part in car.parts if part.name == "spoiler"
              for f in _pieces(part.mesh, lambda role: True)]
    shell = plan.surface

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


def _sidecar_problem(plan, car):
    doc = json.loads(json.dumps(plan_to_dict(plan)))
    for light in plan.lights:       # a round one may turn away from the view, by a third
        if light.shape == "round" and max(light.size) > 1.5 * min(light.size):
            return f"the {light.kind} {light.role} is called round, and measures {light.size}"
    return _glass_problem(plan, car) or _screen_problem(plan, car, doc) or _door_problem(plan, car, doc)


def _glass_problem(plan, car):
    """The first glass the plan announces that the shell does not have, or has besides."""
    zones = plan.layout.zones
    screens = len(_pieces(car.shell, lambda role: role == "glass"))
    want = [n for n in ("windscreen", "rear_glass", "sunroof") if getattr(zones, n)]
    if screens != len(want):
        return f"the plan has {want}, the shell {screens} of them"
    sides = len(_pieces(car.shell, lambda role: role == "window"))
    if sides != 2 * len(zones.side_windows):
        return f"the plan has {len(zones.side_windows)} windows a side, the shell {sides} in all"
    return None


def _screen_problem(plan, car, doc):
    """The first screen or sunroof that is not where the sidecar says, on the centreline."""
    screens = sorted([y for x, y, _ in _points(car.shell, faces) if abs(x) < 1e-9]
                     for faces in _pieces(car.shell, lambda role: role == "glass"))
    names = [n for n in ("windscreen", "sunroof", "rear") if doc["glass"][n]]
    if len(screens) != len(names):
        return f"the shell has {len(screens)} screens, the sidecar {names}"
    for name, ys in zip(names, screens):
        if max(abs(a - b) for a, b in zip(doc["glass"][name], (min(ys), max(ys)))) > 1e-3:
            return f"the sidecar's {name} is not at {min(ys):.3f} to {max(ys):.3f}"
    return None


def _door_problem(plan, car, doc):
    """The first side door whose outline does not hold its window, or stands off it."""
    windows = sorted([(y, z) for x, y, z in _points(car.shell, faces)]
                     for faces in _pieces(car.shell, lambda role: role == "window")
                     if car.shell.verts[faces[0][0]][0] < 0)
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


DIMENSIONS = ("length", "width", "height", "wheelbase")     # what `_sweep_problem` measures


def _ranges(kind):
    """The names of a kind's plain ranges, less its overall dimensions."""
    return [f.name for f in fields(kind) if f.name not in DIMENSIONS
            and isinstance(getattr(kind, f.name), tuple) and len(getattr(kind, f.name)) == 2
            and all(isinstance(x, (int, float)) for x in getattr(kind, f.name))]


def _choices(kind):
    """The names of a kind's lists of structures for a seed to pick from."""
    return [f.name for f in fields(kind) if isinstance(getattr(kind, f.name), tuple)
            and all(isinstance(x, str) for x in getattr(kind, f.name))]


def drawn_runs(count, seed=0):
    """`count` runs of every kind drawn over all it accepts, not as its seeds would: each
    range held at one end or somewhere between, each list at one entry, each option on or
    off. Roof and wheels come from the spec."""
    runs = []
    for name, base in KINDS.items():
        rng = random.Random(f"{name}:{seed}")
        for _ in range(count):
            held = {}
            for key in _ranges(base):
                lo, hi = getattr(base, key)
                held[key] = (rng.choice((lo, hi, rng.uniform(lo, hi))),) * 2
            for key in _choices(base):
                held[key] = (rng.choice(getattr(base, key)),)
            held["options"] = {o: float(rng.random() < 0.5) for o in base.options}
            spec = CarSpec(name, rng.randrange(10 ** 6), roof=held["roofs"][0],
                           wheels=rng.choice(WHEEL_STYLES))
            runs.append((spec, replace(base, **held), None))
    return runs


KIND_EXCUSED = re.compile(r"#\s*kind-ok:\s*\S")


def kind_tests(source, where):
    """The lines of a module that name a kind of car or one of its rooflines, one sentence each: a
    string that is one, or a word of one compared with or looked for (`startswith`), or a name
    like `k.pickup`. A test that names none (`doors == 2`, `deck > 0`) is not seen."""
    names = {n.lower() for key, kind in KINDS.items() for n in (key, kind.label, *kind.rooflines)}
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
        """The sweep: SWEEP_SEEDS of every kind at the default spec, OVERRIDE_SEEDS of
        every kind with each roof and wheel style it allows forced, and two huge
        seeds. Each plans without raising and puts every part where it can be
        (`_sweep_problem`). A seed that cannot plan is a range to fix, never one to skip."""
        runs = []
        for name, kind in KINDS.items():
            overrides = ([{"roof": r} for r in sorted(set(kind.roofs))]
                         + [{"wheels": w} for w in WHEEL_STYLES])
            seeds = [*range(SWEEP_SEEDS), 10 ** 9, 2 ** 31 - 1]
            runs += [CarSpec(name, seed) for seed in seeds]
            runs += [CarSpec(name, seed, **o) for o in overrides for seed in range(OVERRIDE_SEEDS)]
        self._sweep([(spec, None, None) for spec in runs])

    def test_named_seeds_reach_the_rare_cases(self):
        """Two cases no seed of the sweep reaches. A seed is held to reaching its case, so a
        change of its draws fails here instead of leaving the case untested."""
        lost = "{} no longer reaches {}: name another seed that does (try a few thousand)"
        with self.subTest("a short, square tail whose rear glass has no column of faces"):
            spec, found = CarSpec("van", 726), []

            def columns(*args):
                found.append(glass_columns(*args))
                return found[-1]
            with mock.patch.object(shape, "glass_columns", columns):
                self.assertIsNone(_run_problem((spec, None, None)))
            self.assertIn([], found, lost.format(spec, "a rear glass with no columns"))
        with self.subTest("a length drawn so short that the rounded ends would go below the kind's"):
            spec = CarSpec("sedan", 41)
            self.assertIsNone(_run_problem((spec, None, None)))
            with mock.patch.object(shape, "END_SHORT", 0.0):
                free = plan_car(spec).dims.length
            self.assertLess(free, plan_car(spec).dims.length, lost.format(spec, "the least length"))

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
            self.assertIn(words, found or "")
        van = _plan("van", 0)
        self.assertIsNone(_line_problem(van))
        self.assertIn("twin rear doors", _line_problem(replace(van, lines=tuple(
            line for line in van.lines if line.name != "doors_rear"))) or "")
        lens = next(p for p in car.parts if p.name == "taillight")
        joint = next(n for n in plan.lines if n.name == "rear").path
        x, y, z = min((p for p, _ in joint if p[0] > 0 and p[2] > 0.8), key=lambda p: p[2])
        half = len(lens.mesh.verts) // 2
        c = [sum(v[i] for v in lens.mesh.verts[:half]) / half for i in range(3)]
        shift = (x - c[0], y - c[1], z - c[2])
        verts = tuple(tuple(a + b for a, b in zip(v, shift)) for v in lens.mesh.verts[:half])
        bridge = replace(lens, mesh=replace(lens.mesh, verts=(*verts, *lens.mesh.verts[half:])))
        self.assertIn("bridges", _bridge_problem(plan, replace(car, parts=(*car.parts, bridge))) or "")

    def test_the_sweep_flags_a_piece_that_is_inside_out(self):
        plan, car = _plan("sedan", 1), _car("sedan", 1)
        self.assertIsNone(_winding_problem(plan, car))
        for name in ("mirror", "badge", "taillight", "well_core"):
            parts = [replace(p, mesh=replace(p.mesh, faces=tuple(f[::-1] for f in p.mesh.faces)))
                     if p.name == name else p for p in car.parts]
            self.assertIn(f"a piece of {name}", _winding_problem(plan, replace(car, parts=parts)) or "")
        one = next(i for i, p in enumerate(car.parts) if p.name == "mirror")
        mesh = car.parts[one].mesh         # the housing's sides alone, as they once were
        parts = list(car.parts)
        parts[one] = replace(parts[one], mesh=replace(mesh, faces=tuple(
            f[::-1] if len(f) == 4 else f for f in mesh.faces)))
        self.assertIn("a piece of mirror", _winding_problem(plan, replace(car, parts=parts)) or "")

    def test_spokes_that_all_but_touch_stay_apart(self):
        """Two spokes 0.01 mm apart: the weld of a rim's rings must not join them."""
        wheel = wheel_mesh("split5", 0.40981153651289687, 0.2615974647528224, 0.6334901567385847)
        plan, car = _plan("pickup", 0), replace(_car("pickup", 0), wheel=wheel)
        self.assertIsNone(_winding_problem(plan, car))
        with mock.patch(f"{__name__}.WELD", 1e-5):
            self.assertIn("a piece of wheel", _winding_problem(plan, car) or "")

    def test_the_sweep_flags_a_large_reversing_light(self):
        plan, car = _plan("sedan", 1), _car("sedan", 1)
        swap = {"taillight": "reverse", "reverse": "taillight"}
        parts = [replace(p, mesh=replace(p.mesh, roles=tuple(swap.get(r, r) for r in p.mesh.roles)))
                 if p.name == "taillight" else p for p in car.parts]
        self.assertIsNone(_tail_problem(plan, car))
        self.assertIsNotNone(_tail_problem(plan, replace(car, parts=parts)))

    def test_the_sweep_flags_a_variant_that_was_not_built(self):
        plan, car = _plan("sedan", 1), _car("sedan", 1)
        self.assertIsNone(_variant_problem(plan, car))
        for f in fields(plan.variants):
            if f.name not in UNSEEN:
                said = getattr(plan.variants, f.name)
                wrong = not said if isinstance(said, bool) else said + 1 if isinstance(said, int) \
                    else "wrong"
                self.assertIn(f"variants say {f.name}", _variant_problem(
                    replace(plan, variants=replace(plan.variants, **{f.name: wrong})), car) or "")

    def test_every_seed_plans_with_each_crease_option_forced(self):
        """The sweep's rules on the sedan with each shoulder style alone, every option
        fitted, none fitted, and every range at its smallest and at its largest."""
        base = KINDS["sedan"]
        forced = [replace(base, shoulders=(s,)) for s in SHOULDERS]
        forced += [replace(base, options={o: p for o in base.options}) for p in (0.0, 1.0)]
        for end in (0, 1):
            forced.append(replace(
                base, shelf=tuple((r[end], r[end]) for r in base.shelf),
                **{name: (getattr(base, name)[end],) * 2 for name in _ranges(base)}))
        self._sweep([(CarSpec("sedan", seed, roof=roof), kind, None) for kind in forced
                     for roof in sorted(set(kind.roofs)) for seed in range(3)])

    def test_every_seed_plans_with_each_structure_of_a_face_forced(self):
        """The sweep's rules on the sedan with every lamp, grille, bumper and fitting it can
        have, one at a time."""
        base = KINDS["sedan"]
        self._sweep([(CarSpec("sedan", seed), replace(base, **{key: (value,)}), None)
                     for key in _choices(base) if key not in ("roofs", "wheels", "shoulders")
                     for seed, value in enumerate(sorted(set(getattr(base, key))))])

    def test_every_seed_plans_with_specs_drawn_over_all_a_kind_accepts(self):
        self._sweep(drawn_runs(DRAWN_SPECS))

    def test_twelve_sedans_differ_at_the_face(self):
        """Lamps, grille and intake make twelve faces of twelve seeds, not a few."""
        plans = [pick_variants(KINDS["sedan"], CarSpec("sedan", s)) for s in range(12)]
        faces = {(v.headlights, v.headlight_units, v.grille, v.grille_fill, v.intake) for v in plans}
        self.assertEqual(len(faces), 12)
        self.assertGreaterEqual(len({(v.headlights, v.grille) for v in plans}), 9)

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
        """Every kind made at a coarser detail: fewer triangles, the same parts and cuts, each
        wound outward, and a plan that did not change."""
        for kind in KINDS:
            for seed in (1, 2):
                plan, full = _plan(kind, seed), _car(kind, seed)
                before, car = plan_to_dict(plan), plan.meshes(Detail(0.4))
                self.assertEqual(plan_to_dict(plan), before)
                self.assertEqual([n for n, _ in car.cutters], [n for n, _ in full.cutters])
                self.assertEqual({p.name for p in car.parts}, {p.name for p in full.parts})
                self.assertLess(sum(map(triangles, (car.fittings, car.wheel))),
                                0.9 * sum(map(triangles, (full.fittings, full.wheel))), (kind, seed))
                self.assertIsNone(_winding_problem(plan, car), (kind, seed))

    def test_kinds_name_only_what_the_parts_know(self):
        for name, kind in KINDS.items():
            self.assertLessEqual(set(kind.headlight_units), set(UNITS), name)
            self.assertLessEqual(set(kind.taillight_cells), set(CELLS), name)
            self.assertLessEqual(set(kind.grille_fills), set(FILLS), name)
            self.assertLessEqual(set(kind.grille_frames), set(FRAMES), name)

    def test_a_coarser_detail_makes_every_round_part_coarser_and_leaves_it_whole(self):
        plan, coarse = _plan("suv", 3), Detail(0.4)
        r = plan.dims.wheel_radius
        ra = r + 0.05
        path = [(0.4, y, 1.5 + 0.1 * (0 < y < 2)) for y in (0.0, 0.5, 1.5, 2.0)]
        made = {
            "wheel": lambda d: [wheel_mesh(style, r, 0.2, 0.65, d) for style in WHEEL_STYLES],
        }
        for name, make, size in (
                ("arch", parts.arch, (0.0, r, ra, 1.2)), ("core", parts.well_core, (0.0, r, ra, 0.5, 0.25)),
                ("lip", parts.arch_lip, (plan.wheels[2].hub[1], r, ra, 0.3)),
                ("rod", parts.tube, (path, 0.02, "trim")),
                ("spare wheel", parts.spare_wheel, ((0.0, 2.0, 1.0), 0.35, 0.24, "trim")),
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
                if name == "wheel":
                    self.assertIsNone(_winding_problem(plan, replace(_car("suv", 3), wheel=mesh)))
                elif name != "fog lamp and badge":      # whose lenses are open behind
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
        seen = {pick_variants(KINDS["sedan"], CarSpec("sedan", s)).shoulder for s in range(40)}
        self.assertEqual(seen, set(KINDS["sedan"].shoulders))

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
                v = pick_variants(KINDS[kind], CarSpec(kind, s))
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
        picks = [pick_colors(kind, s, pick_variants(kind, s))["body"] for s in specs]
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
            one_sided = {"exhaust", "wipers", "handle"}     # a van slides one door only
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
        self.assertLessEqual({"headlight", "taillight"}, roles)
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
