"""Bay grids and the footprints of a glass tower that step back on them. No bpy.

A face has one grid of bays, shared by every storey. A setback tier keeps whole bays of
the grid below, so windows and mullions line up from the pavement to the roof.
"""
from typing import TYPE_CHECKING

from .face import Bay
from .spec import BuildingSpec
from .styles import Style

if TYPE_CHECKING:
    from .plan import Variants

Footprint = tuple[float, float, float, float]   # x0, x1, y0, y1


def module_layout(u0: float, u1: float, module: float, odd: bool, entrance: bool) -> list[Bay]:
    """Curtain-wall modules: a whole number of equal bays near `module` wide.
    `odd` makes the count odd, so the centre module can take the entrance."""
    total = u1 - u0
    nb = max(2, round(total / module))
    if odd:
        nb = max(3, nb)
        nb += 1 - nb % 2
    w = total / nb
    return [Bay(u0 + i * w, u0 + (i + 1) * w, 1, entrance and i == nb // 2) for i in range(nb)]


def bounds(bays: list[Bay]) -> list[float]:
    return [b.u0 for b in bays] + [bays[-1].u1]


def bays_between(bays: list[Bay], a: float, b: float) -> list[Bay]:
    """The whole bays of a grid that lie between a and b."""
    return [x for x in bays if x.u0 >= a - 1e-6 and x.u1 <= b + 1e-6]


def snap(value: float, lines: list[float]) -> float:
    return min(lines, key=lambda x: abs(x - value))


def setback_footprints(spec: BuildingSpec, st: Style, v: "Variants", first: int,
                       bx: list[float], by: list[float]) -> list[tuple[int, Footprint]]:
    """(first storey, footprint) of every tier from the ground up, the whole lot first.
    The seed shifts the setbacks and picks how many there are; each is moved to the nearest
    bay boundaries, and none starts below storey `first`."""
    n, w2, d2 = spec.floors, spec.width / 2, spec.depth / 2
    steps: list[tuple[int, float]] = []
    if v.massing == "setbacks":
        for frac, inset in st.setbacks[:v.setback_count]:
            idx = round((frac + v.setback_shift) * n)
            if first <= idx < n and (not steps or idx > steps[-1][0]):
                steps.append((idx, inset))
    elif v.massing == "podium":
        steps.append((v.podium, max(3.0, 0.15 * min(spec.width, spec.depth))))
    deepest = max((m for _, m in steps), default=0.0)
    cap = 0.25 * min(spec.width, spec.depth)
    scale = min(1.0, cap / deepest) if deepest > 0 else 1.0

    out: list[tuple[int, Footprint]] = [(0, (-w2, w2, -d2, d2))]
    for idx, inset in steps:
        ins = inset * scale
        x0, x1, y0 = snap(-w2 + ins, bx), snap(w2 - ins, bx), snap(-d2 + ins, by)
        y1 = d2 if v.rear_flat else snap(d2 - ins, by)
        fp = (x0, x1, y0, y1)
        if x1 > x0 and y1 > y0 and fp != out[-1][1]:
            out.append((idx, fp))
    return out


def footprint_at(footprints: list[tuple[int, Footprint]], storey: int) -> Footprint:
    return [fp for idx, fp in footprints if idx <= storey][-1]
