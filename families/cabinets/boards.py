"""Boards, and the assembly they are housed in. Pure Python.

A board is a `Slab` told by its two corners and the axis its thickness runs along. Boards of a case go `HOUSED` into each
other, as a shelf does in its side, so no light shows between them; `Assembly.house` writes those joints down from where
the boards are, and the rules then hold them.
"""
import math
from collections.abc import Sequence
from dataclasses import dataclass, replace

from core.furniture.parts import Bar, Shape, Slab, rests
from core.mesh import Vec2, Vec3

HOUSED = 0.001          # how far one board goes into the next, m
HOLD = 0.002            # and the most a rule lets it
LAPPED = 4e-4          # two that touch do so over more than this both ways, m
EDGE = 0.0015           # the bevel of a board's edges, m
SAMPLED = 0.045         # between two samples of a board, m
AXES = {"x": ((0.0, 1.0, 0.0), (0.0, 0.0, 1.0)), "y": ((1.0, 0.0, 0.0), (0.0, 0.0, 1.0)), "z": ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0))}
ACROSS = {"x": (1, 2), "y": (0, 2), "z": (0, 1)}        # the two axes of a board's face, by that of its thickness


def shaped(name: str, role: str, thin: str, low: float, high: float, outline: Sequence[Vec2], edge: float = EDGE, grain: str = "x",
           rim: int = 1, joins: tuple = ()) -> Slab:
    """A board of any outline, given in the two other axes as they stand in the world. Its thickness runs along
    `thin` from `low` to `high`, its grain along `grain`, both axes of the world."""
    turn = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(outline, (*outline[1:], outline[0])))
    outline = tuple(outline) if turn > 0 else tuple(outline[::-1])
    a, b = ((min(c) + max(c)) / 2 for c in zip(*outline))
    one, two = ACROSS[thin]
    origin = [0.0, 0.0, 0.0]
    origin[one], origin[two] = a, b
    axis = "xyz".index(thin)
    origin[axis] = high if thin == "y" else low         # x cross z looks to the front
    x, y = AXES[thin]
    along = "z" if grain == thin else "x" if "xyz".index(grain) == one else "y"
    return Slab(name, role, tuple(origin), x, y, tuple((u - a, v - b) for u, v in outline), high - low, joins, edge,
                grain=along, grid=SAMPLED, rim=rim)


def board(name: str, role: str, lo: Vec3, hi: Vec3, thin: str, edge: float = EDGE, grain: str = "x", rim: int = 1,
          joins: tuple = ()) -> Slab:
    one, two = ACROSS[thin]
    axis = "xyz".index(thin)
    outline = ((lo[one], lo[two]), (hi[one], lo[two]), (hi[one], hi[two]), (lo[one], hi[two]))
    return shaped(name, role, thin, lo[axis], hi[axis], outline, edge, grain, rim, joins)


def corners(part: Slab) -> tuple[Vec3, Vec3]:
    """The box of a board that stands square to the axes."""
    places = [part.place(u, v, w) for u, v in part.outline for w in (0.0, part.thick)]
    return tuple(map(min, zip(*places))), tuple(map(max, zip(*places)))


@dataclass(frozen=True)
class Shelf:
    """Where things are put: a rectangle that lies wholly on a board."""

    cell: str
    x0: float
    x1: float
    y0: float
    y1: float
    z: float
    clear: float | None             # up to what is over it; None for the open air


class Assembly:
    """The parts of a piece as they are put together."""

    def __init__(self) -> None:
        self.parts: list[Shape] = []
        self._boxes: dict[str, tuple[Vec3, Vec3]] = {}

    def add(self, *parts: Shape) -> None:
        self.parts += parts

    def house(self, part: Slab, into: Sequence[Shape] | None = None, limit: float = HOLD, solid: bool = True) -> Slab:
        """Adds a board, joined to every board so far that it touches, or to those of `into`. One that is not
        `solid`, a frame of an odd outline, is not looked for by those that follow."""
        box = corners(part)
        near = self._boxes if into is None else {p.name: corners(p) for p in into}
        touched = [name for name, other in near.items() if all(box[0][k] <= other[1][k] + 1e-6 and other[0][k] <= box[1][k] + 1e-6 for k in range(3))
                   and sum(box[0][k] < other[1][k] - LAPPED and other[0][k] < box[1][k] - LAPPED for k in range(3)) > 1]
        held = {j.to for j in part.joins}
        part = replace(part, joins=(*part.joins, *(rests(name, limit) for name in touched if name not in held)))
        self.parts.append(part)
        if solid:
            self._boxes[part.name] = box
        return part


def chamfered(outline: Sequence[Vec2], by: float = EDGE) -> tuple[Vec2, ...]:
    """An outline with its square corners taken off."""
    out = []
    for k, b in enumerate(outline):
        a, c = outline[k - 1], outline[(k + 1) % len(outline)]
        one, two = math.dist(a, b), math.dist(b, c)
        turn = ((b[0] - a[0]) * (c[0] - b[0]) + (b[1] - a[1]) * (c[1] - b[1])) / (one * two)
        if abs(turn) > 0.5 or min(one, two) < 3 * by:
            out.append(b)
            continue
        out += [(b[0] + (a[0] - b[0]) * by / one, b[1] + (a[1] - b[1]) * by / one), (b[0] + (c[0] - b[0]) * by / two, b[1] + (c[1] - b[1]) * by / two)]
    return tuple(out)


def round_bar(name: str, role: str, path: Sequence[Vec3], thick: float, joins: tuple = (), **more) -> Bar:
    return Bar(name, role, tuple(path), thick, thick, None, joins, True, **more)
