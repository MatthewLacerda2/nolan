"""The kinds of cabinet as data: the forms each comes in, how a form is divided, and what each style makes them with.
Pure Python. Where the numbers come from is in REFERENCES.md.

A **form** is a shape of the kind with sizes of its own (a chest, a tall one, a bow front) and a recipe (`recipes/`). A
**layout** (`layout.py`) divides it. A **look** is what one style has to choose from: fronts, how they sit, bases, tops,
handles and materials. The seed picks a style, a form, a layout, and then from the look what goes with those (`goes`).
"""
from collections.abc import Mapping
from dataclasses import dataclass, field, replace

from .layout import DOORS, cells_in

Range = tuple[float, float]
Odds = Mapping[str, float]

FRONTS: tuple[str, ...] = ("flat", "framed", "raised", "boarded", "reeded", "slatted", "louvred", "cane", "glass", "none")
FITS: tuple[str, ...] = ("inset", "framed", "overlay", "none")
LEGS: tuple[str, ...] = ("square", "tapered", "splayed", "turned", "bun")
METAL_BASES: tuple[str, ...] = ("metal", "hairpin", "sled")
BASES: tuple[str, ...] = ("floor", "plinth", "skirting", "bracket", *LEGS, *METAL_BASES, "posts", "castors", "kick", "wall")       # kick: a kitchen's, set back for the toes; wall: it hangs
TOPS: tuple[str, ...] = ("flush", "over", "moulded", "gallery", "cornice")
HANDLES: tuple[str, ...] = ("knob", "bar", "cup", "bail", "ring", "cutout", "channel", "recess", "none")
BODIES: tuple[str, ...] = ("wood", "paint", "metal", "enamel")      # enamel: an office's steel, in the colours of offices
SHEET: tuple[str, ...] = ("metal", "enamel")               # folded from it
METALS: tuple[str, ...] = ("metal", "steel", "brass")
DOOR_ONLY = ("boarded", "louvred", "cane", "glass")         # drawers beside such doors are flat
DRAWER_HANDLES = ("cup", "bail")                            # and doors beside such drawers have knobs


@dataclass(frozen=True)
class Look:
    fronts: Odds
    fits: Odds
    bases: Odds
    tops: Odds
    handles: Odds
    bodies: Odds
    front_of: Odds                          # what the fronts are of; `same` for the body's
    top_of: Odds
    base_of: Odds                           # of legs, `same` for the body's; a metal base is of `metal`
    handle_of: Odds
    posts: str = "same"                     # what the posts of an open frame are of
    edges: Odds = field(default_factory=lambda: {"square": 2, "eased": 2})


LOOKS: dict[str, Look] = {
    "bistro": Look(
        {"framed": 3, "cane": 3, "glass": 1, "flat": 2, "reeded": 2}, {"inset": 3, "overlay": 1},
        {"plinth": 2, "tapered": 3, "turned": 1, "metal": 1, "square": 1}, {"over": 3, "flush": 1, "moulded": 1, "cornice": 1},
        {"knob": 3, "ring": 2, "cup": 1, "bar": 1}, {"wood": 3, "paint": 2}, {"same": 1}, {"same": 2, "stone": 2}, {"same": 1},
        {"brass": 4, "steel": 1}, edges={"eased": 2, "bullnose": 1}),
    "farmhouse": Look(
        {"framed": 4, "raised": 1, "boarded": 3, "louvred": 2, "flat": 2}, {"framed": 3, "inset": 1, "overlay": 1},
        {"plinth": 1, "bracket": 2, "square": 3, "turned": 2, "bun": 1, "skirting": 1, "floor": 1},
        {"over": 3, "moulded": 1, "gallery": 2, "cornice": 3}, {"knob": 4, "cup": 3, "ring": 1, "bar": 1},
        {"wood": 2, "paint": 4}, {"same": 1}, {"same": 1, "wood": 2}, {"same": 1}, {"metal": 4, "brass": 1, "wood": 1}, edges={"eased": 2, "square": 1}),
    "mid_century": Look(
        {"flat": 4, "slatted": 2, "cane": 2, "reeded": 1}, {"inset": 3, "overlay": 2},
        {"tapered": 3, "splayed": 4, "metal": 1, "sled": 1, "plinth": 1}, {"flush": 3, "over": 1, "gallery": 0.5},
        {"knob": 2, "cutout": 2, "channel": 1, "none": 1, "bar": 2, "ring": 0.7}, {"wood": 1}, {"same": 5, "paint": 1}, {"same": 1},
        {"same": 4, "metal": 1}, {"wood": 2, "brass": 2, "metal": 1}),
    "industrial": Look(
        {"flat": 3, "framed": 1, "boarded": 2, "louvred": 1}, {"inset": 1, "overlay": 2},
        {"metal": 3, "hairpin": 2, "sled": 2, "floor": 1, "square": 1}, {"flush": 3, "over": 2},
        {"bar": 3, "cup": 2, "ring": 1, "knob": 1}, {"wood": 4, "metal": 2}, {"same": 3, "wood": 1}, {"same": 1, "wood": 1}, {"metal": 1},
        {"metal": 3, "steel": 1}, "metal", {"square": 3, "eased": 1}),
    "modern": Look(
        {"flat": 4, "reeded": 3, "slatted": 2, "glass": 1, "framed": 1}, {"overlay": 3, "inset": 1},
        {"floor": 1, "plinth": 3, "sled": 2, "metal": 2, "hairpin": 1, "tapered": 1, "square": 1}, {"flush": 4, "over": 1},
        {"none": 2, "channel": 3, "bar": 3, "cutout": 1, "knob": 1}, {"wood": 2, "paint": 2}, {"same": 4, "wood": 1}, {"same": 4, "stone": 1},
        {"metal": 1, "same": 1}, {"metal": 3, "steel": 1, "brass": 1}, "metal", {"square": 3, "eased": 1}),
    "traditional": Look(
        {"raised": 4, "framed": 2, "flat": 2, "glass": 0.5}, {"framed": 2, "inset": 3},
        {"bracket": 4, "skirting": 2, "bun": 2, "turned": 2, "tapered": 1}, {"moulded": 3, "over": 1, "cornice": 4, "gallery": 0.3},
        {"knob": 3, "bail": 4, "ring": 1}, {"wood": 5, "paint": 1}, {"same": 1}, {"same": 1}, {"same": 1}, {"brass": 4, "wood": 1, "metal": 0.5},
        edges={"bullnose": 2, "eased": 1}),
}


@dataclass(frozen=True)
class Layout:
    text: str                               # layout.py; a hutch has two, the upper case's first, with // between
    width: Range
    odds: float = 1.0
    tall: Range | None = None               # over all, where the number of rows says so and not the form


L = Layout
ALL = tuple(LOOKS)
OLD, NEW = ("bistro", "farmhouse", "traditional"), ("mid_century", "industrial", "modern")


@dataclass(frozen=True)
class Form:
    odds: float
    height: Range                           # over all
    depth: Range
    layouts: tuple[Layout, ...]
    recipe: str = "case"                    # case | hutch | frame | stairs | run
    styles: tuple[str, ...] = ALL
    bases: tuple[str, ...] = tuple(b for b in BASES if b not in ("posts", "castors", "kick", "wall"))
    tops: tuple[str, ...] = ("flush", "over", "moulded", "gallery")
    legs: Range | None = None               # how high its case stands, where it is not as its base has it
    low_shelf: bool = False                 # a shelf between its legs
    bow: Range = (0.0, 0.0)                 # how far its front stands out in the middle, m
    lower: Range = (0.0, 0.0)               # a hutch: how high its lower case is
    lean: Range = (0.0, 0.0)                # a frame: how much less deep it is at the head, as a share
    pitch: Range = (0.27, 0.35)             # the clear height its shelves are set near


STANDING = ("floor", "plinth", "skirting", "bracket", "bun")        # what carries a tall and heavy piece
TALL = ("flush", "cornice", "over")
LEGGY = ("square", "tapered", "turned", "metal")

D, DD, DDD = "drawer", "drawer | drawer", "drawer | drawer | drawer"

BEDSIDE: dict[str, Form] = {
    "chest": Form(5, (0.55, 0.69), (0.36, 0.46), (
        L(f"{D} / {D}", (0.42, 0.60), 3), L(f"{D} / {D} / {D}", (0.42, 0.60), 2), L(f"0.8: {D} / 1.5: open", (0.40, 0.58), 3),
        L(f"0.6: {D} / 1.5: door", (0.40, 0.52), 2), L("door", (0.38, 0.48), 1), L(f"1.2: open / {D}", (0.42, 0.58), 1.5),
        L(f"0.85: open / {D} / {D}", (0.42, 0.58), 1.5), L(f"open | 1.3* {D}, {D}", (0.60, 0.68), 1), L(f"0.6: {D} / 1.4: pair", (0.54, 0.66), 1))),
    "table": Form(3, (0.58, 0.70), (0.36, 0.46), (L(D, (0.42, 0.60), 3), L(f"open / {D}", (0.42, 0.58), 1), L("open", (0.40, 0.56), 0.7)),
                  bases=LEGGY, legs=(0.27, 0.36), low_shelf=True),
    "perched": Form(2, (0.56, 0.67), (0.36, 0.46), (L(D, (0.44, 0.60), 2), L(f"{D} / {D}", (0.44, 0.60), 2), L(f"0.7: open / {D}", (0.44, 0.60), 1)),
                    styles=NEW, bases=("splayed", "hairpin", "sled", "metal", "tapered"), legs=(0.20, 0.27)),
}

DRESSER: dict[str, Form] = {
    "low": Form(5, (0.74, 0.90), (0.44, 0.52), (
        L(f"{DD} / {DD} / {DD}", (1.15, 1.65), 4), L(f"0.7: {DDD} / {DD} / {DD}", (1.25, 1.65), 3), L(f"{DDD} / {DDD} / {DDD}", (1.50, 1.80), 2),
        L(f"{DD} / {DD}", (1.10, 1.45), 1), L(f"{D}, {D}, {D} | 0.9* door | {D}, {D}, {D}", (1.40, 1.80), 1.5),
        L(f"{D}, {D}, {D} | 1.3* 0.9 {D}, 1.1 {D} | {D}, {D}, {D}", (1.45, 1.80), 1))),
    "chest": Form(3, (0.80, 1.00), (0.42, 0.50), (
        L(f"{D} / {D} / {D}", (0.76, 1.05), 3), L(f"0.7: {D} / 0.85: {D} / {D} / 1.15: {D}", (0.76, 1.00), 2),
        L(f"0.7: {DD} / {D} / {D}", (0.80, 1.10), 2), L(f"0.7: {DD} / 0.85: {D} / {D} / {D}", (0.80, 1.05), 1))),
    "tall": Form(4, (1.10, 1.38), (0.44, 0.52), (
        L(f"{D} / {D} / {D} / {D} / {D}", (0.76, 0.98), 2), L(f"0.7: {DD} / {D} / {D} / {D} / {D}", (0.78, 1.02), 3),
        L(f"0.6: {D} / 0.75: {D} / 0.9: {D} / {D} / 1.2: {D}", (0.76, 0.98), 2), L(f"{D} / {D} / {D} / {D}", (0.76, 0.98), 1),
        L(f"0.6: {DDD} / 0.8: {D} / 0.9: {D} / {D} / 1.1: {D}", (0.90, 1.05), 1.5), L(f"1.9: pair / {D} / {D} / {D}", (0.80, 1.05), 1.5),
        L(f"0.6: {DD} / 0.6: {DD} / {D} / {D} / {D}", (0.85, 1.05), 1)),
        tops=("flush", "over", "moulded")),
    "narrow": Form(2, (1.12, 1.38), (0.38, 0.47), (
        L(" / ".join([D] * 6), (0.48, 0.62), 1), L(" / ".join([D] * 7), (0.48, 0.62), 2), L(" / ".join([D] * 5), (0.48, 0.62), 1)),
        tops=("flush", "over", "moulded")),
    "bow": Form(2.5, (0.84, 1.08), (0.47, 0.55), (
        L(f"0.7: {D} / 0.85: {D} / {D} / 1.15: {D}", (0.92, 1.25), 2), L(f"0.7: {DD} / {D} / {D} / {D}", (0.95, 1.25), 2),
        L(f"{D} / {D} / {D}", (0.92, 1.20), 1), L(f"{DD} / {DD} / {DD}", (1.20, 1.50), 1)),
        styles=("traditional", "bistro", "mid_century"), bases=("tapered", "turned", "bun"), tops=("over", "moulded"), bow=(0.045, 0.085)),
}

SIDEBOARD: dict[str, Form] = {
    "low": Form(5, (0.70, 0.86), (0.40, 0.50), (
        L("door | door | door", (1.20, 1.60), 1), L("pair | pair", (1.45, 1.95), 2), L(f"pair | 0.6* {D}, {D}, {D} | pair", (1.70, 2.20), 2),
        L(f"door | {D}, {D}, {D} | door", (1.25, 1.70), 2), L("door | 1.2* open, open | door", (1.30, 1.80), 2),
        L(f"0.45: {DDD} / door | door | door", (1.25, 1.65), 2), L("slide2", (1.10, 1.50), 1), L(f"slide2 | 0.5* {D}, {D}, {D}", (1.55, 2.05), 1.5),
        L("slide3", (1.60, 2.10), 1), L("open, open | 1.6* pair | open, open", (1.45, 1.95), 1.5), L(f"{D}, {D}, {D} | 1.5* pair", (1.25, 1.65), 1.5),
        L("slide2 | 0.45* open, open", (1.50, 2.00), 1))),
    "buffet": Form(3, (0.84, 0.98), (0.40, 0.50), (
        L(f"0.4: {DD} / pair | pair", (1.35, 1.70), 2), L(f"0.4: {DD} / door | door", (0.90, 1.15), 2), L(f"0.4: {DDD} / door | open, open | door", (1.25, 1.65), 1.5),
        L("glazed | glazed", (1.30, 1.65), 0.7), L(f"0.4: {DD} / open, open | pair", (1.25, 1.60), 1), L(f"0.42: {DDD} / open / open", (1.20, 1.55), 1))),
    "long": Form(2, (0.46, 0.60), (0.38, 0.46), (
        L("door | 1.3* open, open | door", (1.45, 2.10), 2), L(f"{D}, {D} | 1.4* open, open | {D}, {D}", (1.55, 2.15), 2),
        L(f"open | open | open / 1.4: {DDD}", (1.45, 2.00), 1.5), L("slide2 | 0.7* open, open", (1.55, 2.15), 1), L("door | door | open | door", (1.60, 2.20), 1)),
        styles=("mid_century", "industrial", "modern", "farmhouse")),
    "highboard": Form(2, (1.10, 1.42), (0.38, 0.46), (
        L(f"3.4: pair / {DD}", (0.85, 1.15), 2), L("glazed | door", (0.90, 1.20), 1), L(f"open | open / 2.2: pair / 0.8: {D}", (0.90, 1.15), 1),
        L("pair | 0.8* open, open, open", (1.05, 1.45), 1), L(f"2: glazed / {D} / {D}", (0.85, 1.10), 1), L("open, 2 door | 2 door, open", (0.90, 1.20), 1))),
    "hutch": Form(3, (1.82, 2.12), (0.42, 0.50), (
        L(f"glazed // 0.4: {DD} / pair", (0.90, 1.15), 2), L(f"glazed | glazed // 0.4: {DD} / pair | pair", (1.35, 1.65), 2),
        L(f"2.2: glazed | glazed / open // {DD} / {DD} / {DD}", (1.20, 1.50), 1), L(f"open, open, open // 0.4: {DD} / door | door", (0.90, 1.20), 1.5),
        L(f"door | 1.3* open, open | door // 0.4: {DDD} / door | door | door", (1.30, 1.65), 1), L("glazed | 1.1* open, open | glazed // pair | pair", (1.45, 1.75), 1)),
        recipe="hutch", styles=(*OLD, "mid_century"), bases=("plinth", "skirting", "bracket", "square", "bun", "tapered", "turned"),
        tops=("flush", "cornice", "over"), lower=(0.80, 0.92)),
}

WARDROBE: dict[str, Form] = {
    "hinged": Form(6, (1.78, 2.20), (0.52, 0.62), (
        L("pair", (0.80, 1.10), 2), L(f"6: pair / {D}", (0.85, 1.10), 2), L(f"6.5: pair / {DD}", (0.90, 1.15), 2), L("2* pair | door", (1.20, 1.50), 2),
        L("pair | pair", (1.60, 2.10), 2), L(f"6: pair | pair / {DD}", (1.60, 2.10), 1.5), L(f"door | 5 door, {D}, {D} | door", (1.25, 1.55), 1.5),
        L(f"5.5: pair / 0.8: {D} / {D}", (0.85, 1.10), 1.5), L("2* pair | 0.8* open, open, open, open, open", (1.25, 1.60), 1.5),
        L("pair / 4: pair", (0.85, 1.10), 0.8), L("0.9: pair | pair / 3.4: pair | pair", (1.60, 2.05), 1), L("door | 1.3* open, open, pair | door", (1.40, 1.80), 0.8)),
        bases=("floor", "plinth", "skirting", "bracket", "bun", "square", "tapered", "metal"), tops=TALL),
    "sliding": Form(2.5, (1.90, 2.20), (0.58, 0.66), (
        L("slide2", (1.25, 1.90), 3), L("slide3", (1.90, 2.45), 2), L("slide2 | 0.35* open, open, open, open, open", (1.70, 2.20), 1.5),
        L(f"6: slide2 / {DD}", (1.35, 1.85), 1)),
        styles=NEW, bases=("floor", "plinth", "square", "metal"), tops=("flush", "over")),
    "armoire": Form(3, (1.85, 2.18), (0.52, 0.62), (
        L("pair", (0.98, 1.22), 2), L(f"5.5: pair / {D}", (0.98, 1.22), 3), L(f"4.8: pair / 0.8: {D} / {D}", (0.98, 1.22), 2),
        L("glazed", (0.95, 1.15), 0.5), L(f"5.5: door | 1.2* door | door / {DDD}", (1.35, 1.70), 1.5)),
        styles=OLD, bases=("bracket", "bun", "skirting", "turned"), tops=("cornice",)),
}

BOOKCASE: dict[str, Form] = {
    "tall": Form(4, (1.65, 2.15), (0.27, 0.36), (
        L("books", (0.62, 0.95), 3), L("books | books", (1.10, 1.70), 2), L("0.5* books | books", (1.00, 1.35), 1.5), L("books | books | books", (1.60, 2.30), 1),
        L("2.6: books / pair", (0.75, 1.00), 1.5), L("2.6: books | books / pair | pair", (1.40, 1.85), 1.5), L(f"5.5: books / {D}", (0.70, 0.95), 1),
        L(f"5.5: books | books / {DD}", (1.10, 1.60), 1), L("glazed", (0.80, 1.05), 1), L("1.8: glazed / pair", (0.80, 1.05), 1), L("glazed | books", (1.10, 1.50), 0.6)),
        bases=STANDING, tops=TALL),
    "low": Form(2, (0.76, 1.22), (0.27, 0.36), (
        L("books", (0.70, 0.98), 2), L("books | books", (1.10, 1.80), 2), L("books | books | books", (1.60, 2.20), 1), L("1.5* books | books", (1.10, 1.50), 1),
        L(f"2.4: books / {DD}", (0.90, 1.20), 1), L("books | pair | books", (1.60, 2.10), 1))),
    "cubes": Form(2, (0.76, 1.85), (0.32, 0.39), (L("2", (0.72, 0.80), 1), L("3", (1.06, 1.16), 1), L("4", (1.42, 1.52), 1)),
                  styles=(*NEW, "bistro"), bases=("floor", "plinth", "metal", "sled", "hairpin", "tapered"), tops=("flush",)),
    "hutch": Form(1.5, (1.90, 2.20), (0.38, 0.46), (
        L("books // pair", (0.85, 1.05), 1), L("books | books // pair | pair", (1.35, 1.75), 1.5), L(f"books | books // {DD} / {DD}", (1.20, 1.60), 1),
        L("glazed // pair", (0.85, 1.05), 1), L("books | books | books // door | door | door", (1.45, 1.90), 1)),
        recipe="hutch", styles=OLD, bases=("plinth", "skirting", "bracket"), tops=("flush", "cornice", "over"), lower=(0.62, 0.82)),
    "frame": Form(3, (1.45, 2.05), (0.30, 0.42), (L("4", (0.65, 1.02), 1), L("5", (0.65, 1.02), 2), L("5 | 5", (1.30, 1.80), 1), L(f"4 // {DD}", (0.80, 1.05), 1.5)),
                  recipe="frame", styles=("industrial", "modern", "mid_century", "farmhouse"), bases=("posts",), tops=("flush",)),
    "ladder": Form(2, (1.55, 1.95), (0.40, 0.48), (L("4", (0.55, 0.85), 1), L("5", (0.55, 0.85), 2), L(f"4 // {D}", (0.58, 0.82), 1)),
                   recipe="frame", styles=("industrial", "modern", "mid_century", "farmhouse"), bases=("posts",), tops=("flush",), lean=(0.40, 0.55)),
    "stairs": Form(1.5, (0.72, 1.90), (0.28, 0.36), (
        L("3 2 1", (1.00, 1.16), 1), L("4 3 2 1", (1.34, 1.54), 1), L("5 4 3 2", (1.34, 1.54), 1), L("4 4 2 2", (1.34, 1.54), 0.7), L("5 3 1", (1.00, 1.16), 0.7),
        L("4 2 3 1", (1.34, 1.54), 0.6)),
        recipe="stairs", styles=NEW, bases=("floor",), tops=("flush",)),
}


FILING_LOOKS: dict[str, Look] = {
    **{style: replace(
        LOOKS[style], fronts={"flat": 3, "framed": 2}, fits={"inset": 3, "overlay": 2}, bases={"floor": 3, "plinth": 2, "metal": 0.7, "castors": 1},
        tops={"flush": 4, "over": 1}, handles=handles, bodies={"enamel": 5, "wood": 1}, front_of={"same": 4, "wood": 1}, top_of={"same": 5, "wood": 1},
        handle_of={"steel": 3, "metal": 2}, edges={"square": 1})
       for style, handles in (("industrial", {"cup": 3, "bar": 2}), ("modern", {"channel": 2, "bar": 3, "cutout": 1, "cup": 1}),
                              ("mid_century", {"cup": 2, "bar": 2, "bail": 1, "channel": 1}))},
    **{style: replace(
        LOOKS[style], fronts=fronts, fits={"inset": 2, "overlay": 2}, bases={"plinth": 2, "skirting": 2, "bracket": 1, "floor": 1, "castors": 1},
        tops={"over": 3, "moulded": 2, "flush": 1}, handles={"cup": 3, "bail": 2, "knob": 2}, bodies={"wood": 1} if style == "traditional" else {"wood": 4, "paint": 1},
        top_of={"same": 1}, handle_of={"brass": 3, "metal": 2})
       for style, fronts in (("traditional", {"raised": 3, "framed": 2}), ("farmhouse", {"framed": 3, "flat": 2}), ("bistro", {"framed": 2, "flat": 2}))},
}

DRAWERS = {n: " / ".join([D] * n) for n in range(2, 6)}
FILING: dict[str, Form] = {
    "vertical": Form(4, (0.70, 1.56), (0.60, 0.69), (
        L(DRAWERS[2], (0.375, 0.47), 2, (0.70, 0.76)), L(DRAWERS[3], (0.375, 0.47), 2, (1.00, 1.06)), L(DRAWERS[4], (0.375, 0.47), 3, (1.30, 1.37)),
        L(DRAWERS[5], (0.375, 0.47), 1.5, (1.50, 1.56)), L(f"0.55: {D} / 0.55: {D} / {D} / {D}", (0.40, 0.47), 1, (1.02, 1.12)),
        L(f"0.55: {D} / {D} / {D}", (0.39, 0.47), 1, (0.84, 0.94))),
        bases=("floor", "plinth", "skirting", "bracket")),
    "lateral": Form(4, (0.69, 1.72), (0.45, 0.50), (
        L(DRAWERS[2], (0.75, 1.08), 3, (0.69, 0.77)), L(DRAWERS[3], (0.75, 1.08), 2, (0.99, 1.06)), L(DRAWERS[4], (0.75, 1.08), 2, (1.30, 1.38)),
        L(DRAWERS[5], (0.75, 1.08), 1, (1.62, 1.72)), L(f"open / {D} / {D}", (0.75, 1.00), 1.5, (1.00, 1.10)), L(f"1.3: pair / {D} / {D}", (0.75, 1.08), 1.5, (1.10, 1.25)),
        L(f"0.5: {DD} / {D} / {D}", (0.80, 1.08), 1, (0.84, 0.94)), L(f"{DD} / {DD}", (1.10, 1.50), 1.5, (0.69, 0.76)),
        L(f"{D}, {D} | open, open", (0.95, 1.30), 1, (0.70, 0.77))),
        bases=("floor", "plinth", "skirting", "bracket", "metal")),
    "mobile": Form(3, (0.53, 0.60), (0.46, 0.53), (
        L(f"0.5: {D} / {D}", (0.38, 0.43), 2), L(f"0.6: {D} / 0.6: {D} / {D}", (0.38, 0.43), 3, (0.585, 0.605)), L(DRAWERS[2], (0.38, 0.43), 1),
        L(DRAWERS[3], (0.38, 0.43), 1), L(f"0.55: open / {D}", (0.38, 0.43), 1), L(f"0.5: {D} / 1.2: door", (0.38, 0.43), 1)),
        bases=("castors",), tops=("flush", "over")),
}


def _kitchen(style: str, fronts: Odds, fits: Odds, handles: Odds, bodies: Odds, worktops: Odds, tops: Odds, front_of: Odds) -> Look:
    return replace(LOOKS[style], fronts=fronts, fits=fits, handles=handles, bodies=bodies, top_of=worktops, tops=tops, front_of=front_of, bases={"kick": 1, "wall": 1})


KITCHEN_LOOKS: dict[str, Look] = {        # `top_of` is what the worktop is of, and `tops` what the wall units and a tall one end in
    "bistro": _kitchen("bistro", {"framed": 3, "flat": 2, "reeded": 1}, {"inset": 3, "overlay": 1}, {"knob": 3, "cup": 2, "bar": 2}, {"wood": 2, "paint": 3},
                       {"stone": 3, "wood": 2, "steel": 1}, {"flush": 2, "cornice": 1}, {"same": 1}),
    "farmhouse": _kitchen("farmhouse", {"framed": 4, "raised": 1, "boarded": 3, "flat": 1}, {"inset": 3, "framed": 2, "overlay": 1}, {"knob": 4, "cup": 3, "bar": 1},
                          {"wood": 2, "paint": 4}, {"wood": 3, "stone": 3, "laminate": 1}, {"flush": 2, "cornice": 2}, {"same": 1}),
    "mid_century": _kitchen("mid_century", {"flat": 5, "slatted": 1, "reeded": 1}, {"overlay": 3, "inset": 1}, {"knob": 2, "cutout": 2, "channel": 1, "bar": 2, "none": 1},
                            {"wood": 3, "paint": 1}, {"laminate": 3, "stone": 1, "steel": 1}, {"flush": 1}, {"same": 4, "paint": 1}),
    "industrial": _kitchen("industrial", {"flat": 3, "framed": 1, "boarded": 1}, {"overlay": 2, "inset": 1}, {"bar": 3, "cup": 2, "knob": 1}, {"wood": 3, "metal": 2},
                           {"steel": 3, "wood": 2, "stone": 1}, {"flush": 1}, {"same": 3, "wood": 1}),
    "modern": _kitchen("modern", {"flat": 5, "slatted": 1, "reeded": 1, "framed": 1}, {"overlay": 1}, {"channel": 3, "bar": 3, "none": 1, "cutout": 1}, {"wood": 2, "paint": 3},
                       {"stone": 4, "laminate": 1, "wood": 1}, {"flush": 1}, {"same": 3, "wood": 1}),
    "traditional": _kitchen("traditional", {"raised": 4, "framed": 3}, {"framed": 2, "inset": 2, "overlay": 1}, {"knob": 3, "bail": 2, "cup": 1, "bar": 1},
                            {"wood": 3, "paint": 2}, {"stone": 4, "laminate": 1, "wood": 1}, {"cornice": 3, "flush": 1}, {"same": 1}),
}

RUN = (L("run", (0.60, 4.80)),)             # `runs.py` says what it is made of
KITCHEN: dict[str, Form] = {                # the parts of a kitchen, `--part`; its height is that of its worktop, or its wall units'
    "both": Form(6, (2.13, 2.44), (0.60, 0.62), RUN, recipe="run", bases=("kick",), tops=("flush", "cornice"), pitch=(0.27, 0.33)),
    "base": Form(2, (0.89, 0.92), (0.60, 0.62), RUN, recipe="run", bases=("kick",), tops=("flush", "cornice"), pitch=(0.27, 0.33)),
    "wall": Form(1, (0.76, 1.07), (0.60, 0.62), RUN, recipe="run", bases=("wall",), tops=("flush", "cornice"), pitch=(0.27, 0.33)),
}

CLOTHES, PAPER = 136.0, 600.0       # what a drawer is filled with, kg for each m3 of it


@dataclass(frozen=True)
class Kind:
    label: str
    forms: dict[str, Form]
    triangle_suggestion: int
    coarser_suggestions: tuple[int, ...]    # the same at levels 1 and 2
    triangle_ceiling: int
    looks: Mapping[str, Look] = field(default_factory=lambda: LOOKS)
    load: float = CLOTHES           # in its drawers
    one_out: bool = False           # its drawers lock each other: one opens at a time
    labelled: bool = False          # a holder for a label on each drawer, and a lock

    @property
    def run(self) -> bool:
        """Whether it is put together from units along a wall, of any length."""
        return any(f.recipe == "run" for f in self.forms.values())


KINDS: dict[str, Kind] = {
    "bedside": Kind("Bedside table", BEDSIDE, 3_000, (1_100, 570), 40_000),
    "bookcase": Kind("Bookcase", BOOKCASE, 3_000, (490, 370), 50_000),
    "dresser": Kind("Chest of drawers", DRESSER, 5_000, (1_500, 1_200), 60_000),
    "filing": Kind("Filing cabinet", FILING, 3_000, (1_400, 990), 50_000, FILING_LOOKS, PAPER, True, True),
    "kitchen": Kind("Kitchen", KITCHEN, 8_000, (2_500, 2_100), 250_000, KITCHEN_LOOKS),
    "sideboard": Kind("Sideboard", SIDEBOARD, 5_000, (1_000, 830), 60_000),
    "wardrobe": Kind("Wardrobe", WARDROBE, 5_000, (1_300, 1_000), 60_000),
}


def divided(form: Form, text: str) -> tuple[str, ...]:
    """What the cells of a form's layout are. A frame's is its number of shelves, with the case low between its posts."""
    if form.recipe == "frame":
        return ("open", *(cells_in(text.partition("//")[2]) if "//" in text else ()))
    if form.recipe == "run":                # whatever part of it is asked for, so that its parts match
        return "drawer", "door", "pair"
    if form.recipe == "stairs" or text.isdigit():
        return ("open",)
    return cells_in(text)


# what each choice of a cabinet may follow, in the order they are made
CHOICES: tuple[str, ...] = ("style", "form", "layout", "base", "top", "front", "fit", "handle", "body")


def options(kind: Kind, made: Mapping[str, str]) -> Odds:
    """What the next choice after those `made` may be, and how common each is."""
    name = CHOICES[len(made)]
    if name == "style":
        return dict.fromkeys(kind.looks, 1.0)
    look = kind.looks[made["style"]]
    if name == "form":
        return {n: f.odds for n, f in kind.forms.items() if made["style"] in f.styles}
    form = kind.forms[made["form"]]
    if name == "layout":
        return {y.text: y.odds for y in form.layouts}
    cells = set(divided(form, made["layout"]))
    drawers, doors, slides = "drawer" in cells, bool(cells & set(DOORS)), bool(cells & {"slide2", "slide3"})
    if name == "base":
        return {"posts": 1.0} if form.recipe == "frame" else {"floor": 1.0} if form.recipe == "stairs" else _both(look.bases, form.bases)
    if name == "top":
        return {"flush": 1.0} if form.tops == ("flush",) else _both(look.tops, form.tops)
    if name == "front":
        if not (drawers or doors):
            return {"glass" if "glazed" in cells else "none": 1.0}
        out = {f: n for f, n in look.fronts.items() if doors or f not in DOOR_ONLY}
        return {f: n for f, n in out.items() if not (form.bow[1] and f != "flat") and not (f == "cane" and "glazed" in cells)
                and not (slides and f in ("glass", "louvred"))}
    front = made["front"]
    if name == "fit":
        if front == "none":
            return {"none": 1.0}
        return {"overlay": 1.0} if form.bow[1] or form.recipe == "frame" else {"inset": 1.0} if slides else look.fits
    if name == "handle":
        if front == "none":
            return {"none": 1.0}
        if slides:
            return {"none": 1.0} if front == "slatted" else {"recess": 3.0, "none": 1.0}
        out = {h: n for h, n in look.handles.items() if (drawers or h not in DRAWER_HANDLES)
               and (h != "cutout" or front == "flat" and not form.bow[1] and "glazed" not in cells)
               and (h != "channel" or front in ("flat", "reeded", "slatted"))}
        if front == "slatted":                      # a handle's posts would come down between two slats
            return {h: n for h, n in {"none": 1.0, "channel": 1.0, **out}.items() if h in ("none", "channel")}
        if form.bow[1]:                             # a cup is made for a flat front
            out.pop("cup", None)
        if front == "reeded":
            return {h: n for h, n in out.items() if h in ("knob", "bar", "channel", "none")}
        return out
    return {b: n for b, n in look.bodies.items() if form.recipe != "frame" or b != "metal"}         # a frame's shelves are boards


def _both(odds: Odds, allowed: tuple[str, ...]) -> Odds:
    return {n: w for n, w in odds.items() if n in allowed}
