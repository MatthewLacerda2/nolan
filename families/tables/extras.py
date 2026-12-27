"""What stands or lies on a desk's top: a low row of pigeonholes, holes for cables; and the lower table that goes under another. Pure
Python."""
import math
from collections.abc import Sequence
from dataclasses import replace

from core.furniture.boards import Assembly
from core.furniture.lines import banded, oval
from core.furniture.parts import Bar, Shape, Slab, meet, rests, surface_problem
from core.furniture.stacking import shifted
from core.mesh import Vec2
from core.streams import Streams

from .cases import Box, Case, Columns, make_case
from .structure import Sizes, Variants

LOW = "low "            # what the names of the lower table's parts begin with
NESTS = (0.25, 0.75)    # how much of the lower top of a nest is under the higher one: some of it, never nearly all
LIGHT = 0.56            # how wide the lower table is at least, or it tips under a hand, m
AHEAD = 0.05            # and how far the lower one may stand before the other, m
RING = 0.034            # the radius of a hole for cables with its rim, m


def pigeonholes(v: Variants, s: Sizes, seeded: Streams) -> tuple[Sequence[Shape], Case]:
    size, asm = seeded("pigeonholes"), Assembly()
    deep, tall, side = size.draw((0.17, 0.23)), size.draw((0.17, 0.30)), size.draw((0.0, 0.05))
    if v.pigeonholes == "drawers":              # too small for a handle that hangs
        tall = max(tall, 0.22)
        v = v if v.handle in ("none", "cutout", "knob") else replace(v, handle="knob")
    x, y, t = s.width / 2 - 0.012 - side, s.depth / 2 - 0.012, 0.012
    count = max(4, round(2 * x / size.draw((0.17, 0.26))))
    split, way = 1.0 if tall < 0.22 else 2.0, seeded("pigeonhole pattern").pick(("row", "ends", "middle"))
    whole, halved = ((1.0, "open"),), ((1.0, "open"), (1.0, "open"))
    cells = [halved if split > 1 and (way == "ends") == (k in (0, count - 1)) else whole for k in range(count)]
    if v.pigeonholes == "drawers":              # a drawer at the foot of those at either end, or of them all
        low = range(count) if way == "row" else (0, count - 1)
        cells = [((1.0, "drawer"), (1.4, "open")) if k in low else c for k, c in enumerate(cells)]
    columns: Columns = tuple((1.0, c) for c in cells)
    case = make_case(asm, v, s.grip, "pigeonhole", Box(-x, x, y - deep, y, s.height, s.height + tall), columns, t, lid=True,
                     joins=(rests("top"),))
    return asm.parts, case


def holes(v: Variants, s: Sizes, seeded: Streams) -> tuple[list[Shape], tuple[Vec2, ...]]:
    """A rim round a dark plate that lies on the top: nothing is cut from it. Gives their middles too."""
    size = seeded("holes")
    y, x = s.depth / 2 - size.draw((0.065, 0.10)), seeded("hole place").pick((0.0, 0.0, -0.36, 0.36)) * s.width
    out: list[Shape] = []
    places = ((x, y),) if v.hole == "one" else ((-0.34 * s.width, y), (0.34 * s.width, y))
    for n, (a, b) in enumerate(places):
        ring = tuple((a + p, b + q, s.height + 0.0010) for p, q in oval(2 * RING, 2 * RING, 2.0, count=24))
        out += [Slab(f"hole {n}", "inside", (a, b, s.height), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), oval(0.062, 0.062, 2.0, count=24), 0.0010, (rests("top"),), 0.0003, rim=1),
                Bar(f"rim {n}", "inside", ring, 0.007, 0.0030, (0.0, 0.0, 1.0), (rests("top"),), False, closed=True, edge=0.0012)]
    return out, places


def lower(s: Sizes, seeded: Streams, parts: Sequence[Shape]) -> Sizes:
    """The sizes of the table that goes under one of these `parts`: under what hangs lowest of its top, and in between its legs."""
    size, hangs = seeded("low table"), min(p.box[0][2] for p in parts if p.box[0][2] > s.height / 2)
    share, low = size.draw((0.62, 0.72)), size.draw((0.74, 0.84))
    legs = [p for p in parts if p.name.startswith("leg")]
    share = max(share, LIGHT / s.width)
    if len(legs) == 4:
        share = max(min(share, (2 * min(abs(y) for p in legs for _, y, _ in p.samples) - 0.02) / s.width), LIGHT / s.width)
    return replace(s, width=share * s.width, depth=share * s.depth, height=min(low * s.height, hangs - 0.012), leg=0.9 * s.leg)


def covered(low: Sequence[Vec2], high: Sequence[Vec2]) -> float:
    """The share of one top that lies under another, both without hollows and counter-clockwise."""
    left = list(low)
    for (ax, ay), (bx, by) in zip(high, (*high[1:], high[0])):       # cut by each side of the other in turn
        sides, ring = [(bx - ax) * (y - ay) - (by - ay) * (x - ax) for x, y in left], left
        left = []
        for p, q, a, b in zip(ring, (*ring[1:], *ring[:1]), sides, (*sides[1:], *sides[:1])):
            if a >= 0:
                left.append(p)
            if a * b < 0:
                left.append((p[0] + (q[0] - p[0]) * a / (a - b), p[1] + (q[1] - p[1]) * a / (a - b)))
    return _area(left) / _area(low)


def _area(ring: Sequence[Vec2]) -> float:
    return sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(ring, (*ring[1:], *ring[:1]))) / 2


def beside(parts: Sequence[Shape], low: Sequence[Shape], tops: tuple[Sequence[Vec2], Sequence[Vec2]], seeded: Streams) -> tuple[list[Shape], Vec2]:
    """The lower table's parts, drawn out from the middle of the other as far as it is seen and no more, to a side or the rear, and how
    far. `tops` are the outlines of the two, the higher one's first."""
    side, turn, most = seeded("low table side").pick((-1, 1)), seeded("low table turn").draw((-8.0, 60.0)), seeded("low table cover").draw((0.30, 0.50))
    for degrees in (turn, 0.0, 90.0, 30.0, 45.0, 60.0, 15.0, 75.0):          # the others where its legs would stand in the way
        way = side * math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
        for k in range(1, 80):
            by = (0.015 * k * way[0], 0.015 * k * way[1])
            share = covered([(x + by[0], y + by[1]) for x, y in tops[1]], tops[0])
            if share > most:
                continue
            if share < NESTS[0] + 0.005:
                break
            moved = [shifted(p, (*by, 0.0)) for p in low]
            if not any(meet(a.box, b.box, 0.006) and max(surface_problem(a, b)[0], surface_problem(b, a)[0]) > -0.002 for a in moved for b in parts):
                return [replace(p, name=LOW + p.name, joins=tuple(replace(j, to=LOW + j.to) for j in p.joins)) for p in moved], by
    raise ValueError("no place for the lower table")


def seen_of(area: tuple[Vec2, Vec2], high: Sequence[Vec2]) -> tuple[Vec2, Vec2]:
    """The largest part of a rectangle, (x from and to, y from and to), at one side of a top without hollows that hangs over it."""
    (x0, x1), (y0, y1) = area
    xs = [x for x, _ in banded(high, y0, y1)]
    ys = [y for y, _ in banded([(y, x) for x, y in high], x0, x1)]
    if not xs or not ys:
        return area
    left = (((max(xs), x1), (y0, y1)), ((x0, min(xs)), (y0, y1)), ((x0, x1), (max(ys), y1)), ((x0, x1), (y0, min(ys))))
    return max(left, key=lambda r: max(0.0, r[0][1] - r[0][0]) * max(0.0, r[1][1] - r[1][0]))
