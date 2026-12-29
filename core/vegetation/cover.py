"""Whether a crown looks as full at a coarser level as at level 0. Pure Python.

No leaf of a coarser level lies where one of level 0 did, so a crown is judged as a whole: how much of the picture it covers,
seen from a few sides, how that is spread over it, and how light and of what colour its leaves are together. The pictures have
the lines that the asset has on the screen where the level takes over.
"""
import math
from collections.abc import Sequence

from core.levels import Solid, size_of
from core.mesh import Mesh, Vec3, face_normal
from core.rules import Problem

LINES = {1: 540, 2: 270}            # of the picture, where a level takes over (core/levels.py)
SIDES = ((1.0, 0.0), (0.0, 1.0), (0.7071, 0.7071))      # what is right in each picture; up is up
BLOCKS = 10                         # the asset's size is so many blocks, each of which is compared by itself
WHOLE = 0.06                        # the whole crown covers no more or less than this, of what it did at level 0
SPREAD = 0.09                       # and a block differs by this share of it, in the mean of those with anything in them


def cover_problem(levels: Sequence[Solid], sides: Sequence[tuple[float, float]] = SIDES, most: float = WHOLE) -> Problem | None:
    """The first level that covers more or less of the picture than level 0, the first, or spreads it another way, seen from `sides`: by a
    share `most` of it in all."""
    size = size_of(levels[0])
    for level, solid in enumerate(levels[1:], 1):
        for right in sides:
            full, own = (blocks(one, right, size, LINES[level]) for one in (levels[0], solid))
            whole = sum(own.values()) / sum(full.values()) - 1.0
            if abs(whole) > most:
                return Problem("crown", "covers another part of the picture", f"{100 * whole:+.1f}% at level {level}, seen along {_along(right)}")
            off = spread(full, own)
            if off > SPREAD:
                return Problem("crown", "is spread another way", f"{100 * off:.1f}% of a block at level {level}, seen along {_along(right)}")
    return None


def spread(full: dict, own: dict) -> float:
    """How far the cover of a block is from what it was, in the mean, of the block."""
    places = full.keys() | own.keys()
    return sum(abs(full.get(at, 0.0) - own.get(at, 0.0)) for at in places) / len(places)


def blocks(solid: Solid, right: tuple[float, float], size: float, lines: int) -> dict[tuple[int, int], float]:
    """How much of each block of a picture is covered, by its place: of those with anything in them."""
    cell, wide = size / lines, lines // BLOCKS
    left = 2 * BLOCKS * wide        # the plant stands about the origin: no point is that far to the left of it
    rows = _drawn([left + (x * right[0] + y * right[1]) / cell for x, y, _ in solid.points], [z / cell for _, _, z in solid.points], solid.triangles)
    out, mask = {}, (1 << wide) - 1
    for row, bits in rows.items():
        at = 0
        while bits:
            if some := (bits & mask).bit_count():
                place = at, row // wide
                out[place] = out.get(place, 0.0) + some / wide ** 2
            bits >>= wide
            at += 1
    return out


def _drawn(xs: Sequence[float], ys: Sequence[float], triangles) -> dict[int, int]:
    """The cells whose middles the triangles cover, as a graphics card draws them: a number for each row, with a bit for each cell."""
    rows: dict[int, int] = {}
    ceil = math.ceil
    for a, b, c in triangles:
        x0, x1, x2, y0, y1, y2 = xs[a], xs[b], xs[c], ys[a], ys[b], ys[c]
        if y1 < y0:
            x0, y0, x1, y1 = x1, y1, x0, y0
        if y2 < y0:
            x0, y0, x1, y1, x2, y2 = x2, y2, x0, y0, x1, y1
        elif y2 < y1:
            x1, y1, x2, y2 = x2, y2, x1, y1
        for row in range(ceil(y0 - 0.5), ceil(y2 - 0.5)):
            y = row + 0.5
            p = x0 + (x2 - x0) * (y - y0) / (y2 - y0)
            q = x0 + (x1 - x0) * (y - y0) / (y1 - y0) if y < y1 else x1 + (x2 - x1) * (y - y1) / (y2 - y1)
            if q < p:
                p, q = q, p
            low, high = ceil(p - 0.5), ceil(q - 0.5)
            if high > low:
                rows[row] = rows.get(row, 0) | ((1 << (high - low)) - 1) << low
    return rows


def _along(right: tuple[float, float]) -> str:
    return f"({-right[1]:.2f}, {right[0]:.2f})"


def tint(mesh: Mesh, colors: Sequence[Vec3]) -> tuple[Vec3, float]:
    """The mean colour of a mesh by area, `colors` one for each vertex or each run of as many, and how much its faces look up, 0 to 1."""
    run, total, up, area = len(mesh.verts) // len(colors), [0.0, 0.0, 0.0], 0.0, 0.0
    for face in mesh.faces:
        x, y, z = face_normal(mesh, face)
        own = math.sqrt(x * x + y * y + z * z)
        area += own
        up += abs(z)
        for i in face:
            for k, c in enumerate(colors[i // run]):
                total[k] += own * c / len(face)
    return tuple(c / area for c in total), up / area
