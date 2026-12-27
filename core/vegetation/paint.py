"""The colours of bark and leaves, one per vertex or per leaf, and the smooth noise they are laid by. Pure Python."""
import math

from core.mesh import Vec3, lerp

from .leaf import Leaf

THIN = 0.03             # a branch thinner than this has more and more of a twig's colour, m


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


def furrowed(verts, thick, grain, bark: dict[str, str], age: float, salt: int, foot: float) -> list[Vec3]:
    """Dark furrows and paler ridges, longer than wide and along the branch, on wood thick enough to have them: larger
    than any tiling texture, so they are in the colours; the grain is the texture's. `thick` is the branch's radius at
    each vertex and `grain` its place across the branch, twice, and along it, as `wood.wood_mesh` gives them; `bark` has
    the colours `old`, `pale`, `twig` and `foot`, the last up to `foot` metres over the ground, fading."""
    tone = {name: linear(c) for name, c in bark.items()}
    out = []
    for p, r, (x, y, along) in zip(verts, thick, grain):
        # turned a little off the branch's axes, or the noise's own grid shows
        q = (0.8 * x + 0.6 * y, 0.8 * y - 0.6 * x, 0.14 * along + 0.1 * x)
        ridge = 0.7 * noise(q, 0.07, salt) + 0.3 * noise(p, 0.4, salt + 1)
        deep = min(1.0, r / 0.12)               # a young limb is smooth still
        ridge = lerp((0.5,) * 3, (min(1.0, max(0.0, (ridge - 0.5) * 2.6 + 0.6 - 0.25 * age)),) * 3, 0.3 + 0.7 * deep)[0]
        color = lerp(tone["old"], tone["pale"], ridge)
        color = lerp(tone["twig"], color, min(1.0, r / THIN))
        out.append(lerp(color, tone["foot"], 0.6 * max(0.0, 1.0 - p[2] / foot)))
    return out


def leaf_colors(leaves: tuple[Leaf, ...], green: str) -> list[Vec3]:
    """One colour a leaf, darker inside the plant and lighter at its edge."""
    r, g, b = linear(green)
    return [(min(1.0, r * (0.6 + 0.75 * t)), min(1.0, g * (0.65 + 0.6 * t)), min(1.0, b * (0.7 + 0.35 * t)))
            for t in (leaf.tone for leaf in leaves)]


def turned_colors(leaves: tuple[Leaf, ...], green: str, autumn: tuple[str, str], turned: float, salt: int,
                  patch: float) -> list[Vec3]:
    """One colour a leaf in autumn: patches of the plant, about `patch` metres across, and its lit edge turn first, from
    `green` to the one colour of `autumn` and on to the other. `turned` is how far the season has come, 0 to 1."""
    fresh, bright, late = linear(green), *map(linear, autumn)
    out = []
    for leaf in leaves:
        x = 1.6 * turned - 0.3 + 1.1 * (noise(leaf.base, patch, salt) - 0.5) + 0.3 * (leaf.tone - 0.5) + _speck(leaf, salt)
        color = lerp(fresh, bright, min(1.0, max(0.0, 1.8 * x)))
        color = lerp(color, late, min(1.0, max(0.0, 1.5 * (x - 0.7))))
        shade = 0.62 + 0.65 * leaf.tone
        out.append(tuple(min(1.0, shade * c) for c in color))
    return out


def _speck(leaf: Leaf, salt: int) -> float:
    """A little of its own for each leaf."""
    return 0.5 * (noise(leaf.base, 0.02, salt + 1) - 0.5)
