"""Street doors of the row buildings: panelled and glazed leaves, a transom light, a surround. No bpy.

A `door_unit` fills a hole in any wall (`art.Art`): a frame, one or two leaves and what is over
them. A leaf is stiles and rails standing proud of its panels, each panel with a raised field.
Old doors are 2 ft 8 in to 3 ft 6 in a leaf and about 7 ft high, stiles 4 to 5 in wide (estimates).

Coarser, a leaf's fields go into its panels and its panels into the leaf, a few centimetres at a time; its glass stays glass.
The frame, the stiles and the rails keep their sides: their glass and panels end beside them, with the bare hole behind.
"""
import math

from .art import Art, Line
from .face import OUT_ONLY, STEP_FACES, Opening
from .lobby import DOOR_GAP, DOOR_HEAD, WallArt, door_units, glass_bay, swing
from .outline import Wall

JAMB: float = 0.07              # the frame round the leaves
LEAF: float = 2.1               # height of a leaf; what is over it is the transom's
TRANSOM_MIN: float = 0.24       # lowest transom light
STILE: float = 0.11
RAIL: float = 0.12
PAIR_MIN: float = 1.15          # narrowest hole for two leaves
HOOD_OUT: float = 0.42
EDGE: float = 0.05              # width of the raised edge of a jamb
APART: float = 0.005            # least between a side of a surround and one of the steps' beside it: nearer they flicker
ENTABLATURE: float = 0.4        # height of the beam over two pilasters
PEDIMENT: float = 0.42          # and of a gable on it

# a leaf from its foot up: (share of the height, columns, glazed)
LEAVES: dict[str, tuple[tuple[float, int, bool], ...]] = {
    "six_panel": ((0.3, 2, False), (0.45, 2, False), (0.25, 2, False)),
    "four_panel": ((0.42, 2, False), (0.58, 2, False)),
    "half_glass": ((0.4, 1, False), (0.6, 1, True)),
    "full_glass": ((0.16, 1, False), (0.84, 1, True)),
}
Way = tuple[float, float]


def _leaf(art: Art, u0: float, u1: float, z0: float, z1: float, front: float, kind: str,
          handle: float) -> None:
    """One leaf, its stiles' face `front` out from the wall (negative: behind it)."""
    stile = min(STILE, 0.17 * (u1 - u0))
    a, b, c, d = u0 + stile, u1 - stile, z0 + 0.2, z1 - RAIL
    plate = front - 0.035
    for p, q in ((u0, a), (b, u1)):
        art.block(p, q, z0, z1, front, plate - 0.01, "door", ("out", "u-", "u+"), whole=True)
    art.block(a, b, z0, c, front, plate - 0.01, "door", ("out", "z+"), whole=True)
    art.block(a, b, d, z1, front, plate - 0.01, "door", ("out", "z-"), whole=True)
    rows = LEAVES[kind]
    clear = d - c - RAIL * (len(rows) - 1)
    z = c
    for k, (share, columns, glazed) in enumerate(rows):
        top = z + share * clear
        if k:
            art.block(a, b, z - RAIL, z, front - 0.002, plate - 0.01, "door", ("out", "z-", "z+"), whole=True)
        columns = columns if b - a > 0.5 else 1
        width = (b - a - 0.09 * (columns - 1)) / columns
        for i in range(columns):
            p = a + i * (width + 0.09)
            if i:
                art.block(p - 0.09, p, z, top, front - 0.003, plate - 0.01, "door", ("out", "u-", "u+"), whole=True)
            art.block(p, p + width, z, top, plate, plate - 0.01, "glass" if glazed else "door", OUT_ONLY)
            if not glazed and not art.fine.under("door", 0.02, 3.0):
                art.block(p + 0.045, p + width - 0.045, z + 0.045, top - 0.045, plate + 0.02, plate, "door")
        z = top + RAIL
    if art.fine.under("metal", 0.04):
        return
    art.block(handle - 0.02, handle + 0.02, z0 + 0.88, z0 + 1.14, front + 0.012, front, "metal")
    art.block(handle - 0.03, handle + 0.03, z0 + 0.95, z0 + 1.01, front + 0.065, front + 0.012, "metal")


def leaves(width: float, wanted: str) -> str:
    """`double` where there is room for two leaves, else `single`."""
    return "double" if wanted == "double" and width >= PAIR_MIN else "single"


def transom_of(height: float, wanted: str) -> str:
    """The transom a hole that high has: one is needed where the leaf would be too tall, and
    there is no room for one over a leaf in a low hole."""
    if height - JAMB - LEAF < TRANSOM_MIN + JAMB:
        return "none" if height - JAMB < LEAF + 0.35 else wanted
    return "light" if wanted == "none" and height - JAMB > LEAF + 0.6 else wanted


def door_unit(art: Art, u0: float, u1: float, z0: float, z1: float, depth: float, door: str,
              style: str, transom: str) -> None:
    """Frame, leaves and transom filling a hole, the frame's face `depth` behind the wall."""
    a, b, top, back = u0 + JAMB, u1 - JAMB, z1 - JAMB, -depth - 0.1
    art.block(u0, a, z0, z1, -depth, back, "frame", ("out", "u+"), whole=True)
    art.block(b, u1, z0, z1, -depth, back, "frame", ("out", "u-"), whole=True)
    art.block(a, b, top, z1, -depth, back, "frame", ("out", "z-"), whole=True)
    if transom != "none":
        head = z0 + min(LEAF, 0.86 * (top - z0))
        art.block(a, b, head, head + JAMB, -depth + 0.015, back, "frame", ("out", "z-", "z+"), whole=True)
        art.block(a, b, head + JAMB, top, back + 0.02, back, "glass", OUT_ONLY)
        if transom == "bars":
            n = max(2, round((b - a) / 0.24))
            for k in range(1, n):
                u = a + (b - a) * k / n
                art.block(u - 0.015, u + 0.015, head + JAMB, top, -depth - 0.03, back + 0.02, "frame",
                          ("out", "u-", "u+"), whole=True)
        top = head
    front = -depth - 0.03
    if door == "double":
        mid = (a + b) / 2
        _leaf(art, a, mid - 0.004, z0, top, front, style, mid - 0.06)
        _leaf(art, mid + 0.004, b, z0, top, front, style, mid + 0.06)
        art.block(mid - 0.018, mid + 0.018, z0, top, front + 0.012, front - 0.02, "door", ("out", "u-", "u+"), whole=True)
    else:
        _leaf(art, a, b, z0, top, front, style, b - 0.055)


# ---------- surrounds -------------------------------------------------------

def surround_of(wanted: str, width: float, side: float, room: float) -> str:
    """The surround that fits `side` metres of wall beside the hole and `room` over it."""
    if wanted == "pediment" and room < ENTABLATURE + PEDIMENT:
        wanted = "pilasters"
    if wanted == "pilasters" and (room < ENTABLATURE or side < 0.26):
        wanted = "architrave"
    if wanted == "hood" and (room < 0.5 or side < 0.2):
        wanted = "architrave"
    if wanted == "architrave" and (room < 0.26 or side < 0.2):
        wanted = "none"
    return wanted


def give_way(u: float, step: float, taken: tuple[float, ...]) -> float:
    """`u`, or the nearest place on the way `step` points that is APART from all of `taken`."""
    for at in sorted(taken, reverse=step < 0):
        if abs(u - at) < APART - 1e-9:
            u = at + math.copysign(APART, step)
    return u


def surround(art: Art, o: Opening, kind: str, side: float, taken: tuple[float, ...] = ()) -> None:
    """Stone round a street door, standing on what is at the door's foot. `taken` is how far from the door's middle the steps
    have a side (`stoop.sides`): a part of the surround with one in that plane is a little narrower, on both sides of the door alike."""
    u0, u1, z0, z1 = o.u0, o.u1, o.z0, o.z1
    if kind == "none":
        return

    def clear(a: float, b: float) -> Way:
        mid = (a + b) / 2
        (a, to_a), (b, to_b) = ((u, 1.0 if u < mid else -1.0) for u in (a, b))
        planes = tuple(o.uc + s * d for d in taken for s in (-1, 1))
        return give_way(a, to_a, planes), give_way(b, to_b, planes)

    if kind in ("architrave", "hood"):
        w = min(0.18, side - 0.02)
        for a, b, inner in ((u0 - w, u0, "u-"), (u1, u1 + w, "u+")):
            a, b = clear(a, b)
            foot = z0 + 0.22            # the jamb stands on its block: their sides are in one plane
            art.block(a, b, z0, foot, 0.11, 0.0, "trim", STEP_FACES)
            art.block(a, b, foot, z1, 0.06, 0.0, "trim", ("out", "u-", "u+"))
            e = a if inner == "u-" else b - EDGE
            if not art.fine.under("trim", 0.03, 1.5):
                art.block(*clear(e, e + EDGE), foot, z1, 0.09, 0.06, "trim", ("out", "u-", "u+"))
        art.block(u0 - w, u1 + w, z1, z1 + w, 0.075, 0.0, "trim")
        if kind == "architrave":
            art.mould(u0 - w, u1 + w, ((0.09, z1 + w), (0.12, z1 + w + 0.03), (0.12, z1 + w + 0.06)), "trim")
            return
        foot = z1 - 0.12                       # consoles carry the hood
        for c in (u0 - w / 2, u1 + w / 2):
            art.mould(c - 0.065, c + 0.065, ((0.1, foot), (0.14, foot + 0.05), (0.15, foot + 0.18),
                                             (0.24, foot + 0.26), (0.33, foot + 0.34), (0.33, foot + 0.42)), "trim")
        z = foot + 0.42
        art.mould(u0 - w - 0.02, u1 + w + 0.02,
                  ((HOOD_OUT - 0.06, z), (HOOD_OUT - 0.06, z + 0.06), (HOOD_OUT, z + 0.12), (HOOD_OUT, z + 0.15)), "trim")
        return

    w = min(0.42, side - 0.06)
    p, q = u0 - 0.03 - w, u1 + 0.03 + w
    for a, b in ((p, p + w), (q - w, q)):
        art.block(*clear(a, b), z0, z0 + 0.3, 0.13, 0.0, "trim", STEP_FACES)
        art.block(*clear(a + 0.03, b - 0.03), z0 + 0.3, z1 - 0.1, 0.09, 0.0, "trim", ("out", "u-", "u+"))
        if w > 0.2 and not art.fine.under("trim", 0.02, 1.5):
            art.block(*clear(a + 0.08, b - 0.08), z0 + 0.45, z1 - 0.25, 0.11, 0.09, "trim")
        art.mould(a, b, ((0.1, z1 - 0.1), (0.14, z1 - 0.05), (0.14, z1)), "trim")
    art.block(p + 0.02, q - 0.02, z1, z1 + 0.22, 0.1, 0.0, "trim", ("out", "u-", "u+", "z-"))
    line: Line = ((0.12, z1 + 0.22), (0.15, z1 + 0.26), (0.24, z1 + 0.27), (0.24, z1 + 0.32), (0.28, z1 + 0.37))
    art.mould(p - 0.02, q + 0.02, line, "trim")
    if kind == "pediment":
        z, mid = z1 + 0.37, (p + q) / 2
        rise = PEDIMENT - 0.08
        for a, b in ((p - 0.02, mid), (mid, q + 0.02)):
            za, zb = (z, z + rise) if b == mid else (z + rise, z)
            for off, drop in ((0.12, 0.0), (0.26, 1.0)):       # the gable's field, then its sloping cornice
                if not drop:
                    art.quad("trim", (a, off, z), (b, off, z), *(
                        ((b, off, zb), (a + 0.01, off, z + 0.005)) if b == mid
                        else ((b - 0.01, off, z + 0.005), (a, off, za))))
                    continue
                t = 0.07
                art.quad("trim", (a, off, za), (b, off, zb), (b, off, zb + t), (a, off, za + t))
                art.quad("trim", (a, off, za + t), (b, off, zb + t), (b, 0.0, zb + t), (a, 0.0, za + t))
                art.quad("trim", (a, 0.0, za), (b, 0.0, zb), (b, off, zb), (a, off, za))
            end = a if b == mid else b
            pts = ((end, 0.0, z), (end, 0.26, z), (end, 0.26, z + 0.07), (end, 0.0, z + 0.07))
            art.quad("trim", *(pts if b == mid else reversed(pts)))


# ---------- the lobby of a tall row building --------------------------------

def lobby_door(art: Art, o: Opening) -> None:
    """Glass with metal swing doors, drawn by the towers' helpers, and a canopy."""
    lift, wall = o.z0, art.wall
    back = Wall(wall.at(0.0, -0.6 * o.recess), wall.at(1.0, -0.6 * o.recess), True, 1.0)
    hall = WallArt((back,), 0, art.fine)
    units = door_units(o.u1 - o.u0 - 0.2, "swing")
    width = sum(w for _, w in units) + DOOR_GAP * (len(units) - 1)
    glass_bay(hall, o.u0, o.u1, 0.0, o.z1 - lift, 1.1, (o.uc - width / 2, o.uc + width / 2))
    u = o.uc - width / 2
    for _, w in units:
        swing(hall, u, u + w)
        u += w + DOOR_GAP
    hole = ((0, o.u0), (0, o.u1), (2, 0.0), (2, o.z1 - lift))
    for q in hall.quads:
        if any(all(abs(p[axis] - at) < 1e-6 for p in q.pts) for axis, at in hole):
            continue            # it lies against a side of the hole
        art.quads.append(type(q)(q.role, tuple((x, y, z + lift) for x, y, z in q.pts), art.tag))
    canopy = art.on(wall, "canopy")
    z = o.z1 + 0.12
    canopy.mould(o.u0 - 0.35, o.u1 + 0.35, ((1.1, z), (1.1, z + 0.14), (1.16, z + 0.18), (1.16, z + 0.24)), "trim", whole=True)
    canopy.block(o.u0 - 0.2, o.u1 + 0.2, z + 0.24, z + 0.3, 1.0, 0.0, "frame", whole=True)


LOBBY_MIN: float = DOOR_HEAD + 0.35        # lowest hole the lobby's glass and doors fit
