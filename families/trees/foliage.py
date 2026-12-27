"""Which of a tree's branches bear leaves, and how many there are. Pure Python, no mesh. Where on them each sits and how it is
turned is core/vegetation/foliage.py's.
"""
import math

from core.streams import Streams
from core.vegetation.branches import BRANCH, TWIG, Branch
from core.vegetation.foliage import Habit, Shoot, along_shoots, on_spurs, shoot
from core.vegetation.leaf import SHAPES, Leaf

from .kinds import Species
from .structure import Frame

SHOOT = 0.55            # metres at the end of a branch that is no twig which bear leaves too
SPARSE = 0.7            # of the least leaf area drawn: a crown with few shoots has its leaves closer, to make this


def plan_leaves(branches: tuple[Branch, ...], frame: Frame, species: Species, seeded: Streams) -> tuple[Leaf, ...]:
    """The leaves of a tree, evenly along its shoots or on its spurs, which are its twigs."""
    count, crown = leaf_count(branches, species, seeded), frame.crown
    habit = Habit(species.leaf_width, species.petiole, (0.0, 0.0, crown.height(0.3)),
                  max(crown.radius, 0.5 * (crown.top - crown.base)))
    if species.cluster:
        spurs = [index for index, branch in enumerate(branches) if branch.order == TWIG]
        return on_spurs(branches, spurs, count, habit, seeded)
    return along_shoots(branches, _shoots(branches), count, habit, seeded)


def leaf_count(branches: tuple[Branch, ...], species: Species, seeded: Streams) -> float:
    """About how many leaves a tree bears: as many as give the crown the leaf area drawn for the ground it
    covers, or as its shoots have room for, but never so few that it looks bare."""
    width = sum(species.leaf_width) / 2
    xs, ys, _ = zip(*(p for branch in branches[1:] for p in branch.points))
    ground = math.pi * (max(xs) - min(xs) + max(ys) - min(ys)) ** 2 / 16
    per_area = ground / (SHAPES[species.leaf].area * width ** 2)
    wanted = seeded("leaf area").draw(species.leaf_area) * per_area
    if species.cluster:
        room = (species.cluster - 0.5) * sum(branch.order == TWIG for branch in branches)
    else:
        room = sum(shoot.run for shoot in _shoots(branches)) / species.leaf_spacing
    return min(wanted, max(room, SPARSE * species.leaf_area[0] * per_area))


def _shoots(branches: tuple[Branch, ...]) -> list[Shoot]:
    """The parts of the branches that bear leaves: a twig's all, a larger one's end."""
    return [shoot(index, branch, math.inf if branch.order == TWIG else SHOOT)
            for index, branch in enumerate(branches) if branch.order >= BRANCH]
