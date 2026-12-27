"""What hangs from a ceiling, z = 0: one lamp, a cluster on cords, a bar of several, a chandelier, a hoop of candles, a ball of spokes.
Pure Python."""
import math

from core.furniture.lines import curved
from core.furniture.members import TURNINGS
from core.furniture.parts import FIRST, LAST, Bar, Shape, rests, sunk
from core.mesh import Vec3
from core.streams import Streams

from ..light import Light, head, over
from ..structure import Sizes, Variants
from ..way import DOWN, Way, leaning, spun, wire

CORD = 0.0062           # m thick
LINK = (0.0076, 0.0165, 0.0036)     # of a chain: half its width, half its height, how thick its wire is


def hanging(v: Variants, s: Sizes, bulb: str, seeded: Streams, far: bool = False) -> tuple[list[Shape], list[Light]]:
    return MADE[v.base](v, s, bulb, seeded)


def _canopy(name: str, x: float, y: float, r: float, seeded: Streams) -> tuple[Shape, float]:
    """The cup on the ceiling that hides the wires, and how far down it goes."""
    deep = seeded("canopy").draw((0.020, 0.034))
    turns = [math.pi / 2 * k / 5 for k in range(6)]
    form = seeded("canopy form").pick(("flat", "dome", "cone"))
    if form == "flat":
        line = [(0.0, r), (deep - 0.004, r), (deep - 0.001, r - 0.003), (deep, r - 0.005)]
    elif form == "dome":
        line = [(0.0, r), (0.004, r), *((0.004 + (deep - 0.004) * math.sin(a), max(0.012, r * math.cos(a))) for a in turns[1:])]
    else:
        line = [(0.0, r), (0.005, r), (deep, 0.014)]
    line += [(deep + 0.002, 0.0095), (deep + 0.012, 0.0095), (deep + 0.014, 0.007)]
    return spun(name, "frame", DOWN._replace(at=(x, y, 0.0)), line, sides=32), deep + 0.014


def _hung(tag: str, how: str, x: float, y: float, top: float, long: float, on: str) -> tuple[list[Shape], str, float]:
    """A cord, a rod or a chain `long` metres down from `top` (metres under the ceiling): its parts, the last one's name, where it ends."""
    low = top + long
    if how == "chain":
        parts = _chain(tag, x, y, top, low, on)
        return parts, parts[-1].name, low
    name, thick, role = ("rod", 0.0115, "frame") if how == "rod" else ("cord", CORD, "cord")
    line = ((x, y, -top + 0.006), (x, y, -(top + low) / 2), (x, y, -low))
    return [wire(name + tag, line, thick, (sunk(on, FIRST),), role, sides=10 if how == "rod" else 8)], name + tag, low


def _chain(tag: str, x: float, y: float, top: float, low: float, on: str) -> list[Shape]:
    """Links that hang in each other, each a quarter turn from the last; the first in a hook, and the last holds a loop's stub."""
    a, h, t = LINK
    first, last = top - 0.003, low - 0.004                # the first is let into what it hangs from
    count = max(2, round((last - first - 2 * t) / (2 * h - t)))
    h = (last - first - t - (count - 1) * 0.0004 + (count - 1) * t) / (2 * count)
    pitch = 2 * h - t + 0.0004
    out: list[Shape] = []
    for k in range(count):
        middle, turn = first + t / 2 + h + k * pitch, k % 2
        ring = []
        for j in range(14):
            b = math.pi * (j if j < 7 else j - 7) / 6 + (0 if j < 7 else math.pi)
            u, w = a * math.cos(b), a * math.sin(b) + (h - a) * (1 if j < 7 else -1)
            ring.append((x + (0.0 if turn else u), y + (u if turn else 0.0), -middle + w))
        joins = (rests(out[-1].name, 0.0025),) if out else (rests(on, 0.012),)
        out.append(wire(f"link{tag} {k}", ring, t, joins, up=(1.0, 0.0, 0.0) if turn else (0.0, 1.0, 0.0), closed=True))
    end = spun(f"eye{tag}", "frame", DOWN._replace(at=(x, y, 0.0)), [(low - 0.010, 0.0045), (low - 0.007, 0.007), (low, 0.008)], (rests(out[-1].name, 0.012),), sides=14)
    return [*out, end]


def _single(v: Variants, s: Sizes, bulb: str, seeded: Streams) -> tuple[list[Shape], list[Light]]:
    canopy, top = _canopy("canopy", 0.0, 0.0, seeded("canopy size").draw((0.055, 0.068)), seeded)
    parts, on, z = _hung("", v.hangs, 0.0, 0.0, top, s.drop, "canopy")
    more, light = head("", s.shade, bulb, DOWN.on(z), on, v.holder, 0.006)
    return [canopy, *parts, *more], [light]


def _cluster(v: Variants, s: Sizes, bulb: str, seeded: Streams) -> tuple[list[Shape], list[Light]]:
    """Several on cords of their own from one wide canopy, no two level, and far enough apart to swing."""
    count, wide = v.lights, max(s.shade.wide, 0.10)
    ring = count if count < 7 else 6
    out = (wide + 0.012) / (2 * math.sin(math.pi / ring))
    thick = 0.026
    r = out + 0.035
    canopy = spun("canopy", "frame", DOWN, [(0.0, r), (thick - 0.004, r), (thick - 0.001, r - 0.003), (thick, r - 0.005)], sides=48)
    parts, lights, step = [canopy], [], over(s.shade, bulb, v.holder) * seeded("cluster step").draw((0.5, 0.95))
    for k in range(count):
        a = 2 * math.pi * k / ring + 0.4
        x, y = (out * math.cos(a), out * math.sin(a)) if k < ring else (0.0, 0.0)
        long = s.drop + step * (k * 2 % count if count % 2 else k) * 0.9
        cords, on, z = _hung(f" {k}", "cord", x, y, thick, long, "canopy")
        more, light = head(f" {k}", s.shade, bulb, DOWN._replace(at=(x, y, -z)), on, v.holder, CORD / 2)
        parts += [*cords, *more]
        lights.append(light)
    return parts, lights


def _bar(v: Variants, s: Sizes, bulb: str, seeded: Streams) -> tuple[list[Shape], list[Light]]:
    """A row under a beam of wood or metal, which hangs at two places from a long canopy."""
    size, count, wide = seeded("bar"), v.lights, max(s.shade.wide, 0.12)
    gap = wide + size.draw((0.05, 0.16))
    long = gap * (count - 1) + size.draw((0.08, 0.20))
    apart, thick = 0.30 * long, 0.028
    canopy = Bar("canopy", "frame", ((-apart - 0.05, 0.0, -thick / 2), (apart + 0.05, 0.0, -thick / 2)), 0.115, thick, (0.0, 0.0, 1.0), (), False, edge=0.003)
    wood = v.body == "wood"
    tall, deep, stub_long = size.draw((0.045, 0.075)), size.draw((0.045, 0.085)), size.draw((0.02, 0.10))
    tall, deep = (tall, deep) if wood else (0.020, 0.020)
    z = thick + s.drop
    parts: list[Shape] = [canopy]
    ends = []
    for tag, x in ((" left", -apart), (" right", apart)):
        hung, on, _ = _hung(tag, v.hangs, x, 0.0, thick, s.drop, "canopy")
        parts += hung
        ends.append(on)
    beam = Bar("beam", "body" if wood else "frame", ((-long / 2, 0.0, -z - tall / 2 + 0.0006), (0.0, 0.0, -z - tall / 2 + 0.0006), (long / 2, 0.0, -z - tall / 2 + 0.0006)), deep, tall,
               (0.0, 0.0, 1.0), tuple(rests(on) for on in ends), not wood and seeded("bar tube").chance(0.5), eased=(FIRST, LAST) if wood else (), edge=0.004, sides=16)
    parts.append(beam)
    lights = []
    for k in range(count):
        x = gap * (k - (count - 1) / 2)
        start = z + tall - 0.0012 - (0.004 if beam.round else 0.0)
        stub = spun(f"stub {k}", "frame", DOWN._replace(at=(x, 0.0, -start)), [(0.0, 0.0075), (0.006, 0.0075), (0.008, 0.006), (stub_long, 0.006), (stub_long + 0.010, 0.012)],
                    (rests("beam", 0.006),), sides=12)
        more, light = head(f" {k}", s.shade, bulb, DOWN._replace(at=(x, 0.0, -start - stub_long - 0.010)), stub.name, v.holder, 0.012)
        parts += [stub, *more]
        lights.append(light)
    return parts, lights


def _chandelier(v: Variants, s: Sizes, bulb: str, seeded: Streams) -> tuple[list[Shape], list[Light]]:
    """Arms that curve out and up from the foot of a turned column, each with a candle or a glass at its end."""
    size, n = seeded("chandelier"), v.lights
    canopy, top = _canopy("canopy", 0.0, 0.0, 0.066, seeded)
    hung, on, z = _hung("", v.hangs, 0.0, 0.0, top, s.drop, "canopy")
    wide = max(s.shade.wide, 0.066)
    out = max(size.draw((0.26, 0.38)), (wide + 0.022) / (2 * math.sin(math.pi / n)))
    tall, r = out * size.draw((0.95, 1.30)), size.draw((0.016, 0.023))
    role = "body" if v.body == "wood" else "frame"
    r *= 1.35 if role == "body" else 1.0
    shaft = [(z + 0.02 + (tall - 0.07) * t, 1.25 * r * q) for t, q in TURNINGS[seeded("chandelier column").pick(("baluster", "ringed"))]]
    hub = z + tall - 0.032
    line = [(z, 0.010), (z + 0.004, 0.75 * r), (z + 0.014, 0.75 * r), *shaft, (hub - 0.022, 0.8 * r), (hub - 0.016, 1.9 * r), (hub + 0.016, 1.9 * r), (hub + 0.022, 1.2 * r),
            (hub + 0.036, 0.7 * r), (hub + 0.044, 0.95 * r), (hub + 0.056, 0.8 * r), (hub + 0.064, 0.2 * r)]
    column = spun("column", role, DOWN, line, (rests(on, 0.003),), sides=24)
    parts, lights = [canopy, *hung, column], []
    dip, lift = size.draw((0.05, 0.11)), size.draw((0.02, 0.10))
    for k in range(n):
        a = 2 * math.pi * k / n + math.pi / 2
        dx, dy = math.cos(a), math.sin(a)
        start = 0.9 * r
        marks = {"scroll": ((0.0, 0.0), (0.16, -0.35 * dip), (0.46, -dip), (0.78, -0.72 * dip), (0.97, 0.10 * lift), (1.0, lift)),
                 "swan": ((0.0, 0.0), (0.16, 0.9 * dip), (0.38, 1.0 * dip), (0.62, -0.1 * dip), (0.86, -0.5 * dip), (0.985, 0.0), (1.0, lift)),
                 "straight": ((0.0, 0.0), (0.5, 0.0), (0.93, 0.0), (0.99, 0.12 * lift), (1.0, lift))}[v.form]
        path = curved([((start + (out - start) * t) * dx, (start + (out - start) * t) * dy, -hub + h) for t, h in marks], 5)
        arm = wire(f"arm {k}", path, 0.0105 if role == "frame" else 0.012, (sunk("column", FIRST),), sides=10, up=(-dy, dx, 0.0))
        way = Way(path[-1], (0.0, 0.0, 1.0), (dx, dy, 0.0))
        more, light = head(f" {k}", s.shade, bulb, way, arm.name, v.holder, 0.0055)
        parts += [arm, *more]
        lights.append(light)
    return parts, lights


def _hoop(v: Variants, s: Sizes, bulb: str, seeded: Streams) -> tuple[list[Shape], list[Light]]:
    """A ring that hangs by three rods from one point, with its lights round it."""
    size, n = seeded("hoop"), v.lights
    canopy, top = _canopy("canopy", 0.0, 0.0, 0.066, seeded)
    hung, on, z = _hung("", v.hangs, 0.0, 0.0, top, s.drop, "canopy")
    out = max(size.draw((0.27, 0.42)), (max(s.shade.wide, 0.066) + 0.03) / (2 * math.sin(math.pi / n)))
    wood = v.body == "wood"
    wide, tall = (size.draw((0.030, 0.042)), size.draw((0.040, 0.060))) if wood else (size.draw((0.018, 0.026)), size.draw((0.012, 0.040)))
    high = out * size.draw((0.65, 1.05))
    knob = spun("knob", "frame", DOWN, [(z, 0.009), (z + 0.006, 0.020), (z + 0.022, 0.024), (z + 0.036, 0.016), (z + 0.044, 0.004)], (rests(on, 0.003),), sides=20)
    sides = 6 * n if n % 3 else 8 * n
    level = -(z + high)
    ring = Bar("hoop", "body" if wood else "frame", tuple((out * math.cos(2 * math.pi * k / sides), out * math.sin(2 * math.pi * k / sides), level) for k in range(sides)), wide, tall,
               (0.0, 0.0, 1.0), (), False, closed=True, edge=0.003)
    parts, lights = [canopy, *hung, knob, ring], []
    for k in range(3):                      # between two lights
        a = 2 * math.pi * (k * sides // 3 + sides / n / 2) / sides
        dx, dy = math.cos(a), math.sin(a)
        r = out * math.cos(math.pi / sides) if (k * sides // 3 + sides / n / 2) % 1 else out
        parts.append(wire(f"stay {k}", ((0.008 * dx, 0.008 * dy, -z - 0.022), (r * dx, r * dy, level + 0.3 * tall)), 0.0062, (sunk("knob", FIRST), sunk("hoop", LAST)), sides=8,
                          up=(-dy, dx, 0.0)))
    for k in range(n):
        a = 2 * math.pi * k / n
        dx, dy = math.cos(a), math.sin(a)
        way = Way((out * dx, out * dy, level + tall / 2 - 0.0006), (0.0, 0.0, 1.0), (dx, dy, 0.0))
        more, light = head(f" {k}", s.shade, bulb, way, "hoop", v.holder, 0.010)
        parts += more
        lights.append(light)
    return parts, lights


def _spokes(v: Variants, s: Sizes, bulb: str, seeded: Streams) -> tuple[list[Shape], list[Light]]:
    """Arms every way from a ball, by turns up and down."""
    size, n = seeded("spokes"), v.lights
    canopy, top = _canopy("canopy", 0.0, 0.0, 0.066, seeded)
    hung, on, z = _hung("", "rod", 0.0, 0.0, top, s.drop, "canopy")
    r, long, slope = size.draw((0.036, 0.055)), size.draw((0.15, 0.30)), math.radians(size.draw((14.0, 34.0)))
    wide = max(s.shade.wide, 0.085)
    long = max(long, 0.75 * (wide + 0.02) / math.sin(math.pi / n) / math.cos(slope) - r)
    turns = [math.pi * k / 14 for k in range(15)]
    ball = spun("ball", "frame", DOWN, [(z + r - r * math.cos(a), max(0.13 * r, r * math.sin(a))) for a in turns], (rests(on, 0.003),), sides=28)
    parts, lights, middle = [canopy, *hung, ball], [], -(z + r)
    for k in range(n):
        a, e = 2 * math.pi * k / n + 0.2, slope if k % 2 else -slope
        d: Vec3 = (math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e))
        near, end = 0.7 * r, r + long
        arm = wire(f"arm {k}", tuple((d[0] * t, d[1] * t, middle + d[2] * t) for t in (near, end)), 0.0085, (sunk("ball", FIRST),), sides=10, up=(-math.sin(a), math.cos(a), 0.0))
        more, light = head(f" {k}", s.shade, bulb, leaning((d[0] * end, d[1] * end, middle + d[2] * end), d), arm.name, v.holder, 0.0045)
        parts += [arm, *more]
        lights.append(light)
    return parts, lights


MADE = {"single": _single, "cluster": _cluster, "bar": _bar, "chandelier": _chandelier, "hoop": _hoop, "spokes": _spokes}
