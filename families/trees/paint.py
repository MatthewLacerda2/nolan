"""The colours of bark and leaves, one per vertex. Pure Python.

A plane sheds its bark in flakes: pale where it is fresh, olive, then grey-brown where it is old. The other
species' is furrowed: ridges that run along the branch. Both are larger than any tiling texture, so they are in the
colours; the grain is the texture's.
"""
import math

from core.mesh import Vec3, lerp

from .kinds import Species
from .leaf import Leaf

EDGE = 0.09             # how soft a flake's edge is, of the noise's 0 to 1: about the mesh's own step
THIN = 0.03             # and one thinner than this has no patches to see, m
BARE_TWIG = 0.012       # a branch thinner than this has its first bark still, m


def linear(color: str) -> Vec3:
    """'#rrggbb' to linear light."""
    parts = (int(color[k:k + 2], 16) / 255.0 for k in (1, 3, 5))
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in parts)


def noise(p: Vec3, size: float, salt: int) -> float:
    """A smooth number from 0 to 1 that changes over about `size` metres."""
    x, y, z = p[0] / size, p[1] / size, p[2] / size
    i, j, k = math.floor(x), math.floor(y), math.floor(z)
    x, y, z = x - i, y - j, z - k
    u, v, w = x * x * (3 - 2 * x), y * y * (3 - 2 * y), z * z * (3 - 2 * z)
    total = 0.0
    for a, along_x in ((i, 1 - u), (i + 1, u)):
        for b, along_y in ((j, 1 - v), (j + 1, v)):
            n = a * 73856093 ^ b * 19349663 ^ salt * 2654435761
            for c, along_z in ((k, 1 - w), (k + 1, w)):
                h = (n ^ c * 83492791) & 0xFFFFFFFF        # a corner's own number, from its place
                h = ((h ^ (h >> 15)) * 2246822519) & 0xFFFFFFFF
                h = ((h ^ (h >> 13)) * 3266489917) & 0xFFFFFFFF
                total += along_x * along_y * along_z * (h ^ (h >> 16))
    return total / 0xFFFFFFFF


def bark_colors(verts, thick, grain, species: Species, peel: float, salt: int) -> list[Vec3]:
    """`thick` is the branch's radius at each vertex and `grain` its place across the branch, twice, and along it."""
    if species.flaking:
        return _flaking(verts, thick, species.bark, peel, salt)
    return _furrowed(verts, thick, grain, species.bark, peel, salt)


def _furrowed(verts, thick, grain, bark: dict[str, str], age: float, salt: int) -> list[Vec3]:
    """Dark furrows and paler ridges, longer than wide and along the branch, on wood thick enough to have them."""
    tone = {name: linear(c) for name, c in bark.items()}
    out = []
    for p, r, (x, y, along) in zip(verts, thick, grain):
        # turned a little off the branch's axes, as below
        q = (0.8 * x + 0.6 * y, 0.8 * y - 0.6 * x, 0.14 * along + 0.1 * x)
        ridge = 0.7 * noise(q, 0.07, salt) + 0.3 * noise(p, 0.4, salt + 1)
        deep = min(1.0, r / 0.12)               # a young limb is smooth still
        ridge = lerp((0.5,) * 3, (min(1.0, max(0.0, (ridge - 0.5) * 2.6 + 0.6 - 0.25 * age)),) * 3, 0.3 + 0.7 * deep)[0]
        color = lerp(tone["old"], tone["pale"], ridge)
        color = lerp(tone["twig"], color, min(1.0, r / THIN))
        out.append(lerp(color, tone["foot"], 0.6 * max(0.0, 1.0 - p[2] / 1.2)))
    return out


def _flaking(verts, thick, bark: dict[str, str], peel: float, salt: int) -> list[Vec3]:
    """`peel` is how much of the old bark is off, 0 to 1; `thick` the branch's radius at each vertex."""
    tone = {name: linear(c) for name, c in bark.items()}
    out = []
    for p, r in zip(verts, thick):
        if r < BARE_TWIG:
            out.append(lerp(tone["twig"], tone["olive"], r / BARE_TWIG * 0.4))
            continue
        x, y, z = p[0], p[1], p[2] * 0.7        # flakes are taller than wide
        # turned off the trunk's axes, or the noise's own grid shows as upright rectangles
        q = (0.80 * x + 0.36 * y + 0.48 * z, -0.60 * x + 0.48 * y + 0.64 * z, -0.80 * y + 0.60 * z)
        if r < THIN:
            out.append(lerp(tone["twig"], tone["olive"], 0.4 + 0.6 * noise(q, 0.22, salt + 2)))
            continue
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


def turned_colors(leaves: tuple[Leaf, ...], green: str, autumn: tuple[str, str], turned: float, salt: int) -> list[Vec3]:
    """One colour a leaf in autumn: patches of the crown and its lit edge turn first, from `green` to the one colour of
    `autumn` and on to the other. `turned` is how far the season has come, 0 to 1."""
    fresh, bright, late = linear(green), *map(linear, autumn)
    out = []
    for leaf in leaves:
        x = 1.6 * turned - 0.3 + 1.1 * (noise(leaf.base, 1.7, salt) - 0.5) + 0.3 * (leaf.tone - 0.5) + _speck(leaf, salt)
        color = lerp(fresh, bright, min(1.0, max(0.0, 1.8 * x)))
        color = lerp(color, late, min(1.0, max(0.0, 1.5 * (x - 0.7))))
        shade = 0.62 + 0.65 * leaf.tone
        out.append(tuple(shade * c for c in color))
    return out


def _speck(leaf: Leaf, salt: int) -> float:
    """A little of its own for each leaf."""
    return 0.5 * (noise(leaf.base, 0.02, salt + 1) - 0.5)
