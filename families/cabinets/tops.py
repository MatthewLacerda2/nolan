"""The top of a case: a board over its sides, what is round its edge, and a cornice. Pure Python."""
from core.furniture.boards import HOUSED, Assembly, board, chamfered, shaped
from core.mesh import Vec2

from .layout import Rect
from .structure import Sizes, Variants

MOULD = 0.013                                    # how tall the small one under a top's edge is, m
MOULDING = 0.045                                # how deep a cornice's members are, m


def bowed(x0: float, x1: float, y0: float, y1: float, bow: float, half: float, steps: int = 12) -> tuple[Vec2, ...]:
    """A plan whose front, at y0 in the middle, falls back by `bow` at `half` from it."""
    if not bow:
        return (x0, y0), (x1, y0), (x1, y1), (x0, y1)
    line = [x0 + (x1 - x0) * k / steps for k in range(steps + 1)]
    return (*((x, y0 + bow * (x / half) ** 2) for x in line), (x1, y1), (x0, y1))


def make_top(asm: Assembly, v: Variants, s: Sizes, foot: Rect, z: float, tall: float, prefix: str = "", tag: str = "",
             ends: Vec2 = (1.0, 1.0)) -> tuple[Rect, float]:
    """Over the rectangle `foot` (x from, x to, y from, y to), from z up: a board `tall` thick, and what its variant has on it. Gives
    where things can be put on it, a rectangle that lies wholly on the highest board and free of a gallery, and how high. `tag` begins the names
    of what is on it; `ends` is 0 at a side where something stands against it, and what goes past the case does not there."""
    out, high = s.overhang, s.gallery
    x0, x1, y0, y1 = foot
    half = (x1 - x0) / 2
    over = out if v.top in ("over", "moulded", "gallery") else 0.0
    edge = {"square": 0.0015, "eased": min(0.006, 0.3 * tall), "bullnose": 0.46 * tall}[v.edge if v.top != "cornice" else "square"]
    a, b = ends
    outline = chamfered(bowed(x0 - a * over, x1 + b * over, y0 - over, y1, s.bow, half), 0.0015 if edge < 0.003 else edge)
    asm.house(shaped(f"{prefix}top", "top", "z", z, z + tall, outline, edge, rim=1 if edge < 0.003 else 3))
    free = (x0 - over, x1 + over, y0 - over + s.bow * ((half + over) / half) ** 2, y1)          # behind the corners of a bow
    if v.top == "moulded":                  # a small moulding under its edge, round three sides
        t = 0.4 * over + 0.002
        inner = (x0, x1, y0)
        line = _round(inner, y1, t, s.bow, half, 0.0)
        asm.house(shaped("moulding", "top", "z", z - MOULD, z, line, 0.35 * t, rim=2), [asm.parts[-1]], solid=False)
    if v.top == "gallery":                  # boards that stand on it, along the back and part of the sides
        top = asm.parts[-1]
        zt, t = z + tall, 0.014
        a, b = x0 - over + 0.012, x1 + over - 0.012
        asm.house(board("gallery rear", "top", (a, y1 - 0.012 - t, zt), (b, y1 - 0.012, zt + high), "y", 0.004, rim=2), [top])
        rear = asm.parts[-1]
        deep = 0.62 * (y1 - y0)
        y = y1 - 0.012 - t + 0.001
        for name, x in (("left", a), ("right", b - t)):
            line = ((y - deep, zt), (y, zt), (y, zt + high), (y - 0.30 * deep, zt + high), (y - 0.62 * deep, zt + 0.80 * high), (y - 0.90 * deep, zt + 0.42 * high),
                    (y - deep, zt + 0.25 * high))
            asm.house(shaped(f"gallery {name}", "top", "x", x, x + t, line, 0.004, "y", rim=2), [top, rear])
        free = (a + t, b - t, y0 - over, y1 - 0.012 - t)
    if v.top == "cornice":
        lid = asm.parts[-1]
        low, outs, members = z + tall, (0.010, 0.028, 0.040), []
        for k, (h, o) in enumerate(zip(s.crown, outs)):
            if k < 2:                       # hollow behind: nobody looks down on it before the lid
                plan = _round((x0, x1, y0), y1, o, 0.0, half, MOULDING, ends)
            else:
                plan = ((x0 - ends[0] * o, y0 - o), (x1 + ends[1] * o, y0 - o), (x1 + ends[1] * o, y1), (x0 - ends[0] * o, y1))
            if k == 2:                      # and closed at the rear, as it may stand in a room
                a, b = x0 + MOULDING - HOUSED, x1 - MOULDING + HOUSED
                asm.house(board(f"{tag}cornice rear", "top", (a, y1 - 0.014, z + tall), (b, y1 - 0.002, low), "y"), [lid, *members])
                members.append(asm.parts[-1])
            line = plan if k == 1 else chamfered(plan, 0.003)
            asm.house(shaped(f"{tag}cornice {k}", "top", "z", low, low + h, line, (0.003, 0.012, 0.003)[k], rim=(2, 3, 2)[k]), members[-2:] if members else [lid])
            members.append(asm.parts[-1])
            low += h
        return (x0 - ends[0] * outs[-1], x1 + ends[1] * outs[-1], y0 - outs[-1], y1), low
    return free, z + tall


def _round(inner: tuple[float, float, float], y1: float, out: float, bow: float, half: float, back: float,
           ends: Vec2 = (1.0, 1.0)) -> tuple[Vec2, ...]:
    """A plan in the shape of a U, round the front and the sides of a case, `out` from them, times `ends` at the sides, and `back` into them."""
    x0, x1, y0 = inner
    left, right = x0 - ends[0] * out, x1 + ends[1] * out
    outer = bowed(left, right, y0 - out, y1, bow, half)
    inside = bowed(x0 + back, x1 - back, y0 + back, y1, bow, half)
    front, within = outer[:-2], inside[:-2]
    return (*front, (right, y1), (x1 - back, y1), *within[::-1], (x0 + back, y1), (left, y1))
