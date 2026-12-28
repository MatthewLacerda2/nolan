"""What a coarser level leaves out of a part: the rules that `solids.py` and `soft_solids.py` share, each for a kind of thing. Pure Python.

A `Detail` with a slack (core/levels.py) says how small a thing is still made. A thing smaller than that goes, a round has as many sides
as keep it round, and of a surface laid out in lines (a leg's sections, a cushion's columns) those stay that make a difference, so that what
is left are places of the full one. With no slack nothing here leaves anything out.
"""
import math
from collections.abc import Iterable, Sequence

from core.mesh import Detail, Vec2, Vec3, dot, ellipse, norm, sub

from .parts import Part

HARD: float = math.radians(50)  # an edge that turns more than this is shaded hard, where a family says no other
ROUNDED: int = 2                # sides of a round that shades hard at full detail, for each one left
EASED: float = 0.42             # how far a corner that is rounded over stands in from a sharp one / the radius
SOFTER: float = 2.5             # how much more than the slack a fold in a soft face may leave it off its place: it is seen by its light alone
RUN: float = 10.0               # a flat run is this many times as long as the slack, ..
BESIDE: float = 4.0             # .. and this many times as long as what it ends at

Line = Sequence[Vec3]           # the places of a surface that go or stay together


def gone(edge: float, detail: Detail) -> bool:
    """Whether a broken or rounded edge of this radius is made sharp."""
    return 0.0 < detail.slack >= EASED * edge


def lost(part: Part, detail: Detail) -> bool:
    """Whether all of a part is smaller than what is still made."""
    return detail.slack > 0.0 and max(b - a for a, b in zip(*part.box)) <= 2 * detail.slack


def sides_of(radius: float, sides: int, detail: Detail) -> int:
    """How many sides a round of this radius has that has `sides` at full detail."""
    if not detail.slack:
        return detail.turn(sides)
    enough = math.pi / math.acos(1.0 - detail.slack / 2 / radius) if radius > detail.slack else 3
    return max(4 if radius > detail.slack else 3, min(detail.turn(sides), math.ceil(enough)))


def steps_of(radius: float, steps: int, detail: Detail) -> int:
    """How many steps a quarter round of this radius has that has `steps` at full detail."""
    if not detail.slack:
        return detail.steps(steps)
    return next((n for n in range(1, steps) if radius * (1.0 - math.cos(math.pi / 4 / n)) <= detail.slack / 2), steps)


def section_of(a: float, b: float, sides: int, detail: Detail, angle: float, size: float = 1.0) -> tuple[list[Vec2], bool]:
    """(the section of a round rod of half-sizes (a, b), whether its sides shade soft). `size` is how much larger it gets along its line. One
    whose few sides shade hard at full detail, as they turn by more than `angle`, is a prism of every
    other one of them, or as it was where only some do."""
    if not detail.slack:
        return ellipse(a, b, sides, detail), False
    full = [(*p, 0.0) for p in ellipse(a, b, sides)]
    turns = [_turn(full, k) > angle for k in range(sides)]
    if any(turns) and (not all(turns) or sides % ROUNDED):
        return ellipse(a, b, sides), False
    if any(turns):
        left = sides // ROUNDED
        more, start = widened(left), 1.5 * math.pi / left
        return [(more * a * math.cos(start + 2 * math.pi * k / left), more * b * math.sin(start + 2 * math.pi * k / left)) for k in range(left)], False
    left = sides_of(max(a, b) * size, sides, detail)
    return ellipse(widened(left) * a, widened(left) * b, left), True


def widened(sides: int) -> float:
    """How much larger a round of so few sides is drawn, for it to look as thick as the round one."""
    return math.pi / (sides * math.sin(math.pi / sides))


def eased(line: Line) -> Line:
    """A line over a soft face as `kept_along` and `kept_round` are to see it: with its folds smaller by `SOFTER`."""
    return [(x / SOFTER, y / SOFTER, z / SOFTER) for x, y, z in line]


# ---------- which lines stay --------------------------------------------------

def kept_along(lines: Sequence[Line], detail: Detail, fixed: Iterable[int] = ()) -> list[int]:
    """Which of the lines that a surface runs through it keeps, by their places: its ends, those `fixed`, and what makes a difference."""
    if not detail.slack:
        return list(range(len(lines)))
    fixed = set(fixed)
    return detail.kept(lines, fixed | _run_ends(lines, detail, fixed, False))


def kept_round(lines: Sequence[Line], detail: Detail) -> list[int]:
    """The same of a surface that closes on itself: four or more, those that reach the furthest each way among them."""
    n = len(lines)
    if not detail.slack or n < 5:
        return list(range(n))
    ends = set()
    for axis in range(3):
        for sign in (1, -1):
            reach = [max(sign * p[axis] for p in line) for line in lines]
            ends.add(next(k for k, r in enumerate(reach) if r > max(reach) - 1e-6))
    start = min(ends)
    order = [*range(start, n), *range(start + 1)]
    looped = [lines[k] for k in order]
    fixed = {order.index(k) for k in ends}
    if len(fixed) < 4:
        fixed |= {n // 4, n // 2, 3 * n // 4}
    ks = detail.kept(looped, fixed | _run_ends(looped, detail, fixed, True))
    return sorted(order[k] for k in ks[:-1])


def kept_grid(lines: Sequence[Line], across: int, detail: Detail) -> tuple[list[int], int]:
    """The same of an outline that a grid is laid in, whose opposite sides so keep the same ones: it has `across` steps along its foot from the
    first line on, its right side up, as many steps back along its head, and its left side down. With how many steps are left across."""
    count = len(lines)
    up = count // 2 - across
    foot = kept_along([[*lines[k], *lines[2 * across + up - k]] for k in range(across + 1)], detail)
    side = kept_along([[*lines[across + r], *lines[-r]] for r in range(up + 1)], detail)
    keep = [*foot, *(across + r for r in side[1:]), *(2 * across + up - k for k in foot[-2::-1]), *(count - r for r in side[-2:0:-1])]
    return keep, len(foot) - 1


def _run_ends(lines: Sequence[Line], detail: Detail, fixed: set[int], closed: bool) -> set[int]:
    """The lines where a flat run ends and a round begins: without them the run would lean into the round, by less than the slack,
    but all of it would catch the light another way."""
    ks = detail.at_most(detail.slack / RUN).kept(lines, fixed)
    long = [max(map(math.dist, lines[a], lines[b])) for a, b in zip(ks, ks[1:])]
    pairs = list(zip(long, ks[1:], long[1:])) + ([(long[-1], ks[0], long[0])] if closed else [])
    return {k for one, k, two in pairs if max(one, two) > max(RUN * detail.slack, BESIDE * min(one, two))}


def softened(line: Sequence[Vec3], keep: Sequence[int], angle: float) -> list[int]:
    """Which of the corners kept of a closed line are to shade soft though they turn far: those that turned less than `angle`, by their
    places in `keep`."""
    if len(keep) == len(line):
        return []
    left = [line[k] for k in keep]
    return [i for i, k in enumerate(keep) if _turn(line, k) <= angle < _turn(left, i)]


def cornered(line: Sequence[Vec3]) -> list[int]:
    """The corners of a closed line that turn far, by their places."""
    return [k for k in range(len(line)) if _turn(line, k) > HARD]


def _turn(line: Sequence[Vec3], k: int) -> float:
    a, b, c = line[k - 1], line[k], line[(k + 1) % len(line)]
    return math.acos(max(-1.0, min(1.0, dot(norm(sub(b, a)), norm(sub(c, b))))))
