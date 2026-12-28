"""What a coarser level leaves out of a part: the rules that `solids.py` and `soft_solids.py` share, each for a kind of thing. Pure Python.

A `Detail` with a slack (core/levels.py) says how small a thing is still made. A thing smaller than that goes, a round has as many sides
as keep it round, and of a surface laid out in lines (a leg's sections, a cushion's columns) those stay that make a difference, so that what
is left are places of the full one. With no slack nothing here leaves anything out.
"""
import math
from collections.abc import Iterable, Sequence
from dataclasses import replace
from itertools import accumulate

from core.mesh import Detail, Mesh, Vec2, Vec3, cross, dot, ellipse, lerp, loft, norm, scale, sub

from .parts import Part

HARD: float = math.radians(50)  # an edge that turns more than this is shaded hard, where a family says no other
ROUNDED: int = 2                # sides of a round that shades hard at full detail, for each one left
EASED: float = 0.42             # how far a corner that is rounded over stands in from a sharp one / the radius
SOFTER: float = 3.0             # how much more than the slack a fold in a soft face may leave it off its place: it is seen by its light alone
SEAMS: float = 2.0              # and its seams and its wall, which are its outline
RUN: float = 10.0               # a flat run is this many times as long as the slack, ..
BESIDE: float = 4.0             # .. and this many times as long as what it ends at

Line = Sequence[Vec3]           # the places of a surface that go or stay together


def gone(edge: float, detail: Detail) -> bool:
    """Whether a broken or rounded edge of this radius is made sharp."""
    return 0.0 < detail.slack >= EASED * edge


def lost(part: Part, detail: Detail) -> bool:
    """Whether all of a part is smaller than what is still made."""
    return detail.slack > 0.0 and max(b - a for a, b in zip(*part.box)) <= 2 * detail.slack


def sides_of(radius: float, sides: int, detail: Detail, least: int = 4) -> int:
    """How many sides a round of this radius has that has `sides` at full detail: `least` or more, or three where it is no thicker than the slack."""
    if not detail.slack:
        return detail.turn(sides)
    enough = math.pi / math.acos(1.0 - detail.slack / 2 / radius) if radius > detail.slack else 3
    return max(least if radius > detail.slack else 3, min(detail.turn(sides), math.ceil(enough)))


def steps_of(radius: float, steps: int, detail: Detail) -> int:
    """How many steps a quarter round of this radius has that has `steps` at full detail."""
    if not detail.slack:
        return detail.steps(steps)
    return next((n for n in range(1, steps) if radius * (1.0 - math.cos(math.pi / 4 / n)) <= detail.slack / 2), steps)


def section_of(a: float, b: float, sides: int, detail: Detail, angle: float, size: float = 1.0, least: int = 4) -> tuple[list[Vec2], bool, float]:
    """(the section of a round rod of half-sizes (a, b), whether its sides shade soft, how much of it the full one's sides reach). `size` is how much larger it gets along its line, `least` as for `sides_of`. One
    whose few sides shade hard at full detail, as they turn by more than `angle`, is a prism of every
    other one of them, or as it was where only some do or that is too coarse."""
    if not detail.slack:
        return ellipse(a, b, sides, detail), False, 1.0
    reach, full = math.cos(math.pi / sides), [(*p, 0.0) for p in ellipse(a, b, sides)]
    turns = [_turn(full, k) > angle for k in range(sides)]
    if any(turns) and (not all(turns) or sides % ROUNDED or max(a, b) * size * (1.0 - math.cos(math.pi * ROUNDED / sides)) > 2 * detail.slack):
        return ellipse(a, b, sides), False, reach
    if any(turns):
        left = sides // ROUNDED
        more, start = widened(left), 1.5 * math.pi / left
        return [(more * a * math.cos(start + 2 * math.pi * k / left), more * b * math.sin(start + 2 * math.pi * k / left)) for k in range(left)], False, reach / more
    left = sides_of(max(a, b) * size, sides, detail, least)
    more = widened(left)
    return ellipse(more * a, more * b, left), True, reach / more


def widened(sides: int) -> float:
    """How much larger a round of so few sides is drawn, for it to look as thick as the round one."""
    return math.pi / (sides * math.sin(math.pi / sides))


def eased(line: Line, by: float = SOFTER) -> Line:
    """A line over a soft face as `kept_along` and `kept_round` are to see it: with its folds smaller."""
    return [(x / by, y / by, z / by) for x, y, z in line]


# ---------- which lines stay --------------------------------------------------

def kept_along(lines: Sequence[Line], detail: Detail, fixed: Iterable[int] = ()) -> list[int]:
    """Which of the lines that a surface runs through it keeps, by their places: its ends, those `fixed`, and what makes a difference."""
    if not detail.slack:
        return list(range(len(lines)))
    fixed = set(fixed)
    return detail.kept(lines, fixed | _run_ends(lines, detail, fixed, False))


def kept_round(lines: Sequence[Line], detail: Detail, held: Iterable[int] = ()) -> list[int]:
    """The same of a surface that closes on itself: four or more, those that reach the furthest each way and those `held` among them."""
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
    fixed = {order.index(k) for k in {*ends, *held}}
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


def fluted(line: Sequence[Vec3]) -> bool:
    """Whether a closed line in a plane square to Z goes in and out: its hollows are seen by their light, which few points bend."""
    ways = [cross(sub(b, a), sub(c, b))[2] for a, b, c in zip(line, (*line[1:], line[0]), (*line[2:], *line[:2]))]
    return min(ways) < -1e-9 < 1e-9 < max(ways) and sum((a < 0) != (b < 0) for a, b in zip(ways, ways[1:])) > 8


def cornered(line: Sequence[Vec3]) -> list[int]:
    """The corners of a closed line that turn far, by their places."""
    return [k for k in range(len(line)) if _turn(line, k) > HARD]


def _turn(line: Sequence[Vec3], k: int) -> float:
    return turn_at(line[k - 1], line[k], line[(k + 1) % len(line)])


def turn_at(a: Vec3, b: Vec3, c: Vec3) -> float:
    """How far a line turns at its middle point."""
    return math.acos(max(-1.0, min(1.0, dot(norm(sub(b, a)), norm(sub(c, b))))))


# ---------- a sweep of fewer rings ----------------------------------------------

def fewer_rings(mesh: Mesh, section: Sequence[Vec2], path: Sequence[Vec3], keep: Sequence[int], closed: bool = False) -> Mesh:
    """The mesh that `sweep` gave of a section along a path, of the rings to `keep` alone: they stay where they are, and so do its UVs."""
    n, last = len(section), len(keep) - 1
    left = loft([mesh.verts[r * n:(r + 1) * n] for r in keep], mesh.roles[0], closed=closed)
    walk, around = ([0.0, *accumulate(map(math.dist, line, (*line[1:], line[0])))] for line in (path, section))
    uvs = []
    for f in left.faces:
        spots = [divmod(i, n) for i in f]
        if len({r for r, _ in spots}) == 1:         # an end
            uvs.append(tuple(section[k] for _, k in spots))
            continue
        back = {r for r, _ in spots} == {0, last} and last > 1      # from the last ring to the first again
        seam = {k for _, k in spots} == {0, n - 1}
        uvs.append(tuple((around[n if seam and k == 0 else k], walk[-1 if back and r == 0 else keep[r]]) for r, k in spots))
    return replace(left, uvs=tuple(uvs))


def along(rings: int, sides: int, closed: bool = False) -> tuple[tuple[int, int], ...]:
    """The edges that run along a sweep, whose points go ring by ring."""
    return tuple((r * sides + k, (r + 1) % rings * sides + k) for r in range(rings - (not closed)) for k in range(sides))


def shaded_edges(rings: Sequence[Line], keep: Sequence[int], closed: bool, angle: float, smooth: bool, reach: float = 1.0) -> tuple[tuple, tuple]:
    """(the edges that shade hard, those that shade soft) of a round sweep that keeps some of its rings. One of few sides turns less from ring
    to ring than the round one, and one of fewer rings less than the full one: where that shades hard this does. Its sides are `smooth`, and those of
    the full one were at `reach` of it."""
    middles = [scale(tuple(map(sum, zip(*ring))), 1.0 / len(ring)) for ring in rings]
    rings = [[lerp(middle, p, reach) for p in ring] for middle, ring in zip(middles, rings)]
    n, full = len(rings[0]), _turns(rings, closed)
    out = {True: [], False: list(along(len(keep), n, closed)) if smooth else []}
    if not smooth:                  # each side as the full one's is, which may be near the angle
        for r, i in enumerate(keep if closed else keep[:-1]):
            one, two = rings[i], rings[(i + 1) % len(rings)]
            flat = [norm(cross(sub(two[(k + 1) % n], one[k]), sub(two[k], one[(k + 1) % n]))) for k in range(n)]
            for k in range(n):
                out[dot(flat[k - 1], flat[k]) < math.cos(angle)].append((r * n + k, (r + 1) % len(keep) * n + k))
    for r, own in enumerate(_turns([rings[k] for k in keep], closed)):
        turns = [max(both) for both in zip(own, full[keep[r]])]
        for k in range(n):
            j = (k + 1) % n
            out[max(turns[k], turns[j]) > angle].append((r * n + k, r * n + j))
    return tuple(out[True]), tuple(out[False])


def _turns(rings: Sequence[Line], closed: bool) -> list[list[float]]:
    """How far each line along a sweep turns at each of its rings; at an end, into the middle of that."""
    ends = [[scale(tuple(map(sum, zip(*ring))), 1.0 / len(ring))] * len(ring) for ring in (rings[0], rings[-1])]
    before, after = (rings[-1], rings[0]) if closed else ends
    return [[turn_at(*line) for line in zip(*three)] for three in zip((before, *rings), rings, (*rings[1:], after))]
