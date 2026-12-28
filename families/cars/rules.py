"""The rules a car's plan and its geometry keep: `car_problem` gives the first one a car breaks.
Pure Python; the ones on the finished mesh are in core/built.py.

Each rule takes the plan, or `(plan, car)` with `car` its meshes at full detail, and gives a
`Problem` or None.
"""
import json
import math
from dataclasses import fields, replace

from core.mesh import add, bounds, cross, dot, face_area, face_normal, lerp, norm, scale, sub
from core.rays import RayMesh
from core.rules import Problem, Range, box_of, boxes_meet, depth_inside, unheld

from .body import LEAN_ROOM, ROWS, glass_ends, roof_y, row_line, stations
from .dress import FACING, PRESSINGS
from .laid import across
from .parts import ARCH_SEGMENTS, FLARE, WELD, arch_reach, stands_before
from .plan import plan_to_dict
from .shape import RAKE_FADE

TOL = 1e-4
MIN_COLUMN = 0.03           # least width of the faces beside a window edge: twice its frame
MAX_REAR_PILLAR = 0.38      # behind the last side glass, up to the rear one: more is a blank panel, m
MAX_FRONT_DOOR = 1.6        # the front side door over the rear one
MAX_DOOR_FRAME = 0.14       # from a side window's rear edge to its door's, at most, m
MIN_FACE = 1e-8             # of any part, square metres
MIN_LAMP_FACE = 1e-6        # of a lamp
MIN_REAR_GLASS = 0.28       # a rear window's height along the glass; by eye, the least a car had before there were designs, m
MAX_FIXED_GLASS = 0.9       # the fixed side window behind a long door, over the door's own
MAX_DOOR_SHORT = 0.4        # a long door ends this far ahead of the rear wheel, at most, m
SPARE_DEPTH = (0.18, 0.32)  # of a spare wheel in its cover, m
MAX_SPARE_GAP = (0.04, 0.12)    # from it to the tailgate, where they are nearest and where furthest, m
SPOILER_SPAN = (0.85, 1.0)  # of a boot's spoiler over its lid
MAX_RAIL_DRIFT = 0.015      # between the least and the greatest height of a rail over the roof, m
MAX_RAIL_FALL = 0.06        # from the highest of the roof to a rail's rear foot, m
SKID_SHOWS = 0.004          # a skid plate stands this far off what is behind and over it, at least, m
HIGH_ROOF = 0.2             # a roof that rises more than this behind the windscreen is a high one, m
MIRRORS = 0.6               # what both mirrors add to a car's width, at most, m
ALWAYS = {"sill", "headlight", "taillight", "plate_front", "plate_rear", "handle", "mirror", "wipers",
          "exhaust"}        # parts every car wears
OPTION_PARTS = {"roof_rails": "rails", "roof_rack": "rack", "bull_bar": "bull_bar",
                "spare_wheel": "spare_wheel", "running_boards": "running_board",
                "arch_flares": "arch_flare", "bed_cover": "bed_cover", "bed_cap": "bed_cap", "rear_wiper": "wiper_rear",
                "tool_box": "tool_box", "roll_bar": "roll_bar", "ladder_rack": "ladder_rack", "rail_caps": "rail_caps",
                "skid_plate": "skid_plate"}
STANDS_ON = {"rack": "rails"}       # a part that another holds, not the body
# what may lie over what, on purpose
LAID_OVER = {("grille", "plate"), ("intake", "plate")}      # pockets a plate may stand before
# (line, footprint): a line that runs under or round the part
LINE_UNDER = {("rear", "taillight_main"),       # `_bridge_problem` holds the panes apart
              ("bumper_front", "grille")}       # a tall grille hangs over it
BY_FLARE = ("repeater", "handle", "fuel_filler", "headlight_main", "taillight_main")    # parts that a flare must not cover; a strip runs under it
# objects whose mesh is open on purpose. `_winding_problem` closes the openings of each piece and
# holds it outward
_BY_ROLE = ("one role's share of the body, which build.py holds closed after every cut and before it "
            "is split, and of parts whose open side is out of sight")
OPEN = {**dict.fromkeys(("Body", "Glass", "Trim", "Chrome", "HeadLights", "TailLights", "Indicators",
                         "ReverseLights", "Plates", "Underside"), _BY_ROLE),
        **dict.fromkeys(("Wheel_FL", "Wheel_FR", "Wheel_RL", "Wheel_RR"),
                        "the rings of a wheel are open where the next one covers them")}
UNSEEN = {"design", "shoulder", "wheels", "rim_finish", "options"}    # variants held by tests of their own


def car_problem(plan):
    """The first way `plan` puts a part where it cannot be, or None."""
    car = plan.meshes()
    for rule in (_measure_problem, _frame_problem, _line_problem, _wheel_problem):
        if problem := rule(plan):
            return problem
    for rule in (_light_problem, _part_problem, _footprint_problem, _bridge_problem, _winding_problem,
                 _tail_problem, _variant_problem, _spoiler_problem, _spare_problem, _rail_problem, _skid_problem, _sidecar_problem):
        if problem := rule(plan, car):
            return problem
    return None


def size_ranges(plan) -> tuple[Range, Range, Range]:
    """The least and the most a car of this design measures: the mirrors stand out of its width."""
    design = plan.kind.design
    return (design.width[0], design.width[1] + MIRRORS), design.length, design.height


def _measure_problem(plan):
    """A dimension outside the design's range."""
    design, d = plan.kind.design, plan.dims
    for value, (lo, hi), what in ((d.length, design.length, "length"), (d.width, design.width, "width"),
                                  (d.height, design.height, "height"),
                                  (d.wheelbase, design.wheelbase, "wheelbase"),
                                  (2 * d.wheel_radius, design.wheel_diameter, "wheel diameter")):
        if not lo - 1e-3 <= value <= hi + 1e-3:
            return Problem(what, "outside the design's range", f"{value} m, not {lo} to {hi}")
    return None


def _wheel_problem(plan):
    """A wheel out of the body's width, off the ground or too large for its arch (the first two
    cutters are the arch cylinders)."""
    cutters = plan.meshes().cutters
    for w in plan.wheels:
        if abs(w.hub[0]) + w.width / 2 > plan.dims.width / 2 + 1e-6:
            return Problem(w.name, "stands out of the body's width", f"its hub is at {w.hub}")
        if abs(w.hub[2] - w.radius) > TOL:
            return Problem(w.name, "does not stand on the ground", f"its hub is at {w.hub}")
        alo, ahi = bounds([cutters[0 if w.steers else 1][1]])
        centre = ((alo[1] + ahi[1]) / 2, (alo[2] + ahi[2]) / 2)
        inner = (ahi[1] - alo[1]) / 2 * math.cos(math.pi / ARCH_SEGMENTS)   # the apothem
        if math.dist(centre, w.hub[1:]) + w.radius > inner + 1e-6:
            return Problem(w.name, "does not fit inside its wheel arch", f"a radius of {w.radius} m")
    return None


def _light_problem(plan, car):
    """A body below the ground, or a light off it or at the wrong end."""
    lo, hi = bounds([car.shell, *(part.mesh for part in car.parts)])
    if lo[2] < 0.0:
        return Problem("body", "below the ground", f"at z = {lo[2]:.4f}")
    for light in plan.lights:
        x, y, z = light.centre
        if not (abs(x) <= plan.dims.width / 2 + 0.02 and lo[1] - 0.02 <= y <= hi[1] + 0.02
                and 0.0 < z <= hi[2]):
            return Problem(f"{light.role} {light.kind}", "off the body", f"its light is at {light.centre}")
        if (y < 0) != (light.role != "taillight"):
            return Problem(f"{light.role} {light.kind}", "at the wrong end of the car", f"at {light.centre}")
    return None


def _frame_problem(plan):
    """The first window edge that leaves its frame no room (a column of faces beside it
    narrower than the frame folds over), or a grid that slides back over itself, or None."""
    lay = plan.layout
    ys = stations(lay)
    roof = [roof_y(lay, y) for y in ys]
    if any(b <= a for a, b in zip(roof, roof[1:])):
        return Problem("roof", "its stations fold over", "the leaning windows push them past each other")
    zones = lay.zones
    spans = [s for s in (zones.windscreen, zones.rear_glass, zones.sunroof, *zones.side_windows)
             if s]
    last = lay.rear.y - lay.rear.radius     # a hatch's glass runs into the rounded tail
    for edge in (y for s in spans for y in s if y < last - 0.02):
        k = min(range(len(ys)), key=lambda i: abs(ys[i] - edge))
        if abs(ys[k] - edge) > 1e-9:
            return Problem("window", "no station at its edge", f"at y = {edge:.3f}")
        near = min(abs(y - edge) for i, y in enumerate(ys) if i != k and y < last)
        if near < MIN_COLUMN:
            return Problem("window", "no room for its frame",
                           f"a column of faces {near:.4f} m wide beside the edge at y = {edge:.3f}")
    for span in zones.side_windows:         # a leaning edge makes a sharp corner, where the frame reaches further
        for y in ys:
            for edge in span:
                if span[0] < y < span[1] and abs(y - edge) < MIN_COLUMN + LEAN_ROOM * lay.rake.at(edge):
                    return Problem("window", "no room for its frame",
                                   f"a station {abs(y - edge):.4f} m from the leaning edge at y = {edge:.3f}")
    return None


def _pieces(faces):
    """The connected pieces of some faces, each a list of them."""
    parent = {}
    for f in faces:         # `up` and its loop written out: this runs for every face of a car
        a = f[0]
        while (b := parent.setdefault(a, a)) != a:
            parent[a] = a = parent[b]
        for c in f[1:]:
            while (b := parent.setdefault(c, c)) != c:
                parent[c] = c = parent[b]
            if c != a:
                parent[c] = a
    found = {}
    for f in faces:
        a = f[0]
        while parent[a] != a:
            a = parent[a]
        found.setdefault(a, []).append(f)
    return list(found.values())


def _of(mesh, *roles):
    """The faces of a mesh in some roles."""
    return [f for f, role in zip(mesh.faces, mesh.roles) if role in roles]


def _points(mesh, faces):
    return [mesh.verts[i] for i in sorted({i for f in faces for i in f})]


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
    names |= {"roof_cap"} if v.roof_climb == "cap" else set()
    names |= {"spoiler"} if any(o.startswith("spoiler") for o in opts) else set()
    lines = {"door_front", "bonnet", "bumper_front", "bumper_rear", "fuel_filler"}
    return names, lines


def _part_problem(plan, car):
    """The first part the variants name that is not there, the first face without area, and
    the first piece that touches neither the body nor a piece of its own part that does."""
    names, lines = _expected(plan.variants)
    if missing := (names - {p.name for p in car.parts}) | (lines - {n.name for n in plan.lines}):
        return Problem(sorted(missing)[0], "missing", "the car's variants have one")
    return _face_problem(car) or floating_problem(car, plan.surface.skin)


def _face_problem(car):
    """The first face of a part without area."""
    for part in car.parts:
        verts, faces = _drawn(part)
        for f in faces:
            if face_area(part.mesh, f) < (MIN_LAMP_FACE if "light" in part.name else MIN_FACE):
                return Problem(part.name, "a face without area", f"at {verts[f[0]]}")
    return None


def floating_problem(car, skin, laid=None):
    """The first piece that touches neither the body, `skin`, nor a piece of its own part that does. It holds at every level: what
    lies in a pocket of its own does in level 0's body, `laid`, which it is drawn on, as a pane has no sides at a coarser level."""
    pockets = {name for name, _ in car.cutters} if laid else ()
    body, at_first = _Inside(skin), laid and _Inside(laid)
    held, loose = {}, {}
    for part in car.parts:
        verts, _ = _drawn(part)
        inside = at_first if part.name in pockets else body
        fixed = any(map(inside, verts[::3])) or any(map(inside, verts))
        (held if fixed else loose).setdefault(part.name, []).append(box_of(verts))
    for name, boxes in loose.items():
        under = STANDS_ON.get(name)
        on = [*held.get(name, ()), *held.get(under, ()), *loose.get(under, ())]
        if left := unheld(on, boxes, -1e-3):
            return Problem(name, "floats", f"a piece at {left[0]}")
    return None


def _drawn(part):
    """The vertices and faces of a part, or of the first half of a mirrored one: the other is the
    same on the other side."""
    mesh, n = part.mesh, 2 if part.mirrored else 1
    return mesh.verts[:len(mesh.verts) // n], mesh.faces[:len(mesh.faces) // n]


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


def _overlap(one, two):
    """Whether two footprints cover the same place of the body: seen along both directions."""
    return (dot(one.toward, two.toward) > 0.1
            and all(_crosses(_flat(one.outline, axes), _flat(two.outline, axes))
                    for axes in map(_seen_from, (one.toward, two.toward))))


def _footprint_problem(plan, car):
    """The first two parts that cover the same place, or a part across a window, a shut line
    or the bonnet's or a bumper's edge, or in a wheel arch."""
    prints = [(f, box_of(f.outline)) for f in plan.footprints]
    for i, (one, box) in enumerate(prints):
        for two, other in prints[i + 1:]:
            if (boxes_meet(box, other, -0.02) and (one.name, two.name) not in LAID_OVER
                    and _overlap(one, two)):
                return Problem(one.name, "crosses another part", f"{two.name}, at {one.outline[0]}")
    glass = [tuple(car.shell.verts[i] for i in f) for f, role in
             zip(car.shell.faces, car.shell.roles) if role in ("glass", "window", "window_pillar")]
    glass = [(face, box_of(face)) for face in glass]
    drawn = []          # (line's name, a piece's ends and middle, its box)
    for line in plan.lines:
        path = [p for p, _ in line.path]
        closed = math.dist(path[0], path[-1]) < 0.06
        for p, q in zip(path, (*path[1:], path[0]) if closed else path[1:]):
            for side in (1, -1) if len(line.sides) == 2 else (1,):     # drawn on the left only
                ends = [(side * x, y, z) for x, y, z in (p, lerp(p, q, 0.5), q)]
                drawn.append((line.name, ends, box_of(ends)))
    flared = FLARE if "arch_flares" in plan.variants.options else 0.0     # the flare covers the body too
    ledge = plan.layout.z_bumper[1]
    arches = [(w.hub[1], w.radius, max(v[2] for v in arch.verts) - w.radius)
              for w, (_, arch) in zip(plan.wheels[::2], car.cutters)]
    for f, box in prints:
        axes = _seen_from(f.toward)
        outline = _flat(f.outline, axes)
        for face, other in glass:
            if (boxes_meet(box, other, -1e-9) and dot(_normal(face), f.toward) < -0.1
                    and _crosses(outline, _flat(face, axes))):
                return Problem(f.name, "crosses a window", f"at {f.outline[0]}")
        for name, ends, other in drawn:
            if (boxes_meet(box, other, -1e-9) and name != f.name and (name, f.name) not in LINE_UNDER
                    and any(_outside(e, outline) == 0.0 for e in _flat(ends, axes))):
                return Problem(f.name, "crosses a shut line", f"the line {name}, at {f.outline[0]}")
        low, high = min(p[2] for p in f.outline), max(p[2] for p in f.outline)
        if f.name.startswith(("headlight_main", "taillight")) and low < ledge < high:
            return Problem(f.name, "crosses the bumper's edge", f"from {low:.3f} to {high:.3f}, over {ledge:.3f}")
        for x, y, z in f.outline:
            if abs(x) > 0.3 * plan.dims.width:
                for hub, height, radius in arches:
                    if math.hypot(y - hub, z - height) < radius * arch_reach(
                            plan.kind.arch_form, math.atan2(z - height, y - hub)) + (flared if f.name in BY_FLARE else 0.0):
                        return Problem(f.name, "hangs in a wheel arch or under its flare", f"at {(x, y, z)}")
    return None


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
    line = next(n for n in plan.lines if n.name == "rear")
    drawn = [p for p, _ in line.path if p[0] > 0]
    drawn += [scale(add(p, q), 0.5) for p, q in zip(drawn, drawn[1:]) if math.dist(p, q) < 0.2]
    for mesh in _halves(car, "taillight"):
        for faces in _pieces(mesh.faces):
            points = _points(mesh, faces)
            box = box_of(points)
            near = [p for p in drawn if boxes_meet((p, p), box, -1e-9)]
            if not near:
                continue
            # seen the way the lamp is laid, along which its lenses go into the body
            toward = min((f for f in plan.footprints if f.name == "taillight_main"),
                         key=lambda f: math.dist(f.outline[0], points[0])).toward
            axes = _seen_from(toward)
            hull = _hull(_flat(points, axes))
            if any(_outside(p, hull) == 0.0 for p in _flat(near, axes)):
                return Problem("taillight", "bridges the line of the rear opening", f"a lens at {points[0]}")
    return None


def _halves(car, name):
    """The +X half of each mesh of a part."""
    out = []
    for part in car.parts:
        if part.name == name:
            verts, faces = _drawn(part)
            out.append(replace(part.mesh, verts=verts, faces=faces, roles=part.mesh.roles[:len(faces)]))
    return out


def _line_problem(plan):
    """The filler's line across a door's, or twin rear doors with no line between them from
    the bumper to the glass, or None."""
    if any(d.kind == "twin_rear" for d in plan.doors):
        between = [p for line in plan.lines if line.name == "doors_rear" for p, _ in line.path]
        if not between or any(abs(p[0]) > 1e-6 for p in between):
            return Problem("line_doors_rear", "missing", "no line down the middle of the twin rear doors")
        low, high = min(p[2] for p in between), max(p[2] for p in between)
        if low > plan.layout.z_bumper[1] + 0.02 or high < plan.layout.belt.at(2):
            return Problem("line_doors_rear", "stops short", f"it runs from {low:.3f} to {high:.3f}")
    doors = [p for line in plan.lines if line.name.startswith("door") for p, _ in line.path]
    filler = next(line.path for line in plan.lines if line.name == "fuel_filler")
    for (_, y, z), _ in filler:
        if min(math.hypot(y - p[1], z - p[2]) for p in doors) < 0.02:
            return Problem("line_fuel_filler", "crosses a shut line", f"a door's, at y = {y:.3f}, z = {z:.3f}")
    return None


# ---------- the variants, read back from what was made ----------------------

def _built(plan, car):
    """What the parts, cutters, lights and lines show of the fields of `Variants`."""
    seen, spread = {}, {}
    pieces = {name: [(mesh, faces) for mesh in _halves(car, name)
                     for faces in _pieces(mesh.faces)]
              for name in ("headlight", "taillight", "grille", "intake", "intake_side", "handle",
                           "sill", "exhaust")}
    for name, found in pieces.items():
        spread[name] = [(bounds([replace(m, verts=tuple(_points(m, f)))]), {m.roles[m.faces.index(g)]
                                                                           for g in f[:1] + f[-1:]},
                         len(_points(m, f)), m, f) for m, f in found]
    floors = {name: {r for n, m in car.cutters if n == name for r in m.roles}
              for name in ("headlight", "taillight")}
    roof, doors = plan.kind.rooflines.get(plan.variants.roof), [d for d in plan.doors if d.side == "left"]
    if roof and roof.doors == len(doors):
        seen["roof"] = plan.variants.roof
    seen["doors"] = len(doors)
    seen["quarter_window"] = (all(d.kind != "sliding" for d in plan.doors)
                              and len(plan.layout.zones.side_windows) - plan.layout.zones.fixed_ahead > len(doors))

    # lamps
    for role, key in (("headlight", "headlights"), ("taillight", "taillights")):
        lights = [n for n in plan.lights if n.role == role and n.kind == "main" and n.centre[0] >= 0]
        shapes = {n.shape for n in lights}
        shape = lights[0].shape if len(shapes) == 1 else "bar" if "bar" in shapes else str(shapes)
        if len(lights) == 2 and shapes == {"round"}:
            shape = "round_pair" if role == "headlight" else "round"
        elif role == "taillight" and len(lights) == 2 and shapes == {"rect"}:
            shape = "split"
        elif len(lights) == 2 and shapes == {"rect"}:
            shape = "stack"
        seen[key] = shape
    cups = [n for _, _, n, _, _ in spread["headlight"]]
    seen["headlight_housing"] = "chrome" if "chrome" in floors["headlight"] else "trim"
    bowls, eyes = cups.count(7 * 28 + 1), sum(
        n == 7 * 20 + 1 and "headlight" in roles for _, roles, n, _, _ in spread["headlight"])
    pair = seen["headlights"] in FACING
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
    foot, ledge = plan.layout.z_bumper
    low = set()         # the roles of the front bumper's face; over cladding, of its uppermost band
    for f, role in zip(car.shell.faces, car.shell.roles):
        ys, zs = ([car.shell.verts[i][axis] for i in f] for axis in (1, 2))
        if max(ys) < plan.layout.front.y + 0.05 and (
                foot < sum(zs) / len(zs) < ledge if plan.layout.zones.clad else max(zs) < ledge - 0.005):
            low.add(role)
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
    pressed = sum(name == "pressing" for name, _ in car.cutters) or sum(name == "pressing_door" for name, _ in car.cutters)
    seen["pressing"] = next((name for name, count in PRESSINGS.items() if count == pressed), str(pressed))
    seen["roof_climb"] = "cap" if "roof_cap" in names else _climb(plan)
    return seen


def _climb(plan):
    """How the roof climbs behind the windscreen, by how far back most of a high one's rise is done."""
    top, foot = plan.layout.top, plan.layout.zones.windscreen[1]
    ys = [foot + 0.02 * i for i in range(150)]
    high = max(map(top.at, ys))
    rise = high - top.at(foot)
    if rise < HIGH_ROOF:
        return "none"
    return "step" if next(y for y in ys if top.at(y) > high - 0.15 * rise) - foot < 1.35 * rise else "slope"


def _fill(pieces):
    """The name of what fills an opening, from its bars."""
    boxes = [tuple(b - a for a, b in zip(*box)) for box, *_ in pieces]
    level = [z for x, _, z in boxes if x > 1.5 * z]
    upright = [x for x, _, z in boxes if x <= 1.5 * z]
    if level and len(upright) > 2:
        return "mesh"
    return "bars" if len(upright) > 2 else "blades" if sorted(level)[len(level) // 2] > 0.017 else "slats"


def _tail_problem(plan, car):
    """A tail lamp whose clear section is larger than its red one, seen from behind."""
    area = {"reverse": [0.0], "taillight": [0.0]}
    for mesh in _halves(car, "taillight"):
        for faces in _pieces(_of(mesh, *area)):
            role = mesh.roles[mesh.faces.index(faces[0])]
            area[role].append(sum(max(0.0, face_normal(mesh, f)[1]) for f in faces) / 2)
    for size in (sum, max):
        if size(area["reverse"]) > size(area["taillight"]):
            return Problem("taillight", "its reversing light is larger than the red one",
                           f"{size(area['reverse']):.4f} m2 to {size(area['taillight']):.4f}")
    return None


def _winding_problem(plan, car):
    """The first piece of the car whose faces do not point outward: a neighbour wound the other
    way, or no volume once the openings of an open one (a lens, a bowl) are closed; or an
    open one on the body that looks into it."""
    wheel, first = car.wheel, {}      # the build welds its rings, so they count as one
    same = [first.setdefault(tuple(round(c / WELD) for c in v), i) for i, v in enumerate(wheel.verts)]
    welded = [tuple(same[i] for i in f) for f in wheel.faces]
    inside = _Inside(plan.surface.skin)
    for name, verts, faces in (("shell", car.shell.verts, car.shell.faces), ("wheel", wheel.verts, welded),
                               *((name, m.verts, m.faces) for name, m in car.cutters),
                               *((p.name, *_drawn(p)) for p in car.parts)):
        for piece in _pieces(faces):
            if problem := _piece_problem(name, verts, piece, inside):
                return problem
    return None


def _piece_problem(name, verts, faces, inside):
    once = set()
    for f in faces:
        once.update(zip(f, (*f[1:], f[0])))
    if len(once) < sum(map(len, faces)):
        return Problem(name, "faces wound against each other", f"the piece at {verts[faces[0][0]]}")
    rim = {a: b for a, b in once if (b, a) not in once}
    caps, openings = [], []
    while rim:
        loop = [min(rim)]
        while loop[-1] in rim:
            loop.append(rim.pop(loop[-1]))
        points = [verts[i] for i in loop[1:]]
        openings.append(tuple(sum(c) / len(points) for c in zip(*points)))
        caps += [(openings[-1], verts[b], verts[a]) for a, b in zip(loop, loop[1:])]
    ox, oy, oz = verts[faces[0][0]]
    volume = 0.0        # six times it, about a point of the piece
    for f in (*(tuple(verts[i] for i in f) for f in faces), *caps):
        ax, ay, az = f[0][0] - ox, f[0][1] - oy, f[0][2] - oz
        bx, by, bz = f[1][0] - ox, f[1][1] - oy, f[1][2] - oz
        for x, y, z in f[2:]:
            cx, cy, cz = x - ox, y - oy, z - oz
            volume += ax * (by * cz - bz * cy) + ay * (bz * cx - bx * cz) + az * (bx * cy - by * cx)
            bx, by, bz = cx, cy, cz
    if volume <= 0.0:
        return Problem(name, "inside out", f"the piece at {verts[faces[0][0]]}")
    if len(openings) == 1 and name not in ("wheel", "mirror"):
        # the way the caps look is the way out of the piece's faces, turned round
        out = norm(scale(tuple(sum(c) for c in zip(*(cross(sub(b, a), sub(c, a)) for a, b, c in caps))), -1.0))
        if inside(add(openings[0], scale(out, 0.15))):
            return Problem(name, "looks into the body", f"the piece at {openings[0]}")
    return None


def _variant_problem(plan, car):
    """A field of `variants` that is not what was built, or None."""
    seen = _built(plan, car)
    for f in fields(plan.variants):
        said = getattr(plan.variants, f.name)
        if f.name not in UNSEEN and said != seen.get(f.name, "not shown"):
            return Problem(f.name, "variants do not say what was built",
                           f"they say {said}, the parts {seen.get(f.name, 'nothing')}")
    return None


def _spoiler_problem(plan, car):
    """The first spoiler that floats or hangs past the tail; narrow pieces are a wing's
    struts."""
    if not any(o.startswith("spoiler") for o in plan.variants.options):
        return None
    if "spoiler_roof" not in plan.variants.options:
        lid = max(x for line in plan.lines if line.name == "rear" for (x, y, z), _ in line.path
                  if y > plan.layout.rear.y - 0.45 * plan.layout.rear.radius)
        half = max(x for part in car.parts if part.name == "spoiler" for x, _, _ in part.mesh.verts)
        if not SPOILER_SPAN[0] <= half / lid <= SPOILER_SPAN[1]:
            return Problem("spoiler", "not as wide as the boot's lid", f"{2 * half:.2f} m on one of {2 * lid:.2f}")
    pieces = [_points(part.mesh, f) for part in car.parts if part.name == "spoiler"
              for f in _pieces(part.mesh.faces)]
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
                return Problem("spoiler", "hangs past the tail",
                               f"by {max(y for y, _ in at_x) - tail:.3f} m at x = {x:.2f}")
            if p in wing:
                continue
            # a foot is the underside: at least its front edge is in the body, both on a strut
            feet = sorted((min(z for yy, z in at_x if yy == y), y) for y in {y for y, _ in at_x})
            gaps = [z - hit[2] if (hit := shell.cast(2, x, y)) else 1.0 for z, y in feet]
            gap = max(gaps) if struts(p) else min(gaps)
            if gap > 0.0:
                return Problem("spoiler", "floats", f"{gap:.3f} m above the body at x = {x:.2f}")
    if wing and min(max(z for _, _, z in p) for p in pieces if struts(p)) < \
            min(z for _, _, z in wing[0]):
        return Problem("spoiler", "floats", "the wing stands clear of its struts")
    return None


def _spare_problem(plan, car):
    """A spare wheel that is in the tailgate or stands far off it anywhere, or is no wheel's depth."""
    found = [part.mesh for part in car.parts if part.name == "spare_wheel"]
    if not found:
        return None
    mesh = max(found, key=lambda m: max(x for x, _, _ in m.verts))      # the cover; the other is its bracket
    flat = [f for f in mesh.faces if len(f) == 3]       # the middle of its two ends
    axis = norm(face_normal(mesh, max(flat, key=lambda f: sum(mesh.verts[i][1] for i in f))))
    along = [dot(p, axis) for p in mesh.verts]
    gaps = [y - plan.surface.tail(x, z) for (x, y, z), a in zip(mesh.verts, along) if a < min(along) + 1e-4]
    if min(gaps) < 0.0:
        return Problem("spare_wheel", "sunk in the tailgate", f"by {-min(gaps):.3f} m")
    if min(gaps) > MAX_SPARE_GAP[0] or max(gaps) > MAX_SPARE_GAP[1]:
        return Problem("spare_wheel", "floats", f"{min(gaps):.3f} to {max(gaps):.3f} m behind the tailgate")
    depth = max(along) - min(along)
    if not SPARE_DEPTH[0] <= depth <= SPARE_DEPTH[1]:
        return Problem("spare_wheel", "not as deep as a wheel", f"{depth:.3f} m, not {SPARE_DEPTH[0]} to {SPARE_DEPTH[1]}")
    return None


def _rail_problem(plan, car):
    """A roof rail that does not keep one height over the roof between its feet, or runs on where the roof falls."""
    for part in car.parts:
        if part.name == "rails":
            verts, _ = _drawn(part)
            y0, y1 = min(y for _, y, _ in verts), max(y for _, y, _ in verts)
            x = sum(x for x, _, _ in verts) / len(verts)
            along = sorted({round(y, 2) for _, y, _ in verts})
            over = [max(z for _, yy, z in verts if abs(yy - y) < 0.03) - plan.surface.top(x, y) for y in along if y0 + 0.14 < y < y1 - 0.14]
            if max(over) - min(over) > MAX_RAIL_DRIFT:
                return Problem(part.name, "does not follow the roof", f"it stands {min(over):.3f} to {max(over):.3f} m over it")
            fall = max(plan.surface.top(x, y) for y in along) - plan.surface.top(x, y1 - 0.02)
            if fall > MAX_RAIL_FALL:
                return Problem(part.name, "runs on down the tail", f"its rear foot is {fall:.3f} m under the roof")
    return None


def _skid_problem(plan, car):
    """A skid plate that the body hides, seen from ahead or from below, that hangs into the clearance, or that stands
    before the number plate."""
    mesh = next((part.mesh for part in car.parts if part.name == "skid_plate"), None)
    if not mesh:
        return None
    (x0, y0, z0), (x1, y1, z1) = bounds([mesh])
    if z0 < plan.dims.clearance - 1e-3:
        return Problem("skid_plate", "hangs into the clearance", f"at {z0:.3f} m, under {plan.dims.clearance}")
    plate, skin, xs = RayMesh(mesh), plan.surface.skin, [x0 + (x1 - x0) * t for t in (0.15, 0.5, 0.85)]
    for axis, places, seen in ((1, [z0 + (z1 - z0) * t for t in (0.75, 0.9)], "ahead"),
                               (2, [y0 + (y1 - y0) * t for t in (0.3, 0.6, 0.9)], "below")):
        across, way = [(1.0, 0.0, 0.0), (0.0, 0.0, 1.0) if axis == 1 else (0.0, 1.0, 0.0)], (0.0, float(axis == 1), float(axis == 2))
        for x in xs:
            for at in places:
                start = (x, -9.0, at) if axis == 1 else (x, at, -9.0)
                near, body = (rays.near(*across, (x, x, at, at)).cast(start, way) for rays in (plate, skin))
                if near is None or body is None or near[0][axis] > body[0][axis] - SKID_SHOWS:
                    return Problem("skid_plate", "buried in the body", f"seen from {seen} at x = {x:.2f}, {at:.2f}")
    holder = next(part.mesh for part in car.parts if part.name == "plate_front")
    if at := stands_before(mesh, holder):
        return Problem("skid_plate", "goes through the number plate", f"at {at}")
    return None


def _outside(p, polygon):
    """How far a point lies outside a polygon; 0 inside it."""
    return max(0.0, -depth_inside(p, polygon))


def _sidecar_problem(plan, car):
    doc = json.loads(json.dumps(plan_to_dict(plan)))
    for light in plan.lights:       # a round one may turn away from the view, by a third
        if light.shape == "round" and max(light.size) > 1.5 * min(light.size):
            return Problem(f"{light.role} {light.kind}", "called round and is not", f"it measures {light.size}")
    return _pillar_problem(plan) or _glass_problem(plan, car) or _screen_problem(plan, car, doc) or _door_problem(plan, car, doc)


def _pillar_problem(plan):
    """A panel left blank behind the last side glass, or a front window shorter than the rear door's.
    A van with a sliding door is blank there by design."""
    zones, rake = plan.layout.zones, plan.layout.rake
    if zones.doors[-1][0] == "sliding":
        return None
    glass, screen = zones.side_windows[-1][1], zones.rear_glass[0]
    blank = screen - glass          # at the roof, or at the foot of glass that leans over a sloping screen
    if rake.at(glass):
        blank = zones.rear_glass[1] - rake.at(glass) / RAKE_FADE - glass
    if blank > MAX_REAR_PILLAR:
        return Problem("rear pillar", "a blank panel", f"{blank:.2f} m behind the last side glass")
    if len(zones.doors) > 1:
        start = min(y for d in plan.doors if d.name == "front_right" for y, _ in d.outline)
        (_, middle), (_, end) = zones.doors
        if middle - start > MAX_FRONT_DOOR * (end - middle):
            return Problem("front door", "far longer than the rear one", f"{middle - start:.2f} m to {end - middle:.2f}")
    long = {door: b - a for door, (a, b) in zip(zones.carried, zones.side_windows) if door}
    first, last = zones.side_windows[-1]
    axle, reach = plan.wheels[2].hub[1], plan.dims.wheel_radius
    if len(zones.doors) == 1 and last > axle - 0.5:         # a long door, and seats behind it
        if zones.quarter and last - first > MAX_FIXED_GLASS * long["front"]:
            return Problem("front door", "its window is no larger than the fixed one behind it",
                           f"{long['front']:.2f} m against {last - first:.2f}")
        if axle - reach - zones.doors[0][1] > MAX_DOOR_SHORT:
            return Problem("front door", "ends far ahead of the rear wheel", f"{axle - reach - zones.doors[0][1]:.2f} m")
    if long["front"] < long.get("rear", 0.0) - 0.02:
        return Problem("front door", "its window is shorter than the rear door's",
                       f"{long['front']:.2f} m against {long['rear']:.2f}")
    return None


def _glass_problem(plan, car):
    """The first glass the plan announces that the shell does not have, or has besides."""
    zones = plan.layout.zones
    screens = len(_pieces(_of(car.shell, "glass")))
    want = [n for n in ("windscreen", "rear_glass", "sunroof") if getattr(zones, n)]
    if screens != len(want):
        return Problem("glass", "not the plan's screens", f"it has {want}, the shell {screens} of them")
    sides = len(_pieces(_of(car.shell, "window")))
    if sides != 2 * len(zones.side_windows):
        return Problem("glass", "not the plan's side windows",
                       f"it has {len(zones.side_windows)} a side, the shell {sides} in all")
    if zones.rear_glass:
        middle = row_line(plan.layout, ROWS - 1, glass_ends(plan.layout, zones.rear_glass))
        if (tall := math.dist(middle[0], middle[-1])) < MIN_REAR_GLASS:
            return Problem("rear glass", "a slit", f"{tall:.3f} m of glass from its head to its foot")
    return None


def _screen_problem(plan, car, doc):
    """The first screen or sunroof that is not where the sidecar says, on the centreline."""
    screens = sorted([y for x, y, _ in _points(car.shell, faces) if abs(x) < 1e-9]
                     for faces in _pieces(_of(car.shell, "glass")))
    names = [n for n in ("windscreen", "sunroof", "rear") if doc["glass"][n]]
    if len(screens) != len(names):
        return Problem("glass", "not the sidecar's screens", f"it has {names}, the shell {len(screens)}")
    for name, ys in zip(names, screens):
        if max(abs(a - b) for a, b in zip(doc["glass"][name], (min(ys), max(ys)))) > 1e-3:
            return Problem(name, "not where the sidecar says", f"it is at y = {min(ys):.3f} to {max(ys):.3f}")
    return None


def _door_problem(plan, car, doc):
    """The first side door whose outline does not hold its window, or stands off it."""
    windows = sorted([(y, z) for x, y, z in _points(car.shell, faces)]
                     for faces in _pieces(_of(car.shell, "window"))
                     if car.shell.verts[faces[0][0]][0] < 0)[plan.layout.zones.fixed_ahead:]
    doors = [d for d in doc["doors"] if d["side"] == "right"]
    for window, door in zip(windows, doors):        # any more windows are fixed
        out = max(_outside(p, door["outline"]) for p in window)
        if out > 1e-3:
            return Problem(door["name"], "its window lies outside its outline", f"by {out:.3f} m")
        y, z = max(window, key=lambda p: p[0] + 1.5 * p[1])     # the window's top rear corner
        if _outside((y + MAX_DOOR_FRAME, z - 0.05), door["outline"]) == 0.0:
            return Problem(door["name"], "ends far behind its window", f"more than {MAX_DOOR_FRAME} m")
    return None


