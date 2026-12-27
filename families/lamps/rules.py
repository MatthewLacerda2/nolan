"""The rules a lamp's plan keeps: `lamp_problem` gives the first one it breaks. Pure Python; what any piece of furniture keeps is in
core/furniture/rules.py.
"""
import math
from collections.abc import Sequence

from core.furniture.parts import Bar, Slab, meet
from core.furniture.rules import crossing_problem, feet, fold_problem, ground_problem, joint_problem, side_problem, tip_problem, twist_problem
from core.mesh import dot, sub
from core.rules import FLOOR, Problem, Range

from .balance import SLOPE, STRETCHED
from .measured import SPANS, ratios
from .plan import Plan
from .shell import Shell

Point = tuple[float, float]
THROUGH = 0.004                 # a joint this deep is a screw through the wall of a shade, m
EDGE = 0.001                    # of a rim, m
RING = 9                        # samples to each section of a bar, its middle first (`Bar.ring`)


def lamp_problem(plan: Plan) -> Problem | None:
    parts = plan.parts          # its meshes are made where a rule asks for them: a twisted bar may have none
    return (twist_problem(parts) or fold_problem([p for p in parts if isinstance(p, Slab)], lambda board: plan.solids[board.name][0])
            or joint_problem(parts, "lamp", plan.side) or crossing_problem(parts) or _pierced_problem(plan) or _placed_problem(plan) or _light_problem(plan) or _ratio_problem(plan))


def _pierced_problem(plan: Plan) -> Problem | None:
    """A rod that goes through the wall of a shade or a glass: that is thinner than the crossing rule can tell."""
    for shell in (p for p in plan.parts if isinstance(p, Shell) and p.role == "shade"):
        lo, hi = shell.box
        wall = [(h + EDGE * way, r) for (h, r), way in zip(shell.line, (1, *(0,) * (len(shell.line) - 2), -1))]        # its rims rest on what holds them
        for bar in plan.parts:
            if not isinstance(bar, Bar) or not meet(bar.box, shell.box) or _screwed(bar, shell):
                continue
            seen = [(shell.radius(dot(d, shell.side), dot(d, shell.across)), dot(d, shell.axis)) if all(lo[i] - 0.02 < p[i] < hi[i] + 0.02 for i in range(3)) else None
                    for p in bar.samples for d in (sub(p, shell.origin),)]
            for k in range(0, len(seen), RING):     # the middle of each section, those round it, and the middle of the next
                for other in (*range(k + 1, k + RING), k + RING):
                    if other < len(seen) and seen[k] and seen[other] and _crosses(seen[k], seen[other], wall):
                        return Problem(bar.name, "goes through a shade", f"the {shell.name}, near {tuple(round(c, 3) for c in bar.samples[k])}")
    return None


def _screwed(bar: Bar, shell: Shell) -> bool:
    return any(j.to == other.name and j.limit >= THROUGH for one, other in ((bar, shell), (shell, bar)) for j in one.joins)


def _crosses(a: Point, b: Point, line: Sequence[tuple[float, float]]) -> bool:
    """Whether the way between two points, (radius, height), meets an outer face, a line of (height, radius)."""
    low, high = min(a[1], b[1]), max(a[1], b[1])
    for (h, r), (g, q) in zip(line, line[1:]):
        if max(h, g) < low or min(h, g) > high or max(a[0], b[0]) < min(r, q):
            continue
        sides = [(q - r) * (y - h) - (g - h) * (x - r) for x, y in (a, b)]
        ends = [(b[0] - a[0]) * (y - a[1]) - (b[1] - a[1]) * (x - a[0]) for x, y in ((r, h), (q, g))]
        if sides[0] * sides[1] < -1e-14 and ends[0] * ends[1] < 0:
            return True
    return False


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
    # on the same foot: the head may hang lower than that now, over the table's edge
    return tip_problem("lamp", on, far.weight[1:3], STRETCHED, "with its arm stretched out, its weight falls")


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
