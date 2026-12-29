"""A thin wall round an axis: a shade, a globe, a cup. Pure Python; the one part of a lamp that core/furniture does not have.

A `Shell` answers the rules' two questions as every part does (core/furniture/parts.py): `depth(p)` and `samples`. It is a closed
mesh, its outer and its inner face joined at its rims, so that it is seen from inside too.
"""
import math
from bisect import bisect_right
from collections.abc import Sequence
from dataclasses import dataclass, replace
from functools import cached_property

from core.furniture.coarser import HARD, kept_along, kept_round, lost, sides_of, softened, widened
from core.furniture.parts import TOUCH, Bar, Joint, Part, Shape, rests
from core.furniture.solids import part_mesh
from core.mesh import FULL, Detail, Mesh, MeshBuilder, Vec2, Vec3, add, cross, dot, ellipse, outward, scale, sub
from core.rules import Box, box_of, depth_inside

Line = Sequence[tuple[float, float]]        # (how far along the axis, radius)
ROUND = 48                                  # sides of a round one
DRAWN = 0.15                                # how far a coarser one may come in / its wall


def outline_of(shape: str, sides: int = ROUND) -> tuple[Vec2, ...]:
    """A shade's plan, 1 from its middle to the middle of its wide side: round, oval, square, rectangular or hexagonal."""
    if shape in ("round", "oval"):
        turns = [2 * math.pi * k / sides for k in range(sides)]
        return tuple((math.cos(a), (0.62 if shape == "oval" else 1.0) * math.sin(a)) for a in turns)
    if shape == "hexagonal":
        corners = [(math.cos(math.pi / 3 * k), math.sin(math.pi / 3 * k)) for k in range(6)]
        return tuple((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t) for p, q in zip(corners, (*corners[1:], corners[0]))
                     for t in (0.0, 0.5))
    deep, soft, out = 1.0 if shape == "square" else 0.55, 0.12, []
    for k, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        for i in range(4):
            a = math.pi / 2 * (k + i / 3)
            out.append((sx * (1 - soft) + soft * math.cos(a), sy * (deep - soft) + soft * math.sin(a)))
    return tuple(out)


@dataclass(frozen=True)
class Shell(Part):
    origin: Vec3
    axis: Vec3
    side: Vec3                      # square to the axis: where the first of its sides is
    line: tuple[tuple[float, float], ...]       # its outer face, from one rim to the other; a radius of 0 at an end closes it there
    wall: float
    joins: tuple[Joint, ...] = ()
    outline: tuple[Vec2, ...] = outline_of("round")
    pleat: float = 0.0              # how deep every other of its sides is folded in, m
    lined: bool = False             # its inner face is of the second colour

    @cached_property
    def across(self) -> Vec3:
        return cross(self.axis, self.side)

    @cached_property
    def inner(self) -> tuple[tuple[float, float], ...]:
        """The line of its inner face."""
        out, last = [], len(self.line) - 1
        for k, (h, r) in enumerate(self.line):
            ways = []
            for a, b in ((k - 1, k), (k, k + 1)):
                if 0 <= a and b <= last:
                    dh, dr = self.line[b][0] - self.line[a][0], self.line[b][1] - self.line[a][1]
                    ways.append((-dr / math.hypot(dh, dr), dh / math.hypot(dh, dr)))
            nh, nr = (sum(w[i] for w in ways) for i in (0, 1))
            size = math.hypot(nh, nr)
            if r <= 0:
                out.append((h - math.copysign(self.wall, nh), 0.0))
                continue
            reach = self.wall / max(0.6, (nh * ways[0][0] + nr * ways[0][1]) / size)
            out.append((h - nh / size * reach, max(r - nr / size * reach, 0.0005)))
        return tuple(out)

    @cached_property
    def loop(self) -> tuple[tuple[float, float], ...]:
        """(radius, height) round the section of its wall; past the axis where it is closed, so that the wall goes on there."""
        out = [(r, h) for h, r in self.line]
        back = [(r, h) for h, r in self.inner[::-1]]
        for one, other in ((out, back), (back, out)):       # its far end, then its first
            if one[-1][0] <= 0:
                one.append((-0.02, one[-1][1]))
                other.insert(0, (-0.02, other[0][1]))
        return tuple(out + back)

    @cached_property
    def _angles(self) -> list[float]:
        return [math.atan2(v, u) % (2 * math.pi) for u, v in self.outline]

    def radius(self, u: float, v: float) -> float:
        """How far out a place is, as if the shell were round."""
        far = math.hypot(u, v)
        if far < 1e-9:
            return 0.0
        a, n = math.atan2(v, u) % (2 * math.pi), len(self.outline)
        k = bisect_right(self._angles, a) - 1
        (px, py), (qx, qy) = self.outline[k], self.outline[(k + 1) % n]
        x, y = u / far, v / far
        dx, dy = qx - px, qy - py
        turn = x * dy - y * dx
        out = (px * dy - py * dx) / turn
        fold = 0.0
        if self.pleat:
            t = ((px * y - py * x) / turn)
            fold = self.pleat * (t if k % 2 == 0 else 1.0 - t)
        return far / out + fold

    def depth(self, p: Vec3, close: bool = False) -> float:
        d = sub(p, self.origin)
        h = dot(d, self.axis)
        low, high = self._reach
        if h < low - TOUCH or h > high + TOUCH:
            return -1.0 if close else min(h - low, high - h)
        r = self.radius(dot(d, self.side), dot(d, self.across))
        if close and r > self._widest + 0.01:
            return -1.0
        return depth_inside((r, h), self.loop)

    @cached_property
    def _reach(self) -> tuple[float, float]:
        heights = [h for _, h in self.loop]
        return min(heights), max(heights)

    @cached_property
    def _widest(self) -> float:
        return max(r for r, _ in self.loop)

    @cached_property
    def narrowest(self) -> float:
        """How near its outline's sides come to its axis, 1 for a round one."""
        sides = zip(self.outline, (*self.outline[1:], self.outline[0]))
        return min(abs(p[0] * q[1] - p[1] * q[0]) / math.dist(p, q) for p, q in sides)

    def inside(self, h: float) -> float:
        """The radius of its inner face at a height."""
        for (a, r), (b, s) in zip(self.inner, self.inner[1:]):
            if min(a, b) - 1e-9 <= h <= max(a, b) + 1e-9 and abs(b - a) > 1e-9:
                return r + (s - r) * (h - a) / (b - a)
        near = min(self.inner, key=lambda p: abs(p[0] - h))
        return near[1]

    def ring(self, h: float, r: float) -> list[Vec3]:
        """Its outline at a height, of a radius."""
        middle = add(self.origin, scale(self.axis, h))
        out = []
        for k, (u, v) in enumerate(self.outline):
            q = r - (self.pleat if k % 2 else 0.0) if r > self.pleat else r
            out.append(add(middle, add(scale(self.side, u * q), scale(self.across, v * q))))
        return out

    @cached_property
    def samples(self) -> tuple[Vec3, ...]:
        return tuple(p for h, r in (*self.line, *self.inner) for p in self.ring(h, r))

    @cached_property
    def box(self) -> Box:
        return box_of(self.samples)

    def hoop(self, name: str, h: float, wire: float) -> Bar:
        """A ring of wire inside it, at a height."""
        r = self.inside(h) - (wire / 2 - 0.0004) / self.narrowest - self.pleat
        middle = add(self.origin, scale(self.axis, h))
        path = tuple(add(middle, add(scale(self.side, u * r), scale(self.across, v * r))) for u, v in self.outline)
        return Bar(name, "frame", path, wire, wire, self.axis, (rests(self.name, 0.0032),), closed=True, sides=6)


def shell_mesh(shell: Shell, detail: Detail = FULL, angle: float = HARD) -> Mesh:
    """Closed, its faces outward. UVs in metres, V along its line. At a coarser level it has fewer sides and fewer rings, and is without pleats
    that are too small to be made."""
    if detail.slack:
        return _fewer(shell, detail, angle)
    return _skin(shell, shell.line, shell.inner)


def _fewer(shell: Shell, detail: Detail, angle: float) -> Mesh:
    """No side or ring of its outer face comes in by more than a share of its wall, `DRAWN` for each: a ring of wire rests in that (`hoop`), at a
    level of its own, and would come out through it."""
    n, room = len(shell.outline), DRAWN * shell.wall
    if 0 < shell.pleat <= detail.slack:         # as wide as its pleats are in the middle
        half = shell.pleat / 2
        shell = replace(shell, line=tuple((h, r - half if r > half else r) for h, r in shell.line), pleat=0.0)
    rows = kept_along([[(h, r, 0.0), (g, s, 0.0)] for (h, r), (g, s) in zip(shell.line, shell.inner)], detail.at_most(min(detail.slack / 2, room)))     # the same of its two faces, and near enough to keep their light
    line, inner = [shell.line[k] for k in rows], [shell.inner[k] for k in rows]
    if not shell.pleat:
        widest = max(r for _, r in line)
        if n >= ROUND:              # a round or an oval one is cut afresh, as wide as it was in the middle of its sides, or nearly
            sides, deep = sides_of(widest, n, detail), max(v for _, v in shell.outline)
            wide = max(widened(sides), (1.0 - room / widest) / math.cos(math.pi / sides))
            return _skin(replace(shell, outline=tuple(ellipse(wide, deep * wide, sides))), line, inner, range(sides))
        keep = kept_round([[(widest * u, widest * v, 0.0)] for u, v in shell.outline], detail.at_most(room))
        flat = [(u, v, 0.0) for u, v in shell.outline]
        round_at = softened(flat, keep, angle)
        shell = replace(shell, outline=tuple(shell.outline[k] for k in keep))
    else:
        round_at = []
    return _skin(shell, line, inner, round_at)


def _skin(shell: Shell, line: Line, inner: Line, round_at: Sequence[int] = ()) -> Mesh:
    """The mesh of the two faces of a wall, whose sides `round_at` shade soft where they meet."""
    n = len(shell.outline)
    second = shell.role + (" 2" if shell.lined else "")
    rows = [(h, r, shell.role) for h, r in line] + [(h, r, second) for h, r in inner[::-1]]
    mb, uvs, walk = MeshBuilder(), [], [0.0]
    rings = [[mb.vert(add(shell.origin, scale(shell.axis, h)))] * n if r <= 0 else mb.ring(shell.ring(h, r)) for h, r, _ in rows]
    for (h, r, _), (g, s, _) in zip(rows, (*rows[1:], rows[0])):
        walk.append(walk[-1] + math.hypot(g - h, s - r))
    middle = len(line) - 1
    for k, (h, r, role) in enumerate(rows):
        j = (k + 1) % len(rows)
        if r <= 0 and rows[j][1] <= 0:
            continue                            # both faces end on the axis there
        role = second if middle < k < len(rows) - 1 else shell.role
        size = 2 * math.pi * (r + rows[j][1]) / 2 / n
        for s in range(n):
            t = (s + 1) % n
            quad = ((rings[k][s], (s * size, walk[k])), (rings[k][t], ((s + 1) * size, walk[k])),
                    (rings[j][t], ((s + 1) * size, walk[k + 1])), (rings[j][s], (s * size, walk[k + 1])))
            kept = [c for i, c in enumerate(quad) if c[0] != quad[i - 1][0]]
            mb.face([i for i, _ in kept], role)
            uvs.append(tuple(uv for _, uv in kept))
    soft = tuple((one[s], two[s]) for one, two in zip(rings, (*rings[1:], rings[0])) for s in round_at if one[s] != two[s])
    return outward(replace(mb.mesh(), uvs=tuple(uvs), soft=soft))


def solid_of(part: Shape | Shell, detail: Detail = FULL, angle: float = HARD) -> list[Mesh]:
    """The closed meshes of any part of a lamp."""
    if lost(part, detail):
        return []
    return [shell_mesh(part, detail, angle)] if isinstance(part, Shell) else part_mesh(part, detail, angle)
