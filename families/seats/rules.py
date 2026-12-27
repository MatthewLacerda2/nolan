"""The rules a seat's plan keeps: `seat_problem` gives the first one it breaks. Pure Python; what any piece of furniture
keeps is in core/furniture/rules.py.
"""
from core.furniture.parts import Bar
from core.furniture.rules import crossing_problem, feet, fold_problem, ground_problem, joint_problem, tip_problem, twist_problem
from core.rules import Problem, Range

from .measured import ratios, spans
from .plan import Plan, is_leg

MARGIN = 0.03           # how far inside its feet a seat's weight falls, m
ROOM = 0.23             # from the middle of one of several people to an arm's near side at least, m


def seat_problem(plan: Plan) -> Problem | None:
    parts = plan.parts          # its meshes are made where a rule asks for them: a twisted bar may have none
    return (twist_problem(parts) or fold_problem(parts, lambda board: plan.solids[board.name][0])
            or joint_problem(parts, plan.spec.kind) or crossing_problem(parts) or _standing_problem(plan)
            or _room_problem(plan) or _ratio_problem(plan))


def _standing_problem(plan: Plan) -> Problem | None:
    """A leg off the floor, or a seat that tips over, empty or sat on."""
    sleds = [p.name for p in plan.parts if isinstance(p, Bar) and p.closed and is_leg(p)]
    problem = ground_problem(plan.parts, plan.solids, sleds)
    if problem:
        return problem
    kind, on, (weight, x, y) = plan.spec.kind, feet(plan.solids), plan.weight
    problem = tip_problem(kind, on, (x, y), MARGIN, "its weight falls")
    for sx, sy, load in plan.loads:
        both = ((x * weight + sx * load.kg) / (weight + load.kg), (y * weight + sy * load.kg) / (weight + load.kg))
        problem = problem or tip_problem(kind, on, both, load.margin, f"with a person at ({sx:.2f}, {sy:.2f}),")
    return problem


def _room_problem(plan: Plan) -> Problem | None:
    """People side by side, one of whom sits against an arm, or has no place between them."""
    places, walls = plan.sitting, [x for pair in plan.stretches for x in pair]
    if len(places) != plan.variants.persons:
        return Problem(plan.spec.kind, "no room", f"{plan.variants.persons} do not sit evenly in {len(plan.stretches)} stretches")
    near = min(abs(x - wall) for x, _, _ in places for wall in walls)
    if plan.variants.arms and len(places) > 1 and near < ROOM:
        return Problem(plan.spec.kind, "no room", f"someone's middle is {near * 100:.1f} cm from an arm, not {ROOM * 100:.0f}")
    return None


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
