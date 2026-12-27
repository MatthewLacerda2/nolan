"""What a piece of furniture is put together from, as data: bars, slabs and woven surfaces, each with the joints that
hold it. Pure Python; `solids.py` makes their meshes.

A part answers two questions that the rules (`rules.py`) ask: `depth(p)`, how far inside it a point lies
(negative outside), and `samples`, points all over its surface. Metres, Z up.
"""
import math
from collections.abc import Sequence
from dataclasses import dataclass, field
from functools import cached_property

from core.mesh import Vec2, Vec3, add, cross, dot, lerp, norm, scale, sub
from core.rules import Box, box_of, depth_inside

FIRST, LAST, REST, BESIDE = "first", "last", "rest", "beside"
RIM = 3                 # faces over the rounding of a slab's rim, at full detail
STEP = 0.010            # between two rings of samples along a bar, m
GRID = 0.016            # and between two samples over a slab
BASKET_GRID = 0.04      # or over a basket, which is large
REACH = 0.075           # an end sunk in a part is in it over this length at most, m
TOUCH = 0.002           # a part that rests on another goes this far into it at most, m


@dataclass(frozen=True)
class Joint:
    """What holds a part. `how`: its FIRST or LAST end is sunk whole in the part `to`, over no more than
    `limit` metres of it; or it RESTs on that part, or in a groove of it, no deeper than `limit`; or it stands BESIDE that part, which may
    press it in by `limit` and does not hold it up, as two cushions do."""

    to: str
    how: str
    limit: float


def sunk(to: str, how: str, limit: float = REACH) -> Joint:
    return Joint(to, how, limit)


def rests(to: str, limit: float = TOUCH) -> Joint:
    return Joint(to, REST, limit)


def beside(to: str, limit: float) -> Joint:
    return Joint(to, BESIDE, limit)


@dataclass(frozen=True)
class Part:
    name: str
    role: str                       # its object and its material: `frame` for what holds it up, a family's own for the rest
    solid: bool = field(default=False, kw_only=True)    # cast or forged: metal all through, not tube or sheet


@dataclass(frozen=True)
class Bar(Part):
    """A section carried along a line: a leg, a rail, a slat, a spindle, a bent tube."""

    path: tuple[Vec3, ...]
    width: float                    # of the section, square to `up`
    height: float                   # of the section, along `up`
    up: Vec3 | None = None          # None: any that suits a round section
    joins: tuple[Joint, ...] = ()
    round: bool = True
    sizes: tuple[float, ...] = ()   # the section's scale at each point; () for 1
    level: tuple[str, ...] = ()     # the ends that are cut level, as a foot is on the floor: FIRST, LAST
    eased: tuple[str, ...] = ()     # the ends that are seen, whose edge is taken off
    closed: bool = False
    ups: tuple[Vec3, ...] = ()      # an `up` for each point, where one does not do for them all
    sides: int = 12
    edge: float = 0.003             # the rounding of a square section's corners

    @cached_property
    def lengths(self) -> tuple[float, ...]:
        """Of the line up to each of its points."""
        out = [0.0]
        for p, q in zip(self.path, self.path[1:]):
            out.append(out[-1] + math.dist(p, q))
        return tuple(out)

    @cached_property
    def scales(self) -> tuple[float, ...]:
        return self.sizes or (1.0,) * len(self.path)

    @cached_property
    def frames(self) -> tuple[tuple[Vec3, Vec3, Vec3], ...]:
        """(along, up, side) at each point."""
        n, out, up = len(self.path), [], self.up
        for i in range(n):
            before = self.path[i - 1 if self.closed or i else 0]
            after = self.path[(i + 1) % n if self.closed or i < n - 1 else i]
            t = norm(sub(after, before))
            up = self.ups[i] if self.ups else up
            if up is None:
                up = min(((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)), key=lambda a: abs(dot(a, t)))
            u = norm(sub(up, scale(t, dot(up, t))))
            if self.up is None:
                up = u
            out.append((t, u, cross(u, t)))
        return tuple(out)

    def ring(self, p: Vec3, frame: tuple[Vec3, Vec3, Vec3], size: float) -> list[Vec3]:
        """Eight points of the section's outline, and its middle."""
        _, up, side = frame
        a, b = self.width / 2 * size, self.height / 2 * size
        s = math.sqrt(0.5) if self.round else 1.0
        out = [p]
        for u, v in ((1, 0), (s, s), (0, 1), (-s, s), (-1, 0), (-s, -s), (0, -1), (s, -s)):
            out.append(add(p, add(scale(side, a * u), scale(up, b * v))))
        return out

    def end(self, which: str) -> list[Vec3]:
        """The outline of an end, a hair inside its edge."""
        k = 0 if which == FIRST else -1
        return self.ring(self.path[k], self.frames[k], 0.93 * self.scales[k])

    @cached_property
    def samples(self) -> tuple[Vec3, ...]:
        out = []
        last = len(self.path) if self.closed else len(self.path) - 1
        for i in range(last):
            j = (i + 1) % len(self.path)
            p, q = self.path[i], self.path[j]
            steps = max(1, math.ceil(math.dist(p, q) / STEP))
            for k in range(steps + (i == last - 1)):
                t = k / steps
                frame = tuple(norm(lerp(a, b, t)) for a, b in zip(self.frames[i], self.frames[j]))
                out += self.ring(lerp(p, q, t), frame, self.scales[i] + (self.scales[j] - self.scales[i]) * t)
        for which in self.level:        # nothing of it goes past the plane it is cut at
            z, ring = self.cut(which)
            out = [(x, y, max(h, z) if ring > 0 else min(h, z)) for x, y, h in out]
        return tuple(out)

    def cut(self, which: str) -> tuple[float, int]:
        """The height a level end is cut at, and whether the bar goes up from there or down."""
        tip, inner = (self.path[0], self.path[1]) if which == FIRST else (self.path[-1], self.path[-2])
        return tip[2], 1 if inner[2] > tip[2] else -1

    @cached_property
    def _segments(self) -> tuple:
        n = len(self.path)
        out = []
        for i in range(n if self.closed else n - 1):
            j = (i + 1) % n
            along = sub(self.path[j], self.path[i])
            length = math.sqrt(dot(along, along))
            out.append((self.path[i], scale(along, 1.0 / length), length, i, j,
                        not self.closed and i == 0, not self.closed and i == n - 2, *self._around(i, j)))
        return tuple(out)

    def _around(self, i: int, j: int) -> tuple[tuple[float, ...], float]:
        """The box that all of the bar between two points, and `TOUCH` round it, lies in; and how far past either
        point some of it reaches along the line, where it bends there."""
        reach = math.hypot(self.width, self.height) / 2 * max(self.scales[i], self.scales[j]) + 2 * TOUCH
        way = norm(sub(self.path[j], self.path[i]))
        bend = min(abs(dot(way, self.frames[k][0])) for k in (i, j))
        box = [end(a, b) + sign * reach for a, b in zip(self.path[i], self.path[j]) for end, sign in ((min, -1), (max, 1))]
        return (tuple(box), reach * math.sqrt(max(0.0, 1.0 - bend * bend)) + 2 * TOUCH)

    def nearest(self, p: Vec3, close: bool = False) -> tuple[float, float]:
        """(depth, how far along the line) of a point. `close` looks only where the point may be in the bar or
        touch it, and gives a depth of -1 where it is in no such place: a quick no, for the many that are not."""
        best, found = 1e18, None
        x, y, z = p
        for seg in self._segments:
            if close:
                x0, x1, y0, y1, z0, z1 = seg[7]
                if x < x0 or x > x1 or y < y0 or y > y1 or z < z0 or z > z1:
                    continue
            a, t, length = seg[:3]
            d = sub(p, a)
            s = dot(d, t)
            if close and not -seg[8] < s < length + seg[8]:
                continue
            c = min(length, max(0.0, s))
            off = sub(d, scale(t, c))
            far = dot(off, off)
            if far < best:
                best, found = far, (seg, d, s, c)
        if found is None:
            return -1.0, 0.0
        (a, t, length, i, j, starts, ends, _, _), d, s, c = found
        share = c / length
        size = self.scales[i] + (self.scales[j] - self.scales[i]) * share
        up = norm(lerp(self.frames[i][1], self.frames[j][1], share))
        up = norm(sub(up, scale(t, dot(up, t))))
        u, v = abs(dot(d, cross(up, t))), abs(dot(d, up))
        half_w, half_h = self.width / 2 * size, self.height / 2 * size
        if self.round:
            depth = (1.0 - math.hypot(u / half_w, v / half_h)) * min(half_w, half_h)
        else:
            depth = min(half_w - u, half_h - v)
        for open_, which, past in ((starts, FIRST, s), (ends, LAST, length - s)):
            if open_ and which not in self.level:
                depth = min(depth, past)
        for which in self.level:
            z, way = self.cut(which)
            depth = min(depth, way * (p[2] - z))
        return depth, self.lengths[i] + c

    def depth(self, p: Vec3, close: bool = False) -> float:
        return self.nearest(p, close)[0]

    @cached_property
    def box(self) -> Box:
        return box_of(self.samples)


@dataclass(frozen=True)
class Slab(Part):
    """A board, a panel or a pad: an outline with a thickness, flat or curved. `x` and `y` are its axes;
    it is `thick` along x cross y, from `origin` up. The outline goes counter-clockwise round the origin,
    which sees all of it, unless the faces are laid in `strips`."""

    origin: Vec3
    x: Vec3
    y: Vec3
    outline: tuple[Vec2, ...]
    thick: float
    joins: tuple[Joint, ...] = ()
    edge: float = 0.003             # the rounding of its rim
    curve: tuple[float, float] = (0.0, 0.0)     # how far its middle stands out along x and along y
    dish: float = 0.0               # how deep the top is hollowed; negative for a crown
    grain: str = "y"                # the axis its grain or its cloth runs along; "z" through its thickness, as in a board
    #                                 whose outline is its plan
    strips: int = 0                 # a board with a waist: its faces go across it, in rows of so many. Its outline is
    #                                 then so many steps along its foot from the left, its right side up, as many
    #                                 steps back along its head, and its left side down, level with the right one
    grid: float = GRID              # between two samples of it: a large top needs fewer
    rim: int = RIM                  # faces over the rounding of its rim: 1 for a mere bevel
    hole: tuple[Vec2, ...] = ()     # cut through a flat one, as for a sink: an outline inside its own, counter-clockwise too

    @cached_property
    def normal(self) -> Vec3:
        return cross(self.x, self.y)

    @cached_property
    def half(self) -> Vec2:
        return max(abs(u) for u, _ in self.outline), max(abs(v) for _, v in self.outline)

    def faces_at(self, u: float, v: float) -> tuple[float, float]:
        """The height of the underside and of the top over a place."""
        a, b = 1.0 - (u / self.half[0]) ** 2, 1.0 - (v / self.half[1]) ** 2
        low = self.curve[0] * a + self.curve[1] * b
        return low, low + self.thick - self.dish * max(0.0, a) * max(0.0, b)

    def place(self, u: float, v: float, w: float) -> Vec3:
        return add(self.origin, add(scale(self.x, u), add(scale(self.y, v), scale(self.normal, w))))

    def depth(self, p: Vec3, close: bool = False) -> float:
        d = sub(p, self.origin)
        u, v, w = dot(d, self.x), dot(d, self.y), dot(d, self.normal)
        low, high = self.faces_at(u, v)
        up_down = min(w - low, high - w)
        if up_down < (-TOUCH if close else -0.02):
            return up_down
        within = min(up_down, depth_inside((u, v), self.outline))
        return min(within, -depth_inside((u, v), self.hole)) if self.hole else within

    @cached_property
    def samples(self) -> tuple[Vec3, ...]:
        places = [*_round(self.outline, self.grid), *(_round(self.hole, self.grid) if self.hole else ())]
        out = []
        for u, v in places:
            low, high = self.faces_at(u, v)
            out += [self.place(u, v, w) for w in (low, (low + high) / 2, high)]
        nu, nv = (max(2, math.ceil(2 * h / self.grid)) for h in self.half)
        for i in range(1, nu):
            for j in range(1, nv):
                u, v = self.half[0] * (2 * i / nu - 1), self.half[1] * (2 * j / nv - 1)
                if depth_inside((u, v), self.outline) > 0 and not (self.hole and depth_inside((u, v), self.hole) > 0):
                    out += [self.place(u, v, w) for w in self.faces_at(u, v)]
        return tuple(out)

    @cached_property
    def box(self) -> Box:
        return box_of(self.samples)


def _round(outline: Sequence[Vec2], grid: float) -> list[Vec2]:
    """Places round an outline, `grid` apart at most."""
    out = []
    for p, q in zip(outline, (*outline[1:], outline[0])):
        steps = max(1, math.ceil(math.dist(p, q) / grid))
        out += [(p[0] + (q[0] - p[0]) * k / steps, p[1] + (q[1] - p[1]) * k / steps) for k in range(steps)]
    return out


@dataclass(frozen=True)
class Tub(Slab):
    """A vessel open at its top, as a sink's bowl is: `outline` its plan from outside, the corners rounded, and `thick` its height."""

    wall: float = 0.003             # how thick its sides and its floor are
    fillet: float = 0.02            # how round it is inside, where they meet: less than its corners are
    lip: float = 0.0                # how far a flat rim goes out round its top, to lie on what it is let into
    lip_thick: float = 0.0025

    def depth(self, p: Vec3, close: bool = False) -> float:
        d = sub(p, self.origin)
        w, within = dot(d, self.normal), depth_inside((dot(d, self.x), dot(d, self.y)), self.outline)
        up_down, side = min(w, self.thick - w), self.wall - within
        rim = min(up_down, w - self.thick + self.lip_thick, within + self.lip, side) if self.lip else -1.0
        return max(min(up_down, within, side), min(w, self.wall - w, within), rim)

    @cached_property
    def samples(self) -> tuple[Vec3, ...]:
        rows = max(2, math.ceil(self.thick / self.grid))
        out = [self.place(u, v, self.thick * k / rows) for by in (0.0, self.wall) for u, v in _round(inset(self.outline, by), self.grid) for k in range(rows + 1)]
        if self.lip:
            out += [self.place(u, v, self.thick - by) for u, v in _round(inset(self.outline, -self.lip), self.grid) for by in (0.0, self.lip_thick)]
        nu, nv = (max(2, math.ceil(2 * h / self.grid)) for h in self.half)
        for i in range(1, nu):
            for j in range(1, nv):
                u, v = self.half[0] * (2 * i / nu - 1), self.half[1] * (2 * j / nv - 1)
                if depth_inside((u, v), self.outline) > self.wall:
                    out += [self.place(u, v, w) for w in (0.0, self.wall)]
        return tuple(out)


def inset(outline: Sequence[Vec2], by: float) -> list[Vec2]:
    """An outline drawn in by a small distance, square to its sides; out, by one below 0."""
    out = []
    for k, b in enumerate(outline):
        a, c = outline[k - 1], outline[(k + 1) % len(outline)]
        (ax, ay), (bx, by_) = _unit(a, b), _unit(b, c)
        nx, ny = -(ay + by_), ax + bx               # to the left, which is in
        size = max(1e-9, math.hypot(nx, ny))
        nx, ny = nx / size, ny / size
        reach = by / max(0.5, nx * -ay + ny * ax)
        out.append((b[0] + nx * reach, b[1] + ny * reach))
    return out


def _unit(a: Vec2, b: Vec2) -> Vec2:
    d = math.dist(a, b)
    return (b[0] - a[0]) / d, (b[1] - a[1]) / d


@dataclass(frozen=True)
class Weave(Slab):
    """A woven sheet: strands over and under each other, both ways, in the slab's outline."""

    pitch: float = 0.015            # between two strands
    strand: float = 0.88            # a strand's width, as a share of that
    checks: bool = False            # the strands across are of the second colour
    ways: tuple[int, ...] = (0, 1)  # which strands it has: those along y (0) and those along x (1). With one way they are cords,
    #                                 round and straight, side by side


@dataclass(frozen=True)
class Basket(Slab):
    """A hollow box of coarse weave, as a wicker sofa is made of: `outline` its plan, a rectangle whose corners are rounded by
    `corner` (`basket` makes it), woven all the way up and over its top. Its `thick` is its height."""

    corner: float = 0.03
    rise: float = 0.0               # how much its top climbs along y
    ends: Vec2 = (0.0, 0.0)         # how much further out its two ends along x are at the top than at the foot
    blind: bool = False             # its top is seen by nobody: flat
    filled: float = 45.0            # what it weighs with the frame inside, kg/m3
    weave: Vec2 = (0.026, 0.042)    # how broad a strand is, and how far apart the ribs it goes over and under are
    rim: bool = False               # its strands lie flat along its upper edge, as under a braid

    def faces_at(self, u: float, v: float) -> tuple[float, float]:
        return 0.0, self.thick + self.rise * v

    def spread(self, u: float, w: float, back: bool = False) -> float:
        """Where a place of the outline is at a height, as its ends lean out; or `back` from there."""
        (a, b), h, t = self.ends, self.half[0], w / self.thick
        low, wide = -h - a * t, 1.0 + (a + b) * t / (2 * h)
        return (u - low) / wide - h if back else low + (u + h) * wide

    def depth(self, p: Vec3, close: bool = False) -> float:
        d = sub(p, self.origin)
        u, v, w = dot(d, self.x), dot(d, self.y), dot(d, self.normal)
        up_down = min(w, self.thick + self.rise * v - w)
        return up_down if up_down < (-TOUCH if close else -0.02) else min(up_down, depth_inside((self.spread(u, w, True), v), self.outline))

    @cached_property
    def samples(self) -> tuple[Vec3, ...]:
        out, rows = [], max(2, math.ceil(self.thick / BASKET_GRID))
        for p, q in zip(self.outline, (*self.outline[1:], self.outline[0])):
            steps = max(1, math.ceil(math.dist(p, q) / BASKET_GRID))
            for u, v in (lerp((*p, 0.0), (*q, 0.0), k / steps)[:2] for k in range(steps)):
                heights = [self.faces_at(u, v)[1] * k / rows for k in range(rows + 1)]
                out += [self.place(self.spread(u, w), v, w) for w in heights]
        nu, nv = (max(2, math.ceil(2 * h / BASKET_GRID)) for h in self.half)
        for i in range(1, nu):
            for j in range(1, nv):
                u, v = self.half[0] * (2 * i / nu - 1), self.half[1] * (2 * j / nv - 1)
                out += [self.place(self.spread(u, w), v, w) for w in self.faces_at(u, v)]
        return tuple(out)


@dataclass(frozen=True)
class Rush(Slab):
    """A seat of cord wound over four rails, whose strands meet along the two diagonals. `corners` are the
    seat's, front left first, counter-clockwise from above; `notch` the share of a side a post takes at
    each end."""

    corners: tuple[Vec2, ...] = ()
    notch: float = 0.12
    cord: float = 0.007


Shape = Bar | Slab


def surface_problem(part: Shape, other: Shape) -> tuple[float, float]:
    """(how deep the two go into each other, how far along `part` from its nearer end that reaches):
    the first is negative by the gap between them, as far as the samples tell."""
    deep, reach = -1e9, 0.0
    (lx, ly, lz), (hx, hy, hz) = other.box
    for p in part.samples:
        if lx - TOUCH < p[0] < hx + TOUCH and ly - TOUCH < p[1] < hy + TOUCH and lz - TOUCH < p[2] < hz + TOUCH:
            d = other.depth(p, close=True)
            deep = max(deep, d)
            if d > 1e-3 and isinstance(part, Bar):
                at = part.nearest(p)[1]
                reach = max(reach, min(at, part.lengths[-1] - at))
    return deep, reach


def deepest(a: Shape, b: Shape) -> float:
    """How deep two parts go into each other, looked for from both sides."""
    return max(surface_problem(a, b)[0], surface_problem(b, a)[0])


def meet(a: Box, b: Box, gap: float = 0.0) -> bool:
    return all(a[0][k] < b[1][k] + gap and b[0][k] < a[1][k] + gap for k in range(3))


def named(parts: Sequence[Shape]) -> dict[str, Shape]:
    return {p.name: p for p in parts}
