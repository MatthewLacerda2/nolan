"""Headboards and footboards: two posts with something between them, a padded board, or a case of shelves. Pure Python."""
import math
from collections.abc import Callable
from dataclasses import dataclass, replace

from core.furniture.lines import Profile, along, curved
from core.furniture.members import leg, rail
from core.furniture.parts import FIRST, LAST, Bar, Shape, Slab, Weave, beside, rests, sunk
from core.furniture.soft import Quilt, Soft, about, bowed, folds, squared
from core.mesh import Vec2, Vec3, ellipse
from core.streams import Streams

from .structure import Sizes, Variants

X: Vec3 = (1.0, 0.0, 0.0)
Y: Vec3 = (0.0, 1.0, 0.0)
Z: Vec3 = (0.0, 0.0, 1.0)
GROOVE = 0.008          # how deep a panel stands in the wood round it, m
SEWN = 0.05             # and how far padding goes into what it is sewn to
COARSE = 0.05           # between two samples over a wide board, m
CANE = 0.036            # between two strands of a caned panel
BALL: Profile = ((0, 0.3), (0.08, 0.55), (0.2, 0.8), (0.4, 0.98), (0.55, 1.0), (0.72, 0.9), (0.86, 0.68), (0.95, 0.4), (1, 0.15))
SPINDLE: Profile = ((0, 0.7), (0.18, 0.95), (0.24, 0.62), (0.28, 1.0), (0.32, 0.62), (0.5, 1.0), (0.68, 0.62), (0.72, 1.0), (0.76, 0.62), (0.82, 0.95), (1, 0.7))


@dataclass(frozen=True)
class End:
    """The posts at one end of a bed, and the room between them."""

    name: str                       # head | foot
    y: float                        # the middle of the posts
    x: float                        # and how far to either side they stand
    post: float                     # how thick they are
    low: float                      # where what fills it starts, over the floor
    top: float                      # and where it ends
    flat: bool                      # square posts

    @property
    def names(self) -> tuple[str, str]:
        return f"{self.name} post left", f"{self.name} post right"


def posts(end: End, tall: float, shape: Profile, eased: bool = True) -> list[Bar]:
    return [leg(name, (side * end.x, end.y, 0.0), (side * end.x, end.y, tall), end.post, shape, (), end.flat, (LAST,) if eased else ())
            for name, side in zip(end.names, (-1, 1))]


def knobs(end: End, tall: float, wide: float, high: float) -> list[Bar]:
    """A ball on each post."""
    out = []
    for name, side in zip(end.names, (-1, 1)):
        path, sizes = along((side * end.x, end.y, tall - 0.004), (side * end.x, end.y, tall + high), BALL)
        out.append(Bar(f"{name} knob", "frame", path, wide, wide, Y, (sunk(name, FIRST),), True, sizes))
    return out


def crest_of(end: End, v: Variants, tall: float) -> tuple[list[Bar], Callable[[float], float]]:
    """The rail along the top, straight or in a bow, and how high its middle is at a place across."""
    rise = min(0.16, 0.30 * (end.top - end.low)) if v.crest == "arched" else 0.0
    z = end.top - tall / 2 - 0.018 - rise
    if v.frame == "metal":
        z = end.top - tall / 2 - rise - 0.02
    thick = _thick(end, v)
    if not rise:
        return [rail(f"{end.name} top rail", (-end.x, end.y, z), (end.x, end.y, z), end.names, end.post, thick, tall, v.frame == "metal")], lambda x: z
    short = end.x - max(end.post / 2 - 0.008, thick / 2 + 0.0015)

    def at(x: float) -> float:
        return z + rise * (0.5 + 0.5 * math.cos(math.pi * min(1.0, abs(x) / (0.88 * end.x))))
    path = tuple((short * k / 12, end.y, at(short * k / 12)) for k in range(-12, 13))
    return [Bar(f"{end.name} top rail", "frame", path, thick, tall, Z, (sunk(end.names[0], FIRST), sunk(end.names[1], LAST)), v.frame == "metal", sides=10)], at


def crown_drop(end: End, v: Variants) -> float:
    """How much lower than the middle of its top the posts of a bowed end are."""
    return min(0.16, 0.30 * (end.top - end.low)) if v.crest == "arched" else 0.0


def _thick(end: End, v: Variants) -> float:
    return min(0.030, 0.62 * end.post) if v.frame != "metal" else 0.62 * end.post


def filled(kind: str, end: End, v: Variants, seeded: Streams) -> list[Shape]:
    """What stands between the posts."""
    size = seeded("filling", end.name)
    one, two = size.draw((0.0, 1.0)), size.draw((0.0, 1.0))
    thick, inner = _thick(end, v), end.x - end.post / 2
    if kind == "planks":
        return _planks(end, v, one, thick)
    if kind == "arched":
        return _arched(end, thick, one)
    tall = thick if v.frame == "metal" else 0.055 + 0.035 * one
    crest, at = crest_of(end, v, tall)
    low = rail(f"{end.name} low rail", (-end.x, end.y, end.low), (end.x, end.y, end.low), end.names, end.post, thick, tall, v.frame == "metal")
    out: list[Shape] = [*crest, low]
    rails = (low.name, crest[0].name)
    if kind in ("panel", "cane"):
        return out + _bays(kind, end, max(1, v.bays), rails, tall, at(0.0), thick, two)
    if kind == "scrolls":
        return out + _scrolls(end, rails, tall, at, two)
    pitch = {"slats": 0.125 + 0.05 * two, "spindles": 0.085 + 0.035 * two, "bars": 0.10 + 0.05 * two}[kind]
    count = max(3, round(2 * inner / pitch))
    for k in range(count):
        x = -inner + 2 * inner * (k + 0.5) / count
        a, b = (x, end.y, end.low), (x, end.y, at(x))
        joins = (sunk(rails[0], FIRST), sunk(rails[1], LAST, 0.10))     # further into a bowed one
        name = f"{end.name} {kind[:-1]} {k}"
        if kind == "slats":
            wide = (0.42 + 0.2 * one) * 2 * inner / count
            out.append(Bar(name, "frame", (a, b), wide, 0.013, Y, joins, round=False))
        elif kind == "spindles":
            path, sizes = along(a, b, SPINDLE)
            out.append(Bar(name, "frame", path, 0.7 * thick, 0.7 * thick, Y, joins, True, sizes, sides=8))
        else:
            out.append(Bar(name, "frame", (a, b), 0.55 * thick, 0.55 * thick, Y, joins, sides=8))
    return out


def _planks(end: End, v: Variants, share: float, thick: float) -> list[Shape]:
    room = end.top - end.low
    count = max(2, round(room / (0.13 + 0.07 * share)))
    gap = 0.012 + 0.016 * share
    tall = (room - gap * (count - 1)) / count
    out = []
    for k in range(count):
        z = end.low + tall / 2 + k * (tall + gap)
        board = rail(f"{end.name} plank {k}", (-end.x, end.y, z), (end.x, end.y, z), end.names, end.post, min(thick, 0.024), tall)
        out.append(replace(board, role="panel") if v.frame == "metal" else board)
    return out


def board(name: str, x: float, y: float, z0: float, outline: tuple[Vec2, ...], thick: float, joins: tuple, role: str = "frame", edge: float = 0.003) -> Slab:
    """An upright board that faces the foot; `outline` is seen from there, from x and z0, and `y` is its rear."""
    zs = [b for _, b in outline]
    middle = (min(zs) + max(zs)) / 2
    return Slab(name, role, (x, y, z0 + middle), X, Z, about(outline, (0.0, middle)), thick, joins, edge, grid=COARSE)


def rectangle(a: float, b: float) -> tuple[Vec2, ...]:
    return ((-a, 0.0), (a, 0.0), (a, b), (-a, b))


def _bays(kind: str, end: End, count: int, rails: tuple[str, str], tall: float, top: float, thick: float, share: float) -> list[Shape]:
    out: list[Shape] = []
    inner, stile = end.x - end.post / 2, 0.045 + 0.03 * share
    wide = (2 * inner - stile * (count - 1)) / count
    z0, z1 = end.low + tall / 2 - GROOVE, top - tall / 2 + GROOVE
    held = [end.names[0], *(f"{end.name} stile {k}" for k in range(count - 1)), end.names[1]]
    for k in range(count - 1):
        x = -inner + (k + 1) * wide + (k + 0.5) * stile
        out.append(Bar(held[k + 1], "frame", ((x, end.y, end.low), (x, end.y, top)), stile, 0.8 * thick, Y, (sunk(rails[0], FIRST), sunk(rails[1], LAST)), round=False))
    for k in range(count):
        x = -inner + wide / 2 + k * (wide + stile)
        joins = tuple(rests(n, GROOVE + 0.004) for n in (*rails, held[k], held[k + 1]))
        outline = rectangle(wide / 2 + GROOVE, z1 - z0)
        if kind == "cane":
            middle = (z1 - z0) / 2
            out.append(Weave(f"{end.name} cane {k}", "panel", (x, end.y + 0.003, z0 + middle), X, Z, about(outline, (0.0, middle)), 0.006, joins, pitch=CANE, grid=COARSE))
            continue
        name = f"{end.name} panel {k}"
        out.append(board(name, x, end.y + 0.005, z0, outline, 0.010, joins))
        if share > 0.4 and z1 - z0 > 0.2:       # a raised field, on the side that is seen and on the other
            m = 0.045
            field = rectangle(wide / 2 - m, z1 - z0 - 2 * GROOVE - 2 * m)
            out.append(board(f"{name} field", x, end.y - 0.0045, z0 + GROOVE + m, field, 0.007, (rests(name),), edge=0.006))
            out.append(board(f"{name} rear field", x, end.y + 0.0115, z0 + GROOVE + m, field, 0.007, (rests(name),), edge=0.006))
    return out


def _arched(end: End, thick: float, share: float) -> list[Shape]:
    inner, rise = end.x - end.post / 2 + GROOVE, min(0.16, 0.30 * (end.top - end.low))
    tall, n = end.top - end.low, 20
    arch = []
    for k in range(n + 1):
        t = 1 - 2 * k / n
        arch.append((inner * t, tall - rise * (abs(t) ** 2.2 if share < 0.5 else 0.5 - 0.5 * math.cos(math.pi * abs(t)))))
    outline = ((-inner, 0.0), (0.0, 0.0), (inner, 0.0), *arch)
    arch_board = board(f"{end.name} board", 0.0, end.y + 0.4 * thick, end.low, outline, 0.8 * thick, tuple(rests(n, GROOVE + 0.004) for n in end.names), edge=0.006)
    return [arch_board]


def _scrolls(end: End, rails: tuple[str, str], tall: float, at: Callable[[float], float], share: float) -> list[Shape]:
    """Upright bars that wave, each the mirror of the next, with a ring where two of them part."""
    inner, rod = end.x - end.post / 2, 0.013
    count = 2 * max(2, round(inner / (0.13 + 0.03 * share)))
    step, out = 2 * inner / count, []
    for k in range(count):
        x, side = -inner + (k + 0.5) * step, 1 if k % 2 else -1
        z0, z1, swing = end.low, at(x), 0.36 * step
        points = [(x + side * swing * math.sin(2 * math.pi * t), end.y, z0 + (z1 - z0) * t) for t in (0, 0.125, 0.25, 0.375, 0.5, 0.625, 0.75, 0.875, 1)]
        out.append(Bar(f"{end.name} scroll {k}", "frame", curved(points, 3), rod, rod, Y, (sunk(rails[0], FIRST), sunk(rails[1], LAST)), sides=8))
        high = z1 - z0
        if k % 2 == 0:              # the two waves part in the lower half: a ring between them there
            r = step / 2 + swing - 0.4 * rod
            if r < 0.25 * high - 0.03:
                ring = tuple((x + step / 2 + a, end.y, z0 + 0.25 * high + b) for a, b in ellipse(r, r, 20))
                out.append(Bar(f"{end.name} ring {k}", "frame", ring, rod, rod, Y, (rests(f"{end.name} scroll {k}", rod), rests(f"{end.name} scroll {k + 1}", rod)),
                               closed=True, sides=8))
    return out


# ---------- padded ------------------------------------------------------------------

def padded_board(kind: str, v: Variants, s: Sizes, seeded: Streams, half: float, y: float, bed: float) -> list[Shape]:
    """A padded headboard whose front is at `y`, `half` wide to either side, on two feet; `bed` is how far out the bed itself is."""
    size = seeded("padding")
    one, two = size.draw((0.0, 1.0)), size.draw((0.0, 1.0))
    low, quilted, wide = 0.10, kind in ("tufted", "channelled") or kind == "winged" and one < 0.7, 2 * half
    thick, tall, puff = 0.055 + 0.03 * two, s.head - low, 0.034 if quilted else 0.016
    flat = bowed(wide, tall, 0.03 if v.crest != "straight" else 0.022, step=0.09)
    shape = flat
    if v.crest == "arched":
        shape = tuple((a, b - 0.17 * max(0.0, b / tall + 0.5) ** 2 * abs(2 * a / wide) ** 2.4) for a, b in flat)
    if v.crest == "shouldered":         # drawn in at both ends of its top, in a hollow curve
        shape = tuple((a, b - 0.13 * max(0.0, b / tall + 0.5) ** 2 * _step((abs(2 * a / wide) - 0.70) / 0.16)) for a, b in flat)
    rear = y + puff + thick
    board = Soft("head board", "body", (0.0, rear, low + tall / 2), X, Z, shape, thick, (), edge=0.014, crown=(0.0, 0.0 if quilted else puff), puff=0.35,
                 blind=("under", "top") if quilted else ("under",), folds=folds(seeded("headboard cloth"), 0.25, 0.3), grid=squared(flat), filled=110.0)
    out: list[Shape] = [board]
    out += [leg(f"head strut {name}", (side * 0.72 * half, rear - thick / 2, 0.0), (side * 0.72 * half, rear - thick / 2, low + 0.05), 0.04, ((0, 1.0), (1, 1.0)),
                (sunk("head board", LAST),), True) for name, side in (("left", -1), ("right", 1))]
    if quilted:
        drop = {"arched": 0.17, "shouldered": 0.13}.get(v.crest, 0.0)
        z0, z1, across = s.base + 0.6 * s.mattress, s.head - drop - 0.035, wide - 0.07
        rows = max(1, round((z1 - z0) / (0.13 + 0.04 * one)))
        channels = kind == "channelled" or kind == "winged" and one > 0.4
        step = across / (round(across / (0.10 + 0.07 * two)) // 2 * 2 + 1) if channels else across / round(across / (0.19 + 0.06 * two))
        column = 0.96 * (z1 - z0) if rows == 1 else 2 * (z1 - z0) / (rows + 0.3)
        out.append(Quilt("head quilt", "body", (0.0, y + puff + 0.004, (z0 + z1) / 2), X, Z, bowed(across, z1 - z0, 0.02, step=0.09), 0.012,
                         (rests("head board", SEWN),), pattern="channels" if channels else "tufts", pitch=(step, column), rows=rows, deep=0.030,
                         folds=folds(seeded("quilt cloth"), 0.2), filled=60.0))
    if kind == "winged":
        deep, high = 0.13 + 0.08 * two, s.head - low + 0.008
        for name, side in (("left", -1), ("right", 1)):
            flat = ((0.0, 0.0), (deep + puff + thick + 0.004, 0.0), (deep + puff + thick + 0.004, high), (0.30 * deep, high), (0.08 * deep, high - 0.05), (0.0, high - 0.16),
                    (0.0, high / 2))
            shape = about(flat, (deep / 2, high / 2))
            x = bed + 0.008 if side > 0 else -bed - 0.008 - 0.05
            out.append(Soft(f"wing {name}", "body", (x, y - deep + deep / 2, low + high / 2), Y, Z, shape, 0.05, (rests("head board", 0.06), *((beside("head quilt", SEWN),) if quilted else ())),
                            edge=0.012, crown=(0.006, 0.006), folds=folds(seeded("wing cloth", name), 0.3, 0.1), filled=80.0))
    return out


def _step(t: float) -> float:
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


# ---------- plain boards and shelves --------------------------------------------------

def slab_board(v: Variants, s: Sizes, half: float, y: float, thick: float) -> list[Shape]:
    """A plain board, or a few side by side, that stands on the floor behind the bed."""
    count = max(1, v.bays) if v.headboard == "panel" else 1
    out: list[Shape] = []
    if v.headboard == "planks":
        rows = max(3, round(s.head / 0.17))
        tall = s.head / rows
        out = [leg(f"head batten {name}", (side * 0.6 * half, y + thick + 0.0135, 0.0), (side * 0.6 * half, y + thick + 0.0135, s.head - 0.05), 0.028, ((0, 1.0), (1, 1.0)), (), True)
               for name, side in (("left", -1), ("right", 1))]
        for k in range(rows):
            out.append(board(f"head plank {k}", 0.0, y + thick, k * tall + 0.002, rectangle(half, tall - 0.005), thick, (rests("head batten left"), rests("head batten right"))))
        return out
    wide = 2 * half / count
    for k in range(count):
        out.append(board(f"head board {k}", -half + (k + 0.5) * wide, y + thick, 0.0, rectangle(wide / 2 - (0.002 if count > 1 else 0.0), s.head), thick, ()))
    return out


def shelved(v: Variants, s: Sizes, seeded: Streams, half: float, y: float) -> list[Shape]:
    """A case with open niches over the mattress."""
    size = seeded("shelves")
    deep, wall = size.draw((0.18, 0.26)), size.draw((0.020, 0.028))
    middle, floor = y + deep / 2, min(s.top + size.draw((0.04, 0.12)), s.head - 0.24)
    rows = 2 if s.head - floor > 0.44 else 1
    inner = half - wall
    out: list[Shape] = []
    for name, side in (("left", -1), ("right", 1)):
        x = side * (half - wall / 2)
        out.append(Bar(f"case side {name}", "frame", ((x, middle, 0.0), (x, middle, s.head - wall)), deep, wall, X, (), round=False, level=(FIRST, LAST), edge=0.002))
    sides = ("case side left", "case side right")
    out.append(Bar("case top", "frame", ((-half, middle, s.head - wall / 2), (half, middle, s.head - wall / 2)), deep, wall, Z, tuple(rests(n) for n in sides), round=False, edge=0.002))
    heights = [floor + (s.head - wall - floor) * k / rows for k in range(rows)]
    for k, z in enumerate(heights):
        ends = inner + 0.5 * wall
        out.append(Bar(f"shelf {k}", "frame", ((-ends, middle - 0.002, z), (ends, middle - 0.002, z)), deep - 0.004, wall, Z, (sunk(sides[0], FIRST), sunk(sides[1], LAST)), round=False, edge=0.002))
    for k in range(max(1, v.bays) - 1):
        x = -inner + 2 * inner * (k + 1) / v.bays
        for j, z in enumerate(heights):
            over = f"shelf {j + 1}" if j + 1 < rows else "case top"
            up = heights[j + 1] if j + 1 < rows else s.head - wall / 2
            out.append(Bar(f"divider {k} {j}", "frame", ((x, middle, z + 0.2 * wall), (x, middle, up - 0.2 * wall)), deep - 0.02, 0.8 * wall, X,
                           (sunk(f"shelf {j}", FIRST), sunk(over, LAST)), round=False, edge=0.002))
    out.append(board("case back", 0.0, y + deep + 0.007, 0.03, rectangle(half - 0.004, s.head - 0.04), 0.008, tuple(rests(n) for n in (*sides, "case top"))))
    out.append(board("case front", 0.0, y + 0.014, 0.0, rectangle(inner + 0.001, floor - wall / 2 - 0.001), 0.012, tuple(rests(n) for n in sides)))
    return out
