"""The rules a table's plan keeps: `table_problem` gives the first one it breaks. Pure Python; what any piece of furniture
keeps is in core/furniture/rules.py.
"""
from core.furniture.parts import Bar
from core.furniture.rules import crossing_problem, feet, fold_problem, ground_problem, joint_problem, tip_problem, twist_problem
from core.furniture.weight import weight
from core.furniture.solids import inset
from core.rules import Problem, Range, depth_inside

from .bases import BASES, WITHIN
from .extras import AHEAD, NESTS
from .measured import SPANS, ratios
from .places import clear_width, legroom
from .plan import Plan

MARGIN = 0.03           # how far inside its feet a table's weight falls, m
LEANT = 0.005           # and with someone leaning on it
BROAD = 0.15            # an end that nothing ties to the other stands on a foot this broad both ways, m
ELBOW = 0.05            # how far in from the edge they lean
DEEP = 0.43             # how deep it is free for the knees of who sits at a desk, m
WIDE = 0.51             # and how wide
DRAWER = (0.12, 0.055)  # the narrowest and the lowest drawer, m


def table_problem(plan: Plan) -> Problem | None:
    parts = plan.parts          # its meshes are made where a rule asks for them: a twisted bar may have none
    return (twist_problem(parts) or fold_problem(parts, lambda board: plan.solids[board.name][0]) or joint_problem(parts, "table")
            or crossing_problem(parts) or _edge_problem(plan) or _nest_problem(plan) or _rack_problem(plan) or _standing_problem(plan) or _seat_problem(plan) or _drawer_problem(plan) or _ratio_problem(plan))


def _rack_problem(plan: Plan) -> Problem | None:
    """Two ends with only the top between them, each on a foot so narrow that the table would sway along its length."""
    if BASES[plan.variants.base].fixed:
        return None
    base = {p.name: p for p in plan.parts if p.role not in ("top", "band")}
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


def _edge_problem(plan: Plan) -> Problem | None:
    """Something of what carries a top that shows past its edge from above, further than its base is meant to reach (`Base.past`). A handle
    stands out of a drawer, as it has to. The edge is the top's before its corners are rounded: a leg may stand in a corner."""
    past = BASES[plan.variants.base].past.get(plan.variants.shape, -WITHIN)
    for parts, outline in plan.pieces:
        for part in parts:
            if part.role in ("top", "band", "handle"):
                continue
            out = -min(depth_inside(p, outline) for p in {v[:2] for m in plan.solids[part.name] for v in m.verts})
            if out > past + 1e-6:
                return Problem(part.name, "shows past the top", f"it reaches {out * 1000:.1f} mm past the edge, not {past * 1000:.1f}")
    return None


def _nest_problem(plan: Plan) -> Problem | None:
    """A lower table that stands beside the other, wholly under it, or before it."""
    if not plan.low:
        return None
    if not NESTS[0] <= plan.covered <= NESTS[1]:
        return Problem("low table", "does not nest", f"{plan.covered:.0%} of its top is under the other, not {NESTS[0]:.0%} to {NESTS[1]:.0%}")
    high, low = (min(y for _, y in outline) for _, outline in plan.pieces)
    if low < high - AHEAD:
        return Problem("low table", "stands before the other", f"by {(high - low) * 1000:.0f} mm")
    return None


def _standing_problem(plan: Plan) -> Problem | None:
    """A foot off the floor, or a table that tips over, by itself or with someone leaning on its edge anywhere."""
    sleds = [p.name for p in plan.parts if isinstance(p, Bar) and p.closed and p.role == "frame"]
    problem = ground_problem(plan.parts, plan.solids, sleds)
    if problem:
        return problem
    lean, surfaces = plan.kind.lean, {role: f.surface for role, f in plan.finishes.items()}
    for parts, outline in plan.pieces:
        solids = {p.name: plan.solids[p.name] for p in parts}
        on, (kg, x, y) = feet(solids), weight(parts, solids, surfaces)
        problem = problem or tip_problem("table", on, (x, y), MARGIN, "its weight falls")
        for px, py in inset(outline, ELBOW):
            both = (x * kg + px * lean) / (kg + lean), (y * kg + py * lean) / (kg + lean)
            problem = problem or tip_problem("table", on, both, LEANT, f"with {lean:.0f} kg at ({px:.2f}, {py:.2f}), {kg:.1f} kg of table stand")
    return problem


def _seat_problem(plan: Plan) -> Problem | None:
    """A table that too few can sit at, or whose rails are in the way of their knees."""
    sitter, (least, most) = plan.kind.sitter, plan.kind.persons
    if not most:
        return None
    if len(plan.places) < least:
        return Problem("places", "no room to sit", f"{len(plan.places)} seats go under it, not {least}")
    need = sitter.seat_height[1] + sitter.thigh
    if plan.knee_room < need:
        return Problem("top", "no room for the knees", f"{plan.knee_room:.3f} m under it, not {need:.3f}")
    if most == 1:
        deep, wide = legroom(plan.parts, plan.places[0], plan.outline, sitter), clear_width(plan.parts, plan.outline, plan.places[0].out, sitter)
        if deep < DEEP or wide is not None and wide < WIDE:
            return Problem("top", "no room for the knees", f"{deep:.3f} m deep and {wide} wide, not {DEEP} and {WIDE}")
    return None


def _drawer_problem(plan: Plan) -> Problem | None:
    """A drawer or an open shelf too small to be one."""
    fronts = plan.made.fronts
    for f in fronts:
        x0, x1, z0, z1 = f.rect
        if x1 - x0 < DRAWER[0] or z1 - z0 < DRAWER[1]:
            return Problem(f.name, "too small a drawer", f"{x1 - x0:.3f} by {z1 - z0:.3f} m")
    for h in plan.made.shelves:
        if h.clear is not None and h.clear < DRAWER[1]:
            return Problem(h.cell, "too low a shelf", f"{h.clear:.3f} m are free over it")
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
    return held["width"], held["depth"], held.get("over all", held["height"])
