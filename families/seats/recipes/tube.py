"""Bent metal tube: legs and seat rails in one bend on each side, a hoop for the back."""
import math

from core.mesh import Vec3
from core.streams import Streams

from ..arms import looped
from ..back import Field, Holders, fill
from ..base import board, slats_across, woven_seat
from ..lines import bent, rounded
from ..parts import FIRST, LAST, Bar, Shape, rests, sunk
from ..structure import Sizes, Variants

SEAT = {"solid": 0.013, "slatted": 0.015, "pad": 0.040, "woven": 0.0}


def tube(v: Variants, s: Sizes, seeded: Streams) -> list[Shape]:
    size = seeded("bends")
    t = s.leg * (0.72 if v.legs == "sled" else 1.0)         # a sled's rod is slimmer than a tube
    r, bend, flare = t / 2, size.draw((0.045, 0.072)), size.draw((-0.02, 0.02))
    x, yf, yb = s.width / 2 - r, -s.depth / 2 + r - (0.7 if v.seat == "woven" else 0.3) * bend, s.depth / 2 - r + bend
    z = s.seat - SEAT[v.seat] - r                           # the middle of the seat's rails
    parts: list[Shape] = []
    out = math.tan(s.splay) * z
    f = Field(yb - (0.5 if v.legs == "cantilever" else 1.0) * bend, z, s.lean, x, x + flare, (s.height - z) / math.cos(s.lean), s.curve)

    if v.legs == "cantilever":                              # one line: back, seat, down and along the floor
        parts += _cantilever(f, t, x, yf, yb, z, bend)
        sides = ("side left", "side right")
        backs = sides
    else:
        for side, k in (("left", -1), ("right", 1)):
            if v.legs == "sled":
                line = _loop([(k * x, yf - 0.6 * out, r), (k * x, yf, z), (k * x, yb, z), (k * x, yb + 0.5 * out, r)], bend)
                parts.append(Bar(f"side {side}", "frame", line, t, t, (1.0, 0.0, 0.0), closed=True))
            else:
                line = bent(((k * (x + 0.7 * out), yf - 0.4 * out, 0.0), (k * x, yf, z), (k * x, yb, z),
                             (k * (x + 0.7 * out), yb + 0.6 * out, 0.0)), bend)
                parts.append(Bar(f"side {side}", "frame", line, t, t, level=(FIRST, LAST)))
        sides, backs = ("side left", "side right"), ("back frame", "back frame")
        parts.append(_hoop(f, t, bend))
    free = f.y - (bend + 0.004 if v.legs == "cantilever" else r + 0.006)     # as far back as the seat goes
    for name, y in (("cross front", yf + bend + 0.004), ("cross rear", free - r - 0.004)):
        parts.append(Bar(name, "frame", ((-x, y, z), (x, y, z)), t * 0.9, t * 0.9, (0.0, 0.0, 1.0),
                         (sunk(sides[0], FIRST), sunk(sides[1], LAST))))
    parts += _seat(v, s, parts, x, yf + max(0.45 * bend, r + 0.004), free, z, r, sides)
    pad = 0.03 if v.seat in ("pad", "slatted") else 0.02
    start = {"ladder": 0.17, "open": 0.12}.get(v.back, 0.13) + pad
    parts += fill(v, f, Holders(backs[0], backs[1], t, t * 0.8, start, arm=(s.seat + s.arm - z) / math.cos(s.lean) if v.arms else None,
                                    high=backs[0] if backs[0] == backs[1] else "top rail", corner=0.0 if v.legs == "cantilever" else bend),
                  seeded)
    if v.arms:
        lines = {p.name: p.path for p in parts if isinstance(p, Bar)}
        up = [(b, lines[b]) for b in backs]
        parts += looped(f, s, seeded, up[0], up[1], z - bend - 0.006, yf, tuple((n, lines[n]) for n in sides), 0.86 * t, 0.05)
    return parts


def _loop(corners: list[Vec3], radius: float) -> tuple[Vec3, ...]:
    """A closed line with its corners rounded."""
    a, b = corners[-1], corners[0]
    start = tuple((p + q) / 2 for p, q in zip(a, b))
    return bent((start, *corners, start), radius)[:-1]


def _hoop(f: Field, t: float, bend: float) -> Bar:
    """The back's frame: up from one side rail, across the top and down to the other."""
    top = f.top - t / 2
    over = [f.at(u * f.high, top) for u in (-1, -0.75, -0.5, -0.25, 0, 0.25, 0.5, 0.75, 1)]
    line = bent((f.at(-f.low, 0.0), over[0], *over[1:-1], over[-1], f.at(f.low, 0.0)), min(bend, 0.22 * f.high), 8)
    return Bar("back frame", "frame", line, t, t, joins=(sunk("side left", FIRST), sunk("side right", LAST)))


def _cantilever(f: Field, t: float, x: float, yf: float, yb: float, z: float, bend: float) -> list[Shape]:
    r, parts = t / 2, []
    for side, k in (("left", -1), ("right", 1)):
        line = bent((f.at(k * f.high, f.top - r), (k * x, f.y, z), (k * x, yf, z), (k * x, yf + 0.03, r), (k * x, yb + 0.02, r)), bend, 8)
        parts.append(Bar(f"side {side}", "frame", line, t, t, (1.0, 0.0, 0.0), eased=()))
    parts.append(Bar("floor rail", "frame", ((-x - r, yb + 0.02, r), (x + r, yb + 0.02, r)), t, t, (0.0, 0.0, 1.0),
                     (rests("side left", t), rests("side right", t)), eased=(FIRST, LAST)))
    parts.append(Bar("top rail", "frame", f.across(f.top - r, over=r), t, t, f.up,
                     (rests("side left", t), rests("side right", t)), eased=(FIRST, LAST)))
    return parts


def _seat(v: Variants, s: Sizes, parts: list[Shape], x: float, y0: float, y1: float, z: float, r: float,
          sides: tuple[str, str]) -> list[Shape]:
    """What is sat on, from y0 to y1; a woven seat only between the frame's cross rails."""
    front, rear = (next(p for p in parts if p.name == n) for n in ("cross front", "cross rear"))
    if v.seat == "woven":
        y0, y1 = front.path[0][1], rear.path[0][1]
        outline = rounded(((-x, y0), (x, y0), (x, y1), (-x, y1)), (0,) * 4, 0.03)
        return [woven_seat(outline, z + 0.4 * r, tuple(rests(n, 2 * r) for n in (*sides, front.name, rear.name)), (y0 + y1) / 2)]
    half = x + r + 0.004
    if v.seat == "slatted":
        rails = {p.name: p for p in parts if p.name in sides}
        return slats_across(rails, y0, y1, lambda y: half, z + r, SEAT["slatted"], max(4, round((y1 - y0) / 0.062)), 0.011)
    y, on = (y0 + y1) / 2, tuple(rests(n) for n in sides)
    outline = rounded(((-half, y0), (half, y0), (half, y1), (-half, y1)), (0.045, 0.045, 0.03, 0.03), 0.04)
    if v.seat == "pad":
        return [board(outline, z + r + 0.010, 0.010, on, 0.004, y=y),
                board(outline, s.seat - 0.008, SEAT["pad"] - 0.018, (rests("seat"),), 0.010, -0.010, "pad", "pad", y=y)]
    return [board(outline, s.seat, SEAT["solid"], on, 0.005, y=y)]
