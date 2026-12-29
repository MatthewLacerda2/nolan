"""The ground floor of a glass tower, up to the slab over it. No bpy.

The hall stands back from the lot's edge on every full face, behind columns on the module
lines. A hall wall is a run of bays, one between two columns: glass with a door-head and an
upper transom, stone panels, or a service bay with steel doors under louvres. The front is
all glass and has the entrance in its middle bay. A face that is not full is flat stone.

Coarser, what is laid on the hall's wall is its front, stone panels are one where their joints are too fine to see, and a round
column has half the sides.
"""
import math
from dataclasses import dataclass
from functools import lru_cache
from typing import TYPE_CHECKING

from core.streams import Streams

from .detail import WHOLE, Fine
from .face import Box, BoxRole, Opening, Quad
from .outline import HAIR, Outline, Profile, Wall, band, inset, sweep
from .spec import BuildingSpec

if TYPE_CHECKING:
    from .plan import Variants

COLUMN_BAY: float = 7.6          # target spacing of the columns, m
COLUMN_BASE: float = 0.25        # height of the metal shoe under a column
ROUND_SIDES: int = 16
FRAME: float = 0.07
PANEL_HEIGHT: float = 1.5        # stone panels
PANEL_GAP: float = 0.03
PLINTH: float = 0.45             # stone under the glass of a side bay
SERVICE_MIN: float = 2.4         # narrowest bay with a service door, and with glass
GLASS_MIN: float = 1.2
DOOR_HEAD: float = 2.75          # beam over the doors and round the hall
DOOR_HEIGHT: float = 2.4
PAIR_MIN: float = 1.3            # a narrower door is one leaf
PAIR: float = 1.9                # two swing leaves
SINGLE: float = 1.0
DOOR_GAP: float = 0.3
DRUM_RADIUS: float = 1.15        # revolving door
DRUM_CENTRE: float = 0.2         # of the drum, out from the hall wall
DRUM_HEIGHT: float = 2.6
DRUM_SIDES: int = 14
CANOPY: tuple[float, float] = (3.15, 3.5)
CANOPY_OUT: float = 1.2          # past the lot line, inside the style's allowance


@dataclass(frozen=True)
class Lobby:
    outline: Outline             # of the hall
    openings: tuple[Opening, ...]
    doors: str                   # revolving | swing | none: what was built


@dataclass(frozen=True)
class _Columns:
    size: float
    edge: float                  # from the slab's edge to the column's face
    behind: float                # depth of the open walk between slab edge and hall


def _columns(spec: BuildingSpec, v: "Variants") -> _Columns:
    small = min(spec.width, spec.depth)
    if v.ground == "piers":      # stone piers in the slab's plane, the hall just behind them
        behind = min(1.1, 0.12 * small)
        return _Columns(min(1.2, 0.1 * small), 0.0, behind)
    behind = min(3.2, 0.2 * small)
    return _Columns(min(0.95, 0.4 * behind), min(0.3, 0.1 * behind), behind)


@lru_cache(maxsize=1024)
def _column_modules(nb: int, module: float) -> tuple[int, ...]:
    """The module lines 0..nb that carry a column. There is always a bay in the middle, and
    the sides mirror each other. Of the ways to do that, the one whose bays are all
    nearest COLUMN_BAY: a short wall is one bay, never a wide one beside two slivers."""
    def miss(modules: float) -> float:
        return abs(math.log(modules * module / COLUMN_BAY))

    best = miss(nb), nb, 0
    for centre in range(nb - 2, 0, -2):
        side = (nb - centre) // 2
        few = int(side * module / COLUMN_BAY)
        for groups in (few, few + 1):
            if 1 <= groups <= side:
                best = min(best, (max(miss(centre), miss(side / groups)), centre, groups))
    _, centre, groups = best
    side = (nb - centre) // 2
    left = [round(side * k / groups) for k in range(groups)]
    return tuple(dict.fromkeys([*left, side, side + centre, *(nb - k for k in reversed(left))]))


def column_lines(wall: Wall) -> list[float]:
    """Where columns stand along a wall, on its module lines."""
    m = wall.length / wall.modules
    return [k * m for k in _column_modules(wall.modules, round(m, 6))]


def _column(wall: Wall, along: float, c: _Columns, top: float, shape: str,
            depth: float, fine: Fine) -> tuple[list[Box], list[Quad]]:
    """One column: a square or round shaft on a metal shoe, its outer face `edge` in."""
    def box(half: float, d0: float, d1: float, z0: float, z1: float, role: BoxRole,
            faces: tuple[str, ...]) -> Box:
        a, b = wall.at(along - half, -d0), wall.at(along + half, -d1)
        return Box(role, (min(a[0], b[0]), min(a[1], b[1]), z0),
                   (max(a[0], b[0]), max(a[1], b[1]), z1), faces, "column")

    around = ("+x", "+y", "-x", "-y")
    half = c.size / 2
    if shape != "round":
        return [box(half, c.edge, c.edge + depth, 0.0, top, "base", around)], []
    shoe = box(half, c.edge, c.edge + c.size, 0.0, COLUMN_BASE, "trim", (*around, "+z"))
    cx, cy = wall.at(along, -c.edge - half)
    sides, first = (ROUND_SIDES // 2, -0.25) if fine.halved("base", half, ROUND_SIDES) else (ROUND_SIDES, 0)      # each looks as every second one did
    ring = [(cx + 0.94 * half * math.cos(2 * math.pi * (k + first) / sides),
             cy + 0.94 * half * math.sin(2 * math.pi * (k + first) / sides)) for k in range(sides)]
    shaft = [Quad("base", ((*p, COLUMN_BASE), (*q, COLUMN_BASE), (*q, top), (*p, top)), "column")
             for p, q in zip(ring, ring[1:] + ring[:1])]
    return [shoe], shaft


# ---------- what fills a bay of the hall wall ------------------------------

class WallArt:
    """Draws on one wall of the hall, in metres along it."""

    def __init__(self, outline: Outline, i: int, fine: Fine = WHOLE) -> None:
        self.outline, self.i, self.fine = outline, i, fine
        self.quads: list[Quad] = []

    def strip(self, u0: float, u1: float, profile: Profile, role: BoxRole, tag: str, whole: bool = False) -> None:
        """A strip along the wall, the same at every level if it is `whole`: one that reaches far out from it."""
        self.quads += sweep(self.outline, self.i, profile if whole else self.fine.strip(role, profile), role, tag, u0, u1)

    def post(self, u: float, z0: float, z1: float, depth: float = 0.14, width: float = FRAME,
             role: BoxRole = "frame", tag: str = "hall") -> None:
        if more := self.fine.spread(role, depth):
            half = (width + more) / 2
            self.quads += sweep(self.outline, self.i, ((depth, z0), (depth, z1)), role, tag, u - half, u + half)
            return
        self.strip(u - width / 2, u + width / 2, band(depth, z0, z1), role, tag)


def post_lines(a: float, b: float, module: float) -> list[float]:
    """Where the uprights of a glass bay stand: one a module, the ends inside the bay."""
    count = max(1, round((b - a) / module))
    return [min(max(a + (b - a) * k / count, a + FRAME / 2), b - FRAME / 2)
            for k in range(count + 1)]


def glass_bay(art: WallArt, a: float, b: float, foot: float, head: float, module: float,
               clear: tuple[float, float] | None = None) -> None:
    """Glass from `foot` to `head` with an upright on each module; none stands in `clear`,
    the stretch of the doors, below the door head."""
    art.strip(a, b, ((0.04, foot), (0.04, head)), "glass", "hall")
    # a low hall has the beam over its doors, and no other upright line
    lines = [foot + 0.04, head - 0.04] + [z for z, room in ((DOOR_HEAD, 0.2), (0.5 * (DOOR_HEAD + head), 0.8))
                                           if z < head - room]
    for z in lines:
        art.strip(a, b, band(0.11, z - 0.04, z + 0.04), "frame", "hall")
    for u in post_lines(a, b, module):
        doors = clear is not None and clear[0] - FRAME < u < clear[1] + FRAME
        art.post(u, DOOR_HEAD if doors else foot, head)


def _stone_bay(art: WallArt, a: float, b: float, head: float) -> None:
    """Panels standing a little proud, with open joints between them."""
    if art.fine.under("base", PANEL_GAP):
        art.strip(a, b, band(0.05, 0.0, head), "base", "hall")
        return
    rows, cols = max(1, round(head / PANEL_HEIGHT)), max(1, round((b - a) / 2.4))
    h, w, g = head / rows, (b - a) / cols, PANEL_GAP / 2
    for r in range(rows):
        for c in range(cols):
            art.strip(a + c * w + g, a + (c + 1) * w - g,
                      band(0.05, r * h + g, (r + 1) * h - g), "base", "hall")


def _service_bay(art: WallArt, a: float, b: float, head: float) -> None:
    """A pair of steel doors, louvres over them, stone either side."""
    half = min(1.5, (b - a) / 2)
    mid = (a + b) / 2
    for u0, u1 in ((a, mid - half), (mid + half, b)):
        if u1 - u0 > 0.3:
            _stone_bay(art, u0, u1, head)
    art.strip(mid - half + 0.08, mid - 0.01, band(0.05, 0.02, DOOR_HEAD - 0.1), "door", "hall")
    art.strip(mid + 0.01, mid + half - 0.08, band(0.05, 0.02, DOOR_HEAD - 0.1), "door", "hall")
    for u in (mid - half + 0.04, mid + half - 0.04):
        art.post(u, 0.0, head, width=0.08)
    art.strip(mid - half, mid + half, band(0.12, DOOR_HEAD - 0.1, DOOR_HEAD), "frame", "hall")
    count = max(1, round((head - DOOR_HEAD) / 0.2))
    pitch = (head - DOOR_HEAD) / count
    for k in range(count):
        z = DOOR_HEAD + k * pitch
        art.strip(mid - half + 0.08, mid + half - 0.08,
                  ((0.0, z), (0.1, z), (0.1, z + 0.03), (0.0, z + 0.85 * pitch)), "trim", "hall")


# ---------- the entrance ---------------------------------------------------

def door_units(room: float, style: str) -> list[tuple[str, float]]:
    """(kind, width) of the doors side by side that fit `room`."""
    drum = ("drum", 2 * DRUM_RADIUS)
    if style == "revolving":
        for side in (PAIR, SINGLE):
            if drum[1] + 2 * (side + DOOR_GAP) <= room:
                return [("swing", side), drum, ("swing", side)]
    count = min(3, int((room + DOOR_GAP) / (PAIR + DOOR_GAP)))
    return [("swing", PAIR)] * count if count else [("swing", room)]


def swing(art: WallArt, u0: float, u1: float) -> None:
    """One leaf, or two that meet: metal stiles and rails round the hall's glass, a kick
    plate and an upright pull."""
    leaves = [(u0, u1)] if u1 - u0 < PAIR_MIN else [(u0, (u0 + u1) / 2), ((u0 + u1) / 2, u1)]
    for u in (u0 - FRAME / 2, u1 + FRAME / 2):
        art.post(u, 0.0, DOOR_HEAD, tag="door")
    art.strip(u0, u1, band(0.12, DOOR_HEIGHT, DOOR_HEIGHT + 0.06), "frame", "door")
    stiles = [[(a + 0.01 + 0.04, 0.08), (b - 0.01 - 0.04, 0.08)] for a, b in leaves]
    if len(leaves) > 1 and art.fine.spread("door", 0.09):       # broadened, the two that meet would lie over each other
        stiles = [stiles[0][:1], [(leaves[1][0], 0.18), stiles[1][1]]]
    for k, (a, b) in enumerate(leaves):
        a, b = a + 0.01, b - 0.01
        for u, width in stiles[k]:
            art.post(u, 0.0, DOOR_HEIGHT - 0.01, 0.09, width, "door", "door")
        for z0, z1 in ((0.02, 0.28), (DOOR_HEIGHT - 0.12, DOOR_HEIGHT - 0.01)):
            art.strip(a + 0.08, b - 0.08, band(0.085, z0, z1), "door", "door")
        pull = a + 0.13 if k else b - 0.13
        art.post(pull, 0.85, 1.55, 0.17, 0.035, "frame", "door")


def _drum(art: WallArt, centre: float) -> None:
    """A revolving door: a glass drum half out of the wall, between a metal base and head."""
    wall = art.outline[art.i]
    dip = math.asin(DRUM_CENTRE / DRUM_RADIUS)      # where the drum's circle meets the wall
    turns = [-dip + (math.pi + 2 * dip) * k / DRUM_SIDES for k in range(DRUM_SIDES + 1)]

    def ring(radius: float) -> list[tuple[float, float]]:
        return [wall.at(centre - radius * math.cos(t),
                        max(0.0, DRUM_CENTRE + radius * math.sin(t))) for t in turns]

    def shell(radius: float, z0: float, z1: float, role: BoxRole, sides: range) -> None:
        pts = ring(radius)
        for k in sides:
            p, q = pts[k], pts[k + 1]
            art.quads.append(Quad(role, ((*p, z0), (*q, z0), (*q, z1), (*p, z1)), "door"))

    every = range(DRUM_SIDES)
    shell(DRUM_RADIUS - 0.05, 0.0, DRUM_HEIGHT - 0.3, "glass", every)
    shell(DRUM_RADIUS, 0.0, 0.12, "door", every)
    shell(DRUM_RADIUS, DRUM_HEIGHT - 0.35, DRUM_HEIGHT, "door", every)
    outer, inner = ring(DRUM_RADIUS), ring(DRUM_RADIUS - 0.05)
    hub = wall.at(centre)
    for k in range(0, DRUM_SIDES, 2):       # the lid
        art.quads.append(Quad("door", tuple((*p, DRUM_HEIGHT) for p in (hub, *outer[k:k + 3])),
                              "door"))
    for k in every if not art.fine.under("door", 0.05, 3.0) else ():       # the lips of the base and the head
        p, q, r, s = outer[k], outer[k + 1], inner[k + 1], inner[k]
        art.quads.append(Quad("door", ((*p, 0.12), (*q, 0.12), (*r, 0.12), (*s, 0.12)), "door"))
        z = DRUM_HEIGHT - 0.35
        art.quads.append(Quad("door", ((*s, z), (*r, z), (*q, z), (*p, z)), "door"))
    # posts: where the opening's edges are and at the wall
    for k in (0, 5, DRUM_SIDES - 5, DRUM_SIDES):
        t = turns[k]
        width = 0.035 / DRUM_RADIUS
        pts = [wall.at(centre - DRUM_RADIUS * math.cos(t + e),
                       max(0.0, DRUM_CENTRE + DRUM_RADIUS * math.sin(t + e))) for e in (-width, width)]
        art.quads.append(Quad("door", ((*pts[0], 0.1), (*pts[1], 0.1), (*pts[1], DRUM_HEIGHT - 0.3),
                                       (*pts[0], DRUM_HEIGHT - 0.3)), "door"))


def _entrance(art: WallArt, a: float, b: float, way: tuple[float, float], c: _Columns,
              style: str) -> tuple[Opening, tuple[float, float], str]:
    """The doors in the middle bay a..b of the front and the canopy over them, both inside
    `way`, the open stretch between the columns in front. Returns the opening for the
    sidecar, the stretch the doors take and their kind."""
    mid = (way[0] + way[1]) / 2
    clear = way[1] - way[0] - 0.2
    room = min(clear - 0.1, 2 * min(mid - a, b - mid) - 0.2)
    units = door_units(room, style)
    width = sum(w for _, w in units) + DOOR_GAP * (len(units) - 1)
    u = mid - width / 2
    for kind, w in units:
        if kind == "drum":
            _drum(art, u + w / 2)
        else:
            swing(art, u, u + w)
        u += w + DOOR_GAP
    over = min(width + 1.6, clear)
    if any(abs(abs(u - mid - s * over / 2) - FRAME / 2) < HAIR
           for u in post_lines(a, b, art.outline[art.i].module) for s in (-1, 1)):
        over -= 4 * HAIR             # its side would lie in the plane of an upright's
    reach = c.behind + CANOPY_OUT
    art.strip(mid - over / 2, mid + over / 2, band(reach, *CANOPY), "trim", "canopy", whole=True)
    lip = CANOPY[1]
    art.strip(mid - over / 2 + 0.12, mid + over / 2 - 0.12, band(reach - 0.12, lip, lip + 0.08),
              "frame", "canopy", whole=True)
    centre = art.outline[art.i].at(mid)[0]
    door = Opening("door", "front", centre - width / 2, centre + width / 2, 0.0, DOOR_HEIGHT,
                   c.behind, centre, "lobby", centre - clear / 2, centre + clear / 2)
    kind = "revolving" if any(k == "drum" for k, _ in units) else "swing"
    return door, (mid - width / 2, mid + width / 2), kind


# ---------- the lobby ------------------------------------------------------

def plan_lobby(lot: Outline, spec: BuildingSpec, v: "Variants", top: float,
               seeded: Streams, fine: Fine = WHOLE) -> tuple[list[Box], list[Quad], Lobby]:
    """The hall under a slab with the outline `lot`, whose underside is at `top`."""
    c = _columns(spec, v)
    hall = inset(lot, lambda w: c.behind if w.full else 0.0)
    boxes: list[Box] = []
    quads: list[Quad] = []
    openings: list[Opening] = []
    doors = "none"
    head = top - 0.35
    placed: list[tuple[float, float]] = []
    for i, w in enumerate(lot):
        if not w.full:
            continue
        lines = column_lines(w)
        near = c.edge + c.size / 2
        stand = [min(max(u, near), w.length - near) for u in lines]
        for k, u in enumerate(stand):
            corner = k in (0, len(lines) - 1)
            spot = w.at(u, -near)
            if any(math.dist(spot, p) < c.size for p in placed):       # another wall's column
                continue
            placed.append(spot)
            depth = c.size if corner or v.ground != "piers" else c.behind + 0.02
            b, q = _column(w, u, c, top, v.column if v.ground != "piers" else "square", depth, fine)
            boxes += b
            quads += q

        art = WallArt(hall, i, fine)
        shift = c.behind if lot[i - 1].full else 0.0       # the hall's wall starts further along
        gap = c.size / 2 if v.ground == "piers" else 0.2
        length = hall[i].length
        front = i == 0
        bays = [(max(a - shift + gap, 0.1), min(b - shift - gap, length - 0.1))
                for a, b in zip(lines, lines[1:])]
        ways = [(a - shift + c.size / 2, b - shift - c.size / 2) for a, b in zip(stand, stand[1:])]
        ways = [y for y, x in zip(ways, bays) if x[1] - x[0] > 0.6]
        bays = [x for x in bays if x[1] - x[0] > 0.6]
        centre = w.length / 2 - shift
        middle = next((k for k, (a, b) in enumerate(ways) if a < centre < b), 0)
        wide = [k for k, (a, b) in enumerate(bays) if b - a >= SERVICE_MIN]
        service = seeded("service door", i).pick(wide) if wide and len(bays) > 1 and not front else -1
        for k, (a, b) in enumerate(bays):
            if front:
                clear = None
                if k == middle:
                    door, clear, doors = _entrance(art, a, b, ways[k], c, v.lobby_doors)
                    openings.append(door)
                glass_bay(art, a, b, 0.0, head, w.module, clear)
            elif k == service:
                _service_bay(art, a, b, head)
            elif seeded("lobby bay", i, k).chance(v.lobby_stone) or b - a < GLASS_MIN:
                _stone_bay(art, a, b, head)
            else:
                art.strip(a, b, band(0.18, 0.0, PLINTH), "base", "hall")
                glass_bay(art, a, b, PLINTH, head, w.module)
        quads += art.quads
    return boxes, quads, Lobby(hall, tuple(openings), doors)
