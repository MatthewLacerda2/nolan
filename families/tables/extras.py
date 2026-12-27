"""What stands or lies on a desk's top: a low row of pigeonholes, holes for cables; and the lower table that goes under another. Pure
Python."""
import math
from collections.abc import Sequence
from dataclasses import replace

from core.furniture.boards import Assembly
from core.furniture.lines import oval
from core.furniture.parts import Bar, Shape, Slab, meet, rests, surface_problem
from core.furniture.stacking import shifted
from core.mesh import Vec2
from core.streams import Streams

from .cases import Box, Case, Columns, make_case
from .made import grip
from .structure import Sizes, Variants

LOW = "low "            # what the names of the lower table's parts begin with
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
    case = make_case(asm, v, grip(seeded, v.handle_of), "pigeonhole", Box(-x, x, y - deep, y, s.height, s.height + tall), columns, t, lid=True,
                     joins=(rests("top"),))
    return asm.parts, case


def holes(v: Variants, s: Sizes, seeded: Streams) -> tuple[list[Shape], tuple[Vec2, ...]]:
    """A rim round a dark plate that lies on the top: nothing is cut from it. Gives their middles too."""
    size = seeded("holes")
    y, x = s.depth / 2 - size.draw((0.065, 0.10)), size.pick((0.0, 0.0, -0.36, 0.36)) * s.width
    out: list[Shape] = []
    places = ((x, y),) if v.hole == "one" else ((-0.34 * s.width, y), (0.34 * s.width, y))
    for n, (a, b) in enumerate(places):
        ring = tuple((a + p, b + q, s.height + 0.0010) for p, q in oval(2 * RING, 2 * RING, 2.0, count=24))
        out += [Slab(f"hole {n}", "inside", (a, b, s.height), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), oval(0.062, 0.062, 2.0, count=24), 0.0010, (rests("top"),), 0.0003, rim=1),
                Bar(f"rim {n}", "inside", ring, 0.007, 0.0030, (0.0, 0.0, 1.0), (rests("top"),), False, closed=True, edge=0.0012)]
    return out, places


def lower(s: Sizes, seeded: Streams) -> Sizes:
    """The sizes of the table that goes under one of these."""
    size = seeded("low table")
    share, low = size.draw((0.62, 0.78)), size.draw((0.74, 0.84))
    return replace(s, width=share * s.width, depth=share * s.depth, height=low * s.height, leg=0.9 * s.leg)


def beside(parts: Sequence[Shape], low: Sequence[Shape], seeded: Streams) -> tuple[list[Shape], Vec2]:
    """The lower table's parts, moved from the middle until they meet nothing of the other's, and how far."""
    turn = seeded("low table side").pick((-150, -30, 30, 150)) + seeded("low table turn").draw((-20.0, 20.0))
    way = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    for k in range(5, 80):
        by = (0.02 * k * way[0], 0.02 * k * way[1])
        moved = [shifted(p, (*by, 0.0)) for p in low]
        if not any(meet(a.box, b.box, 0.004) and max(surface_problem(a, b)[0], surface_problem(b, a)[0]) > -0.002 for a in moved for b in parts):
            by = (by[0] + 0.012 * way[0], by[1] + 0.012 * way[1])
            return [replace(shifted(p, (*by, 0.0)), name=LOW + p.name, joins=tuple(replace(j, to=LOW + j.to) for j in p.joins)) for p in low], by
    raise ValueError("no place for the lower table")
