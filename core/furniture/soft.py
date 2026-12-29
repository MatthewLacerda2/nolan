"""The soft parts of furniture, as data: cushions, pillows, padded arms and backs, tufted and channelled panels, and
upright padding that follows a line. Pure Python; `soft_solids.py` makes their meshes. Nothing here knows of a sofa.

A `Soft` is a `Slab` whose faces stand out in the middle and come down to a seam at its outline. What makes it look soft
is all in `faces_at` and `bulge`: a crown that falls away at the corners, creases that run in from them, a seam that is
never quite straight, a dent where something presses, and a wall that swells where nothing holds it. No two are alike as
their `Folds` are drawn from a stream; nothing is simulated.
"""
import math
from dataclasses import dataclass, replace
from functools import cached_property

from core.mesh import Vec2, Vec3, add, dot, sub
from core.rules import Box, box_of, depth_inside
from core.streams import Stream

from .parts import TOUCH, Bar, Part, Shape, Slab

SOFT_GRID = 0.055       # between two samples over a soft part, m
LOOSE = 0.03            # a part whose seams are nearer than this is a pillow, with no wall to be dented, m
NEAR = 0.0006           # m
SETTLE = 0.012          # over this height above the floor the underside of what lies there is flattened, m


def _straight(points: tuple[Vec2, ...]) -> bool:
    """Whether what lies between two points is on the line between them, but for `NEAR`."""
    (ax, ay), (bx, by) = points[0], points[-1]
    size = math.hypot(bx - ax, by - ay)
    return all(abs((bx - ax) * (y - ay) - (by - ay) * (x - ax)) < NEAR * size for x, y in points[1:-1])


def smooth(t: float) -> float:
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


@dataclass(frozen=True)
class Folds:
    """How a cloth lies on its filling. Lengths in metres; places and reaches as shares of a half size."""

    creases: tuple[tuple[int, float, float, float], ...] = ()       # at each corner, from the lower left one round:
    #                                                                 how many, where, how deep, how far in they reach
    lines: tuple[tuple[float, float, float, float, float, float], ...] = ()     # long ones: u, v, angle, length, width, depth
    lumps: tuple[tuple[float, float, float, float], ...] = ()       # waves across u and v, their phase and height
    sag: tuple[tuple[float, float, float], ...] = ()                # of the seams: waves round them, phase, height

    def relief(self, u: float, v: float, half: Vec2) -> float:
        """How far the cloth stands out at a place, over a smooth crown."""
        hu, hv = half
        least, out = min(half), 0.0
        s, t = u / hu, v / hv
        for (n, phase, depth, reach), (su, sv) in zip(self.creases, ((-1, -1), (1, -1), (1, 1), (-1, 1))):
            du, dv = max(0.0, hu - su * u), max(0.0, hv - sv * v)
            far = math.hypot(du, dv) / least
            if 0.0 < far < 2.2 * reach:
                turn = math.atan2(dv, du) / (math.pi / 2)
                valley = (0.5 + 0.5 * math.cos(2 * math.pi * (n * turn + phase))) ** 2
                out -= depth * valley * smooth(far / 0.4) * math.exp(-(far / reach) ** 2) * min(1.0, 5 * turn, 5 - 5 * turn)
        for u0, v0, angle, length, width, depth in self.lines:
            x, y = u - u0 * hu, v - v0 * hv
            along, off = x * math.cos(angle) + y * math.sin(angle), y * math.cos(angle) - x * math.sin(angle)
            bend = off - 0.35 * along * along / (length * least)
            far = (bend / (width * least)) ** 2 + (along / (length * least)) ** 2
            if far < 9.0:
                out -= depth * math.exp(-far)
        for ku, kv, phase, height in self.lumps:
            out += height * math.cos(ku * s + kv * t + phase)
        return out

    def droop(self, u: float, v: float, half: Vec2) -> float:
        """How far a seam lies off its level."""
        turn = math.atan2(v / half[1], u / half[0])
        return sum(height * math.cos(waves * turn + phase) for waves, phase, height in self.sag)


def folds(stream: Stream, amount: float = 1.0, size: float = 0.3) -> Folds:
    """The folds of one cushion about `size` to each side; `amount` 1 for a seat that is sat on, more for a loose pillow."""
    deep = amount * min(1.3, size / 0.28)
    creases = tuple((2 + int(2 * stream.share()), stream.share(), deep * stream.draw((0.012, 0.024)), stream.draw((0.6, 1.1)))
                    for _ in range(4))
    lines = tuple((stream.draw((-0.5, 0.5)), stream.draw((-0.5, 0.5)), stream.draw((0.0, math.pi)), stream.draw((0.45, 0.9)),
                   stream.draw((0.09, 0.15)), deep * stream.draw((0.005, 0.012))) for _ in range(3))
    lumps = tuple((stream.draw((-3.2, 3.2)), stream.draw((-3.2, 3.2)), stream.draw((0.0, 2 * math.pi)),
                   deep * stream.draw((0.0015, 0.004))) for _ in range(3))
    sag = tuple((waves, stream.draw((0.0, 2 * math.pi)), deep * stream.draw((0.0008, 0.0028))) for waves in (2.0, 3.0, 5.0))
    return Folds(creases, lines, lumps, sag)


@dataclass(frozen=True)
class Dent:
    """Where something presses a face in."""

    u: float
    v: float
    across: float       # how wide it is along u, and along v, from its middle
    up: float
    depth: float

    def at(self, u: float, v: float) -> float:
        return self.depth * math.exp(-((u - self.u) / self.across) ** 2 - ((v - self.v) / self.up) ** 2)


@dataclass(frozen=True)
class Soft(Slab):
    """Its outline is that of its seams, `thick` apart; its faces stand out past them by `crown`."""

    crown: tuple[float, float] = (0.0, 0.0)     # of the underside and of the top
    puff: float = 0.6               # how fast a face rises from its seam: 0.5 like a balloon, 1 like a tent
    oval: bool = False              # a round outline: the crown is round too
    full: float = 0.0               # how far its wall swells between the seams
    pressed: tuple[Vec2, ...] = ()  # the ways, in the outline's plane, in which something holds the wall flat
    folds: Folds = Folds()
    dents: tuple[Dent, ...] = ()    # in the top
    piped: tuple[str, ...] = ()     # the seams with a cord: "under", "top", or "middle" for a single one
    cord: float = 0.0045            # its radius
    blind: tuple[str, ...] = ()     # the faces nobody sees, "under" or "top": flat, and one face each
    filled: float = 35.0            # what it weighs, kg/m3
    buttons: tuple[Vec2, ...] = ()  # on the top; each has a dent of its own
    grid: tuple[int, int] | None = None     # the steps of the grid its faces are laid in (`squared`); None: in rings
    flange: float = 0.0             # a flat hem all round its middle, so wide
    fringe: float = 0.0             # or strands so long
    floor: float | None = None      # the height of the floor it lies on, which flattens it; None: it lies on none

    def share(self, u: float, v: float) -> float:
        """Of the crown, at a place."""
        s, t = min(1.0, abs(u) / self.half[0]), min(1.0, abs(v) / self.half[1])
        if self.oval:
            return max(0.0, 1.0 - math.hypot(s, t) ** 2.4) ** self.puff
        return ((1.0 - s ** 2.6) * (1.0 - t ** 2.6)) ** self.puff

    def faces_at(self, u: float, v: float) -> tuple[float, float]:
        low, high = super().faces_at(u, v)
        droop, share = self.folds.droop(u, v, self.half), self.share(u, v)
        crease = self.folds.relief(u, v, self.half) * min(1.0, 5 * share)
        # a face that hardly stands out has hardly any cloth to crease; and no fold or dent goes in by more than most of it
        out = [c * share + max(-0.7 * c * share, crease * min(1.0, c / 0.03)) for c in self.crown]
        dent = sum(d.at(u, v) for d in self.dents)
        least = 0.25 * self.crown[1] * share if self.thick < LOOSE else -0.3 * self.thick
        return low - (0.0 if "under" in self.blind else out[0] - droop), high + max(out[1] - dent, least) + droop

    def bulge(self, way: Vec2, up: float) -> float:
        """How far the wall stands out at a share `up` of its height, where it faces `way`."""
        free = 1.0
        for a, b in self.pressed:
            free *= 1.0 - smooth((way[0] * a + way[1] * b - 0.3) / 0.5)
        return self.full * free * 4 * up * (1.0 - up)

    def depth(self, p: Vec3, close: bool = False) -> float:
        if close:           # a quick no: most of what is asked for is far out
            (lx, ly, lz), (hx, hy, hz) = self.box
            if not (lx - TOUCH <= p[0] <= hx + TOUCH and ly - TOUCH <= p[1] <= hy + TOUCH and lz - TOUCH <= p[2] <= hz + TOUCH):
                return -1.0
        d = sub(p, self.origin)
        u, v, w = dot(d, self.x), dot(d, self.y), dot(d, self.normal)
        low, high = self.faces_at(u, v)
        level = min(w - low, high - w)
        return level if level < -TOUCH else min(level, depth_inside((u, v), self.plain))

    @cached_property
    def plain(self) -> tuple[Vec2, ...]:
        """Its outline to measure by, without the points that are less than `NEAR` off the line past them."""
        out, start, n = [], 0, len(self.outline)
        while start < n:
            out.append(self.outline[start])
            end = start + 1
            while end < n and _straight(self.outline[start:end + 1] + (self.outline[(end + 1) % n],)):
                end += 1
            start = end
        return tuple(out)

    @cached_property
    def samples(self) -> tuple[Vec3, ...]:
        out, n = [], len(self.outline)
        for k, (u, v) in enumerate(self.outline):
            (a, b), (c, d) = self.outline[k - 1], self.outline[(k + 1) % n]
            size = math.hypot(c - a, d - b)
            way = ((d - b) / size, (a - c) / size)
            low, high = self.faces_at(u, v)
            swell = self.bulge(way, 0.5)
            out += [self.place(u, v, low), self.place(u + swell * way[0], v + swell * way[1], (low + high) / 2), self.place(u, v, high)]
        nu, nv = (max(2, math.ceil(2 * h / SOFT_GRID)) for h in self.half)
        for i in range(1, nu):
            for j in range(1, nv):
                u, v = self.half[0] * (2 * i / nu - 1), self.half[1] * (2 * j / nv - 1)
                if depth_inside((u, v), self.plain) > 0:
                    out += [self.place(u, v, w) for w in self.faces_at(u, v)]
        return tuple(out)


@dataclass(frozen=True)
class Quilt(Soft):
    """A padded panel, a rectangle, drawn in by rows of buttons in a `tufts` pattern, or by seams up it in `channels`.
    Its underside is blind."""

    pattern: str = "tufts"
    pitch: Vec2 = (0.18, 0.13)      # between two buttons of a row, and two of a column, which skips a row; of channels only the first
    #                                 is used
    rows: int = 1                   # of buttons, each half a step beside the one under it
    deep: float = 0.03              # how far the padding stands out between them

    def faces_at(self, u: float, v: float) -> tuple[float, float]:
        edge = min(self.half[0] - abs(u), self.half[1] - abs(v))
        rim = math.sqrt(max(0.0, 1.0 - (1.0 - min(1.0, max(0.0, edge) / 0.045)) ** 2))
        return 0.0, self.thick + rim * (0.3 + 0.7 * self.stands(u, v)) * self.deep + self.folds.relief(u, v, self.half) * rim

    def stands(self, u: float, v: float) -> float:
        """How far the pattern lets the padding out at a place: 0 in a pleat or a seam, up to 1 between them."""
        a, b = u / self.pitch[0], v / self.pitch[1] + self.shift
        if self.rows > 1:           # past the last row of buttons the pleats run straight on to the edge
            last = (self.rows - 1) / 4
            b = min(self.shift + last, max(self.shift - last, b))
        if self.pattern == "channels":
            return abs(math.cos(math.pi * a)) ** 0.55
        return math.sqrt(abs(math.sin(math.pi * (a + b) / 1.0) * math.sin(math.pi * (a - b))))

    def pleated(self, one: Vec2, two: Vec2) -> bool:
        """Whether a pleat or a seam runs from one place to another: a line of a grid, too short to cross from one of them to the next."""
        return all(self.stands(one[0] * (1 - t) + two[0] * t, one[1] * (1 - t) + two[1] * t) < 1e-4 for t in (0.0, 0.5, 1.0))

    @property
    def shift(self) -> float:
        """Of the pattern up the panel, a share of the pitch, that puts its rows of buttons round the middle."""
        return 0.0 if self.rows % 2 else 0.25

    @property
    def studs(self) -> tuple[Vec2, ...]:
        """Where its buttons are: where the pleats of the padding meet."""
        if self.pattern != "tufts":
            return ()
        (pu, pv), hu, out = self.pitch, self.half[0], []
        for j in range(self.rows):
            v = (j - (self.rows - 1) / 2) * pv / 2
            aside = round(2 * (v / pv + self.shift)) % 2
            out += [(u, v) for u in ((i + 0.5 * aside) * pu for i in range(-int(2 * hu / pu) - 1, int(2 * hu / pu) + 2)) if abs(u) < hu - 0.04]
        return tuple(out)


@dataclass(frozen=True)
class Wrap(Part):
    """Padding that stands upright on a line drawn on the floor: the shell of a tub chair, a skirt round a sofa."""

    line: tuple[Vec2, ...]          # its middle
    low: float
    tops: tuple[float, ...]         # its height at each point
    thick: float
    rake: float = 0.0               # how far it leans to its right, over its height
    round: bool = True              # rounded over the top and at its ends; else a sheet of cloth
    full: float = 0.0               # how far its sides swell
    flutes: tuple[float, ...] = ()  # how far its left side stands out at each point, as channels do
    joins: tuple = ()
    closed: bool = False
    filled: float = 70.0

    @cached_property
    def ways(self) -> tuple[Vec2, ...]:
        """To the right of the line, at each point."""
        n, out = len(self.line), []
        for k in range(n):
            a = self.line[k - 1 if self.closed or k else 0]
            b = self.line[(k + 1) % n if self.closed or k < n - 1 else k]
            size = math.dist(a, b)
            out.append(((b[1] - a[1]) / size, (a[0] - b[0]) / size))
        return tuple(out)

    def _near(self, p: Vec3) -> tuple[float, float]:
        """(how far off the line a point is, to its right, the height there)."""
        best, found, n = 1e18, (0.0, 0.0), len(self.line)
        for k in range(n if self.closed else n - 1):
            (ax, ay), (bx, by) = self.line[k], self.line[(k + 1) % n]
            dx, dy = bx - ax, by - ay
            t = min(1.0, max(0.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / (dx * dx + dy * dy)))
            x, y = p[0] - ax - t * dx, p[1] - ay - t * dy
            far = x * x + y * y
            if far < best:
                best, found = far, (math.copysign(math.sqrt(far), x * dy - y * dx),
                                    self.tops[k] + (self.tops[(k + 1) % n] - self.tops[k]) * t)
        return found

    def depth(self, p: Vec3, close: bool = False) -> float:
        off, top = self._near(p)
        return min(self.thick / 2 - abs(off - self.rake * (p[2] - self.low)), p[2] - self.low, top - p[2])

    @cached_property
    def samples(self) -> tuple[Vec3, ...]:
        out = []
        for (x, y), top, (a, b) in zip(self.line, self.tops, self.ways):
            rows = max(2, math.ceil((top - self.low) / SOFT_GRID))
            for side in (-1, 0, 1):
                off = side * self.thick / 2 * 0.99
                ease = 0.5 * self.thick if self.round and side else 0.0
                for k in range(rows + 1):
                    up = (top - ease - self.low) * k / rows
                    out.append((x + a * (off + self.rake * up), y + b * (off + self.rake * up), self.low + up))
        return tuple(out)

    @cached_property
    def box(self) -> Box:
        return box_of(self.samples)


# ---------- outlines ------------------------------------------------------------

ARC = 4         # steps round a corner of `bowed`; even, as a grid's corner is the middle one


def bowed(width: float, depth: float, corner: float, bow: Vec2 = (0.0, 0.0), step: float = 0.042) -> tuple[Vec2, ...]:
    """The outline of a cushion: its corners rounded, and its sides, the ones along u and the ones along v, drawn in by
    `bow` at their middle, or let out where that is negative. Its points stand closer near the corners, and it is as long
    on one side as on the other, so that a grid fits in it (`squared`)."""
    hu, hv, out = width / 2, depth / 2, []
    for k, (su, sv) in enumerate(((1, -1), (1, 1), (-1, 1), (-1, -1))):
        for i in range(ARC + 1):    # the corner, then the side after it
            a = math.pi / 2 * (k - 1 + i / ARC)
            out.append((su * (hu - corner) + corner * math.cos(a), sv * (hv - corner) + corner * math.sin(a)))
        length = (depth if k % 2 == 0 else width) - 2 * corner
        n = max(4, round(length / step))
        for i in range(1, n):
            at = 2 * i / n - 1
            t = 0.55 * math.sin(math.pi / 2 * at) + 0.45 * at
            on, off = t * length / 2, bow[1 - k % 2] * (1 - t * t)
            out.append([(hu - off, on), (-on, hv - off), (-hu + off, -on), (on, -hv + off)][k])
    return tuple(out)


def squared(outline: tuple[Vec2, ...]) -> tuple[int, int]:
    """(steps along u, steps along v) of the grid that fits in an outline of `bowed`, whose first corner is in the middle of its
    first arc. It fits as well once the outline is bent into another shape, point by point."""
    first, half = ARC // 2, len(outline) // 2
    u, v = outline[first]
    side = next(k for k in range(1, half) if math.dist(outline[first + k], (u, -v)) < 1e-9)     # the next corner mirrors it
    return half - side, side


def scroll(stem: float, tall: float, roll: float, side: int = 1) -> tuple[Vec2, ...]:
    """The front of a rolled arm: a stem `stem` wide that stands on v = 0, u = 0 its inner side, and a roll of the radius
    `roll` on it that hangs out over the outer one. `side` -1 mirrors it."""
    # the roll starts level with the inner side of the stem
    cu, cv, out = roll, tall - roll, []
    foot = [(0.0, 0.0), (0.5 * stem, 0.0), (stem, 0.0)]
    start = -math.acos(max(-1.0, min(1.0, (stem - roll) / roll)))      # where the stem's outer side runs into the roll
    under = cv + roll * math.sin(start)
    out += foot + [(stem, under * t) for t in (0.25, 0.5, 0.75)]
    turns = 18
    out += [(cu + roll * math.cos(start + (math.pi - start) * k / turns), cv + roll * math.sin(start + (math.pi - start) * k / turns))
            for k in range(turns + 1)]
    out += [(0.0, cv * t) for t in (0.75, 0.5, 0.25)]
    return tuple(out) if side > 0 else tuple((-u, v) for u, v in out[::-1])


def about(outline: tuple[Vec2, ...], middle: Vec2) -> tuple[Vec2, ...]:
    """An outline as seen from another origin."""
    return tuple((u - middle[0], v - middle[1]) for u, v in outline)


# ---------- placing ---------------------------------------------------------------

def placed(part: Shape | Wrap, quarter: int = 0, shift: Vec3 = (0.0, 0.0, 0.0), prefix: str = "") -> Shape | Wrap:
    """A part turned about Z by quarter turns, counter-clockwise from above, then moved; `prefix` goes before its name and
    those of what holds it."""
    c, s = ((1, 0), (0, 1), (-1, 0), (0, -1))[quarter % 4]

    def way(p):
        return (c * p[0] - s * p[1], s * p[0] + c * p[1], *p[2:])

    def spot(p: Vec3) -> Vec3:
        return add(way(p), shift)
    named = {"name": prefix + part.name, "joins": tuple(replace(j, to=prefix + j.to) for j in part.joins)}
    if isinstance(part, Wrap):
        return replace(part, line=tuple(spot((*p, 0.0))[:2] for p in part.line), **named)
    if isinstance(part, Bar):
        return replace(part, path=tuple(map(spot, part.path)), up=part.up and way(part.up), ups=tuple(map(way, part.ups)), **named)
    return replace(part, origin=spot(part.origin), x=way(part.x), y=way(part.y), **named)
