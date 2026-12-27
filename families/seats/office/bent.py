"""Padding, panels and nets that follow a curve, and the `Spine` that the back of an office chair lies on. Pure Python.

A `Bent` part is a soft one whose two faces are carried by a line along one of its axes: the small of a back that stands out, the front of a
seat that falls away. It curls across that line too.
"""
import math
from collections.abc import Sequence
from dataclasses import dataclass, replace

from core.furniture.parts import Joint
from core.furniture.soft import Folds, Quilt, Soft, bowed, smooth, squared
from core.mesh import Vec2, Vec3, add, lerp, norm, scale, sub

X: Vec3 = (1.0, 0.0, 0.0)
Line = tuple[tuple[float, float], ...]      # (place along, how far out there), the places rising


def read(line: Line, t: float) -> float:
    """A line at a place: level at each of its points, and at the height of its ends past them."""
    if not line:
        return 0.0
    if t <= line[0][0]:
        return line[0][1]
    for (a, one), (b, two) in zip(line, line[1:]):
        if t < b:
            return one + (two - one) * smooth((t - a) / (b - a))
    return line[-1][1]


@dataclass(frozen=True)
class _Bent:
    bend: Line = ()                 # how far both faces are carried out along v
    curl: float = 0.0               # and how much more away from the middle of u, 1/m
    fall: Vec2 = (0.0, 0.0)         # past a place of v, toward its lower end: they fall by so much at that end, faster and faster
    along: int = 1                  # 0: the line runs along u instead, and it curls along v

    def carried(self, u: float, v: float) -> float:
        a, b = (u, v) if self.along else (v, u)
        out, (start, drop) = read(self.bend, b) + self.curl * a * a, self.fall
        if drop and b < start:
            out -= drop * ((start - b) / (start + self.half[self.along])) ** 2
        return out

    @property
    def flat(self):
        """It as it was before it was bent, which the rule on folds looks at."""
        return replace(self, bend=(), curl=0.0, fall=(0.0, 0.0))


@dataclass(frozen=True)
class BentSoft(_Bent, Soft):
    """A bent cushion, shell or net. `wide` is the outline's width by v, as shares of the widest, which its crown follows."""

    wide: Line = ()

    def share(self, u: float, v: float) -> float:
        return super().share(u / read(self.wide, v), v) if self.wide else super().share(u, v)

    def faces_at(self, u: float, v: float) -> tuple[float, float]:
        out = self.carried(u, v)
        low, high = super().faces_at(u, v)
        return low + out, high + out


@dataclass(frozen=True)
class BentQuilt(_Bent, Quilt):
    """A bent panel, tufted or in ribs. Only its top is bent: its flat underside lies hidden in the padding it is on."""

    def faces_at(self, u: float, v: float) -> tuple[float, float]:
        low, high = super().faces_at(u, v)
        return low, high + self.carried(u, v)


SHARES: dict[str, Line] = {         # how wide a back is up its height, from -0.5 to 0.5, as shares of the widest
    "square": ((-0.5, 0.94), (0.0, 1.0), (0.5, 0.97)),
    "tapered": ((-0.5, 1.0), (-0.1, 1.0), (0.5, 0.78)),
    "broad": ((-0.5, 0.72), (0.25, 1.0), (0.5, 0.98)),
    "waisted": ((-0.5, 0.93), (-0.22, 0.80), (0.28, 1.0), (0.5, 0.94)),
    "rounded": ((-0.5, 0.88), (-0.1, 1.0), (0.5, 0.70)),
}
CORNERS: dict[str, tuple[float, float]] = {"square": (0.05, 0.0), "tapered": (0.06, 0.012), "broad": (0.07, 0.016), "waisted": (0.065, 0.016), "rounded": (0.10, 0.03)}


@dataclass(frozen=True)
class Spine:
    """The surface a back lies on. A place of it is (u, s, w): to the right as one sees it from the front, up along the lean from the level of
    the seat's top, and out of it toward whoever sits there."""

    y: float                # of its foot
    z: float                # the seat's top
    lean: float             # radians
    bend: Line              # along s
    curl: float
    shape: str
    half: float             # half its width, at the widest
    low: float              # where the back starts and ends, along s
    high: float

    @property
    def up(self) -> Vec3:
        return (0.0, math.sin(self.lean), math.cos(self.lean))

    @property
    def front(self) -> Vec3:
        return (0.0, -math.cos(self.lean), math.sin(self.lean))

    @property
    def middle(self) -> float:
        return (self.low + self.high) / 2

    @property
    def tall(self) -> float:
        return self.high - self.low

    def at(self, u: float, s: float, w: float = 0.0) -> Vec3:
        w += read(self.bend, s) + self.curl * u * u
        return add((u, self.y, self.z), add(scale(self.up, s), scale(self.front, w)))

    def level(self, z: float) -> float:
        """The s at which it is at a height, less its bend."""
        return (z - self.z) / math.cos(self.lean)

    def facing(self, u: float, s: float) -> Vec3:
        """Square to it, to the front."""
        e = 1e-3
        a, b = norm(sub(self.at(u + e, s), self.at(u - e, s))), norm(sub(self.at(u, s + e), self.at(u, s - e)))
        return norm((a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]))

    def reach(self, s: float) -> float:
        """Half its width at a place."""
        return self.half * read(SHARES[self.shape], (s - self.middle) / self.tall)

    def rim(self, side: int, s: float) -> Vec3:
        """The middle of a frame that is bent to its outline, at a place of its left (-1) or its right side: on the straight between two
        points of it."""
        outline, _ = self.outline()
        for (a, b), (c, d) in zip(outline, outline[1:]):
            if side * a > 0 and side * c > 0 and min(b, d) <= s - self.middle < max(b, d):
                return lerp(self.at(a, self.middle + b), self.at(c, self.middle + d), (s - self.middle - b) / (d - b))
        raise ValueError(f"the side of the back has no place at {s:.3f}")

    @property
    def least(self) -> float:
        """How far out it is where it is the least."""
        return min(out for _, out in self.bend)

    def outline(self, smaller: float = 0.0) -> tuple[tuple[Vec2, ...], tuple[int, int]]:
        """That of the back, or one `smaller` all round, about the middle of it; and the grid that fits in it."""
        corner, bow = CORNERS[self.shape]
        wide, tall = 2 * (self.half - smaller), self.tall - 2 * smaller
        flat = bowed(wide, tall, max(0.03, corner - 0.5 * smaller), (0.0, -bow))
        return tuple((u * read(SHARES[self.shape], v / self.tall), v) for u, v in flat), squared(flat)

    def soft(self, name: str, role: str, out: float, thick: float, joins: tuple[Joint, ...], smaller: float = 0.0, **more) -> BentSoft:
        """A part in the back's outline, its rear face `out` of the surface."""
        outline, grid = self.outline(smaller)
        return BentSoft(name, role, add((0.0, self.y, self.z), add(scale(self.up, self.middle), scale(self.front, out))), X, self.up, outline, thick, joins,
                        bend=self.along(self.middle), curl=self.curl, grid=grid, wide=tuple((t * self.tall, f) for t, f in SHARES[self.shape]), **more)

    def along(self, s: float) -> Line:
        """Its bend as seen from a place of it."""
        return tuple((a - s, out) for a, out in self.bend)

    def patch(self, name: str, role: str, u: float, s: float, out: float, wide: float, tall: float, thick: float, corner: float, joins: tuple[Joint, ...],
              follow: bool = True, **more) -> BentSoft:
        """A pad of its own size on it, that follows its bend, or, short, lies along it."""
        origin, up = add((u, self.y, self.z), add(scale(self.up, s), scale(self.front, out))), self.up
        bend: Line = self.along(s)
        if not follow:
            up = norm(sub(self.at(0.0, s + tall / 3), self.at(0.0, s - tall / 3)))
            origin, bend = add(self.at(0.0, s), scale((0.0, -up[2], up[1]), out)), ()
        flat = bowed(wide, tall, corner, (0.0, -0.003))
        return BentSoft(name, role, origin, X, up, flat, thick, joins, bend=bend, curl=self.curl, grid=squared(flat), **more)


THIN = Folds()          # of what is no cloth


def narrowed(outline: Sequence[Vec2], share: float, depth: float) -> tuple[Vec2, ...]:
    """A seat's outline, its rear `share` narrower than its front."""
    return tuple((u * (1.0 - share * (v / depth + 0.5)), v) for u, v in outline)
