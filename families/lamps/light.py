"""The head of a lamp: a socket, its bulb, the shade and what holds that. Pure Python.

A head is made along a `Way` from where the lamp ends, whichever way that points: up on a table lamp, down from a ceiling,
aslant on a desk lamp's arm. A shade `opens` along the way (a bowl that lights the ceiling, a dome that hangs) or back along it (the
usual one of a table lamp, over its own stem).
"""
import math
from dataclasses import dataclass

from core.furniture.lines import curved
from core.furniture.parts import FIRST, LAST, Bar, Shape, rests, sunk
from core.mesh import Vec3, add, norm, scale, sub

from .shell import ROUND, Line, Shell, outline_of
from .way import Way, soft, spun, wire

MIDDLE = 0.55                       # how far up a bulb its light is told to be, of its length
SOCKET, HOLDER, SHORT = 0.017, 0.046, 0.024     # a socket's radius and how long a screw and a small one is, m
WIRE = 0.0032                       # what a shade's rings are of, m thick


@dataclass(frozen=True)
class Bulb:
    """A real one: how wide, how far it stands out of its socket, its line in shares of both, and what it gives."""

    width: float
    tall: float
    line: Line
    lumens: int
    kelvin: int


CANDLE_BASE = (0.0145, 0.085)       # a candle: how high its dish is and how long its sleeve, m
CLIP = 0.012                        # how far under the sleeve's end a small shade's ring grips it, m
PEAR: Line = ((0.0, 0.42), (0.18, 0.46), (0.38, 0.80), (0.56, 0.98), (0.68, 1.0), (0.82, 0.86), (0.93, 0.55), (1.0, 0.12))
BALL: Line = ((0.0, 0.32), (0.10, 0.34), (0.24, 0.72), (0.40, 0.95), (0.55, 1.0), (0.72, 0.88), (0.88, 0.58), (0.97, 0.28), (1.0, 0.08))
LONG: Line = ((0.0, 0.40), (0.14, 0.44), (0.40, 0.78), (0.66, 1.0), (0.80, 0.94), (0.92, 0.64), (1.0, 0.14))
FLAME: Line = ((0.0, 0.55), (0.12, 0.72), (0.32, 1.0), (0.50, 0.94), (0.72, 0.60), (0.90, 0.26), (1.0, 0.07))
BULBS: dict[str, Bulb] = {
    "pear": Bulb(0.060, 0.082, PEAR, 800, 2700),
    "globe": Bulb(0.095, 0.112, BALL, 800, 2700),
    "small globe": Bulb(0.080, 0.092, BALL, 500, 2700),
    "vintage": Bulb(0.064, 0.114, LONG, 800, 2200),
    "mini": Bulb(0.045, 0.054, BALL, 350, 2700),
    "candle": Bulb(0.032, 0.078, FLAME, 450, 2700),
}


# what a shade is screwed down by: (over the harp, radius)
FINIALS: dict[str, Line] = {
    "ball": ((0.012, 0.004), (0.016, 0.0085), (0.023, 0.0105), (0.030, 0.0085), (0.035, 0.003), (0.036, 0.001)),
    "acorn": ((0.012, 0.004), (0.014, 0.009), (0.017, 0.009), (0.024, 0.0055), (0.036, 0.001)),
    "button": ((0.024, 0.0045), (0.026, 0.010), (0.034, 0.010), (0.036, 0.007)),
}


@dataclass(frozen=True)
class Shade:
    """A shade's form, what it is of and its size; the same for every light of a lamp."""

    form: str
    cover: str              # what it is of: linen | milk | clear | tinted | metal | none
    outline: str
    wide: float             # over its wide opening, m
    top: float              # over its narrow one
    tall: float
    cut: str = "plain"      # which of the lines of its form it has
    pleats: bool = False
    finial: str = "ball"


NONE = Shade("bare", "none", "round", 0.0, 0.0, 0.0)
CAPS = {"plain": 0.050, "deep": 0.036, "shallow": 0.064, "tulip": 0.044, "flared": 0.056}      # how long a metal cap is, m
GLASS = ("milk", "clear", "tinted")
WALL = {"linen": 0.0016, "metal": 0.0012, "milk": 0.003, "clear": 0.003, "tinted": 0.003}


@dataclass(frozen=True)
class Light:
    at: Vec3
    shines: str             # around | down | up | both, along `axis` where it is not around
    axis: Vec3
    bulb: str
    beam: float | None      # the whole angle of its cone, degrees, where the shade cuts one


Head = tuple[list[Shape], list[Light]]


def shade_line(s: Shade, neck: float) -> list[tuple[float, float]]:
    """A shade's outer line from its narrow end to its wide one; `neck` is the radius it is held by, where it has one."""
    r, t = s.wide / 2, s.tall
    if s.form in ("drum", "empire", "pleated"):
        return [(0.0, s.top / 2), (t, r)]
    if s.form == "cone":
        lip = min(0.012, 0.1 * t)
        if neck <= 0.0:
            return [(0.0, s.top / 2), (t, r)]
        return [(0.0, neck), (0.014, neck), (0.020, neck + 0.006), (t - lip, r - 0.001), (t, r)]
    if s.form == "bell":
        if neck <= 0.0:
            return soft(((0.0, s.top / 2), (0.30 * t, 0.62 * s.top / 2 + 0.38 * r * 0.72), (0.62 * t, 0.30 * s.top / 2 + 0.70 * r * 0.86), (0.90 * t, 0.96 * r), (t, r)), 3)
        waist = {"plain": ((0.22, 0.52), (0.50, 0.72), (0.78, 0.82), (1.0, 1.0)), "tulip": ((0.20, 0.66), (0.45, 0.88), (0.72, 0.84), (1.0, 1.0)),
                 "flared": ((0.24, 0.40), (0.52, 0.50), (0.80, 0.72), (1.0, 1.0))}[s.cut]
        return [(0.0, neck), *soft(((0.012, neck), *((0.012 + a * (t - 0.012), max(neck, b * r)) for a, b in waist)), 3)]
    if s.form in ("dome", "bowl", "trough"):
        closed = neck <= 0.0
        power = {"plain": 2.0, "deep": 2.7, "shallow": 1.6}[s.cut]
        low = 0.0 if closed else math.asin(min(0.9, (neck / r) ** (power / 2)))
        turns = [low + (math.pi / 2 - low) * k / 9 for k in range(10)]
        lift = math.cos(low) ** (2 / power)
        body = [(t * (1 - max(0.0, math.cos(a)) ** (2 / power) / lift), r * math.sin(a) ** (2 / power)) for a in turns]
        if closed:
            return body
        return [(0.0, neck), *((0.014 + h * (t - 0.014) / t, max(q, neck)) for h, q in body)]
    if s.form == "globe":
        if s.cut == "schoolhouse":
            marks = ((0.10, 0.62), (0.16, 0.66), (0.24, 0.80), (0.40, 0.98), (0.52, 1.0), (0.68, 0.90), (0.84, 0.62), (0.95, 0.30))
        elif s.cut == "drop":
            marks = ((0.12, 0.30), (0.30, 0.58), (0.50, 0.86), (0.66, 1.0), (0.80, 0.92), (0.92, 0.60), (0.98, 0.28))
        elif s.cut == "jar":
            marks = ((0.09, 0.80), (0.14, 0.96), (0.20, 1.0), (0.80, 1.0), (0.92, 0.94), (0.985, 0.72))
        else:
            start = math.asin(min(0.9, neck / r))
            turns = [start + (math.pi - start) * k / 13 for k in range(1, 13)]
            base = math.cos(start)
            marks = tuple(((base - math.cos(a)) / (base + 1) * 0.985 + 0.015, math.sin(a)) for a in turns)
        return [(0.0, neck), (0.012, neck), *((max(0.014, a * t), max(b * r, neck if a < 0.3 else 0.0)) for a, b in marks), (t, 0.0)]
    if s.form == "tube":
        return [(0.0, r), (t, r)]
    raise ValueError(f"no line for a {s.form}")


def make_shell(name: str, s: Shade, way: Way, neck: float, back: bool, joins: tuple = ()) -> Shell:
    """The shade with its narrow end at `way`, opening along it or `back`."""
    axis = scale(way.along, -1.0) if back else way.along
    unit = outline_of("round", 96) if s.pleats else outline_of("oval" if s.form == "trough" else s.outline)
    return Shell(name, "shade", way.at, axis, way.side, tuple(shade_line(s, neck)), WALL[s.cover], joins, unit,
                 pleat=0.0035 if s.pleats else 0.0, lined=s.cover == "metal")


def bulb_bar(name: str, kind: str, way: Way, on: str) -> Bar:
    b = BULBS[kind]
    line = soft([(h * b.tall, q * b.width / 2) for h, q in b.line], 2)
    line = [(line[0][0] - 0.004, line[0][1]), *line]
    return spun(name, "bulb", way, line, (rests(on, 0.016),), sides=16)


def socket(name: str, way: Way, on: str, limit: float = 0.002) -> Bar:
    r = SOCKET
    return spun(name, "frame", way, [(0.0, r - 0.003), (0.003, r), (0.026, r), (0.027, r + 0.0015), (0.031, r + 0.0015), (0.032, r), (HOLDER, r)],
                (rests(on, limit),), sides=16)


def head(tag: str, s: Shade, bulb: str, way: Way, on: str, holder: str) -> Head:
    """The head at the end of the part `on`. `tag` tells one of several."""
    if holder == "candle":
        return _candle(tag, s, bulb, way, on)
    if s.form == "bare":
        parts = [socket("socket" + tag, way, on), bulb_bar("bulb" + tag, bulb, way.on(HOLDER), "socket" + tag)]
        return parts, [_light(way, HOLDER, bulb, "around", None)]
    if s.form == "cage":
        return _cage(tag, s, bulb, way, on)
    if holder == "gallery":
        return _gallery(tag, s, bulb, way, on)
    if holder == "cap":
        return _cap(tag, s, bulb, way, on)
    if holder == "tube":
        return _tube(tag, s, bulb, way, on)
    if holder == "harp":
        return _harp(tag, s, bulb, way, on)
    return _carried(tag, s, bulb, way, on, holder == "carrier back")


def over(s: Shade, bulb: str, holder: str) -> float:
    """How far a head goes past the end of what holds it, along its way."""
    if s.form == "bare":
        return HOLDER + BULBS[bulb].tall
    if holder == "harp":
        return s.tall - 0.022 - min(0.016, 0.10 * s.tall) + 0.0374
    if holder == "carrier back":
        return max(s.tall - min(0.030, 0.2 * s.tall), HOLDER + BULBS[bulb].tall)
    if holder == "carrier":
        return s.tall + 0.002 + min(0.02, 0.06 * s.tall)
    return s.tall + (0.005 if holder == "gallery" else CAPS[s.cut] + 0.0016 if holder == "cap" else 0.0)


def cone(r: float, far: float) -> float:
    """The whole angle of the light that leaves an opening of radius `r`, `far` from the middle of the bulb, in degrees."""
    return round(2 * math.degrees(math.atan2(r, max(0.004, far))), 0)


def _light(way: Way, h: float, bulb: str, shines: str, shell: Shell | None, opens: int = 1) -> Light:
    """`opens` is 1 where the wide end is along the way, -1 where it is back."""
    middle, beam = h + MIDDLE * BULBS[bulb].tall, None
    axis = scale(way.along, opens)
    if shell and shines != "around":
        d = sum((a - b) * c for a, b, c in zip(way.point(middle), shell.origin, shell.axis))
        beam = cone(shell.line[-1][1], shell.line[-1][0] - d)
    if shines == "along":       # which of up and down that is
        shines = "up" if axis[2] > 0.3 else "down"
    return Light(way.point(middle), shines, tuple(c + 0.0 for c in axis), bulb, beam)


def _spokes(tag: str, shell: Shell, h: float, hub: str, way: Way, start: float, r: float) -> list[Shape]:
    """A ring in the shade at its height `h`, and three spokes to it from the part `hub`, whose radius is `r` at `start` along the way."""
    ring, count = shell.hoop("ring carrier" + tag, h, WIRE), len(shell.outline)
    out: list[Shape] = [ring]
    for k in range(3):
        end = ring.path[(k * count // 3) // 2 * 2 if shell.pleat else k * count // 3]
        near = add(way.point(start), scale(norm(sub(end, way.point(start))), r - 0.003))
        out.append(wire(f"spoke {k}" + tag, [near, end], 0.0026, (sunk(hub, FIRST), sunk(ring.name, LAST)), up=way.along))
    return out


def _harp(tag: str, s: Shade, bulb: str, way: Way, on: str) -> Head:
    """The shade hangs from a finial, on a loop of wire that stands round the bulb."""
    low = 0.022                                         # how far the shade's edge hides the socket's foot
    drop = min(0.016, 0.10 * s.tall)
    top = s.tall - low                                  # of the shade
    hh = top - drop                                     # of the harp
    wide = max(0.042, min(0.052, 0.5 * s.top / 2 + 0.012))
    v = way.across
    saddle = Bar("saddle" + tag, "frame", (way.point(0.012, 0.0, -0.027), way.point(0.012, 0.0, 0.027)), 0.011, 0.0032, way.along,
                 (rests("socket" + tag, 0.03),), False, edge=0.001)
    shape = ((0.0125, 0.0225), (0.03, 0.030), (0.32 * hh, wide), (0.62 * hh, wide * 1.02), (0.86 * hh, 0.62 * wide), (0.97 * hh, 0.022))
    side = [way.point(h, 0.0, q) for h, q in shape]
    other = [way.point(h, 0.0, -q) for h, q in shape[::-1]]
    line = curved([*side, way.point(hh, 0.0, 0.0), *other], 3)
    harp = wire("harp" + tag, line, 0.0032, (sunk(saddle.name, FIRST), sunk(saddle.name, LAST)), up=way.side)
    shell = make_shell("shade" + tag, s, way.on(top), 0.0, True)
    knob = FINIALS[s.finial]
    finial = spun("finial" + tag, "frame", way.on(hh + 0.0014), [(0.0, 0.012), (0.004, 0.012), (0.0045, 0.004), *knob],
                  (rests(harp.name, 0.003),), sides=14, solid=True)
    spokes = _spokes(tag, shell, drop - 0.0034, finial.name, way, hh + 0.0034, 0.010)
    parts = [socket("socket" + tag, way, on), saddle, bulb_bar("bulb" + tag, bulb, way.on(HOLDER), "socket" + tag), harp, finial, shell,
             *spokes, *_rims(tag, shell, drop > 0.010)]
    return parts, [_light(way, HOLDER, bulb, "both", shell, -1)]


def _rims(tag: str, shell: Shell, both: bool) -> list[Shape]:
    """The wires that keep a cloth shade's edges in shape."""
    tall = shell.line[-1][0]
    ends = (("ring low", tall - 0.0025), ("ring top", 0.0025)) if both else (("ring low", tall - 0.0025),)
    return [shell.hoop(name + tag, h, WIRE) for name, h in ends]


def _carried(tag: str, s: Shade, bulb: str, way: Way, on: str, back: bool) -> Head:
    """The shade on a ring, which three spokes tie to a collar round the socket."""
    if back:                    # over its own stem: the socket's foot is hidden in it
        low = min(0.030, 0.2 * s.tall)
        start = 0.036
        shell = make_shell("shade" + tag, s, way.on(s.tall - low), 0.0, True)
        h = s.tall - low - start
    else:                       # it hangs, the socket near its narrow end
        start = 0.012 + min(0.02, 0.06 * s.tall)
        shell = make_shell("shade" + tag, s, way.on(start - 0.010), 0.0, False)
        h = 0.010
    parts: list[Shape] = [socket("socket" + tag, way, on), bulb_bar("bulb" + tag, bulb, way.on(HOLDER), "socket" + tag)]
    collar = spun("collar" + tag, "frame", way, [(start - 0.0025, 0.0235), (start + 0.0025, 0.0235)], (rests("socket" + tag, 0.03),), sides=16)
    parts += [collar, shell, *_spokes(tag, shell, h, collar.name, way, start, 0.0235)]
    if s.cover == "linen":
        parts += _rims(tag, shell, abs(h - 0.0025) > 0.008)
    closed = shell.line[0][1] <= 0
    return parts, [_light(way, HOLDER, bulb, "along" if closed or s.cover == "metal" and s.top < 0.5 * s.wide else "both", shell, -1 if back else 1)]


def _gallery(tag: str, s: Shade, bulb: str, way: Way, on: str) -> Head:
    """A glass on a metal cup that is turned round its neck."""
    neck, thick = neck_of(s), 0.005
    cup = spun("cup" + tag, "frame", way, [(0.0, max(0.012, 0.5 * neck)), (0.6 * thick, neck + 0.0045), (thick, neck + 0.0045)],
               (rests(on, 0.004),), sides=24)
    collar = Shell("collar" + tag, "frame", way.point(thick), way.along, way.side, ((0.0, neck + 0.0040), (0.0075, neck + 0.0040), (0.0090, neck + 0.0052)),
                   0.0012, (rests(cup.name),), outline_of("round", 24))
    shell = make_shell("shade" + tag, s, way.on(thick), neck, False, (rests(cup.name),))
    parts: list[Shape] = [cup, collar, shell]
    seen = s.cover == "clear" or shell.line[-1][1] > 0
    short = SHORT if bulb == "mini" else HOLDER
    if seen:                    # nobody sees what is in a closed glass but a clear one
        inner = spun("socket" + tag, "frame", way.on(thick), [(0.0, SOCKET), (short, SOCKET)], (rests(cup.name),), sides=16)
        parts += [inner, bulb_bar("bulb" + tag, bulb, way.on(thick + short), inner.name)]
    return parts, [_light(way, thick + short, bulb, "around", shell)]


def neck_of(s: Shade) -> float:
    """The radius of a glass's neck: one of the three or so that there are."""
    return 0.029 if s.wide < 0.17 else 0.041 if s.wide < 0.24 else 0.051


def _cap(tag: str, s: Shade, bulb: str, way: Way, on: str) -> Head:
    """A shade fixed by its neck round a metal cap, with the socket in it."""
    r = 0.024 if s.wide < 0.22 else 0.029
    long = CAPS[s.cut]
    cap = spun("cap" + tag, "frame", way, [(0.0, 0.62 * r), (0.004, 0.80 * r), (0.010, r + 0.003), (long, r + 0.003), (long + 0.002, r), (long + 0.016, r)],
               (rests(on, 0.004),), sides=20)
    shell = make_shell("shade" + tag, s, way.on(long + 0.0016), r + WALL[s.cover] - 0.0003, False, (rests(cap.name),))
    inner = spun("socket" + tag, "frame", way.on(long + 0.015), [(0.0, SOCKET), (0.022, SOCKET)], (rests(cap.name),), sides=16)
    start = long + 0.037
    parts = [cap, shell, inner, bulb_bar("bulb" + tag, bulb, way.on(start), inner.name)]
    return parts, [_light(way, start, bulb, "along", shell)]


def _tube(tag: str, s: Shade, bulb: str, way: Way, on: str) -> Head:
    """A metal cylinder open at both ends, held at its side by `on`, with a bulb for each: they light the wall above and below."""
    up = Way(way.point(s.wide / 2 - 0.0004), (0.0, 0.0, 1.0), way.side)
    shell = make_shell("shade" + tag, s, up.on(-s.tall / 2), 0.0, False, (rests(on, 0.004),))
    plate = spun("disc" + tag, "frame", up, [(-0.004, s.wide / 2 - 0.0010), (0.004, s.wide / 2 - 0.0010)], (rests(shell.name, 0.003),), sides=ROUND)
    parts: list[Shape] = [shell, plate]
    lights = []
    for name, turn in (("up", up), ("down", up._replace(along=(0.0, 0.0, -1.0)))):
        parts.append(socket(f"socket {name}{tag}", turn.on(0.004), plate.name))
        parts.append(bulb_bar(f"bulb {name}{tag}", bulb, turn.on(0.004 + HOLDER), f"socket {name}{tag}"))
        out = 0.004 + HOLDER + MIDDLE * BULBS[bulb].tall
        lights.append(Light(turn.point(out), name, turn.along, bulb, cone(s.wide / 2, s.tall / 2 - out)))
    return parts, lights


def _cage(tag: str, s: Shade, bulb: str, way: Way, on: str) -> Head:
    """Wires round a bare bulb, from a cap to a ring at the far end."""
    thick, r, t = 0.0032, s.wide / 2, s.tall
    cap = spun("cap" + tag, "frame", way, [(0.0, 0.012), (0.004, 0.019), (0.012, 0.027), (0.030, 0.027), (0.032, 0.022)], (rests(on),), sides=20)
    inner = spun("socket" + tag, "frame", way.on(0.0315), [(0.0, SOCKET), (0.026, SOCKET)], (rests(cap.name),), sides=16)
    marks = {"plain": ((0.0, 0.026), (0.22, 0.62 * r), (0.55, r), (0.85, 0.86 * r), (1.0, 0.45 * r)),
             "lantern": ((0.0, 0.026), (0.16, 0.55 * r), (0.30, 0.70 * r), (0.75, 0.94 * r), (1.0, r)),
             "diamond": ((0.0, 0.026), (0.60, r), (1.0, 0.30 * r))}[s.cut]
    base, count = 0.020, 6 if s.cut != "diamond" else 5
    line = [(base + a * (t - base), b) for a, b in marks]
    if s.cut != "diamond":
        line = [line[0], *soft(line[0:], 4)[1:]]
    parts: list[Shape] = [cap, inner, bulb_bar("bulb" + tag, bulb, way.on(0.0315 + 0.026), inner.name)]
    # the wires start a little in from the cap's side, and lie on the outside of the rings
    rings = [("ring end", line[-1]), ("ring wide", max(line, key=lambda p: p[1]))]
    rings = rings[:1] if rings[0][1] == rings[1][1] else rings
    if s.cut == "lantern":
        rings.append(("ring upper", line[len(line) // 3]))
    turns = [2 * math.pi * k / (8 * count) for k in range(8 * count)]
    for name, (h, q) in rings:
        path = [way.point(h, (q - thick + 0.0003) * math.cos(a), (q - thick + 0.0003) * math.sin(a)) for a in turns]
        parts.append(wire(name + tag, path, thick, (), "shade", up=way.along, closed=True))
    for k in range(count):
        a = 2 * math.pi * k / count
        path = [way.point(h, q * math.cos(a), q * math.sin(a)) for h, q in line]
        path.append(add(path[-1], scale(norm(sub(path[-1], path[-2])), thick)))
        square = tuple(-math.sin(a) * u + math.cos(a) * v for u, v in zip(way.side, way.across))
        parts.append(wire(f"wire {k}{tag}", path, thick, (rests(cap.name, 0.004), *(rests(name + tag, 0.0032) for name, _ in rings)), "shade", up=square))
    return parts, [_light(way, 0.0575, bulb, "around", None)]


def _candle(tag: str, s: Shade, bulb: str, way: Way, on: str) -> Head:
    """A dish, a sleeve like a candle and a bulb like its flame, bare or under a small shade or in a glass."""
    dish = spun("dish" + tag, "frame", way, [(0.0, 0.008), (0.004, 0.013), (0.009, 0.026), (0.013, 0.031), (0.0145, 0.031)], (rests(on, 0.012),), sides=20)
    foot, long = CANDLE_BASE
    sleeve = spun("sleeve" + tag, "sleeve", way.on(foot), [(0.0, 0.0115), (long, 0.0115)], (rests(dish.name),), sides=14)
    lamp = bulb_bar("bulb" + tag, bulb, way.on(foot + long), sleeve.name)
    parts: list[Shape] = [dish, sleeve, lamp]
    if s.form == "bare":
        return parts, [_light(way, foot + long, bulb, "around", None)]
    start = foot + long - CLIP
    collar = spun("collar" + tag, "frame", way, [(start - 0.0025, 0.0165), (start + 0.0025, 0.0165)], (rests(sleeve.name, 0.03),), sides=14)
    low = min(0.30 * s.tall, s.tall - CLIP - BULBS[bulb].tall - 0.004)      # its top is over the flame's tip
    shell = make_shell("shade" + tag, s, way.on(start + s.tall - low), 0.0, True)
    parts += [collar, shell, *_spokes(tag, shell, s.tall - low, collar.name, way, start, 0.0165), *_rims(tag, shell, True)]
    return parts, [_light(way, foot + long, bulb, "both", shell, -1)]
