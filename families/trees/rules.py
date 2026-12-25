"""The rules a tree's plan keeps: `tree_problem` gives the first one it breaks. Pure Python; the ones
on the finished mesh are in core/built.py.
"""
import math

from core.mesh import Vec3, add, cross, dot, norm, scale, sub
from core.rules import Problem, Range

from .growth import LIMB, STEM, Branch
from .kinds import KINDS
from .measured import SPANS, ratios
from .plan import Plan

NAMES = ("stem", "limb", "branch", "branchlet", "twig")
PARTED = 1e-6           # a branch starts at most this far off its parent's line, m
LOOSE = 1e-3            # and a leaf's stalk this far outside its twig, m
OUTSIDE = 1.12          # a stem stays in the crown's envelope, this much wider
SHARPEST = math.radians(80)     # the most a line turns at one point
LEAF_REACH = 0.4        # a leaf ends at most this far off its twig, m
WIDEST = 1.35           # a crown at its widest, of twice its mean radius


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
    return None


def _crown_problem(plan: Plan) -> Problem | None:
    """A stem that leaves the crown, or a limb that runs through a stem it does not grow on."""
    crown, stems = plan.frame.crown, [b for b in plan.branches if b.order == STEM]
    for index, stem in enumerate(stems):
        for p in stem.points:
            if crown.height(0.1) < p[2] < crown.top - 0.3 and not crown.holds(p, OUTSIDE):
                return Problem(f"stem {index}", "cuts the crown's envelope", f"at z = {p[2]:.2f}")
    for index, limb in enumerate(plan.branches):
        if limb.order != LIMB:
            continue
        for k, stem in enumerate(stems):
            if k == limb.parent:
                continue
            depth = _through(limb, stem)
            if depth > 0.0:
                return Problem(f"limb {index}", "runs through a stem", f"{depth:.2f} m into stem {k}")
    return None


def _through(limb: Branch, stem: Branch) -> float:
    """How far a limb's line comes inside a stem's surface; 0 for not at all."""
    worst = 0.0
    for p, r in zip(limb.points[2:], limb.radii[2:]):
        for a, b, wide in zip(stem.points, stem.points[1:], stem.radii):
            if abs(p[2] - a[2]) > 1.0:
                continue
            ab, ap = sub(b, a), sub(p, a)
            t = min(1.0, max(0.0, dot(ap, ab) / dot(ab, ab)))
            worst = max(worst, wide - math.dist(p, add(a, scale(ab, t))))
    return worst


def _leaf_problem(plan: Plan) -> Problem | None:
    longest = KINDS[plan.spec.kind].petiole[1] + 1e-6
    for index, leaf in enumerate(plan.leaves):
        twig = plan.branches[leaf.branch]
        off = _outside(leaf.foot, twig)
        if off > LOOSE:
            return Problem(f"leaf {index}", "floats", f"its stalk starts {off:.3f} m off its twig")
        if math.dist(leaf.foot, leaf.base) > longest:
            return Problem(f"leaf {index}", "floats", "its blade is off its stalk")
        if min(leaf.base[2], leaf.base[2] + leaf.along[2] * leaf.width) < 0.0:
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
    crown = plan.frame.crown
    across = (1.2 * crown.radius, 2 * WIDEST * crown.radius + 2 * LEAF_REACH)
    return across, across, (0.85 * crown.top, 1.18 * crown.top + LEAF_REACH)
