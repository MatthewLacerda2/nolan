"""What a glass tower's walls carry: mullions and fins on the module lines, louvres. No bpy.
Coarser, each is the face it shows: a mullion or a floor line its front, a blade its slope."""
from collections.abc import Iterator
from dataclasses import dataclass

from .detail import WHOLE, Fine
from .face import BoxRole, Quad
from .outline import Outline, band, convex, ring, upright

LOUVRE_PITCH: float = 0.3        # height of one blade
LOUVRE_DEPTH: float = 0.2


@dataclass(frozen=True)
class Curtain:
    """Which lines of a curtain wall dominate: sizes in metres, across and out of the wall."""
    mullion: tuple[float, float]
    line: tuple[float, float, float]      # below the floor level, above it, depth
    line_role: BoxRole = "trim"
    fin: tuple[float, float] | None = None      # on every `fin_step`-th module line
    shadow: float = 0.0          # dark glass this far below each floor, over the ceiling


CURTAINS: dict[str, Curtain] = {
    "glass": Curtain(mullion=(0.065, 0.1), line=(0.07, 0.07, 0.07), shadow=0.9),
    "spandrel": Curtain(mullion=(0.08, 0.16), line=(0.5, 0.75, 0.05), line_role="facade"),
    "ribbon": Curtain(mullion=(0.065, 0.08), line=(0.55, 0.9, 0.3), line_role="facade"),
    "fins": Curtain(mullion=(0.065, 0.06), line=(0.09, 0.09, 0.09), fin=(0.15, 0.45),
                    shadow=0.6),
}


def upright_lines(outline: Outline, cur: Curtain, fin_step: int
                  ) -> Iterator[tuple[int, float, tuple[float, float], str]]:
    """(wall, place along it, (width, depth), "fin" or "mullion") of every module line that
    carries an upright. In an inward corner glass meets glass and there is none."""
    for i, w in enumerate(outline):
        if not w.full:
            continue
        for k in range(w.modules + 1):
            at_end = k in (0, w.modules)
            if at_end and not convex(outline, i if k == 0 else (i + 1) % len(outline)):
                continue
            fin = cur.fin and min(k, w.modules - k) % fin_step == 0
            yield (i, k * w.length / w.modules, cur.fin if fin else cur.mullion,
                   "fin" if fin else "mullion")


def standing(outline: Outline, i: int, u: float, size: tuple[float, float], z0: float, z1: float, tag: str,
             fine: Fine = WHOLE, on_another: bool = False) -> list[Quad]:
    """A mullion or a fin, (width, depth) in `size`, up wall `i` at `u`. Coarser, one that stands `on_another` has no foot."""
    width, depth = size
    if more := fine.spread("trim", depth):
        return upright(outline, i, u, width + more, ((depth, z0), (depth, z1)), "trim", tag)
    foot, front, head, *ends = upright(outline, i, u, width, band(depth, z0, z1), "trim", tag)
    if fine.under("trim", max(size)):
        return [front, *ends]
    return [front, head, *ends] if on_another and fine.slack("trim") else [foot, front, head, *ends]


def louvres(outline: Outline, z0: float, z1: float, tag: str, fine: Fine = WHOLE) -> list[Quad]:
    """Rows of sloping blades on every full wall, each with a lip at its outer edge."""
    count = max(1, round((z1 - z0) / LOUVRE_PITCH))
    pitch = (z1 - z0) / count
    out: list[Quad] = []
    for k in range(count):
        z = z0 + k * pitch
        blade = fine.strip("trim", ((0.0, z), (LOUVRE_DEPTH, z), (LOUVRE_DEPTH, z + 0.04), (0.0, z + 0.85 * pitch)))
        out += ring(outline, lambda w: blade if w.full else None, "trim", tag)
    return out
