"""A case: two sides, a bottom, a top and a back, divided into cells that doors and drawers close; one, or a less deep one on
the first. Pure Python.

**What is modelled**: every board that is seen. A closed cell ends at a dark board right behind its front, so that the gap
round the front is a dark line; what would be behind that is weighed (`plan.hidden`) and not built.
"""
from dataclasses import dataclass, replace

from core.furniture.boards import HOUSED, Assembly, Shelf, board, shaped
from core.furniture.fronts import Front, bowed_front, make_front
from core.furniture.handles import make_handles
from core.streams import Streams

from ..bases import make_base
from ..kinds import Form
from ..layout import DOORS, Cell, Member, Rect, cells_in, parse, solve
from ..structure import SAG, Sizes, Variants
from ..tops import MOULD, bowed, make_top

OFF = 0.002             # how far an overlaid front stands off the case, m
DARK = 0.012            # how thick the board behind a front is
STRIP = 0.066           # how deep a rail between two closed cells is
FACE = 0.020            # how thick a face frame is
BACK, BACK_IN = 0.006, 0.010        # the back's thickness, and how far its front is let in from the rear
CHANNEL = 0.020         # the gap a hand goes in over a front without a handle
LOW = 0.150             # a lower drawer beside doors has no frame
SLIDE = 0.003           # between two sliding doors


@dataclass(frozen=True)
class Gap:
    """A place in a kitchen for what is not built here: its clear room, z to None where nothing is over it."""

    what: str                       # cooker | dishwasher | fridge | hood
    x: tuple[float, float]
    y: tuple[float, float]
    z: tuple[float, float | None]


@dataclass(frozen=True)
class Sink:
    """A sink and its tap: the floor of each bowl as a surface, the height of its rim, where the tap stands and where its water comes out."""

    bowls: tuple[Shelf, ...]
    rim: float
    tap: tuple[float, float, float]
    outlet: tuple[float, float, float]


@dataclass(frozen=True)
class RunMade:
    gaps: tuple[Gap, ...]
    sink: Sink | None
    hung: frozenset[str]            # the parts that the wall holds


@dataclass(frozen=True)
class Made:
    """What a recipe gives."""

    fronts: tuple[Front, ...]
    shelves: tuple[Shelf, ...]
    cells: tuple[Cell, ...]
    top: Rect                       # x from, x to, y from, y to of what is free on its highest board
    top_z: float
    spans: tuple[tuple[str, float, float], ...]      # (a shelf, how far it goes free, how thick it is)
    depths: dict[str, tuple[float, float]]          # each cell of a case -> y from, y to of the space in it, behind its front
    backs: tuple[tuple[str, float], ...] = ()       # (a back that no cell of `depths` asks for, where its rear side of the space is)
    run: "RunMade | None" = None                     # what a kitchen has besides


def case(asm: Assembly, v: Variants, s: Sizes, seeded: Streams, form: Form) -> Made:
    half, deep = s.width / 2, s.depth / 2
    over = s.top
    crown = sum(s.crown)
    foot = (-half, half, -deep, deep)
    low = 0.0 if v.base == "floor" else s.base
    if form.recipe == "case":
        z1 = s.height - crown
        text = _cubes(s, low, z1 - over) if v.layout.isdigit() else v.layout
        if v.layout.isdigit():
            z1 = low + s.board + len(text.split("/")) * (s.pitch + s.board) - s.board + over + (s.base if v.base == "floor" else 0.0)
        made = _one(asm, v, s, form, foot, low, z1, over, text, "", v.base == "floor")
    else:
        upper, lower = (t.strip() for t in v.layout.split("//"))
        cut = seeded("lower case")
        z1, back = cut.draw(form.lower), cut.draw((0.62, 0.76)) * s.depth
        plain = replace(v, top="over" if v.top != "flush" else "flush")
        top = _lower_top(v, over)
        first = _one(asm, plain, s, form, foot, low, z1, top, lower, "", v.base == "floor")
        inset = 0.0 if v.top == "flush" else 0.012
        second = _one(asm, v, s, form, (-half + inset, half - inset, deep - back, deep), z1, s.height - crown, over, upper, "upper ", False)
        under = s.height - crown - (over if v.top == "over" else 0.0) - z1             # what hangs over the front of the upper case
        counter = Shelf("counter", *first.top[:3], deep - back, z1, None if v.top == "flush" else under)
        made = Made((*first.fronts, *second.fronts), (*first.shelves, counter, *second.shelves), (*first.cells, *second.cells), second.top, second.top_z,
                    (*first.spans, *second.spans), first.depths | second.depths)
    if v.base != "floor":
        front = foot[2] + s.bow + (s.front + OFF if v.fit == "overlay" and any(c.closed for c in made.cells) else 0.0)
        low_shelf = make_base(asm, v, s, seeded, (foot[0], foot[1], front, foot[3]), form.low_shelf)
        if low_shelf:
            made = replace(made, shelves=(*made.shelves, low_shelf))
    return made


def _lower_top(v: Variants, over: float) -> float:
    """How thick the top of a lower case is, which carries the upper one."""
    return max(over, 0.020) if v.top_of != "stone" else over


def _cubes(s: Sizes, low: float, high: float) -> str:
    """Rows of square cells, as many as come nearest to the height."""
    columns = round((s.width - s.board) / (s.pitch + s.board))
    rows = max(2, round((high - low - s.board) / (s.pitch + s.board)))
    return " / ".join([" | ".join(["open"] * columns)] * rows)


def _one(asm: Assembly, v: Variants, s: Sizes, form: Form, foot: Rect, z0: float, z1: float, over: float,
         text: str, prefix: str, on_floor: bool) -> Made:
    """One case over the rectangle `foot`, from z0 to z1, its top board `over` thick; with 0 it has none, and what lies on it closes it."""
    x0, x1, y0, y1 = foot
    roof = z1 - over
    grid = parse(text)
    closed = any(what not in ("open", "books") for _, columns in grid for _, cells in columns for _, what in cells)
    fit = v.fit if closed else "none"
    framed, overlay = fit == "framed", fit == "overlay"
    tf = s.front if closed else 0.0
    yc = y0 + s.bow + (tf + OFF if overlay else FACE if framed else 0.0)        # where the boards of the case begin
    t = _board_for(grid, x1 - x0, s.board)
    kick = z0 + s.base if on_floor else z0
    side = s.frame if framed else t
    lining = MOULD if fit == "inset" and v.top == "moulded" else 0.0       # what is let in clears the moulding before it
    area = (x0 + side, x1 - side, kick + t, roof - (0.8 * s.frame if framed else lining))
    between = max(0.75 * s.frame, t) if framed else t
    cells, members = solve(grid, area, side if framed else t, between, s.pitch, s.grade)
    inner_back = y1 - BACK_IN

    # the case
    for name, a in (("left", x0), ("right", x1 - t)):
        asm.house(board(f"{prefix}side {name}", "body", (a, yc, z0), (a + t, y1, roof), "x", grain="z"))
    bottom = f"{prefix}bottom"
    lo, hi = (x0 + t - HOUSED, yc, kick), (x1 - t + HOUSED, inner_back + HOUSED, kick + t)
    if s.bow:
        plan = bowed(lo[0], hi[0], y0 + tf + OFF, hi[1], s.bow, (x1 - x0) / 2)
        asm.house(shaped(bottom, "body", "z", lo[2], hi[2], plan))
    else:
        asm.house(board(bottom, "body", lo, hi, "z"))
    if on_floor:
        asm.house(board("kick", "body", (x0 + t - HOUSED, yc + 0.035, 0.0), (x1 - t + HOUSED, yc + 0.050, kick + HOUSED), "y"))
    if not over:
        top = foot, roof
    elif prefix == "" and form.recipe == "hutch":
        top = make_top(asm, replace(v, top="over" if v.top != "flush" else "flush"), s, foot, roof, over)
    else:
        top = make_top(asm, v, s, (x0, x1, y0, y1), roof, over, prefix)
    asm.house(board(f"{prefix}back", "body", (x0 + t - HOUSED, y1 - BACK_IN, kick + t - HOUSED), (x1 - t + HOUSED, y1 - BACK_IN + BACK, roof + HOUSED), "y",
                    0.0008, "z"))
    if lining:
        deep = inner_back + HOUSED if any(not c.closed for c in cells) else yc + STRIP
        asm.house(board("lining", "body", (x0 + t - HOUSED, yc, roof - lining), (x1 - t + HOUSED, deep, roof + HOUSED), "z"))
    if framed:
        _face_frame(asm, prefix, foot, 0.0 if on_floor else z0, kick, roof, area, members)
    _members(asm, prefix, fit, yc, inner_back, t, side - t, area, cells, members)

    # what fills the cells
    fronts, shelves, spans, depths = [], [], [], {}
    for cell in cells:
        begins = y0 + s.bow + _dark(cell, tf) + DARK if cell.closed else y0 if framed else yc
        depths[prefix + cell.name] = (begins, inner_back)
        if cell.what == "basin":            # a sink closes it
            continue
        if cell.closed:
            fronts += _close(asm, v, s, prefix, cell, cells, members, fit, area, (x0, x1, kick, roof), y0, tf)
        else:
            shelves.append(Shelf(prefix + cell.name, cell.x0, cell.x1, begins, inner_back, cell.z0, cell.height))
            wide = cell.width + (side - t if framed else 0.0)
            spans.append((prefix + cell.name, wide, t))
    return Made(tuple(fronts), tuple(shelves), tuple(replace(c, name=prefix + c.name) for c in cells),
                *top, tuple(spans), depths)


def look_of(v: Variants, what: str, rect: Rect) -> str:
    """How one front is made, by its variants and what it closes: a low drawer is plain beside framed doors."""
    if what == "glazed":
        return "glass"
    if what not in ("drawer", "blank"):
        return v.front
    if v.front in ("framed", "raised"):
        return "flat" if rect[3] - rect[2] < LOW and set(cells_in(v.layout.partition("//")[2] or v.layout)) & set(DOORS) else v.front
    return v.front if v.front in ("reeded", "slatted") else "flat"


def _dark(cell: Cell, tf: float) -> float:
    """How far behind the face of a cell's front the dark board begins: behind both tracks of what slides."""
    return 0.004 + 2 * tf + SLIDE if cell.what.startswith("slide") else tf


def _board_for(grid, width: float, board_: float) -> float:
    """How thick the boards are, for the widest shelf there is."""
    longest = 0.0
    for _, columns in grid:
        for share, cells in columns:
            if any(what in ("open", "books") for _, what in cells):
                longest = max(longest, width * share / sum(w for w, _ in columns))
    return max(board_, longest / SAG)


def _is_open(member: Member, cells: list[Cell]) -> bool:
    """Whether an open cell lies against a member."""
    near = 1e-6
    for c in cells:
        if c.closed:
            continue
        if member.upright and c.z0 < member.z1 - near and member.z0 < c.z1 - near and min(abs(c.x0 - member.x1), abs(c.x1 - member.x0)) < near:
            return True
        if not member.upright and c.x0 < member.x1 - near and member.x0 < c.x1 - near and min(abs(c.z0 - member.z1), abs(c.z1 - member.z0)) < near:
            return True
    return False


def _members(asm: Assembly, prefix: str, fit: str, yc: float, rear: float, t: float, behind: float, area: Rect, cells: list[Cell],
             members: list[Member]) -> None:
    """The boards between the cells: whole ones by an open cell, a strip between two closed ones whose edge is seen, and none
    behind fronts that lie over it. `behind` is how much wider the stile before a board is."""
    for k, m in enumerate(sorted(members, key=lambda m: m.upright)):
        opened = _is_open(m, cells)
        if not opened and fit != "inset":
            continue
        deep = rear + HOUSED if opened else yc + STRIP
        name = f"{prefix}{'divider' if m.upright else 'shelf'} {k}"
        if m.upright:
            a = (m.x0 + m.x1 - t) / 2
            asm.house(board(name, "body", (a, yc, m.z0 - HOUSED), (a + t, deep, m.z1 + HOUSED), "x", grain="z"))
            continue
        # level with the floor of the open cell over it, and as long as the boards behind the frame are apart
        floor = any(not c.closed and abs(c.z0 - m.z1) < 1e-6 and c.x0 < m.x1 - 1e-6 and m.x0 < c.x1 - 1e-6 for c in cells)
        top = m.z1 if floor else m.z0 + t
        left, right = (HOUSED + behind * (1.0 if abs(a - b) < 1e-6 else 0.5) for a, b in ((m.x0, area[0]), (m.x1, area[1])))
        asm.house(board(name, "body", (m.x0 - left, yc, top - t), (m.x1 + right, deep, top), "z"))


def _face_frame(asm: Assembly, prefix: str, foot: Rect, z0: float, kick: float, roof: float, area: Rect,
                members: list[Member]) -> None:
    """Stiles and rails before the case's edges, in one plane, that the doors and drawers are let into."""
    x0, x1, y0, _ = foot
    y = (y0, y0 + FACE)

    def rail(name: str, a: float, b: float, low: float, high: float) -> None:
        asm.house(board(f"{prefix}{name}", "body", (a - HOUSED, y[0], low), (b + HOUSED, y[1], high), "y"))

    def stile(name: str, a: float, b: float, low: float, high: float) -> None:
        asm.house(board(f"{prefix}{name}", "body", (a, y[0], low - HOUSED), (b, y[1], high + HOUSED), "y", grain="z"))
    stile("stile left", x0, area[0], z0 + HOUSED, roof - HOUSED)
    stile("stile right", area[1], x1, z0 + HOUSED, roof - HOUSED)
    rail("rail bottom", area[0], area[1], kick, area[2])
    rail("rail top", area[0], area[1], area[3], roof)
    for k, m in enumerate(sorted(members, key=lambda m: m.upright)):
        if m.upright:
            stile(f"stile {k}", m.x0, m.x1, m.z0, m.z1)
        else:
            rail(f"rail {k}", m.x0, m.x1, m.z0, m.z1)


def _close(asm: Assembly, v: Variants, s: Sizes, prefix: str, cell: Cell, cells: list[Cell], members: list[Member], fit: str,
           area: Rect, outer: Rect, y0: float, tf: float) -> list[Front]:
    """The dark board that ends a closed cell, and the fronts before it with their handles."""
    x0, x1, kick, roof = outer
    g, overlay = s.gap, fit == "overlay"
    rect, dark = [], []
    foot, head = kick + (g if prefix else 0.0), roof - (MOULD if v.top == "moulded" else 0.0)
    for value, sign, edge, end in ((cell.x0, -1, area[0], x0), (cell.x1, 1, area[1], x1), (cell.z0, -1, area[2], foot), (cell.z1, 1, area[3], head)):
        upright = len(rect) < 2
        if not overlay:                         # let into its opening
            rect.append(value - sign * g)
            dark.append(value + sign * HOUSED)
            continue
        if abs(value - edge) < 1e-6:            # over the end of the case, and under its top
            rect.append(end - sign * (g if not upright and sign > 0 else 0.0008))
            dark.append(value + sign * HOUSED)
            continue
        m = next(m for m in members if m.upright == upright and _against(m, cell, value))
        middle = (m.x0 + m.x1) / 2 if upright else (m.z0 + m.z1) / 2
        rect.append(middle - sign * g / 2)
        dark.append(value + sign * HOUSED if _is_open(m, cells) else middle)
    y = y0 + _dark(cell, tf)
    tag = f"{prefix}dark {cell.name}"
    slide = int(cell.what[-1]) if cell.what.startswith("slide") else 0
    half = (x1 - x0) / 2

    def at(x: float) -> float:
        """The face of the fronts there."""
        return y0 + s.bow * (x / half) ** 2
    if s.bow:
        a, b = dark[0], dark[1]
        steps = 12
        line = [a + (b - a) * k / steps for k in range(steps + 1)]
        plan = (*((x, at(x) + tf) for x in line), *((x, at(x) + tf + DARK) for x in line[::-1]))
        asm.house(shaped(tag, "inside", "z", dark[2], dark[3], plan, 0.0006))
    else:
        asm.house(board(tag, "inside", (dark[0], y, dark[2]), (dark[1], y + DARK, dark[3]), "y", 0.0006))
    drawer, blank = cell.what == "drawer", cell.what == "blank"
    pull = v.handle == "channel" and cell.what != "glazed"
    top = rect[3] - (CHANNEL - g if pull else 0.0)
    if slide:
        return _sliding(asm, v, s, prefix, cell, (rect[0], rect[1], rect[2], top), slide, y0 + 0.004, tf, y, tag)
    double = cell.what == "pair" or cell.what == "glazed" and rect[1] - rect[0] > 0.56
    middle = (rect[0] + rect[1]) / 2
    if double:
        leaves = [("left", rect[0], middle - g / 2), ("right", middle + g / 2, rect[1])]
    else:
        hinge = "none" if drawer or blank else "left" if middle - (x0 + x1) / 2 < 0.02 * (x1 - x0) else "right"
        leaves = [(hinge, rect[0], rect[1])]
    out = []
    for n, (hinge, a, b) in enumerate(leaves):
        name = f"front {prefix}{cell.name}" + (f" {n}" if double else "")
        r = (a, b, rect[2], top)
        look = look_of(v, cell.what, r)
        if s.bow:
            asm.add(bowed_front(name, a, b, r[2], r[3], at, tf, tag))
            parts = (asm.parts[-1],)
        else:
            notch = "" if v.handle != "cutout" or look != "flat" or blank else "head" if drawer else "right" if hinge == "left" else "left"
            parts = make_front(asm, name, look, drawer or blank, r, y0, y0 + tf, tag, notch, slats=v.slats, panes=v.panes)
        face = at((a + b) / 2)
        front = Front(name, prefix + cell.name, drawer, r, face, face + tf, parts, look, hinge, bowed=s.bow > 0)
        handle = "none" if v.handle == "cutout" and look == "glass" else v.handle        # no hole goes through a frame
        out.append(front if blank else replace(front, pulls=make_handles(asm, handle, s.handle, s.knob, front)))
    return out


def _sliding(asm: Assembly, v: Variants, s: Sizes, prefix: str, cell: Cell, rect: Rect, count: int, y0: float, tf: float, y: float,
             dark: str) -> list[Front]:
    """Doors before each other in two tracks, each over the edge of the next."""
    x0, x1, z0, z1 = rect
    lap = 0.030
    wide = (x1 - x0 + (count - 1) * lap) / count
    guide = f"{prefix}track {cell.name}"
    asm.house(board(guide, "inside", (cell.x0 - HOUSED, y0 + 0.003, cell.z0 - HOUSED), (cell.x1 + HOUSED, y + HOUSED, z0), "z", 0.0006))
    out = []
    for n in range(count):
        a = x0 + n * (wide - lap)
        ahead = n % 2 == 0
        front_y = y0 if ahead else y0 + tf + SLIDE
        name = f"front {prefix}{cell.name} {n}"
        r = (a, a + wide, z0, z1)
        look = look_of(v, cell.what, r)
        parts = make_front(asm, name, look, False, r, front_y, front_y + tf, guide if ahead else dark, slats=v.slats, panes=v.panes)
        front = Front(name, prefix + cell.name, False, r, front_y, front_y + tf, parts, look, "none", True, n == 0, n == count - 1)
        out.append(replace(front, pulls=make_handles(asm, v.handle, s.handle, s.knob, front, lap)))
    return out


def _against(m: Member, cell: Cell, value: float) -> bool:
    """Whether a member lies against a side of a cell, the one at `value`."""
    if m.upright:
        return min(abs(m.x0 - value), abs(m.x1 - value)) < 1e-6 and m.z0 < cell.z1 - 1e-6 and cell.z0 < m.z1 - 1e-6
    return min(abs(m.z0 - value), abs(m.z1 - value)) < 1e-6 and m.x0 < cell.x1 - 1e-6 and cell.x0 < m.x1 - 1e-6
