"""How a case is divided: a layout as text, and the rectangles it comes to in a case of some size. Pure Python.

    "0.7: drawer | drawer / drawer / drawer"

is, from the top, a low row of two drawers over two rows of one. A **band** (between slashes) goes the whole width and may say
how tall it is beside the others; its **columns** (between bars) may say how wide (`2* pair`), and a column's **cells**
(between commas, from the top) how tall. A cell is one of CELLS; `books` stands for as many open shelves as fit.
"""
from dataclasses import dataclass

CLOSED = ("drawer", "door", "pair", "glazed", "slide2", "slide3", "blank", "basin")     # blank: a front that does not open; basin: that of a sink
CELLS = (*CLOSED, "open", "books")
DOORS = ("door", "pair", "slide2", "slide3")

Rect = tuple[float, float, float, float]        # x from, x to, z from, z to


@dataclass(frozen=True)
class Cell:
    """An opening of the grid: its clear rectangle, and what fills it."""

    name: str           # its place: band, column and cell, from the top left
    what: str
    x0: float
    x1: float
    z0: float
    z1: float

    @property
    def closed(self) -> bool:
        return self.what in CLOSED

    @property
    def width(self) -> float:
        return self.x1 - self.x0

    @property
    def height(self) -> float:
        return self.z1 - self.z0


@dataclass(frozen=True)
class Member:
    """What stands between two openings: upright or level, its face as seen from the front."""

    upright: bool
    x0: float
    x1: float
    z0: float
    z1: float


Grid = tuple[tuple[float, tuple[tuple[float, tuple[tuple[float, str], ...]], ...]], ...]


def _weighed(text: str, mark: str) -> tuple[float, str]:
    """"0.7: rest" with the mark ":" -> (0.7, "rest"), and 1 where no number stands before it."""
    head, found, rest = text.partition(mark)
    return (float(head), rest.strip()) if found else (1.0, text.strip())


def parse(text: str) -> Grid:
    """((band's height, ((column's width, ((cell's height, what), ...)), ...)), ...)"""
    bands = []
    for band in text.split("/"):
        tall, rest = _weighed(band, ":")
        columns = []
        for column in rest.split("|"):
            wide, cells = _weighed(column, "*")
            row = []
            for cell in cells.split(","):
                *share, what = cell.split()
                if what not in CELLS:
                    raise ValueError(f"layout {text!r}: {what!r} is not one of {CELLS}")
                row.append((float(share[0]) if share else 1.0, what))
            columns.append((wide, tuple(row)))
        bands.append((tall, tuple(columns)))
    return tuple(bands)


def cells_in(text: str) -> tuple[str, ...]:
    """What the cells of a layout are, `books` as `open`."""
    return tuple("open" if what == "books" else what for part in text.split("//") for _, columns in parse(part)
                 for _, cells in columns for _, what in cells)


def _shares(weights: list[float], low: float, high: float, between: float) -> list[tuple[float, float]]:
    clear = high - low - between * (len(weights) - 1)
    out = []
    for w in weights:
        size = clear * w / sum(weights)
        out.append((low, low + size))
        low += size + between
    return out


def solve(grid: Grid, area: Rect, upright: float, level: float, pitch: float, grade: float) -> tuple[list[Cell], list[Member]]:
    """The cells and members of a grid that fills an area. `pitch` is the clear height that shelves for books are
    set near, `grade` how much taller each is than the one over it, as a share."""
    x0, x1, z0, z1 = area
    cells, members = [], []
    rows = _shares([h for h, _ in grid], -z1, -z0, level)            # from the top down
    for b, ((_, columns), (top, low)) in enumerate(zip(grid, rows)):
        if b:
            members.append(Member(False, x0, x1, -top, -top + level))
        spans = _shares([w for w, _ in columns], x0, x1, upright)
        for c, ((_, row), (left, right)) in enumerate(zip(columns, spans)):
            if c:
                members.append(Member(True, left - upright, left, -low, -top))
            row = [piece for share, what in row for piece in _spread(share, what, row, low - top, level, pitch, grade)]
            for k, ((_, what), (a, b2)) in enumerate(zip(row, _shares([h for h, _ in row], top, low, level))):
                if k:
                    members.append(Member(False, left, right, -a, -a + level))
                cells.append(Cell(f"{b + 1}.{c + 1}.{k + 1}", what, left, right, -b2, -a))
    return cells, members


def _spread(share: float, what: str, row, tall: float, level: float, pitch: float, grade: float) -> list[tuple[float, str]]:
    if what != "books":
        return [(share, what)]
    tall *= share / sum(s for s, _ in row)
    count = max(1, round((tall + level) / (pitch + level)))
    sizes = [1.0 + grade * k for k in range(count)]
    return [(share * s / sum(sizes), "open") for s in sizes]
