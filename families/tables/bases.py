"""What a table can be made of, as data: its bases and the forms they come in, and the classes that a kind is written with. Pure
Python. Where the numbers come from is in REFERENCES.md.

A **base** is what holds the top up, and has a recipe (`recipes/`). A **design** is a row: the bases, shapes, tops and
materials that go together in one style at one place. A **fitting** is what a desk or a coffee table has besides: drawers, a shelf.
"""
from collections.abc import Collection
from dataclasses import dataclass, field

Range = tuple[float, float]
Odds = dict[str, float]
Tops = dict[tuple[str, str], float]         # (how it is made, what it is of) -> how common


SHAPES: tuple[str, ...] = ("round", "square", "rectangular", "oval", "free", "corner")       # free: a rounded one of no name; corner: an L
STRAIGHT = ("square", "rectangular", "corner")
MAKES: tuple[str, ...] = ("slab", "boards", "slats")
METALS = ("metal", "steel")
FRAMES: tuple[str, ...] = ("wood", "paint", *METALS)       # what a base is of
MINERAL = ("stone", "concrete")             # and one that is a block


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
    least: dict[str, float] = field(default_factory=dict)       # shape -> the least width at which it leaves room to sit all round
    ties: Odds = field(default_factory=dict)            # what is between its two halves; {} where the design says, or none
    fixed: bool = False                     # each of its feet is screwed or glued so well to the top that nothing else has to tie them
    takes: dict[str, tuple[str, ...]] = field(default_factory=dict)      # fitting -> what of it goes with this base, where a kind has it
    past: dict[str, float] = field(default_factory=dict)        # shape -> how far past the top's edge it is meant to reach, from above, m; `WITHIN` it where none is told
    of_top: bool = False                    # it is of what the top is of, as one piece with it


TOPS: tuple[str, ...] = ("wood", "paint", "stone", "metal", "steel", "glass", "concrete")
EDGES: tuple[str, ...] = ("square", "eased", "bullnose", "band")
STRETCHERS: tuple[str, ...] = ("none", "h", "ends", "beam", "rod", "back")
WITHIN = 0.003          # how far inside the top's edge what carries it stays, m
FLUSH = dict.fromkeys(SHAPES, 0.0)          # of a base whose outer sides may stand right under the edge
FOUR, SIDED = ("round", "square", "rectangular", "oval"), ("square", "rectangular")
ANY, LONG = ("round", "square", "rectangular", "oval", "free"), ("rectangular",)
SOLID = (*FRAMES, *MINERAL)
FITTINGS: dict[str, tuple[str, ...]] = {    # what a table has besides -> what it comes in, first the lack of it
    "drawers": ("none", "one", "two", "three", "four", "niche"),        # under the top, four in two columns of a box; a niche is open
    "stack": ("none", "aaa", "aab", "ab", "aaaa"),  # of drawers beside the knees, from the head down: b is twice as tall as a
    "panel": ("none", "half", "full"),      # that closes a desk's rear, half way down or nearly to the floor
    "hole": ("none", "one", "two"),         # for cables
    "pigeonholes": ("none", "open", "drawers"),     # in a low row on the top; some with drawers
    "shelf": ("none", "board"),             # below the top
    "nest": ("none", "low"),                # a lower one that goes under it
}
FITS: dict[str, tuple[str, ...]] = {        # the shapes of top that a fitting goes with
    "drawers": STRAIGHT, "stack": STRAIGHT, "panel": STRAIGHT, "hole": STRAIGHT, "pigeonholes": LONG, "shelf": ANY, "nest": ("round", "square"),
}
ON_TOP = ("hole", "pigeonholes")            # and those that take a top of one slab, not of glass
CLOSED = ("drawers", "stack")               # and a top that nobody sees through: a drawer is its front alone
INSTEAD = {"hole": "pigeonholes", "shelf": "nest", "drawers": "nest"}      # what leaves no place for another
HOLES = {"hole": FITTINGS["hole"]}
UNDER = {"drawers": ("none", "one", "two", "three")}        # in the apron
ON_LEGS = {**HOLES, **UNDER, "pigeonholes": FITTINGS["pigeonholes"], "shelf": ("none", "board")}
TRAY = {**HOLES, "drawers": ("none", "one", "two", "three", "niche")}
ROUND_LEGS = {"round": 1.10}                # four legs under a smaller round one leave no room for a seat between them

BASES: dict[str, Base] = {
    "turned": Base("legs", FOUR, MAKES, {"baluster": Form(3), "bamboo": Form(1), "ringed": Form(2)}, least=ROUND_LEGS, takes=ON_LEGS, past=FLUSH),
    "square": Base("legs", FOUR, MAKES, least=ROUND_LEGS, takes={**ON_LEGS, "panel": ("none", "half"), "nest": FITTINGS["nest"]}, past=FLUSH),
    "tapered": Base("legs", FOUR, MAKES, least=ROUND_LEGS, takes={**ON_LEGS, "panel": ("none", "half"), "nest": FITTINGS["nest"]}, past=FLUSH),
    "splayed": Base("legs", FOUR, MAKES, least=ROUND_LEGS, takes={**HOLES, "pigeonholes": FITTINGS["pigeonholes"], "shelf": ("none", "board")}),
    "disc": Base("pedestal", ("round", "square"), MAKES, OF_METAL, longest=1.3, takes={"nest": FITTINGS["nest"]}),
    "cast": Base("pedestal", ("round", "square"), MAKES, OF_METAL, longest=1.5),
    "cross": Base("pedestal", ("round", "square"), MAKES),
    "claws": Base("pedestal", ("round", "square"), MAKES, {"four": Form()}),
    "tulip": Base("pedestal", ("round", "square", "oval"), ("slab",), OF_METAL),
    "twin": Base("pedestal", ("rectangular", "oval"), MAKES, {"cross": Form(2), "claws": Form(3), "cast": Form(2, METALS)},
                 least={"rectangular": 1.5, "oval": 1.6}, ties={"none": 13, "beam": 7},
                 past={"rectangular": 0.003, "oval": 0.060}),       # the feet of each stand where an oval has turned in
    "trestle": Base("trestle", ("rectangular", "oval"), MAKES, {"post": Form(3), "pair": Form(2), "crossed": Form(3), "sawhorse": Form(2)},
                    least={"rectangular": 1.4, "oval": 1.6}, ties={"beam": 2, "rod": 1}),       # untied, its two ends would rack
    "sled": Base("sled", SIDED, MAKES, {
        "tube": Form(2, METALS, makes=("slab",)),       # bent too loosely to reach the outermost board
        "flat": Form(2, METALS), "railed": Form(2, METALS), "barred": Form(2, METALS),
        "spread": Form(2, METALS, ("rectangular",)), "tucked": Form(2, METALS, ("rectangular",))},
        least={"square": 0.75, "rectangular": 1.46}, ties={"none": 1, "beam": 1}, past=FLUSH),
    "folding": Base("folding", ("round", "square"), ("slab", "slats"), {"plain": Form(), "looped": Form()}, least={"square": 0.70},
                    past={"round": 0.075}),            # its legs cross in a square, whose corners a round top does not cover
    # for one who sits at the front, their feet before what ties the two ends
    "horses": Base("trestle", LONG, MAKES, {"pair": Form(2), "crossed": Form(2), "sawhorse": Form(3)}, ties={"back": 1}, takes=HOLES),
    "loop": Base("sled", SIDED, MAKES, {"tube": Form(2, METALS, makes=("slab",)), "flat": Form(2, METALS), "railed": Form(2, METALS), "tucked": Form(1, METALS, LONG),
                                      "spread": Form(1, METALS, LONG)}, takes={**HOLES, "shelf": FITTINGS["shelf"]}, past=FLUSH),
    "lift": Base("lift", LONG, ("slab",), {"plain": Form(2, METALS), "arched": Form(1, METALS)}, takes={**HOLES, "panel": ("none", "half")}),
    "panels": Base("ends", ("rectangular", "corner"), ("slab",), {"boards": Form(of=("wood", "paint"))},
                   takes={**TRAY, "panel": ("half", "full"), "pigeonholes": FITTINGS["pigeonholes"]}, past=FLUSH),
    "cases": Base("ends", ("rectangular", "corner"), ("slab",), {"pair": Form(3, shapes=LONG), "board": Form(2), "posts": Form(2)},
                  takes={**TRAY, "panel": ("half", "full"), "stack": FITTINGS["stack"][1:], "pigeonholes": FITTINGS["pigeonholes"]}, past=FLUSH),
    "posts": Base("ends", ("corner",), ("slab",), OF_METAL, takes={**HOLES, "panel": ("none", "half")}, past=FLUSH),
    # legs that are screwed under the top or under a tray with drawers
    "pegs": Base("pegs", ANY, ("slab",), {"peg": Form(2, ("wood",)), "hairpin": Form(3, METALS)}, fixed=True, takes={**TRAY, "nest": FITTINGS["nest"]}),
    # low ones, that stand on the floor with a broad foot
    "drum": Base("block", ("round", "oval", "square", "free"), ("slab",), {"smooth": Form(2, SOLID), "reeded": Form(3, ("wood", "paint")), "slatted": Form(2, ("wood", "paint")),
                                                                        "waisted": Form(2, METALS, ("round",))}, takes={"nest": FITTINGS["nest"]}),
    "plinth": Base("block", ANY, ("slab",), {"block": Form(2, SOLID), "stepped": Form(2, SOLID), "pair": Form(2, SOLID, ("rectangular", "oval"))}),
    "fins": Base("fins", ANY, ("slab",), {"cross": Form(3, SOLID), "three": Form(1, ("wood", "paint", "metal"), ("round",))}),
    "box": Base("box", ("rectangular", "square"), ("slab",), {"bays": Form(of=("wood", "paint"))}, takes={"drawers": ("one", "two", "four", "niche")}, past=FLUSH),
    "waterfall": Base("waterfall", ("rectangular", "square"), ("slab",), {"sides": Form(of=("wood", "paint"))}, fixed=True, takes={"shelf": FITTINGS["shelf"]},
                      past=FLUSH, of_top=True),
}
BOARDED = ("ends", "box", "waterfall")      # the recipes whose boards may stand right under the edge of the top
LEANING = ("spread", "tucked")              # sleds whose frames have their feet further out than their heads, or further in


def forms_for(base: str, frame: str, shape: str, make: str) -> Odds:
    """The forms a base has of one material under such a top, and their odds: none where it is not made of it."""
    return {name: f.odds for name, f in BASES[base].forms.items() if frame in f.of and shape in f.shapes and make in f.makes}


def offered(name: str, base: str, shape: str, top: tuple[str, str], kind: "Kind", design: "Design") -> Odds:
    """What a fitting may be on such a table of a design, and the odds of each."""
    takes = BASES[base].takes.get(name, ("none",))
    if name == "nest" and top[1] in METALS:         # the lower one would be so light that who leans on it tips it
        takes = ("none",)
    if name in design.less or shape not in FITS[name] or name in ON_TOP and (top[0] != "slab" or top[1] == "glass") or name in CLOSED and top[0] == "slats":
        takes = ("none",)
    odds = kind.fittings.get(name, {})
    return {t: odds[t] for t in takes if odds.get(t)} or {"none": 1}


def least_width(base: str, shape: str, kind: "Kind") -> float:
    """The least width at which such a base leaves room between its legs for those who sit round the table; 0 where one sits, or nobody."""
    return BASES[base].least.get(shape, 0.0) if kind.persons[1] > 1 else 0.0


def fits(base: str, shape: str, top: tuple[str, str], kind: "Kind", frames: Collection[str]) -> bool:
    """Whether a base of one of these materials holds such a top of a kind. The rails of four legs reach every board of a top with straight sides only."""
    row, (make, surface) = BASES[base], top
    if shape not in row.shapes or make not in row.makes or not any(forms_for(base, f, shape, make) for f in frames):
        return False
    if make != "slab" and (shape in ("oval", "free") or shape == "round" and row.recipe == "legs"):
        return False
    if shape not in kind.sizes or least_width(base, shape, kind) >= kind.sizes[shape].width[1]:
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
OFFICE = Sitter("chair", (0.43, 0.48), 0.110, 0.110, 0.345, 0.62, 0.015, 0.09)       # and one that turns, on a star of five arms
LEANS = 10.0            # what leans on the edge of a table that nobody sits at, kg
NOBODY = Sitter("none", (0.0, 0.0), 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)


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
    less: tuple[str, ...] = ()              # the fittings of its kind that it does without


@dataclass(frozen=True)
class Kind:
    label: str
    sizes: dict[str, Size]                  # shape -> size
    shapes: Odds                            # how common each is, over what a design says
    height: Range                           # of the top
    leg: float                              # how stout its legs are, beside a dining table's
    sitter: Sitter
    persons: Range                          # the fewest and the most who sit at it; one at a desk's front, nobody at a coffee table
    lean: float                             # what leans on its edge, kg
    designs: tuple[Design, ...]
    triangle_suggestion: int
    coarser_suggestions: tuple[int, ...]    # the same at levels 1 and 2
    triangle_ceiling: int
    fittings: dict[str, Odds] = field(default_factory=dict)        # what else it can have, and how common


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
