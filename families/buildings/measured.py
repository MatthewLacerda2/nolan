"""The numbers a building is compared with real ones by, read off its plan, and what real ones have.
Pure Python.

SPANS has the least and the most found of each number, per archetype, where enough was found to hold a
building to it. REFERENCES.md has the buildings and the laws behind them and their sources, and lists
what is not here: numbers found once, numbers not found, and the known differences. The seed sweeps
hold every plan's `ratios` inside the spans. Metres and degrees.
"""
import math

from core.rules import box_of, boxes_meet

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
# what stands on a roof, by kind of part. The parts of these that were not found are judged by eye
ROOFTOP: dict[str, dict[str, Range]] = {
    "tank": {"tank across": (3.0, 3.7), "tank staves": (3.0, 3.7), "tank floor over the roof": (2.0, 8.0)},
    "stair_bulkhead": {"stair bulkhead height": (2.4, 3.1)},
    "lift_bulkhead": {"lift bulkhead height": (3.96, 8.94)},
    "chimney": {"chimney over the roof": (0.91, 3.96)},
    "hatch": {"hatch, short side": (0.61, MOST), "hatch, long side": (0.91, MOST)},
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
    kinds = {p.kind for p in plan.rooftop}
    roof = {name: span for kind, found in ROOFTOP.items() if kind in kinds for name, span in found.items()}
    return roof | {name: span for part, found in SPANS.get(plan.spec.archetype, {}).items() if has[part]
            for name, span in found.items()}


def ratios(plan: Plan) -> dict[str, float]:
    """A building's own numbers, by the names of SPANS; the worst one where it has many."""
    out = {"upper storey": plan.variants.storey_height}
    if plan.stoop:
        out |= {"stoop riser": plan.stoop.height / plan.stoop.steps, "stoop tread": plan.stoop.tread,
                "stoop landing": plan.stoop.landing}
    if plan.escapes:
        out |= _escape(plan)
    return out | _rooftop(plan)


def _rooftop(plan: Plan) -> dict[str, float]:
    """The sizes in the sidecar; of a tank, its solids: the wide ones are the staves, their hoops and the roof."""
    out: dict[str, float] = {}
    for part in plan.rooftop:
        w, d, h = part.size
        if part.kind == "tank":
            wide = [box for box in (box_of(s.mesh.verts) for s in plan.solids if s.tag == "tank")
                    if boxes_meet(box, part.box, 0.0) and min(box[1][0] - box[0][0], box[1][1] - box[0][1]) > 2.5]
            staves, roof = min(wide, key=lambda b: b[0][2]), max(wide, key=lambda b: b[1][2])
            found = {"tank across": max(roof[1][0] - roof[0][0], roof[1][1] - roof[0][1]),
                     "tank staves": staves[1][2] - staves[0][2], "tank floor over the roof": staves[0][2] - part.position[2]}
        elif part.kind == "hatch":
            found = {"hatch, short side": min(w, d) - 0.12, "hatch, long side": max(w, d) - 0.12}      # without its lid's lip
        else:
            found = {"stair_bulkhead": {"stair bulkhead height": h}, "lift_bulkhead": {"lift bulkhead height": h},
                     "chimney": {"chimney over the roof": h}}.get(part.kind, {})
        for name, value in found.items():       # of several, the one furthest from the middle of its span
            lo, hi = ROOFTOP[part.kind][name]
            middle = lo if hi == MOST else (lo + hi) / 2
            worse = value < out[name] if hi == MOST and name in out else abs(value - middle) > abs(out.get(name, middle) - middle)
            if name not in out or worse:
                out[name] = value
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
