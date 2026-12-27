"""The supports that carry a piece from the middle or from two ends: what is turned round one axis, the star of arms a column stands
on, crossed bars and a sawhorse's legs. Pure Python.

Each function makes one shape. Its proportions, its joints and its names are the caller's, and so is what is drawn from a stream.
"""
import math
from collections.abc import Sequence

from core.mesh import Vec2, Vec3, add, scale

from .lines import Profile, at_height
from .members import SHAPES, leg
from .parts import FIRST, LAST, Bar, Joint, rests, sunk

UP = (0.0, 0.0, 1.0)


def spun(name: str, line: Sequence[tuple[float, float]], joins: tuple[Joint, ...], sides: int, level: tuple[str, ...] = ()) -> Bar:
    """A round part that stands on the axis, turned to a line of (height, radius) from the bottom up: a column, a hub, a foot and its
    column in one."""
    widest = max(r for _, r in line)
    return Bar(name, "frame", tuple((0.0, 0.0, z) for z, _ in line), 2 * widest, 2 * widest, (0.0, 1.0, 0.0), joins,
               sizes=tuple(r / widest for _, r in line), sides=sides, level=level)


def flared(z: float, rise: float, r: float, more: float, bend: tuple[float, float], shares: Sequence[float]) -> list[tuple[float, float]]:
    """The part of such a line where a broad foot runs up into its column: from `more` wider than the radius `r` at the height `z`,
    in to `r`, `rise` higher. `bend` is how late it rises and how soon it comes in, and `shares` where its points are."""
    return [(z + rise * t ** bend[0], r + more * (1 - t) ** bend[1]) for t in shares]


def ways(count: int, start: float) -> list[Vec2]:
    """Which way each of `count` arms points, evenly round the axis, the first at the angle `start` from +X."""
    turns = [2 * math.pi * k / count + start for k in range(count)]
    return [(math.cos(a), math.sin(a)) for a in turns]


def star(name: str, out: Sequence[Vec2], line: Sequence[tuple[float, float]], section: tuple[float, float], sizes: tuple[float, ...],
         held: Joint, edge: float = 0.003, solid: bool = False) -> list[Bar]:
    """A flat arm each way of `out`, from the column that holds it to its tip: `line` is its (distance from the axis, height), the
    first far enough out for the arms to clear each other, and `sizes` its section's scale at each point. What it stands on is
    another part, under each tip: `glides`, or a caster."""
    return [Bar(f"{name} {k}", "frame", tuple((x * d, y * d, z) for d, z in line), *section, UP, (held,), False, sizes, eased=(LAST,),
                edge=edge, solid=solid) for k, (x, y) in enumerate(out)]


def glides(arms: Sequence[Bar], out: Sequence[Vec2], distance: float, thick: float, tall: float) -> list[Bar]:
    """A round foot of rubber under each arm of a star, `distance` from the axis, its head in the arm."""
    feet: list[Vec3] = [(x * distance, y * distance, 0.0) for x, y in out]
    return [Bar(f"glide {k}", "feet", (at, add(at, scale(UP, tall))), thick, thick, (0.0, 1.0, 0.0), (sunk(arm.name, LAST),), level=(FIRST,))
            for k, (arm, at) in enumerate(zip(arms, feet))]


def crossed(name: str, xs: Vec2, foot: float, head: float, top: float, section: Vec2, held: tuple[Joint, Joint], edge: float,
            solid: bool = False) -> list[Bar]:
    """Two flat bars that cross as seen from the side, at the two `xs`, against each other: the first from the floor `foot` before the
    middle up to `head` behind it, at the height `top`, and the second the other way. `held` is what holds the head of each, and
    `section` (deep, thin)."""
    return [Bar(f"{name} {n}", "frame", ((x, -lean * foot, 0.0), (x, lean * head, top)), *section, (1.0, 0.0, 0.0),
                (joint, *((rests(f"{name} 0"),) if n else ())), False, level=(FIRST,), edge=edge, solid=solid)
            for n, (x, lean, joint) in enumerate(zip(xs, (1, -1), held))]


def crossing(foot: float, head: float, top: float) -> float:
    """The height at which two such bars cross."""
    return top * foot / (foot + head)


def sawhorse(names: tuple[str, str, str], xs: Vec2, foot: float, head: float, top: float, thick: float, held: Joint, tied: float,
             section: Vec2, joins: tuple[Joint, ...] = ()) -> tuple[Bar, Bar, Bar]:
    """Two square legs that lean together, one from `foot` before the middle and one from as far behind it, up to `head` from it at the
    height `top`; and the bar that ties them at the height `tied`, its section (thin, tall). `names` are of the front leg, the rear
    one and the tie; `xs` where the feet and the heads stand; `held` holds the heads, and `joins` is what else the tie rests on."""
    square: Profile = SHAPES["square"]
    front, rear = (leg(name, (xs[0], y * foot, 0.0), (xs[1], y * head, top), thick, square, (held,), True) for name, y in zip(names, (-1, 1)))
    return front, rear, Bar(names[2], "frame", (at_height(front.path, tied), at_height(rear.path, tied)), *section, UP,
                            (sunk(front.name, FIRST), sunk(rear.name, LAST), *joins), False)
