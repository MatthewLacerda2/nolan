"""What is fixed to a wall, y = 0, and stands out from it to the front, -Y: an arm, a swing arm of two parts, a candle sconce, a tube that
lights up and down, a glass or a cage on its plate. Pure Python. Its origin is the middle of its plate."""
import math

from core.furniture.lines import curved, oval, rounded
from core.furniture.parts import FIRST, Shape, Slab, rests, sunk
from core.mesh import Vec3
from core.streams import Streams

from ..light import Light, head, over
from ..structure import Sizes, Variants
from ..way import Way, leaning, spun, wire

PLATE = 0.018           # how thick a plate is, m
OUT = Way((0.0, 0.0, 0.0), (0.0, -1.0, 0.0))


def wall(v: Variants, s: Sizes, bulb: str, seeded: Streams, far: bool = False) -> tuple[list[Shape], list[Light]]:
    return MADE[v.base](v, s, bulb, seeded)


def _plate(v: Variants, seeded: Streams, wide: float = 0.0) -> Shape:
    """The plate that hides the box in the wall, `wide` at least."""
    size = seeded("plate")
    w, h = max(size.draw((0.105, 0.135)), wide), size.draw((0.20, 0.30))
    outline = {"round": oval(w, w, 2.0, count=40), "oval": oval(w, 0.85 * h, 2.0, count=40), "tall": rounded(((-w / 2.2, -h / 2), (w / 2.2, -h / 2), (w / 2.2, h / 2), (-w / 2.2, h / 2)), (0.008,) * 4),
               "square": rounded(((-w / 2, -w / 2), (w / 2, -w / 2), (w / 2, w / 2), (-w / 2, w / 2)), (0.006,) * 4)}[v.foot]
    return Slab("plate", "frame", (0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), outline, PLATE, (), 0.005)


def _boss(name: str, x: float, z: float, r: float = 0.016, long: float = 0.020) -> Shape:
    return spun(name, "frame", OUT._replace(at=(x, -PLATE + 0.0006, z)), [(0.0, r), (0.3 * long, r), (0.6 * long, 0.72 * r), (long, 0.60 * r)], (rests("plate"),), sides=18)


def _upward(v: Variants) -> bool:
    """Whether the head stands on the end of its arm: a cloth shade and a bare bulb do, what opens like a dome hangs."""
    return v.holder in ("carrier back", "candle", "none") or v.shade == "globe" and v.cut != "drop"


def _arm(v: Variants, s: Sizes, bulb: str, seeded: Streams) -> tuple[list[Shape], list[Light]]:
    size, wide = seeded("arm"), max(s.shade.wide, 0.10)
    clear, bow = 0.03 + size.draw((0.03, 0.10)), size.draw((0.05, 0.12))
    out = -(PLATE + wide / 2 + clear)
    up = _upward(v)
    at = 0.5 * wide + size.draw((0.010, 0.035)) if v.lights == 2 else 0.0
    parts: list[Shape] = [_plate(v, seeded, 1.0 * at + 0.05 if v.lights == 2 and v.foot != "tall" else 0.0)]
    lights = []
    way = 1.0 if up else -1.0
    marks = {"elbow": ((0.0, 0.0), (0.45, 0.0), (0.88, 0.0), (1.0, 0.16 * way), (1.0, 0.45 * way)),
             "swan": ((0.0, 0.0), (0.22, -0.32 * way), (0.60, -0.50 * way), (0.93, -0.20 * way), (1.0, 0.25 * way)) if up else
                     ((0.0, 0.0), (0.16, 0.62), (0.48, 1.12), (0.86, 0.70), (0.99, 0.05), (1.0, -0.20)),
             "straight": ((0.0, 0.0), (0.5, 0.15), (1.0, 0.30))}[v.form]
    for k, x in enumerate((-at, at) if v.lights == 2 else (0.0,)):
        near = 0.35 * x if v.lights == 2 else 0.0
        tag = f" {k}" if v.lights == 2 else ""
        parts.append(_boss("boss" + tag, near, 0.0, 0.012 if v.lights == 2 else 0.016))
        start = -PLATE - 0.008
        path = curved([(near + (x - near) * min(1.0, 1.1 * t), start + (out - start) * t, bow * h) for t, h in marks], 5)
        if v.holder == "carrier back" and v.form != "straight":        # its shade comes down round the end of the arm
            path = (*path, (*path[-1][:2], path[-1][2] + 0.045))
        arm = wire("arm" + tag, path, 0.0105, (sunk("boss" + tag, FIRST),), sides=10)
        parts.append(arm)
        end: Vec3 = path[-1]
        if v.form == "straight":        # a knuckle turns the head down, or up
            knob = _knob("knob" + tag, end, "arm" + tag)
            parts.append(knob)
            long = 0.050 if v.holder == "carrier back" else 0.026      # a cloth shade comes down round it, clear of the arm
            stub = spun("stub" + tag, "frame", Way(end, (0.0, 0.0, way)), [(0.0, 0.007), (long, 0.0085)], (rests(knob.name, 0.03), rests("arm" + tag, 0.03)), sides=12)
            parts.append(stub)
            head_way, on = Way((end[0], end[1], end[2] + long * way), (0.0, 0.0, way)), stub.name
        else:
            head_way, on = Way(end, (0.0, 0.0, way)), arm.name
        more, light = head(tag, s.shade, bulb, head_way, on, v.holder)
        parts += more
        lights.append(light)
    return parts, lights


def _knob(name: str, at: Vec3, on: str, r: float = 0.0115) -> Shape:
    turns = [math.pi * k / 8 for k in range(9)]
    return spun(name, "frame", Way((at[0], at[1], at[2] - r), (0.0, 0.0, 1.0)), [(r - r * math.cos(a), max(0.12 * r, r * math.sin(a))) for a in turns], (rests(on, 0.03),), sides=14)


def _swing(v: Variants, s: Sizes, bulb: str, seeded: Streams) -> tuple[list[Shape], list[Light]]:
    """Two parts that fold on each other, half open."""
    size = seeded("swing")
    one, two, open_ = size.draw((0.15, 0.22)), size.draw((0.14, 0.21)), math.radians(size.draw((38.0, 62.0)))
    side = -1.0 if seeded("swing side").chance(0.5) else 1.0
    y0, r, half = -PLATE - 0.030, 0.0085, 0.021
    a = (0.0, y0, 0.0)
    b = (side * one * math.sin(open_), y0 - one * math.cos(open_), 0.0)
    c = (b[0] - side * two * math.sin(0.8 * open_), b[1] - two * math.cos(0.8 * open_), 0.0)
    need = max(s.shade.wide, 0.10) / 2 + 0.012 + PLATE
    if -c[1] < need:
        c = (c[0], -need, 0.0)
    up = _upward(v)
    parts: list[Shape] = [_plate(v, seeded), _boss("boss", 0.0, 0.0, 0.014, 0.024)]

    def post(name: str, p: Vec3, low: float, high: float, joins: tuple = ()) -> Shape:
        return spun(name, "frame", Way((p[0], p[1], low), (0.0, 0.0, 1.0)), [(0.0, 0.7 * r), (0.003, r), (high - low - 0.003, r), (high - low, 0.7 * r)], joins, sides=16)
    drop = 0.016            # the second part goes under the first
    parts += [post("pivot", a, -half, half, (rests("boss", 0.02),)), post("elbow", b, -half - drop, half)]
    long = 0.074 if v.holder == "carrier back" else 0.045        # a cloth shade comes down round it, over the elbow
    ends = (-drop - 0.012, -drop + long) if up else (-drop - long, -drop + 0.014)
    parts.append(post("end", c, *ends))
    for name, p, q, z, joints in (("arm one", a, b, 0.006, ("pivot", "elbow")), ("arm two", b, c, -drop, ("elbow", "end"))):
        parts.append(wire(name, ((p[0], p[1], z), (q[0], q[1], z)), 0.0100, (rests(joints[0], 0.02), rests(joints[1], 0.02)), sides=12, up=(0.0, 0.0, 1.0)))
    way = Way((c[0], c[1], ends[1] if up else ends[0]), (0.0, 0.0, 1.0 if up else -1.0))
    more, light = head("", s.shade, bulb, way, "end", v.holder)
    return [*parts, *more], [light]


def _sconce(v: Variants, s: Sizes, bulb: str, seeded: Streams) -> tuple[list[Shape], list[Light]]:
    """One or two candles on arms that curl out of a tall plate."""
    size, wide = seeded("sconce"), max(s.shade.wide, 0.066)
    dip, lift = size.draw((0.04, 0.08)), size.draw((0.0, 0.04))
    out, low = -(PLATE + 0.5 * wide + size.draw((0.03, 0.07))), -0.04
    at = 0.5 * wide + size.draw((0.012, 0.045)) if v.lights == 2 else 0.0
    parts, lights = [_plate(v, seeded)], []
    for k, x in enumerate((-at, at) if v.lights == 2 else (0.0,)):
        tag, near = (f" {k}", 0.26 * 0.07 * (1 if x > 0 else -1)) if v.lights == 2 else ("", 0.0)
        parts.append(_boss("boss" + tag, near, low, 0.0125))
        start = -PLATE - 0.008
        marks = {"scroll": ((0.0, 0.0), (0.18, -0.4 * dip), (0.50, -dip), (0.82, -0.75 * dip), (0.98, 0.2 * lift), (1.0, lift + 0.012)),
                 "swan": ((0.0, 0.0), (0.20, 0.7 * dip), (0.42, 0.5 * dip), (0.66, -0.4 * dip), (0.88, -0.6 * dip), (0.99, 0.0), (1.0, lift + 0.012))}[v.form]
        path = curved([(near + (x - near) * t, start + (out - start) * t, low + h) for t, h in marks], 5)
        arm = wire("arm" + tag, path, 0.0095, (sunk("boss" + tag, FIRST),), sides=10)
        more, light = head(tag, s.shade, bulb, Way(path[-1], (0.0, 0.0, 1.0)), arm.name, v.holder)
        parts += [arm, *more]
        lights.append(light)
    return parts, lights


def _spot(v: Variants, s: Sizes, bulb: str, seeded: Streams) -> tuple[list[Shape], list[Light]]:
    size = seeded("spot")
    boss = _boss("boss", 0.0, 0.0, 0.018, 0.016 + size.draw((0.004, 0.030)))
    end = boss.path[-1]
    more, light = head("", s.shade, bulb, OUT._replace(at=end), "boss", v.holder)
    return [_plate(v, seeded), boss, *more], [light]


def _on_plate(v: Variants, s: Sizes, bulb: str, seeded: Streams) -> tuple[list[Shape], list[Light]]:
    """A globe or a cage straight on its plate, or a bowl that lights the ceiling, on a stub just clear of the wall."""
    size = seeded("on plate")
    more_out = size.draw((0.006, 0.03))
    if v.shade == "bowl":
        out = -(PLATE + s.shade.wide / 2 + 0.004)
        low = -0.55 * over(s.shade, bulb, v.holder)
        arm = wire("arm", curved(((0.0, -PLATE - 0.008, 0.0), (0.0, 0.35 * out, 0.4 * low), (0.0, 0.62 * out, low - 0.012), (0.0, 0.93 * out, low - 0.006), (0.0, out, low + 0.02)), 5), 0.0125,
                   (sunk("boss", FIRST),), sides=12, up=(1.0, 0.0, 0.0))
        more, light = head("", s.shade, bulb, Way(arm.path[-1], (0.0, 0.0, 1.0)), "arm", v.holder)
        return [_plate(v, seeded), _boss("boss", 0.0, 0.0), arm, *more], [light]
    boss = _boss("boss", 0.0, 0.0, 0.024, 0.010 + more_out)
    slope = leaning(boss.path[-1], (0.0, -1.0, 0.0))
    more, light = head("", s.shade, bulb, slope, "boss", v.holder)
    return [_plate(v, seeded), boss, *more], [light]


MADE = {"arm": _arm, "swing": _swing, "sconce": _sconce, "spot": _spot, "plate": _on_plate}
