"""The colours of a tree's bark, one per vertex. Pure Python. The leaves' are in core/vegetation/paint.py.

A plane sheds its bark in flakes: pale where it is fresh, olive, then grey-brown where it is old. The other
species' is furrowed (core/vegetation/paint.py). Both are larger than any tiling texture, so they are in the
colours; the grain is the texture's.
"""
from core.mesh import Vec3, lerp
from core.vegetation.paint import THIN, furrowed, linear, noise

from .kinds import Species

EDGE = 0.09             # how soft a flake's edge is, of the noise's 0 to 1: about the mesh's own step
BARE_TWIG = 0.012       # a branch thinner than this has its first bark still, and one under THIN no patches, m
FOOT = 1.2              # the height up to which the trunk's foot is darker, m


def bark_colors(verts, thick, grain, species: Species, peel: float, salt: int) -> list[Vec3]:
    """`thick` is the branch's radius at each vertex and `grain` its place across the branch, twice, and along it."""
    if species.flaking:
        return _flaking(verts, thick, species.bark, peel, salt)
    return furrowed(verts, thick, grain, species.bark, peel, salt, FOOT)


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
        out.append(lerp(color, tone["foot"], 0.6 * max(0.0, 1.0 - p[2] / FOOT)))
    return out


def _step(x: float, edge: float) -> float:
    """0 to 1 across an edge that is nearly sharp."""
    return min(1.0, max(0.0, (x - edge) / EDGE + 0.5))
