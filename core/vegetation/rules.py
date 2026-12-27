"""The rules that any plant's wood and leaves keep. Pure Python: each gives the first `Problem` it finds. What is true of one
family alone, its outline and its measured sizes, is in that family's rules.
"""
import math

from core.mesh import Vec3, cross, dot, norm, sub
from core.rules import Problem

from .branches import STEM, Branch, Stems, crossing
from .leaf import Leaf, lowest
from .wood import CLEAR

NAMES = ("stem", "limb", "branch", "branchlet", "twig")
PARTED = 1e-6           # a branch starts at most this far off its parent's line, or the ground, m
LOOSE = 1e-3            # and a leaf's stalk this far outside its twig, m
SHARPEST = math.radians(80)     # the most a line turns at one point
COIL = 1.8              # a branch is at most this many times as long as from its start to its end


def wood_problem(branches: tuple[Branch, ...], top: float = 0.0) -> Problem | None:
    """A branch that nothing carries, unless it stands on the ground, or that no wood could be. `top` is the height of
    the feet (`Root.top`): a stem on the ground rises all the way through its own."""
    for index, branch in enumerate(branches):
        name, points = f"{NAMES[branch.order]} {index}", branch.points
        if min(p[2] for p in points) < -1e-9:
            return Problem(name, "below the ground", f"at z = {min(p[2] for p in points):.3f}")
        if any(b > a + 1e-9 for a, b in zip(branch.radii, branch.radii[1:])):
            return Problem(name, "thicker further out", f"its radii are {branch.radii}")
        if branch.parent >= index or (branch.parent < 0 and points[0][2] > PARTED):
            return Problem(name, "floats", "nothing carries it")
        if branch.parent >= 0:
            parent = branches[branch.parent]
            gap = math.dist(points[0], parent.points[branch.node])
            if gap > PARTED:
                return Problem(name, "floats", f"{gap:.3f} m off the {NAMES[parent.order]} that carries it")
            if branch.radii[0] > parent.radii[branch.node] + 1e-9:
                return Problem(name, "thicker than what carries it",
                               f"{branch.radii[0]:.4f} m on {parent.radii[branch.node]:.4f} m")
        if branch.parent < 0:
            over = next((k for k, p in enumerate(points) if p[2] > top + CLEAR), None)
            if over is None or any(b[2] <= a[2] for a, b in zip(points[:over], points[1:over + 1])):
                return Problem(name, "does not rise from its foot", f"it has to climb all the way to {top + CLEAR:.2f} m")
        for a, b, c in zip(points, points[1:], points[2:]):
            if dot(norm(sub(b, a)), norm(sub(c, b))) < math.cos(SHARPEST):
                return Problem(name, "folds back", f"at {tuple(round(x, 2) for x in b)}")
        length, span = sum(math.dist(a, b) for a, b in zip(points, points[1:])), math.dist(points[0], points[-1])
        if length > COIL * span:
            return Problem(name, "coils", f"{length:.1f} m long, its ends {span:.1f} m apart")
    return None


def through_problem(branches: tuple[Branch, ...], foot: float = 0.0) -> Problem | None:
    """A branch that runs through a stem it does not grow on, or two stems on the ground that cross higher than `foot`,
    under which they may be one clump."""
    solid = Stems(branches)
    for index, branch in enumerate(branches):
        through = branch.order != STEM and solid.hit(branch)
        if through:
            return Problem(f"{NAMES[branch.order]} {index}", "runs through a stem",
                           f"{through[1]:.3f} m into stem {through[0]}")
    grounded = [index for index, branch in enumerate(branches) if branch.parent < 0]
    for k, index in enumerate(grounded):
        for other in grounded[:k]:
            over = crossing(branches[index], branches[other], foot)
            if over > 0.0:
                return Problem(f"{NAMES[STEM]} {index}", "runs through a stem", f"{over:.3f} m into stem {other}")
    return None


def leaf_problem(leaves: tuple[Leaf, ...], branches: tuple[Branch, ...], petiole: float, reach: float,
                 corners: tuple[Vec3, ...] = (), ground: float = 0.0) -> Problem | None:
    """A leaf off its branch, off its stalk, which is `petiole` metres at most, or in the ground, at the height `ground`
    (lower for a plant whose leaves hang over its pot). `reach` is its shape's, and so are `corners`, its `points`:
    give them for leaves that grow near the ground, or their middle line alone is looked at."""
    for index, leaf in enumerate(leaves):
        twig = branches[leaf.branch]
        off = _outside(leaf.foot, twig)
        if off > LOOSE:
            return Problem(f"leaf {index}", "floats", f"its stalk starts {off:.3f} m off its twig")
        if math.dist(leaf.foot, leaf.base) > petiole + 1e-6:
            return Problem(f"leaf {index}", "floats", "its blade is off its stalk")
        low = lowest(leaf, corners) if corners else min(leaf.base[2], leaf.base[2] + leaf.along[2] * leaf.width * reach)
        if low < ground:
            return Problem(f"leaf {index}", "below the ground", f"it reaches z = {low:.3f}")
    return None


def _outside(p: Vec3, branch: Branch) -> float:
    """Metres from a point to a branch's surface; 0 inside it."""
    best = 1e9
    for a, b, r in zip(branch.points, branch.points[1:], branch.radii):
        ab, ap = sub(b, a), sub(p, a)
        c = cross(ab, ap)
        t = dot(ap, ab) / dot(ab, ab)
        far = math.sqrt(dot(c, c) / dot(ab, ab)) if 0.0 <= t <= 1.0 else min(math.dist(p, a), math.dist(p, b))
        best = min(best, far - r)
    return max(0.0, best)
