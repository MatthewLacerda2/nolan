"""The rules a table's plan keeps: `table_problem` gives the first one it breaks. Pure Python; what any piece of furniture
keeps is in core/furniture/rules.py.
"""
from core.furniture.parts import Bar
from core.furniture.rules import crossing_problem, feet, fold_problem, ground_problem, joint_problem, tip_problem, twist_problem
from core.furniture.solids import inset
from core.rules import Problem, Range

from .measured import SPANS, ratios
from .plan import Plan

MARGIN = 0.03           # how far inside its feet a table's weight falls, m
LEANT = 0.005           # and with someone leaning on it
BROAD = 0.15            # an end that nothing ties to the other stands on a foot this broad both ways, m
ELBOW = 0.05            # how far in from the edge they lean


def table_problem(plan: Plan) -> Problem | None:
    parts = plan.parts          # its meshes are made where a rule asks for them: a twisted bar may have none
    return (twist_problem(parts) or fold_problem(parts, lambda board: plan.solids[board.name][0]) or joint_problem(parts, "table")
            or crossing_problem(parts) or _rack_problem(plan) or _standing_problem(plan) or _seat_problem(plan) or _ratio_problem(plan))


def _rack_problem(plan: Plan) -> Problem | None:
    """Two ends with only the top between them, each on a foot so narrow that the table would sway along its length."""
    base = {p.name: p for p in plan.parts if p.role in ("frame", "feet")}
    links = {name: {j.to for j in p.joins if j.to in base} for name, p in base.items()}
    for name, to in list(links.items()):
        for other in to:
            links[other].add(name)
    left = list(base)
    while left:
        new, end = [left[0]], set()
        while new:
            name = new.pop()
            if name not in end:
                end.add(name)
                new += sorted(links[name] - end)
        left = [name for name in left if name not in end]
        on = [v for name in sorted(end) for m in plan.solids[name] for v in m.verts if v[2] < 1e-4]
        if on and min(max(p[k] for p in on) - min(p[k] for p in on) for k in (0, 1)) < BROAD:
            return Problem(sorted(end)[0], "racks", "nothing but the top ties this end to the other, and its foot is narrow")
    return None


def _standing_problem(plan: Plan) -> Problem | None:
    """A foot off the floor, or a table that tips over, by itself or with someone leaning on its edge anywhere."""
    sleds = [p.name for p in plan.parts if isinstance(p, Bar) and p.closed and p.role == "frame"]
    problem = ground_problem(plan.parts, plan.solids, sleds)
    if problem:
        return problem
    on, (kg, x, y), lean = feet(plan.solids), plan.weight, plan.kind.lean
    problem = tip_problem("table", on, (x, y), MARGIN, "its weight falls")
    for px, py in inset(plan.outline, ELBOW):
        both = (x * kg + px * lean) / (kg + lean), (y * kg + py * lean) / (kg + lean)
        problem = problem or tip_problem("table", on, both, LEANT, f"with {lean:.0f} kg at ({px:.2f}, {py:.2f}), {kg:.1f} kg of table stand")
    return problem


def _seat_problem(plan: Plan) -> Problem | None:
    """A table that too few can sit at, or whose rails are in the way of their knees."""
    sitter, least = plan.kind.sitter, plan.kind.persons[0]
    if len(plan.places) < least:
        return Problem("places", "no room to sit", f"{len(plan.places)} seats go under it, not {least}")
    need = sitter.seat_height[1] + sitter.thigh
    if plan.knee_room < need:
        return Problem("top", "no room for the knees", f"{plan.knee_room:.3f} m under it, not {need:.3f}")
    return None


def _ratio_problem(plan: Plan) -> Problem | None:
    found = ratios(plan)
    for name, (lo, hi) in SPANS[plan.spec.kind].items():
        if not lo <= found[name] <= hi:
            return Problem("table", "unlike a measured one", f"its {name} is {found[name]:.3f}, not {lo} to {hi}")
    return None


def size_ranges(plan: Plan) -> tuple[Range, Range, Range]:
    """The least and the most a table like this one measures over all."""
    held = SPANS[plan.spec.kind]
    return held["width"], held["depth"], held["height"]
