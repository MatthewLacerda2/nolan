"""A kitchen along a wall: cases on a kick under one worktop, with a sink and gaps, and what hangs over them. Pure Python.

`runs.py` says what stands where; every case is `case._one`. The parts on the floor and those on the wall are the same whichever of them is made.
"""
import math
from collections.abc import Sequence
from dataclasses import dataclass, replace

from core.furniture.boards import EDGE, Assembly, Shelf, board, chamfered, corners, shaped
from core.furniture.fronts import Front
from core.furniture.lines import bent, rounded
from core.furniture.parts import FIRST, Bar, Shape, Slab, Tub, inset, rests, sunk
from core.mesh import Vec2, Vec3
from core.streams import Streams

from ..kinds import Form
from ..layout import Cell, Rect
from ..runs import CASE_TOP, COVERED, FRIDGE_HIGH, HOOD_FROM, HOOD_UNIT, WALL_FROM, WIDEST, Run, Slot
from ..structure import SAG, Sizes, Variants
from ..tops import make_top
from .case import Gap, Made, RunMade, Sink, _one

JOIN = 0.0015           # to either side of a case that stands against another, m
TOE = 0.076             # how far the kick is set back from the fronts
WALL_DEEP = (0.31, 0.335)       # with its doors
SHELF_DEEP, SHELF_THICK = (0.24, 0.30), (0.030, 0.042)
APRON = 0.225           # how high the front of an apron sink is, below the worktop
BOWL_FRONT, BOWL_REAR = 0.085, 0.125        # from the fronts to a bowl, and from it to the wall
SPLASH = 0.10           # a low upstand
LIP = 0.013
CORNICE = 0.09          # what two cornices take between them
UP = (0.0, 0.0, 1.0)
Column = str            # the cells of a unit, as layout.py reads them


@dataclass
class _Made:
    """What the cases give, as they are made."""

    fronts: list[Front]
    shelves: list[Shelf]
    cells: list[Cell]
    spans: list[tuple[str, float, float]]
    depths: dict[str, tuple[float, float]]
    under: list[tuple[Rect, float]]         # what hangs: over which rectangle, and from what height

    def take(self, made: Made) -> Made:
        self.fronts += made.fronts
        self.shelves += made.shelves
        self.cells += made.cells
        self.spans += made.spans
        self.depths |= made.depths
        return made


def run(asm: Assembly, v: Variants, s: Sizes, seeded: Streams, form: Form) -> Made:
    r, made = v.run, _Made([], [], [], [], {}, [])
    seen = replace(v, edge="square")
    roof = r.head - sum(s.crown) - s.board
    gaps: list[Gap] = []
    sink, tops, worktops, hung = None, [], [], frozenset()
    if v.form != "wall":
        worktops, sink = _floor(asm, seen, v.edge, s, seeded, form, made, roof, tops)
    if v.form != "base":
        before = len(asm.parts)
        _wall(asm, seen, s, seeded, form, made, roof, tops)
        if v.upper_of != "same":
            _recolour(asm, before, made)
        hung = frozenset(p.name for p in asm.parts[before:])
    gaps = _gaps(r, s, v.form, roof)
    worktops = [replace(h, clear=_over(h, made.under)) for h in worktops]
    carry = [*worktops, *made.shelves, *tops]
    highest = max(h.z for h in carry)
    top = max((h for h in carry if h.z > highest - 1e-6), key=lambda h: h.x1 - h.x0)
    return Made(tuple(made.fronts), tuple(h for h in carry if h is not top), tuple(made.cells), (top.x0, top.x1, top.y0, top.y1), top.z, tuple(made.spans), made.depths,
                run=RunMade(tuple(gaps), sink, hung))


def _over(h: Shelf, under: Sequence[tuple[Rect, float]]) -> float | None:
    """How much is free over a surface, up to the lowest that hangs over any of it."""
    return min((z - h.z for (x0, x1, y0, y1), z in under if x0 < h.x1 - 1e-6 and h.x0 < x1 - 1e-6 and y0 < h.y1 and h.y0 < y1), default=None)


def _recolour(asm: Assembly, first: int, made: _Made) -> None:
    """The wall units in a colour of their own."""
    asm.parts[first:] = [replace(p, role="upper") if p.role in ("body", "front") else p for p in asm.parts[first:]]
    now = {p.name: p for p in asm.parts[first:]}
    made.fronts[:] = [replace(f, parts=tuple(now.get(p.name, p) for p in f.parts)) for f in made.fronts]


def _touches(row: Sequence[Slot], k: int, what: Sequence[str]) -> bool:
    return 0 <= k < len(row) and row[k].what in what


# ---------- on the floor ------------------------------------------------------

def _floor(asm: Assembly, v: Variants, edge: str, s: Sizes, seeded: Streams, form: Form, made: _Made, roof: float, tops: list[Shelf]) -> tuple[list[Shelf], Sink | None]:
    """The base units and a tall one, the panels beside a fridge, and the worktop with its sink. Gives the surfaces of the worktop."""
    row, deep = v.run.floor, s.depth
    units = [t for t in row if t.what not in ("panel", "waterfall", "tall", "fridge", "cooker", *COVERED)]
    high = seeded("top row").draw((0.130, 0.175))
    whole = " | ".join(_column(t, v, s, high) for t in units)            # what the look of low drawers goes by
    n, k = 0, 0
    while k < len(row):
        stretch = []
        while k < len(row) and row[k] in units:
            stretch.append(row[k])
            k += 1
        if stretch:
            n += 1
            x0, x1 = stretch[0].x0, stretch[-1].x1
            foot = (x0 + (JOIN if _touches(row, k - len(stretch) - 1, ("tall",)) else 0.0), x1 - (JOIN if _touches(row, k, ("tall",)) else 0.0), -deep, 0.0)
            text = " | ".join(f"{t.width:.6f}* {_column(t, v, s, high)}" for t in stretch)
            _case(asm, replace(v, layout=whole), s, form, made, foot, s.base, CASE_TOP, text, f"base {n} ")
            _kick(asm, s, foot, f"base {n} ")
        else:
            k += 1
    for t in row:
        if t.what == "panel":
            tall = roof if t.place.startswith("fridge") else CASE_TOP
            asm.house(board(f"panel {t.place}", "front", (t.x0, -deep, 0.0), (t.x1, 0.0, tall), "x", grain="z"))
        elif t.what == "tall":
            _tall(asm, v, s, seeded, form, made, t, roof, tops)
    return _worktop(asm, v, edge, s, seeded, made)


def _case(asm: Assembly, v: Variants, s: Sizes, form: Form, made: _Made, foot: Rect, z0: float, z1: float, text: Column, prefix: str) -> Made:
    """One without a top, wherever along the wall."""
    return made.take(_one(asm, v, replace(s, width=foot[1] - foot[0]), form, foot, z0, z1, 0.0, text, prefix, False))


def _column(t: Slot, v: Variants, s: Sizes, high: float) -> Column:
    """The cells of a base unit, their heights in metres so that the first row of all units is level: `high`."""
    between = max(0.75 * s.frame, s.board) if v.fit == "framed" else s.board
    clear = CASE_TOP - s.base - s.board - (0.8 * s.frame if v.fit == "framed" else 0.0)
    doors = "pair" if t.width > 0.54 else "door"
    if t.what == "sink":
        first = APRON - s.board if v.run.sink == "apron" else high
        return f"{first:.6f} {'basin' if v.run.sink == 'apron' else 'blank'}, {clear - between - first:.6f} {doors}"
    if t.what == "doors":
        return f"{high:.6f} drawer, {clear - between - high:.6f} {doors}"
    if t.what in ("drawers 3", "drawers 4"):
        more = int(t.what[-1]) - 1
        return ", ".join([f"{high:.6f} drawer", *[f"{(clear - more * between - high) / more:.6f} drawer"] * more])
    return {"door full": doors, "drawers 2": "drawer, drawer", "shelves": "open, open"}[t.what]


def _kick(asm: Assembly, s: Sizes, foot: Rect, prefix: str) -> None:
    x0, x1, y0, _ = foot
    y, t, rear = y0 + TOE, 0.016, -0.03
    asm.house(board(f"{prefix}kick front", "frame", (x0, y, 0.0), (x1, y + t, s.base), "y"))
    for name, a in (("left", x0), ("right", x1 - t)):
        asm.house(board(f"{prefix}kick {name}", "frame", (a, y + t - 0.001, 0.0), (a + t, rear, s.base), "x", grain="y"))
    asm.house(board(f"{prefix}kick rear", "frame", (x0 + t - 0.001, rear - t, 0.0), (x1 - t + 0.001, rear, s.base), "y"))


def _tall(asm: Assembly, v: Variants, s: Sizes, seeded: Streams, form: Form, made: _Made, t: Slot, roof: float, tops: list[Shelf]) -> None:
    doors = "pair" if t.width > 0.54 else "door"
    text = seeded("tall unit").pick({f"0.9: {doors} / 1.25: {doors}": 3, f"1.1: {doors} / 0.35: drawer / 0.35: drawer / 0.35: drawer": 1.5,
                                     f"0.62: {doors} / 0.45: open / 0.95: {doors}": 1.5, f"0.7: {doors} / 0.45: open / 0.32: drawer / 0.32: drawer / 0.32: drawer": 1})
    foot = (t.x0, t.x1, -s.depth, 0.0)
    _case(asm, replace(v, layout=text), s, form, made, foot, s.base, roof, text, "tall ")
    _kick(asm, s, foot, "tall ")
    _lid(asm, v, s, made, "tall ", foot, roof, (1.0, 0.0) if v.run.tall == "left" else (0.0, 1.0), tops)


def _lid(asm: Assembly, v: Variants, s: Sizes, made: _Made, prefix: str, foot: Rect, roof: float, ends: Vec2, tops: list[Shelf]) -> None:
    """What closes cases of one depth that stand or hang side by side, with a cornice or without."""
    before = len(asm.parts)
    rect, z = make_top(asm, v, s, foot, roof, s.board, prefix, prefix, ends)
    asm.parts[before:] = [replace(p, role="body") for p in asm.parts[before:]]
    tops.append(Shelf(f"{prefix}top", *rect, z, None))
    made.under.append((rect, roof + s.board))


# ---------- the worktop and what is on it -------------------------------------

def _worktop(asm: Assembly, v: Variants, edge: str, s: Sizes, seeded: Streams, made: _Made) -> tuple[list[Shelf], Sink | None]:
    row, tall, z = v.run.floor, s.top, CASE_TOP
    size = seeded("worktop")
    out, past = size.draw((0.022, 0.036)), size.draw((0.0, 0.020))
    front = -s.depth - out
    surfaces, sink, stretch = [], None, []

    def end(after: Slot | None) -> None:
        nonlocal sink
        if not stretch:
            return
        first, last = stretch[0], stretch[-1]
        before = next((a for a, b in zip(row, row[1:]) if b is first), None)
        ends = []
        for t, beside, way in ((first, before, -1), (last, after, 1)):
            x = t.x0 if way < 0 else t.x1
            if t.what == "waterfall":               # as thick as the worktop, from its inner side
                inner = t.x1 if way < 0 else t.x0
                x = inner + way * tall
                asm.house(board(f"waterfall {t.place}", "top", (min(inner, x), front, 0.0), (max(inner, x), 0.0, z), "x", grain="z"))
            elif beside is None:
                x += way * past
            ends.append(x)
        wet = next((t for t in stretch if t.what == "sink"), None)
        bowl = _bowl(asm, v, s, made, wet) if wet else None
        name = f"worktop {first.place}"
        surfaces.extend(_board(asm, v, edge, name, ends, front, z, tall, bowl))
        if bowl:
            sink = _sink(asm, v, s, seeded, name, bowl, z + tall)
        if v.run.upstand != "none":
            head = z + tall + SPLASH if v.run.upstand == "low" else WALL_FROM
            asm.house(board(f"upstand {first.place}", "top", (ends[0], -0.018, z + tall), (ends[1], 0.0, head), "y", 0.002, rim=2))
        stretch.clear()
    for t in row:
        if t.what in ("tall", "fridge", "cooker") or t.place.startswith("fridge"):
            end(t)
        else:
            stretch.append(t)
    end(None)
    rear = -0.018 if v.run.upstand != "none" else 0.0
    return [replace(h, y1=min(h.y1, rear)) for h in surfaces], sink


def _bowl(asm: Assembly, v: Variants, s: Sizes, made: _Made, t: Slot) -> Rect:
    """The outside of a sink in its unit: x from, x to, y from, y to."""
    cell = next(c for c in made.cells if c.what in ("blank", "basin") and c.x0 < (t.x0 + t.x1) / 2 < c.x1)
    if v.run.sink == "apron":
        return cell.x0 + 0.002, cell.x1 - 0.002, -s.depth - 0.012, -BOWL_REAR
    half = min((cell.x1 - cell.x0) / 2 - 0.022, 0.40 if v.run.bowls == 2 else 0.36)
    middle = (cell.x0 + cell.x1) / 2
    return middle - half, middle + half, -s.depth + BOWL_FRONT, -BOWL_REAR


def _board(asm: Assembly, v: Variants, edge: str, name: str, ends: Sequence[float], front: float, z: float, tall: float, bowl: Rect | None) -> list[Shelf]:
    """The worktop between two places, cut out for a sink. Gives where things can stand on it: beside the bowl, and before it."""
    x0, x1 = ends
    e = {"square": EDGE, "eased": min(0.006, 0.3 * tall), "bullnose": min(0.013, 0.46 * tall)}[edge if v.top_of in ("stone", "wood") else "square"]
    line: list[Vec2] = [(x0, front), (x1, front), (x1, 0.0), (x0, 0.0)]
    hole: tuple[Vec2, ...] = ()
    top = z + tall
    if bowl:
        a, b, c, d = bowl
        if v.run.sink == "apron":
            e = min(e, 0.2 * min(a - x0, x1 - b))           # a strip beside the sink may be narrow
            line = [(x0, front), (a - 0.001, front), (a - 0.001, d + 0.001), (b + 0.001, d + 0.001), (b + 0.001, front), (x1, front), (x1, 0.0), (x0, 0.0)]
        else:                               # flush with the inside of one that is under it, and just clear of one that is let in from above
            hole = tuple(inset(_plan(v, bowl), 0.003 if v.run.sink == "undermount" else -0.0015))
    slab = shaped(name, "top", "z", z, top, chamfered(line, EDGE if e < 0.003 else e), e, rim=1 if e < 0.003 else 3)
    if hole:
        slab = replace(slab, hole=tuple((u - slab.origin[0], w - slab.origin[1]) for u, w in hole))
    asm.house(slab, [p for p in asm.parts if isinstance(p, Slab) and abs(corners(p)[1][2] - z) < 0.002])       # what it lies on
    if not bowl:
        return [Shelf(name, x0, x1, front, 0.0, top, None)]
    more = LIP if v.run.sink == "drop_in" else 0.0
    out = [Shelf(f"{name} left of the sink", x0, a - more, front, 0.0, top, None), Shelf(f"{name} right of the sink", b + more, x1, front, 0.0, top, None)]
    if v.run.sink != "apron":
        out.append(Shelf(f"{name} before the sink", a - more, b + more, front, c - more, top, None))
    return [h for h in out if h.x1 - h.x0 > 0.03]


def _plan(v: Variants, bowl: Rect) -> tuple[Vec2, ...]:
    """The plan of a sink from outside, its corners rounded."""
    a, b, c, d = bowl
    return rounded(((a, c), (b, c), (b, d), (a, d)), (0.045 if v.run.sink == "apron" else 0.055,) * 4, 0.5)


def _sink(asm: Assembly, v: Variants, s: Sizes, seeded: Streams, on: str, bowl: Rect, top: float) -> Sink:
    a, b, c, d = bowl
    apron, let_in = v.run.sink == "apron", v.run.sink == "drop_in"
    size = seeded("sink size")
    deep, tap = size.draw((0.19, 0.23)), size.draw((0.0, 1.0))
    wall = 0.018 if apron else 0.003
    line, x, y = _plan(v, bowl), (a + b) / 2, (c + d) / 2
    rim = top - 0.003 if apron else top + 0.0025 if let_in else CASE_TOP
    foot = CASE_TOP - APRON + s.board if apron else rim - deep
    asm.house(Tub("sink", "sink", (x, y, foot), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), tuple((p - x, q - y) for p, q in line), rim - foot, (), 0.008 if apron else 0.001,
                  grid=0.03, wall=wall, fillet=0.022, lip=LIP if let_in else 0.0), [p for p in asm.parts if isinstance(p, Slab) and p.role == "body"] if apron else None)
    floor = foot + wall
    parts = [(a + wall, b - wall)]
    if v.run.bowls == 2:                    # a wall between two bowls, lower than the rim
        t = max(0.016, wall)
        asm.house(board("sink divider", "sink", (x - t / 2, c + wall - 0.001, floor - 0.001), (x + t / 2, d - wall + 0.001, rim - 0.022), "x", 0.005, "y", rim=2),
                  [asm.parts[-1]])
        parts = [(a + wall, x - t / 2), (x + t / 2, b - wall)]
    bowls = []
    for n, (left, right) in enumerate(parts):
        at = ((left + right) / 2, y + 0.04, floor)
        asm.add(Bar(f"drain {n}", "tap", (at, (*at[:2], floor + 0.0025), (*at[:2], floor + 0.004)), 0.088, 0.088, (0.0, 1.0, 0.0), (rests("sink"),), True, (1.0, 1.0, 0.92),
                    sides=20, solid=True))
        keep = 0.034                    # off the round corners
        bowls.append(Shelf(f"bowl {n + 1}", left + keep, right - keep, c + wall + keep, d - wall - keep, floor, None))
    stem, outlet = _tap(asm, v.run.tap, on, x, d + 0.056, top, tap)
    return Sink(tuple(bowls), rim, stem, outlet)


def _tap(asm: Assembly, form: str, on: str, x: float, y: float, z: float, share: float) -> tuple[Vec3, Vec3]:
    """A tap on the worktop, its spout over the bowl. Gives where it stands and where the water comes out."""
    def stud(name: str, at: Vec3, wide: float, tall: float, to: Shape | str) -> None:
        asm.add(Bar(name, "tap", (at, (at[0], at[1], at[2] + 0.8 * tall), (at[0], at[1], at[2] + tall)), wide, wide, (0.0, 1.0, 0.0), (rests(to),), True, (1.0, 1.0, 0.86), sides=16,
                    solid=True))
    reach, t = 0.185 + 0.03 * share, 0.022
    drop = z + 0.225 + 0.02 * share                 # where the water comes out
    foot = z
    joins = [rests(on), rests("tap foot", 0.03)]
    stud("tap foot", (x, y, z), 0.050, 0.012, on)
    if form == "bridge":                            # two valves, and the spout on the bar between them
        foot, t = z + 0.060, 0.020
        for name, k in (("left", -1), ("right", 1)):
            stud(f"tap foot {name}", (x + k * 0.10, y, z), 0.044, 0.010, on)
            asm.add(Bar(f"tap valve {name}", "tap", tuple((x + k * 0.10, y, z + h) for h in (0.0, 0.080, 0.086)), 0.024, 0.024, (0.0, 1.0, 0.0),
                        (rests(on), rests(f"tap foot {name}", 0.03)), True, (0.9, 1.0, 0.7), sides=12, solid=True))
            asm.add(Bar(f"tap lever {name}", "tap", ((x + k * 0.075, y, z + 0.089), (x + k * 0.155, y, z + 0.093)), 0.011, 0.009, UP, (rests(f"tap valve {name}", 0.02),), True,
                        eased=(FIRST, "last"), sides=8, solid=True))
        asm.add(Bar("tap bridge", "tap", ((x - 0.10, y, z + 0.055), (x + 0.10, y, z + 0.055)), 0.017, 0.017, UP,
                    (sunk("tap valve left", FIRST), sunk("tap valve right", "last")), True, sides=12, solid=True))
        joins = [rests("tap bridge", 0.02)]
        foot = z + 0.055
        asm.parts[:] = [p for p in asm.parts if p.name != "tap foot"]
    high = drop + (0.10 if form == "square" else 0.135 + 0.02 * share)
    turns = ((x, y, foot), (x, y, high), (x, y - reach, high), (x, y - reach, drop))
    line = bent(turns, 0.030 if form == "square" else 0.5 * reach - 0.001, 8)
    asm.add(Bar("tap", "tap", line, t, t, (1.0, 0.0, 0.0), tuple(joins), form != "square", sides=14, edge=0.003, solid=True, eased=("last",)))
    if form != "bridge":                            # one lever at its side
        level = z + 0.075
        asm.add(Bar("tap valve", "tap", ((x + 0.002, y, level), (x + 0.036, y, level), (x + 0.040, y, level)), 0.024, 0.024, UP, (rests("tap", 0.02),), True, (1.0, 1.0, 0.8), sides=12,
                    solid=True))
        asm.add(Bar("tap lever", "tap", ((x + 0.030, y, level + 0.004), (x + 0.040, y - 0.012, level + 0.085)), 0.010, 0.007, (1.0, 0.0, 0.0), (rests("tap valve", 0.02),), True,
                    eased=("last",), sides=8, solid=True))
    return (x, y, z), (x, y - reach, drop)


# ---------- on the wall -------------------------------------------------------

def _wall(asm: Assembly, v: Variants, s: Sizes, seeded: Streams, form: Form, made: _Made, roof: float, tops: list[Shelf]) -> None:
    size = seeded("wall units")
    deep, shelf_deep, thick = size.draw(WALL_DEEP), size.draw(SHELF_DEEP), size.draw(SHELF_THICK)
    row, floor = v.run.wall, v.run.floor
    texts = {"doors": lambda w: "pair" if w > 0.54 else "door", "glazed": lambda w: "glazed", "open": lambda w: "books"}
    whole = " | ".join(texts.get(t.what, texts["doors"])(t.width) for t in row)
    plain, groups = replace(v, layout=whole), []
    k = 0
    while k < len(row):
        t = row[k]
        if t.what == "shelves":
            _shelves(asm, seeded, made, t, shelf_deep, thick, tops)
        elif t.what == "bridge":
            foot = (t.x0 + 0.019 + JOIN, t.x1 - 0.019 - JOIN, -s.depth, 0.0)
            _case(asm, plain, s, form, made, foot, FRIDGE_HIGH, roof, "pair", "fridge ")
            made.under.append((foot, FRIDGE_HIGH))
            alone = [not (_meets(floor, x, way) or any(u.what != "window" and abs((u.x1 if way < 0 else u.x0) - x) < 1e-6 for u in row)) for x, way in ((t.x0, -1), (t.x1, 1))]
            _lid(asm, v, s, made, "fridge ", (t.x0, t.x1, -s.depth, 0.0), roof, tuple(map(float, alone)), tops)
        elif t.what in ("hood", *texts):
            stretch = [t]
            while t.what != "hood" and k + 1 < len(row) and row[k + 1].what in texts and abs(row[k + 1].x0 - row[k].x1) < 1e-6:
                k += 1
                stretch.append(row[k])
            low = HOOD_UNIT if t.what == "hood" else WALL_FROM
            x0, x1 = stretch[0].x0, stretch[-1].x1
            foot = (x0 + JOIN, x1 - JOIN, -deep, 0.0)
            text = "pair" if t.what == "hood" else " | ".join(f"{u.width:.6f}* {texts[u.what](u.width)}" for u in stretch)
            _case(asm, plain, s, form, made, foot, low, roof, text, f"wall {t.place} ")
            made.under.append((foot, low))
            if groups and abs(groups[-1][1] - x0) < 1e-6:
                groups[-1][1] = x1
            else:
                groups.append([x0, x1, t.place])
        k += 1
    for x0, x1, place in groups:            # one lid over all that hang side by side
        ends = tuple(0.0 if _stands(floor, row, x, way) else 1.0 for x, way in ((x0, -1), (x1, 1)))
        _lid(asm, v, s, made, f"wall {place} ", (x0, x1, -deep, 0.0), roof, ends, tops)


def _meets(floor: Sequence[Slot], x: float, way: int) -> bool:
    """Whether a tall unit stands against a place, or so near it that there is no room for a cornice."""
    return any(t.what == "tall" and abs((t.x1 if way < 0 else t.x0) - x) < CORNICE for t in floor)


def _stands(floor: Sequence[Slot], row: Sequence[Slot], x: float, way: int) -> bool:
    """Whether something as high is beside wall units, or the hood of a cooker, which needs its width."""
    return _meets(floor, x, way) or any(t.what in ("bridge", "hood open") and abs((t.x1 if way < 0 else t.x0) - x) < 1e-6 for t in row)


def _shelves(asm: Assembly, seeded: Streams, made: _Made, t: Slot, deep: float, thick: float, tops: list[Shelf]) -> None:
    """Boards on the wall with nothing under them to be seen."""
    size = seeded("wall shelves", t.place)
    count, inset_ = 2 + (size.share() < 0.4), size.draw((0.0, 0.05))
    pitch = size.draw((0.33, 0.40) if count == 2 else (0.29, 0.33))
    x0, x1 = t.x0 + inset_, t.x1 - inset_
    parts = max(1, math.ceil((x1 - x0) / min(SAG * thick, 1.6 * WIDEST)))
    for n in range(count):
        z = WALL_FROM + 0.02 + n * pitch
        for k in range(parts):
            a, b = (x0 + (x1 - x0) * i / parts for i in (k, k + 1))
            name = f"wall {t.place} shelf {n}.{k}"
            asm.house(board(name, "body", (a, -deep, z), (b, 0.0, z + thick), "z", 0.003, rim=2))
            made.spans.append((name, b - a, thick))
            clear = None if n == count - 1 else pitch - thick
            (tops if clear is None else made.shelves).append(Shelf(name, a, b, -deep, 0.0, z + thick, clear))
    made.under.append(((x0, x1, -deep, 0.0), WALL_FROM + 0.02))


# ---------- what is left free -------------------------------------------------

def _gaps(r: Run, s: Sizes, part: str, roof: float) -> list[Gap]:
    """The clear room of each gap that the part made has: on the floor, and for a hood."""
    out, y = [], (-s.depth, 0.0)
    if part != "wall":
        for t in r.floor:
            if t.what in (*COVERED, "cooker", "fridge"):
                over = CASE_TOP if t.what in COVERED else FRIDGE_HIGH if t.what == "fridge" and part == "both" else HOOD_UNIT if r.hood == "unit" and part == "both" and t.what == "cooker" else None
                out.append(Gap(t.what.split()[0], (t.x0, t.x1), y, (0.0, over)))
    if part != "base":
        out += [Gap("hood", (t.x0, t.x1), (-0.30, 0.0), (HOOD_FROM, HOOD_UNIT if t.what == "hood" else None)) for t in r.wall if t.what.startswith("hood")]
        if part == "wall":
            out += [Gap("fridge", (t.x0, t.x1), y, (0.0, FRIDGE_HIGH)) for t in r.floor if t.what == "fridge"]
    return out
