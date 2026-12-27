"""One column on a foot, or two of them under a long top: a plate, a cast foot that runs up into the column, a cross of
four arms, claws that sweep down from it, or a tulip, one line from the floor to the top."""
import math

from core.furniture.lines import curved, oval
from core.furniture.parts import FIRST, LAST, Bar, Shape, Slab, sunk
from core.mesh import add, scale
from core.streams import Streams

from ..kinds import METALS, PLATES, Sitter
from ..structure import SPARE, Sizes, Variants
from ..tops import cleat_places, needs_cleats, twin_at, under

Line = list[tuple[float, float]]        # (height, radius)


def pedestal(v: Variants, s: Sizes, seeded: Streams, sitter: Sitter) -> tuple[list[Shape], list[Shape]]:
    twin = v.base == "twin"
    foot = v.form if twin else v.base
    r = _reach(v, foot, s, seeded, sitter)
    if not twin:
        return _one(v, s, seeded, "", foot, 0.0, r)
    parts, on = [], []
    for x, side in ((-1, " left"), (1, " right")):
        some, held = _one(v, s, seeded, side, foot, x * twin_at(s), r)
        parts += some
        on += held
    if v.stretchers == "beam":
        z, metal = 0.42 * s.height, v.frame in METALS
        parts.append(Bar("beam", "frame", ((-twin_at(s), 0.0, z), (twin_at(s), 0.0, z)), 0.022 if metal else 0.026, 0.030 if metal else 0.07,
                         (0.0, 0.0, 1.0), (sunk("column left", FIRST), sunk("column right", LAST)), False))
    return parts, on


def _reach(v: Variants, foot: str, s: Sizes, seeded: Streams, sitter: Sitter) -> float:
    """How far a foot goes out: a share of the top's half, and short of the feet of the seats at its sides."""
    half, share = min(s.width, s.depth) / 2, seeded("foot reach").draw((0.66, 0.78))
    if v.base == "twin" and v.shape == "oval":      # its edge has turned in where they stand
        half *= 0.93
    if foot == "tulip" and v.shape == "oval":       # its two ends reach far past it
        share *= 1.12
    edge = half - sitter.under - SPARE
    if foot in PLATES:                  # it lies before the middle of the one seat, or beside that of two
        beside = edge - sitter.sides
        return min(share * half, beside if v.base == "twin" else min(edge - sitter.middle, math.hypot(beside, sitter.core)))
    if v.shape == "square":             # the corners of the top reach far past it
        share *= 1.06
    # arms and claws point between the seats, to the corners of a square
    return min(1.12 * share * half, (edge - sitter.sides - 0.028) / math.sqrt(0.5))


def _one(v: Variants, s: Sizes, seeded: Streams, side: str, foot: str, x: float, r: float) -> tuple[list[Shape], list[Shape]]:
    """A column at x, with its foot and its head."""
    size, metal, top, name = seeded("column", side), v.frame in METALS, under(v, s), f"column{side}"
    big = min(1.0, max(0.0, (min(s.width, s.depth) - 0.6) / 0.6))
    rc = size.draw((0.034, 0.040)) + 0.012 * big if metal else size.draw((0.047, 0.054)) + 0.016 * big
    made = {"disc": _disc, "cast": _cast, "tulip": _tulip, "cross": _cross, "claws": _claws}[foot]
    parts, line = made(v, s, seeded, side, x, r, rc, top)
    if foot == "tulip":
        column = _spun(name, line, x, (sunk(f"plate{side}", FIRST),))
        return [*parts, column], [column]
    joins = (sunk(f"plate{side}", FIRST),) if foot in ("disc", "cast") else ()
    column = _spun(name, [*line, *_shaft(line[-1][0], top, rc, metal, seeded("shaft", side).pick(("plain", "ringed")))], x, joins)
    arms = _head(v, s, side, x, top, rc, metal)
    return [*parts, column, *arms], [column, *arms]


def _spun(name: str, line: Line, x: float, joins: tuple) -> Bar:
    widest = max(r for _, r in line)
    return Bar(name, "frame", tuple((x, 0.0, z) for z, _ in line), 2 * widest, 2 * widest, (0.0, 1.0, 0.0), joins,
               sizes=tuple(r / widest for _, r in line), sides=36 if widest > 0.12 else 24)


def _shaft(z: float, top: float, r: float, metal: bool, form: str) -> Line:
    """A column from over its foot to the top: a pipe, with rings or without, or turned."""
    h = top - z

    def ring(at: float, out: float, half: float) -> Line:
        return [(z + at * h - 1.6 * half, r), (z + at * h - half, out * r), (z + at * h + half, out * r), (z + at * h + 1.6 * half, r)]
    if metal:
        rings = [*ring(0.10, 1.28, 0.006), *ring(0.86, 1.28, 0.006)] if form == "ringed" else []
        return [(z + 0.012, r), *rings, (top, r)]
    shares = (((0.05, 0.78), (0.09, 1.0), (0.13, 0.80), (0.24, 1.14), (0.36, 1.18), (0.55, 0.92), (0.74, 0.72), (0.77, 0.96), (0.81, 0.96),
               (0.84, 0.76), (0.90, 1.0), (1.0, 1.0)) if form == "ringed" else
              ((0.05, 0.86), (0.18, 0.92), (0.50, 1.02), (0.80, 0.90), (0.88, 0.94), (1.0, 1.0)))
    return [(z + a * h, b * r) for a, b in shares]


def _head(v: Variants, s: Sizes, side: str, x: float, top: float, rc: float, metal: bool) -> list[Shape]:
    """Four flat arms under the top, which it is screwed to; those along the table reach the cleats of loose boards."""
    wide, tall = (0.032, 0.014) if metal else (0.044, 0.034)
    half = min(s.width, s.depth) / 2
    long = 0.62 * half
    ahead = max(abs(c - x) for c in cleat_places(v, s) if (c > 0) == (x > 0) or not x) + 0.018 if needs_cleats(v) else long
    out: list[Shape] = []
    for k, (kx, ky) in enumerate(((1, 0), (0, 1), (-1, 0), (0, -1))):
        far = (max(ahead, 0.12) if v.base == "twin" or needs_cleats(v) else long) if kx else long
        near = 0.5 * wide + 0.006
        ends = tuple((x + kx * d, ky * d, top - tall / 2) for d in (near, 0.3 * far, far))
        out.append(Bar(f"arm{side} {k}", "frame", ends, wide, tall, (0.0, 0.0, 1.0), (sunk(f"column{side}", FIRST),), False,
                       eased=(LAST,), edge=0.0025, solid=metal))
    return out


def _plate(side: str, x: float, r: float, thick: float) -> Shape:
    return Slab(f"plate{side}", "frame", (x, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), oval(2 * r, 2 * r, 2.0), thick, (), 0.4 * thick,
                solid=True)


def _disc(v: Variants, s: Sizes, seeded: Streams, side: str, x: float, r: float, rc: float, top: float) -> tuple[list[Shape], Line]:
    thick = seeded("plate").draw((0.009, 0.0125))
    return [_plate(side, x, r, thick)], [(0.5 * thick, 1.5 * rc), (thick + 0.008, 1.5 * rc), (thick + 0.012, 1.4 * rc), (thick + 0.013, rc)]


def _cast(v: Variants, s: Sizes, seeded: Streams, side: str, x: float, r: float, rc: float, top: float) -> tuple[list[Shape], Line]:
    size, thick = seeded("cast foot"), 0.005        # it is hollow: a shell this thick, laid flat
    rise, steep = size.draw((0.05, 0.12)), size.draw((1.8, 3.0))
    line = [(0.5 * thick, 0.90 * r), (thick + 0.004, 0.90 * r), (thick + 0.009, 0.86 * r)]
    line += [(thick + 0.010 + rise * t ** 1.4, rc + 0.003 + (0.84 * r - rc) * (1 - t) ** steep) for t in (0.1, 0.22, 0.36, 0.5, 0.65, 0.8, 1.0)]
    return [_plate(side, x, r, thick)], line


def _tulip(v: Variants, s: Sizes, seeded: Streams, side: str, x: float, r: float, rc: float, top: float) -> tuple[list[Shape], Line]:
    size, thick = seeded("tulip"), 0.008
    waist, head = size.draw((0.50, 0.62)) * top, size.draw((0.24, 0.40)) * min(s.width, s.depth) / 2
    steep = size.draw((3.0, 4.2))
    low = thick + 0.004
    line = [(0.5 * thick, 0.965 * r), (low, 0.965 * r)]
    line += [(low + (waist - low) * t ** 1.7, rc + (0.95 * r - rc) * (1 - t) ** steep)
             for t in (0.06, 0.12, 0.19, 0.27, 0.36, 0.46, 0.57, 0.69, 0.84, 1.0)]
    line += [(waist + (top - 0.004 - waist) * t, rc + (head - rc) * t ** steep) for t in (0.2, 0.4, 0.55, 0.68, 0.79, 0.88, 0.95, 1.0)]
    return [_plate(side, x, r, thick)], [*line, (top, head)]


def _ways(count: int) -> list[tuple[float, float]]:
    """Which way each arm points: four to the corners, three with one to the rear."""
    start = math.pi / 4 if count == 4 else math.pi / 2
    return [(math.cos(start + 2 * math.pi * k / count), math.sin(start + 2 * math.pi * k / count)) for k in range(count)]


def _cross(v: Variants, s: Sizes, seeded: Streams, side: str, x: float, r: float, rc: float, top: float) -> tuple[list[Shape], Line]:
    metal, size = v.frame in METALS, seeded("cross foot")
    wide, tall = (0.046, 0.036) if metal else (0.054, 0.058)
    hub, tip = size.draw((0.045, 0.080)) + tall / 2, 0.018 + 0.36 * tall
    rh, parts = max(1.25 * rc, 0.050 if metal else 0.062), []
    for k, (cx, cy) in enumerate(_ways(4)):
        line = tuple((x + cx * d, cy * d, z) for d, z in ((0.5 * wide + 0.012, hub), (0.45 * r, tip + 0.62 * (hub - tip)), (r, tip)))
        parts.append(Bar(f"foot{side} {k}", "frame", line, wide, tall, (0.0, 0.0, 1.0), (sunk(f"column{side}", FIRST),), False,
                         (1.0, 0.92, 0.72), eased=(LAST,), edge=0.006, solid=True))
        at = (x + cx * (r - 0.022), cy * (r - 0.022), 0.0)
        parts.append(Bar(f"glide{side} {k}", "feet", (at, add(at, (0.0, 0.0, tip))), 0.026, 0.026, (0.0, 1.0, 0.0),
                         (sunk(f"foot{side} {k}", LAST),), level=(FIRST,)))
    low, high = hub - tall / 2 - 0.012, hub + tall / 2 + 0.012
    return parts, [(low, 0.9 * rh), (low + 0.005, rh), (high, rh), (high + 0.008, rc)]


def _claws(v: Variants, s: Sizes, seeded: Streams, side: str, x: float, r: float, rc: float, top: float) -> tuple[list[Shape], Line]:
    metal, size, count = v.frame in METALS, seeded("claws"), 3 if v.form == "three" else 4
    deep, thin = (0.050, 0.030) if metal else (0.066, 0.038)
    hub, bow = size.draw((0.17, 0.24)), size.draw((-0.012, 0.030))
    if count == 3:
        r *= 1.12
    rh, parts = max(1.2 * rc, 0.055 if metal else 0.074), []
    for k, (cx, cy) in enumerate(_ways(count)):
        near = 0.5 * thin + 0.42 * deep
        toe = 0.62 * deep / 2           # the last of it lies on the floor
        shape = ((near, hub), (0.30 * r, hub - 0.004 + bow), (0.60 * r, 0.52 * hub + bow), (0.84 * r, 0.16 * hub + toe), (r - 0.030, toe))
        line = [(p[0], p[1], max(toe, p[2])) for p in curved([add((x, 0.0, z), scale((cx, cy, 0.0), d)) for d, z in shape], 5)]
        line.append((x + cx * r, cy * r, toe))
        n = len(line) - 2
        sizes = (*(1.0 - 0.38 * i / n for i in range(n + 1)), 0.62)
        parts.append(Bar(f"claw{side} {k}", "frame", line, deep, thin, (-cy, cx, 0.0), (sunk(f"column{side}", FIRST),), metal, sizes,
                         eased=(LAST,), sides=12, edge=0.008, solid=True))
    low, high = hub - deep / 2 - 0.030, hub + deep / 2 + 0.014
    return parts, [(low, 0.35 * rh), (low + 0.010, 0.8 * rh), (low + 0.022, rh), (high, rh), (high + 0.008, rc)]
