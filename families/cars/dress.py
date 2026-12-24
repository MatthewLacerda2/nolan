"""Dresses the shell: picks a place for every lamp, grille, plate, shut line and fitting, and
has it made there. Pure Python; the parts themselves are in lamps.py, fittings.py, lines.py.

Heights at the front and rear are shared out from the bumper's ledge: lamps, grille and boot
above it, plate, intakes and fog lamps below. Every pocket's outline is kept as a `Footprint`,
so the seed sweep can hold that no two of them cross.
"""
import math
from collections.abc import Sequence
from dataclasses import dataclass, field

from core.mesh import (Mesh, Vec3, add, dot, lerp, mirror_x, norm, scale, sub, with_mirror)
from core.streams import Stream, Streams

from . import fittings, lamps, lines, tails
from .body import (J_BUMPER_LO, J_ROCKER, LEDGE, ROWS, Layout, Surface, glass_ends, row_line,
                   station_line, wrap_lines)
from .laid import Face, Path, Point2, across, clip, inset_ring, rounded, shifted, spread
from .lines import Line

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
    """What a part covers of the body: a convex outline on the shell, seen along `toward`."""

    name: str
    outline: tuple[Vec3, ...]
    toward: Vec3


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
    door_end: float = 0.0       # the y at which the last side door ends

    def add(self, name: str, meshes: Sequence[Mesh], both: bool = False) -> None:
        self.parts += [Part(name, with_mirror(m) if both else m, both) for m in meshes]

    def cut(self, name: str, cutter: Mesh, both: bool = False) -> None:
        self.cutters.append((name, with_mirror(cutter) if both else cutter))

    def footprint(self, name: str, face: Face, points: Sequence[Point2],
                  both: bool = False) -> None:
        self.cover(name, [face.at(a, b) for a, b in points], face.d, both)

    def cover(self, name: str, outline: Sequence[Vec3], toward: Vec3, both: bool = False) -> None:
        self.footprints.append(Footprint(name, tuple(outline), toward))
        if both:
            self.footprints.append(Footprint(name, tuple((-x, y, z) for x, y, z in outline[::-1]),
                                             (-toward[0], *toward[1:])))

    def strip(self, path: Path, height: float, thick: float) -> None:
        """A rub strip along a path on the +X side, and its mirror image."""
        self.add("strip", [fittings.moulding(path, height, thick, "trim")], both=True)
        h = height / 2
        for (p, n), (q, m) in zip(path, path[1:]):
            self.cover("strip", [(*p[:2], p[2] - h), (*q[:2], q[2] - h), (*q[:2], q[2] + h),
                                 (*p[:2], p[2] + h)], norm(scale(add(n, m), -1.0)), both=True)

    def badge(self, face: Face, b: float) -> None:
        mesh, points = fittings.badge(face, b)
        self.add("badge", [mesh])
        self.footprint("badge", face, points)

    def lamp(self, lamp: lamps.Lamp, role: str, kind: str, shape: str, both: bool = True) -> None:
        self.cut(f"{role}_{kind}", lamp.cutter, both)
        self.add(role if kind == "main" else kind, lamp.meshes, both)
        self.footprint(f"{role}_{kind}", lamp.face, lamp.points, both)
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
          deck: bool, twin: bool, seeded: Streams) -> Dressing:
    """Everything the shell wears. `twin`: the tail opens as two doors."""
    out = Dressing(door_end=max(y for d in doors for y, z in d.outline if z < lay.belt.at(y)),
                   ends={at_front: wrap_lines(lay, at_front) for at_front in (True, False)})
    front(out, v, k, lay, on, seeded)
    rear(out, v, k, lay, on, deck, twin, seeded)
    sides(out, v, k, lay, on, doors, spans, kind.label == "Van")
    return out


# ---------- the front ------------------------------------------------------

def front(out: Dressing, v, k, lay: Layout, on: Surface, seeded: Streams) -> None:
    """Head lamps, grille, bumper intakes, fog lamps and plate."""
    w = lay.half_width.at(k.y0 + 0.3)
    ledge = lay.z_bumper[1] + LEDGE
    top = k.bonnet - lay.front.drop - NOSE_LINE - 0.006     # under the bonnet's line
    room = max(0.08, top - ledge) / 2 - MARGIN      # half the height free for a lamp

    shape, lamp = v.headlights, seeded("head lamp")
    hh = min(room, 0.105, {"slim": lamp.draw((0.045, 0.055)), "round_pair": 0.085}.get(
        shape, room * lamp.draw((0.8, 1.0))))
    hz = ledge + MARGIN + hh + 2 * (room - hh) * lamp.draw((0.5, 1.0))
    inner = w * lamp.draw((0.46, 0.56))
    wrap = lamp.draw({"oval": (0.03, 0.06), "slim": (0.12, 0.2)}.get(shape, (0.08, 0.2)))
    if shape == "round_pair":
        face = Face(on.skin, (w - 0.045 - hh, k.y0, hz), (-0.2, 1.0, 0.0))
        places = [(0.0, hh, hh), (-(1.9 * hh + 0.02), 0.85 * hh, 0.85 * hh)]
    else:                               # from beside the grille round into the wing
        p = (inner, on.nose(inner, hz), hz)
        y = p[1] + 0.06 + wrap
        q = (on.side(y, hz), y, hz)
        face = Face(on.skin, tuple((a + b) / 2 for a, b in zip(p, q)), (-0.5, 1.0, 0.0))
        places = [(0.0, dot(sub(q, p), face.ua) / 2, hh)]
    for da, half_w, half_h in places:
        points = shifted(lamps.outline(face, "round" if shape == "round_pair" else shape, half_w, half_h),
                         da, 0.0)
        out.lamp(lamps.head_lamp(face, points, v.headlight_units, v.headlight_housing,
                                 v.headlight_corner),
                 "headlight", "main", "round" if shape == "round_pair" else shape)
    inner = min(x for f in out.footprints for x, _, _ in f.outline if x > 0)

    middle = Face(on.skin, (0.0, k.y0, 0.0), FRONT)
    plate = lay.z_bumper[1] - 0.036 - fittings.PLATE[1]
    lip, ceiling = _lip(out, True) + 0.018, lay.z_bumper[1] - 0.065    # room for intakes
    # the foot of a grille that goes down behind the plate: a strip stays free below it
    foot = max(plate - fittings.PLATE[1] + 0.02, lip + 0.075)
    if v.grille != "none":
        _grille(out, v, middle, inner - MARGIN, (ledge, top), hz, foot, seeded)
    else:
        out.badge(middle, min(hz + 0.02, top - 0.045))
    _intakes(out, v, on, k, middle, w, (lip, ceiling),
             foot - 0.035 if v.grille == "tall" else ceiling, seeded("intake"))
    meshes, centre = fittings.plate(middle, plate)
    out.add("plate_front", meshes)
    out.footprint("plate", middle, fittings.plate_outline(plate, 0.008))
    out.points["plate_front"] = _round(centre)


GRILLE_HEIGHT = {"slot": 0.36, "split": 0.62, "wide": 0.74, "arch": 0.86, "oval": 0.78, "tall": 0.86}
GRILLE_WIDTH = {"arch": (0.7, 0.95), "oval": (0.75, 0.95), "tall": (0.65, 0.85)}   # of the gap


def _grille(out: Dressing, v, face: Face, half: float, band: tuple[float, float], level: float,
            foot: float, seeded: Streams) -> None:
    """The grille between the lamps, `half` the gap's half-width, in the `band` over the
    bumper; a slot stays `level` with the lamps, a `tall` one goes down to `foot`."""
    rim = fittings.FRAMES[v.grille_frame][0]
    lo, hi = band[0] + MARGIN + rim, band[1] - MARGIN - rim
    tall = min(GRILLE_HEIGHT[v.grille] * (band[1] - band[0]), hi - lo)
    middle = level if v.grille in ("slot", "split") else hi - tall / 2
    middle = min(hi - tall / 2, max(lo + tall / 2, middle))
    b0, b1 = foot if v.grille == "tall" else middle - tall / 2, middle + tall / 2
    half = max(0.12, (half - rim) * seeded("grille").draw(GRILLE_WIDTH.get(v.grille, (1.0, 1.0))))
    points = fittings.grille_outline(face, v.grille, half, b0, b1)
    bars = {"chrome": "chrome", "slim": seeded("grille bars").pick(("trim", "chrome"))}.get(v.grille_frame, "trim")
    cutter, meshes = fittings.grille(face, points, v.grille_fill,
                                     "trim" if v.grille_fill == "mesh" else bars, v.grille_frame,
                                     v.grille == "split", v.grille == "tall")
    out.cut("grille", cutter)
    out.add("grille", meshes)
    out.footprint("grille", face, inset_ring(points, -rim))


def _intakes(out: Dressing, v, on: Surface, k, middle: Face, w: float,
             heights: tuple[float, float], under: float, made: Stream) -> None:
    """The bumper's openings between two heights: one in the middle, no higher than `under`,
    one a side, fog lamps."""
    b0, b1 = heights
    fogs = "fog_lights" in v.options
    tall = min(under - b0, made.draw((0.07, 0.11)))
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
        out.footprint("intake", middle, points)
    hh = min(0.05, (b1 - b0) / 2)
    if hh < 0.02 or not (fogs or v.intake == "trio"):
        return
    face = Face(on.skin, (side, k.y0, (b0 + b1) / 2), (-0.45, 1.0, 0.0))
    if v.intake == "trio":
        points = face.fit(rounded([(-0.1, -hh), (0.1, -0.9 * hh), (0.1, hh), (-0.06, 0.8 * hh)],
                                  0.016, step=0.05))
    else:
        points = lamps.outline(face, "round", min(0.045, hh), min(0.045, hh))
    if fogs:
        out.lamp(lamps.fog_lamp(face, points), "headlight", "fog",
                 "rect" if v.intake == "trio" else "round")
        return
    cutter, meshes = fittings.intake(face, points, v.intake_fill)
    out.cut("intake_side", cutter, both=True)
    out.add("intake_side", meshes, both=True)
    out.footprint("intake_side", face, points, both=True)


# ---------- the rear -------------------------------------------------------

@dataclass(frozen=True)
class _Tail:
    """Where one tail lamp goes: from `inner`, its x on the tail, round the corner to `wrap`
    along the side, between two heights."""

    shape: str
    inner: float
    wrap: float
    low: float
    high: float
    share: tuple[float, float] = (0.0, 1.0)     # of the whole lamp, where it is split in two
    outer: float = 0.0                          # its outer end's x, where it stays on the tail
    beside: bool = False                        # all of it outside the opening's line


def rear(out: Dressing, v, k, lay: Layout, on: Surface, deck: bool, twin: bool,
         seeded: Streams) -> None:
    """Tail lamps, the line of the boot or the doors, plate and exhaust."""
    ledge = lay.z_bumper[1] + LEDGE
    top = k.deck - lay.crown.at(k.y1) - lay.rear.drop       # the boot's edge at the tip
    if not deck and not k.pickup:       # under the step in to the windows
        top = min(top, lay.belt.at(k.y1) + 0.005)
    w = lay.half_width.at(k.y1 - 0.3) - 0.04

    glass = lay.zones.rear_glass
    edge = lines.panel_side(lay, [lay.rear.y - 0.45 * lay.rear.radius])[0][0] - 0.02
    if v.taillights == "vertical":      # outside the opening, not in it
        edge = min(edge, w - 0.15)
    if k.pickup:
        line = lines.rear_line(on.skin, lay, lay.rear.y - 0.12, ledge - 0.002, edge,
                               crosses=False)
    else:
        line = lines.rear_line(on.skin, lay, glass[1] + 0.045 if deck else glass[0] - 0.045,
                               ledge - 0.002, edge, crosses=True)
    out.lines.append(line)
    if v.taillights == "round":
        _round_tails(out, v, k, on, line, w, ledge, top)
    else:
        for t in _tails(v, k, lay, line, w, ledge, top, seeded("tail lamp")):
            _tail(out, v, k, on, line, t)
    if v.taillights == "bar":           # the end lamps are joined by one across the lid
        low, high = min(p[2] for p in _tail_prints(out)[0]), max(p[2] for p in _tail_prints(out)[0])
        low, high = low + 0.14 * (high - low), high - 0.14 * (high - low)
        if v.rear_plate == "boot":      # over the plate
            low = max(low, ledge + MARGIN + 2 * fittings.PLATE[1] + 0.056)
        z, hh = (low + high) / 2, (high - low) / 2
        half = min(min(x for f in _tail_prints(out) for x, _, _ in f if x > 0),
                   _line_x(line, low, high)[0]) - 0.02
        face = Face(on.skin, (0.0, k.y1, z), REAR)
        out.lamp(tails.tail_lamp(face, lamps.outline(face, "rect", half, hh), "plain",
                                 v.taillight_surround), "taillight", "main", "bar", both=False)

    middle = Face(on.skin, (0.0, k.y1, 0.0), REAR)
    if v.rear_plate == "boot":
        b = ledge + MARGIN + fittings.PLATE[1] + 0.022
        cutter, points = fittings.plate_recess(middle, b)
        out.cut("plate", cutter)
        out.footprint("plate", middle, points)
        meshes, centre = fittings.plate(middle, b, proud=-0.012)
    else:
        b = lay.z_bumper[1] - 0.036 - fittings.PLATE[1]
        out.footprint("plate", middle, fittings.plate_outline(b, 0.008))
        meshes, centre = fittings.plate(middle, b)
    out.add("plate_rear", meshes)
    out.points["plate_rear"] = _round(centre)
    # a badge over the plate, where nothing else is
    foot = max((z for f in out.footprints if f.name == "plate" for _, y, z in f.outline if y > 0),
               default=0.0)
    low, high = max(foot, ledge) + 0.05, top - 0.055
    if high > low and not twin and v.taillights != "bar" and "spare_wheel" not in v.options:
        out.badge(middle, low + 0.7 * (high - low))
    if v.bumper in ("painted", "black"):
        face = Face(on.skin, (0.76 * w, k.y1, lay.z_bumper[0] + 0.4 * (lay.z_bumper[1]
                                                                       - lay.z_bumper[0])), REAR)
        points = lamps.outline(face, "slim", 0.075, 0.017)
        out.add("reflector", [lamps.reflector(face, points)], both=True)
        out.footprint("reflector", face, points, both=True)
    if twin:
        _twin_doors(out, k, lay, on, middle, ledge - 0.002)

    x = (1 if v.exhaust_side == "left" else -1) * lay.half_width.at(k.y1) * 0.58
    lip = _lip(out, False)
    tip = (x, on.tail(abs(x), lip) + 0.012, lip - 0.055)
    out.add("exhaust", fittings.exhaust(tip, 0.45, v.exhaust))
    out.points["exhaust"] = _round(tip)


def _tail_prints(out: Dressing) -> list[tuple[Vec3, ...]]:
    return [f.outline for f in out.footprints if f.name == "taillight_main"]


def boot_plate_fits(lay: Layout, k) -> bool:
    """Whether the tail over the bumper has room for a plate."""
    top = k.deck - lay.crown.at(k.y1) - lay.rear.drop
    return top - lay.z_bumper[1] - LEDGE > 2 * fittings.PLATE[1] + 0.09


def _line_up(line: lines.Line, low: float, high: float) -> list[Vec3]:
    """The opening's line on the +X side between two heights, from its foot up the tail."""
    half = [p for p, _ in line.path if p[0] > 0.0]
    if half[0][2] > half[-1][2]:
        half = half[::-1]
    out: list[Vec3] = []
    for p, q in zip(half, half[1:]):
        if q[2] > p[2] and q[2] >= low and p[2] <= high:
            for z in (max(low, p[2]), min(high, q[2])):
                out.append(lerp(p, q, (z - p[2]) / (q[2] - p[2])))
        if q[2] >= high:
            break
    return out or half[:1]


def _line_x(line: lines.Line, low: float, high: float) -> tuple[float, float]:
    """The least and the greatest x of the opening's line between two heights."""
    xs = [x for x, _, _ in _line_up(line, low, high)]
    return min(xs), max(xs)


def _seam(face: Face, line: lines.Line, low: float, high: float) -> tails.Seam:
    """The opening's line as the face sees it: between two straight ones."""
    seen = [(dot(q, face.ua), dot(q, face.ub)) for q in
            (sub(p, face.centre) for p in _line_up(line, low, high))]
    (a0, b0), (a1, b1) = seen[0], seen[-1]
    slope = (a1 - a0) / (b1 - b0) if b1 - b0 > 0.01 else 0.0
    offsets = [a - slope * b for a, b in seen]
    return slope, min(offsets), max(offsets)


def _tail(out: Dressing, v, k, on: Surface, line: lines.Line, t: _Tail) -> None:
    """One corner lamp, seen from the corner: its cells follow the body round it."""
    z = (t.low + t.high) / 2
    p = (t.inner, on.tail(t.inner, z), z)
    if t.outer:
        q, angle = (t.outer, on.tail(t.outer, z), z), 8.0
    else:
        # the filler goes between it and the last door
        y = min(p[1] - 0.03, max(p[1] - t.wrap, out.door_end + 0.085 + 2 * FILLER))
        q, angle = (on.side(y, z), y, z), 42.0
    face = Face(on.skin, tuple((a + b) / 2 for a, b in zip(p, q)), tails.turned(angle))
    half = dot(sub(q, p), face.ua) / 2
    points = lamps.outline(face, t.shape, half, (t.high - t.low) / 2)
    seam = None
    if line.name == "rear" or v.taillights == "vertical":
        slope, near, far = seam = _seam(face, line, t.low, t.high)
        if far + 0.014 - abs(slope) * (t.high - t.low) / 2 > half - 0.05 or t.outer:
            seam = None                 # the lamp is all on the lid
        elif t.beside:
            points, seam = clip(points, -1.0, slope, -far - 0.014), None
    out.lamp(tails.tail_lamp(face, points, v.taillight_cells, v.taillight_surround, seam, t.share),
             "taillight", "main", t.shape)


def _tails(v, k, lay: Layout, line: lines.Line, w: float, ledge: float, top: float,
           lamp: Stream) -> list[_Tail]:
    """Where the corner lamps go, over the bumper and under the boot's edge; `w` is the
    tail's half width."""
    low, high = ledge + MARGIN, top - 0.02
    room = high - low
    least = SPARE * k.r + 0.03 if "spare_wheel" in v.options else 0.0
    if v.taillights == "vertical":
        inner = _line_x(line, low, high)[1] + 0.014
        return [_Tail("vertical", inner, 0.1, low, high, beside=True)]
    share = {"rect": (0.6, 0.8), "wrap": (0.65, 0.9), "fin": (0.9, 1.0), "block": (0.9, 1.0),
             "split": (0.6, 0.85), "bar": (0.4, 0.55)}[v.taillights]
    tall = min(room, max(0.085, min(0.26, room * lamp.draw(share))))
    base = high - tall
    wrap = {"rect": (0.07, 0.11), "wrap": (0.16, 0.24), "fin": (0.14, 0.2), "block": (0.1, 0.15),
            "split": (0.1, 0.18), "bar": (0.1, 0.16)}[v.taillights]
    inner = w * lamp.draw({"rect": (0.48, 0.58), "wrap": (0.44, 0.56), "fin": (0.5, 0.6),
                              "block": (0.6, 0.68), "split": (0.42, 0.5), "bar": (0.6, 0.68)}[
                                  v.taillights])
    inner = max(inner, least)
    wrap = lamp.draw(wrap)
    near, far = _line_x(line, base, high)
    beside = False
    if v.taillights == "split":         # its inner part sits on the boot lid
        inner = max(least, min(inner, near - 0.12))
        whole = w + 0.5 * wrap - inner
        cut = (far - inner) / whole
        return [_Tail("rect", far + 0.012, wrap, base, high, (cut, 1.0), beside=True),
                _Tail("rect", inner, 0.0, base, high, (0.0, cut), outer=near - 0.012)]
    if inner > near - (0.15 if v.taillight_cells in ("rounds", "hoop") else 0.08):
        # no room for a piece on the lid: all beside it
        inner, beside = max(least, far + 0.012), True
    return [_Tail(v.taillights if v.taillights != "bar" else "rect", inner, wrap, base, high,
                  beside=beside)]


def _round_tails(out: Dressing, v, k, on: Surface, line: lines.Line, w: float, ledge: float,
                 top: float) -> None:
    """Two round lamps a side, one on each side of the lid's line where there is room."""
    r = min(0.085, (top - ledge) / 2 - MARGIN)
    z = top - 0.02 - r
    near, far = _line_x(line, z - r, z + r)
    outer = w - 0.015 - r
    inner = outer - 2 * r - 0.03
    if near - r - 0.01 < outer < far + r + 0.01:
        outer = max(far + r + 0.012, w - r) if far + r + 0.012 < w + 0.02 else near - r - 0.012
        inner = outer - 2 * r - 0.03
    if near - r - 0.01 < inner < far + r + 0.01:
        inner = near - r - 0.012
    for x, eye in ((outer, "indicator"), (inner, "reverse")):
        face = Face(on.skin, (x, on.tail(x, z), z), tails.turned(14.0))
        out.lamp(tails.round_lamp(face, r, eye, v.taillight_surround), "taillight", "main", "round")


POST = 0.05             # width of the black post between a van's two rear panes, m


def _twin_doors(out: Dressing, k, lay: Layout, on: Surface, middle: Face, z_low: float) -> None:
    """The line between a van's two rear doors, down the middle of the tail, and the black
    post that carries it across the glass."""
    y0, y1 = lay.zones.rear_glass
    over = Face(on.skin, (0.0, (y0 + y1) / 2, k.height), (0.0, -1.0, -0.5))

    def on_view(y: float) -> float:
        return dot(sub((0.0, y, on.top(0.0, y)), over.centre), over.ub)

    def upright(path):      # in the car's middle plane, whatever facet the ray met
        return [((0.0, y, z), norm((0.0, b, c))) for (_, y, z), (_, b, c) in path]
    glass = [z for _, _, z in row_line(lay, ROWS - 1, glass_ends(lay, (y0, y1)))]
    foot = min(glass) - 0.02
    n = max(2, round((foot - z_low) / 0.08))
    out.lines.append(lines.level_line("doors_rear", upright(middle.path(
        [(0.0, foot + (z_low - foot) * i / n) for i in range(n + 1)]))))
    b0 = dot(sub((0.0, on.tail(0.0, foot - 0.01), foot - 0.01), over.centre), over.ub)
    b1 = on_view(y0 - 0.045)
    m = max(3, round(abs(b1 - b0) / 0.06))
    path = upright(over.path([(0.0, b0 + (b1 - b0) * i / m) for i in range(m + 1)]))
    out.add("door_post", [fittings.moulding(path, POST, 0.006, "trim")])


# ---------- the sides and the bonnet ---------------------------------------

def sides(out: Dressing, v, k, lay: Layout, on: Surface, doors: Sequence, spans: Sequence[Point2],
          vans: bool) -> None:
    """The lines of doors, bonnet, bumpers and fuel filler, and what the doors and the wings
    carry."""
    right = [d for d in doors if d.side == "right"]     # every side door has one there
    face = Face(on.skin, (0.0, 0.0, k.belt), (-1.0, 0.0, 0.0))
    ends = [max(y for y, z in d.outline if z < lay.belt.at(y)) for d in right]
    out.lines += lines.door_lines(face, [(d.name.split("_")[0], d.kind != "sliding", d.outline)
                                         for d in right], [lay.belt.at(b) for b in ends])
    out.lines.append(lines.bonnet_line(on.skin, lay, k.y_cowl - 0.05,
                                       k.bonnet - lay.front.drop - NOSE_LINE))
    for at_front, y in ((True, k.yf), (False, k.yr)):
        out.lines.append(lines.bumper_line(out.ends[at_front], at_front, y, 0.5 * k.ra))

    for d, end in zip(right, ends):
        hw, hh = fittings.HANDLE
        aside = max(0.0, abs(end - 0.17 - k.yr) - hw)       # over the arch, near it
        arch = k.r + math.sqrt(max(0.0, (k.ra + 0.03) ** 2 - aside ** 2)) + hh
        z = min(max(lay.creases.shoulder.at(end - 0.17) + 0.045, arch),
                lay.belt.at(end - 0.17) - hh - 0.02)
        # the door may end ahead of its widest place at this height
        edge = min(across(d.outline, 1, z + dz)[1] for dz in (-hh, hh))
        a, b = edge - hw - 0.05, z - k.belt
        cutter, meshes = fittings.handle(face, a, b, v.handles, v.handle_finish)
        both = d.kind != "sliding"
        cover = [face.at(a + da, b + db) for da, db in ((-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh))]
        out.cover("handle", cover if both else [(-x, y, z) for x, y, z in cover[::-1]],
                  face.d if both else (1.0, 0.0, 0.0), both)
        out.cut("handle", cutter if both else mirror_x(cutter), both)
        out.add("handle", meshes if both else [mirror_x(m) for m in meshes], both)
    # the sill between the wheels, under the doors
    z = (min(z for d in right for _, z in d.outline) + lay.floor.at(0.5 * (k.yf + k.yr))) / 2
    a, b = k.yf + k.ra + 0.035, k.yr - k.ra - 0.035
    path = face.path([(a + (b - a) * i / 16, z - k.belt) for i in range(17)])
    out.add("sill", [fittings.moulding(path, *fittings.SILL, v.sill)], both=True)
    _filler(out, v, k, lay, face, ends[-1])
    if v.bumper in ("strip", "strip_side"):
        _strips(out, v, k, lay, right, face)
    if v.repeater == "wing":
        a, b = k.yf + 0.55 * k.ra, k.r + k.ra + 0.035 - k.belt
        out.footprint("repeater", face, shifted(lamps.outline(face, "round", 0.026, 0.012), a, b),
                      both=True)
        out.add("repeater", [lamps.repeater(face, shifted(lamps.outline(face, "round", 0.026, 0.012),
                                                          a, b))], both=True)
        x, y, z = face.at(a, b)
        out.lights += [Light("indicator", "repeater", side, _round((sx * x, y, z)), (0.052, 0.024),
                             "oval") for side, sx in (("left", 1.0), ("right", -1.0))]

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
    """The fuel filler's flap, behind the last door: near the rear wheel, where there is room
    between its arch and the beltline."""
    wish = k.y_bed + 0.3 if k.pickup else k.yr + 0.2 * k.ra
    lamp = min(y for outline in _tail_prints(out) for _, y, _ in outline)
    first = door_end + 0.05 + FILLER
    last = min(k.y1 - lay.rear.radius - 0.1, lamp - 0.03) - FILLER

    def room(y: float) -> tuple[float, float]:
        """The lowest and the highest place of its middle at y."""
        aside = max(0.0, abs(y - k.yr) - FILLER)
        over = k.r + math.sqrt(max(0.0, (k.ra + 0.05) ** 2 - aside ** 2))
        return max(over, lay.z_bumper[1] + 0.05) + FILLER, lay.belt.at(y) - 0.03 - FILLER
    places = [first + (last - first) * i / 24 for i in range(25)] if last > first else [first]
    y = min(places, key=lambda y: (max(0.0, room(y)[0] - room(y)[1]), abs(y - wish)))
    low, high = room(y)
    z = max(low, high - 0.02)
    z = min(z, high) if low <= high else high
    line = lines.filler_line(face, y, z, FILLER)
    side = -1.0 if v.exhaust_side == "left" else 1.0
    if side < 0:
        line = lines.Line(line.name, [((-p[0], *p[1:]), (-n[0], *n[1:])) for p, n in line.path],
                          mirror_x(line.cutter))
    out.lines.append(line)
    x, _, _ = face.at(y - face.centre[1], z - face.centre[2])
    out.points["fuel_filler"] = _round((side * x, y, z))
    out.cover("fuel_filler", [p for p, _ in line.path], (-side, 0.0, 0.0))


STRIP_AT = 0.65         # height of the rub strips, between the two upper rows of a bumper


def _strips(out: Dressing, v, k, lay: Layout, doors: Sequence, face: Face) -> None:
    """The rub strip round each bumper and, with `strip_side`, along the doors."""
    height, thick = fittings.STRIP
    z = lay.z_bumper[0] + STRIP_AT * (lay.z_bumper[1] - lay.z_bumper[0])
    clear = _arch_half(k, z) + 0.05
    for at_front, y_arch in ((True, k.yf), (False, k.yr)):
        low, high = (out.ends[at_front][J_BUMPER_LO + d] for d in (0, 1))
        path = lines.level_path([lerp(p, q, STRIP_AT) for p, q in zip(low, high)], y_arch)
        path = [(p, n) for p, n in path if p[0] > 0.0 and abs(p[1] - y_arch) > clear
                and (p[1] < y_arch) == at_front and (at_front or p[1] > out.door_end + 0.02)]
        # it stops at the plate, and at a grille that goes down behind it
        gap = max([fittings.PLATE[0] + 0.03, *(
            max(x for x, _, _ in f.outline) + 0.012 for f in out.footprints
            if f.name == "grille" and at_front and min(p[2] for p in f.outline) < z + height)])
        path = [lines.cross_x(path, gap), *(q for q in path if q[0][0] > gap + 0.01)] \
            if path[0][0][0] < path[-1][0][0] else \
            [*(q for q in path if q[0][0] > gap + 0.01), lines.cross_x(path, gap)]
        out.strip(path, height, thick)
    if v.bumper != "strip_side":
        return
    for d in doors:
        low, high = zip(*(across(d.outline, 1, z + dz) for dz in (-height / 2, height / 2)))
        a, b = max(*low, k.yf + clear - 0.012) + 0.012, min(*high, k.yr - clear + 0.012) - 0.012
        n = max(2, round((b - a) / 0.1))
        path = face.path([(a + (b - a) * i / n, z - face.centre[2]) for i in range(n + 1)])
        out.strip(path, height, thick)


def _wipers(out: Dressing, k, lay: Layout, on: Surface) -> None:
    """Two wipers parked along the foot of the windscreen, both pointing the same way."""
    base, up = (station_line(lay, k.y_cowl + d) for d in (0.055, 0.1))
    cowl = station_line(lay, k.y_cowl - 0.035)
    face = Face(on.skin, (0.0, k.y_cowl, k.belt), (0.0, 0.0, -1.0))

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
