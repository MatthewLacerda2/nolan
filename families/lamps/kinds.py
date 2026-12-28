"""The kinds of lamp as data: their designs, with what a seed picks from in each and its odds, and their sizes. Pure Python.
Where the numbers come from is in REFERENCES.md.

A **base** is what a lamp stands, hangs or is fixed by, and has a recipe (`recipes/`). A **shade** is a form with what it can be of. A
**design** is a row: the bases, shades and materials that go together in one style.
"""
from dataclasses import dataclass, field

from core.rules import CEILING, FLOOR, WALL, Side

Range = tuple[float, float]
Odds = dict[str, float]
METALS = ("metal", "steel", "brass")
STONES = ("stone", "concrete")


@dataclass(frozen=True)
class Form:
    """A form of shade: what it comes of, its lines, its plans, and its size as shares of its width."""

    of: Odds
    top: Range = (0.3, 0.3)             # over its narrow end
    tall: Range = (0.6, 0.6)
    cuts: Odds = field(default_factory=lambda: {"plain": 1})
    outlines: Odds = field(default_factory=lambda: {"round": 1})
    bulbs: Odds = field(default_factory=lambda: {"pear": 1})
    held: str = "neck or ring"          # by what: `none` where it needs nothing, `neck` for a glass or a cap round its neck, or a holder of its own
    shows_bulb: bool = False            # it is made to be seen in; in any other the bulb is within the shade (`rules.py`)
    lit: int = 1                        # how many bulbs are in one


SHADES: dict[str, Form] = {
    "drum": Form({"linen": 1}, (0.80, 1.0), (0.50, 0.78), outlines={"round": 6, "square": 2, "rectangular": 1, "oval": 1}),
    "empire": Form({"linen": 1}, (0.42, 0.62), (0.56, 0.76), outlines={"round": 5, "square": 2, "hexagonal": 2}),
    "pleated": Form({"linen": 1}, (0.46, 0.80), (0.54, 0.74)),
    "cone": Form({"metal": 3, "linen": 1}, (0.20, 0.32), (0.36, 0.66)),
    "dome": Form({"metal": 3, "milk": 1, "tinted": 1}, tall=(0.40, 0.62), cuts={"plain": 2, "deep": 1, "shallow": 1}),
    "bell": Form({"milk": 2, "clear": 1, "metal": 1, "linen": 2, "tinted": 1}, (0.36, 0.50), (0.60, 0.92), cuts={"plain": 1, "tulip": 1, "flared": 1}),
    "globe": Form({"milk": 3, "clear": 2, "tinted": 1}, tall=(0.94, 0.99), cuts={"plain": 3, "schoolhouse": 2, "drop": 1, "jar": 1},
                  bulbs={"pear": 2, "vintage": 1}, held="neck"),
    "bowl": Form({"metal": 1, "milk": 2, "tinted": 1}, tall=(0.32, 0.46), cuts={"plain": 1, "shallow": 1}, held="neck"),
    "cage": Form({"metal": 1}, tall=(0.95, 1.35), cuts={"plain": 2, "lantern": 2, "diamond": 2}, bulbs={"vintage": 2, "pear": 1}, held="cage", shows_bulb=True),
    "bare": Form({"none": 1}, bulbs={"globe": 2, "vintage": 2}, held="none", shows_bulb=True),
    "tube": Form({"metal": 1}, tall=(2.0, 3.2), outlines={"round": 3, "square": 2}, held="tube", bulbs={"mini": 1}, lit=2),
    "trough": Form({"tinted": 3, "metal": 1, "milk": 1}, tall=(0.32, 0.40), cuts={"plain": 2, "deep": 1}, held="none", bulbs={"mini": 1}),
    "strip": Form({"metal": 1}, held="none", bulbs={"strip": 1}, shows_bulb=True),
}
CLOSED = ("globe",)             # a glass all round its bulb


@dataclass(frozen=True)
class Base:
    """What a base takes: what its body is of (nothing where all of it is metal), its forms, and the shades it holds."""

    recipe: str
    shades: tuple[str, ...]
    of: tuple[str, ...] = ()
    forms: Odds = field(default_factory=lambda: {"plain": 1})
    lights: dict[int, float] = field(default_factory=lambda: {1: 1})
    hangs: Odds = field(default_factory=lambda: {"none": 1})
    least_drop: float = 0.0             # the shortest that keeps it under the ceiling, m
    posts: Odds = field(default_factory=lambda: {"none": 1})        # what its arm is on
    arms: Odds = field(default_factory=lambda: {"none": 1})
    moves: bool = False                 # its arm can be stretched out
    stands: tuple[str, ...] = ()        # the shades that go on it over their own stem, as all do on a column
    candles: tuple[str, ...] = ()       # and those that go on a candle's sleeve
    covers: dict[str, tuple[str, ...]] = field(default_factory=dict)        # shade -> what it can be of here, where that is not all
    bulbs: dict[str, str] = field(default_factory=dict)     # shade -> the one bulb it has here
    all_metal: tuple[str, ...] = ()     # the forms that have no body


CLOTH, OPEN = ("drum", "empire", "pleated"), ("cone", "dome", "bell")
HARD: dict[str, tuple[str, ...]] = dict.fromkeys(OPEN, ("metal", "milk", "clear", "tinted"))      # no cloth
CANDLES = ("bare", "empire")
STANDING = (*CLOTH, "cone", "bell", "dome", "globe", "bare", "cage")
SMALL = ("cone", "dome", "bell", "globe", "bare", "cage")

BASES: dict[str, Base] = {
    # that stand on a table or a floor
    "turned": Base("column", (*CLOTH, "bell"), ("wood", "paint"), {"baluster": 2, "ringed": 2, "spool": 1, "tapered": 1}),
    "vase": Base("column", (*CLOTH, "cone", "bell", "dome"), ("ceramic", "blown"),
                 {"ginger": 2, "gourd": 2, "baluster": 2, "orb": 2, "cylinder": 1, "bottle": 2, "urn": 1}),
    "stick": Base("column", (*STANDING, "bowl"), (), {"plain": 3, "ringed": 2, "double": 1, "star": 2}),
    "candlestick": Base("column", (*CLOTH, "bell"), (), {"knopped": 2, "column": 1, "slender": 1}),
    "block": Base("column", (*CLOTH, "cone", "globe", "bare", "dome"), ("stone", "wood", "concrete", "ceramic"), {"cube": 1, "obelisk": 1, "pillar": 2, "round": 1, "slabs": 1}),
    "stack": Base("column", (*CLOTH, "cone", "dome", "globe"), ("wood", "ceramic", "blown", "stone"), {"balls": 2, "graded": 2, "discs": 1}),
    "tripod": Base("column", (*CLOTH, "cone", "dome", "globe", "cage", "bare"), ("wood", "none"), {"splayed": 2, "crossed": 1}),
    "loop": Base("column", (*CLOTH, "cone"), (), {"ring": 1, "frame": 1, "twist": 1}),
    # that reach out to a side
    "arc": Base("reach", ("drum", "dome", "globe", "cone", "bell"), ("stone", "none"), covers=HARD),
    "pharmacy": Base("reach", ("dome", "cone", "bell"), ("none",), covers=HARD),
    "tree": Base("reach", ("cone", "globe", "bell", "dome"), ("none",), lights={3: 2, 2: 1}, covers=HARD),
    # that stand on a desk: their form is their foot, and `posts` and `arms` are what is on it
    "gooseneck": Base("desk", ("bell", "cone", "dome", "globe"), ("none", "wood", "stone"), {"disc": 3, "domed": 3, "block": 2, "board": 2, "clamp": 2}, posts={"none": 1, "round": 1},
                      moves=True, all_metal=("clamp",)),
    "student": Base("desk", ("cone", "dome", "bell", "pleated", "empire"), ("none", "wood", "stone"), {"disc": 2, "domed": 2, "block": 2, "board": 2}, {1: 3, 2: 1},
                    posts={"round": 1, "square": 1, "double": 1}, arms={"straight": 1, "swan": 1}),
    "boom": Base("desk", ("cone", "dome", "bell"), ("none", "wood", "stone", "concrete"), {"disc": 1, "block": 1, "domed": 1}, posts={"round": 1, "yoke": 1}, arms={"single": 1, "pair": 1}, moves=True),
    "jointed": Base("desk", ("cone", "dome", "bell", "strip"), ("none", "wood"), {"disc": 3, "domed": 2, "clamp": 3, "block": 2}, posts={"short": 2, "tall": 1},
                    arms={"pair": 2, "single": 2, "sprung": 3}, moves=True),
    "ball": Base("desk", ("cone", "dome", "globe", "bell"), ("none", "wood", "stone", "concrete"), {"disc": 1, "block": 1, "domed": 1}, posts={"low": 1, "high": 1}, moves=True),
    "beam": Base("desk", ("strip",), ("none", "wood", "stone"), {"disc": 1, "block": 1, "board": 2, "clamp": 1}, posts={"round": 1, "square": 1, "blade": 1, "leaning": 1}, all_metal=("clamp",)),
    "banker": Base("desk", ("trough",), ("none", "wood", "stone"), {"disc": 1, "block": 1, "stepped": 1}, posts={"plain": 1, "turned": 1, "column": 1}),
    # that hang
    "single": Base("hanging", (*CLOTH, *SMALL), hangs={"cord": 3, "rod": 2, "chain": 1}),
    "cluster": Base("hanging", SMALL, lights={3: 3, 5: 2, 7: 1}, hangs={"cord": 1}, covers=HARD),
    "bar": Base("hanging", (*SMALL, "drum", "empire"), ("wood", "none"), lights={3: 3, 4: 1, 5: 1}, hangs={"rod": 2, "cord": 1, "chain": 1}, covers=HARD),
    "chandelier": Base("hanging", ("bare", "empire", "bell"), ("wood", "none"), {"scroll": 2, "swan": 1, "straight": 1}, {5: 2, 6: 3, 8: 2}, {"chain": 3, "rod": 1},
                       candles=CANDLES, covers={"bell": ("milk", "clear", "tinted")}, bulbs={"bell": "mini"}),
    "hoop": Base("hanging", ("bare", "globe", "empire"), ("wood", "none"), lights={6: 2, 8: 1, 5: 1}, hangs={"chain": 1, "rod": 1}, candles=CANDLES),
    "spokes": Base("hanging", ("bare", "globe"), lights={6: 2, 8: 2}, hangs={"rod": 1}, least_drop=0.36, bulbs={"bare": "small globe"}),
    # on a wall
    "arm": Base("wall", ("empire", "drum", "pleated", *SMALL), forms={"elbow": 2, "swan": 2, "straight": 1}, lights={1: 3, 2: 1}, stands=CLOTH, covers=HARD),
    "swing": Base("wall", ("empire", "drum", "cone", "dome", "bell"), stands=CLOTH, covers=HARD),
    "sconce": Base("wall", ("bare", "empire", "bell"), forms={"scroll": 2, "swan": 1}, lights={1: 1, 2: 2}, candles=CANDLES,
                   covers={"bell": ("milk", "clear", "tinted")}),
    "spot": Base("wall", ("tube",), lights={2: 1}),
    "plate": Base("wall", ("globe", "bowl", "cage")),
}


@dataclass(frozen=True)
class Design:
    style: str
    odds: float
    bases: Odds
    shades: Odds
    metals: Odds                        # what all that is metal of it is
    of: Odds = field(default_factory=dict)      # the body's materials, for the bases that have one


@dataclass(frozen=True)
class Kind:
    label: str
    side: Side                          # what it is placed against
    height: Range                       # over all, of what stands; of the fixture alone, of what hangs
    wide: dict[str, Range]              # shade -> how wide it is, m
    designs: tuple[Design, ...]
    triangle_suggestion: int
    coarser_suggestions: tuple[int, ...]    # the same at levels 1 and 2
    triangle_ceiling: int
    drop: Range = (0.0, 0.0)            # how long its cord, rod or chain is; none for what does not hang
    never: tuple[tuple[str, str], ...] = ()     # the (base, shade) it is not made with
    heights: dict[str, Range] = field(default_factory=dict)     # base -> that of a lamp on it, where it is not the kind's
    small: dict[str, Range] = field(default_factory=dict)       # base -> how wide its shades are: there are several, or it holds a small one
    pairs: float = 1.0                  # how much of its span of widths is left to two shades side by side
    cloth_share: float = 0.0            # how much of the height a cloth shade takes, where that leads its size; any other is then on a lower lamp
    foot: Range = (0.130, 0.155)        # the radius of what it stands on
    stem: Range = (0.0105, 0.014)       # and of its stem
    harps: bool = False                 # a cloth shade can hang from a harp
    covers: dict[str, tuple[str, ...]] = field(default_factory=dict)        # shade -> what it can be of, where its base does not say
    plates: Odds = field(default_factory=lambda: {"none": 1})       # what it is on the wall by


DROP: Range = (0.10, 4.0)               # what `--drop` takes, m
BRASS: Odds = {"brass": 3, "metal": 1}
DARK: Odds = {"metal": 3, "steel": 1}
ANY: Odds = {"metal": 2, "brass": 2, "steel": 1}

TABLE = Kind(
    "Table lamp", FLOOR, (0.40, 0.78),
    {"globe": (0.17, 0.28), "cage": (0.13, 0.18), "bare": (0.10, 0.10), "dome": (0.27, 0.38), "cone": (0.26, 0.42), "bell": (0.24, 0.42)},
    (
        Design("traditional", 5, {"vase": 5, "turned": 3, "candlestick": 3}, {"empire": 4, "bell": 2, "pleated": 3, "drum": 1}, {"brass": 1}, {"ceramic": 4, "blown": 1, "wood": 4, "paint": 1}),
        Design("traditional", 2, {"stack": 1, "block": 1}, {"empire": 2, "drum": 1, "pleated": 1}, {"brass": 1}, {"blown": 2, "stone": 2, "wood": 1, "ceramic": 1}),
        Design("farmhouse", 5, {"vase": 4, "turned": 4, "stack": 1}, {"drum": 2, "empire": 3, "bell": 1}, {"metal": 2, "brass": 1}, {"ceramic": 3, "wood": 3, "paint": 3, "blown": 1}),
        Design("farmhouse", 2, {"stick": 1, "tripod": 1}, {"cone": 1, "drum": 1, "cage": 1, "empire": 1}, {"metal": 1}, {"wood": 1}),
        Design("mid_century", 6, {"vase": 3, "tripod": 3, "stack": 1, "block": 1}, {"drum": 3, "cone": 3, "dome": 2, "globe": 1}, BRASS, {"ceramic": 3, "wood": 3}),
        Design("mid_century", 3, {"stick": 2, "loop": 1}, {"dome": 3, "globe": 2, "cone": 2, "drum": 1}, {"brass": 2, "metal": 1}),
        Design("industrial", 5, {"stick": 2, "tripod": 2, "block": 2}, {"cage": 3, "bare": 2, "dome": 2, "cone": 2}, DARK, {"wood": 2, "concrete": 2, "none": 1}),
        Design("modern", 6, {"block": 3, "loop": 2, "stick": 1, "stack": 2, "vase": 2}, {"drum": 4, "globe": 2, "dome": 1, "cone": 1}, ANY,
               {"stone": 2, "concrete": 1, "wood": 1, "ceramic": 2, "blown": 1}),
        Design("bistro", 4, {"candlestick": 2, "stick": 2, "vase": 1}, {"pleated": 2, "empire": 2, "globe": 1, "bell": 2}, {"brass": 3, "metal": 1}, {"ceramic": 1, "blown": 1}),
    ), 5_000, (2_700, 1_800), 60_000, never=(("stick", "bowl"), ("stick", "bare")),       # they would shine in the eyes of who sits
    cloth_share=0.38, foot=(0.070, 0.095), stem=(0.0065, 0.0095), harps=True)

FLOORLAMP = Kind(
    "Floor lamp", FLOOR, (1.40, 1.80),
    {"drum": (0.36, 0.50), "empire": (0.38, 0.52), "pleated": (0.36, 0.48), "globe": (0.22, 0.34), "bowl": (0.28, 0.42), "cone": (0.34, 0.48), "bell": (0.34, 0.46),
     "dome": (0.28, 0.42), "cage": (0.18, 0.26), "bare": (0.10, 0.10)},
    (
        Design("traditional", 5, {"turned": 3, "candlestick": 3, "stick": 1}, {"empire": 3, "pleated": 2, "bell": 2, "drum": 1}, {"brass": 3, "metal": 1}, {"wood": 5, "paint": 1}),
        Design("traditional", 3, {"pharmacy": 2, "stick": 1}, {"dome": 2, "bell": 1, "bowl": 1}, {"brass": 1}, {"none": 1}),
        Design("farmhouse", 4, {"turned": 2, "tripod": 2, "stick": 1, "pharmacy": 1}, {"drum": 2, "empire": 2, "dome": 1, "cone": 1}, {"metal": 2, "brass": 1}, {"wood": 2, "paint": 2, "none": 1}),
        Design("mid_century", 6, {"tripod": 3, "tree": 2, "stick": 1}, {"drum": 2, "cone": 3, "globe": 2}, {"brass": 2, "metal": 1}, {"wood": 3, "none": 1}),
        Design("mid_century", 3, {"arc": 1}, {"globe": 1, "dome": 2, "drum": 1}, {"brass": 1, "steel": 1}, {"stone": 1}),
        Design("industrial", 5, {"tripod": 2, "stick": 1, "pharmacy": 2, "tree": 1, "arc": 1}, {"cage": 1, "dome": 2, "cone": 2, "bare": 1}, DARK, {"wood": 1, "none": 2}),
        Design("modern", 6, {"arc": 2, "stick": 3, "tree": 1, "loop": 1}, {"drum": 3, "globe": 2, "bowl": 2, "dome": 1, "cone": 1}, ANY, {"stone": 1, "none": 1}),
        Design("bistro", 3, {"stick": 2, "candlestick": 1, "tree": 1}, {"globe": 1, "bowl": 1, "pleated": 1, "bell": 2, "empire": 1}, {"brass": 3, "metal": 1}, {"none": 1}),
    ), 6_000, (2_500, 1_600), 80_000, heights={"arc": (1.80, 2.12), "pharmacy": (1.15, 1.45), "tree": (1.50, 1.75)}, small={"tree": (0.15, 0.21), "pharmacy": (0.16, 0.24)}, harps=True,
    covers={"dome": ("linen", "metal", "milk"), "bell": ("linen", "metal", "milk")})

PENDANT = Kind(
    "Pendant", CEILING, (0.10, 0.90),
    {"drum": (0.36, 0.60), "empire": (0.34, 0.54), "pleated": (0.32, 0.52), "globe": (0.16, 0.38), "dome": (0.26, 0.50), "cone": (0.24, 0.46), "bell": (0.15, 0.36),
     "cage": (0.15, 0.28), "bare": (0.10, 0.10)},
    (
        Design("traditional", 6, {"chandelier": 5, "single": 2}, {"bare": 3, "empire": 2, "bell": 2, "globe": 1, "pleated": 1}, BRASS, {"none": 3, "wood": 1}),
        Design("farmhouse", 5, {"hoop": 2, "chandelier": 2, "bar": 1, "single": 2}, {"bare": 3, "bell": 1, "dome": 1, "empire": 1, "cage": 1}, {"metal": 1}, {"wood": 2, "none": 1}),
        Design("mid_century", 6, {"spokes": 3, "single": 4, "cluster": 1}, {"globe": 3, "bare": 1, "cone": 2, "drum": 1, "dome": 1}, {"brass": 3, "metal": 1}),
        Design("industrial", 6, {"single": 4, "cluster": 2, "bar": 2}, {"cage": 2, "bare": 2, "dome": 3, "cone": 1, "bell": 1}, DARK, {"wood": 1, "none": 2}),
        Design("modern", 6, {"single": 3, "bar": 2, "cluster": 2, "hoop": 1, "spokes": 1}, {"drum": 2, "globe": 3, "dome": 2, "cone": 1}, ANY, {"none": 3, "wood": 1}),
        Design("bistro", 4, {"single": 4, "bar": 2, "cluster": 1}, {"globe": 3, "bell": 2, "dome": 1, "pleated": 1}, {"brass": 3, "metal": 1}, {"none": 1}),
    ), 9_000, (4_700, 2_900), 120_000, (0.30, 0.95),
    small={"cluster": (0.13, 0.19), "bar": (0.15, 0.25), "chandelier": (0.115, 0.15), "hoop": (0.12, 0.15), "spokes": (0.11, 0.15)})

WALL_LAMP = Kind(
    "Wall lamp", WALL, (0.14, 0.60),
    {"drum": (0.14, 0.22), "empire": (0.14, 0.24), "pleated": (0.14, 0.22), "globe": (0.12, 0.20), "dome": (0.14, 0.22), "cone": (0.14, 0.22), "bell": (0.13, 0.20),
     "cage": (0.12, 0.17), "bare": (0.10, 0.10), "tube": (0.085, 0.115), "bowl": (0.24, 0.34)},
    (
        Design("traditional", 5, {"sconce": 4, "arm": 2, "swing": 1}, {"bare": 2, "empire": 3, "bell": 2, "pleated": 1}, {"brass": 1}),
        Design("farmhouse", 4, {"arm": 4, "sconce": 1, "swing": 1}, {"dome": 2, "bell": 2, "cone": 1, "bare": 1, "cage": 1}, {"metal": 3, "brass": 1}),
        Design("mid_century", 5, {"arm": 2, "swing": 2, "plate": 1, "spot": 1}, {"globe": 2, "cone": 2, "dome": 1, "tube": 1}, BRASS),
        Design("industrial", 5, {"arm": 3, "swing": 2, "plate": 1}, {"cage": 2, "bare": 1, "dome": 2, "cone": 1}, DARK),
        Design("modern", 5, {"spot": 2, "plate": 3, "arm": 3, "swing": 2}, {"tube": 1, "globe": 2, "bowl": 1, "drum": 2}, ANY),
        Design("bistro", 4, {"arm": 3, "plate": 1, "sconce": 1}, {"globe": 2, "bell": 2, "pleated": 1, "bowl": 1, "empire": 1}, {"brass": 1}),
    ), 6_000, (2_800, 1_600), 60_000, small={"sconce": (0.115, 0.15)}, pairs=0.5, plates={"round": 2, "tall": 2, "square": 1, "oval": 1})

GLAZED = ("metal", "milk", "tinted")
DESK = Kind(
    "Desk lamp", FLOOR, (0.36, 0.70),
    {"cone": (0.14, 0.19), "dome": (0.14, 0.19), "bell": (0.13, 0.17), "trough": (0.24, 0.29), "strip": (0.30, 0.42), "globe": (0.12, 0.16), "pleated": (0.17, 0.21), "empire": (0.17, 0.21)},
    (
        Design("traditional", 4, {"banker": 4, "student": 4, "gooseneck": 2}, {"trough": 3, "bell": 1, "dome": 1, "pleated": 1, "empire": 1}, {"brass": 1}, {"none": 2, "wood": 1, "stone": 1}),
        Design("bistro", 2, {"banker": 2, "gooseneck": 2, "student": 4}, {"trough": 1, "bell": 2, "dome": 1, "pleated": 2, "globe": 1}, {"brass": 1}, {"none": 1, "stone": 1}),
        Design("industrial", 5, {"jointed": 4, "gooseneck": 3, "boom": 4, "ball": 1}, {"cone": 1, "dome": 1, "bell": 1}, DARK, {"none": 2, "wood": 1, "concrete": 1}),
        Design("mid_century", 5, {"jointed": 2, "gooseneck": 2, "boom": 3, "ball": 3}, {"cone": 2, "dome": 2, "bell": 1, "globe": 1}, {"metal": 3, "brass": 1}, {"none": 2, "wood": 1}),
        Design("modern", 6, {"jointed": 3, "beam": 5, "boom": 1, "ball": 3}, {"strip": 3, "cone": 2, "dome": 1, "globe": 2}, {"metal": 3, "steel": 1}, {"none": 2, "wood": 1, "stone": 1, "concrete": 1}),
        Design("farmhouse", 2, {"gooseneck": 3, "jointed": 2, "student": 4, "boom": 2}, {"dome": 1, "bell": 1, "cone": 1, "empire": 1}, {"metal": 1}, {"none": 1, "wood": 1}),
    ), 6_000, (2_700, 1_400), 60_000, heights={"banker": (0.36, 0.44), "gooseneck": (0.36, 0.52), "boom": (0.38, 0.52), "student": (0.40, 0.56), "ball": (0.40, 0.56), "beam": (0.36, 0.48)},
    covers={"cone": ("metal",), "dome": GLAZED, "bell": GLAZED, "globe": ("milk", "tinted")})

KINDS: dict[str, Kind] = {"table": TABLE, "floor": FLOORLAMP, "pendant": PENDANT, "wall": WALL_LAMP, "desk": DESK}


def fits(kind: str, base: str, shade: str) -> bool:
    """Whether a base holds such a shade on a lamp of this kind."""
    return shade in BASES[base].shades and (base, shade) not in KINDS[kind].never


def made_of(base: str, design: Design) -> Odds:
    """What the body of a base can be of in a design: `none` where all of it is metal."""
    of = BASES[base].of
    return {m: n for m, n in design.of.items() if m in of} if of else {"none": 1}


def covers(kind: str, base: str, shade: str) -> Odds:
    """What a shade can be of on a base."""
    of, some = SHADES[shade].of, BASES[base].covers.get(shade) or KINDS[kind].covers.get(shade)
    return {m: n for m, n in of.items() if some is None or m in some}
