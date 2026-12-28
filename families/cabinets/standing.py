"""Whether a piece stands by itself, and with its doors and drawers open as the standard for clothing storage tries it. Pure
Python. The numbers and what they rest on are in REFERENCES.md.

What is behind a front is not modelled, so its weight is worked out here: a drawer's box, the shelves behind a door.
"""
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from core.furniture.fronts import Front
from core.furniture.weight import DENSITY

from .layout import Cell

SCOPE = 0.686           # the least height the standard is for, 27 inches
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
    load: float
    y0: float                   # where the space it is in begins, behind its front
    depth: float


def drawers(fronts: Sequence[Front], cells: Sequence[Cell], depths: Mapping[str, tuple[float, float]], kg_of_front, load: float) -> list[Drawer]:
    """The drawers of a piece. `depths`: y from, y to of the space in each cell; `load`: what they are filled with, kg/m3."""
    by_name = {c.name: c for c in cells}
    out = []
    for f in fronts:
        if f.drawer:
            c, (y0, y1) = by_name[f.cell], depths[f.cell]
            w, h, d = c.width - 0.026, 0.8 * c.height, y1 - y0 - 0.02
            box = DENSITY["wood"] * BOX * (2 * d * h + w * h + 0.6 * w * d)
            out.append(Drawer(f, box + kg_of_front(f), load * w * h * d, y0, d))
    return out


def hidden(cells: Sequence[Cell], fronts: Sequence[Front], depths: Mapping[str, tuple[float, float]]) -> list[Load]:
    """What of a piece is not built: (kg, y), each in the middle of its cell."""
    out = []
    for d in drawers(fronts, cells, depths, lambda f: 0.0, 0.0):
        out.append((d.box, sum(depths[d.front.cell]) / 2))
    for c in cells:
        if c.closed and c.what != "drawer":
            y0, y1 = depths[c.name]
            count = 1 if c.height > 1.2 else max(0, round(c.height / SHELF_EVERY) - 1)      # a tall one is for hanging
            out.append((count * DENSITY["wood"] * 0.018 * c.width * (y1 - y0), (y0 + y1) / 2))
    return out


def tips(kg: float, y: float, toe: float, height: float, opened: Sequence[Drawer], doors: Sequence[tuple[Front, float]],
         one_out: bool = False) -> str | None:
    """What tips the piece over its front feet, at y = `toe`, or None: every door open and every drawer out and full, or a pull at
    its head with them closed. With `one_out`, whose drawers lock each other, only the drawer that turns it most."""
    turn = kg * (y - toe)                       # what holds it back, kg m
    if turn * GRAVITY < PULL * min(height, REACH):
        return f"a pull of {PULL:.0f} N at {min(height, REACH):.2f} m"
    # the box of each comes forward, and its load with it
    drawn = [d.box * DRAWN * d.depth - d.load * (d.y0 + d.depth / 2 - DRAWN * d.depth - toe) for d in opened]
    turn -= max(drawn, default=0.0) if one_out else sum(drawn)
    for f, weight in doors:                     # a quarter turn about its hinge
        turn -= weight * (f.rect[1] - f.rect[0]) / 2
    return f"{'a' if one_out else 'every'} drawer out and full, and every door open" if turn < 0 else None
