"""The colours of a tree's bark and leaves, one per vertex. Pure Python.

A plane sheds its bark in flakes: pale where it is fresh, olive, then grey-brown where it is old. The
patches are larger than any tiling texture, so they are in the colours; the grain is the texture's.
"""
import math

from core.mesh import Vec3, lerp

from .foliage import Leaf

EDGE = 0.09             # how soft a flake's edge is, of the noise's 0 to 1: about the mesh's own step
BARE_TWIG = 0.012       # a branch thinner than this has its first bark still, m


def linear(color: str) -> Vec3:
    """'#rrggbb' to linear light."""
    parts = (int(color[k:k + 2], 16) / 255.0 for k in (1, 3, 5))
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in parts)


def _corner(x: int, y: int, z: int, salt: int) -> float:
    n = (x * 73856093 ^ y * 19349663 ^ z * 83492791 ^ salt * 2654435761) & 0xFFFFFFFF
    n = ((n ^ (n >> 15)) * 2246822519) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 3266489917) & 0xFFFFFFFF
    return (n ^ (n >> 16)) / 0xFFFFFFFF


def noise(p: Vec3, size: float, salt: int) -> float:
    """A smooth number from 0 to 1 that changes over about `size` metres."""
    whole, part = [], []
    for c in p:
        c /= size
        f = math.floor(c)
        whole.append(f)
        part.append((c - f) ** 2 * (3 - 2 * (c - f)))
    x, y, z = whole
    u, v, w = part
    total = 0.0
    for i, a in ((0, 1 - u), (1, u)):
        for j, b in ((0, 1 - v), (1, v)):
            for k, c in ((0, 1 - w), (1, w)):
                total += a * b * c * _corner(x + i, y + j, z + k, salt)
    return total


def bark_colors(verts, thick, bark: dict[str, str], peel: float, salt: int) -> list[Vec3]:
    """`peel` is how much of the old bark is off, 0 to 1; `thick` the branch's radius at each vertex."""
    tone = {name: linear(c) for name, c in bark.items()}
    out = []
    for p, r in zip(verts, thick):
        if r < BARE_TWIG:
            out.append(lerp(tone["twig"], tone["olive"], r / BARE_TWIG * 0.7))
            continue
        q = (p[0], p[1], p[2] * 0.6)            # flakes are taller than wide
        flake = 0.65 * noise(q, 0.16, salt) + 0.35 * noise(q, 0.07, salt + 1)
        fresh = noise(q, 0.22, salt + 2)
        old = max(0.0, 1.0 - p[2] / 3.5) * 0.25 + 0.66 - 0.3 * peel      # the foot sheds the least
        shed = _step(flake, 1.0 - old)
        color = lerp(tone["old"], lerp(tone["olive"], tone["pale"], _step(fresh, 0.47)), shed)
        out.append(lerp(color, tone["foot"], 0.6 * max(0.0, 1.0 - p[2] / 1.2)))
    return out


def _step(x: float, edge: float) -> float:
    """0 to 1 across an edge that is nearly sharp."""
    return min(1.0, max(0.0, (x - edge) / EDGE + 0.5))


def leaf_colors(leaves: tuple[Leaf, ...], green: str) -> list[Vec3]:
    """One colour a leaf, darker inside the crown and lighter at its edge."""
    r, g, b = linear(green)
    return [(r * (0.6 + 0.75 * t), g * (0.65 + 0.6 * t), b * (0.7 + 0.35 * t)) for t in (leaf.tone for leaf in leaves)]
