"""What a plant's foliage becomes at a coarser level of detail: fewer and larger leaves over the same area. Pure Python.

This is stochastic simplification (Cook, Halstead, Planck, Ryu: "Stochastic Simplification of Aggregate Detail", 2007). The
plan has every leaf; a level keeps a share of them, by an order that hangs on a leaf's place in the plan alone, and makes
each larger, so that all together have the area they had. What a level keeps, every finer one does too, and each kept leaf
grows about its own middle, so nothing moves where the level changes (or about the point that its plainer shape gives as its
`middle`, as the tip of what stands in a clipped skin).
"""
import math
from collections.abc import Collection, Sequence

from core.mesh import Vec3, add, cross, scale

from .branches import Branch
from .leaf import Coarser, Leaf, Shape

TURN = (math.sqrt(5) - 1) / 2       # each place in the order is this much further round a circle: any share of it is spread evenly
STUB = 4.0                          # a twig among leaves that is no longer than so many times the slack does not show


def kept(count: int, share: float) -> list[int]:
    """Which of `count` things in a row stay where a level keeps a `share` of them, the first always: evenly along the row,
    and all of what a smaller share keeps."""
    return [k for k in range(count) if k * TURN % 1.0 < share]


def coarser(leaves: Sequence[Leaf], full: Shape, levels: Coarser, level: int) -> tuple[tuple[Leaf, ...], Shape]:
    """The leaves of a level and the plainer shape that each has there. `full` is their shape at level 0, and `levels` what it is
    at the others, as `leaf.COARSER` has it for a tree's."""
    if not level or not leaves:
        return tuple(leaves), full
    plain, share = levels[level - 1]
    some = [leaves[k] for k in kept(len(leaves), share)]
    had, has = (sum(leaf.width ** 2 for leaf in own) for own in (leaves, some))
    larger = math.sqrt(full.area * had / (plain.area * has))
    return tuple(_grown(leaf, larger, full.middle, plain.middle) for leaf in some), plain


def _grown(leaf: Leaf, larger: float, was: Vec3, now: Vec3) -> Leaf:
    """A leaf made larger about the middle of its blade, which is at `was` of its old width and at `now` of its new one."""
    width = larger * leaf.width
    x, y, z = (a * leaf.width - b * width for a, b in zip(was, now))
    base = add(leaf.base, add(scale(cross(leaf.along, leaf.face), x), add(scale(leaf.along, y), scale(leaf.face, z))))
    return leaf._replace(base=base, width=width)


def hidden(branches: Sequence[Branch], order: int, slack: float, leafy: bool) -> Collection[int]:
    """The branches of the last `order`, which carry no other, that are too short to show: among leaves a longer one is."""
    most = slack * (STUB if leafy else 1.0)
    return frozenset(k for k, branch in enumerate(branches) if branch.order == order
                     and sum(map(math.dist, branch.points, branch.points[1:])) < most)
