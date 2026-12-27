"""Pressed sheet metal: a square seat with round corners on four legs folded out of sheet, each set across a corner, so
that one goes over the next in a stack."""
import math

from core.streams import Streams

from ..base import board
from ..lines import along, at_height, rounded
from ..parts import FIRST, LAST, Bar, Shape, rests, sunk
from ..structure import Sizes, Variants
from .stance import stance

THICK = 0.012           # of a folded leg, m


def sheet(v: Variants, s: Sizes, seeded: Streams) -> list[Shape]:
    size = seeded("sheet")
    r, more, dish = size.draw((0.045, 0.060)), size.draw((0.022, 0.034)), size.draw((0.003, 0.008))
    x, y = s.width / 2, s.depth / 2
    outline = rounded(((-x, -y), (x, -y), (x, y), (-x, y)), (r,) * 4, 0.04)
    thick = 0.026
    parts: list[Shape] = [board(outline, s.seat, thick, (), 0.007, dish)]
    # how far behind the round of the corner its leg lies, to be under the seat with its whole width
    half = 0.46 * s.leg
    back = r - math.sqrt(r * r - half * half) + THICK / 2 + 0.001
    legs = []
    for ky, end in ((-1, "front"), (1, "rear")):
        for kx, side in ((-1, "left"), (1, "right")):
            head = [k * (h - r + (r - back) * math.sqrt(0.5)) for k, h in ((kx, x), (ky, y))]
            foot = [k * (stance(h, s.seat) + more + 0.012) for k, h in ((kx, x), (ky, y))]
            path, sizes = along((*foot, 0.0), (*head, s.seat - dish - 0.45 * thick), ((0, 0.56), (0.55, 0.8), (1, 1.0)))
            legs.append(Bar(f"leg {end} {side}", "frame", path, s.leg, THICK, (kx, ky, 0.0), (sunk("seat", LAST),), False, sizes,
                            (FIRST,), edge=0.003))
    parts += legs
    if v.stretchers == "none":
        return parts
    tall, low = 0.020, seeded("stretcher height").draw((0.34, 0.44)) * s.seat
    up = s.footrest - tall / 2 if s.footrest else low + 0.03
    down = up - 1.2 * tall if v.stretchers == "box" else up
    fl, fr, rl, rr = legs
    for name, a, b, z in (("front", fl, fr, up), ("rear", rl, rr, up), ("left", fl, rl, down), ("right", fr, rr, down)):
        ends = tuple(at_height(p.path, z) for p in (a, b))
        parts.append(Bar(f"stretcher {name}", "frame", ends, 0.009, tall, (0.0, 0.0, 1.0), (rests(a.name, 0.02), rests(b.name, 0.02)),
                         False, edge=0.002))
    return parts
