"""The rules a lamp's plan keeps: `lamp_problem` gives the first one it breaks. Pure Python; what any piece of furniture keeps is in
core/furniture/rules.py.
"""
import math
from collections.abc import Sequence

from core.furniture.parts import Bar, Slab, meet
from core.furniture.rules import crossing_problem, feet, fold_problem, ground_problem, joint_problem, side_problem, tip_problem, twist_problem
from core.mesh import Vec3, dot, sub
from core.rules import FLOOR, Problem, Range

from .balance import SLOPE, STRETCHED
from .kinds import SHADES
from .measured import SPANS, ratios
from .plan import Plan
from .shell import Shell

Point = tuple[float, float]
THROUGH = 0.004                 # a joint this deep is a screw through the wall of a shade, m
EDGE = 0.001                    # of a rim, m
NEAR = 0.02                     # how far round a shade what may go through it is looked at, m
RING = 9                        # samples to each section of a bar, its middle first (`Bar.ring`)


def lamp_problem(plan: Plan) -> Problem | None:
    parts = plan.parts          # its meshes are made where a rule asks for them: a twisted bar may have none
    return (twist_problem(parts) or fold_problem([p for p in parts if isinstance(p, Slab)], lambda board: plan.solids[board.name][0])
            or joint_problem(parts, "lamp", plan.side) or crossing_problem(parts) or _bulb_problem(plan) or _pierced_problem(plan) or _placed_problem(plan) or _light_problem(plan) or _ratio_problem(plan))


def _pierced_problem(plan: Plan) -> Problem | None:
    """A rod, or the thin wall of another shade or of a cup, that goes through the wall of a shade or a glass: that is thinner than the
    crossing rule can tell."""
    for shell in (p for p in plan.parts if isinstance(p, Shell) and p.role == "shade"):
        lo, hi = shell.box
        wall = [(h + EDGE * way, r) for (h, r), way in zip(shell.line, (1, *(0,) * (len(shell.line) - 2), -1))]        # its rims rest on what holds them
        for part in plan.parts:
            if part is shell or not isinstance(part, (Bar, Shell)) or not meet(part.box, shell.box) or _screwed(part, shell):
                continue
            points, steps = _threads(part)
            seen = [_seen(shell, p) if all(lo[i] - NEAR < p[i] < hi[i] + NEAR for i in range(3)) else None for p in points]
            for a, b in steps:
                if seen[a] and seen[b] and _crosses(seen[a], seen[b], wall):
                    return Problem(part.name, "goes through a shade", f"the {shell.name}, near {tuple(round(c, 3) for c in points[a])}")
    return None


def _seen(shell: Shell, p: Vec3) -> Point:
    """(radius, height) of a place as a shell has them."""
    d = sub(p, shell.origin)
    return shell.radius(dot(d, shell.side), dot(d, shell.across)), dot(d, shell.axis)


def _threads(part: Bar | Shell) -> tuple[Sequence[Vec3], list[tuple[int, int]]]:
    """Points of a part, and which two of them have only the part between them: from the middle of each section of a bar to those round it and
    to the next middle; round and up the outer face of a shell."""
    if isinstance(part, Bar):
        n = len(part.samples)
        return part.samples, [(k, other) for k in range(0, n, RING) for other in (*range(k + 1, k + RING), k + RING) if other < n]
    n, rows = len(part.outline), len(part.line)
    points = [p for h, r in part.line for p in part.ring(h, r)]
    return points, [(row * n + k, other) for row in range(rows) for k in range(n)
                    for other in (row * n + (k + 1) % n, (row + 1) * n + k) if other < rows * n]


def _bulb_problem(plan: Plan) -> Problem | None:
    """A bulb that is not wholly inside a shade that hides it: past a rim, or in its wall."""
    if SHADES[plan.variants.shade].shows_bulb:
        return None
    shells = {p.name: p for p in plan.parts if isinstance(p, Shell) and p.role == "shade"}
    for bulb in (p for p in plan.parts if p.role == "bulb"):
        shell = shells.get(bulb.name.replace("bulb", "shade")) or shells["shade"]      # two may be in one
        (low, _), (high, _) = shell.line[0], shell.line[-1]
        seen = [_seen(shell, p) for p in bulb.samples]
        past = max(max(low - h, h - high) for _, h in seen)
        if past > 0:
            return Problem(bulb.name, "stands out of its shade", f"{past * 1000:.1f} mm past a rim of the {shell.name}")
        tight = max(r - shell.inside(h) for r, h in seen)
        if tight > 0:
            return Problem(bulb.name, "stands out of its shade", f"{tight * 1000:.1f} mm into the wall of the {shell.name}")
    return None


def _screwed(bar: Bar | Shell, shell: Shell) -> bool:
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
