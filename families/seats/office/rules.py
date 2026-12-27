"""The rules an office chair's plan keeps: `office_problem` gives the first one it breaks. Pure Python; what any piece of
furniture keeps is in core/furniture/rules.py."""
import math

from core.furniture.rules import LEVEL, crossing_problem, fold_problem, ground_problem, hull, joint_problem, tip_problem, twist_problem
from core.furniture.soft_solids import soft_mesh
from core.furniture.solids import part_mesh
from core.mesh import FULL, Vec2, bounds
from core.rules import Problem, Range, depth_inside

from ..kinds import GRAVITY
from .base import ARMS
from .bent import BentQuilt, BentSoft
from .kinds import DOWN, EDGE, MARGIN, OUT, SPANS
from .plan import OfficePlan

KIND = "office"
PERSON = 80.0               # kg
STABLE = 0.195              # the least from the axis to the line between two feet, however its castors point, m


def office_problem(plan: OfficePlan) -> Problem | None:
    parts = plan.parts
    unbent = [p.flat if isinstance(p, (BentSoft, BentQuilt)) else p for p in parts]
    return (twist_problem(parts) or fold_problem(unbent, lambda p: soft_mesh(p, FULL)[0] if isinstance(p, (BentSoft, BentQuilt)) else part_mesh(p)[0])
            or joint_problem(parts, KIND) or crossing_problem(parts) or ground_problem(parts, plan.solids) or _feet_problem(plan) or _travel_problem(plan)
            or _tip_problem(plan) or _span_problem(plan))


def _feet_problem(plan: OfficePlan) -> Problem | None:
    """A castor or a glide that is off the floor."""
    for name, meshes in plan.solids.items():
        if "wheel" in name or name.startswith("foot ") and name != "foot ring":
            low = bounds(meshes)[0][2]
            if abs(low) > 10 * LEVEL:
                return Problem(name, "off the ground", f"its lowest point is at z = {low:.5f}")
    return None


def standing_on(plan: OfficePlan) -> list[Vec2]:
    """The outline of its feet at the worst its castors can point: each inward."""
    arms = [p.path[-1] for p in plan.parts if p.name.startswith("base arm")]
    if len(arms) != ARMS:
        return []
    reach = plan.sizes.reach - plan.sizes.trail
    return hull([(x * reach / math.hypot(x, y), y * reach / math.hypot(x, y)) for x, y, _ in arms])


def _travel_problem(plan: OfficePlan) -> Problem | None:
    """A seat that cannot go as low as it is said to."""
    low, high = bounds(plan.solids["hub"])[1][2], bounds(plan.solids["mechanism"])[0][2]
    if high - low < plan.sizes.travel / 2:
        return Problem("column", "too short", f"{(high - low) * 1000:.0f} mm for the seat to go down {plan.sizes.travel * 500:.0f}")
    return None


def loads(plan: OfficePlan) -> list[tuple[float, float, float, str]]:
    """(x, y, kg, how) of where someone bears on the floor, the seat at its highest: on each edge of it, with a push outward, and leaning back."""
    d, push = plan.dims, OUT / (DOWN * GRAVITY) * plan.seat_range[1]
    x, front = d.seat_width / 2 - EDGE + push, plan.sizes.depth / 2 - EDGE + push
    return [(0.0, 0.0, PERSON, "upright"), (0.0, -front, DOWN, "on its front edge"), (x, 0.0, DOWN, "on its right edge"), (-x, 0.0, DOWN, "on its left edge"),
            (0.0, plan.sizes.depth / 2 - EDGE + push, DOWN, "leaning back")]


def _tip_problem(plan: OfficePlan) -> Problem | None:
    on, (weight, x, y) = standing_on(plan), plan.weight
    if len(on) < 3:
        return Problem(KIND, "tips over", "its base has not five arms")
    stable = depth_inside((0.0, 0.0), on)
    if stable < STABLE:
        return Problem(KIND, "tips over", f"its feet are {stable * 1000:.0f} mm from its axis, not {STABLE * 1000:.0f}")
    problem = tip_problem(KIND, on, (x, y), MARGIN, "its weight falls")
    for sx, sy, kg, how in loads(plan):
        both = ((x * weight + sx * kg) / (weight + kg), (y * weight + sy * kg) / (weight + kg))
        problem = problem or tip_problem(KIND, on, both, MARGIN, f"with a person {how},")
    return problem


def found(plan: OfficePlan) -> dict[str, float]:
    """Its measures, by the names of its type's spans."""
    d = plan.dims
    out = {"seat height": d.seat_height, "seat depth": d.seat_depth, "seat width": d.seat_width, "height": d.height, "width over all": d.width, "depth over all": d.depth}
    if d.arm_height is not None:
        out["arm height"] = d.arm_height
    if plan.variants.footring:
        out["footrest under the seat"] = d.seat_height - (d.footrest_height or 0.0)
    return out


def spans(plan: OfficePlan) -> dict[str, Range]:
    """The measured sizes a plan is held to."""
    held = SPANS[plan.variants.type]
    return held if plan.variants.arms != "none" else {k: v for k, v in held.items() if k != "arm height"}


def _span_problem(plan: OfficePlan) -> Problem | None:
    have = found(plan)
    for name, (lo, hi) in spans(plan).items():
        if not lo <= have[name] <= hi:
            return Problem(KIND, "unlike a measured one", f"its {name} is {have[name]:.3f}, not {lo} to {hi}")
    return None


def size_ranges(plan: OfficePlan) -> tuple[Range, Range, Range]:
    held = SPANS[plan.variants.type]
    return held["width over all"], held["depth over all"], held["height"]
