"""What the recipes of potted plants share: the opening a spec asks for or its seed draws, directions, a leaf that is raised and a stem that
is set upright until it clears the pot. Pure Python.
"""
import math
from collections.abc import Callable, Iterable, Sequence

from core.mesh import Vec3, add, cross, norm, scale, sub
from core.rules import Problem
from core.vegetation.branches import TWIG, Branch, crossing

from ..growth import seeded_by
from ..spec import PlantSpec
from .broad import Broad, Sheets, Stalk
from .kinds import Bunch
from .opening import KEEP, Opening, edges_near

GOLDEN = math.pi * (3.0 - math.sqrt(5.0))
ROOTED = 0.012          # a leaf may start this far under the soil, m
OFF_GROUND = 0.03       # leaves end this far over the ground a pot stands on, m
TRIES = 8               # a leaf is raised so often to clear the wall, and a stem set upright, then left out
SLACK = 0.003           # a mesh may stand this much further out than the line it was planned by, m
CLUMP = 0.03            # stems may touch under this height, m


def opening_of(spec: PlantSpec) -> Opening:
    species = spec.species
    lo, hi = species.opening
    width = spec.opening or lo * (hi / lo) ** seeded_by(spec)("opening").share()
    return Opening(spec.opening_shape or "round", width, spec.opening_depth or width, isinstance(species, Bunch), spec.opening_mouth)


def hang_of(spec: PlantSpec, opening: Opening) -> float:
    """How far under the soil's height its leaves may hang outside the pot: as the species does, and not to the ground, where the
    spec says how high the pot is."""
    span = spec.species.hang * opening.depth
    return span if spec.opening_height is None else min(span, max(0.0, spec.opening_height - OFF_GROUND))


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
    if low > opening.top:
        return leaf.stalk is None or _stalk_clears(leaf.stalk, opening)
    sheets = Sheets()
    sheets.leaf(leaf, lambda *_: (0.0, 0.0, 0.0))
    for p in edges_near(sheets.verts, sheets.faces, opening):
        if opening.hits(p) or p[2] < (-ROOTED if opening.out(p) <= 0.0 else -hang):
            return False
    return leaf.stalk is None or _stalk_clears(leaf.stalk, opening)


def pot_problem(role: str, mesh, opening: Opening, hang: float) -> Problem | None:
    """Anything of a finished mesh where the pot's wall may be, or that hangs further than the species does."""
    for p in edges_near(mesh.verts, mesh.faces, opening):
        if opening.in_post(p, -SLACK):
            return Problem(role, "through the pot's post", f"at {tuple(round(c, 3) for c in p)}")
        if p[2] >= opening.brim:
            continue
        out = opening.out(p)
        if opening.vase and p[2] < 0.0 and out < 0.0:
            continue        # `_inside_problem`'s (rules.py)
        if SLACK - KEEP - opening.inset(p[2]) < out < opening.wall - SLACK:
            return Problem(role, "through the pot's wall", f"at {tuple(round(c, 3) for c in p)}, {out:.3f} m past the opening")
        if out <= 0.0 and p[2] < -0.02:
            return Problem(role, "in the soil", f"at {tuple(round(c, 3) for c in p)}")
        if p[2] < -hang - 0.01:
            return Problem(role, "hangs too low", f"it reaches z = {p[2]:.3f}")
    return None


def _stalk_clears(stalk: Stalk, opening: Opening) -> bool:
    return line_clears(stalk.points, max(stalk.halves), opening)


def line_clears(points: tuple[Vec3, ...], half: float, opening: Opening, hang: float = 0.0) -> bool:
    """The same of a thin round thing, `half` its thickness."""
    for a, b in zip(points, points[1:]):
        if min(a[2], b[2]) - half >= opening.top:
            continue
        steps = max(1, math.ceil(math.dist(a, b) / 0.008))
        for k in range(steps + 1):
            p = add(a, scale(sub(b, a), k / steps))
            if opening.in_post(p, half) or p[2] - half < opening.brim and -KEEP - opening.inset(p[2]) - half < opening.out(p) < opening.wall + half or p[2] < (-ROOTED if opening.out(p) <= 0.0 else -hang):
                return False
    return True


def into(stalk: Stalk, poles: Sequence[Branch]) -> float:
    """How far a stalk goes into the nearest of some poles, m; 0 where it clears them all."""
    line = Branch(TWIG, -1, 0, stalk.points, stalk.halves, ())
    return max((crossing(line, pole, 0.0) for pole in poles), default=0.0)


def raised(make: Callable[[float], Broad], opening: Opening, hang: float, free: Callable[[Broad], bool] = lambda leaf: True) -> Broad | None:
    """The leaf that `make` gives at the least raise, 0 to 1, at which it clears the pot, and is `free` of what else it asks; None
    where it never is."""
    for k in range(TRIES):
        leaf = make(k / (TRIES - 1))
        if clears(leaf, opening, hang) and free(leaf):
            return leaf
    return None


def placed(make: Callable[[float], Branch], opening: Opening, taken: Iterable[Branch]) -> Branch | None:
    """The stem that `make` gives with the most, 1 to 0, of its lean and of its way out from the plant's middle at which it clears
    the pot; None where it then runs through one of those `taken`. One that clears the pot as it grows is not moved for those."""
    taken = tuple(taken)
    for k in range(TRIES):
        stem = make(1.0 - k / (TRIES - 1))
        if line_clears(stem.points, stem.radii[0], opening):
            if all(crossing(stem, other, CLUMP) <= 0.0 for other in taken):
                return stem
            if k == 0:
                return None
    return None


def round_spots(count: int, turn: float) -> list[tuple[float, float]]:
    """(azimuth, how far out: 0 to 1) of so many places spread evenly over a round."""
    return [(turn + GOLDEN * k, math.sqrt((k + 0.5) / count) if count > 1 else 0.0) for k in range(count)]
