"""The top of a glass tower: what stands on or round its roof. No bpy.

`louvred`  a parapet, and one module in from it a plant room walled in louvres
`stepped`  the same with a smaller block on it
`screen`   the curtain wall runs up past the roof and hides the plant behind it
`parapet`  the parapet alone, on a roof too small for a plant room
`frame`    an open cage of posts and beams over the roof
`wedge`    the whole plan rises to one side under a sloping, ribbed roof

Cooling units, and a mast on some tall towers, stand on the highest flat roof.

Coarser, a cap has no underside over the roof, a rib is what shows of it from afar, and the dark bands round a cooling unit are one as high.
"""
import math
from dataclasses import replace
from typing import TYPE_CHECKING

from core.streams import Streams

from .curtain import Curtain, louvres, standing, upright_lines
from .detail import WHOLE, Fine
from .face import Box, Quad, Tier, Vec3
from .grid import Footprint
from .outline import (HAIR, Outline, Wall, band, points, prism, rectangle, ring, sweep)

if TYPE_CHECKING:
    from .plan import Variants

PARAPET: float = 1.1
PARAPET_THICK: float = 0.3
SCREEN: float = 1.7              # storeys a screen or a frame rises over the roof
POST: tuple[float, float] = (0.35, 0.45)     # across and into the building
UNIT: tuple[float, float, float] = (2.6, 2.6, 2.1)   # a packaged cooling tower
UNIT_PITCH: float = 3.6
UNIT_LEGS: float = 0.3
MAST_FLOORS: int = 30
MAST_FOOT: float = 0.7
NARROW_FRAME: float = 1.4
RIB: float = 0.06                # half the width of a standing rib on a wedge
ROOM_MIN: float = 2.4            # narrowest plant room


Slot = tuple[int, float, float, float]       # wall, start, end, depth


def wall_height(v: "Variants") -> float:
    """How far the curtain wall's mullions run up past the roof."""
    if v.crown == "screen":
        return SCREEN * v.storey_height
    return 0.0 if v.crown in ("wedge", "frame") else PARAPET


def _wall_ring(outline: Outline, z0: float, z1: float, out: float, role: str, fine: Fine) -> list[Quad]:
    """A wall standing on the roof's edge, with a metal cap a little wider than it. Coarser, the cap has no
    underside over the roof, where only one who stands on it could look up; its two sides close it at any level of the wall."""
    def outer(w: Wall):
        o = out if w.full else 0.0
        return (o, z0), (o, z1)

    def inner(_: Wall):
        return (-PARAPET_THICK, z1), (-PARAPET_THICK, z0)

    def cap(w: Wall):
        o = out if w.full else 0.0
        lip = o + (0.06 if w.full else 0.0)
        if fine.slack("trim"):
            return (o, z1), (lip, z1), (lip, z1 + 0.12), (-PARAPET_THICK - 0.06, z1 + 0.12), (-PARAPET_THICK - 0.06, z1)
        return ((o, z1), (lip, z1), (lip, z1 + 0.12), (-PARAPET_THICK - 0.06, z1 + 0.12),
                (-PARAPET_THICK - 0.06, z1), (-PARAPET_THICK, z1))

    return [q for profile, r in ((outer, role), (inner, role), (cap, "trim"))
            for q in ring(outline, profile, r, "parapet")]


def _frame(outline: Outline, z0: float, z1: float) -> list[Quad]:
    """Posts on every fourth module line or so and three beams round them."""
    width, deep = POST
    out: list[Quad] = []

    def beam(a: float, b: float):
        return (-deep - 0.03, a), (0.0, a), (0.0, b), (-deep - 0.03, b), (-deep - 0.03, a)

    for z, h in ((z1 - 0.7, 0.7), ((z0 + z1) / 2 + 0.2, 0.3)):
        out += ring(outline, lambda w: beam(z, z + h), "trim", "crown")
    for i, w in enumerate(outline):
        count = max(1, round(w.length / 3.0))
        for k in range(count + 1):
            at_end = k in (0, count)
            half = 0.55 if at_end else width      # a corner post must hold its own mitre
            for face in (((-deep, z0), (-0.02, z0), (-0.02, z1 - 0.6), (-deep, z1 - 0.6)),
                         ((-deep, z1 - 0.6), (-deep, z0))):
                if not at_end:
                    u = k * w.length / count
                    out += sweep(outline, i, face, "trim", "crown", u - half / 2, u + half / 2)
                elif k == 0:
                    out += sweep(outline, i, face, "trim", "crown", 0.0, half, start=face)
                else:
                    out += sweep(outline, i, face, "trim", "crown", w.length - half, w.length,
                                 end=face)
    return out


def _chord(outline: Outline, axis: int, value: float) -> tuple[float, float]:
    """Where the line x = value (axis 0) or y = value (axis 1) enters and leaves an outline
    it crosses once."""
    hits = []
    for w in outline:
        a, b = w.p0, w.p1
        if min(a[axis], b[axis]) <= value < max(a[axis], b[axis]):
            t = (value - a[axis]) / (b[axis] - a[axis])
            hits.append(a[1 - axis] + t * (b[1 - axis] - a[1 - axis]))
    return min(hits), max(hits)


def _wedge(outline: Outline, fp: Footprint, v: "Variants", top: float, cur: Curtain, fine: Fine
           ) -> tuple[Tier, list[Quad]]:
    """The plan pushed up to a plane that rises to one side: `v.lean`, 0 to 3."""
    x0, x1, y0, y1 = fp
    axis = 0 if v.lean < 2 else 1
    a, b = ((x0, x1), (y0, y1))[axis]
    rise = min(0.75 * (b - a), 0.2 * top)
    low = 1.2
    g = rise / (b - a) * (1 if v.lean % 2 else -1)
    c = top + low + (-g * a if g > 0 else -g * b)
    slope: Vec3 = (g, 0.0, c) if axis == 0 else (0.0, g, c)

    def height(p: tuple[float, float]) -> float:
        return slope[0] * p[0] + slope[1] * p[1] + slope[2]

    pts = points(outline)
    tier = Tier((x0, y0, top), (x1, y1, top + low + rise), "facade", (), pts, slope)
    quads: list[Quad] = []
    for i, u, (width, d), tag in upright_lines(outline, cur, v.fin_step):
        w = outline[i]                       # the uprights run on up the wedge's sides
        z = min(height(w.at(max(0.0, u - width))), height(w.at(min(w.length, u + width))))
        quads += standing(outline, i, u, (width, d), top, z - 0.02, tag, fine, on_another=True)
    # standing ribs up the slope, on the module lines across it
    across = ((y0, y1), (x0, x1))[axis]
    count = max(2, round((across[1] - across[0]) / 3.0))
    for k in range(count):
        s = across[0] + (k + 0.5) * (across[1] - across[0]) / count
        # both of the rib's sides stay on the roof, where a stepped corner falls between them
        ends = [_chord(outline, 1 - axis, s + side * RIB) for side in (-1, 1)]
        e0, e1 = max(a for a, _ in ends) + 0.05, min(b for _, b in ends) - 0.05
        corners = []
        for t, side in ((e0, -1), (e1, -1), (e1, 1), (e0, 1)):
            q = s + side * RIB
            p = (t, q) if axis == 0 else (q, t)
            corners.append((p, height(p)))
        lo = [(*p, z) for p, z in corners]
        hi = [(*p, z + 0.18) for p, z in corners]
        shown = () if fine.under("trim", 0.18) else (0, 2) if fine.under("trim", 2 * RIB) else range(4)      # its sides, then its ends too
        faces = [hi] + [[lo[m], lo[(m + 1) % 4], hi[(m + 1) % 4], hi[m]] for m in shown]
        for f in faces:
            quads.append(Quad("trim", tuple(f if axis == 0 else reversed(f)), "crown"))
    return tier, quads


def _clear(fp: Footprint, slot: Slot | None, v: "Variants", outline: Outline, mx: float,
           my: float) -> Footprint | None:
    """The largest rectangle of the grid, one module in from the roof's edge, that keeps
    out of every void and cut corner, or None if that is under ROOM_MIN across."""
    x0, x1, y0, y1 = fp
    if slot:
        i, _, _, depth = slot
        x0, x1 = x0 + (depth if i == 3 else 0.0), x1 - (depth if i == 1 else 0.0)
        y0, y1 = y0 + (depth if i == 0 else 0.0), y1 - (depth if i == 2 else 0.0)
    pts = points(outline)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    for px, py in pts:       # inward corners of the outline push the sides in along x
        if x0 + 1e-6 < px < x1 - 1e-6 and y0 + 1e-6 < py < y1 - 1e-6:
            if px < cx:
                x0 = max(x0, px)
            else:
                x1 = min(x1, px)
    if v.corner == "chamfer":
        cut = max((abs(w.p1[0] - w.p0[0]) for w in outline
                   if abs(w.along[0]) > 1e-6 and abs(w.along[1]) > 1e-6), default=0.0)
        x0, x1 = max(x0, fp[0] + cut), min(x1, fp[1] - cut)
    x0, x1, y0, y1 = x0 + mx, x1 - mx, y0 + my, y1 - my
    return (x0, x1, y0, y1) if min(x1 - x0, y1 - y0) >= ROOM_MIN else None


def _blocks(room: Footprint | None, crown: str, mx: float, my: float) -> list[Footprint]:
    """The plant room of a top, and the block on it if the top is stepped and has room."""
    if room is None:
        return []
    x0, x1, y0, y1 = room
    inx = max(mx, round(0.2 * (x1 - x0) / mx) * mx)
    iny = max(my, round(0.2 * (y1 - y0) / my) * my)
    if crown == "stepped" and x1 - x0 - 2 * inx >= ROOM_MIN and y1 - y0 - 2 * iny >= ROOM_MIN:
        return [room, (x0 + inx, x1 - inx, y0 + iny, y1 - iny)]
    return [room]


def settle(v: "Variants", outline: Outline, fp: Footprint, slot: Slot | None, mx: float,
           my: float, floors: int) -> "Variants":
    """The variants with the top this roof has room for: a slope over a void would have no
    edge to rest on, and a small roof holds one block, or none."""
    crown = "screen" if v.crown == "wedge" and (slot or v.massing == "notch") else v.crown
    if crown == "frame" and any(w.length < NARROW_FRAME for w in outline):
        crown = "louvred"            # its two corner posts would run into each other
    if crown in ("louvred", "stepped"):
        count = len(_blocks(_clear(fp, slot, v, outline, mx, my), crown, mx, my))
        crown = {0: "parapet", 1: "louvred", 2: "stepped"}[count]
    mast = v.mast if crown in ("louvred", "stepped") and floors >= MAST_FLOORS else 0.0
    return replace(v, crown=crown, mast=mast)


def mast_boxes(x: float, y: float, z: float, height: float, foot: float = MAST_FOOT) -> list[Box]:
    """Three stages of metal, the lowest `foot` wide, which must fit what it stands on: they
    have no underside."""
    out = []
    at = z
    scale = foot / MAST_FOOT
    for wide, share in ((MAST_FOOT, 0.4), (0.4, 0.35), (0.16, 0.25)):
        size = wide * scale
        out.append(Box("trim", (x - size / 2, y - size / 2, at),
                       (x + size / 2, y + size / 2, at + share * height),
                       ("-x", "+x", "-y", "+y", "+z"), "mast"))
        at += share * height
    return out


def _plant(fp: Footprint, z: float, seeded: Streams, mast: float, fine: Fine = WHOLE) -> tuple[list[Box], list[Quad]]:
    """Cooling units in rows on the flat roof `fp`, and a mast in the middle if it has a
    height, with no unit near it."""
    x0, x1, y0, y1 = fp
    boxes: list[Box] = []
    quads: list[Quad] = []
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    if mast > 0:
        boxes += mast_boxes(cx, cy, z, mast)
    cols, rows = (int((s - 1.2) / UNIT_PITCH) for s in (x1 - x0, y1 - y0))
    keep = seeded("cooling share").draw((0.35, 0.8))
    cols, rows = min(cols, 6), min(rows, 4)
    for i in range(1 - cols, cols, 2):      # in half pitches from the middle, which a
        for j in range(1 - rows, rows, 2):  # smaller roof leaves alone
            wanted = seeded("cooling unit", i, j).chance(keep)
            ux, uy = cx + i / 2 * UNIT_PITCH, cy + j / 2 * UNIT_PITCH
            if not wanted or (mast > 0 and max(abs(ux - cx), abs(uy - cy)) < 2.2):
                continue
            b, q = _unit(ux, uy, z, fine)
            boxes += b
            quads += q
    return boxes, quads


def _unit(x: float, y: float, z: float, fine: Fine) -> tuple[list[Box], list[Quad]]:
    """A cooling tower: a cabinet on two rails, louvred low down, a fan ring on top."""
    hx, hy, tall = UNIT[0] / 2, UNIT[1] / 2, UNIT[2]
    side = ("-x", "+x", "-y", "+y")
    foot = z + UNIT_LEGS
    boxes = [Box("frame", (x + s * (hx - 0.3) - 0.1, y - hy, z), (x + s * (hx - 0.3) + 0.1, y + hy, foot),
                 side, "plant") for s in (-1, 1)]
    boxes.append(Box("ac", (x - hx, y - hy, foot), (x + hx, y + hy, foot + tall), None, "plant"))
    rims, bands = side if fine.under("frame", 0.04) else (*side, "-z", "+z"), ((0.3, 0.12), (0.6, 0.12), (0.9, 0.12))
    if fine.under("frame", 0.18):       # the three, no more than that apart, in one
        bands = ((0.48, 0.36),)
    boxes += [Box("frame", (x - hx - 0.04, y - hy - 0.04, foot + a), (x + hx + 0.04, y + hy + 0.04, foot + a + b),
                  rims, "plant") for a, b in bands]
    roof, r = foot + tall, 0.95
    pts = [(math.cos(2 * math.pi * k / 12), math.sin(2 * math.pi * k / 12)) for k in range(12)]
    quads = []
    for (ax, ay), (bx, by) in zip(pts, pts[1:] + pts[:1]):
        o0, o1 = (x + r * ax, y + r * ay), (x + r * bx, y + r * by)
        i0, i1 = (x + 0.85 * r * ax, y + 0.85 * r * ay), (x + 0.85 * r * bx, y + 0.85 * r * by)
        rim, low = roof + 0.4, roof + 0.15
        quads += [Quad("ac", ((*o0, roof), (*o1, roof), (*o1, rim), (*o0, rim)), "plant"),
                  Quad("ac", ((*o0, rim), (*o1, rim), (*i1, rim), (*i0, rim)), "plant"),
                  Quad("ac", ((*i1, low), (*i0, low), (*i0, rim), (*i1, rim)), "plant")]
    for k in range(0, 12, 2):      # the dark fan inside the ring, seen from above
        a, b, c = (pts[(k + m) % 12] for m in (0, 1, 2))
        quads.append(Quad("frame", ((x, y, roof + 0.15), *((x + 0.85 * r * p[0], y + 0.85 * r * p[1],
                                                           roof + 0.15) for p in (a, b, c))), "plant"))
    return boxes, quads


def plan_top(outline: Outline, fp: Footprint, slot: Slot | None, v: "Variants", top: float,
             mx: float, my: float, cur: Curtain, seeded: Streams, fine: Fine = WHOLE
             ) -> tuple[list[Box], list[Quad], tuple[tuple[Tier, Footprint], ...]]:
    """The top `settle` left in `v`, on the roof `outline` at height `top`: what is drawn, and its tiers."""
    if v.crown == "wedge":
        tier, quads = _wedge(outline, fp, v, top, cur, fine)
        return [], quads, ((tier, fp),)

    storey = v.storey_height
    if v.crown == "screen":
        quads = _wall_ring(outline, top, top + wall_height(v), 0.0, "curtain", fine)
        for z in (top, top + storey):       # the floor lines go on up it
            low, high = max(z - cur.line[0], top + HAIR), z + cur.line[1]
            quads += ring(outline, lambda w: fine.strip(cur.line_role, band(cur.line[2], low, high)) if w.full else None,
                          cur.line_role, "line")
    else:
        out = max(0.05, cur.line[2] if cur.line_role == "facade" else 0.0)
        quads = _wall_ring(outline, top, top + PARAPET, out, "facade", fine)
        if v.crown == "frame":
            quads += _frame(outline, top, top + SCREEN * storey)

    # the plant room, and what stands on it
    tiers: list[tuple[Tier, Footprint]] = []
    boxes: list[Box] = []
    z = top
    blocks = _blocks(_clear(fp, slot, v, outline, mx, my), v.crown, mx, my)
    tall = {"louvred": 1.5, "stepped": 1.3, "screen": 0.9, "frame": 1.0, "parapet": 0.0}[v.crown]
    for block, h in zip(blocks, (tall * storey, 1.1 * storey)):
        walls = rectangle(block, (True,) * 4, mx, my)
        tiers.append((prism(walls, z, z + h, "facade"), block))
        if v.crown != "screen":
            quads += louvres(walls, z + 0.4, z + h - 0.4, "louvre", fine)
        quads += _wall_ring(walls, z + h, z + h + 0.25, 0.0, "facade", fine)
        z += h
    if blocks:
        boxes, more = _plant(blocks[-1], z, seeded, v.mast * top, fine)
        quads += more
    return boxes, quads, tuple(tiers)
