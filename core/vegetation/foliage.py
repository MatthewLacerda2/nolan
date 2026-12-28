"""Where a plant's leaves sit and how each is turned. Pure Python, no mesh.

Leaves stand one by one, to either side of the shoots at the ends of the branches, or together at the end of a
spur, each blade turned to the light: up, and out from the middle of the plant. Which branches bear leaves, and how
many there are, the family says.
"""
import math
from dataclasses import dataclass
from typing import NamedTuple

from core.mesh import Vec3, add, cross, dot, norm, scale, sub
from core.streams import Stream, Streams

from .branches import Branch
from .leaf import Leaf
from .paint import noise

OUTWARD = 1.2           # how far a blade faces out from the plant, to its 1 up
BARE_FOOT = 0.12        # of a twig's length without leaves


@dataclass(frozen=True)
class Habit:
    """What the leaves of one plant have in common."""
    width: tuple[float, float]      # of a blade, m
    petiole: tuple[float, float]    # the length of its stalk, m
    middle: Vec3                    # of the plant: the leaves face away from it. A climber has its own (families/plants/climbing/leaves.py)
    size: float                     # from there to the plant's edge, m: the nearer a leaf is to that, the lighter


class Shoot(NamedTuple):
    """The part of a branch that bears leaves."""
    branch: int         # its index
    first: float        # where along it they begin, m
    run: float          # the metres that bear them


def shoot(index: int, branch: Branch, most: float = math.inf) -> Shoot:
    """Where a branch bears leaves: on all of it but its foot, or, with `most`, on its last metres alone, so many or 0.6
    of its length at most."""
    length = sum(map(math.dist, branch.points, branch.points[1:]))
    first = BARE_FOOT * length if most == math.inf else max(0.4 * length, length - most)
    return Shoot(index, first, length - first)


def along_shoots(branches: tuple[Branch, ...], shoots: list[Shoot], count: float, habit: Habit,
                 seeded: Streams) -> tuple[Leaf, ...]:
    """About `count` leaves, evenly along the shoots, to either side by turns; none without a shoot."""
    if not shoots or count <= 0:
        return ()
    apart = sum(shoot.run for shoot in shoots) / count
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
                leaves.append(_leaf(index, foot, axis, _beside(axis, side), habit, turning))
                side = -side
                want += apart * spacing.draw((0.7, 1.3))
            gone += step
    return tuple(leaves)


def thinned(leaves: tuple[Leaf, ...], share: float, salt: int, patch: float) -> tuple[Leaf, ...]:
    """The leaves that are left once a share of them is down: whole patches, about `patch` metres across, go first,
    those at the plant's edge soonest."""
    loose = [noise(leaf.base, patch, salt) + 0.7 * noise(leaf.base, 0.02, salt + 1) + 0.3 * leaf.tone for leaf in leaves]
    order = sorted(range(len(leaves)), key=lambda k: (loose[k], k))
    return tuple(leaves[k] for k in sorted(order[:len(leaves) - round(share * len(leaves))]))


def on_spurs(branches: tuple[Branch, ...], spurs: list[int], count: float, habit: Habit,
             seeded: Streams) -> tuple[Leaf, ...]:
    """About `count` leaves, a few round the end of each of the branches whose indices are `spurs`; none without a spur."""
    if not spurs:
        return ()
    each = count / len(spurs)
    leaves = []
    for index in spurs:
        branch = branches[index]
        spur, turning = seeded("spur", *branch.place), seeded("leaves", *branch.place)
        here, turn = int(each + spur.share()), spur.draw((0.0, 2 * math.pi))
        axis = norm(sub(branch.points[-1], branch.points[-2]))
        one = _beside(axis, 1.0)
        two = cross(axis, one)
        for k in range(here):
            way = turn + 2 * math.pi * k / here
            out = add(scale(one, math.cos(way)), scale(two, math.sin(way)))
            leaves.append(_leaf(index, branch.points[-1], axis, out, habit, turning))
    return tuple(leaves)


def _beside(axis: Vec3, side: float) -> Vec3:
    """The way out of a shoot, level, to one of its sides."""
    across = cross(axis, (0.0, 0.0, 1.0))
    return scale(norm(across), side) if dot(across, across) > 1e-4 else (side, 0.0, 0.0)


def _leaf(index: int, foot: Vec3, axis: Vec3, across: Vec3, habit: Habit, dice: Stream) -> Leaf:
    out = norm(sub(foot, habit.middle))
    stalk = norm(add(add(scale(axis, dice.draw((0.3, 0.9))), across),
                     (0.0, 0.0, dice.draw((-0.25, 0.5)))))
    width = dice.draw(habit.width)
    base = add(foot, scale(stalk, dice.draw(habit.petiole)))
    light = norm(add((OUTWARD * out[0], OUTWARD * out[1], 1.0 + 0.75 * out[2]),
                     (dice.draw((-0.55, 0.55)), dice.draw((-0.55, 0.55)), 0.0)))
    along = add(add(stalk, scale(out, 0.35)), (0.0, 0.0, dice.draw((-0.75, -0.05))))
    along = norm(sub(along, scale(light, dot(along, light))))
    depth = math.dist(foot, habit.middle) / habit.size
    tone = min(1.0, max(0.0, 0.55 * depth + dice.draw((-0.05, 0.45))))
    return Leaf(index, foot, base, along, light, width, tone)
