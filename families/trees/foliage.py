"""Where a tree's leaves sit and how each is turned. Pure Python, no mesh.

A plane carries its leaves one by one, to either side of the shoots at the ends of its branches,
on long stalks, each blade turned to the light: up, and out from the crown.
"""
import math
from typing import NamedTuple

from core.mesh import Vec3, add, cross, dot, norm, scale, sub
from core.streams import Stream, Streams

from .growth import BRANCH, TWIG, Branch
from .kinds import Species
from .structure import Frame

BARE_FOOT = 0.12        # of a twig's length without leaves
SHOOT = 0.55            # metres at the end of a branch that is no twig which bear leaves too


class Leaf(NamedTuple):
    branch: int         # what it grows on
    foot: Vec3          # where its stalk leaves, on that branch's line
    base: Vec3          # where the blade starts
    along: Vec3         # from there to the blade's tip
    face: Vec3          # its upper side
    width: float
    tone: float         # 0 the darkest to 1 the lightest of the tree's greens


def plan_leaves(branches: tuple[Branch, ...], frame: Frame, species: Species, seeded: Streams) -> tuple[Leaf, ...]:
    """The leaves of a tree: one every `leaf_spacing` along its shoots, or as far apart as gives the crown
    the leaf area drawn for the ground it covers."""
    shoots = [(index, *_shoot(branch)) for index, branch in enumerate(branches) if branch.order >= BRANCH]
    width = sum(species.leaf_width) / 2
    area = seeded("leaf area").draw(species.leaf_area) * math.pi * frame.crown.radius ** 2
    apart = max(species.leaf_spacing, sum(run for _, _, run in shoots) * species.blade * width ** 2 / area)
    middle = (0.0, 0.0, frame.crown.height(0.3))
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
                leaves.append(_leaf(index, foot, axis, side, middle, frame, species, turning))
                side = -side
                want += apart * spacing.draw((0.7, 1.3))
            gone += step
    return tuple(leaves)


def _shoot(branch: Branch) -> tuple[float, float]:
    """Where along a branch its leaves begin, and the metres that bear them."""
    length = sum(map(math.dist, branch.points, branch.points[1:]))
    first = BARE_FOOT * length if branch.order == TWIG else max(0.4 * length, length - SHOOT)
    return first, length - first


def _leaf(index: int, foot: Vec3, axis: Vec3, side: float, middle: Vec3, frame: Frame, species: Species,
          dice: Stream) -> Leaf:
    out = norm(sub(foot, middle))
    across = cross(axis, (0.0, 0.0, 1.0))
    across = norm(across) if dot(across, across) > 1e-4 else (1.0, 0.0, 0.0)
    stalk = norm(add(add(scale(axis, dice.draw((0.3, 0.9))), scale(across, side)),
                     (0.0, 0.0, dice.draw((-0.25, 0.5)))))
    width = dice.draw(species.leaf_width)
    base = add(foot, scale(stalk, dice.draw(species.petiole)))
    light = norm(add(add((0.0, 0.0, 1.0), scale(out, 0.75)),
                     (dice.draw((-0.55, 0.55)), dice.draw((-0.55, 0.55)), 0.0)))
    along = add(add(stalk, scale(out, 0.35)), (0.0, 0.0, dice.draw((-0.75, -0.05))))
    along = norm(sub(along, scale(light, dot(along, light))))
    depth = math.dist(foot, middle) / max(frame.crown.radius, 0.5 * (frame.crown.top - frame.crown.base))
    tone = min(1.0, max(0.0, 0.55 * depth + dice.draw((-0.05, 0.45))))
    return Leaf(index, foot, base, along, light, width, tone)
