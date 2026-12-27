"""The rules a tree's plan keeps: `tree_problem` gives the first one it breaks. Pure Python; the ones
on wood and leaves are in core/vegetation/rules.py, those on the finished mesh in core/built.py.
"""
from core.rules import Problem, Range
from core.vegetation.branches import STEM
from core.vegetation.leaf import SHAPES
from core.vegetation.rules import leaf_problem, through_problem, wood_problem

from .measured import ratios, spans
from .plan import Plan

OUTSIDE = 1.12          # a stem stays in the crown's envelope, this much wider
LEAF_REACH = 0.4        # a leaf ends at most this far off its twig, m
WIDEST, SLIMMEST = 1.25, 1.43   # a crown's width, of twice its mean radius times the furthest a limb reaches,
#                                 and of that radius times the least


def tree_problem(plan: Plan) -> Problem | None:
    species = plan.spec.species
    return (wood_problem(plan.branches) or _crown_problem(plan)
            or leaf_problem(plan.leaves, plan.branches, species.petiole[1], SHAPES[species.leaf].reach)
            or _ratio_problem(plan))


def _crown_problem(plan: Plan) -> Problem | None:
    """A stem that leaves the crown, or a branch that runs through a stem it does not grow on."""
    crown, stems = plan.frame.crown, [b for b in plan.branches if b.order == STEM]
    for index, stem in enumerate(stems):
        for p in stem.points:
            if crown.height(0.1) < p[2] < crown.top - 0.3 and not crown.holds(p, OUTSIDE):
                return Problem(f"stem {index}", "cuts the crown's envelope", f"at z = {p[2]:.2f}")
    return through_problem(plan.branches)


def _ratio_problem(plan: Plan) -> Problem | None:
    found = ratios(plan)
    for name, (lo, hi) in spans(plan.spec).items():
        if name in found and not lo <= found[name] <= hi:
            return Problem("tree", "unlike a measured one", f"its {name} is {found[name]:.2f}, not {lo} to {hi}")
    return None


def size_ranges(plan: Plan) -> tuple[Range, Range, Range]:
    """The least and the most a tree of this trunk measures, leaves included."""
    crown, (least, furthest) = plan.frame.crown, plan.spec.species.limb_reach
    across = (SLIMMEST * least * crown.radius, 2 * WIDEST * furthest * crown.radius + 2 * LEAF_REACH)
    return across, across, (0.85 * crown.top, 1.18 * crown.top + LEAF_REACH)
