"""What the recipes of potted plants share: the opening a spec asks for or its seed draws, directions, and a leaf that is raised until
it clears the pot. Pure Python.
"""
import math
from collections.abc import Callable

from core.mesh import Vec3, add, cross, norm, scale, sub

from ..growth import seeded_by
from ..spec import PlantSpec
from .broad import Broad, Sheets, Stalk
from .kinds import Bunch
from .opening import KEEP, Opening, edges_near

GOLDEN = math.pi * (3.0 - math.sqrt(5.0))
ROOTED = 0.012          # a leaf may start this far under the soil, m
TRIES = 8               # a leaf is raised so often to clear the wall, then left out


def opening_of(spec: PlantSpec) -> Opening:
    species = spec.species
    lo, hi = species.opening
    width = spec.opening or lo * (hi / lo) ** seeded_by(spec)("opening").share()
    return Opening(spec.opening_shape or "round", width, spec.opening_depth or width, isinstance(species, Bunch))


def toward(azimuth: float, up: float) -> Vec3:
    """A direction by its azimuth and its angle over level."""
    return (math.cos(up) * math.cos(azimuth), math.cos(up) * math.sin(azimuth), math.sin(up))


def over(way: Vec3) -> Vec3:
    """The upper side of what points `way`, as level as can be across; of what stands upright, its inner side."""
    x, y, z = way
    flat = math.hypot(x, y)
    if flat < 1e-6:
        return (-1.0, 0.0, 0.0)
    return norm((-z * x / flat, -z * y / flat, flat))


def tilted(way: Vec3, up: Vec3, by: float) -> Vec3:
    """The upper side turned about the way by an angle."""
    side = cross(way, up)
    return norm(add(scale(up, math.cos(by)), scale(side, math.sin(by))))


def clears(leaf: Broad, opening: Opening, hang: float) -> bool:
    """Whether a leaf keeps out of the wall and the soil, and hangs no lower than `hang` under it."""
    low = min(p[2] for p in leaf.line) - 0.6 * leaf.width
    if low > opening.brim:
        return leaf.stalk is None or _stalk_clears(leaf.stalk, opening)
    sheets = Sheets()
    sheets.leaf(leaf, lambda *_: (0.0, 0.0, 0.0))
    for p in edges_near(sheets.verts, sheets.faces, opening):
        if opening.hits(p) or p[2] < (-ROOTED if opening.out(p) <= 0.0 else -hang):
            return False
    return leaf.stalk is None or _stalk_clears(leaf.stalk, opening)


def _stalk_clears(stalk: Stalk, opening: Opening) -> bool:
    return line_clears(stalk.points, max(stalk.halves), opening)


def line_clears(points: tuple[Vec3, ...], half: float, opening: Opening, hang: float = 0.0) -> bool:
    """The same of a thin round thing, `half` its thickness."""
    for a, b in zip(points, points[1:]):
        if min(a[2], b[2]) - half >= opening.brim:
            continue
        steps = max(1, math.ceil(math.dist(a, b) / 0.008))
        for k in range(steps + 1):
            p = add(a, scale(sub(b, a), k / steps))
            if p[2] - half < opening.brim and -KEEP - half < opening.out(p) < opening.wall + half or p[2] < (-ROOTED if opening.out(p) <= 0.0 else -hang):
                return False
    return True


def raised(make: Callable[[float], Broad], opening: Opening, hang: float) -> Broad | None:
    """The leaf that `make` gives at the least raise, 0 to 1, at which it clears the pot; None where it never does."""
    for k in range(TRIES):
        leaf = make(k / (TRIES - 1))
        if clears(leaf, opening, hang):
            return leaf
    return None


def round_spots(count: int, turn: float) -> list[tuple[float, float]]:
    """(azimuth, how far out: 0 to 1) of so many places spread evenly over a round."""
    return [(turn + GOLDEN * k, math.sqrt((k + 0.5) / count) if count > 1 else 0.0) for k in range(count)]
