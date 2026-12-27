"""Upright boards that cross under the middle of a low top, or three that meet in a post."""
import math

from core.furniture.lines import oval
from core.furniture.parts import Slab, rests
from core.furniture.supports import ways
from core.streams import Streams

from ..bases import METALS, Sitter
from ..made import Made, block
from ..structure import Sizes, Variants
from ..tops import outline_of, under

THICK = {"wood": (0.026, 0.040), "paint": (0.022, 0.034), "metal": (0.008, 0.012), "steel": (0.008, 0.012), "stone": (0.030, 0.045), "concrete": (0.040, 0.055)}


def fins(v: Variants, s: Sizes, seeded: Streams, sitter: Sitter) -> Made:
    size, z = seeded("fins"), under(v, s)
    share, thick, foot, belly = size.draw((0.74, 0.90)), size.draw(THICK[v.frame]), size.draw((0.62, 1.0)), size.draw((-0.10, 0.10))
    if v.form == "three":                 # they stand as far out as they can, or who leans between two of them tips it
        share, foot = max(share, 0.95), max(foot, 0.98)
    else:
        share, foot = max(share, 0.92 if v.shape == "free" else 0.87), max(foot, 0.88 if v.shape == "free" else 0.80)
    if v.shape == "square":
        share *= 1.25                       # they point to its corners
    outline = outline_of(v, s)

    def fin(name: str, way, start: float, end: float, joins: tuple) -> Slab:
        """A board from `start` to `end` along a way from the axis, narrower at the foot, its outer edges a slow curve."""
        middle, half = (start + end) / 2, (end - start) / 2
        steps = [k / 6 for k in range(7)]
        edge = [(half * (foot + (1 - foot) * t + belly * math.sin(math.pi * t)), z * t) for t in steps]
        inner = [(-u, w) for u, w in edge[::-1]] if start < 0 else [(-half, z), (-half, 0.0)]
        if start >= 0:                      # its inner side is upright, against what it meets
            edge = [(end * (foot + (1 - foot) * t + belly * math.sin(math.pi * t)) - middle, w) for (_, w), t in zip(edge, steps)]
        x, y = (way[0], way[1], 0.0), (0.0, 0.0, 1.0)
        normal = (way[1], -way[0])
        lines = tuple((u, w - z / 2) for u, w in (*edge, *inner))
        origin = (way[0] * middle - normal[0] * thick / 2, way[1] * middle - normal[1] * thick / 2, z / 2)
        return Slab(name, "frame", origin, x, y, lines, thick, joins, 0.002 if v.frame in METALS else 0.003, grid=0.045, rim=2)
    if v.form == "three":
        r = 0.030 + thick / 2
        hub = block("post", "frame", oval(2 * r, 2 * r, 2.0, count=24), 0.0, z, v.frame)
        parts = [hub, *(fin(f"fin {n}", w, r - 0.002, share * _far(outline, w), (rests("post", 0.004),)) for n, w in enumerate(ways(3, math.pi / 2)))]
        return Made(parts, parts)
    a, b = (math.sqrt(0.5) * k for k in (1, 1)) if v.shape in ("round", "square") else (0.86, 0.51)
    one, two = (a, b), (-a, b)
    # the second is two halves, each against a face of the first, which they meet at a slant under a long top
    first = fin("fin 0", one, -share * _far(outline, one), share * _far(outline, one), ())
    slant = abs(one[0] * two[1] - one[1] * two[0])
    near = thick / 2 / slant + thick / 2 * abs(one[0] * two[0] + one[1] * two[1]) / slant
    halves = [fin(f"fin {n}", (k * two[0], k * two[1]), near - 0.0005, share * _far(outline, two), (rests("fin 0"),)) for n, k in ((1, 1), (2, -1))]
    return Made([first, *halves], [first, *halves])


def _far(outline, way) -> float:
    """How far an outline goes that way from the axis."""
    best = 0.0
    for p, q in zip(outline, (*outline[1:], outline[0])):
        a, b = (c[0] * way[1] - c[1] * way[0] for c in (p, q))
        if a * b <= 0 and a != b:
            t = a / (a - b)
            best = max(best, (p[0] + (q[0] - p[0]) * t) * way[0] + (p[1] + (q[1] - p[1]) * t) * way[1])
    return best
