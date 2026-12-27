"""What is turned round a line, wherever it points. Pure Python."""
import math
from collections.abc import Sequence
from typing import NamedTuple

from core.furniture.lines import curved
from core.furniture.parts import Bar, Joint
from core.mesh import Vec3, add, cross, norm, scale, sub

Line = Sequence[tuple[float, float]]        # (how far along, radius)
BACK = 2e-3             # and a line that turns back by more than this has no room for what is on it
LEAST = 2e-4            # between two points of a line, m: a step in a turned part is this steep


class Way(NamedTuple):
    """A place, the direction that what stands there points, and one square to it."""

    at: Vec3
    along: Vec3
    side: Vec3 = (1.0, 0.0, 0.0)

    @property
    def across(self) -> Vec3:
        return cross(self.along, self.side)

    def point(self, h: float, u: float = 0.0, v: float = 0.0) -> Vec3:
        return add(self.at, add(scale(self.along, h), add(scale(self.side, u), scale(self.across, v))))

    def on(self, h: float) -> "Way":
        return self._replace(at=self.point(h))


UP, DOWN = Way((0.0, 0.0, 0.0), (0.0, 0.0, 1.0)), Way((0.0, 0.0, 0.0), (0.0, 0.0, -1.0))


def leaning(at: Vec3, along: Vec3) -> Way:
    """A way along any direction, its side as level as it can be."""
    along = norm(along)
    side = cross(along, (0.0, 0.0, 1.0))
    if math.hypot(*side) < 1e-6:
        return Way(at, along)
    return Way(at, along, norm(side))


def spun(name: str, role: str, way: Way, line: Line, joins: tuple[Joint, ...] = (), sides: int = 24, solid: bool = False,
         eased: float = 0.0) -> Bar:
    """A round part turned to a line, from its foot on; `eased` takes the edges of its two ends off."""
    points = list(line)
    if eased:
        (h0, r0), (h1, r1) = points[0], points[-1]
        points[:1] = [(h0, r0 - eased), (h0 + 0.3 * eased, r0 - 0.3 * eased), (h0 + eased, r0)]
        points[-1:] = [(h1 - eased, r1), (h1 - 0.3 * eased, r1 - 0.3 * eased), (h1, r1 - eased)]
    out = [points[0]]
    for h, r in points[1:]:
        if h < out[-1][0] - BACK:
            raise ValueError(f"{name}: its line turns back at {h:.4f} m, from {out[-1][0]:.4f}")
        if h < out[-1][0] + LEAST and abs(r - out[-1][1]) < 1e-6:
            continue
        out.append((max(h, out[-1][0] + LEAST), r))
    widest = max(r for _, r in out)
    return Bar(name, role, tuple(way.point(h) for h, _ in out), 2 * widest, 2 * widest, way.side, joins,
               sizes=tuple(r / widest for _, r in out), sides=sides, solid=solid)


def soft(line: Line, steps: int = 4) -> list[tuple[float, float]]:
    """A smooth line through some points; it never turns back along the way."""
    points = curved([(r, 0.0, h) for h, r in line], steps)
    out = [(points[0][2], points[0][0])]
    for r, _, h in points[1:]:
        if h > out[-1][0] + LEAST:
            out.append((h, max(r, 0.001)))
    return out


def wire(name: str, points: Sequence[Vec3], thick: float, joins: tuple[Joint, ...] = (), role: str = "frame", sides: int = 6,
         up: Vec3 | None = None, **more) -> Bar:
    """A round rod or a tube along a line."""
    return Bar(name, role, tuple(points), thick, thick, up, joins, sides=sides, **more)


def upright_to(a: Vec3, b: Vec3) -> Vec3:
    """A direction square to a line, as near to upright as can be."""
    way = norm(sub(b, a))
    return norm(cross(cross(way, (0.0, 0.0, 1.0)), way)) if abs(way[2]) < 0.999 else (1.0, 0.0, 0.0)
