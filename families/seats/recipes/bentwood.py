"""Steamed wood, or cane: one rod for the rear legs and the hoop of the back, a ring for the seat, and lighter hoops."""
import math

from core.furniture.lines import at_height, bent, oval, reach_at
from core.furniture.members import board, leg
from core.furniture.parts import FIRST, LAST, Bar, Shape, Weave, rests, sunk
from core.mesh import Vec2, Vec3, add, scale
from core.streams import Streams

from ..back import WEAVES, X, Field
from ..base import woven_seat
from ..structure import Sizes, Variants

SQUARE = 2.3            # the squareness of the seat's ring


def bentwood(v: Variants, s: Sizes, seeded: Streams) -> list[Shape]:
    size = seeded("rods")
    t, wide, tall = s.leg, size.draw((0.036, 0.044)), size.draw((0.030, 0.038))
    shoulder, narrow = size.draw((2.2, 3.0)), size.draw((0.0, 0.03))
    top = s.seat - (0.026 if v.seat == "pad" else 0.0)
    ring = oval(s.width - wide, s.depth - wide, SQUARE, 0.04, 44)
    zr = top - tall / 2
    parts: list[Shape] = [Bar("ring", "frame", tuple((x, y, zr) for x, y in ring), wide, tall, (0.0, 0.0, 1.0),
                              (rests("hoop", 0.004),), False, closed=True, edge=0.009)]
    # the hoop passes behind the ring, against it
    y = 0.30 * s.depth
    x = _touching(ring, y, wide / 2 + t / 2 - 0.002)
    f = Field(y, top, s.lean, x, x - narrow, (s.height - top) / math.cos(s.lean), s.curve)
    out, back = math.tan(s.splay) * top, 0.5 * s.depth + s.rake - y
    line = _hoop(f, t, 0.0, shoulder)
    feet = [((k * (x + 0.5 * out), y + back + 0.6 * out, 0.0), (k * (x + 0.12 * out), y + 0.35 * back, 0.55 * top),
             (k * x, y, zr)) for k in (-1, 1)]
    path = (*_leg_line(feet[0]), *line, *_leg_line(feet[1])[::-1])
    sizes = tuple(0.8 + 0.2 * min(1.0, p[2] / (0.7 * top)) if p[2] < top else 1.0 - 0.14 * (p[2] - top) / (s.height - top)
                  for p in path)
    parts.append(Bar("hoop", "frame", path, t, t, sizes=sizes, level=(FIRST, LAST)))
    # front legs, up into the ring
    yf = -0.33 * s.depth
    xf = reach_at(ring, yf)
    for k, side in ((-1, "left"), (1, "right")):
        parts.append(leg(f"leg front {side}", (k * (xf + 0.75 * out), yf - 0.9 * out, 0.0), (k * xf, yf, zr), t,
                         ((0, 0.72), (0.6, 1.0), (0.9, 1.04), (1, 0.98)), (sunk("ring", LAST),), False))
    if v.stretchers == "ring":
        # higher on raked legs: a circle that reaches all four lower down would stand out past the seat
        parts.append(_lower_ring(parts, seeded("ring height").draw((0.66, 0.74) if s.rake else (0.5, 0.62)) * top))
    parts += _seat(v, s, ring, wide, top)
    parts += _back(v, f, t, shoulder, seeded, parts, tall)
    if v.arms:
        parts += _arms(s, f, seeded, parts, ring, zr)
    return parts


def _touching(ring: tuple[Vec2, ...], y: float, gap: float) -> float:
    """How far out a rod stands at some y that is `gap` off the ring's line."""
    a, b = reach_at(ring, y), reach_at(ring, y) + 0.1
    for _ in range(40):
        middle = (a + b) / 2
        near = min(_from((middle, y), p, q) for p, q in zip(ring, (*ring[1:], ring[0])))
        a, b = (middle, b) if near < gap else (a, middle)
    return b


def _from(p: Vec2, a: Vec2, b: Vec2) -> float:
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy)))
    return math.hypot(a[0] + t * dx - p[0], a[1] + t * dy - p[1])


def _leg_line(points: tuple[Vec3, ...]) -> tuple[Vec3, ...]:
    """A rear leg, curving out to its foot, up to just under the ring's middle."""
    return bent(points, 0.5, 14)


def _hoop(f: Field, t: float, inset: float, shoulder: float, start: float = 0.05) -> list[Vec3]:
    """An arch in the back's surface, `inset` within its outline."""
    out, e, turns = [], 2 / shoulder, 26
    base, high = 0.42 * f.top, f.top - t / 2 - inset
    out.append(f.at(-(f.half(start) - inset), start))
    for k in range(turns + 1):
        a = math.pi * k / turns
        v = base + (high - base) * abs(math.sin(a)) ** e
        out.append(f.at(-math.copysign(abs(math.cos(a)) ** e, math.cos(a)) * (f.half(v) - inset), v))
    out.append(f.at(f.half(start) - inset, start))
    return out


def _under_hoop(f: Field, t: float, shoulder: float, u: float) -> float:
    """How far up the hoop's middle line lies over a place of the back."""
    base, high = 0.42 * f.top, f.top - t / 2
    v = high
    for _ in range(4):
        v = base + (high - base) * (1 - min(1.0, abs(u) / f.half(v)) ** shoulder) ** (1 / shoulder)
    return v


def _lower_ring(parts: list[Shape], z: float) -> Bar:
    """A light hoop inside the four legs, against each."""
    lines = {p.name: p for p in parts if isinstance(p, Bar)}
    hoop = lines["hoop"].path
    rear, front, thin = at_height(hoop[::-1], z), at_height(lines["leg front right"].path, z), 0.017
    half = lines["hoop"].width / 2 * 0.95 + thin / 2 - 0.0035
    # a circle that passes the legs' insides: its middle on the axis, as far from front legs as from rear ones
    y = (rear[0] ** 2 + rear[1] ** 2 - front[0] ** 2 - front[1] ** 2) / (2 * (rear[1] - front[1]))
    radius = math.hypot(rear[0], rear[1] - y) - half
    circle = tuple((radius * math.cos(2 * math.pi * k / 40), y + radius * math.sin(2 * math.pi * k / 40), z) for k in range(40))
    return Bar("lower ring", "frame", circle, thin, thin, (0.0, 0.0, 1.0),
               tuple(rests(n, 0.008) for n in ("hoop", "leg front left", "leg front right")), closed=True, sides=10)


def _seat(v: Variants, s: Sizes, ring: tuple[Vec2, ...], wide: float, top: float) -> list[Shape]:
    inner = tuple((x * (1 - (wide / 2 - 0.004) / (s.width / 2)), y * (1 - (wide / 2 - 0.004) / (s.depth / 2))) for x, y in ring)
    if v.seat == "woven":
        return [woven_seat(inner, top - 0.006, (rests("ring", 0.012),), WEAVES[v.weave])]
    if v.seat == "pad":
        cover = tuple((x * 0.93, y * 0.91) for x, y in ring)
        return [board(cover, s.seat - 0.006, 0.0205, (rests("ring"),), 0.010, -0.006, "pad", "pad"),
                board(inner, top - 0.002, 0.008, (rests("ring", 0.012),), 0.002)]
    return [board(inner, top - 0.002, 0.010, (rests("ring", 0.012),), 0.002, 0.003)]


HELD = (sunk("hoop", FIRST), sunk("hoop", LAST))        # what goes across the back is let into its hoop


def _back(v: Variants, f: Field, t: float, shoulder: float, seeded: Streams, parts: list[Shape], tall: float) -> list[Shape]:
    if v.back == "hoop":            # a second, smaller hoop inside the first, out of the ring
        within, thin = seeded("inner hoop").draw((0.052, 0.078)), 0.56 * t
        line = _hoop(f, thin, within, shoulder, 0.05)
        ring = next(p for p in parts if p.name == "ring")
        foot = [(k * (f.low - within), _behind(ring, f.low - within), f.z - tall / 2) for k in (-1, 1)]
        return [Bar("inner hoop", "back", (foot[0], *line, foot[1]), thin, thin,
                    joins=(sunk("ring", FIRST), sunk("ring", LAST)), sides=10)]
    share = seeded("bentwood rails").draw((0.0, 1.0))
    low = (0.26 + 0.1 * share if v.frame != "rattan" else 0.12 + 0.26 * share) * f.top      # a cane one's may go down to the seat
    if v.back == "open":            # one broad bent rail across, and maybe one under it
        line = f.across((0.40 + 0.04 * share) * f.top, over=-0.3 * t)
        return [Bar("crest", "back", line, 0.013, 0.08 + 0.04 * share, f.up, HELD, round=False,
                    sizes=tuple(0.55 + 0.45 * math.sin(math.pi * k / (len(line) - 1)) ** 0.5 for k in range(len(line))))]
    rails = [Bar("low rail", "frame" if v.back == "woven" else "back", f.across(low, over=-0.3 * t), 0.016, 0.026, f.up, HELD,
                 round=False)]
    if v.back == "slats":
        for k, u in enumerate((-0.42 * f.low, 0.0, 0.42 * f.low)):
            ends = f.at(u, low), f.at(u, _under_hoop(f, t, shoulder, u))
            rails.append(Bar(f"upright {k}", "back", ends, 0.026 + 0.012 * share,
                             0.008, f.facing(u, low), (sunk("low rail", FIRST), sunk("hoop", LAST)), round=False))
        return rails
    # a woven sheet in the hoop, over the rail
    line = _hoop(f, t, t / 2 - 0.004, shoulder)
    middle = (low + f.top) / 2
    places = [(p[0], _along(f, p)) for p in line]
    base = low + 0.008
    arc = [(u, w - middle) for u, w in places if w > base + 0.01]
    half = f.half(base) - t / 2 + 0.004
    outline = ((-half, base - middle), (half, base - middle), *[(u, w) for u, w in arc[::-1]])
    wide = max(u for u, _ in outline)
    rise = f.curve * (wide / f.half(middle)) ** 2
    origin = add(f.at(0.0, middle, 0.003), scale(f.behind, -rise))
    return [*rails, Weave("panel", "back", origin, X, f.up, outline, 0.006, (rests("hoop", 0.012), rests("low rail", 0.02)),
                          curve=(-rise, 0.0), **WEAVES[v.weave])]


def _along(f: Field, p: Vec3) -> float:
    """How far up the back's surface a point of it lies."""
    return (p[1] - f.y) * f.up[1] + (p[2] - f.z) * f.up[2]


def _behind(ring: Bar, x: float) -> float:
    """The y of a ring's rear at some x."""
    n = len(ring.path)
    for p, q in zip(ring.path, (*ring.path[1:], ring.path[0])):
        if p[1] > 0 and min(p[0], q[0]) <= abs(x) <= max(p[0], q[0]) and p[0] != q[0]:
            return p[1] + (q[1] - p[1]) * (abs(x) - p[0]) / (q[0] - p[0])
    raise ValueError(f"the ring of {n} points does not pass x = {x}")


def _arms(s: Sizes, f: Field, seeded: Streams, parts: list[Shape], ring: tuple[Vec2, ...], zr: float) -> list[Shape]:
    """A thin rod from each side of the hoop, forward and down into the ring."""
    size = seeded("bentwood arm")
    out, front, thin = size.draw((0.02, 0.04)), size.draw((-0.24, -0.12)) * s.depth, 0.021
    hoop = next(p for p in parts if p.name == "hoop").path
    z, made = s.seat + s.arm - thin / 2, []
    for k, side in ((-1, "left"), (1, "right")):
        middle = len(hoop) // 2
        root = at_height(hoop[:middle + 1] if k < 0 else hoop[middle:][::-1], z)
        foot = reach_at(ring, front)
        wide = s.arms_wide / 2 - thin / 2 if s.arms_wide else max(abs(root[0]), foot) + out
        path = bent((root, (k * wide, root[1] - 0.09, z), (k * wide, front - 0.03, z - 0.004), (k * foot, front, zr)), 0.075, 8)
        made.append(Bar(f"arm {side}", "frame", path, thin, thin, joins=(sunk("hoop", FIRST), sunk("ring", LAST)), sides=10))
    return made
