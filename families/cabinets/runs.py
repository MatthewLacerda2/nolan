"""How a kitchen is divided: the units along a wall, the gaps between them, and what is over them. Pure Python; `recipes/run.py`
makes the parts. The sizes are those of the United States (REFERENCES.md).

A run is a row of `Slot`s from left to right, on the floor and on the wall. Gaps and panels have sizes of their own; the units share what is left.
What a seed picks does not depend on which part of the kitchen is made, so that the base units of a seed stand right under its wall units.
"""
from collections.abc import Sequence
from dataclasses import dataclass, replace

from core.streams import Streams

Range = tuple[float, float]

LENGTH: Range = (0.60, 4.80)
DRAWN: Range = (1.50, 4.50)                 # m, where none is asked for
GAPS: dict[str, float] = {"cooker": 0.768, "dishwasher": 0.616, "fridge": 0.930}       # 30, 24 and 36 inches, and room round them, m
TALL = ("none", "left", "right")
WORKTOP: dict[str, Range] = {"wood": (0.032, 0.040), "stone": (0.020, 0.040), "laminate": (0.030, 0.038), "steel": (0.032, 0.040)}

KICK: Range = (0.095, 0.112)                # how high the base units stand
CASE_TOP = 0.876                            # and how high they go: the worktop comes on them
WALL_FROM = 1.372                           # the underside of the wall units: 18 inches over the worktop
HEADS: dict[float, float] = {2.134: 3, 2.286: 3, 2.438: 1}      # how high they go, with units of 30, 36 or 42 inches, and how common each is
HOOD_FROM = 1.524                           # what is over a cooker is as high as this
HOOD_UNIT = 1.753                           # and a unit there, which leaves room for a hood under it
FRIDGE_HIGH = 1.785                         # a fridge of 69 or 70 inches
PANEL = 0.019
LEAST, WIDEST = 0.32, 0.92                  # a unit, m
SINK_LEAST, SINK_UNIT = 0.60, (0.76, 0.92)          # units of 24 inches, and of 30 to 36
TALL_UNIT: Range = (0.457, 0.762)
SHELF_FREE = 0.70                           # no open unit is wider
HAIR = 1e-6                                 # what a length may lack of what goes into it, m: a sum of sizes is not exact
ENDS = 0.045                                # what panels at the ends may take of the length, m


@dataclass(frozen=True)
class Slot:
    what: str                               # of a base: doors, drawers.., sink, panel, waterfall, tall; a gap; on the wall as `Run` says
    x0: float
    x1: float
    place: str                              # where it stands, by which its streams are named

    @property
    def width(self) -> float:
        return self.x1 - self.x0


@dataclass(frozen=True)
class Run:
    """What tells two kitchens apart before their looks. All m."""

    length: float
    head: float                             # the top of the wall units and of a tall one
    tall: str                               # none | left | right
    gaps: tuple[str, ...]
    cooker: str                             # none | range (it parts the worktop) | under (the worktop runs over it)
    sink: str                               # none | undermount | drop_in | apron
    bowls: int
    tap: str                                # none | arc | square | bridge
    ends: str                               # what closes the worktop's free ends: plain | panel | waterfall
    upstand: str                            # none | low | full
    uppers: str                             # cupboards | mixed | shelves
    over_sink: str                          # units | window
    hood: str                               # none | unit (one over it) | open
    floor: tuple[Slot, ...]
    wall: tuple[Slot, ...]                  # doors | glazed | open | shelves | hood | bridge (over a fridge) | window

    @property
    def cells(self) -> set[str]:
        return {s.what for s in self.wall}

    def text(self, part: str) -> str:
        """Its layout, from left to right: what stands on the floor // what is on the wall."""
        low, high = (" | ".join(s.what for s in row if s.what != "panel") for row in (self.floor, self.wall))
        return {"base": low, "wall": high}.get(part, f"{low} // {high}")


CHOSEN = ("tall", "gaps", "cooker", "sink", "bowls", "tap", "ends", "upstand", "uppers", "over_sink", "hood")       # what the sidecar tells as variants


def least(gaps: Sequence[str], tall: bool, sink: bool = False, roomy: bool = False) -> float:
    """The shortest run with these; `roomy`, with something to put a pan on beside the cooker."""
    out = ENDS + sum(GAPS[g] for g in gaps) + (2 * PANEL if "fridge" in gaps else 0.0) + (TALL_UNIT[0] if tall else 0.0)
    out += SINK_LEAST if sink else LEAST
    if roomy and "cooker" in gaps:
        out += LEAST * (sink + (tall or "fridge" in gaps))
    return out


def goes_in(length: float, gaps: Sequence[str], tall: bool, sink: bool = False, roomy: bool = False) -> bool:
    """Whether a run this long has room for them: the one comparison with `least`."""
    return least(gaps, tall, sink, roomy) <= length + HAIR


def plan_run(seeded: Streams, length: float | None, gaps: tuple[str, ...] | None, tall: str | None, fit: str, top_of: str, doors: bool) -> Run:
    """`doors`: its front is one that only doors have, so that its base units are not all drawers."""
    drawn = seeded("length").draw(DRAWN)
    need = least(gaps or (), tall not in (None, "none"))
    length = max(drawn, need) if length is None else length
    has, side = list(gaps or ()), tall or "none"

    def fits(more: Sequence[str], up: str, wet: bool) -> bool:
        return goes_in(length, [*has, *more], up != "none", wet, True)
    wet = seeded("sink there").chance(0.92) and goes_in(length, has, side != "none", True)
    for name, odds in (("cooker", 0.85), ("dishwasher", 0.6), ("fridge", 0.5)):
        if seeded("gap", name).chance(odds) and gaps is None and fits([name], side, wet) and (name != "dishwasher" or wet):
            has.append(name)
    up = seeded("tall").pick({"none": 3, "left": 1, "right": 1})
    if tall is None and fits((), up, wet):
        side = up
    ends = seeded("ends").pick({"plain": 3, "panel": 2, "waterfall": 1.5})
    if ends == "waterfall" and top_of not in ("stone", "wood"):         # as wide, so that the wall units hang where they do over any worktop
        ends = "panel"
    cooker = seeded("cooker").pick({"range": 3, "under": 1}) if "cooker" in has else "none"
    floor = _floor(seeded, length, has, side, wet, cooker, ends)
    if doors and not any(s.what in ("sink", "tall") or s.what.startswith("door") for s in floor):
        first = next((s for s in floor if s.what.startswith("drawers")), None)
        floor = tuple(replace(s, what="doors") if s is first else s for s in floor)
    apron = fit == "inset" and any(_bears((s.what, s.width, s.place)) and s.what not in ("sink", *BEARS[:2]) for s in floor)        # or nothing would be left of the worktop
    kinds = {"undermount": 3, "apron": 3 if apron else 0.0} if top_of in ("stone", "steel") else {"drop_in": 3, "apron": 3 if apron and top_of == "wood" else 0.0}
    sink = seeded("sink").pick(kinds) if wet else "none"
    unit = next((s.width for s in floor if s.what == "sink"), 0.0)
    bowls = seeded("bowls").pick((1, 2)) if unit > 0.80 else int(wet)
    tap = seeded("tap").pick({"arc": 3, "square": 1, "bridge": 1}) if wet else "none"
    uppers = seeded("uppers").pick({"cupboards": 3, "mixed": 4, "shelves": 1.5})
    window = seeded("over sink").chance(0.45)
    hood = "none" if "cooker" not in has else "open" if uppers == "shelves" or seeded("hood").chance(0.35) else "unit"
    wall = _wall(seeded, floor, uppers, window, hood)
    if not any(s.what in ("doors", "glazed", "open", "shelves") for s in wall):
        window, wall = False, _wall(seeded, floor, uppers, False, hood)
    return Run(length, seeded("head").pick(HEADS), side, tuple(has), cooker, sink, bowls, tap, _seen(floor, ends),
               seeded("upstand").pick({"none": 2, "low": 3, "full": 1.2 if top_of in ("stone", "steel") else 0.0}), uppers,
               "window" if any(s.what == "window" for s in wall) else "units", hood, floor, wall)


def _seen(floor: Sequence[Slot], ends: str) -> str:
    """What its ends are: plain where units do not end it, or panels that a gap there wants."""
    there = {s.what for s in (floor[0], floor[-1])}
    return "waterfall" if "waterfall" in there else "panel" if "panel" in there and ends == "panel" else "plain"


# ---------- on the floor ------------------------------------------------------

Piece = tuple[str, float, str]              # what, how wide, its place


def _floor(seeded: Streams, length: float, gaps: Sequence[str], tall: str, wet: bool, cooker: str, ends: str) -> tuple[Slot, ...]:
    """The units and gaps in a row: a tall unit and a fridge at the ends, a dishwasher by the sink, and units between them and the cooker."""
    spare = length - least(gaps, tall != "none", wet)
    wide = min(seeded("tall width").draw(TALL_UNIT), TALL_UNIT[0] + 0.4 * max(0.0, spare)) if tall != "none" else 0.0
    left, right = ([("tall", wide, "tall")] if tall == where else [] for where in ("left", "right"))
    if "fridge" in gaps:
        niche = [("panel", PANEL, "fridge left"), ("fridge", GAPS["fridge"], "fridge"), ("panel", PANEL, "fridge right")]
        if (tall == "left") == seeded("fridge by the tall unit").chance(0.35) and tall != "none" or tall == "none" and seeded("fridge side").chance(0.5):
            left = [*left, *niche]
        else:
            right = [*niche, *right]
    flex = length - sum(w for _, w, _ in (*left, *right)) - sum(GAPS[g] for g in gaps if g != "fridge")
    unit = 0.0
    if wet:
        unit = flex if flex <= SINK_UNIT[1] else min(seeded("sink width").draw(SINK_UNIT), flex - LEAST)        # what is left is a unit at least
    group = [("dishwasher", GAPS["dishwasher"], "dishwasher")] if "dishwasher" in gaps else []
    if wet:
        group = [("sink", unit, "sink"), *group]
    if seeded("dishwasher side").chance(0.5):
        group = group[::-1]
    fire = [("cooker" if cooker == "range" else "cooker under", GAPS["cooker"], "cooker")] if "cooker" in gaps else []
    first = seeded("sink first").chance(0.5)
    spots = ["between", "by the cooker", "by the sink"] if group and fire else ["by the cooker", "by the sink"]
    count = min(len(spots), int((flex - unit + 2 * HAIR) / LEAST))
    weigh = {spot: seeded("spot", spot).draw((1.0, 2.0)) for spot in spots}
    taken = {spot: LEAST + (flex - unit - count * LEAST) * weigh[spot] / sum(weigh[k] for k in spots[:count]) for spot in spots[:count]}
    taste = seeded("base units").pick(("doors", "drawers", "any"))
    units = {spot: _units(seeded, spot, w, taste) for spot, w in taken.items()}
    row = [*units.get("by the sink", ()), *group, *units.get("between", ()), *fire, *units.get("by the cooker", ())]
    if not first:
        row = [*units.get("by the cooker", ())[::-1], *fire, *units.get("between", ()), *group, *units.get("by the sink", ())]
    return _placed(_closed([*left, *row, *right], ends), length)


def _units(seeded: Streams, spot: str, width: float, taste: str) -> list[Piece]:
    """The units of a stretch, one beside the other."""
    out = []
    for k, w in enumerate(_shared(seeded, spot, width)):
        odds = {"doors": 3.0, "door full": 1.0}
        if w >= 0.36:
            odds |= {"drawers 3": 3.0, "drawers 4": 1.0, "drawers 2": 1.0 if w > 0.5 else 0.0, "shelves": 0.6 if w <= SHELF_FREE else 0.0}
        for name in odds:
            if taste != "any" and name.startswith(("door ", "doors") if taste == "drawers" else "drawers"):
                odds[name] *= 0.35
        out.append((seeded("unit", spot, k).pick(odds), w, f"{spot} {k}"))
    return out


def _shared(seeded: Streams, spot: str, width: float) -> list[float]:
    """A stretch divided into units, of about the size that they are made in."""
    low = max(1, -int(-(width - 1e-9) // WIDEST))
    high = max(low, min(low + 1, int(width / LEAST)))
    count = seeded("units", spot).pick((low, high))
    weights = [seeded("unit width", spot, k).draw((1.0, 1.5)) for k in range(count)]
    return [LEAST + (width - count * LEAST) * w / sum(weights) for w in weights]


COVERED = ("dishwasher", "cooker under")
BEARS = ("panel", "waterfall", "sink", "door", "drawer", "shelves")             # what the worktop lies on


def _bears(piece: Piece | None) -> bool:
    return piece is not None and piece[0].startswith(BEARS)


def _closed(row: list[Piece], ends: str) -> list[Piece]:
    """With a panel wherever the worktop goes over a gap and nothing carries it there, and what closes its free ends."""
    out: list[Piece] = []
    for before, piece in zip((None, *row), row):
        if out and out[-1][0] in COVERED and not _bears(piece) or piece[0] in COVERED and not _bears(out[-1] if out else None):
            out.append(("panel", PANEL, f"right of {before[2]}" if before and before[0] in COVERED else f"left of {piece[2]}"))
        out.append(piece)
    if out[-1][0] in COVERED:
        out.append(("panel", PANEL, "end right"))
    if ends != "plain":
        for at, side in ((0, "left"), (-1, "right")):
            if _bears(out[at]):
                piece = (ends, PANEL, f"end {side}")
                if out[at][0] == "panel" and not out[at][2].startswith("fridge"):
                    out[at] = piece
                elif out[at][0] != "panel":
                    out.insert(0 if at == 0 else len(out), piece)
    return out


def _placed(row: Sequence[Piece], length: float) -> tuple[Slot, ...]:
    """Side by side, the units a little wider or narrower so that they fill the length."""
    def gives(what: str) -> bool:
        return what.startswith(("sink", "door", "drawer", "shelves"))
    fixed, free = (sum(w for what, w, _ in row if gives(what) == some) for some in (False, True))
    share, out, x = (length - fixed) / free, [], -length / 2
    for what, w, place in row:
        w *= share if gives(what) else 1.0
        out.append(Slot(what, x, x + w, place))
        x += w
    return tuple(out)


# ---------- on the wall -------------------------------------------------------

def _wall(seeded: Streams, floor: Sequence[Slot], uppers: str, window: bool, hood: str) -> tuple[Slot, ...]:
    """What hangs over each part of the floor: units over units, a place for a hood over a cooker, and a deep one over a fridge."""
    out: list[Slot] = []
    niche = [s for s in floor if s.place.startswith("fridge")]
    stretch: list[Slot] = []

    def end() -> None:
        if stretch and stretch[-1].x1 - stretch[0].x0 >= LEAST:
            first = max(stretch, key=lambda s: s.width).place
            out.extend(_hung(seeded, first, stretch[0].x0, stretch[-1].x1, uppers))
        stretch.clear()
    for s in floor:
        if s in niche or s.what == "tall" or s.what.startswith("cooker") or s.what == "sink" and window:
            end()
            if s.what == "fridge":
                out.append(Slot("bridge", niche[0].x0, niche[-1].x1, "fridge"))
            elif s.what.startswith("cooker"):
                out.append(Slot("hood" if hood == "unit" else "hood open", s.x0, s.x1, "cooker"))
            elif s.what == "sink":
                out.append(Slot("window", s.x0, s.x1, "sink"))
        else:
            stretch.append(s)
    end()
    return tuple(out)


def _hung(seeded: Streams, place: str, x0: float, x1: float, uppers: str) -> list[Slot]:
    if uppers == "shelves":
        return [Slot("shelves", x0, x1, place)]
    out = []
    for k, w in enumerate(_shared(seeded, f"over {place}", x1 - x0)):
        odds = {"doors": 4.0, "glazed": 1.8, "open": 1.6 if w <= SHELF_FREE else 0.0}
        what = seeded("wall unit", place, k).pick(odds)
        out.append(Slot(what if uppers == "mixed" else "doors", x0, x0 + w, f"{place} {k}"))
        x0 += w
    return out
