"""The rules a cabinet's plan keeps: `cabinet_problem` gives the first one it breaks. Pure Python; what any piece of furniture
keeps is in core/furniture/rules.py, and how a tall one is tried in standing.py.
"""
import math
from itertools import combinations

from core.furniture.rules import crossing_problem, feet, fold_problem, ground_problem, held_problem, joint_problem, loose_problem, side_problem, tip_problem, twist_problem
from core.rules import FLOOR, WALL, Problem, Range

from .bases import runners
from .measured import ratios, spans_of
from .plan import Plan
from .recipes.case import CHANNEL
from .runs import SINK_UNIT
from .structure import SAG

MARGIN = 0.02           # how far inside its feet a cabinet's weight falls, m
GAP: Range = (0.002, 0.004)             # round a front
# what a front measures, m: (width from, to), (height from, to)
FRONT_SIZES: dict[str, tuple[Range, Range]] = {"drawer": ((0.20, 1.35), (0.085, 0.45)), "door": ((0.18, 0.66), (0.18, 2.15)),
                                               "sliding": ((0.45, 1.05), (0.22, 2.15)), "blank": ((0.20, SINK_UNIT[1]), (0.085, 0.45))}      # before a sink
SHELF: tuple[float, float] = (0.18, 0.090)      # the narrowest and the lowest open cell
SLACK = 1e-6


def cabinet_problem(plan: Plan) -> Problem | None:
    parts = plan.parts          # its meshes are made where a rule asks for them: a twisted bar may have none
    return (_front_problem(plan) or _shelf_problem(plan) or _back_problem(plan) or twist_problem(parts) or fold_problem(parts, lambda board: plan.solids[board.name][0])
            or _joint_problem(plan) or crossing_problem(parts) or _standing_problem(plan) or _ratio_problem(plan))


def _joint_problem(plan: Plan) -> Problem | None:
    """The joints, and what holds each part. In a kitchen the wall holds what is hung and nothing else, the floor the rest, and
    every case hangs or stands on its kick by itself, not by the worktop or the panel beside it."""
    if not plan.made.run:
        return joint_problem(plan.parts, "cabinet", plan.side)
    hung = plan.made.run.hung
    cases = {c.name.rpartition(" ")[0] for c in plan.made.cells}
    groups = [[p for p in plan.parts if p.name in hung], [p for p in plan.parts if p.name not in hung],
              *([p for p in plan.parts if p.name.startswith(f"{case} ")] for case in sorted(cases))]
    return loose_problem(plan.parts, "cabinet") or next(filter(None, (held_problem(some, WALL if some[0].name in hung else FLOOR) for some in groups if some)), None)


def _front_problem(plan: Plan) -> Problem | None:
    """Fronts that lie over each other or leave the case, a gap too tight or too wide, a front too small for what it is."""
    fronts, cells = plan.made.fronts, {c.name: c for c in plan.made.cells}
    half, tall = plan.sizes.width / 2, plan.made.top_z
    pulled = CHANNEL if plan.variants.handle == "channel" else GAP[1]
    for f in fronts:
        x0, x1, z0, z1 = f.rect
        if x0 < -half - SLACK or x1 > half + SLACK or z0 < 0 or z1 > tall:
            return Problem(f.name, "a front leaves the case", f"it goes from {x0:.3f} to {x1:.3f} and {z0:.3f} to {z1:.3f}")
        c = cells[f.cell]
        if plan.variants.fit in ("inset", "framed") and not (c.x0 < x0 and x1 < c.x1 and c.z0 < z0 and z1 < c.z1):
            return Problem(f.name, "a front leaves the case", "it is not inside its opening")
        what = "blank" if c.what == "blank" else "drawer" if f.drawer else "sliding" if f.slides else "door"
        for name, value, (lo, hi) in zip(("width", "height"), (x1 - x0, z1 - z0), FRONT_SIZES[what]):
            if not lo <= value <= hi:
                return Problem(f.name, "a cell too small or too large for what it holds", f"a {what} {value:.3f} m of {name}, not {lo} to {hi}")
        if plan.variants.fit in ("inset", "framed") and not f.slides:
            gaps = [z0 - c.z0]          # the sides are two gaps, or half of a pair's
            if len([g for g in fronts if g.cell == f.cell]) == 1:
                gaps += [x0 - c.x0, c.x1 - x1]
            if not all(GAP[0] - SLACK <= g <= GAP[1] + SLACK for g in gaps) or c.z1 - z1 > pulled + SLACK:
                return Problem(f.name, "the gap round a front", f"it is {[round(1000 * g, 1) for g in gaps]} mm")
    for f, g in combinations(fronts, 2):
        across, up = (max(f.rect[k], g.rect[k]) - min(f.rect[k + 1], g.rect[k + 1]) for k in (0, 2))
        if f.slides and g.slides and (f.y1 < g.y0 or g.y1 < f.y0):
            continue
        if max(across, up) < GAP[0] - SLACK:
            return Problem(f.name, "two fronts overlap", f"{-1000 * max(across, up):.1f} mm of it over {g.name}")
    return None


def _shelf_problem(plan: Plan) -> Problem | None:
    """An open cell that holds nothing, or a shelf that would sag under books."""
    for h in plan.made.shelves:
        if h.cell.startswith("worktop"):            # what is left beside a sink
            continue
        if h.x1 - h.x0 < SHELF[0] or h.clear is not None and h.clear < SHELF[1]:
            return Problem(h.cell, "a cell too small or too large for what it holds", f"an open one {h.x1 - h.x0:.3f} m wide, {h.clear} high")
    for name, free, thick in plan.made.spans:
        if free > SAG * thick + 1e-3:
            return Problem(name, "a shelf that sags", f"{free:.3f} m long and {1000 * thick:.0f} mm thick; at most {SAG * thick:.3f}")
    return None


def _back_problem(plan: Plan) -> Problem | None:
    """A cell without its case's back at its rear."""
    backs = {p.name: p.box[0][1] for p in plan.parts if p.name.endswith("back") or p.name.startswith("back ")}
    for name, rear in plan.made.backs:
        if abs(backs.get(name, math.inf) - rear) > SLACK:
            return Problem(name, "no back behind a cell", f"it is not at y = {rear:.3f}")
    for cell, (_, rear) in plan.made.depths.items():
        case = cell.rpartition(" ")[0]              # `upper 1.1.1` is of the upper case
        if abs(backs.get(f"{case} back".strip(), math.inf) - rear) > SLACK:
            return Problem(cell, "no back behind a cell", f"the back of its case is not at y = {rear:.3f}")
    return None


def _standing_problem(plan: Plan) -> Problem | None:
    """A foot off the floor, or a cabinet that tips over by itself, its doors and drawers closed. One that would tip as the
    standard for clothing storage tries it is `fixed` to the wall, and so is every kitchen, which is not tried."""
    if plan.made.run:                       # it is against a wall, or hangs on it without a foot
        problem = side_problem(plan.solids, WALL)
        if problem or plan.side is WALL:
            return problem
    problem = ground_problem(plan.parts, plan.solids, runners(plan.parts))
    if problem or plan.made.run:
        return problem
    _, x, y = plan.weight
    return tip_problem("cabinet", feet(plan.solids), (x, y), MARGIN, "its weight falls")


def _ratio_problem(plan: Plan) -> Problem | None:
    found = ratios(plan)
    for name, (lo, hi) in spans_of(plan).items():
        if not lo <= found[name] <= hi:
            return Problem("cabinet", "unlike a measured one", f"its {name} is {found[name]:.3f}, not {lo} to {hi}")
    return None


def size_ranges(plan: Plan) -> tuple[Range, Range, Range]:
    """The least and the most a cabinet like this one measures over all."""
    held = spans_of(plan)
    return held["width"], held["depth"], held["height"]
