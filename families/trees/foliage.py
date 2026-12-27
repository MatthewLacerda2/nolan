"""Where a tree's leaves sit and how each is turned. Pure Python, no mesh.

Leaves stand one by one, to either side of the shoots at the ends of the branches, or together at the end of a
spur, each blade turned to the light: up, and out from the crown.
"""
import math

from core.mesh import Vec3, add, cross, dot, norm, scale, sub
from core.streams import Stream, Streams

from .growth import BRANCH, TWIG, Branch
from .kinds import Species
from .leaf import SHAPES, Leaf
from .structure import Frame

OUTWARD = 1.2           # how far a blade faces out from the crown, to its 1 up
BARE_FOOT = 0.12        # of a twig's length without leaves
SHOOT = 0.55            # metres at the end of a branch that is no twig which bear leaves too


def plan_leaves(branches: tuple[Branch, ...], frame: Frame, species: Species, seeded: Streams) -> tuple[Leaf, ...]:
    """The leaves of a tree, as many as give the crown the leaf area drawn for the ground it covers, or as
    many as its shoots have room for."""
    width = sum(species.leaf_width) / 2
    xs, ys, _ = zip(*(p for branch in branches[1:] for p in branch.points))
    ground = math.pi * (max(xs) - min(xs) + max(ys) - min(ys)) ** 2 / 16
    wanted = seeded("leaf area").draw(species.leaf_area) * ground / (SHAPES[species.leaf].area * width ** 2)
    middle = (0.0, 0.0, frame.crown.height(0.3))
    if species.cluster:
        return _on_spurs(branches, wanted, middle, frame, species, seeded)
    shoots = [(index, *_shoot(branch)) for index, branch in enumerate(branches) if branch.order >= BRANCH]
    apart = max(species.leaf_spacing, sum(run for _, _, run in shoots) / wanted)
    leaves = []
    for index, first, _ in shoots:
        branch = branches[index]
        place, points = (branch.order, *branch.place), branch.points
        spacing, turning = seeded("leaf spacing", *place), seeded("leaves", *place)
        side, gone = 1.0, 0.0
        want = first + apart * spacing.draw((0.0, 1.0))
        for p, q in zip(points, points[1:]):
            step = math.dist(p, q)
            axis = scale(sub(q, p), 1.0 / step)
            while want <= gone + step:
                foot = add(p, scale(axis, want - gone))
                leaves.append(_leaf(index, foot, axis, _beside(axis, side), middle, frame, species, turning))
                side = -side
                want += apart * spacing.draw((0.7, 1.3))
            gone += step
    return tuple(leaves)


def _on_spurs(branches: tuple[Branch, ...], wanted: float, middle: Vec3, frame: Frame, species: Species,
              seeded: Streams) -> tuple[Leaf, ...]:
    """Every twig is a spur, with a few leaves round its end."""
    spurs = [(index, branch) for index, branch in enumerate(branches) if branch.order == TWIG]
    each = min(species.cluster - 0.5, wanted / len(spurs))
    leaves = []
    for index, branch in spurs:
        spur, turning = seeded("spur", *branch.place), seeded("leaves", *branch.place)
        count, turn = int(each + spur.share()), spur.draw((0.0, 2 * math.pi))
        axis = norm(sub(branch.points[-1], branch.points[-2]))
        one = _beside(axis, 1.0)
        two = cross(axis, one)
        for k in range(count):
            way = turn + 2 * math.pi * k / count
            out = add(scale(one, math.cos(way)), scale(two, math.sin(way)))
            leaves.append(_leaf(index, branch.points[-1], axis, out, middle, frame, species, turning))
    return tuple(leaves)


def _beside(axis: Vec3, side: float) -> Vec3:
    """The way out of a shoot, level, to one of its sides."""
    across = cross(axis, (0.0, 0.0, 1.0))
    return scale(norm(across), side) if dot(across, across) > 1e-4 else (side, 0.0, 0.0)


def _shoot(branch: Branch) -> tuple[float, float]:
    """Where along a branch its leaves begin, and the metres that bear them."""
    length = sum(map(math.dist, branch.points, branch.points[1:]))
    first = BARE_FOOT * length if branch.order == TWIG else max(0.4 * length, length - SHOOT)
    return first, length - first


def _leaf(index: int, foot: Vec3, axis: Vec3, across: Vec3, middle: Vec3, frame: Frame, species: Species,
          dice: Stream) -> Leaf:
    out = norm(sub(foot, middle))
    stalk = norm(add(add(scale(axis, dice.draw((0.3, 0.9))), across),
                     (0.0, 0.0, dice.draw((-0.25, 0.5)))))
    width = dice.draw(species.leaf_width)
    base = add(foot, scale(stalk, dice.draw(species.petiole)))
    light = norm(add((OUTWARD * out[0], OUTWARD * out[1], 1.0 + 0.75 * out[2]),
                     (dice.draw((-0.55, 0.55)), dice.draw((-0.55, 0.55)), 0.0)))
    along = add(add(stalk, scale(out, 0.35)), (0.0, 0.0, dice.draw((-0.75, -0.05))))
    along = norm(sub(along, scale(light, dot(along, light))))
    depth = math.dist(foot, middle) / max(frame.crown.radius, 0.5 * (frame.crown.top - frame.crown.base))
    tone = min(1.0, max(0.0, 0.55 * depth + dice.draw((-0.05, 0.45))))
    return Leaf(index, foot, base, along, light, width, tone)
