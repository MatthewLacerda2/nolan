"""Levels of detail: what each gives a generator, how the objects of one file are named by them, and
whether a coarser one still looks like the asset. Pure Python.

Level 0 is the asset. A coarser level is made by the same recipe from the same plan, with less `Detail`
(`detail_at`); no mesh is ever simplified. rusty shows each object by its own size on the screen, from half
the picture's height on at level 1 and from a quarter on at level 2, so what a level may leave out is a
share of the size of the object it is in.
"""
import re
from collections.abc import Iterable, Mapping, Sequence
from typing import NamedTuple

from .mesh import Detail, Mesh, Vec3
from .rules import Problem, box_of


class Level(NamedTuple):
    share: float        # of the segments a part asks for
    slack: float        # what stands out by this much of its object's size, or less, may be left out
    outline: float      # the asset's outline is this near to level 0's / the asset's size


# where a level takes over, its slack is about a pixel and a half of a picture 1080 high
LEVELS: tuple[Level, ...] = (Level(1.0, 0.0, 0.0), Level(0.66, 0.0025, 0.01), Level(0.4, 0.006, 0.02))
# the outline is looked at from the front, a side, above and two corners: along each, what is right and up
VIEWS: tuple[tuple[Vec3, Vec3], ...] = (
    ((1.0, 0.0, 0.0), (0.0, 0.0, 1.0)), ((0.0, 1.0, 0.0), (0.0, 0.0, 1.0)), ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0)),
    ((0.7071, 0.7071, 0.0), (0.0, 0.0, 1.0)), ((0.7071, -0.7071, 0.0), (0.0, 0.0, 1.0)))
CELLS: int = 3          # the pictures compared have this many cells to the outline's tolerance at level 1
NAMED = re.compile(r"(.+)_LOD(\d+)(?:\.\d+)?")      # with what Blender adds to a name that is taken


def detail_at(level: int, size: float) -> Detail:
    """The `Detail` of a level for an object whose largest extent is `size` metres."""
    return Detail(LEVELS[level].share, LEVELS[level].slack * size)


# ---------- the objects of a file --------------------------------------------

def level_name(name: str, level: int) -> str:
    """What the object `name` is called at a level, as rusty groups them."""
    return f"{name}_LOD{level}"


def shown(levels: Mapping[str, Iterable[int]], level: int) -> dict[str, int]:
    """Which of its levels each object is shown at where the asset is at `level`: the last one it has by then."""
    return {name: max(k for k in has if k <= level) for name, has in levels.items() if min(has) <= level}


def by_level(names: Iterable[str], levels: Iterable[int]) -> dict[int, list[str]]:
    """The names of the objects that a file shows at each of the levels it was asked for. An object with
    nothing left at a level has none there, and stays as it was."""
    has: dict[str, dict[int, str]] = {}
    for name in names:
        base, level = NAMED.fullmatch(name).groups()
        has.setdefault(base, {})[int(level)] = name
    return {level: [has[base][k] for base, k in shown(has, level).items()]
            for level in levels}


# ---------- the outline ------------------------------------------------------

class Solid(NamedTuple):
    """What an asset is at one level: the points and the triangles of all its objects, in place."""
    points: list[Vec3]
    triangles: list[tuple[int, int, int]]


def solid_of(meshes: Iterable[tuple[Mesh, float]]) -> Solid:
    """Several meshes, each with how much higher it stands."""
    out = Solid([], [])
    for mesh, up in meshes:
        base = len(out.points)
        out.points.extend((x, y, z + up) for x, y, z in mesh.verts)
        out.triangles.extend((f[0] + base, a + base, b + base) for f in mesh.faces for a, b in zip(f[1:], f[2:]))
    return out


def size_of(solid: Solid) -> float:
    """The largest extent along an axis, m."""
    return max(b - a for a, b in zip(*box_of(solid.points)))


def outline_problem(levels: Sequence[Solid]) -> Problem | None:
    """Whether the outline of an asset at one of its coarser levels, seen from each of VIEWS, strays from that
    of level 0, the first, by more than the level allows, to a cell (a CELLS-th of what level 1 may): a part that
    is gone, or one that has grown."""
    size = size_of(levels[0])
    cell = LEVELS[1].outline * size / CELLS
    for right, up in VIEWS:
        flat = [([(x * right[0] + y * right[1]) / cell for x, y, _ in s.points],
                 [(y * up[1] + z * up[2]) / cell for _, y, z in s.points]) for s in levels]
        left, low = (min(min(at[k]) for at in flat) - 1 for k in (0, 1))
        rows = int(max(max(at[1]) for at in flat) - low) + 2
        full, *others = (_picture([x - left for x in at[0]], [y - low for y in at[1]], s.triangles, rows)
                         for at, s in zip(flat, levels))
        for level, other in enumerate(others, 1):
            allowed = LEVELS[level].outline * size
            for has, against, rule in ((full, other, "lost at a coarser level"), (other, full, "added by a coarser level")):
                for j, (row, cover) in enumerate(zip(has, _spread(against, round(allowed / cell) + 1))):
                    if stray := row & ~cover:
                        x, y = (stray.bit_length() - 1 + left) * cell, (j + low) * cell
                        at = ", ".join(f"{x * r + y * u:.3f}" for r, u in zip(right, up))
                        return Problem("outline", rule, f"more than {allowed * 1000:.1f} mm of it at level {level}, near ({at})")
    return None


def _picture(xs: Sequence[float], ys: Sequence[float], triangles: Iterable[tuple[int, int, int]], rows: int) -> list[int]:
    """Which cells the triangles touch: a number for each row, with a bit for each cell. The points are in cells."""
    out = [0] * rows
    for a, b, c in triangles:
        ax, bx, cx, ay, by, cy = xs[a], xs[b], xs[c], ys[a], ys[b], ys[c]
        low = ay if ay < by else by
        high = ay if ay > by else by
        first, last = int(cy if cy < low else low), int(cy if cy > high else high)
        if first == last:
            x0, x1 = ax if ax < bx else bx, ax if ax > bx else bx
            x0, x1 = int(cx if cx < x0 else x0), int(cx if cx > x1 else x1)
            out[first] |= ((2 << (x1 - x0)) - 1) << x0
            continue
        sides = [(p, q) if p <= q else (q, p) for p, q in (((ay, ax), (by, bx)), ((by, bx), (cy, cx)), ((cy, cx), (ay, ax)))]
        for j in range(first, last + 1):
            ends = []
            for (y0, x0), (y1, x1) in sides:
                if y0 <= j + 1 and y1 >= j:
                    run = (x1 - x0) / (y1 - y0) if y1 - y0 > 1e-12 else 0.0
                    ends += x0 if y0 >= j else x0 + run * (j - y0), x1 if y1 <= j + 1 else x0 + run * (j + 1 - y0)
            x0, x1 = int(min(ends)), int(max(ends))
            out[j] |= ((2 << (x1 - x0)) - 1) << x0
    return out


def _spread(rows: Sequence[int], by: int) -> list[int]:
    """The picture with every cell grown to a round of `by` cells."""
    grown = []          # each row as wide as the round is at each distance from its middle
    for d in range(by + 1):
        wide = int((by * by - d * d) ** 0.5)
        out = list(rows)
        for step in range(1, wide + 1):
            out = [o | row << step | row >> step for o, row in zip(out, rows)]
        grown.append(out)
    count = len(rows)
    return [_or(grown[abs(d)][j + d] for d in range(-by, by + 1) if 0 <= j + d < count) for j in range(count)]


def _or(rows: Iterable[int]) -> int:
    out = 0
    for row in rows:
        out |= row
    return out
