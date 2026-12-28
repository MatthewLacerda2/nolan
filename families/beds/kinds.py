"""The beds as data: mattress sizes, frames, looks, odds and ranges. Pure Python. Where the numbers come from is in REFERENCES.md.

A **frame** is how a bed holds together, with a recipe each in `frames.py`. A **look** is a frame in one style, and what goes
together there: the headboards, footboards, feet and surfaces that the seed picks from. A new look is a new row.
"""
from dataclasses import dataclass, field

Range = tuple[float, float]
Odds = dict[str, float]

# width and length, m: the standard sizes of the American market
SIZES: dict[str, tuple[float, float]] = {
    "twin": (0.965, 1.905), "twin_xl": (0.965, 2.03), "full": (1.37, 1.905), "queen": (1.525, 2.03), "king": (1.93, 2.03),
}
FRAMES: tuple[str, ...] = ("slatted", "metal", "platform", "upholstered", "box", "storage", "sleigh", "poster")
HEADBOARDS: tuple[str, ...] = ("panel", "planks", "slats", "spindles", "arched", "cane", "bars", "scrolls", "shelved", "tight", "tufted", "channelled",
                               "winged", "sleigh", "none")
PADDED: frozenset[str] = frozenset({"tight", "tufted", "channelled", "winged"})
FOOTBOARDS: tuple[str, ...] = ("none", "low", "high")
BEDDINGS: tuple[str, ...] = ("made", "bare")
COVERS: tuple[str, ...] = ("duvet", "folded", "blanket", "coverlet")
FEET: tuple[str, ...] = ("square", "tapered", "round", "turned", "tube", "rod", "plinth", "bun", "skirt", "pencil")


@dataclass(frozen=True)
class Frame:
    """The sizes of one frame, m."""

    deck: Range                 # how high the mattress, or the box spring under it, lies over the floor
    rail: Range                 # how tall its side rails are
    past: Range                 # how thick they are, or how far a platform goes past the mattress
    post: Range                 # how thick its posts or its feet are
    lip: Range = (0.02, 0.045)  # how far a rail stands over the slats
    sprung: float = 0.0         # the odds of a box spring


BODIES: dict[str, Frame] = {
    "slatted": Frame((0.25, 0.35), (0.13, 0.19), (0.024, 0.034), (0.055, 0.085), sprung=0.25),
    "metal": Frame((0.28, 0.36), (0.045, 0.055), (0.018, 0.022), (0.036, 0.048), (0.012, 0.022), sprung=0.4),
    "platform": Frame((0.20, 0.31), (0.06, 0.12), (0.010, 0.16), (0.038, 0.06)),
    "upholstered": Frame((0.23, 0.32), (0.20, 0.27), (0.045, 0.060), (0.045, 0.06), (0.03, 0.06)),
    "box": Frame((0.31, 0.41), (0.20, 0.28), (0.004, 0.012), (0.045, 0.065)),
    "storage": Frame((0.32, 0.42), (0.24, 0.32), (0.010, 0.020), (0.05, 0.06)),
    "sleigh": Frame((0.27, 0.36), (0.17, 0.22), (0.028, 0.036), (0.050, 0.062), sprung=0.4),
    "poster": Frame((0.32, 0.42), (0.16, 0.21), (0.028, 0.036), (0.080, 0.100), sprung=0.4),
}


@dataclass(frozen=True)
class Look:
    style: str
    frame: str
    odds: float
    heads: Odds
    feet: Odds
    surfaces: Odds
    foots: Odds = field(default_factory=lambda: {"none": 1})        # its footboard
    covers: Odds = field(default_factory=lambda: {"fabric": 1})     # what is padded about it is of


WOODS: Odds = {"wood": 3, "paint": 1}
WOOD: Odds = {"wood": 1}
OLD_IRON: Odds = {"metal": 2, "brass": 1}
TAILS: Odds = {"none": 1, "low": 1, "high": 1}
LOW_TAILS: Odds = {"none": 2, "low": 1}
MOSTLY: Odds = {"fabric": 4, "leather": 1}
LOOKS: tuple[Look, ...] = (
    Look("bistro", "metal", 2, {"bars": 2, "scrolls": 3}, {"tube": 1}, OLD_IRON, TAILS),
    Look("bistro", "slatted", 1.5, {"cane": 3, "arched": 1}, {"turned": 1, "round": 1}, WOOD, LOW_TAILS),
    Look("bistro", "upholstered", 1, {"channelled": 2, "tufted": 1}, {"round": 1, "bun": 1}, WOOD, covers=MOSTLY),
    Look("farmhouse", "slatted", 3, {"planks": 3, "panel": 2, "spindles": 2, "slats": 1, "arched": 1}, {"square": 2, "turned": 2, "tapered": 1}, WOODS, TAILS),
    Look("farmhouse", "metal", 1, {"bars": 2, "scrolls": 1}, {"tube": 1}, OLD_IRON, TAILS),
    Look("farmhouse", "box", 1, {"none": 1, "tight": 2, "planks": 1, "spindles": 1}, {"skirt": 1}, WOODS),
    Look("farmhouse", "storage", 1, {"planks": 2, "panel": 2, "shelved": 1}, {"plinth": 1}, WOODS),
    Look("farmhouse", "poster", 0.8, {"planks": 1, "panel": 1, "spindles": 1}, {"square": 1, "turned": 1}, WOODS, LOW_TAILS),
    Look("mid_century", "slatted", 3, {"slats": 2, "cane": 2, "panel": 2, "spindles": 1}, {"round": 3, "tapered": 2}, WOOD, {"none": 3, "low": 1}),
    Look("mid_century", "platform", 2.5, {"panel": 2, "slats": 1, "cane": 1, "shelved": 2, "tight": 1, "none": 0.5}, {"round": 3, "tapered": 1, "rod": 1}, WOOD),
    Look("industrial", "metal", 2, {"bars": 2, "planks": 3}, {"tube": 1}, {"metal": 2, "steel": 1}, TAILS),
    Look("industrial", "platform", 2, {"planks": 2, "tight": 1, "channelled": 1, "none": 0.5}, {"rod": 2, "square": 1}, WOOD, covers={"leather": 2, "fabric": 1}),
    Look("industrial", "storage", 1, {"planks": 2, "shelved": 1}, {"plinth": 1}, WOOD),
    Look("modern", "platform", 2.5, {"panel": 2, "planks": 1, "tight": 2, "channelled": 1, "none": 1}, {"plinth": 3, "square": 1, "rod": 1}, WOODS),
    Look("modern", "upholstered", 2.5, {"tight": 2, "channelled": 2, "winged": 1, "tufted": 1}, {"square": 1, "rod": 2, "plinth": 1}, {"wood": 1, "metal": 1}, LOW_TAILS, MOSTLY),
    Look("modern", "storage", 1.5, {"panel": 2, "shelved": 2, "tight": 1, "none": 0.7}, {"plinth": 1}, WOODS),
    Look("modern", "box", 1, {"none": 1, "tight": 1, "channelled": 2}, {"rod": 1, "square": 1}, {"wood": 1, "metal": 1}),
    Look("traditional", "sleigh", 2, {"sleigh": 1}, {"square": 1}, {"wood": 5, "paint": 1}, {"low": 1, "high": 2}),
    Look("traditional", "poster", 2, {"arched": 2, "panel": 2, "spindles": 1}, {"turned": 3, "pencil": 2}, {"wood": 5, "paint": 1}, LOW_TAILS),
    Look("traditional", "slatted", 1.5, {"panel": 2, "arched": 2, "spindles": 1}, {"turned": 2, "square": 1}, {"wood": 4, "paint": 1}, TAILS),
    Look("traditional", "upholstered", 1.5, {"tufted": 2, "winged": 2, "tight": 1}, {"bun": 1, "tapered": 1}, WOOD, LOW_TAILS, MOSTLY),
    Look("traditional", "metal", 0.7, {"scrolls": 2, "bars": 1}, {"tube": 1}, {"brass": 2, "metal": 1}, TAILS),
    Look("traditional", "box", 0.8, {"tufted": 2, "arched": 1}, {"skirt": 2, "bun": 1}, WOOD),
)


@dataclass(frozen=True)
class Kind:
    label: str
    sizes: Odds                         # mattress sizes
    persons: int
    most_bays: int                      # side by side in a headboard
    widest_pillow: float                # to sleep on, m
    spans: dict[str, Range]             # the measured sizes it is held to
    triangle_suggestion: int
    coarser_suggestions: tuple[int, ...]    # the same at levels 1 and 2
    triangle_ceiling: int


KINDS: dict[str, Kind] = {
    "single": Kind("Single bed", {"twin": 3, "twin_xl": 1}, 1, 2, 0.80,
                   {"sleeping height": (0.40, 0.92), "height": (0.42, 2.14), "width": (0.96, 1.82), "length": (1.90, 2.55), "mattress thickness": (0.19, 0.36),
                    "weight": (25.0, 170.0)}, 26_000, (8_200, 5_400), 150_000),
    "double": Kind("Double bed", {"full": 1, "queen": 3, "king": 1.5}, 2, 3, 0.91,
                   {"sleeping height": (0.40, 0.92), "height": (0.42, 2.14), "width": (1.36, 2.85), "length": (1.90, 2.55), "mattress thickness": (0.19, 0.36),
                    "weight": (45.0, 310.0)}, 36_000, (12_000, 6_000), 180_000),
}

PLAIN_BOARDS: frozenset[str] = frozenset({"modern", "mid_century", "industrial"})       # styles whose platform has a board behind it, without posts
HANDLES: dict[str, str] = {"modern": "steel"}                                          # of what a drawer's handle is, by style; else of dark metal

MATTRESS: Range = (0.20, 0.34)
SPRING: Range = (0.13, 0.20)            # a box spring's height
HIGHEST = 0.86                          # the sleeping height at most: what is over it is taken off the frame
OVER: dict[str, Range] = {"low": (0.44, 0.56), "tall": (0.56, 0.80)}            # how far a headboard goes over the mattress
TALL: Odds = {"low": 1, "tall": 1.3}
FOOT_OVER: dict[str, Range] = {"low": (-0.10, 0.02), "high": (0.10, 0.24)}      # and a footboard
POSTS: Range = (1.45, 2.00)             # how high four posts are

# what the bedding is, by what covers it
COVER_ODDS: Odds = {"duvet": 3, "folded": 3, "blanket": 2, "coverlet": 2}
QUILTINGS: dict[str, Odds] = {"duvet": {"none": 3, "boxes": 2, "channels": 1}, "folded": {"none": 3, "boxes": 1}, "blanket": {"none": 1},
                              "coverlet": {"none": 1, "diamonds": 2, "boxes": 2}}
EXTRAS: dict[str, Odds] = {"duvet": {"none": 3, "throw": 1.5, "folded": 1}, "folded": {"none": 3, "throw": 1.5, "folded": 1},
                           "blanket": {"none": 1, "throw": 1, "folded": 1, "quilt": 2}, "coverlet": {"none": 2, "throw": 1.5, "folded": 1}}
LAYOUTS: Odds = {"lying": 2, "stacked": 1.5, "leaning": 2, "double": 1.5}       # of the sleeping pillows
PILLOWS: dict[str, tuple[float, float]] = {"standard": (0.66, 0.51), "queen": (0.76, 0.51), "king": (0.91, 0.51)}
MATTRESSES: Odds = {"plain": 1, "buttoned": 1, "pillow_top": 1}
