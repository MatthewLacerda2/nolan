"""The glass tower: curtain wall, lobby, mechanical floors and top. No bpy.

From the ground up: a lobby set back behind columns, under a slab the full size of the lot;
the shaft, a stack of tiers on the module grid, each with mullions its full height and a line
at every floor; louvred mechanical floors set into it; one of several tops. Which lines
of the grid dominate is a row of CURTAINS.

A shaft tier is an outline (outline.py) pushed upward, not a box with holes cut in it, so
a stepped, cut or notched corner and a slot are walls like any other and carry the grid.
"""
import random
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from . import lobby, tower_top
from .face import FACES, Box, BoxRole, Opening, Quad, Tier, Vec3
from .grid import (Footprint, bays_between, bounds, footprint_at, module_layout,
                   setback_footprints)
from .outline import (Outline, Wall, band, convex, cut_corners, inset, points, rectangle, ring,
                      sweep, uncovered, upright)
from .spec import BuildingSpec
from .styles import Style

if TYPE_CHECKING:
    from .plan import Variants

SLAB: float = 1.0                # edge of the floor over the lobby
KERB: float = 1.1                # parapet round a terrace: a guard is 42 in, 1.07 m
KERB_THICK: float = 0.25
MECHANICAL_EVERY: int = 20       # storeys to one mechanical floor
MECHANICAL_INSET: float = 0.35
LOUVRE_PITCH: float = 0.3        # height of one blade
LOUVRE_DEPTH: float = 0.2
CLIP: float = 0.005              # a band stops this short of a roof, which is painted as one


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


@dataclass(frozen=True)
class Tower:
    """What `plan.plan_building` needs of a glass tower."""
    tiers: tuple[Tier, ...]
    parts: tuple[Box, ...]
    quads: tuple[Quad, ...]
    openings: tuple[Opening, ...]
    variants: "Variants"
    storeys: tuple[tuple[float, float], ...]
    roof_levels: tuple[float, ...]
    bays: tuple[tuple[int, str, tuple[tuple[float, float], ...]], ...]
    modules: dict[str, float]
    mechanical: tuple[int, ...]


def prism(outline: Outline, z0: float, z1: float, role: BoxRole,
          slope: Vec3 | None = None) -> Tier:
    xs, ys = zip(*points(outline))
    return Tier((min(xs), min(ys), z0), (max(xs), max(ys), z1), role, (), points(outline), slope)


def louvres(outline: Outline, z0: float, z1: float, tag: str) -> list[Quad]:
    """Rows of sloping blades on every full wall, each with a lip at its outer edge."""
    count = max(1, round((z1 - z0) / LOUVRE_PITCH))
    pitch = (z1 - z0) / count
    out: list[Quad] = []
    for k in range(count):
        z = z0 + k * pitch
        blade = (0.0, z), (LOUVRE_DEPTH, z), (LOUVRE_DEPTH, z + 0.04), (0.0, z + 0.85 * pitch)
        out += ring(outline, lambda w: blade if w.full else None, "trim", tag)
    return out


# ---------- the shape of the shaft -----------------------------------------

@dataclass(frozen=True)
class _Voids:
    """What is cut out of the shaft's rectangle, in whole modules."""
    corners: dict[int, tuple[str, int, int]]
    slot: tuple[int, float, float, float] | None


def _voids(v: "Variants", levels: dict[str, str], tops: Footprint, nx: int, ny: int, mx: float,
           my: float) -> tuple[_Voids, "Variants"]:
    """The voids the seed asked for, as far as they fit the topmost footprint (nx by ny
    modules), and the variants with what did not fit put back to plain. A corner is
    cut only between two full faces: anything else would open a party wall."""
    order = ("front", "right", "back", "left")
    full = [levels[f] == "full" for f in order]
    free = [i for i in range(4) if full[i] and full[i - 1]]
    corners: dict[int, tuple[str, int, int]] = {}
    slot = None
    spare = [nx, ny]                 # modules of a wall that corner cuts may take
    if v.massing == "notch":
        a, b = v.notch
        if free and nx >= 2 * a + 1 and ny >= 2 * b + 1:
            i = free[v.notch_corner % len(free)]
            # corner i ends wall i - 1 and starts wall i; even walls run along x
            corners[i] = ("stepped", *((b, a) if i % 2 == 0 else (a, b)))
            spare = [nx - a, ny - b]
        else:
            v = replace(v, massing="slab")
    elif v.massing == "slot":
        walls = [i for i in range(4) if full[i]]
        i = walls[min(len(walls) - 1, int(v.slot_pick * len(walls)))] if walls else 0
        along, across, m, depth = ((nx, ny, mx, my), (ny, nx, my, mx))[i % 2]
        k = v.slot_width + (along - v.slot_width) % 2      # centred on the face
        if walls and k <= along - 2 and across >= 2 * v.slot_depth + 1:
            slot = (i, (along - k) / 2 * m, (along + k) / 2 * m, v.slot_depth * depth)
            spare = [(along - k) // 2 + 1] * 2
            spare[1 - i % 2] = across - v.slot_depth
        else:
            v = replace(v, massing="slab")
    size = min(max(1, round(v.corner_size * min(nx, ny))), (min(spare) - 2) // 2)
    if v.corner != "square" and size >= 1 and len(free) > len(corners):
        for i in free:
            corners.setdefault(i, (v.corner, size, size))
    else:
        v = replace(v, corner="square")
    return _Voids(corners, slot), v


# ---------- the curtain wall -----------------------------------------------

def _facade(outline: Outline, z0: float, z1: float, floors: list[float], up_to: float,
            cur: Curtain, fin_step: int) -> list[Quad]:
    """The grid over one tier, z0 to z1: mullions in one strip up to `up_to` (past the
    roof, in front of a parapet) and a line at every floor level."""
    out: list[Quad] = []
    below, above, depth = cur.line
    for z in floors:
        a, b = max(z - below, z0), min(z + above, z1 - CLIP)
        if b - a > 0.03:
            out += ring(outline, lambda w: band(depth, a, b) if w.full else None,
                        cur.line_role, "line")
        if cur.shadow and z - cur.shadow > z0:
            pane = (0.03, z - cur.shadow), (0.03, z - below)
            out += ring(outline, lambda w: pane if w.full else None, "glass", "pane")
    for i, w in enumerate(outline):
        if not w.full:
            continue
        for k in range(w.modules + 1):
            at_end = k in (0, w.modules)
            if at_end and not convex(outline, i if k == 0 else (i + 1) % len(outline)):
                continue             # glass meets glass in an inward corner
            fin = cur.fin and min(k, w.modules - k) % fin_step == 0
            width, d = cur.fin if fin else cur.mullion
            out += upright(outline, i, k * w.length / w.modules, width, band(d, z0, up_to),
                           "trim", "fin" if fin else "mullion")
    return out


def _kerbs(below: Outline, above: Outline, z: float) -> list[Quad]:
    """A parapet along every stretch of a tier's edge that the next tier does not stand on."""
    spans = [uncovered(w, above) for w in below]

    def profile(w: Wall) -> tuple[tuple[float, float], ...]:
        out = 0.08 if w.full else 0.0
        return (out, z), (out, z + KERB), (-KERB_THICK, z + KERB), (-KERB_THICK, z)

    quads: list[Quad] = []
    for i, w in enumerate(below):
        j = (i + 1) % len(below)
        for u0, u1 in spans[i]:
            before = u0 < 1e-6 and any(abs(e - below[i - 1].length) < 1e-6 for _, e in spans[i - 1])
            after = abs(u1 - w.length) < 1e-6 and any(s < 1e-6 for s, _ in spans[j])
            quads += sweep(below, i, profile(w), "facade", "kerb", u0, u1,
                           profile(below[i - 1]) if before else None,
                           profile(below[j]) if after else None)
    return quads


def _mechanical_floors(n: int, shift: float, starts: list[int]) -> tuple[int, ...]:
    """Storeys that hold plant: one to every MECHANICAL_EVERY, evenly up the shaft, moved to a
    setback near by, where a real tower puts them, and never the ground or the top two."""
    count = n // MECHANICAL_EVERY
    out = set()
    for i in range(count):
        want = round(n * (i + 1) / (count + 1) + 2 * shift)
        near = min(starts, key=lambda s: abs(s - want), default=want)
        out.add(min(max(near if abs(near - want) <= 3 else want, 2), n - 3))
    return tuple(sorted(out))


# ---------- the tower ------------------------------------------------------

def plan_tower(spec: BuildingSpec, st: Style, v: "Variants", levels: dict[str, str]) -> Tower:
    n, w2, d2 = spec.floors, spec.width / 2, spec.depth / 2
    heights = [v.ground_height] + [v.storey_height] * (n - 1)
    floors = [0.0]
    for h in heights:
        floors.append(floors[-1] + h)
    top = floors[-1]
    grid_x = module_layout(-w2, w2, v.bay_width, True, True)
    grid_y = module_layout(-d2, d2, v.bay_width, False, False)
    grids = {"front": grid_x, "back": grid_x, "left": grid_y, "right": grid_y}
    bx, by = bounds(grid_x), bounds(grid_y)
    mx, my = bx[1] - bx[0], by[1] - by[0]
    full = tuple(levels[f] == "full" for f in ("front", "right", "back", "left"))
    rng = random.Random(f"{spec.archetype}:tower:{spec.seed}")

    if (v.massing == "podium" and n < v.podium + 3) or (v.massing in ("notch", "slot") and n < 3):
        v = replace(v, massing="slab")
    footprints = setback_footprints(spec, st, v, 1, bx, by)
    last = footprints[-1][1]
    voids, v = _voids(v, levels, last, round((last[1] - last[0]) / mx),
                      round((last[3] - last[2]) / my), mx, my)
    if v.crown == "wedge" and (voids.slot or v.massing == "notch"):
        v = replace(v, crown="screen")    # a slope over a void has no edge to rest on

    def shape(storey: int) -> Outline:
        """The outline of the shaft at a storey: the podium and the lobby keep the whole lot."""
        rect = rectangle(footprint_at(footprints, storey), full, mx, my)
        if storey == 0 or (v.massing == "podium" and storey < v.podium):
            return rect
        return cut_corners(rect, voids.corners, voids.slot)

    tiers: list[Tier] = []
    parts: list[Box] = []
    quads: list[Quad] = []
    bay_rows = []

    def add(tier: Tier, fp: Footprint) -> None:
        for face in FACES:
            a, b = fp[:2] if face in ("front", "back") else fp[2:]
            row = tuple((round(x.u0, 4), round(x.u1, 4)) for x in bays_between(grids[face], a, b))
            bay_rows.append((len(tiers), face, row))
        tiers.append(tier)

    # the lobby under its slab
    lot = shape(0)
    whole = footprints[0][1]
    soffit = floors[1] - SLAB
    hall = lobby.plan_lobby(lot, spec, v, soffit, rng)
    add(prism(hall.outline, 0.0, soffit, "base"), whole)
    add(prism(lot, soffit, floors[1], "facade"), whole)
    parts += hall.parts
    quads += hall.quads
    for z0, z1, out in ((soffit, soffit + 0.15, 0.1), (floors[1] - 0.25, floors[1] - CLIP, 0.18)):
        quads += ring(lot, lambda w: band(out, z0, z1) if w.full else None, "trim", "fascia")

    # the shaft, cut into tiers where the footprint changes and at the mechanical floors
    setbacks = [i for i, _ in footprints[1:]]
    mechanical = _mechanical_floors(n, v.mechanical_shift, setbacks)
    starts = sorted({*([1] if n > 1 else []), *setbacks, *mechanical,
                     *(m + 1 for m in mechanical)})
    cur = CURTAINS[v.curtain]
    crown_z = top + tower_top.wall_height(v)
    under = lot
    for s, e in zip(starts, [*starts[1:], n]):
        outline, fp = shape(s), footprint_at(footprints, s)
        z0, z1 = floors[s], floors[e]
        quads += _kerbs(under, outline, z0)
        if s in mechanical:
            core = inset(outline, lambda w: MECHANICAL_INSET if w.full else 0.0)
            add(prism(core, z0, z1, "facade"), fp)
            quads += louvres(core, z0 + 0.2, z1 - 0.2, "louvre")
        else:
            add(prism(outline, z0, z1, "curtain"), fp)
            quads += _facade(outline, z0, z1, floors[s:e + 1], crown_z if e == n else z1, cur,
                             v.fin_step)
        under = outline

    cap = tower_top.plan_top(under, footprints[-1][1], voids.slot, v, spec, full, top, mx, my, cur, rng)
    for tier, fp in cap.tiers:
        add(tier, fp)
    parts += cap.parts
    quads += cap.quads

    return Tower(tuple(tiers), tuple(parts), tuple(quads), hall.openings, v,
                 tuple(zip(floors, heights)),
                 tuple(t.hi[2] for t in tiers if t.slope is None), tuple(bay_rows),
                 {f: (mx if f in ("front", "back") else my) for f in FACES}, mechanical)
