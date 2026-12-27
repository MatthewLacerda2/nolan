"""The rules a tree's plan keeps: `tree_problem` gives the first one it breaks. Pure Python; the ones
on the finished mesh are in core/built.py.
"""
import math

from core.mesh import Vec3, add, cross, dot, norm, scale, sub
from core.rules import Problem, Range

from .growth import STEM, Branch, Stems
from .kinds import KINDS
from .leaf import SHAPES
from .measured import SPANS, ratios
from .plan import Plan

NAMES = ("stem", "limb", "branch", "branchlet", "twig")
PARTED = 1e-6           # a branch starts at most this far off its parent's line, m
LOOSE = 1e-3            # and a leaf's stalk this far outside its twig, m
OUTSIDE = 1.12          # a stem stays in the crown's envelope, this much wider
SHARPEST = math.radians(80)     # the most a line turns at one point
COIL = 1.8              # a branch is at most this many times as long as from its start to its end
LEAF_REACH = 0.4        # a leaf ends at most this far off its twig, m
WIDEST, SLIMMEST = 1.25, 1.43   # a crown's width, of twice its mean radius times the furthest a limb reaches,
#                                 and of that radius times the least


def tree_problem(plan: Plan) -> Problem | None:
    return (_wood_problem(plan.branches) or _crown_problem(plan) or _leaf_problem(plan)
            or _ratio_problem(plan))


def _wood_problem(branches: tuple[Branch, ...]) -> Problem | None:
    for index, branch in enumerate(branches):
        name, points = f"{NAMES[branch.order]} {index}", branch.points
        if min(p[2] for p in points) < -1e-9:
            return Problem(name, "below the ground", f"at z = {min(p[2] for p in points):.3f}")
        if any(b > a + 1e-9 for a, b in zip(branch.radii, branch.radii[1:])):
            return Problem(name, "thicker further out", f"its radii are {branch.radii}")
        if index and not 0 <= branch.parent < index:
            return Problem(name, "floats", "nothing carries it")
        if index:
            parent = branches[branch.parent]
            gap = math.dist(points[0], parent.points[branch.node])
            if gap > PARTED:
                return Problem(name, "floats", f"{gap:.3f} m off the {NAMES[parent.order]} that carries it")
            if branch.radii[0] > parent.radii[branch.node] + 1e-9:
                return Problem(name, "thicker than what carries it",
                               f"{branch.radii[0]:.4f} m on {parent.radii[branch.node]:.4f} m")
        for a, b, c in zip(points, points[1:], points[2:]):
            if dot(norm(sub(b, a)), norm(sub(c, b))) < math.cos(SHARPEST):
                return Problem(name, "folds back", f"at {tuple(round(x, 2) for x in b)}")
        length, span = sum(math.dist(a, b) for a, b in zip(points, points[1:])), math.dist(points[0], points[-1])
        if length > COIL * span:
            return Problem(name, "coils", f"{length:.1f} m long, its ends {span:.1f} m apart")
    return None


def _crown_problem(plan: Plan) -> Problem | None:
    """A stem that leaves the crown, or a branch that runs through a stem it does not grow on."""
    crown, stems = plan.frame.crown, [b for b in plan.branches if b.order == STEM]
    for index, stem in enumerate(stems):
        for p in stem.points:
            if crown.height(0.1) < p[2] < crown.top - 0.3 and not crown.holds(p, OUTSIDE):
                return Problem(f"stem {index}", "cuts the crown's envelope", f"at z = {p[2]:.2f}")
    solid = Stems(plan.branches)
    for index, branch in enumerate(plan.branches):
        through = branch.order != STEM and solid.hit(branch)
        if through:
            return Problem(f"{NAMES[branch.order]} {index}", "runs through a stem",
                           f"{through[1]:.3f} m into stem {through[0]}")
    return None


def _leaf_problem(plan: Plan) -> Problem | None:
    species = KINDS[plan.spec.kind]
    longest, reach = species.petiole[1] + 1e-6, SHAPES[species.leaf].reach
    for index, leaf in enumerate(plan.leaves):
        twig = plan.branches[leaf.branch]
        off = _outside(leaf.foot, twig)
        if off > LOOSE:
            return Problem(f"leaf {index}", "floats", f"its stalk starts {off:.3f} m off its twig")
        if math.dist(leaf.foot, leaf.base) > longest:
            return Problem(f"leaf {index}", "floats", "its blade is off its stalk")
        if min(leaf.base[2], leaf.base[2] + leaf.along[2] * leaf.width * reach) < 0.0:
            return Problem(f"leaf {index}", "below the ground", f"at z = {leaf.base[2]:.2f}")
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


def _ratio_problem(plan: Plan) -> Problem | None:
    found = ratios(plan)
    for name, (lo, hi) in SPANS[plan.spec.kind].items():
        if name in found and not lo <= found[name] <= hi:
            return Problem("tree", "unlike a measured one", f"its {name} is {found[name]:.2f}, not {lo} to {hi}")
    return None


def size_ranges(plan: Plan) -> tuple[Range, Range, Range]:
    """The least and the most a tree of this trunk measures, leaves included."""
    crown, (least, furthest) = plan.frame.crown, KINDS[plan.spec.kind].limb_reach
    across = (SLIMMEST * least * crown.radius, 2 * WIDEST * furthest * crown.radius + 2 * LEAF_REACH)
    return across, across, (0.85 * crown.top, 1.18 * crown.top + LEAF_REACH)
