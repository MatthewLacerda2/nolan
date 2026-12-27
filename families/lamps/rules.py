"""The rules a lamp's plan keeps: `lamp_problem` gives the first one it breaks. Pure Python; what any piece of furniture keeps is in
core/furniture/rules.py.
"""
import math

from core.furniture.parts import Slab
from core.furniture.rules import crossing_problem, feet, fold_problem, ground_problem, joint_problem, side_problem, tip_problem, twist_problem
from core.rules import FLOOR, Problem, Range

from .balance import SLOPE, STRETCHED
from .measured import SPANS, ratios
from .plan import Plan


def lamp_problem(plan: Plan) -> Problem | None:
    parts = plan.parts          # its meshes are made where a rule asks for them: a twisted bar may have none
    return (twist_problem(parts) or fold_problem([p for p in parts if isinstance(p, Slab)], lambda board: plan.solids[board.name][0])
            or joint_problem(parts, "lamp", plan.side) or crossing_problem(parts) or _placed_problem(plan) or _light_problem(plan) or _ratio_problem(plan))


def _placed_problem(plan: Plan) -> Problem | None:
    """A lamp past the floor, the ceiling or the wall it is at; or one that stands and tips over."""
    if plan.side != FLOOR:          # it hangs, or something holds it
        return side_problem(plan.solids, plan.side)
    problem = ground_problem(plan.parts, plan.solids)
    if problem:
        return problem
    on, (_, x, y, z) = feet(plan.solids), plan.weight
    problem = tip_problem("lamp", on, (x, y), z * math.tan(SLOPE), "on a slope of 6 degrees, its weight falls")
    far = plan.stretched()
    if problem or not far:
        return problem
    return tip_problem("lamp", feet(far.solids), far.weight[1:3], STRETCHED, "with its arm stretched out, its weight falls")


def _light_problem(plan: Plan) -> Problem | None:
    """A light that is not where a bulb is, or inside its glass."""
    boxes = [p.box for p in plan.parts if p.role in ("bulb", "shade")]
    for k, light in enumerate(plan.lights):
        if not any(all(lo[i] - 0.03 <= light.at[i] <= hi[i] + 0.03 for i in range(3)) for lo, hi in boxes):
            return Problem(f"light {k}", "is not in its lamp", f"at {tuple(round(c, 3) for c in light.at)}")
    return None


def _ratio_problem(plan: Plan) -> Problem | None:
    found = ratios(plan)
    for name, (lo, hi) in SPANS[plan.spec.kind].items():
        if not lo <= found[name] <= hi:
            return Problem("lamp", "unlike a measured one", f"its {name} is {found[name]:.3f}, not {lo} to {hi}")
    return None


def size_ranges(plan: Plan) -> tuple[Range, Range, Range]:
    """The least and the most a lamp like this one measures over all."""
    held, drop = SPANS[plan.spec.kind], plan.sizes.drop
    return held["width"], held["depth"], (held["height"][0] + drop, held["height"][1] + drop)
