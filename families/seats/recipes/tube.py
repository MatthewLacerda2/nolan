"""Bent metal tube: legs and seat rails in one bend on each side, a hoop for the back, where there is one."""
import math

from core.furniture.lines import at_height, bent, rounded
from core.furniture.members import board, slats_across
from core.furniture.parts import FIRST, LAST, Bar, Shape, rests, sunk
from core.mesh import Vec3, cross, norm, scale, sub
from core.streams import Streams

from ..arms import looped
from ..back import WEAVES, Field, Holders, fill
from ..base import woven_seat
from ..structure import Sizes, Variants
from .stance import stance

LOW = 0.32              # the back of a chair is higher over its rails, m
SEAT = {"solid": 0.013, "slatted": 0.015, "pad": 0.040, "woven": 0.0}


def tube(v: Variants, s: Sizes, seeded: Streams) -> list[Shape]:
    size = seeded("bends")
    t = s.leg * (0.72 if v.legs == "sled" else 1.0)         # a sled's rod is slimmer than a tube
    r, bend, flare = t / 2, size.draw((0.045, 0.072)), size.draw((-0.02, 0.02))
    bend *= 0.75 if v.legs == "cantilever" else 1.0          # it bends twice in the seat's depth
    # a woven seat starts behind the front bend, which reaches out as much further
    forward = 0.3 if v.seat != "woven" else 0.9 if v.legs == "cantilever" else 0.75
    x, yf, yb = s.width / 2 - r, -s.depth / 2 + r - forward * bend, s.depth / 2 - r + 0.9 * bend
    z = s.seat - SEAT[v.seat] - r                           # the middle of the seat's rails
    parts: list[Shape] = []
    out = math.tan(s.splay) * z
    flare = 0.0 if v.legs == "cantilever" else flare
    fore, aft = yf - 0.3 * out, yb + (0.25 if v.legs == "sled" else 0.15) * out
    if v.back == "none" or s.footrest:      # who leans on its edge is not to tip it: a sled bears where its bends end
        least = stance(s.depth / 2, s.seat) + (bend if v.legs == "sled" else 0.0)
        fore, aft = min(fore, -least), max(aft, least)
    behind = yb - (0.5 if v.legs == "cantilever" else 1.0) * bend
    short = (s.height - z) / math.cos(s.lean) < LOW         # a low back, as a stool's: it spreads less
    flare *= 0.4 if short else 1.0
    f = Field(behind, z, s.lean, x, x + flare, (s.height - z) / math.cos(s.lean), s.curve)

    if v.legs == "cantilever":                              # one line: back, seat, down and along the floor
        parts.append(_cantilever(f, t, x, yf, yb, z, bend))
        sides = ("side tube", "side tube")
        back = "side tube"
    else:
        for side, k in (("left", -1), ("right", 1)):
            if v.legs == "sled":
                line = _loop([(k * x, fore, r), (k * x, yf, z), (k * x, yb, z), (k * x, aft, r)], bend)
                parts.append(Bar(f"side {side}", "frame", line, t, t, (1.0, 0.0, 0.0), closed=True))
            else:
                line = bent(((k * (x + out), fore, 0.0), (k * x, yf, z), (k * x, yb, z),
                             (k * (x + out), aft, 0.0)), bend)
                parts.append(Bar(f"side {side}", "frame", line, t, t, level=(FIRST, LAST)))
        sides, back = ("side left", "side right"), "back frame"
        if v.back != "none":
            parts.append(_hoop(f, t, bend))
    free = f.y - (bend + 0.004 if v.legs == "cantilever" else r + 0.006)     # as far back as the seat goes
    for name, y in (("cross front", yf + bend + 0.004), ("cross rear", free - r - 0.004)):
        parts.append(Bar(name, "frame", ((-x, y, z), (x, y, z)), t * 0.9, t * 0.9, (0.0, 0.0, 1.0),
                         (sunk(sides[0], FIRST), sunk(sides[1], LAST))))
    parts += _rests(v, s, parts, t)
    if v.seat == "slatted" and s.width > 0.8:       # what holds long slats between the sides
        for k, u in enumerate((-1 / 3, 1 / 3) if s.width > 1.3 else (0.0,)):
            ends = tuple((u * x, y, z + 0.09 * t) for y in (yf + bend + 0.004, free - r - 0.004))
            parts.append(Bar(f"bearer {k}", "frame", ends, 0.8 * t, 0.8 * t, (0.0, 0.0, 1.0),
                             (sunk("cross front", FIRST), sunk("cross rear", LAST))))
    parts += _seat(v, s, parts, x, yf + max(0.45 * bend, r + 0.004), free, z, r, sides)
    if v.back == "none":
        return parts
    pad = 0.03 if v.seat in ("pad", "slatted") else 0.02
    start = {"ladder": 0.17, "open": 0.12}.get(v.back, 0.13) + pad
    corner = min(bend, 0.12 * f.high)
    if short:
        start, corner = 0.36 * f.top, min(bend, 0.25 * f.high)
    arm = (s.seat + s.arm - z) / math.cos(s.lean) if v.arms else None
    parts += fill(v, f, Holders(back, back, t, t * 0.8, t * 0.8, start, arm=arm, high=back, corner=corner), seeded)
    if v.arms:
        lines = {p.name: p.path for p in parts if isinstance(p, Bar)}
        parts += looped(s, seeded, (back, lines[back]), z - bend - 0.006, yf, _from_front(v, lines), 0.86 * t, 0.05)
    return parts


def _rests(v: Variants, s: Sizes, parts: list[Shape], t: float) -> list[Bar]:
    """What the feet rest on under a high seat: a bar from side to side in front, and maybe one behind."""
    z, sides = (s.footrest or 0.36 * s.seat) - 0.45 * t, {p.name: p.path for p in parts if p.name in ("side left", "side right")}
    out = []
    for name in {"front": ("front",), "pair": ("front", "rear")}.get(v.stretchers, ()):
        ends = []
        for path in sides.values():
            middle = len(path) // 2             # a side starts at its front foot, and a sled's under its middle
            line = path[:middle] if name == "front" else path[middle:]
            ends.append(at_height([p for p in line if (p[1] < 0) == (name == "front")], z))
        out.append(Bar(f"stretcher {name}", "frame", tuple(ends), 0.9 * t, 0.9 * t, (0.0, 0.0, 1.0),
                       (sunk("side left", FIRST), sunk("side right", LAST))))
    return out


def _from_front(v: Variants, lines: dict[str, tuple[Vec3, ...]]) -> tuple[tuple[str, tuple[Vec3, ...]], ...]:
    """The left and the right side's line, each on its way past the front leg first."""
    if v.legs == "cantilever":
        return ("side tube", lines["side tube"]), ("side tube", lines["side tube"][::-1])
    return tuple((n, lines[n]) for n in ("side left", "side right"))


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


def _cantilever(f: Field, t: float, x: float, yf: float, yb: float, z: float, bend: float) -> Bar:
    """One tube, from the middle of the back's top down each side, forward under the seat, down, and back along the
    floor to a cross piece behind."""
    r = t / 2
    top = [f.at(u * f.high, f.top - r) for u in (0, -0.25, -0.5, -0.75, -1)]
    left = [*top, (-x, f.y, z), (-x, yf, z), (-x, yf + 0.03, r), (-x, yb - 0.01, r)]
    line = bent((*left, *((-a, b, c) for a, b, c in left[::-1])), bend, 8)
    # each point's up lies in the plane its bend is in, so that a flat of the tube never turns to the floor
    ups = []
    for a, b in zip((line[0], *line), (*line[1:], line[-1])):
        way = norm(sub(b, a))
        ups.append(cross(way, scale(f.behind, -1.0) if a[2] > z + 0.5 * bend and abs(way[0]) > 1e-3 else (0.0, 0.0, -1.0))
                   if abs(way[0]) > 1e-3 else (math.copysign(1.0, a[0] + b[0]), 0.0, 0.0))
    return Bar("side tube", "frame", line, t, t, ups=tuple(ups))


def _seat(v: Variants, s: Sizes, parts: list[Shape], x: float, y0: float, y1: float, z: float, r: float,
          sides: tuple[str, str]) -> list[Shape]:
    """What is sat on, from y0 to y1; a woven seat only between the frame's cross rails."""
    front, rear = (next(p for p in parts if p.name == n) for n in ("cross front", "cross rear"))
    if v.seat == "woven":
        y0, y1 = front.path[0][1], rear.path[0][1]
        outline = rounded(((-x, y0), (x, y0), (x, y1), (-x, y1)), (0,) * 4, 0.03)
        on = tuple(rests(n, 2 * r) for n in (*dict.fromkeys(sides), front.name, rear.name))
        return [woven_seat(outline, z + 0.4 * r, on, WEAVES[v.weave], (y0 + y1) / 2)]
    half = x + 0.3 * r                      # inside the legs, which stand outside the next seat down in a stack
    if v.seat == "slatted":
        rails = {p.name: p for p in parts if p.name in sides or p.name.startswith("bearer")}
        return slats_across(rails, y0, y1, lambda y: half, z + r, SEAT["slatted"], max(4, round((y1 - y0) / 0.062)), 0.011)
    y, on = (y0 + y1) / 2, tuple(rests(n) for n in dict.fromkeys(sides))
    outline = rounded(((-half, y0), (half, y0), (half, y1), (-half, y1)), (0.045, 0.045, 0.03, 0.03), 0.04)
    if v.seat == "pad":
        return [board(outline, z + r + 0.010, 0.010, on, 0.004, y=y),
                board(outline, s.seat - 0.008, SEAT["pad"] - 0.018, (rests("seat"),), 0.010, -0.010, "pad", "pad", y=y)]
    return [board(outline, s.seat, SEAT["solid"], on, 0.005, y=y)]
