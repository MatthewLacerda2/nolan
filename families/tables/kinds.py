"""The kinds of table as data: their designs, with what a seed picks from in each and its odds, their sizes, and who
sits at them. Pure Python. Where the numbers come from is in REFERENCES.md.

A **base** is what holds the top up, and has a recipe (`recipes/`). A **design** is a row: the bases, shapes, tops and
materials that go together in one style at one place.
"""
from collections.abc import Collection
from dataclasses import dataclass, field

Range = tuple[float, float]
Odds = dict[str, float]
Tops = dict[tuple[str, str], float]         # (how it is made, what it is of) -> how common


SHAPES: tuple[str, ...] = ("round", "square", "rectangular", "oval")
MAKES: tuple[str, ...] = ("slab", "boards", "slats")
METALS = ("metal", "steel")
FRAMES: tuple[str, ...] = ("wood", "paint", *METALS)       # what a base is of


@dataclass(frozen=True)
class Form:
    """One of the ways a base comes: how common it is, what it can be made of, and the tops it goes under."""

    odds: float = 1.0
    of: tuple[str, ...] = FRAMES
    shapes: tuple[str, ...] = SHAPES
    makes: tuple[str, ...] = MAKES


PLAIN = {"plain": Form()}
OF_METAL = {"plain": Form(of=METALS)}       # cast or cut from a sheet, thinner than wood could be


@dataclass(frozen=True)
class Base:
    """What a base takes: the outlines and the ways to make a top that it can hold."""

    recipe: str
    shapes: tuple[str, ...]
    makes: tuple[str, ...]
    forms: dict[str, Form] = field(default_factory=lambda: PLAIN)       # what it comes in; its recipe reads it
    longest: float = 9.0                    # the largest top one of it holds, m
    least: dict[str, float] = field(default_factory=dict)       # shape -> the least width at which it stands and leaves room to sit
    ties: Odds = field(default_factory=dict)            # what is between its two halves; {} where the design says, or none


TOPS: tuple[str, ...] = ("wood", "paint", "stone", "metal", "steel", "glass", "concrete")
EDGES: tuple[str, ...] = ("square", "eased", "bullnose", "band")
STRETCHERS: tuple[str, ...] = ("none", "h", "ends", "beam", "rod")
FOUR, SIDED = ("round", "square", "rectangular", "oval"), ("square", "rectangular")
ROUND_LEGS = {"round": 1.10}                # four legs under a smaller round one leave no room for a seat between them

BASES: dict[str, Base] = {
    "turned": Base("legs", FOUR, MAKES, {"baluster": Form(3), "bamboo": Form(1), "ringed": Form(2)}, least=ROUND_LEGS),
    "square": Base("legs", FOUR, MAKES, least=ROUND_LEGS),
    "tapered": Base("legs", FOUR, MAKES, least=ROUND_LEGS),
    "splayed": Base("legs", FOUR, MAKES, least=ROUND_LEGS),
    "disc": Base("pedestal", ("round", "square"), MAKES, OF_METAL, longest=1.3),
    "cast": Base("pedestal", ("round", "square"), MAKES, OF_METAL, longest=1.5),
    "cross": Base("pedestal", ("round", "square"), MAKES),
    "claws": Base("pedestal", ("round", "square"), MAKES, {"four": Form()}),
    "tulip": Base("pedestal", ("round", "square", "oval"), ("slab",), OF_METAL),
    "twin": Base("pedestal", ("rectangular", "oval"), MAKES, {"cross": Form(2), "claws": Form(3), "cast": Form(2, METALS)},
                 least={"rectangular": 1.5, "oval": 1.6}, ties={"none": 13, "beam": 7}),
    "trestle": Base("trestle", ("rectangular", "oval"), MAKES, {"post": Form(3), "pair": Form(2), "crossed": Form(3), "sawhorse": Form(2)},
                    least={"rectangular": 1.4, "oval": 1.6}, ties={"beam": 2, "rod": 1}),       # untied, its two ends would rack
    "sled": Base("sled", SIDED, MAKES, {
        "tube": Form(2, METALS, makes=("slab",)),       # bent too loosely to reach the outermost board
        "flat": Form(2, METALS), "railed": Form(2, METALS), "barred": Form(2, METALS),
        "spread": Form(2, METALS, ("rectangular",)), "tucked": Form(2, METALS, ("rectangular",))},
        least={"square": 0.75, "rectangular": 1.46}, ties={"none": 1, "beam": 1}),
    "folding": Base("folding", ("round", "square"), ("slab", "slats"), {"plain": Form(), "looped": Form()}, least={"square": 0.70}),
}
LEANING = ("spread", "tucked")              # sleds whose frames have their feet further out than their heads, or further in


def forms_for(base: str, frame: str, shape: str, make: str) -> Odds:
    """The forms a base has of one material under such a top, and their odds: none where it is not made of it."""
    return {name: f.odds for name, f in BASES[base].forms.items() if frame in f.of and shape in f.shapes and make in f.makes}


def fits(base: str, shape: str, top: tuple[str, str], kind: "Kind", frames: Collection[str]) -> bool:
    """Whether a base of one of these materials holds such a top of a kind. The rails of four legs reach every board of a top with straight sides only."""
    row, (make, surface) = BASES[base], top
    if shape not in row.shapes or make not in row.makes or not any(forms_for(base, f, shape, make) for f in frames):
        return False
    if make != "slab" and (shape == "oval" or shape == "round" and row.recipe == "legs"):
        return False
    if shape not in kind.sizes or row.least.get(shape, 0.0) >= kind.sizes[shape].width[1]:
        return False
    if base == "sled" and shape == "square" and kind.persons[0] > 2:
        return False                        # its two frames keep the seats out at two of the sides
    if base == "trestle" and surface in METALS:
        return False                        # so light that who leans on a corner would tip it
    return not (base == "folding" and surface in ("stone", "glass", "concrete"))


@dataclass(frozen=True)
class Sitter:
    """What a seat and who sits on it take at a table, m, measured from the middle of the seat's front edge. It is
    the most of 3,000 chairs and 2,500 bar stools of `families/seats`; tests/pure_tables.py holds it to them."""

    seat: str                   # what is drawn up: a chair, a bar stool
    seat_height: Range
    middle: float               # how far ahead of the seat its frame reaches, within `core` of its middle line
    sides: float                # and beside that
    half: float                 # half its width
    behind: float               # and how far behind its front edge it reaches
    under: float                # how far under the top's edge the seat goes at least
    arms: float                 # how far ahead arms reach
    core: float = 0.12
    thigh: float = 0.13         # over the seat


CHAIR = Sitter("chair", (0.43, 0.48), 0.070, 0.105, 0.305, 0.59, 0.015, 0.09)
STOOL = Sitter("stool", (0.73, 0.80), 0.145, 0.110, 0.285, 0.50, 0.0, 0.09)


@dataclass(frozen=True)
class Size:
    """How large a top of one shape is: its width leads, and its depth follows by `at + share * width`, more or less."""

    width: Range
    at: float = 0.0
    share: float = 1.0
    spread: float = 0.0


@dataclass(frozen=True)
class Design:
    style: str
    places: tuple[str, ...]
    odds: float
    bases: Odds
    shapes: Odds
    tops: Tops
    frames: Odds                            # the base's surface
    edges: Odds = field(default_factory=lambda: {"square": 1, "eased": 2})     # of a slab
    bands: Odds = field(default_factory=lambda: {"steel": 1})      # what a band round the edge is of
    stretchers: Odds = field(default_factory=lambda: {"none": 1})  # of four legs


@dataclass(frozen=True)
class Kind:
    label: str
    sizes: dict[str, Size]                  # shape -> size
    shapes: Odds                            # how common each is, over what a design says
    height: Range                           # of the top
    leg: float                              # how stout its legs are, beside a dining table's
    sitter: Sitter
    persons: Range                          # the fewest and the most who sit at it
    lean: float                             # what leans on its edge, kg
    designs: tuple[Design, ...]
    triangle_suggestion: int
    triangle_ceiling: int


# how thick a leg is, m, for the square root of the table's middle size in metres
LEGS: dict[tuple[str, bool], Range] = {
    ("turned", False): (0.074, 0.090), ("square", False): (0.062, 0.080), ("tapered", False): (0.056, 0.070),
    ("splayed", False): (0.050, 0.062), ("square", True): (0.040, 0.052), ("tapered", True): (0.042, 0.052),
    ("splayed", True): (0.034, 0.042),
}
SPLAY: Range = (4.5, 7.5)                   # degrees, of splayed legs
THICK: dict[tuple[str, str], Range] = {     # of a top, m
    ("slab", "wood"): (0.022, 0.036), ("slab", "paint"): (0.018, 0.028), ("slab", "stone"): (0.018, 0.025),
    ("slab", "metal"): (0.016, 0.024), ("slab", "steel"): (0.018, 0.026), ("slab", "glass"): (0.010, 0.012),
    ("slab", "concrete"): (0.024, 0.032), ("boards", "wood"): (0.026, 0.040), ("boards", "paint"): (0.024, 0.032),
    ("slats", "wood"): (0.018, 0.024), ("slats", "paint"): (0.018, 0.024), ("slats", "metal"): (0.010, 0.014),
}
PLATES = ("disc", "cast", "tulip")          # the feet that are one round plate
PLANKED = ("boards", "slats")

IN, OUT, BOTH = ("indoor",), ("outdoor",), ("indoor", "outdoor")
WOOD: Tops = {("slab", "wood"): 2, ("boards", "wood"): 1}
SLATS: Tops = {("slats", "wood"): 1}
PLANKS: Tops = {("slats", "wood"): 3, ("boards", "wood"): 2}
WOODEN: Odds = {"wood": 3, "paint": 2}
TIED: Odds = {"none": 2, "h": 1, "ends": 1}
SOFT: Odds = {"eased": 2, "bullnose": 2, "square": 1}

CAFE = Kind(
    label="Café table",
    sizes={"round": Size((0.60, 0.92)), "square": Size((0.60, 0.92))},
    shapes={"round": 1.8, "square": 1},
    height=(0.725, 0.760), leg=0.86, sitter=CHAIR, persons=(2, 4), lean=15.0,
    designs=(
        Design("bistro", IN, 5, {"claws": 4, "cast": 3, "cross": 2, "disc": 1}, {"round": 3, "square": 1},
               {("slab", "stone"): 4, ("slab", "wood"): 3, ("slab", "steel"): 1}, {"metal": 1},
               {"band": 4, "bullnose": 2, "square": 1, "eased": 1}, {"brass": 3, "steel": 1}),
        Design("bistro", IN, 1, {"turned": 1, "tapered": 1}, {"square": 1}, {("slab", "wood"): 2, ("slab", "stone"): 1}, {"wood": 1}, SOFT),
        Design("bistro", OUT, 5, {"folding": 1}, {"round": 1, "square": 1},
               {("slab", "metal"): 4, ("slats", "metal"): 2, ("slats", "wood"): 1}, {"metal": 1}, {"square": 1, "eased": 1}),
        Design("bistro", OUT, 5, {"claws": 3, "cast": 2, "cross": 3, "disc": 1}, {"round": 3, "square": 2},
               {("slab", "stone"): 3, ("slab", "metal"): 2, ("slats", "wood"): 2, ("slab", "steel"): 1}, {"metal": 1},
               {"band": 3, "bullnose": 1, "square": 1}, {"brass": 2, "steel": 2}),
        Design("farmhouse", IN, 4, {"turned": 3, "square": 1, "tapered": 2}, {"square": 1}, WOOD, WOODEN, SOFT, stretchers={"none": 3, "h": 1}),
        Design("farmhouse", IN, 3, {"claws": 2, "cross": 2}, {"round": 3, "square": 1}, WOOD, WOODEN, SOFT),
        Design("farmhouse", OUT, 3, {"folding": 2, "cross": 1}, {"square": 2, "round": 1}, SLATS, {"wood": 3, "paint": 1}),
        Design("farmhouse", OUT, 2, {"square": 2, "tapered": 1}, {"square": 1}, SLATS, {"wood": 2, "paint": 1}),
        Design("mid_century", IN, 5, {"tulip": 4, "cross": 1, "disc": 1}, {"round": 4, "square": 1},
               {("slab", "wood"): 2, ("slab", "stone"): 2, ("slab", "paint"): 2}, {"metal": 1}, {"eased": 1, "bullnose": 1, "band": 1}),
        Design("mid_century", IN, 2, {"splayed": 1}, {"square": 1}, {("slab", "wood"): 1}, {"wood": 1}, SOFT),
        Design("mid_century", OUT, 3, {"tulip": 2, "disc": 1, "cross": 1}, {"round": 2, "square": 1},
               {("slab", "metal"): 2, ("slab", "stone"): 1}, {"metal": 1}),
        Design("industrial", BOTH, 5, {"cross": 3, "disc": 2, "sled": 2, "square": 2}, {"round": 2, "square": 3},
               {("slab", "wood"): 2, ("boards", "wood"): 2, ("slab", "steel"): 1, ("slab", "metal"): 1}, {"metal": 3, "steel": 1},
               {"square": 2, "eased": 1, "band": 1}),
        Design("modern", IN, 5, {"disc": 3, "tulip": 1, "cross": 1, "sled": 2}, {"round": 3, "square": 2},
               {("slab", "wood"): 3, ("slab", "stone"): 2, ("slab", "glass"): 1, ("slab", "paint"): 2}, {"metal": 2, "steel": 1},
               {"square": 2, "eased": 1}),
        Design("modern", OUT, 4, {"disc": 2, "square": 2, "sled": 2, "cross": 1}, {"round": 1, "square": 2},
               {("slats", "metal"): 2, ("slats", "wood"): 2, ("slab", "metal"): 2, ("slab", "concrete"): 1}, {"metal": 1}, {"square": 1, "eased": 1}),
        Design("traditional", IN, 4, {"claws": 1}, {"round": 3, "square": 1}, {("slab", "wood"): 1}, {"wood": 5, "paint": 1}, SOFT),
        Design("traditional", IN, 3, {"turned": 2, "tapered": 2}, {"square": 1}, {("slab", "wood"): 1}, {"wood": 5, "paint": 1}, SOFT),
        Design("traditional", OUT, 3, {"claws": 2, "cast": 1}, {"round": 2, "square": 1}, {("slab", "stone"): 1, ("slab", "metal"): 1, **SLATS},
               {"metal": 1}, SOFT),
        Design("traditional", OUT, 3, {"square": 2, "turned": 1}, {"square": 1}, SLATS, {"wood": 3, "paint": 1}),
    ),
    triangle_suggestion=5_000, triangle_ceiling=60_000,
)

DINING = Kind(
    label="Dining table",
    sizes={"round": Size((1.05, 1.56)), "square": Size((0.90, 1.45)), "rectangular": Size((1.20, 2.90), 0.62, 0.15, 0.04),
           "oval": Size((1.50, 2.40), 0.58, 0.22, 0.05)},
    shapes={"round": 2, "square": 1, "rectangular": 4, "oval": 1.7},
    height=(0.735, 0.765), leg=1.0, sitter=CHAIR, persons=(4, 10), lean=25.0,
    designs=(
        Design("bistro", IN, 4, {"twin": 3, "cast": 1, "claws": 1}, {"rectangular": 1, "round": 1, "oval": 1},
               {("slab", "stone"): 2, ("slab", "wood"): 3}, {"metal": 1}, {"band": 3, "bullnose": 1, "eased": 1}, {"brass": 3, "steel": 1}),
        Design("bistro", IN, 2, {"turned": 1, "tapered": 1}, {"rectangular": 2, "round": 1, "square": 1}, {("slab", "wood"): 1}, {"wood": 1}, SOFT),
        Design("bistro", OUT, 3, {"square": 2, "sled": 1, "tapered": 2}, {"rectangular": 1, "square": 1},
               {("slab", "metal"): 2, ("slats", "metal"): 2, ("slats", "wood"): 2}, {"metal": 1}, stretchers=TIED),
        Design("bistro", OUT, 3, {"twin": 3, "cast": 1, "claws": 1}, {"rectangular": 2, "round": 1},
               {("slab", "stone"): 1, ("slab", "metal"): 1, ("slats", "wood"): 1},
               {"metal": 1}, {"band": 2, "bullnose": 1, "square": 1}, {"brass": 1, "steel": 1}),
        Design("farmhouse", IN, 5, {"turned": 4, "square": 2, "tapered": 2}, {"rectangular": 3, "square": 1, "round": 1, "oval": 1},
               {("slab", "wood"): 1, ("boards", "wood"): 3}, WOODEN, {"eased": 2, "square": 1}, stretchers={"none": 3, "h": 2}),
        Design("farmhouse", IN, 5, {"trestle": 3, "claws": 1}, {"rectangular": 3, "round": 1}, WOOD, WOODEN, {"eased": 2, "square": 1}),
        Design("farmhouse", OUT, 3, {"trestle": 4, "square": 1}, {"rectangular": 1}, PLANKS, {"wood": 3, "paint": 1}, stretchers=TIED),
        Design("mid_century", IN, 5, {"splayed": 1}, {"rectangular": 2, "oval": 2, "round": 2, "square": 1}, {("slab", "wood"): 1}, {"wood": 5, "metal": 1}, SOFT),
        Design("mid_century", IN, 3, {"tulip": 1}, {"round": 2, "oval": 1}, {("slab", "stone"): 2, ("slab", "wood"): 1, ("slab", "paint"): 1},
               {"metal": 1}, {"eased": 1, "bullnose": 1}),
        Design("mid_century", OUT, 3, {"splayed": 2, "sled": 1}, {"rectangular": 2, "square": 1}, PLANKS, {"wood": 3, "metal": 1}, stretchers=TIED),
        Design("industrial", BOTH, 6, {"sled": 3, "square": 3, "trestle": 2, "splayed": 1}, {"rectangular": 4, "square": 1},
               {("slab", "wood"): 2, ("boards", "wood"): 3, ("slab", "steel"): 1}, {"metal": 3, "steel": 1}, {"square": 2, "eased": 1},
               stretchers={"none": 3, "h": 1, "ends": 1}),
        Design("industrial", BOTH, 2, {"cross": 1, "disc": 1, "twin": 1}, {"round": 1, "square": 1, "rectangular": 1}, WOOD, {"metal": 1}, {"square": 2, "band": 1}),
        Design("modern", IN, 5, {"sled": 3, "square": 3, "trestle": 1, "disc": 1, "tapered": 1}, {"rectangular": 4, "square": 1, "round": 2},
               {("slab", "wood"): 4, ("slab", "stone"): 2, ("slab", "glass"): 1, ("slab", "paint"): 1}, {"metal": 3, "steel": 1},
               {"square": 2, "eased": 1}),
        Design("modern", IN, 3, {"square": 2, "tapered": 1, "splayed": 1}, {"rectangular": 3, "round": 1, "oval": 1}, {("slab", "wood"): 1}, {"wood": 3, "paint": 1},
               {"square": 1, "eased": 1}),
        Design("modern", OUT, 5, {"square": 2, "sled": 2, "tapered": 1, "trestle": 1}, {"rectangular": 3, "square": 1},
               {("slats", "metal"): 1, ("slats", "wood"): 1, ("slab", "concrete"): 1, ("slab", "metal"): 1, ("boards", "wood"): 1}, {"metal": 1},
               stretchers={"none": 3, "h": 1, "ends": 1}),
        Design("traditional", IN, 4, {"turned": 3, "tapered": 2}, {"rectangular": 3, "oval": 2, "round": 1, "square": 1}, {("slab", "wood"): 1},
               {"wood": 6, "paint": 1}, SOFT, stretchers={"none": 4, "h": 1}),
        Design("traditional", IN, 5, {"twin": 3, "claws": 2}, {"rectangular": 2, "oval": 2, "round": 2, "square": 1}, {("slab", "wood"): 1},
               {"wood": 6, "paint": 1}, SOFT),
        Design("traditional", OUT, 3, {"square": 2, "turned": 2, "tapered": 1}, {"rectangular": 3, "square": 1}, PLANKS, {"wood": 3, "paint": 1}, stretchers=TIED),
        Design("traditional", OUT, 2, {"claws": 1, "cast": 1}, {"round": 1}, {("slab", "stone"): 1, ("slab", "metal"): 1, **SLATS}, {"metal": 1}, SOFT),
    ),
    triangle_suggestion=6_000, triangle_ceiling=80_000,
)

BAR = Kind(
    label="Bar table",
    sizes={"round": Size((0.60, 0.92)), "square": Size((0.60, 0.92)), "rectangular": Size((1.20, 1.85), 0.50, 0.15, 0.04)},
    shapes={"round": 3, "square": 2, "rectangular": 3},
    height=(1.035, 1.08), leg=0.95, sitter=STOOL, persons=(2, 6), lean=15.0,
    designs=(
        Design("bistro", BOTH, 5, {"claws": 3, "cast": 3, "cross": 2, "disc": 1}, {"round": 3, "square": 1},
               {("slab", "stone"): 3, ("slab", "wood"): 3, ("slab", "steel"): 1}, {"metal": 1},
               {"band": 4, "bullnose": 1, "square": 1}, {"brass": 3, "steel": 1}),
        Design("bistro", BOTH, 2, {"twin": 1}, {"rectangular": 1}, {("slab", "stone"): 1, ("slab", "wood"): 2}, {"metal": 1},
               {"band": 2, "eased": 1}, {"brass": 3, "steel": 1}),
        Design("bistro", OUT, 3, {"square": 2, "sled": 1}, {"square": 1, "rectangular": 1}, {("slab", "metal"): 1, ("slats", "metal"): 2, **SLATS}, {"metal": 1}, stretchers=TIED),
        Design("farmhouse", IN, 4, {"turned": 2, "square": 2, "tapered": 2}, {"square": 1, "rectangular": 3}, WOOD, WOODEN, SOFT, stretchers={"h": 3, "none": 1}),
        Design("farmhouse", IN, 2, {"claws": 1, "cross": 1, "trestle": 2}, {"round": 1, "rectangular": 1}, WOOD, WOODEN, SOFT),
        Design("farmhouse", OUT, 3, {"square": 1, "trestle": 3}, {"square": 1, "rectangular": 2}, PLANKS, {"wood": 3, "paint": 1}, stretchers={"h": 1, "ends": 1}),
        Design("mid_century", IN, 3, {"tulip": 3, "disc": 1}, {"round": 4, "square": 1}, {("slab", "wood"): 2, ("slab", "stone"): 1, ("slab", "paint"): 1}, {"metal": 1}),
        Design("mid_century", IN, 3, {"splayed": 1}, {"square": 1, "rectangular": 3}, {("slab", "wood"): 1}, {"wood": 4, "metal": 1}, SOFT, stretchers={"h": 1, "none": 1}),
        Design("mid_century", OUT, 3, {"tulip": 1, "disc": 1, "splayed": 2}, {"round": 1, "rectangular": 1},
               {("slab", "metal"): 1, ("slats", "metal"): 1}, {"metal": 1}, stretchers={"h": 1}),
        Design("industrial", BOTH, 6, {"cross": 1, "disc": 1, "sled": 3, "square": 3, "trestle": 1}, {"round": 1, "square": 1, "rectangular": 2},
               {("slab", "wood"): 2, ("boards", "wood"): 2, ("slab", "steel"): 1}, {"metal": 3, "steel": 1}, {"square": 2, "eased": 1, "band": 1},
               stretchers={"h": 2, "none": 1}),
        Design("modern", IN, 5, {"disc": 3, "sled": 3, "square": 1, "cross": 1}, {"round": 2, "square": 1, "rectangular": 2},
               {("slab", "wood"): 3, ("slab", "stone"): 2, ("slab", "glass"): 1, ("slab", "paint"): 1}, {"metal": 2, "steel": 1}),
        Design("modern", OUT, 5, {"disc": 1, "sled": 2, "square": 2}, {"round": 1, "square": 1, "rectangular": 2},
               {("slats", "metal"): 2, ("slats", "wood"): 2, ("slab", "metal"): 1, ("slab", "concrete"): 1}, {"metal": 1}, stretchers={"h": 1, "none": 2}),
        Design("traditional", IN, 4, {"claws": 3, "turned": 2, "tapered": 1}, {"round": 2, "square": 1, "rectangular": 2}, {("slab", "wood"): 1},
               {"wood": 6, "paint": 1}, SOFT, stretchers={"h": 2, "none": 1}),
        Design("traditional", OUT, 3, {"square": 1, "turned": 1, "tapered": 1}, {"square": 1, "rectangular": 2}, PLANKS, {"wood": 3, "paint": 1}, stretchers={"h": 1, "ends": 1}),
    ),
    triangle_suggestion=6_000, triangle_ceiling=60_000,
)

KINDS: dict[str, Kind] = {"cafe": CAFE, "dining": DINING, "bar": BAR}
