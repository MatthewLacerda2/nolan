"""The rules a sofa's or an armchair's plan keeps: `sofa_problem` gives the first one it breaks. Pure Python; what any piece of
furniture keeps is in core/furniture/rules.py."""
import math

from core.furniture.parts import Bar
from core.furniture.rules import crossing_problem, feet, fold_problem, ground_problem, joint_problem, tip_problem, twist_problem
from core.mesh import Vec3
from core.rules import Problem, Range

from .kinds import SOFT_KINDS
from .plan import SMALLEST, SofaPlan
from .recipes import Place, turned

MARGIN = 0.05           # how far inside its feet an empty one's weight falls, m
LOADED = 0.01           # and with someone on it
PERSON = 80.0           # kg
SHINS = 0.55            # from the middle of a place to the shins of who sits there, m
ROOM = 0.23             # from the middle of one of several people to an arm at least, m


def sofa_problem(plan: SofaPlan) -> Problem | None:
    parts = plan.parts
    return (twist_problem(parts) or fold_problem(parts, lambda part: plan.solids[part.name][0]) or joint_problem(parts, plan.spec.kind)
            or crossing_problem(parts) or _standing_problem(plan) or _place_problem(plan) or _span_problem(plan))


def _standing_problem(plan: SofaPlan) -> Problem | None:
    sleds = [p.name for p in plan.parts if isinstance(p, Bar) and p.closed and p.box[0][2] < plan.sizes.seat / 4]
    problem = ground_problem(plan.parts, plan.solids, sleds)
    if problem:
        return problem
    kind, on, (weight, x, y) = plan.spec.kind, feet(plan.solids), plan.weight
    problem = tip_problem(kind, on, (x, y), MARGIN, "its weight falls")
    for sx, sy, how in plan.loads:
        both = tuple((a * weight + b * PERSON) / (weight + PERSON) for a, b in ((x, sx), (y, sy)))
        problem = problem or tip_problem(kind, on, both, LOADED, f"with a person {how} at ({sx:.2f}, {sy:.2f}),")
    return problem


def _place_problem(plan: SofaPlan) -> Problem | None:
    """Someone who sits on no cushion, or too near an arm or each other; or a pillow with no room for one."""
    v = plan.variants
    if len(plan.places) != v.persons:
        return Problem(plan.spec.kind, "no room", f"{len(plan.places)} places for {v.persons}")
    low, high = plan.sizes.seat - 0.04, plan.sizes.seat + 0.03
    for x, y, z in plan.sitting:
        if not low < z < high:
            return Problem(plan.spec.kind, "no seat", f"it is {z:.3f} m high at ({x:.2f}, {y:.2f}), not {low:.3f} to {high:.3f}")
    if plan.sizes.share / 2 < ROOM:
        return Problem(plan.spec.kind, "no room", f"someone's middle is {plan.sizes.share * 50:.1f} cm from the next one's share, not {ROOM * 100:.0f}")
    for place in plan.places:
        for shin in shins(place):
            hit = next((p.name for p in plan.parts if p.depth(shin, close=True) > 0.0), None)
            if hit:
                return Problem(plan.spec.kind, "no room for the legs", f"of someone at ({place.at[0]:.2f}, {place.at[1]:.2f}): they are in the {hit}")
    for spot in plan.pillows:
        if min(spot["largest"]) < SMALLEST or not low - 0.04 < spot["position"][2] < high:
            return Problem(plan.spec.kind, "no room for a pillow", f"{spot}")
    return None


def shins(place: Place) -> list[Vec3]:
    """Points of the two shins of someone who sits there."""
    return [(*turned((side * 0.08, -SHINS), place.facing, place.at), z) for side in (-1, 1) for z in (0.06, 0.18, 0.30)]


def found(plan: SofaPlan) -> dict[str, float]:
    """Its measures, by the names of its kind's spans."""
    d = plan.dims
    out = {"seat height": d.seat_height, "seat depth": d.seat_depth, "height": d.height, "width over all": d.width, "depth over all": d.depth,
           "back angle": math.degrees(plan.sizes.lean)}
    return out if d.arm_height is None else {**out, "arm height": d.arm_height}


CORNER_DEPTH: Range = (1.35, 2.80)      # from the back of a corner sofa to the front of its return, m


def spans(plan: SofaPlan) -> dict[str, Range]:
    """The measured sizes a plan is held to: its kind's, and a corner's own depth."""
    held = SOFT_KINDS[plan.spec.kind].spans
    return held if plan.variants.corner == "none" else {**held, "depth over all": CORNER_DEPTH}


def _span_problem(plan: SofaPlan) -> Problem | None:
    held = spans(plan)
    for name, value in found(plan).items():
        lo, hi = held[name]
        if not lo <= value <= hi:
            return Problem(plan.spec.kind, "unlike a measured one", f"its {name} is {value:.3f}, not {lo} to {hi}")
    return None


def size_ranges(plan: SofaPlan) -> tuple[Range, Range, Range]:
    held = spans(plan)
    return held["width over all"], held["depth over all"], held["height"]
