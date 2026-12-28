"""The entrance of a deco tower: a stone portal over the lowest storeys. No bpy.

Frames of stone step inward to tall glass behind a metal grille, with the doors at its
foot; a crest climbs over them to the belt course. `stepped` has three equal frames,
`fluted` two with ribs up the outer one, `corbelled` steps in at the head of the opening.

Its sides and its glass go coarser by the `fine` of the wall it is drawn on.
"""
from core.streams import Stream

from .deco_wall import RELIEFS, Side
from .face import NO_BACK, Box, Opening, Quad
from .lobby import (DOOR_GAP, DOOR_HEAD, DOOR_HEIGHT, FRAME, WallArt, door_units, glass_bay,
                    post_lines, swing)
from .outline import Outline

OUT: float = 0.5                 # the outer frame, past the lot line
FRAMES: dict[str, tuple[float, ...]] = {     # width of each frame, in shares of a step
    "stepped": (1.0, 1.0, 1.0), "fluted": (1.9, 1.1), "corbelled": (1.5, 1.5)}
STEP: float = 0.3                # width of a frame where there is room
DOOR_ROOM: float = 1.75          # clear width the frames always leave
CANOPY_OUT: float = 1.25
GRILLE_PITCH: float = 0.42
HEAD_MIN: float = 3.2            # lowest head of the opening
CREST_MIN: float = 0.55          # least wall kept over the frames
CORBEL: float = 0.3              # height of one step of a corbelled head
POSTS: float = 1.2               # between two uprights of the glass


def portal(s: Side, hall: Outline, u0: float, u1: float, top: float, kind: str,
           canopy: Stream) -> tuple[list[Box], list[Quad], Opening, str]:
    """The portal between two piers, u0 to u1 of the front `s`, from the ground to `top`.
    `hall` is the outline of the core behind it, the front its first wall. Returns the kind
    built too: a low head has no room for corbels and is stepped."""
    boxes: list[Box] = []
    core = RELIEFS["full"].core
    width, mid = u1 - u0, (u0 + u1) / 2

    def layout(kind: str) -> tuple[tuple[float, ...], float, float]:
        shares = FRAMES[kind]
        step = min(STEP, (width - DOOR_ROOM) / 2 / sum(shares), (top - HEAD_MIN - CREST_MIN) / sum(shares))
        return shares, step, min(max(0.62 * top, HEAD_MIN), top - step * sum(shares) - CREST_MIN)

    shares, step, head = layout(kind)
    corbels = min(3, int((head - DOOR_HEAD - 0.5) / CORBEL)) if kind == "corbelled" else 0
    if kind == "corbelled" and not corbels:
        kind = "stepped"
        shares, step, head = layout(kind)

    # nested frames, the outer one furthest out
    a, z = u0, head + step * sum(shares)
    crown = z
    for k, share in enumerate(shares):
        w, out = share * step, OUT - k * 0.55 / len(shares)
        side = ("u-", "u+") if k == 0 else ()
        for p, q, inner in ((a, a + w, "u+"), (u1 - (a - u0) - w, u1 - (a - u0), "u-")):
            boxes.append(s.box(p, q, 0.0, z, out, core, "base",
                               ("out", *(side or (inner,)), *(("z+",) if k == 0 else ())), "portal"))
        if kind == "fluted" and k == 0:
            for p in (a, u1 - (a - u0) - w):
                for j in range(3):
                    c = p + (j + 0.5) * w / 3
                    boxes.append(s.box(c - w / 11, c + w / 11, 0.5, z - w, out + 0.07, out, "base",
                                       NO_BACK, "portal"))
        a += w
        boxes.append(s.box(a, u1 - (a - u0), z - w, z, out, core, "base",
                           ("out", "z-", *(("z+",) if k == 0 else ())), "portal"))
        z -= w
    b = u1 - (a - u0)
    posts = [u - a for u in post_lines(a, b, POSTS)]
    for j in range(corbels):
        w = (corbels - j) * 0.075 * (b - a)
        if any(abs(abs(u - w) - FRAME / 2) < 0.01 for u in posts):
            w += 0.025        # its side would lie in the plane of an upright's
        for p, q, inner in ((a, a + w, "u+"), (b - w, b, "u-")):
            boxes.append(s.box(p, q, head - (j + 1) * CORBEL, head - j * CORBEL, 0.0, core, "base",
                               ("out", inner, "z-"), "portal"))

    # the wall over the frames, and a crest climbing it
    if top - crown > 0.05:
        boxes.append(s.box(u0, u1, crown, top, 0.05, core, "base", ("out",), "portal"))
        for k, (share, tall) in enumerate(((0.52, 0.45), (0.34, 0.68), (0.16, 0.9))):
            w = share * width / 2
            boxes.append(s.box(mid - w, mid + w, crown, crown + tall * (top - crown), 0.2 + 0.14 * k,
                               0.05, "base", NO_BACK[:3] + ("z+",), "portal"))

    # glass, doors and grille
    shift = hall[0].p0[0]
    art = WallArt(hall, 0, s.fine)
    units = door_units(b - a - 0.16, "swing")
    run = sum(w for _, w in units) + DOOR_GAP * (len(units) - 1)
    glass_bay(art, a - shift, b - shift, 0.0, head, POSTS,
              (mid - run / 2 - shift, mid + run / 2 - shift))
    u = mid - run / 2 - shift
    for _, w in units:
        swing(art, u, u + w)
        u += w + DOOR_GAP
    low = DOOR_HEAD + 0.1
    if canopy.chance(0.6):
        boxes.append(s.box(a + 0.03, b - 0.03, low, low + 0.26, CANOPY_OUT, core, "door", NO_BACK, "canopy"))
        boxes.append(s.box(a + 0.15, b - 0.15, low + 0.26, low + 0.34, CANOPY_OUT - 0.12, core, "frame",
                           NO_BACK, "canopy"))
        low += 0.4
    if head - low > 0.6:
        count = max(2, round((b - a) / GRILLE_PITCH))
        for k in range(1, count):
            c = a + (b - a) * k / count
            boxes.append(s.box(c - 0.03, c + 0.03, low, head, -0.2, -0.26, "door", ("out", "u-", "u+"), "grille"))
        for z in (low + 0.1, low + 0.3, head - 0.75 if head - low > 1.6 else head - 0.2):
            boxes.append(s.box(a, b, z - 0.03, z + 0.03, -0.205, -0.26, "door", ("out", "z-", "z+"), "grille"))
    door = Opening("door", "front", mid - run / 2, mid + run / 2, 0.0, DOOR_HEIGHT, -core, mid,
                   "lobby", u0, u1)
    return boxes, art.quads, door, kind
