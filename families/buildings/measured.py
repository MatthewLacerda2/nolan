"""The numbers a building is compared with real ones by, read off its plan, and what real ones have.
Pure Python.

SPANS has the least and the most found of each number, per archetype, where enough was found to hold a
building to it. REFERENCES.md has the buildings and the laws behind them and their sources, and lists
what is not here: numbers found once, numbers not found, and the known differences. The seed sweeps
hold every plan's `ratios` inside the spans. Metres and degrees.
"""
import math

from .fire_escape import ESC_SLAB
from .plan import Plan

Range = tuple[float, float]
MOST: float = math.inf

# the Tenement House Act of 1901: bounds, not buildings that were measured
ESCAPE: dict[str, Range] = {
    "balcony of a fire escape": (0.914, 1.22), "shallowest tread of a fire escape": (0.152, MOST),
    "greatest rise of a fire escape": (0.0, 0.229), "greatest gap between brackets": (0.0, 1.22),
}
STOOP: dict[str, Range] = {
    "stoop riser": (0.178, 0.229), "stoop tread": (0.235, 0.318),
    "stoop landing": (1.0, 2.43),       # one was found, 2.43; the least is judged by eye: a person and an open door
}
# by archetype and by the part a building may not have
SPANS: dict[str, dict[str, dict[str, Range]]] = {
    "brownstone": {"storeys": {"upper storey": (2.945, 3.38)}, "stoop": STOOP},
    "tenement": {"escape": ESCAPE},
    "storefront": {"escape": ESCAPE},
    "glass_tower": {"storeys": {"upper storey": (3.73, 4.42)}},
}


def spans(plan: Plan) -> dict[str, Range]:
    """The spans of the parts this building has."""
    has = {"storeys": plan.spec.floors > 1, "stoop": plan.stoop is not None, "escape": bool(plan.escapes)}
    return {name: span for part, found in SPANS.get(plan.spec.archetype, {}).items() if has[part]
            for name, span in found.items()}


def ratios(plan: Plan) -> dict[str, float]:
    """A building's own numbers, by the names of SPANS; the worst one where it has many."""
    out = {"upper storey": plan.variants.storey_height}
    if plan.stoop:
        out |= {"stoop riser": plan.stoop.height / plan.stoop.steps, "stoop tread": plan.stoop.tread,
                "stoop landing": plan.stoop.landing}
    if plan.escapes:
        out |= _escape(plan)
    return out


def _escape(plan: Plan) -> dict[str, float]:
    """Read off the iron: a tread is a level strip between two platforms, a bracket the level bar
    under one."""
    treads, rises, gaps = [], [], []
    for escape in plan.escapes:
        side = -1 if escape.face == "front" else 1
        level: dict[float, float] = {}
        for quad in plan.quads:
            if quad.tag == "escape" and quad.pts[0][1] * side > 0 and len({p[2] for p in quad.pts}) == 1:
                us = [p[0] for p in quad.pts]
                level[round(quad.pts[0][2], 5)] = max(us) - min(us)
        for low, high in zip(escape.platforms, escape.platforms[1:]):
            steps = sorted(z for z in level if low + 1e-3 < z < high - ESC_SLAB)
            treads += [level[z] for z in steps]
            stops = [low, *steps, high]
            rises += [b - a for a, b in zip(stops, stops[1:])]
        for z in escape.platforms:
            at = sorted({round(b.lo[0], 4) for b in plan.parts if b.tag == "escape" and b.lo[1] * side > 0
                         and abs(b.hi[2] - (z - ESC_SLAB)) < 1e-3 and b.hi[1] - b.lo[1] > 0.8 * escape.depth})
            gaps += [b - a for a, b in zip(at, at[1:])]
    return {"balcony of a fire escape": min(e.depth for e in plan.escapes),
            "shallowest tread of a fire escape": min(treads, default=MOST),
            "greatest rise of a fire escape": max(rises, default=0.0),
            "greatest gap between brackets": max(gaps, default=MOST)}
