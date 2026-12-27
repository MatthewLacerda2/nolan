"""A folding chair, open: on each side a long leg that runs up from the front foot into the back, crossed by a
shorter one that rises from the rear foot to the front of the seat."""
import math

from core.furniture.lines import at_height, bent
from core.furniture.members import slats_across
from core.furniture.parts import FIRST, LAST, Bar, Shape, rests, sunk
from core.streams import Streams

from ..back import Field, Holders, fill
from ..structure import Sizes, Variants


def folding(v: Variants, s: Sizes, seeded: Streams) -> list[Shape]:
    size = seeded("folding")
    wood = v.frame in ("wood", "paint")
    # flat bars on edge: `thin` across the chair, `deep` along it
    deep, thin = (s.leg, 0.019) if wood else (s.leg, 0.0095)
    slat = 0.015 if v.top in ("wood", "paint") else 0.006
    # metal legs may be one round tube, bent over the top of the back
    hoop = not wood and seeded("folding top").chance(0.5)
    tube = 0.021 if hoop else thin
    x = s.width / 2 + tube / 2 + 0.002                      # the long legs, outside the seat
    inner = x - (tube + thin) / 2                           # the short ones, against them
    side_x = inner - thin                                   # and the seat's side rails, against those
    under = s.seat - slat
    zr = under - 0.6 * deep / 2                     # the rails' middle
    yb = s.depth / 2 - 0.012                                # where the long leg passes the seat
    fore, aft = size.draw((0.44, 0.52)) * s.depth, size.draw((0.60, 0.70)) * s.depth
    f = Field(yb, s.seat, s.lean, x, x, (s.height - s.seat) / math.cos(s.lean), s.curve)
    parts: list[Shape] = []
    corner = size.draw((0.05, 0.095))
    names = {k: "long legs" if hoop else f"long leg {side}" for side, k in (("left", -1), ("right", 1))}
    lines = {k: bent(((k * x, -fore, 0.0), f.at(k * x, 0.02), f.at(k * x, f.top)), 0.16, 10) for k in (-1, 1)}
    if hoop:
        top = [f.at(u * x, f.top - tube / 2) for u in (-1, -0.5, 0, 0.5, 1)]
        over = bent((lines[-1][-2], *top, lines[1][-2]), corner, 8)
        whole = (*lines[-1][:-2], *over, *lines[1][:-2][::-1])
        parts.append(Bar(names[1], "frame", whole, tube, tube, level=(FIRST, LAST)))
    for side, k in (("left", -1), ("right", 1)):
        long = lines[k]
        if not hoop:
            parts.append(Bar(names[k], "frame", long, deep, thin, (1.0, 0.0, 0.0), (), False, level=(FIRST,), eased=(LAST,),
                             edge=0.0025))
        front = -s.depth / 2 + 0.05
        short = ((k * inner, aft, 0.0), (k * inner, front, zr - 0.25 * deep))
        parts.append(Bar(f"short leg {side}", "frame", short, deep, thin, (1.0, 0.0, 0.0), (rests(names[k]),), False,
                         level=(FIRST,), eased=(LAST,), edge=0.0025))
        rail = ((k * side_x, -s.depth / 2 + 0.012, zr), (k * side_x, yb - 0.004, zr))
        parts.append(Bar(f"rail {side}", "frame", rail, thin, 0.6 * deep, (0.0, 0.0, 1.0), (rests(f"short leg {side}"),), False,
                         eased=(FIRST, LAST), edge=0.0025))
        # the pin the side turns on, where the two legs cross, and the one the seat turns on
        cross_z = _crossing(long, short)
        for name, p in ((f"pin {side}", at_height(long, cross_z)), (f"seat pin {side}", at_height(long, zr))):
            ends = ((k * (side_x - (thin / 2 + 0.002 if "seat" in name else -thin / 2 + 0.002)), p[1], p[2]),
                    (k * (x + tube / 2 + 0.003), p[1], p[2]))
            on = (names[k], f"{'rail' if 'seat' in name else 'short leg'} {side}")
            parts.append(Bar(name, "frame", ends, 0.36 * deep, 0.36 * deep, (0.0, 0.0, 1.0),
                             tuple(rests(n, 0.03) for n in on), eased=(FIRST, LAST), sides=10))
    shorts = {k: next(p.path for p in parts if p.name == f"short leg {side}") for side, k in (("left", -1), ("right", 1))}
    low, thick = 0.075 + size.draw((0.0, 0.05)), 0.5 * deep if not hoop else 0.013

    def across(name: str, held: tuple[str, str], paths: dict, z: float) -> Bar:
        return Bar(name, "frame", (at_height(paths[-1], z), at_height(paths[1], z)), thick, thick, (0.0, 0.0, 1.0),
                   (sunk(held[0], FIRST), sunk(held[1], LAST)), sides=10)
    if v.stretchers == "pair":
        parts.append(across("stretcher front", (names[-1], names[1]), lines, low))
    parts.append(across("stretcher rear", ("short leg left", "short leg right"), shorts, 1.2 * low))
    # the slats lie between the long legs, over the rails and the short legs' ends
    half = x - tube / 2 - 0.0015
    y0, y1 = -s.depth / 2, yb - 0.004
    pitch = size.draw((0.034, 0.056)) if not wood else size.draw((0.042, 0.062))
    count = max(5, round((y1 - y0) / pitch))
    rails = {p.name: p for p in parts if p.name.startswith("rail")}
    parts += slats_across(rails, y0, y1, lambda y: half, under, slat, count, 0.012)
    rail = 0.014 if wood else 0.011
    start = 0.12 if v.back == "slats" else 0.16
    held = Holders(names[-1], names[1], tube, rail, rail, start, high=names[1] if hoop else None, corner=corner if hoop else 0.0)
    return parts + fill(v, f, held, seeded)


def _crossing(long: tuple, short: tuple) -> float:
    """The height at which two lines cross, seen from the side."""
    a, b = 0.02, 0.9 * short[-1][2]

    def apart(z: float) -> float:
        return at_height(long, z)[1] - at_height(short, z)[1]
    for _ in range(40):
        middle = (a + b) / 2
        a, b = (middle, b) if apart(a) * apart(middle) > 0 else (a, middle)
    return (a + b) / 2
