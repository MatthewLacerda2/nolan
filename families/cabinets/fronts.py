"""Doors and drawer fronts: what closes a cell. Pure Python.

A front fills its rectangle between two depths, `y0` (its face) and `y1` (its back, against the dark board that closes the
cell). Its edges are square to the case, so the gap round it is the difference of two rectangles.
"""
import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from core.furniture.parts import Shape, Slab, rests
from core.mesh import Vec2

from .boards import SAMPLED, Assembly, board, chamfered, shaped
from .layout import DOORS, Rect, cells_in
from .structure import Variants

LET_IN = 0.004          # how far a panel goes into the frame round it, m
HELD = 0.006
STILE: tuple[float, float] = (0.040, 0.068)     # how wide the frame of a front is, m
SEEN = 0.0025           # the bevel of a front's own edges
HOLE = 0.019            # how far a hole for a hand goes into a front, m
LOW = 0.150             # a lower drawer beside doors has no frame, m
MID_RAIL = 1.15         # a taller door has a rail across it, m


@dataclass(frozen=True)
class Front:
    """A door or a drawer as it is made."""

    name: str
    cell: str
    drawer: bool
    rect: Rect
    y0: float                       # its face, at the middle of its width where it is bowed
    y1: float
    parts: tuple[Shape, ...]
    look: str                       # a front of kinds.FRONTS
    hinge: str = "none"             # left | right, as seen from the front; none for a drawer and what slides
    slides: bool = False
    first: bool = False             # the leftmost of those that slide, or the rightmost
    last: bool = False
    bowed: bool = False
    pulls: tuple[tuple[float, float, float], ...] = ()      # where a hand takes it: x, y, z


def look_of(v: Variants, what: str, rect: Rect) -> str:
    """How one front is made, by its variants and what it closes: a low drawer is plain beside framed doors."""
    if what == "glazed":
        return "glass"
    if what != "drawer":
        return v.front
    if v.front in ("framed", "raised"):
        return "flat" if rect[3] - rect[2] < LOW and set(cells_in(v.layout.partition("//")[2] or v.layout)) & set(DOORS) else v.front
    return v.front if v.front in ("reeded", "slatted") else "flat"


def make_front(asm: Assembly, v: Variants, name: str, look: str, drawer: bool, rect: Rect, y0: float, y1: float,
               on: str, notch: str = "") -> tuple[Shape, ...]:
    """The parts of one front, resting on the part `on` behind it. `notch` names the edge a hand's hole is cut from: head, left or right."""
    start = len(asm.parts)
    x0, x1, z0, z1 = rect
    grain = "x" if drawer else "z"
    back = (rests(on),)
    if look == "flat":
        outline = _notched(rect, notch) if notch else ((x0, z0), (x1, z0), (x1, z1), (x0, z1))
        asm.add(shaped(name, "front", "y", y0, y1, outline, SEEN, grain, 2, back))
    elif look in ("reeded", "boarded"):
        asm.add(shaped(name, "front", "z", z0, z1, _ribbed(look, x0, x1, y0, y1), 0.001, "z", 1, back))
    elif look == "slatted":
        _slatted(asm, v, name, rect, y0, y1, back)
    else:
        _framed(asm, v, name, look, drawer, rect, y0, y1, next(p for p in asm.parts if p.name == on))
    return tuple(asm.parts[start:])


def bowed_front(name: str, x0: float, x1: float, z0: float, z1: float, at: Callable[[float], float], thick: float, on: str) -> Slab:
    """A flat drawer front bent to the line of a bow, its grain across."""
    steps = max(4, round(12 * (x1 - x0)))
    line = [x0 + (x1 - x0) * k / steps for k in range(steps + 1)]
    outline = (*((x, at(x)) for x in line), *((x, at(x) + thick) for x in line[::-1]))
    return shaped(name, "front", "z", z0, z1, chamfered(outline, 0.0035), SEEN, "x", 2, (rests(on),))


def hole(rect: Rect, notch: str) -> Vec2:
    """The middle of the hole cut from an edge of a front."""
    x0, x1, z0, z1 = rect
    if notch == "head":
        return (x0 + x1) / 2, z1 - HOLE / 2
    return x1 - HOLE / 2 if notch == "right" else x0 + HOLE / 2, (z0 + z1) / 2


def _notched(rect: Rect, notch: str) -> tuple[Vec2, ...]:
    """A front with a half round cut from its head, or from one side of it."""
    x0, x1, z0, z1 = rect
    r = HOLE
    turn = [math.pi * k / 8 for k in range(9)]
    out: list[Vec2] = [(x0, z0), (x1, z0)]
    middle, half = (z0 + z1) / 2, 0.0
    if notch == "right":
        out += [(x1 - r * math.sin(a), middle - r * math.cos(a)) for a in turn]
    out.append((x1, z1))
    if notch == "head":
        half = min(0.045, 0.25 * (x1 - x0))         # as wide as three fingers
        out += [((x0 + x1) / 2 + half * math.cos(a), z1 - 1.1 * r * math.sin(a)) for a in turn]
    out.append((x0, z1))
    if notch == "left":
        out += [(x0 + r * math.sin(a), middle + r * math.cos(a)) for a in turn]
    return tuple(out)


def _ribbed(look: str, x0: float, x1: float, y0: float, y1: float) -> tuple[Vec2, ...]:
    """The plan of a front with half round reeds side by side, or of boards with a groove between them."""
    line: list[Vec2] = []
    if look == "reeded":
        count = max(4, round((x1 - x0 - 0.006) / 0.021))
        wide = (x1 - x0 - 0.006) / count
        for k in range(count):
            a = x0 + 0.003 + k * wide
            line += [(a + wide * p, y0 + 0.0055 * q) for p, q in ((0.03, 1.0), (0.18, 0.36), (0.40, 0.0), (0.60, 0.0), (0.82, 0.36), (0.97, 1.0))]
        return ((x0, y0 + 0.0055), *line, (x1, y0 + 0.0055), (x1, y1), (x0, y1))
    count = max(2, round((x1 - x0) / 0.085))
    wide, g = (x1 - x0) / count, 0.0035
    line = [(x0, y0 + SEEN), (x0 + SEEN, y0)]
    for k in range(1, count):
        a = x0 + k * wide
        line += [(a - g, y0), (a - 0.0006, y0 + 0.005), (a + 0.0006, y0 + 0.005), (a + g, y0)]
    return (*line, (x1 - SEEN, y0), (x1, y0 + SEEN), (x1, y1), (x0, y1))


def _slatted(asm: Assembly, v: Variants, name: str, rect: Rect, y0: float, y1: float, back: tuple) -> None:
    """Slats side by side on a thin board."""
    x0, x1, z0, z1 = rect
    face = y0 + 0.52 * (y1 - y0)
    asm.add(board(name, "front", (x0, face, z0), (x1, y1, z1), "y", 0.001, "z", joins=back))
    level = v.slats == "level"
    low, high = (z0, z1) if level else (x0, x1)
    count = max(3, round((high - low + 0.009) / 0.031))
    pitch = (high - low + 0.009) / count
    for k in range(count):
        a, b = low + k * pitch, low + (k + 1) * pitch - 0.009
        lo, hi = ((x0, y0, a), (x1, face, b)) if level else ((a, y0, z0), (b, face, z1))
        asm.add(board(f"{name} slat {k}", "front", lo, hi, "y", 0.002, "x" if level else "z", joins=(rests(name),)))


def _framed(asm: Assembly, v: Variants, name: str, look: str, drawer: bool, rect: Rect, y0: float, y1: float, on: Slab) -> None:
    x0, x1, z0, z1 = rect
    wide, tall = x1 - x0, z1 - z0
    m = min(STILE[1], max(STILE[0], 0.13 * wide)) * (0.72 if drawer else 1.0)
    m = min(m, 0.22 * tall)
    sides = [asm.house(board(f"{name} stile {n}", "front", (a, y0, z0), (a + m, y1, z1), "y", SEEN, "z", 2), [on])
             for n, a in (("left", x0), ("right", x1 - m))]
    levels = [("bottom", z0, z0 + (m if drawer else 1.15 * m)), ("top", z1 - m, z1)]
    if tall > MID_RAIL and look != "glass":
        at = z0 + 0.40 * tall
        levels.insert(1, ("middle", at - m / 2, at + m / 2))
    rails = [asm.house(board(f"{name} rail {n}", "front", (x0 + m - 0.001, y0, a), (x1 - m + 0.001, y1, b), "y", SEEN, "x", 2), [*sides, on])
             for n, a, b in levels]
    grain = "x" if drawer else "z"
    for k, ((_, _, low), (_, high, _)) in enumerate(zip(levels, levels[1:])):
        a, b = (x0 + m, y0 + 0.008, low), (x1 - m, y1 - 0.003, high)
        lo, hi = (a[0] - LET_IN, a[1], a[2] - LET_IN), (b[0] + LET_IN, b[1], b[2] + LET_IN)
        frame = [*sides, rails[k], rails[k + 1]]
        tag = f"{name} panel {k}"
        if look == "louvred" and not drawer:
            _louvres(asm, name, k, a, b, sides)
            continue
        role = "panel" if look in ("glass", "cane") else "front"
        panel = asm.house(board(tag, role, lo, hi, "y", 0.0008, grain), frame, HELD)
        if look == "raised":                # its middle stands out again, on a wide bevel
            e = min(0.016, 0.16 * min(b[0] - a[0], b[2] - a[2]))
            asm.add(board(f"{tag} field", "front", (a[0] + e, y0 + 0.0015, a[2] + e), (b[0] - e, a[1], b[2] - e), "y", 0.003, grain, 2,
                          (rests(tag),)))
        if look == "glass" and v.panes != "none":
            _bars(asm, v, tag, panel, a, b, frame, y0)


def _louvres(asm: Assembly, name: str, k: int, a, b, sides: Sequence[Slab]) -> None:
    """Slats set at a slope from stile to stile, each over the head of the next."""
    count = max(3, round((b[2] - a[2]) / 0.034))
    pitch, deep = (b[2] - a[2]) / count, b[1] - a[1] + 0.002
    slope = math.atan2(1.12 * pitch, 0.62 * deep)
    tall, thick = 0.62 * deep / math.cos(slope) * 0.90, 0.005
    y, half = (a[1] + b[1]) / 2 - 0.002, (b[0] - a[0]) / 2 + 0.001
    up = (0.0, math.cos(slope), math.sin(slope))         # its foot to the front
    normal = (0.0, -up[2], up[1])
    for n in range(count):
        z = a[2] + (n + 0.5) * pitch
        origin = ((a[0] + b[0]) / 2, y - normal[1] * thick / 2, z - normal[2] * thick / 2)
        outline = ((-half, -tall / 2), (half, -tall / 2), (half, tall / 2), (-half, tall / 2))
        asm.add(Slab(f"{name} louvre {k}.{n}", "front", origin, (1.0, 0.0, 0.0), up, outline, thick, tuple(rests(p.name) for p in sides), 0.001,
                     grain="x", grid=SAMPLED, rim=1))


def _bars(asm: Assembly, v: Variants, tag: str, panel: Slab, a, b, frame: Sequence[Slab], y0: float) -> None:
    """Glazing bars before the pane: one each way, or as many as make upright panes."""
    wide, tall = b[0] - a[0], b[2] - a[2]
    across = 1 if v.panes == "cross" else max(1, round(wide / 0.20)) - 1
    up = 1 if v.panes == "cross" else max(1, round(tall / 0.30)) - 1
    up = up or not across                   # a small pane has one bar at least
    w, face = 0.016, y0 + 0.003
    posts = []
    for k in range(across):
        x = a[0] + wide * (k + 1) / (across + 1)
        posts.append(asm.house(board(f"{tag} bar {k}", "front", (x - w / 2, face, a[2] - 0.001), (x + w / 2, a[1] + 0.001, b[2] + 0.001), "y", 0.002, "z"),
                               [panel, *frame]))
    edges = [a[0] - 0.001, *(a[0] + wide * (k + 1) / (across + 1) for k in range(across)), b[0] + 0.001]
    for n in range(up):
        z = a[2] + tall * (n + 1) / (up + 1)
        for k, (l, r) in enumerate(zip(edges, edges[1:])):
            lo = l if k == 0 else l + w / 2 - 0.001
            hi = r if k == across else r - w / 2 + 0.001
            asm.house(board(f"{tag} cross bar {n}.{k}", "front", (lo, face, z - w / 2), (hi, a[1] + 0.001, z + w / 2), "y", 0.002, "x"),
                      [panel, *frame, *posts])
