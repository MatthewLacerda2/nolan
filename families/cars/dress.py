"""Dresses the shell: picks a place for every lamp, grille, plate, shut line and fitting, and
has it made there. Pure Python; the parts themselves are in lamps.py, fittings.py, lines.py.

Heights at the front and rear are shared out from the bumper's ledge: lamps, grille and boot
above it, plate, intakes and fog lamps below. Every pocket's outline is kept as a `Footprint`,
so the seed sweep can hold that no two of them cross.
"""
import math
import random
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from . import fittings, lamps, lines
from .body import J_BUMPER_LO, J_ROCKER, LEDGE, Layout, Surface, station_line, wrap_lines
from .laid import Face, Point2, inset_ring, rounded, shifted, spread
from .lines import Line
from .mesh import Mesh, Vec3, dot, lerp, sub
from .parts import mirror_x, with_mirror

FRONT, REAR = (0.0, 1.0, 0.0), (0.0, -1.0, 0.0)
NOSE_LINE = 0.01        # the bonnet shuts this far under the tip of the nose, m
MARGIN = 0.012          # least body between two pockets, or a pocket and a bumper's ledge, m
SPARE = 0.95            # the cover of a spare wheel on the tail, as a share of a wheel's size
FILLER = 0.062          # half the fuel filler's flap, m


@dataclass(frozen=True)
class Part:
    """One solid or surface of a part; several make up a lamp or a grille, under one name."""

    name: str
    mesh: Mesh
    mirrored: bool = False      # its second half is the mirror image of its first


@dataclass(frozen=True)
class Light:
    role: str                   # headlight | taillight | indicator
    kind: str                   # main | fog | repeater
    side: str                   # left | right | centre
    centre: Vec3                # on the lens
    size: tuple[float, float]   # width and height of the outline, m
    shape: str


@dataclass(frozen=True)
class Footprint:
    """What a part covers of one end of the car, seen square on: its outline in (x, z)."""

    name: str
    end: str                    # front | rear
    outline: tuple[Point2, ...]


@dataclass
class Dressing:
    """What dressing the shell adds to the plan."""

    cutters: list[tuple[str, Mesh]] = field(default_factory=list)
    parts: list[Part] = field(default_factory=list)
    lights: list[Light] = field(default_factory=list)
    footprints: list[Footprint] = field(default_factory=list)
    lines: list[Line] = field(default_factory=list)
    points: dict[str, Vec3] = field(default_factory=dict)
    ends: dict[bool, dict[int, list[Vec3]]] = field(default_factory=dict)   # body.wrap_lines

    def add(self, name: str, meshes: Sequence[Mesh], both: bool = False) -> None:
        self.parts += [Part(name, with_mirror(m) if both else m, both) for m in meshes]

    def cut(self, name: str, cutter: Mesh, both: bool = False) -> None:
        self.cutters.append((name, with_mirror(cutter) if both else cutter))

    def footprint(self, name: str, end: str, face: Face, points: Sequence[Point2],
                  both: bool = False) -> None:
        seen = [face.at(a, b) for a, b in points]
        self.footprints.append(Footprint(name, end, tuple((x, z) for x, _, z in seen)))
        if both:
            self.footprints.append(Footprint(name, end, tuple((-x, z) for x, _, z in seen[::-1])))

    def lamp(self, lamp: lamps.Lamp, role: str, kind: str, shape: str, both: bool = True) -> None:
        end = "front" if role == "headlight" else "rear"
        self.cut(f"{role}_{kind}", lamp.cutter, both)
        self.add(role if kind == "main" else kind, lamp.meshes, both)
        self.footprint(f"{role}_{kind}", end, lamp.face, lamp.points, both)
        size = tuple(round(s, 3) for s in lamps.bounds_of(lamp))
        x, y, z = (round(c, 4) for c in lamp.centre())
        sides = (("left", x), ("right", -x)) if both else (("centre", x),)
        self.lights += [Light(role, kind, side, (sx, y, z), size, shape) for side, sx in sides]


def _lip(out: Dressing, front: bool) -> float:
    """Height of a bumper's lower edge in the middle of the car."""
    row = out.ends[front][J_ROCKER + 1]
    return row[len(row) // 2][2]


def _round(p: Sequence[float]) -> Vec3:
    return tuple(round(c, 4) for c in p)


def dress(kind, v, k, lay: Layout, on: Surface, doors: Sequence, spans: Sequence[Point2],
          deck: bool, stream: Callable[[str], random.Random]) -> Dressing:
    """Everything the shell wears. `stream` gives a random stream per concern."""
    out = Dressing(ends={at_front: wrap_lines(lay, at_front) for at_front in (True, False)})
    front(out, v, k, lay, on, stream("front"))
    rear(out, kind, v, k, lay, on, deck, stream("rear"))
    sides(out, v, k, lay, on, doors, spans, kind.label == "Van")
    return out


# ---------- the front ------------------------------------------------------

def front(out: Dressing, v, k, lay: Layout, on: Surface, rng: random.Random) -> None:
    """Head lamps, grille, bumper intakes, fog lamps and plate."""
    w = lay.half_width.at(k.y0 + 0.3)
    ledge = lay.z_bumper[1] + LEDGE
    top = k.bonnet - lay.front.drop - NOSE_LINE - 0.006     # under the bonnet's line
    room = max(0.08, top - ledge) / 2 - MARGIN      # half the height free for a lamp

    shape = v.headlights
    hh = min(room, {"slim": rng.uniform(0.045, 0.055), "round_pair": 0.085}.get(
        shape, rng.uniform(0.075, 0.105)))
    hw = {"slim": rng.uniform(0.22, 0.27), "oval": rng.uniform(0.17, 0.2), "round_pair": hh}.get(
        shape, rng.uniform(0.19, 0.245))
    hz = ledge + MARGIN + hh + 2 * (room - hh) * rng.uniform(0.5, 1.0)
    face = Face(on.rays, (w - 0.045 - hw, k.y0, hz), (-0.2, 1.0, 0.0))
    places = [(0.0, hw, hh)]
    if shape == "round_pair":
        places.append((-(1.9 * hh + 0.02), 0.85 * hh, 0.85 * hh))
    for da, half_w, half_h in places:
        points = shifted(lamps.outline("round" if shape == "round_pair" else shape, half_w, half_h),
                         da, 0.0)
        out.lamp(lamps.head_lamp(face, points, v.headlight_units, v.headlight_housing),
                 "headlight", "main", "round" if shape == "round_pair" else shape)
    inner = min(x for f in out.footprints for x, _ in f.outline if x > 0)

    middle = Face(on.rays, (0.0, k.y0, 0.0), FRONT)
    plate = lay.z_bumper[1] - 0.018 - fittings.PLATE[1]
    lip, ceiling = _lip(out, True) + 0.018, lay.z_bumper[1] - 0.065    # room for intakes
    # the foot of a grille that goes down behind the plate: a strip stays free below it
    foot = max(plate - fittings.PLATE[1] + 0.02, lip + 0.075)
    if v.grille != "none":
        _grille(out, v, middle, inner - MARGIN, (ledge, top), hz, foot, rng)
    _intakes(out, v, on, k, middle, w, (lip, ceiling),
             foot - 0.035 if v.grille == "tall" else ceiling, rng)
    meshes, centre = fittings.plate(middle, plate)
    out.add("plate_front", meshes)
    out.points["plate_front"] = _round(centre)


GRILLE_HEIGHT = {"slot": 0.36, "split": 0.62, "wide": 0.74, "arch": 0.86, "oval": 0.78, "tall": 0.86}
GRILLE_WIDTH = {"arch": (0.6, 0.85), "oval": (0.6, 0.85), "tall": (0.58, 0.75)}   # of the gap


def _grille(out: Dressing, v, face: Face, half: float, band: tuple[float, float], level: float,
            foot: float, rng: random.Random) -> None:
    """The grille between the lamps, `half` the gap's half-width, in the `band` over the
    bumper; a slot stays `level` with the lamps, a `tall` one goes down to `foot`."""
    rim = fittings.FRAMES[v.grille_frame][0]
    lo, hi = band[0] + MARGIN + rim, band[1] - MARGIN - rim
    tall = min(GRILLE_HEIGHT[v.grille] * (band[1] - band[0]), hi - lo)
    middle = level if v.grille in ("slot", "split") else hi - tall / 2
    middle = min(hi - tall / 2, max(lo + tall / 2, middle))
    b0, b1 = foot if v.grille == "tall" else middle - tall / 2, middle + tall / 2
    half = max(0.12, (half - rim) * rng.uniform(*GRILLE_WIDTH.get(v.grille, (1.0, 1.0))))
    points = fittings.grille_outline(v.grille, half, b0, b1)
    bars = {"chrome": "chrome", "slim": rng.choice(("trim", "chrome"))}.get(v.grille_frame, "trim")
    cutter, meshes = fittings.grille(face, points, v.grille_fill,
                                     "trim" if v.grille_fill == "mesh" else bars, v.grille_frame,
                                     v.grille == "split")
    out.cut("grille", cutter)
    out.add("grille", meshes)
    out.footprint("grille", "front", face, inset_ring(points, -rim))


def _intakes(out: Dressing, v, on: Surface, k, middle: Face, w: float,
             heights: tuple[float, float], under: float, rng: random.Random) -> None:
    """The bumper's openings between two heights: one in the middle, no higher than `under`,
    one a side, fog lamps."""
    b0, b1 = heights
    fogs = "fog_lights" in v.options
    tall = min(under - b0, rng.uniform(0.07, 0.11))
    side = 0.76 * w                     # x of what is at the corners
    if v.intake != "none" and tall > 0.035:
        hw = {"slot": 0.42, "wide": 0.62, "trio": 0.46}[v.intake] * w
        if fogs or v.intake == "trio":
            hw = min(hw, side - 0.15)
        points = rounded([(-hw, b0), (hw, b0), (0.93 * hw, b0 + tall), (-0.93 * hw, b0 + tall)],
                         0.3 * tall, step=0.07)
        cutter, meshes = fittings.intake(middle, points, v.intake_fill)
        out.cut("intake", cutter)
        out.add("intake", meshes)
        out.footprint("intake", "front", middle, points)
    hh = min(0.05, (b1 - b0) / 2)
    if hh < 0.02 or not (fogs or v.intake == "trio"):
        return
    face = Face(on.rays, (side, k.y0, (b0 + b1) / 2), (-0.45, 1.0, 0.0))
    if v.intake == "trio":
        points = face.fit(rounded([(-0.1, -hh), (0.1, -0.9 * hh), (0.1, hh), (-0.06, 0.8 * hh)],
                                  0.016, step=0.05))
    else:
        points = lamps.outline("round", min(0.045, hh), min(0.045, hh))
    if fogs:
        out.lamp(lamps.fog_lamp(face, points), "headlight", "fog", "round")
        return
    cutter, meshes = fittings.intake(face, points, v.intake_fill)
    out.cut("intake_side", cutter, both=True)
    out.add("intake_side", meshes, both=True)
    out.footprint("intake_side", "front", face, points, both=True)


# ---------- the rear -------------------------------------------------------

@dataclass(frozen=True)
class _Tail:
    """One tail lamp to make: on +X, or across the middle of the car."""

    shape: str
    centre: Vec3
    direction: Vec3
    half: Point2
    cells: str
    both: bool = True


def rear(out: Dressing, kind, v, k, lay: Layout, on: Surface, deck: bool,
         rng: random.Random) -> None:
    """Tail lamps, the boot's or tailgate's line, plate and exhaust."""
    ledge = lay.z_bumper[1] + LEDGE
    top = k.deck - lay.crown.at(k.y1) - lay.rear.drop       # the boot's edge at the tip
    tails = _tails(kind, v, k, lay, ledge, top, rng)
    inner = min(t.centre[0] - t.half[0] for t in tails if t.both)

    glass = lay.zones.rear_glass
    edge = lines.panel_side(lay, [lay.rear.y - 0.45 * lay.rear.radius])[0][0] - 0.02
    if k.pickup:
        line = lines.rear_line(on.rays, lay, lay.rear.y - 0.12, ledge - 0.002,
                               min(edge, inner - 0.03), crosses=False)
    else:
        line = lines.rear_line(on.rays, lay, glass[1] + 0.045 if deck else glass[0] - 0.045,
                               ledge - 0.002, edge, crosses=True)
    out.lines.append(line)

    for t in tails:
        face = Face(on.rays, t.centre, t.direction)
        points = lamps.outline(t.shape, *t.half)
        seam = None
        if t.both and not k.pickup:     # where the boot's line crosses the lamp
            x, _, z = t.centre
            at = dot(sub((edge, on.tail(edge, z), z), t.centre), face.ua)
            a0, a1, _, _ = spread(points)
            seam = at if a0 + 0.03 < at < a1 - 0.03 else None
        out.lamp(lamps.tail_lamp(face, points, t.cells, seam), "taillight", "main", t.shape, t.both)

    middle = Face(on.rays, (0.0, k.y1, 0.0), REAR)
    if v.rear_plate == "boot" and top - ledge > 2 * fittings.PLATE[1] + 0.09:
        b = ledge + MARGIN + fittings.PLATE[1] + 0.022
        cutter, points = fittings.plate_recess(middle, b)
        out.cut("plate", cutter)
        out.footprint("plate", "rear", middle, points)
        meshes, centre = fittings.plate(middle, b, proud=-0.012)
    else:
        meshes, centre = fittings.plate(middle, lay.z_bumper[1] - 0.018 - fittings.PLATE[1])
    out.add("plate_rear", meshes)
    out.points["plate_rear"] = _round(centre)

    x = (1 if v.exhaust_side == "left" else -1) * lay.half_width.at(k.y1) * 0.58
    lip = _lip(out, False)
    tip = (x, on.tail(abs(x), lip) + 0.012, lip - 0.055)
    out.add("exhaust", fittings.exhaust(tip, 0.45, v.exhaust))
    out.points["exhaust"] = _round(tip)


def _tails(kind, v, k, lay: Layout, ledge: float, top: float, rng: random.Random) -> list[_Tail]:
    """Where the tail lamps go: on the tail and its corners, under the boot's edge."""
    x = lay.half_width.at(k.y1 - 0.3) - 0.04
    room = max(0.04, (top - ledge) / 2 - MARGIN)        # half the height free for a lamp
    across, corner = (-0.15, -1.0, 0.0), (-0.4, -1.0, 0.0)
    if v.taillights == "vertical":
        high = k.belt + 0.3 if kind.label in ("Van", "SUV") else k.deck - 0.02
        if k.pickup:
            high = k.deck - lay.rear.drop - 0.05
        hh = (high - ledge - MARGIN) / 2
        return [_Tail("vertical", (x - 0.075, k.y1, ledge + MARGIN + hh), (-0.3, -1.0, 0.0),
                      (0.075, hh), v.taillight_cells)]
    if v.taillights == "round":
        r = min(0.068, room)
        return [_Tail("round", (x - 0.08 - dx, k.y1, top - 0.03 - r), across, (r, r), v.taillight_cells)
                for dx in (0.0, 2 * r + 0.03)]
    if v.taillights == "bar":           # end lamps joined by one across the car
        hh = min(0.055, room)
        z, hw = top - 0.035 - hh, 0.13
        inner = x - 0.01 - 2 * hw
        return [_Tail("rect", (x - 0.01 - hw, k.y1, z), across, (hw, hh), v.taillight_cells),
                _Tail("rect", (0.0, k.y1, z), REAR, (inner - 0.03, 0.8 * hh), "plain", both=False)]
    hh = min(room, rng.uniform(0.07, 0.11))
    hw = rng.uniform(0.2, 0.26) if v.taillights == "wrap" else rng.uniform(0.17, 0.24)
    if "spare_wheel" in v.options:
        hw = min(hw, (x - SPARE * k.r - 0.04) / 2)
    z = top - 0.03 - hh
    lamp = _Tail(v.taillights, (x - hw, k.y1, z), corner if v.taillights == "wrap" else across,
                 (hw, hh), v.taillight_cells)
    if v.taillights == "split":         # its inner part sits on the boot lid
        inner = 0.45 * hw
        outer = 0.62 * hw
        return [_Tail("split", (x - outer, k.y1, z), across, (outer, hh), v.taillight_cells),
                _Tail("rect", (x - 2 * outer - 0.02 - inner, k.y1, z), across, (inner, 0.9 * hh),
                      "plain")]
    return [lamp]


# ---------- the sides and the bonnet ---------------------------------------

def sides(out: Dressing, v, k, lay: Layout, on: Surface, doors: Sequence, spans: Sequence[Point2],
          vans: bool) -> None:
    """The lines of doors, bonnet, bumpers and fuel filler, and what the doors and the wings
    carry."""
    right = [d for d in doors if d.side == "right"]     # every side door has one there
    face = Face(on.rays, (0.0, 0.0, k.belt), (-1.0, 0.0, 0.0))
    ends = [max(y for y, z in d.outline if z < lay.belt.at(y)) for d in right]
    out.lines += lines.door_lines(face, [(d.name.split("_")[0], d.kind != "sliding", d.outline)
                                         for d in right], [lay.belt.at(b) for b in ends])
    out.lines.append(lines.bonnet_line(on.rays, lay, k.y_cowl - 0.05,
                                       k.bonnet - lay.front.drop - NOSE_LINE))
    for at_front, y in ((True, k.yf), (False, k.yr)):
        out.lines.append(lines.bumper_line(out.ends[at_front], at_front, y, 0.5 * k.ra))

    for d, end in zip(right, ends):
        a = end - 0.155
        b = lay.creases.shoulder.at(a) + 0.045 - k.belt
        cutter, meshes = fittings.handle(face, a, b, v.handles, v.handle_finish)
        both = d.kind != "sliding"
        out.cut("handle", cutter if both else mirror_x(cutter), both)
        out.add("handle", meshes if both else [mirror_x(m) for m in meshes], both)
    _filler(out, v, k, lay, face, ends[-1])
    if v.bumper in ("strip", "strip_side"):
        _strips(out, v, k, lay, right, ends, face)
    if v.repeater == "wing":
        a, b = k.yf + 0.55 * k.ra, k.r + k.ra + 0.035 - k.belt
        out.add("repeater", [lamps.repeater(face, shifted(lamps.outline("round", 0.026, 0.012),
                                                          a, b))], both=True)
        x, y, z = face.at(a, b)
        out.lights += [Light("indicator", "repeater", side, _round((sx * x, y, z)), (0.052, 0.024),
                             "round") for side, sx in (("left", 1.0), ("right", -1.0))]

    # mirrors at the front corner of the front side window
    y = spans[0][0] + 0.09
    z = lay.belt.at(y) - 0.02
    root = (on.side(y, z), y, z)
    big = vans or k.pickup
    reach, height = (0.2, 0.2) if big else (0.2, 0.125)
    role = "trim" if "mirror_black" in v.options else "body"
    out.add("mirror", fittings.mirror(root, reach, height, role), both=True)
    tip = (root[0] + 0.045 + reach, y, z + 0.045 + height / 2)
    out.points["mirror_left"], out.points["mirror_right"] = _round(tip), _round((-tip[0], *tip[1:]))
    _wipers(out, k, lay, on)


def _arch_half(k, z: float) -> float:
    """Half the width of a wheel arch at height z."""
    return math.sqrt(max(0.0, k.ra ** 2 - (z - k.r) ** 2))


def _filler(out: Dressing, v, k, lay: Layout, face: Face, door_end: float) -> None:
    """The fuel filler's flap, over the rear wheel, behind the last door."""
    y = k.y_bed + 0.3 if k.pickup else k.yr + 0.2 * k.ra
    y = min(max(y, door_end + 0.05 + FILLER), k.y1 - lay.rear.radius - 0.1 - FILLER)
    over = k.r + math.sqrt(max(0.0, (k.ra + 0.05) ** 2 - max(0.0, abs(y - k.yr) - FILLER) ** 2))
    low = max(over, lay.z_bumper[1] + 0.05) + FILLER
    z = max(low, lay.belt.at(y) - 0.05 - FILLER)
    line = lines.filler_line(face, y, z, FILLER)
    side = -1.0 if v.exhaust_side == "left" else 1.0
    if side < 0:
        line = lines.Line(line.name, [((-p[0], *p[1:]), (-n[0], *n[1:])) for p, n in line.path],
                          mirror_x(line.cutter))
    out.lines.append(line)
    x, _, _ = face.at(y - face.centre[1], z - face.centre[2])
    out.points["fuel_filler"] = _round((side * x, y, z))


STRIP_AT = 0.65         # height of the rub strips, between the two upper rows of a bumper


def _strips(out: Dressing, v, k, lay: Layout, doors: Sequence, ends: Sequence[float],
            face: Face) -> None:
    """The rub strip round each bumper and, with `strip_side`, along the doors."""
    height, thick = fittings.STRIP
    z = lay.z_bumper[0] + STRIP_AT * (lay.z_bumper[1] - lay.z_bumper[0])
    clear = _arch_half(k, z) + 0.05
    for at_front, y_arch in ((True, k.yf), (False, k.yr)):
        low, high = (out.ends[at_front][J_BUMPER_LO + d] for d in (0, 1))
        path = lines.level_path([lerp(p, q, STRIP_AT) for p, q in zip(low, high)], y_arch)
        path = [(p, n) for p, n in path if p[0] > 0.0 and abs(p[1] - y_arch) > clear
                and (p[1] < y_arch) == at_front]
        gap = fittings.PLATE[0] + 0.03       # the plate's
        path = [lines.cross_x(path, gap), *(q for q in path if q[0][0] > gap + 0.01)] \
            if path[0][0][0] < path[-1][0][0] else \
            [*(q for q in path if q[0][0] > gap + 0.01), lines.cross_x(path, gap)]
        out.add("strip", [fittings.moulding(path, height, thick, "trim")], both=True)
    if v.bumper != "strip_side":
        return
    starts = [doors[0].outline[0][0], *ends[:-1]]
    for d, a, b in zip(doors, starts, ends):
        a, b = max(a + 0.012, k.yf + clear), min(b - 0.012, k.yr - clear)
        n = max(2, round((b - a) / 0.1))
        path = face.path([(a + (b - a) * i / n, z - face.centre[2]) for i in range(n + 1)])
        out.add("strip", [fittings.moulding(path, height, thick, "trim")], both=True)


def _wipers(out: Dressing, k, lay: Layout, on: Surface) -> None:
    """Two wipers parked along the foot of the windscreen, both pointing the same way."""
    base, up = (station_line(lay, k.y_cowl + d) for d in (0.055, 0.1))
    cowl = station_line(lay, k.y_cowl - 0.035)
    face = Face(on.rays, (0.0, k.y_cowl, k.belt), (0.0, 0.0, -1.0))

    def y_at(line: Sequence[Vec3], x: float) -> float:
        """The y of a station's line across the car, at x."""
        x = abs(x)
        for (x0, y0, _), (x1, y1, _) in zip(line, line[1:]):
            if x1 <= x <= x0:
                return y0 + (y1 - y0) * (x0 - x) / max(x0 - x1, 1e-9)
        raise ValueError(f"no glass at x = {x}")
    half = base[3][0] - 0.03            # J_PILLAR, the glass's own edge
    meshes: list[Mesh] = []
    for x0, x1 in ((half, 0.04), (-0.01, -half + 0.04)):
        xs = [x0 + (x1 - x0) * i / 8 for i in range(9)]
        blade = [(x, y_at(base, x) + (y_at(up, x) - y_at(base, x)) * i / 8 - k.y_cowl)
                 for i, x in enumerate(xs)]
        path = face.path(blade)
        px = x0 - 0.07
        meshes += fittings.wiper([p for p, _ in path], [n for _, n in path],
                                 face.at(px, y_at(cowl, px) - k.y_cowl))
    out.add("wipers", meshes)
