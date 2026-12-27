"""Whether a piece stands by itself, and with its doors and drawers open as the standard for clothing storage tries it. Pure
Python. The numbers and what they rest on are in REFERENCES.md.

What is behind a front is not modelled, so its weight is worked out here: a drawer's box, the shelves behind a door.
"""
from collections.abc import Sequence
from dataclasses import dataclass

from core.furniture.weight import DENSITY

from .fronts import Front
from .layout import Cell

SCOPE = 0.686           # the least height the standard is for, 27 inches
CLOTHES = 136.0         # what a drawer is filled with, kg for each m3 of it: 8.5 pounds a cubic foot
DRAWN = 2 / 3           # how far a drawer comes out, of its depth
PULL, REACH = 44.0, 1.42        # someone pulls at it: newtons, and the highest they reach, m
GRAVITY = 9.81
BOX = 0.012             # how thick a drawer's box is, m
SHELF_EVERY = 0.42      # between two shelves behind a door, m

Load = tuple[float, float]                      # kilograms, and how far behind the piece's middle


@dataclass(frozen=True)
class Drawer:
    front: Front
    box: float                  # kg, with its front
    clothes: float
    depth: float


def drawers(fronts: Sequence[Front], cells: Sequence[Cell], inner: float, kg_of_front) -> list[Drawer]:
    by_name = {c.name: c for c in cells}
    out = []
    for f in fronts:
        if f.drawer:
            c = by_name[f.cell]
            w, h, d = c.width - 0.026, 0.8 * c.height, inner - 0.02
            box = DENSITY["wood"] * BOX * (2 * d * h + w * h + 0.6 * w * d)
            out.append(Drawer(f, box + kg_of_front(f), CLOTHES * w * h * d, d))
    return out


def hidden(cells: Sequence[Cell], fronts: Sequence[Front], inner: float, middle: float) -> list[Load]:
    """What of a piece is not built: (kg, y). `middle` is the y of the middle of the space behind the fronts."""
    out = []
    for d in drawers(fronts, cells, inner, lambda f: 0.0):
        out.append((d.box, middle))
    for c in cells:
        if c.closed and c.what != "drawer":
            count = 1 if c.height > 1.2 else max(0, round(c.height / SHELF_EVERY) - 1)      # a tall one is for hanging
            out.append((count * DENSITY["wood"] * 0.018 * c.width * inner, middle))
    return out


def tips(kg: float, y: float, toe: float, height: float, opened: Sequence[Drawer], doors: Sequence[tuple[Front, float]], inner: float) -> str | None:
    """What tips the piece over its front feet, at y = `toe`, or None: every door open and every drawer out and full, or a pull at
    its head with them closed."""
    turn = kg * (y - toe)                       # what holds it back, kg m
    if turn * GRAVITY < PULL * min(height, REACH):
        return f"a pull of {PULL:.0f} N at {min(height, REACH):.2f} m"
    for d in opened:
        turn -= d.box * DRAWN * d.depth         # its box comes forward, and its load with it
        turn += d.clothes * (d.front.y1 + d.depth / 2 - DRAWN * d.depth - toe)
    for f, weight in doors:                     # a quarter turn about its hinge
        turn -= weight * (f.rect[1] - f.rect[0]) / 2
    return "every drawer out and full, and every door open" if turn < 0 else None
