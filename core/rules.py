"""What the rules that say an asset is good are written with. Pure Python.

A rule is a plain function that gives the first `Problem` it finds, or None. A family's rules read
its plan and stand in its own `rules` module; `core/built.py` holds the ones on the built objects,
which are the same for every family. `Validation` is what a family tells the command line
(`validate`, tools/contract.py).
"""
from bisect import bisect_left, bisect_right
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import NamedTuple

from .mesh import Vec3

Vec2 = tuple[float, float]
Box = tuple[Vec3, Vec3]         # the lowest and the highest corner
Range = tuple[float, float]


class Problem(NamedTuple):
    """Why an asset is refused."""

    part: str       # what is wrong: a part, an object, a measure
    rule: str       # what it breaks, in the same words whatever the asset
    detail: str     # where, and by how much

    def __str__(self) -> str:
        return f"{self.part}: {self.rule}: {self.detail}"


@dataclass(frozen=True)
class Validation:
    """What a family says of one asset, from its plan alone."""

    kind: str                           # the sidecar's
    problem: Problem | None             # the first of the family's own rules that the plan breaks
    size: tuple[Range, Range, Range]    # the least and the most it may measure along X, Y and Z, m
    open: Mapping[str, str] = field(default_factory=dict)
    #                                     object -> why its mesh is not a closed one; any other is
    below: float = 0.0                  # how far under z = 0 it may reach, m: a potted plant stands on its soil, and hangs over the pot


# ---------- shared tests ------------------------------------------------------

def bound(boxes: Iterable[Box]) -> Box:
    """The box round several."""
    lows, highs = zip(*boxes)
    return tuple(map(min, zip(*lows))), tuple(map(max, zip(*highs)))


def box_of(points: Iterable[Vec3]) -> Box:
    """The box round some points."""
    xs, ys, zs = zip(*points)
    return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))


def boxes_meet(a: Box, b: Box, by: float) -> bool:
    """Whether two boxes, flat ones included, go into each other by more than `by` along every
    axis; a negative one is how far apart they may be."""
    (ax, ay, az), (aX, aY, aZ) = a
    (bx, by_, bz), (bX, bY, bZ) = b
    return (ax < bX - by and bx < aX - by and az < bZ - by and bz < aZ - by
            and ay < bY - by and by_ < aY - by)


def unheld(held: Iterable[Box], loose: Sequence[Box], by: float) -> list[Box]:
    """Which of the `loose` boxes float: they meet none of the `held` ones, not even through each
    other. `by` is `boxes_meet`'s."""
    new, left = list(held), list(loose)
    while new and left:         # each round against what the round before held, near in height
        new.sort(key=lambda b: b[0][2])
        lows, tallest = [b[0][2] for b in new], max(b[1][2] - b[0][2] for b in new)
        found, still = [], []
        for box in left:
            near = new[bisect_left(lows, box[0][2] + by - tallest):bisect_right(lows, box[1][2] - by)]
            (found if any(boxes_meet(box, h, by) for h in near) else still).append(box)
        new, left = found, still
    return left


def depth_inside(p: Sequence[float], outline: Sequence[Vec2]) -> float:
    """Metres from a point to the nearest edge of a closed outline, negative outside it."""
    x, y = p[0], p[1]
    inside, nearest = False, 1e18
    ax, ay = outline[-1]
    for bx, by in outline:
        dx, dy = bx - ax, by - ay
        t = min(1.0, max(0.0, ((x - ax) * dx + (y - ay) * dy) / max(dx * dx + dy * dy, 1e-12)))
        nearest = min(nearest, (ax + t * dx - x) ** 2 + (ay + t * dy - y) ** 2)
        if (ay > y) != (by > y) and x < ax + (y - ay) / dy * dx:
            inside = not inside
        ax, ay = bx, by
    return nearest ** 0.5 if inside else -nearest ** 0.5
