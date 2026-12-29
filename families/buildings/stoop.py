"""Steps up to a street door: the brownstone's high stoop, the tenement's few steps. No bpy.

A flight comes straight out from the wall (`straight`), or down along it from a landing at the
door (`side`). Its open sides have an iron railing on a low curb, a stone balustrade or a solid
stone wall, between newel posts. Risers, treads and the landing are inside what was measured
(REFERENCES.md); the rails, about 3 ft high, are judged by eye.

Coarser, a step loses its nosing and is one block, a newel a post and its cap, and a baluster has fewer rings and then none;
iron is flat strips. The flight, its steps and its rails are there at every level.
"""
import math
from dataclasses import dataclass

from .art import Art, Line
from .cornice import WATER_TABLE
from .detail import WHOLE, Fine
from .doors import door_unit
from .face import NO_BACK, OUT_ONLY, STEP_FACES, Quad
from .outline import Wall

RISER: float = 0.185
TREAD: float = 0.28
TREAD_MIN: float = 0.25
NOSING: float = 0.03
SLAB: float = 0.045              # thickness of a tread
SIDE_LANDING: float = 1.2        # how far a side flight stands out from the wall
CHEEK: float = 0.24              # what a side takes of the width
STONE: float = 0.2               # thickness of a stone cheek
LIP: float = 0.015               # its coping stands out by this
CURB: float = 0.07               # a cheek's top over the steps' edges
RAIL: float = 0.88
BAR_GAP: float = 0.13
POST_GAP: float = 1.3
NEWEL: dict[str, float] = {"iron": 0.12, "balustrade": 0.2, "solid": 0.2}      # the room a newel takes
SHAFT: dict[str, float] = {"iron": 0.04, "balustrade": 0.088, "solid": 0.088}  # half the width of its shaft
INTO: float = 0.005             # what stands on a landing runs this far into the shaft
UNDER: tuple[float, float] = (0.72, 1.45)      # the door under a stoop: least width, least height
BALUSTER: Line = ((0.035, 0.0), (0.035, 0.1), (0.055, 0.22), (0.052, 0.34), (0.026, 0.6), (0.026, 0.7), (0.04, 0.76))
SIDES: int = 6
ALL_ROUND: tuple[str, ...] = (*NO_BACK, "in")
CASING: float = 0.07             # stone round that door
CASING_OUT: float = 0.13         # and how far it stands out
STONE_OUT: float = CASING_OUT - (CHEEK - STONE) / 2      # past the ground the flight itself takes


@dataclass(frozen=True)
class Stoop:
    """Summary of the steps, for the sidecar. u0, u1 and out are the ground they cover."""
    kind: str                    # straight | side
    railing: str                 # iron | balustrade | solid
    steps: int                   # risers
    height: float
    u0: float
    u1: float
    out: float
    under_door: bool             # a service door under the landing
    landing: float               # how far the landing at the door comes out
    tread: float


def risers(height: float) -> int:
    return max(1, round(height / RISER))


@dataclass(frozen=True)
class _Flight:
    """Steps down from the edge of a landing, `start` out from the wall it is drawn on."""
    height: float
    start: float
    count: int
    tread: float

    @property
    def end(self) -> float:
        return self.start + (self.count - 1) * self.tread

    def line(self, over: float, stop: float, begin: float = 0.0) -> Line:
        """(off, z), `over` the edges of the steps, from `begin` out along the landing and down
        to `stop`."""
        low = self.height - self.height / self.count / self.tread * (stop - self.start)
        flat = ((begin, self.height + over),) if self.start - begin > 0.01 else ()
        return (*flat, (self.start, self.height + over), (stop, low + over))


def _steps(art: Art, f: _Flight, u0: float, u1: float) -> None:
    rise = f.height / f.count
    if art.fine.under("trim", NOSING, 2.0):
        for k in range(1, f.count):
            off, z = f.end - (k - 1) * f.tread, k * rise
            art.block(u0, u1, z - rise, z, off, off - f.tread, "trim", ("out", "z+"), whole=True)
        if f.start > 0.01:
            art.block(u0, u1, f.height - rise, f.height - SLAB, f.start, 0.0, "trim", OUT_ONLY)
        return
    for k in range(1, f.count):
        off, z = f.end - (k - 1) * f.tread, k * rise
        art.block(u0, u1, z - rise, z - SLAB, off, off - f.tread, "trim", ("out", "u-", "u+"))
        art.block(u0, u1, z - SLAB, z, off + NOSING, off - f.tread, "trim")
    if f.start > 0.01:
        art.block(u0, u1, f.height - rise, f.height - SLAB, f.start, 0.0, "trim", OUT_ONLY)


def _newel(art: Art, u: float, off: float, foot: float, kind: str) -> None:
    """A post centred on (u, off): cast iron with a ball, or a stone pier with a cap."""
    def tier(half: float, z0: float, z1: float, keep: tuple[str, ...] = ("out", "in", "u-", "u+", "z+")) -> None:
        art.block(u - half, u + half, foot + z0, foot + z1, off + half, off - half, role, keep)

    if kind == "iron":
        role = "metal"
        if art.fine.under(role, 0.02, 2.0):
            tier(0.045, 0.0, 1.11)
            return
        tier(0.06, 0.0, 0.16)
        tier(SHAFT[kind], 0.16, 0.92)
        tier(0.055, 0.92, 0.97, ALL_ROUND)
        tier(0.03, 0.97, 1.02)
        tier(0.045, 1.02, 1.11, ALL_ROUND)
        return
    role = "trim"
    if art.fine.under(role, 0.02, 2.0):
        tier(SHAFT[kind], 0.0, 1.02)
        tier(0.112, 1.02, 1.17, ALL_ROUND)
        return
    tier(0.105, 0.0, 0.16)          # wider than the cheek that runs into it
    tier(SHAFT[kind], 0.16, 1.02)
    tier(0.105, 1.02, 1.07, ALL_ROUND)
    tier(0.12, 1.07, 1.13, ALL_ROUND)
    tier(0.07, 1.13, 1.2)


def _baluster(art: Art, u: float, off: float, foot: float, height: float) -> None:
    slack = art.fine.slack("trim")
    line = BALUSTER if not slack else BALUSTER[1::3] if slack < 0.03 else ((0.044, 0.0), (0.036, 0.76))
    line = ((line[0][0], 0.0), *line[1:-1], (line[-1][0], 0.76))
    rings = [[(u + r * math.cos(2 * math.pi * k / SIDES), off + r * math.sin(2 * math.pi * k / SIDES),
               foot + z * height / 0.76) for k in range(SIDES)] for r, z in line]
    for low, high in zip(rings, rings[1:]):
        for k in range(SIDES):
            j = (k + 1) % SIDES
            art.quad("trim", low[j], low[k], high[k], high[j])


def _stations(a: float, b: float, gap: float) -> list[float]:
    """Evenly spaced points strictly between a and b, at most `gap` apart."""
    n = max(1, math.ceil((b - a) / gap - 1e-9))
    return [a + (b - a) * k / n for k in range(1, n)]


def _railing(art: Art, line: Line, u: float, kind: str) -> None:
    """A rail over a cheek whose top is `line`, centred on `u`, between its two ends."""
    def shifted(dz: float) -> Line:
        return tuple((o, z + dz) for o, z in line)

    def height(off: float) -> float:
        for (o0, z0), (o1, z1) in zip(line, line[1:]):
            if o0 - 1e-9 <= off <= o1 + 1e-9:
                return z0 + (z1 - z0) * (off - o0) / (o1 - o0)
        raise ValueError(f"{off} is not along the rail {line}")

    first, last = line[0][0], line[-1][0]
    if kind == "iron":
        top = RAIL - CURB
        many = art.fine.together("metal", BAR_GAP)
        if art.fine.under("metal", 0.035, 3.0):
            art.ramp(u - 0.028, u + 0.028, shifted(top), shifted(top - 0.035), "metal", ("z+", "u-"))
            art.ramp(u - 0.014, u + 0.014, shifted(0.12), shifted(0.095), "metal", ("u-",))
            for off in _stations(first, last, many * BAR_GAP):
                a, b = max(off - many * 0.009, first), min(off + many * 0.009, last)
                za, zb = height(a), height(b)
                art.quad("metal", (u, a, za + 0.1), (u, b, zb + 0.1), (u, b, zb + top - 0.02), (u, a, za + top - 0.02))
            return
        art.ramp(u - 0.028, u + 0.028, shifted(top), shifted(top - 0.035), "metal", NO_BACK)
        art.ramp(u - 0.014, u + 0.014, shifted(0.12), shifted(0.095), "metal", ("u-", "u+", "z-", "z+"))
        posts = _stations(first, last, POST_GAP)
        for off in posts:
            z = height(off)
            art.block(u - 0.02, u + 0.02, z - 0.02, z + top - 0.03, off + 0.02, off - 0.02, "metal",
                      ("out", "in", "u-", "u+"))
        for off in _stations(first, last, BAR_GAP):
            if all(abs(off - p) > 0.04 for p in posts):
                a, b = off - 0.009, off + 0.009
                za, zb = height(max(a, first)), height(min(b, last))
                art.quad("metal", (u, a, za + 0.1), (u, b, zb + 0.1), (u, b, zb + top - 0.02), (u, a, za + top - 0.02))
        return
    art.ramp(u - 0.09, u + 0.09, shifted(RAIL - CURB), shifted(RAIL - CURB - 0.12), "trim",
             (*NO_BACK, "in") if abs(first) > 1e-6 else NO_BACK)
    for off in _stations(first, last, 0.21):
        z = height(off)
        _baluster(art, u, off, z - 0.03, RAIL - CURB - 0.07)


def _side(art: Art, f: _Flight, u: float, kind: str, begin: float = 0.0) -> None:
    """One open side of a flight centred on `u`: a cheek of stone, a rail and a newel at its foot. It starts `begin` out."""
    stop = f.end - 0.02
    line = f.line(RAIL if kind == "solid" else CURB, stop, begin)
    _cheek(art, u, line, tuple((off, 0.0) for off, _ in line), kind)
    _newel(art, u, stop + NEWEL[kind] / 2 + 0.005, 0.0, kind)       # in front of the cheek's end


def _guard(art: Art, u: float, a: float, b: float, level: float, kind: str) -> None:
    """The edge of a landing, from `a` to `b` out from the wall it is drawn on."""
    top = level + (RAIL if kind == "solid" else CURB)
    _cheek(art, u, ((a, top), (b, top)), ((a, level), (b, level)), kind)


def _cheek(art: Art, u: float, line: Line, foot: Line, kind: str) -> None:
    half = STONE / 2
    start = ("in",) if abs(line[0][0]) > 1e-6 else ()           # the house closes one that starts at it
    art.ramp(u - half, u + half, line, foot, "trim", (*STEP_FACES, *start))
    if kind == "solid":
        art.ramp(u - half - LIP, u + half + LIP, tuple((off, z + 0.07) for off, z in line), line,
                 "trim", (*NO_BACK, *start))
    else:
        _railing(art, line, u, kind)


def _half(door_width: float, room: float) -> float:
    """Half the width of a landing, what its sides take of it included."""
    return min(room, max(door_width / 2 + 0.1 + CHEEK, 1.0))


def flanks(uc: float, door_width: float, room: float, kind: str) -> tuple[float, float]:
    """The outer sides of the steps at the wall, where a moulding at the height of the landing ends: those of a
    straight flight's cheeks, or of a side flight's landing. `kind` is that of the steps as built."""
    half = _half(door_width, room) - ((CHEEK - STONE) / 2 if kind == "straight" else 0.0)
    return uc - half, uc + half


def sides(quads: list[Quad], uc: float, wall: float, level: float, reach: float) -> tuple[float, ...]:
    """How far from `uc` the steps' faces that run out from the wall in the plane y = `wall` are, of those over `level` that
    begin within `reach` of it: what stands on the landing against the wall keeps out of their planes."""
    return tuple(sorted({round(abs(q.pts[0][0] - uc), 6) for q in quads
                         if max(p[0] for p in q.pts) - min(p[0] for p in q.pts) < 1e-6
                         and max(p[2] for p in q.pts) > level + 1e-6 and wall - max(p[1] for p in q.pts) < reach}))


def plan_stoop(front: Wall, uc: float, door_width: float, height: float, kind: str, railing: str, landing: float,
               room: float, lot: tuple[float, float], reach: float, under: bool, fine: Fine = WHOLE
               ) -> tuple[list[Quad], Stoop]:
    """The steps up to a door centred on `uc` whose foot is `height` up the wall `front`, inside
    `room` either side of it and `reach` out. `landing` is how deep that of a straight flight is. A
    side flight goes down towards the further end of `lot`. What does not fit is built simpler, and the summary says what was built."""
    count = risers(height)
    art = Art(front, "stoop", fine=fine)
    half = _half(door_width, room)
    inner = half - CHEEK
    toward = 1.0 if lot[1] - uc > uc - lot[0] else -1.0
    left = max(lot[1] - uc, uc - lot[0]) - half         # wall past the landing
    foot = NEWEL[railing] / 2 + (0.12 if railing != "iron" else 0.06) - 0.015     # past the last step
    if kind == "side" and (count - 1) * TREAD_MIN + foot > left:
        kind = "straight"

    def across(u: float, faces: float) -> Wall:
        """The wall at `u` across the front one, facing along it: up `u` for 1, down for -1. Its
        own u is 0 at the front wall and counts out from it, negative when it faces up."""
        return Wall(front.at(u), front.at(u, -faces), True, 1.0)

    if kind == "straight":
        f = _Flight(height, landing, count, min(TREAD, (reach - foot - landing) / max(1, count - 1)))
        _steps(art, f, uc - inner, uc + inner)
        art.block(uc - inner, uc + inner, height - SLAB, height, landing + NOSING, 0.0, "trim", whole=True)
        for side in (-1, 1):
            _side(art, f, uc + side * (inner + CHEEK / 2), railing)
        # the way in is in the cheek's outer face, under the landing and the top steps
        gate = across(uc + toward * (inner + (CHEEK + STONE) / 2), toward)
        a, b = 0.14, 0.14 + UNDER[0]
        spot = (-b, -a) if toward > 0 else (a, b)
        slope = height / count / f.tread
        high = height - slope * max(0.0, b + CASING - landing) + CURB - CASING - 0.04
        high = min(high, height + min(z for _, z in WATER_TABLE) - CASING - 0.01)
    else:
        depth = SIDE_LANDING
        art.block(uc - half, uc + half, 0.0, height - SLAB, depth, 0.0, "trim", ("out", "u-", "u+"), whole=True)
        art.block(uc - half, uc + half, height - SLAB, height, depth + NOSING, 0.0, "trim", whole=True)
        far, edge = uc - toward * half, uc + toward * half
        middle, end = depth - CHEEK / 2, far + toward * CHEEK / 2
        down = art.on(across(edge, toward))
        f = _Flight(height, 0.0, count, min(TREAD, (left - foot) / (count - 1)))
        inside = -toward * (depth - CHEEK)
        _steps(down, f, min(0.0, inside), max(0.0, inside))
        size, into = NEWEL[railing], SHAFT[railing] - INTO
        _side(down, f, -toward * middle, railing, into - size / 2)
        # they meet in the corner newel, one a hair lower: their tops would share a plane
        _guard(art, end, 0.0, middle - into, height - 0.004, railing)
        _guard(art.on(across(far, toward)), -toward * middle, CHEEK / 2 + into, 2 * half - size / 2 - into,
               height, railing)
        for u in (end, edge - toward * size / 2):
            _newel(art, u, middle, height, railing)
        gate = Wall(front.at(0.0, depth), front.at(1.0, depth), True, 1.0)
        spot, high = (uc - 0.42, uc + 0.42), height - SLAB - CASING - 0.04
    aside = STONE_OUT if kind == "straight" else 0.0       # the casing in the cheek's outer face
    built = under and high >= UNDER[1] and lot[0] <= uc + toward * (half + aside) <= lot[1]
    if built:
        door, top = art.on(gate, "under_door"), min(high, 1.95)
        for a, b in ((spot[0] - CASING, spot[0]), (spot[1], spot[1] + CASING)):
            door.block(a, b, 0.0, top + CASING, CASING_OUT, 0.0, "trim", STEP_FACES)
        door.block(*spot, top, top + CASING, CASING_OUT, 0.0, "trim", ("out", "z-", "z+"))
        door_unit(door, *spot, 0.0, top, -0.1, "single", "four_panel", "none")
    points, wall = [p for q in art.quads for p in q.pts], front.at(0.0)[1]
    u0, u1, out = min(p[0] for p in points), max(p[0] for p in points), wall - min(p[1] for p in points)
    return art.quads, Stoop(kind, railing, count, round(height, 4), round(u0, 4), round(u1, 4),
                            round(out, 4), built,
                            landing if kind == "straight" else SIDE_LANDING, round(f.tread, 4))
