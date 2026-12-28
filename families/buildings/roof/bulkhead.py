"""The small houses on a roof: the head of the stairs, and the lift's machine room. No bpy.

A stair bulkhead is one of
`flat`      a box
`wedge`     high over the door, its roof coming down over the flight
`stepped`   a box over the door and a lower one behind it

Both come as a function that builds them with the door to one side, in quarter turns from the
street: `None` is the side the seed drew. A roof keeps the `landing` before a door clear.

Coarser, a door's frame is a sheet behind it, louvres are flat bars, and what is on a door or a roof's tar goes.
"""
import math
from collections.abc import Callable, Sequence

from core.mesh import Mesh, bounds, extrude
from core.streams import Streams

from ..detail import WHOLE, Fine
from .shape import Meshes, block, quarter, strip

STAIRS: tuple[str, ...] = ("flat", "wedge", "wedge", "stepped")
STAIR_WIDTH: tuple[float, float] = (1.6, 2.4)
STAIR_LENGTH: tuple[float, float] = (2.7, 4.6)
STAIR_HEIGHT: tuple[float, float] = (2.44, 3.05)
LIFT_WIDTH: tuple[float, float] = (2.34, 3.2)
LIFT_LENGTH: tuple[float, float] = (2.5, 3.6)
LIFT_HEIGHT: tuple[float, float] = (3.96, 5.8)
COPING: float = 0.1
OVER: float = 0.07              # it overhangs the walls
DOOR: tuple[float, float] = (0.86, 2.0)
LANDING: float = 0.9            # clear ground before the door's step
TANK_ROOM: float = 4.1          # what a lift with the stairs beside it leaves of the roof's length
SILL: float = 0.14              # a step up keeps the water out


def _lid(w: float, d: float, top: float, y: float = 0.0) -> Meshes:
    """A coping round a roof of tar whose edge ends at `top`."""
    return [block(w + 2 * OVER, d + 2 * OVER, top - COPING, top, "trim", 0.0, y),
            block(w - 0.2, d - 0.2, top - 0.05, top + 0.012, "metal", 0.0, y)]


def _door(face: float, u: float, fine: Fine) -> Meshes:
    """A door in its frame and its step, on the wall at y = `face` that looks to -Y."""
    w, h = DOOR
    if fine.under("frame", 0.065, 6.0):
        def sheet(role: str, half: float, z0: float, z1: float, out: float) -> Mesh:
            y = face - out
            return strip(role, (u - half, y, z0), (u + half, y, z0), (u + half, y, z1), (u - half, y, z1))
        return [sheet("door", w / 2, SILL, SILL + h, 0.04), sheet("frame", w / 2 + 0.08, SILL, SILL + h + 0.08, 0.02),
                block(w + 0.2, 0.3, 0.0, SILL, "trim", u, face - 0.1)]
    out = [block(w, 0.1, SILL, SILL + h, "door", u, face + 0.01),
           block(w + 0.2, 0.3, 0.0, SILL, "trim", u, face - 0.1),
           block(w + 0.16, 0.13, SILL + h, SILL + h + 0.08, "frame", u, face)]
    out += [block(0.08, 0.13, SILL, SILL + h, "frame", u + s * (w / 2 + 0.04), face) for s in (-1, 1)]
    out.append(block(0.03, 0.05, SILL + 0.9, SILL + 1.1, "metal", u + 0.36 * w, face - 0.06))
    return out


def _wedge(w: float, d: float, h: float, low: float, flat: float) -> Meshes:
    """High for `flat` metres behind the door, then down to `low` at the back, under one sheet of metal."""
    def prism(line: tuple[tuple[float, float], ...], half: float, role: str) -> Mesh:
        return extrude([(-half, y, z) for y, z in line], (2 * half, 0.0, 0.0), role)
    y0, y1, y2 = -d / 2, -d / 2 + flat, d / 2
    t, o = 0.07, OVER
    fall = (h - low) / (y2 - y1)
    walls = prism(((y0, 0.0), (y2, 0.0), (y2, low - t), (y1, h - t), (y0, h - t)), w / 2, "brick")
    sheet = prism(((y0 - o, h - t), (y1, h - t), (y2 + o, low - t - o * fall), (y2 + o, low - o * fall), (y1, h),
                   (y0 - o, h)), w / 2 + o, "metal")
    return [walls, sheet]


def landing(meshes: Sequence[Mesh]) -> tuple[float, float, float, float] | None:
    """The ground (x0, x1, y0, y1) that must stay clear before the door of what `meshes` build, if it has one."""
    door = next((m for m in meshes if m.roles[0] == "door"), None)
    if door is None:
        return None
    (lo, hi), (dlo, dhi) = bounds(meshes), bounds([door])
    k = 0 if dhi[0] - dlo[0] < dhi[1] - dlo[1] else 1       # the way it looks, along x or y
    out = [[dlo[0], dhi[0]], [dlo[1], dhi[1]]]
    out[k] = [lo[k] - LANDING, lo[k]] if dlo[k] - lo[k] < hi[k] - dhi[k] else [hi[k], hi[k] + LANDING]
    return *out[0], *out[1]


def _facing(turn: int, room: tuple[float, float], least: float) -> tuple[float, float]:
    """The room along and across a bulkhead turned so. The landing takes from the first, but on the
    street side, where the strip that tall parts keep clear is its landing."""
    along, across = (room[0], room[1]) if turn % 2 else (room[1], room[0])
    return (along - LANDING if turn % 4 and along - LANDING >= least else along), across


def stair_bulkhead(seeded: Streams, room: tuple[float, float]) -> Callable[[int | None], Meshes]:
    """The head of the stairs, on a roof with `room` along x and y."""
    kind, size = seeded("stair bulkhead form").pick(STAIRS), seeded("stair bulkhead size")
    drawn = seeded("stair bulkhead side").pick((0, 0, 1, 2, 2, 3))
    if (room[0] if drawn % 2 else room[1]) < 0.9 * STAIR_LENGTH[0]:
        drawn += 1
    wide, deep, h = size.draw(STAIR_WIDTH), size.draw(STAIR_LENGTH), size.draw(STAIR_HEIGHT)
    share, u = size.share(), size.draw((-0.5, 0.5))

    def facing(side: int | None, fine: Fine = WHOLE) -> Meshes:
        turn = drawn if side is None else side
        along, across = _facing(turn, room, 0.9 * STAIR_LENGTH[0])
        return quarter(_stairs(kind, min(wide, across - 0.4), min(deep, along - 0.4), h, share, u, fine), turn)
    return facing


def _stairs(kind: str, w: float, d: float, h: float, share: float, u: float, fine: Fine) -> Meshes:
    door = _door(-d / 2, u * max(0.0, w - DOOR[0] - 0.4), fine)
    if kind == "flat":
        out = [block(w, d, 0.0, h - COPING, "brick"), *_lid(w, d, h - 0.012)]
    elif kind == "wedge":
        out = _wedge(w, d, h, 0.7 + 0.7 * share, 1.1)
    else:
        front, low = (0.42 + 0.16 * share) * d, h - 0.5 - 0.5 * share
        out = [block(w, front, 0.0, h - COPING, "brick", 0.0, (front - d) / 2),
               *_lid(w, front, h - 0.012, (front - d) / 2),
               block(w - 0.1, d - front, 0.0, low - 0.08, "brick", 0.0, front / 2),
               block(w - 0.03, d - front + 0.05, low - 0.08, low, "metal", 0.0, front / 2 + 0.02)]
    return [*out, *door]


def lift_bulkhead(seeded: Streams, room: tuple[float, float]) -> Callable[[int | None], Meshes]:
    """The machine room over the lift, on some seeds with the stairs' own head against its side."""
    size, drawn = seeded("lift bulkhead size"), seeded("lift bulkhead side").pick((0, 1, 2, 3))
    stairs = seeded("lift bulkhead stairs").chance(0.6)
    wide, long, h = size.draw(LIFT_WIDTH), size.draw(LIFT_LENGTH), size.draw(LIFT_HEIGHT)
    head, deep = size.draw((2.44, 2.9)), size.draw((1.5, 2.6))

    def facing(side: int | None, fine: Fine = WHOLE) -> Meshes:
        turn = drawn if side is None else side
        along, across = _facing(turn, room, LIFT_LENGTH[0])
        w, d = min(wide, across - 0.4), min(long, along - 0.4)
        return quarter(_machine_room(w, d, h, head, deep, stairs and d + deep <= along - TANK_ROOM, fine), turn)
    return facing


def _machine_room(w: float, d: float, h: float, head: float, deep: float, joined: bool, fine: Fine) -> Meshes:
    out = [block(w, d, 0.0, h - COPING, "brick"), *_lid(w, d, h - 0.012)]
    # louvres high on both sides, where the motor's heat goes out
    for x in (-w / 2, w / 2):
        out.append(block(0.06, 1.1, h - 1.35, h - 0.55, "frame", x))
        if fine.under("metal", 0.06, 6.0):
            face = x + math.copysign(0.06, x)
            for i in range(5):
                ends = ((-0.5, 0), (0.5, 0), (0.5, 1), (-0.5, 1)) if x > 0 else ((0.5, 0), (-0.5, 0), (-0.5, 1), (0.5, 1))
                out.append(strip("metal", *((face, y, h - 1.27 + 0.16 * i + 0.06 * up) for y, up in ends)))
            continue
        out += [block(0.12, 1.0, h - 1.27 + 0.16 * i, h - 1.21 + 0.16 * i, "metal", x) for i in range(5)]
    front = -d / 2
    if joined:
        out += [block(0.75 * w, deep, 0.0, head - COPING, "brick", -0.125 * w, front - deep / 2),
                *_lid(0.75 * w - 0.02, deep - 0.16, head - 0.012, front - deep / 2 - 0.0)]
        front -= deep
    return [*out, *_door(front, -0.125 * w if joined else 0.0, fine)]
