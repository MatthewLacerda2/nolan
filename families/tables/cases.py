"""A case of boards, its cells closed by drawers or open: a stack beside the knees, a tray under a top, a box, a row of pigeonholes.
Pure Python.

**What is modelled**: every board that is seen, and each case has a finished back. A drawer is its front; behind it is a dark board, so
that the gap round it is a dark line.
"""
from dataclasses import dataclass, replace

from core.furniture.boards import HOUSED, Assembly, Shelf, board
from core.furniture.fronts import Front, Rect, make_front
from core.furniture.handles import make_handles
from core.furniture.parts import Shape

from .structure import Variants

FRONT = 0.018           # how thick a drawer's front is, m
OFF = 0.002             # how far one laid over the boards stands off them
DARK = 0.012            # how thick the board behind it is
GAP = 0.003             # round a front
BACK = 0.012            # how thick the back is
LOW = 0.125             # a lower front has no frame
Cells = tuple[tuple[float, str], ...]               # (share of the height, drawer | open), from the bottom up
Columns = tuple[tuple[float, Cells], ...]           # (share of the width, its cells), from the left


@dataclass(frozen=True)
class Box:
    x0: float
    x1: float
    y0: float
    y1: float
    z0: float
    z1: float


@dataclass(frozen=True)
class Case:
    fronts: tuple[Front, ...]
    shelves: tuple[Shelf, ...]
    on: tuple[Shape, ...]       # the boards whose heads are at the height of the case


def make_case(asm: Assembly, v: Variants, held: tuple, name: str, box: Box, columns: Columns, t: float, lid: bool = False, back: bool = True,
              joins: tuple = ()) -> Case:
    """`held` is the `grip` of its drawers, `t` how thick its boards are; without a `lid` the table's top closes it. `joins`: what its bottom rests on."""
    drawn = [what for _, cells in columns for _, what in cells if what == "drawer"]
    overlay = bool(drawn) and v.fit == "overlay"
    y = box.y0 + (FRONT + OFF if overlay else 0.0)              # where its boards begin
    rear = box.y1 - BACK if back else box.y1
    deep = rear + (HOUSED if back else 0.0)
    head = box.z1 - (t if lid else 0.0)
    into = HOUSED if lid else 0.0
    on, fronts, shelves = [], [], []

    def add(tag: str, lo, hi, thin: str, grain: str = "x", more: tuple = ()):
        return asm.house(board(f"{name} {tag}", "body", lo, hi, thin, grain=grain, joins=more))
    for side, a in (("left", box.x0), ("right", box.x1 - t)):
        on.append(add(f"side {side}", (a, y, box.z0), (a + t, deep, head + into), "x", "z"))
    add("bottom", (box.x0 + t - HOUSED, y, box.z0), (box.x1 - t + HOUSED, deep, box.z0 + t), "z", more=joins)
    if back:
        on.append(add("back", (box.x0, rear, box.z0), (box.x1, box.y1, head + into), "y"))
    if lid:
        add("lid", (box.x0, y, head), (box.x1, box.y1, box.z1), "z")

    whole = sum(w for w, _ in columns)
    free, left = box.x1 - box.x0 - t * (len(columns) + 1), box.x0 + t
    for n, (share, cells) in enumerate(columns):
        x0, x1 = left, left + free * share / whole
        left = x1 + t
        if n < len(columns) - 1:
            on.append(add(f"divider {n}", (x1, y, box.z0 + t - HOUSED), (x1 + t, deep, head + into), "x", "z"))
        # a board between two cells of a column, but for drawers that are laid over it
        parted = [not overlay or a[1] == "open" or b[1] == "open" for a, b in zip(cells, cells[1:])]
        room, low, all_ = head - box.z0 - t - t * sum(parted), box.z0 + t, sum(h for h, _ in cells)
        for m, (h, what) in enumerate(cells):
            z0, z1 = low, low + room * h / all_
            over = m < len(cells) - 1 and parted[m]
            under = m == 0 or parted[m - 1]
            low = z1 + (t if over else 0.0)
            tag = f"{n}.{m}"
            if over:
                add(f"shelf {tag}", (x0 - HOUSED, y, z1), (x1 + HOUSED, deep, low), "z")
            if what == "open":
                shelves.append(Shelf(f"{name} {tag}", x0, x1, y, rear, z0, z1 - z0))
                continue
            top = m == len(cells) - 1
            dark = (z0 - (HOUSED if under else 0.0), z1 + (HOUSED if over or top and lid else -0.0005 if top else 0.0))
            if overlay:
                rect = (box.x0 + 0.0008 if n == 0 else x0 - t / 2 + GAP / 2, box.x1 - 0.0008 if n == len(columns) - 1 else x1 + t / 2 - GAP / 2,
                        box.z0 + 0.0008 if m == 0 else z0 - (t / 2 if under else 0.0) + GAP / 2,
                        (box.z1 - (0.0008 if lid else GAP)) if top else z1 + (t / 2 if over else 0.0) - GAP / 2)
            else:
                rect = (x0 + GAP, x1 - GAP, z0 + GAP, z1 - GAP)
            fronts.append(drawer(asm, v, held, f"{name} {tag}", rect, box.y0, (x0 - HOUSED, x1 + HOUSED, *dark)))
    return Case(tuple(fronts), tuple(shelves), tuple(on))


def drawer(asm: Assembly, v: Variants, held: tuple, cell: str, rect: Rect, y0: float, dark: Rect, joins: tuple = ()) -> Front:
    """A drawer's front in a rectangle, its face at `y0`, before the dark board that closes its cell."""
    y1 = y0 + FRONT
    behind = asm.house(board(f"dark {cell}", "inside", (dark[0], y1, dark[2]), (dark[1], y1 + DARK, dark[3]), "y", 0.0006, joins=joins))
    return front_on(asm, v, held, cell, rect, y0, behind.name)


def front_on(asm: Assembly, v: Variants, held: tuple, cell: str, rect: Rect, y0: float, on: str) -> Front:
    look = "flat" if rect[3] - rect[2] < LOW and v.front in ("framed", "raised") else v.front
    name = f"front {cell}"
    parts = make_front(asm, name, look, True, rect, y0, y0 + FRONT, on, "head" if v.handle == "cutout" else "")
    front = Front(name, cell, True, rect, y0, y0 + FRONT, parts, look)
    return replace(front, pulls=make_handles(asm, v.handle, *held, front))


def in_row(count: int, what: str = "drawer") -> Columns:
    return tuple((1.0, ((1.0, what),)) for _ in range(count))


def of_drawers(count: str) -> Columns:
    """The cells of a tray under a top."""
    return in_row(1, "open") if count == "niche" else in_row({"one": 1, "two": 2, "three": 3}[count])


def stacked(letters: str) -> Columns:
    """The drawers of a stack, told from the head down."""
    return ((1.0, tuple((float("ab".index(c) + 1), "drawer") for c in reversed(letters))),)
