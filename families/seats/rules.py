"""The rules a seat's plan keeps: `seat_problem` gives the first one it breaks. Pure Python; what any piece of furniture
keeps is in core/furniture/rules.py.
"""
from core.furniture.parts import Bar
from core.furniture.rules import crossing_problem, feet, fold_problem, ground_problem, joint_problem, tip_problem, twist_problem
from core.rules import Problem, Range

from .measured import ratios, spans
from .plan import PERSON, Plan, is_leg

MARGIN = 0.03           # how far inside its feet a seat's weight falls, m
SAT = 0.02              # and with a person's on it


def seat_problem(plan: Plan) -> Problem | None:
    parts = plan.parts          # its meshes are made where a rule asks for them: a twisted bar may have none
    return (twist_problem(parts) or fold_problem(parts, lambda board: plan.solids[board.name][0])
            or joint_problem(parts, plan.spec.kind) or crossing_problem(parts) or _standing_problem(plan)
            or _ratio_problem(plan))


def _standing_problem(plan: Plan) -> Problem | None:
    """A leg off the floor, or a seat that tips over, empty or sat on."""
    sleds = [p.name for p in plan.parts if isinstance(p, Bar) and p.closed and is_leg(p)]
    problem = ground_problem(plan.parts, plan.solids, sleds)
    if problem:
        return problem
    kind, on, (weight, x, y) = plan.spec.kind, feet(plan.solids), plan.weight
    problem = tip_problem(kind, on, (x, y), MARGIN, "its weight falls")
    for sx, sy in plan.sat_on:
        both = ((x * weight + sx * PERSON) / (weight + PERSON), (y * weight + sy * PERSON) / (weight + PERSON))
        problem = problem or tip_problem(kind, on, both, SAT, f"with a person at ({sx:.2f}, {sy:.2f}),")
    return problem


def _ratio_problem(plan: Plan) -> Problem | None:
    found = ratios(plan)
    for name, (lo, hi) in spans(plan).items():
        if name in found and not lo <= found[name] <= hi:
            return Problem(plan.spec.kind, "unlike a measured one", f"its {name} is {found[name]:.3f}, not {lo} to {hi}")
    return None


def size_ranges(plan: Plan) -> tuple[Range, Range, Range]:
    """The least and the most a seat like this one measures over all."""
    held = spans(plan)
    return held["width over all"], held["depth over all"], held["height"]
