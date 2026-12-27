"""A folding chair, open: on each side a long leg that runs up from the front foot into the back, crossed by a
shorter one that rises from the rear foot to the front of the seat."""
import math

from core.streams import Streams

from ..back import Field, Holders, fill
from ..base import slats_across
from ..lines import at_height, bent
from ..parts import FIRST, LAST, Bar, Shape, rests, sunk
from ..structure import Sizes, Variants


def folding(v: Variants, s: Sizes, seeded: Streams) -> list[Shape]:
    size = seeded("folding")
    wood = v.frame in ("wood", "paint")
    # flat bars on edge: `thin` across the chair, `deep` along it
    deep, thin = (s.leg, 0.019) if wood else (s.leg, 0.0095)
    slat = 0.015 if v.top in ("wood", "paint") else 0.006
    x = s.width / 2 + thin / 2 + 0.002                      # the long legs, outside the seat
    inner = x - thin                                        # the short ones, against them
    side_x = inner - thin                                   # and the seat's side rails, against those
    under = s.seat - slat
    zr = under - 0.6 * deep / 2                     # the rails' middle
    yb = s.depth / 2 - 0.012                                # where the long leg passes the seat
    fore, aft = size.draw((0.44, 0.52)) * s.depth, size.draw((0.60, 0.70)) * s.depth
    f = Field(yb, s.seat, s.lean, x, x, (s.height - s.seat) / math.cos(s.lean), s.curve)
    parts: list[Shape] = []
    hook = 0.45 * deep
    for side, k in (("left", -1), ("right", 1)):
        long = bent(((k * x, -fore, 0.0), f.at(k * x, 0.02), f.at(k * x, f.top)), 0.16, 10)
        parts.append(Bar(f"long leg {side}", "frame", long, deep, thin, (1.0, 0.0, 0.0), (), False, level=(FIRST,), eased=(LAST,),
                         edge=0.0025))
        front = -s.depth / 2 + 0.05
        short = ((k * inner, aft, 0.0), (k * inner, front, zr - 0.25 * deep))
        parts.append(Bar(f"short leg {side}", "frame", short, deep, thin, (1.0, 0.0, 0.0), (rests(f"long leg {side}"),), False,
                         level=(FIRST,), eased=(LAST,), edge=0.0025))
        rail = ((k * side_x, -s.depth / 2 + 0.012, zr), (k * side_x, yb - 0.004, zr))
        parts.append(Bar(f"rail {side}", "frame", rail, thin, 0.6 * deep, (0.0, 0.0, 1.0), (rests(f"short leg {side}"),), False,
                         eased=(FIRST, LAST), edge=0.0025))
        # the pin the side turns on, where the two legs cross, and the one the seat turns on
        cross_z = _crossing(long, short)
        for name, p in ((f"pin {side}", at_height(long, cross_z)), (f"seat pin {side}", at_height(long, zr))):
            ends = ((k * (side_x - (thin / 2 + 0.002 if "seat" in name else -thin / 2 + 0.002)), p[1], p[2]),
                    (k * (x + thin / 2 + 0.003), p[1], p[2]))
            on = (f"long leg {side}", f"rail {side}") if "seat" in name else (f"long leg {side}", f"short leg {side}")
            parts.append(Bar(name, "frame", ends, 0.36 * deep, 0.36 * deep, (0.0, 0.0, 1.0),
                             tuple(rests(n, 0.03) for n in on), eased=(FIRST, LAST), sides=10))
    lines = {p.name: p.path for p in parts}
    low = 0.075 + size.draw((0.0, 0.05))
    if v.stretchers == "box":
        for name, one, z, at in (("stretcher front", "long leg", low, x), ("stretcher rear", "short leg", 1.2 * low, inner)):
            a, b = at_height(lines[f"{one} left"], z), at_height(lines[f"{one} right"], z)
            parts.append(Bar(name, "frame", (a, b), 0.5 * deep, 0.5 * deep, (0.0, 0.0, 1.0),
                             (sunk(f"{one} left", FIRST), sunk(f"{one} right", LAST)), sides=10))
    else:       # one across the rear feet, which holds the sides apart
        a, b = at_height(lines["short leg left"], low), at_height(lines["short leg right"], low)
        parts.append(Bar("stretcher rear", "frame", (a, b), 0.5 * deep, 0.5 * deep, (0.0, 0.0, 1.0),
                         (sunk("short leg left", FIRST), sunk("short leg right", LAST)), sides=10))
    # the slats lie between the long legs, over the rails and the short legs' ends
    half = x - thin / 2 - 0.0015
    y0, y1 = -s.depth / 2, yb - 0.004
    pitch = size.draw((0.034, 0.056)) if not wood else size.draw((0.042, 0.062))
    count = max(5, round((y1 - y0) / pitch))
    rails = {p.name: p for p in parts if p.name.startswith("rail")}
    parts += slats_across(rails, y0, y1, lambda y: half, under, slat, count, 0.012)
    rail = 0.014 if wood else 0.011
    start = 0.12 if v.back == "slats" else 0.16
    return parts + fill(v, f, Holders("long leg left", "long leg right", thin, rail, rail, start), seeded)


def _crossing(long: tuple, short: tuple) -> float:
    """The height at which two lines cross, seen from the side."""
    a, b = 0.02, 0.9 * short[-1][2]

    def apart(z: float) -> float:
        return at_height(long, z)[1] - at_height(short, z)[1]
    for _ in range(40):
        middle = (a + b) / 2
        a, b = (middle, b) if apart(a) * apart(middle) > 0 else (a, middle)
    return (a + b) / 2
