"""The rules a bed's plan keeps: `bed_problem` gives the first one it breaks. Pure Python; what any piece of furniture keeps is
in core/furniture/rules.py, and what its finished mesh keeps in core/built.py."""
from collections.abc import Sequence
from dataclasses import replace

from core.furniture.parts import Bar, Shape, meet
from core.furniture.rules import crossing_problem, feet, fold_problem, ground_problem, joint_problem, tip_problem, twist_problem
from core.furniture.solids import part_mesh
from core.furniture.soft import Soft
from core.mesh import Vec3
from core.rules import Problem, Range

from .cloth import Cloth
from .measured import ratios
from .plan import SMALLEST, Plan

MARGIN = 0.05           # how far inside its feet an empty bed's weight falls, m
LOADED = 0.01           # and with someone on its edge
PERSON = 80.0           # kg
SITS = 0.12             # from the mattress's edge to the middle of who sits on it, m
SPAN = 0.115            # between two slats at most
OVERHANG = 0.13         # and from the last one to the mattress's end
POKE = 0.002            # what is under a cloth may come through it by, and what is over it go in, m
HEM = 0.03              # from the lowest hem to the floor


def bed_problem(plan: Plan) -> Problem | None:
    # what a cloth lies on, and what lies on one, is asked of its faces (`_cloth_problem`), which are no solid's
    parts = [p for p in plan.parts if not _on_cloth(p)]
    return (twist_problem(parts) or fold_problem(parts, _as_sewn) or joint_problem(parts, plan.spec.kind) or crossing_problem(parts)
            or _standing_problem(plan) or _carried_problem(plan) or _cloth_problem(plan) or _place_problem(plan) or _span_problem(plan))


def _on_cloth(part: Shape) -> bool:
    return isinstance(part, Cloth) or part.name.startswith("corner fold")


def _as_sewn(part):
    """A soft part's mesh as it is before the floor flattens it."""
    return part_mesh(replace(part, floor=None) if isinstance(part, Soft) and part.floor is not None else part)[0]


def _standing_problem(plan: Plan) -> Problem | None:
    problem = ground_problem([p for p in plan.parts if isinstance(p, Bar)], plan.solids)
    if problem:
        return problem
    kind, on, (weight, x, y) = plan.spec.kind, feet(plan.solids), plan.weight
    problem = tip_problem(kind, on, (x, y), MARGIN, "its weight falls")
    hx, hy = plan.sizes.width / 2, plan.sizes.length / 2
    for at in ((-hx + SITS, 0.0), (hx - SITS, 0.0), (-hx + SITS, 0.6 * hy), (hx - SITS, -0.6 * hy), (0.0, -hy + SITS)):
        both = tuple((a * weight + b * PERSON) / (weight + PERSON) for a, b in zip((x, y), at))
        problem = problem or tip_problem(kind, on, both, LOADED, f"with a person on its edge at ({at[0]:.2f}, {at[1]:.2f}),")
    return problem


def _carried_problem(plan: Plan) -> Problem | None:
    """A mattress that hangs over a gap, or past the end of what carries it."""
    s, hx, hy = plan.sizes, plan.sizes.width / 2, plan.sizes.length / 2
    for x in (-0.7 * hx, 0.0, 0.7 * hx):
        under = sorted((p.box[0][1], p.box[1][1]) for p in plan.parts if p.role in ("slats", "frame", "body") and abs(p.box[1][2] - s.deck) < 0.003
                       and p.box[0][0] < x < p.box[1][0])
        if not under:
            return Problem("mattress", "is not carried", f"nothing under it at x = {x:.2f}")
        at = -hy - SPAN + OVERHANG
        for lo, hi in [*under, (hy + SPAN - OVERHANG, hy)]:
            if lo - at > SPAN:
                return Problem("mattress", "is not carried", f"over {lo - at:.3f} m from y = {at:.2f}, at x = {x:.2f}")
            at = max(at, hi)
    return None


def outside(plan: Plan, part: Shape, cloth: Cloth) -> bool:
    """Whether a part is on the outer side of a cloth, and not under it: another cloth on it, the two ends, a pillow that is not covered."""
    if _on_cloth(part):
        return cloth.on is None or isinstance(part, Cloth)
    if part.role == "pillow":
        return plan.variants.cover != "coverlet"
    ends = ("head", "wing", "case", "shelf", "divider", *(("foot",) if plan.bed.tucked else ()))
    return part.name.startswith(ends)


def _cloth_problem(plan: Plan) -> Problem | None:
    """Something that pokes through a cloth, or a cloth that goes into what stands round it or hangs on the floor."""
    for cloth in plan.cloths:
        low = min(v[2] for m in plan.solids[cloth.name] for v in m.verts)
        if low < HEM:
            return Problem(cloth.name, "hangs on the floor", f"its hem is at z = {low:.3f}")
        nearest = -1.0          # of the mattress's top, to its upper face
        for part in plan.parts:
            if part is cloth or not meet(part.box, cloth.box, 0.01) or isinstance(part, Cloth) and part is not cloth.on:
                continue
            if part.role == "slats" or cloth.tight and part.role not in ("sheet", "pillow"):     # inside the frame, as a tight cloth is
                continue
            over = part is not cloth.on and outside(plan, part, cloth)
            if not over and cloth.on is not None and part is not cloth.on:      # there is a cloth between them
                continue
            for p in cloth.covers() if part is cloth.on else _points(plan, part):
                off = cloth.beyond(p)
                if off is None:
                    continue
                if part.role == "sheet" and p[2] > plan.sizes.top - 0.005:
                    nearest = max(nearest, off)
                if not over and off > POKE:
                    return Problem(part.name, "pokes through a cloth", f"{off * 1000:.1f} mm out of the {cloth.name} at {tuple(round(c, 2) for c in p)}")
                if over and off < -POKE - (0.02 if part.role == "pillow" else 0.0):
                    return Problem(cloth.name, "goes into what stands by it", f"{-off * 1000:.1f} mm into the {part.name} at {tuple(round(c, 2) for c in p)}")
        if nearest < -cloth.thick - cloth.band_thick - 0.01 and cloth.on is None:
            return Problem(cloth.name, "floats", "nothing is under it")
    return None


def _points(plan: Plan, part: Shape) -> Sequence[Vec3]:
    """All over a part: of a soft one its mesh's, as its edges are rounder than its samples say."""
    return [v for m in plan.solids[part.name] for v in m.verts] if isinstance(part, Soft) else part.samples


def _place_problem(plan: Plan) -> Problem | None:
    """Someone who lies outside the mattress, or a throw pillow with no room."""
    s = plan.sizes
    for place in plan.lying:
        x, y, z = place["head"]
        if not (abs(x) < s.width / 2 - 0.2 and 0.0 < s.length / 2 - y < 0.5 and s.top - 0.01 < z < s.top + 0.45):
            return Problem(plan.spec.kind, "no place to lie", f"a head at ({x:.2f}, {y:.2f}, {z:.2f})")
    for spot in plan.pillow_spots:
        x, y, z = spot["position"]
        if min(spot["largest"]) < SMALLEST or not (0.0 < y < s.length / 2 + 0.05 and s.top - 0.02 < z < s.top + 0.12):
            return Problem(plan.spec.kind, "no room for a pillow", f"{spot}")
    return None


def _span_problem(plan: Plan) -> Problem | None:
    held = plan.kind.spans
    for name, value in ratios(plan).items():
        lo, hi = held[name]
        if not lo <= value <= hi:
            return Problem(plan.spec.kind, "unlike a measured one", f"its {name} is {value:.3f}, not {lo} to {hi}")
    return None


def size_ranges(plan: Plan) -> tuple[Range, Range, Range]:
    held = plan.kind.spans
    return held["width"], held["length"], held["height"]
