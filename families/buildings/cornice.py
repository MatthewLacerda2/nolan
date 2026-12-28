"""The top of a row building's wall: cornices, parapets and string courses. No bpy.

A cornice is one moulding, a list of (off, z) points over the roof's height, carried round the full
faces, with brackets, dentils or modillions under its soffit. It stands on the wall's top, in
front of a low parapet, so the top storey's windows keep their room. New York's pressed-metal
cornices are 2 to 4 ft high and stand 1 to 2 1/2 ft out (estimates, from photographs).

Coarser, a moulding is a plainer profile, which reaches as far out, and what is under its soffit goes by its size: scrolls to a
wedge, a corbel to one block, teeth to nothing where they are too close to tell apart.
"""
from .art import Art, Line, building, run
from .detail import WHOLE, Fine
from .face import Box, Quad, Vec3, face_ring
from .outline import Outline

WALL: float = 0.25              # thickness of the parapet behind a cornice
PARAPET: float = 0.75
COURSE: Line = ((0.0, -0.07), (0.05, -0.05), (0.05, 0.0), (0.1, 0.03), (0.1, 0.08), (0.0, 0.1))
SHOP_CORNICE: Line = ((0.0, -0.1), (0.06, -0.1), (0.06, -0.03), (0.17, 0.02), (0.17, 0.08),
                      (0.23, 0.13), (0.23, 0.16), (0.0, 0.2))        # over a storefront
SHOP_CORNICE_LOW: Line = ((0.0, -0.1), (0.05, -0.1), (0.05, -0.06), (0.14, -0.01), (0.14, 0.04), (0.0, 0.07))
UNDER_ESCAPE: float = 0.5       # how much lower that one is: under the brackets of a fire escape's platform
COURSE_OUT: float = max(off for off, _ in COURSE)
WATER_TABLE: Line = ((0.0, -0.16), (0.07, -0.16), (0.07, -0.08), (0.13, -0.03), (0.13, 0.0), (0.0, 0.0))

# (off, z) of each cornice from the roof's height up; the last point is the top
PROFILES: dict[str, Line] = {
    "bracketed": ((0.0, 0.0), (0.07, 0.0), (0.1, 0.04), (0.1, 0.08), (0.05, 0.1), (0.05, 0.56), (0.12, 0.6),
                  (0.5, 0.6), (0.5, 0.72), (0.53, 0.76), (0.6, 0.83), (0.63, 0.9), (0.63, 0.94), (0.0, 1.0)),
    "dentil": ((0.0, 0.0), (0.08, 0.0), (0.08, 0.05), (0.04, 0.08), (0.04, 0.42), (0.13, 0.42),
               (0.16, 0.48), (0.34, 0.48), (0.34, 0.58), (0.37, 0.62), (0.44, 0.69), (0.44, 0.73), (0.0, 0.78)),
    "modillion": ((0.0, 0.0), (0.06, 0.0), (0.09, 0.05), (0.04, 0.08), (0.04, 0.28), (0.12, 0.33),
                  (0.12, 0.44), (0.48, 0.44), (0.48, 0.56), (0.52, 0.6), (0.52, 0.64), (0.0, 0.7)),
    "corbelled": ((0.0, 0.5), (0.24, 0.5), (0.24, 0.55), (0.3, 0.6), (0.3, 0.66), (0.0, 0.72)),
    "parapet": ((0.0, PARAPET), (0.05, PARAPET), (0.1, PARAPET + 0.04), (0.1, PARAPET + 0.1),
                (0.0, PARAPET + 0.13)),
}
# the side of a scroll bracket, foot to top
SCROLL: Line = ((0.08, 0.12), (0.16, 0.16), (0.2, 0.24), (0.21, 0.31), (0.27, 0.38), (0.4, 0.45),
                (0.45, 0.52), (0.45, 0.6))
BRACKET: float = 0.13
PANEL: float = 0.025             # a raised panel, out of the frieze
CORBEL_STEPS: int = 3
CORBEL_PITCH: float = 0.42


def _up(line: Line, z: float) -> Line:
    return tuple((off, h + z) for off, h in line)


def _spots(length: float, pitch: float, edge: float) -> list[float]:
    """Middles of evenly spaced pieces along a wall, about `pitch` apart, the first and last
    `edge` in from its ends."""
    n = max(1, round((length - 2 * edge) / pitch))
    return [edge + k * (length - 2 * edge) / n for k in range(n + 1)]


def _brackets(art: Art, top: float, length: float, paired: bool) -> None:
    """Scroll brackets, one by one or in pairs, and a raised panel in the frieze between them."""
    edges = []
    for u in _spots(length, 1.5 if paired else 0.95, 0.25 if paired else 0.12):
        pair = (u - 0.12, u + 0.12) if paired else (u,)
        for c in pair:
            art.mould(c - BRACKET / 2, c + BRACKET / 2, _up(SCROLL, top), "trim", 0.05)
        edges += [pair[0] - BRACKET / 2, pair[-1] + BRACKET / 2]
    if art.fine.under("trim", PANEL, 1.5):
        return
    for a, b in zip(edges[1::2], edges[2::2]):
        if b - a > 0.3:
            art.block(a + 0.08, b - 0.08, top + 0.17, top + 0.5, 0.075, 0.05, "trim")


def _teeth(art: Art, top: float, length: float, pitch: float, width: float, z0: float, z1: float,
           out: float, back: float) -> None:
    if art.fine.together("trim", pitch) > 1:
        return
    for u in _spots(length, pitch, width / 2 + 0.02):
        art.block(u - width / 2, u + width / 2, top + z0, top + z1, out, back, "trim",
                  ("out", "u-", "u+", "z-"))


def _corbels(lo: Vec3, hi: Vec3, top: float, full: tuple[str, ...], fine: Fine) -> list[Box]:
    """Brick corbels: short stacks stepping out to a band of brick. Closed boxes, as they join
    the walls' object."""
    parts = face_ring(lo, hi, top + 0.3, top + 0.5, 0.2, WALL, "facade", full)
    if fine.together("facade", CORBEL_PITCH) > 1:
        return parts
    steps = 1 if fine.under("facade", 0.2 / (CORBEL_STEPS + 1), 1.5) else CORBEL_STEPS
    high = 0.1 * (CORBEL_STEPS // steps)
    for i, w in enumerate(building(lo, hi, full)):
        if not w.full:
            continue
        for u in _spots(w.length, CORBEL_PITCH, 0.12):
            for k in range(steps):
                out = 0.2 * (k + 1) / (steps + 1)
                a, b = w.at(u - 0.1, out), w.at(u + 0.1, -0.1)
                parts.append(Box("facade", (min(a[0], b[0]), min(a[1], b[1]), top + high * k),
                                 (max(a[0], b[0]), max(a[1], b[1]), top + high * (k + 1))))
    return parts


def plan_cornice(lo: Vec3, hi: Vec3, style: str, paired: bool, raised: bool, full: tuple[str, ...],
                 walled: tuple[str, ...], fine: Fine = WHOLE) -> tuple[list[Box], list[Quad]]:
    """The cornice on the box lo..hi. It wraps a corner where two full faces meet and stops at a
    face that is not full, so nothing pokes past a party wall. The `parapet` alone has a wall on
    every face in `walled`; `raised` lifts it over the middle of the front."""
    top, walls = hi[2], building(lo, hi, full)
    line = _up(PROFILES[style], top)
    crest = line[-1][1]
    lip: Line = (*line, (-WALL - 0.03, crest), (-WALL - 0.03, crest - 0.07))
    quads = run(walls, lip, -0.05, "trim", "cornice", fine=fine) if full else []
    if style == "corbelled":
        boxes = (face_ring(lo, hi, top, top + 0.3, 0.0, WALL, "facade", full)
                 + face_ring(lo, hi, top + 0.5, crest - 0.004, 0.0, WALL, "facade", full)
                 + _corbels(lo, hi, top, full, fine))
    elif style == "parapet":
        # a wall on these faces: a hair lower on the ones without a coping, whose plane it would share
        boxes = face_ring(lo, hi, top, crest - 0.004, 0.0, WALL, "facade", walled)
        quads += run(walls, _up(COURSE, top + 0.08), -0.05, "trim", "cornice", fine=fine)
    else:
        boxes = face_ring(lo, hi, top, crest - 0.004, 0.0, WALL, "facade", full)
    for w in walls:
        if not w.full:
            continue
        art = Art(w, "teeth", quads, fine)
        if style == "bracketed":
            _brackets(art, top, w.length, paired)
        elif style == "dentil":
            _teeth(art, top, w.length, 0.19, 0.1, 0.3, 0.42, 0.12, 0.04)
        elif style == "modillion":
            _teeth(art, top, w.length, 0.5, 0.17, 0.34, 0.44, 0.42, 0.12)
    boxes = [Box(b.role, b.lo, b.hi, b.faces, "parapet") for b in boxes]
    if raised:                  # a tall middle between two lower shoulders
        width, mid, y = hi[0] - lo[0], (lo[0] + hi[0]) / 2, lo[1]
        front, low, high = Art(walls[0], "raised", quads, fine), 0.31 * width, 0.19 * width
        for a, b, z in ((-low, -high, crest + 0.34), (-high, high, crest + 0.72), (high, low, crest + 0.34)):
            boxes.append(Box("facade", (mid + a, y - 0.02, crest - 0.02), (mid + b, y + 0.3, z), None, "raised"))
            u0, u1 = a + width / 2 - (b <= high) * 0.05, b + width / 2 + (a >= -high) * 0.05
            front.block(u0, u1, z, z + 0.1, 0.1, -0.36, "trim", ("out", "in", "u-", "u+", "z-", "z+"))
    return boxes, quads


def course(walls: Outline, z: float, fine: Fine = WHOLE) -> list[Quad]:
    """A string course at the height z."""
    return run(walls, _up(COURSE, z), -0.05, "trim", "course", fine=fine)


def shop_cornice(walls: Outline, z: float, low: bool, fine: Fine = WHOLE) -> list[Quad]:
    """The deeper cornice over shops, whose storey ends at z. `low` puts a shallower one, whole, under
    the brackets of a fire escape at that height."""
    line = _up(SHOP_CORNICE_LOW, z - UNDER_ESCAPE) if low else _up(SHOP_CORNICE, z)
    return run(walls, line, -0.05, "trim", "course", fine=fine)
