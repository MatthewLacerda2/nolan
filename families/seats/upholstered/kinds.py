"""The sofas and the armchairs as data: their builds, designs, odds and ranges. Pure Python. Where the numbers come from is in
../REFERENCES.md.

A **build** is how one holds together: `padded`, a body of base, arms and back covered in cloth; `tub`, one shell that runs
round from arm to arm; `wicker`, a padded one's body woven, with loose cushions; and the framed ones, open frames with loose cushions:
`joined` and `tube`, a chair's or a bench's (`../recipes/`) made wide and low, and `lounge`, `bars` and `platform` (`garden.py`).
"""
from dataclasses import dataclass, field, replace

from ..kinds import Odds, Range

ARMS: tuple[str, ...] = ("track", "rolled", "sloped", "flared", "open", "flat", "shell", "none")
BACKS: tuple[str, ...] = ("loose", "tight", "tufted", "channelled", "camel", "wing")
SEATS: tuple[str, ...] = ("one", "each", "two_over_three")
BASES: tuple[str, ...] = ("round", "tapered", "square", "bun", "rod", "plinth", "skirt", "frame")
CORNERS: tuple[str, ...] = ("none", "left", "right")


@dataclass(frozen=True)
class Body:
    """The sizes of one build, m and degrees."""

    share: Range                # one person's width of the seat
    depth: Range                # of the seat, from its front to what one leans on
    seat: Range                 # the height of its top
    height: Range               # overall
    arm: Range                  # the arms' height over the floor
    lean: Range
    cushion: Range              # how thick a seat cushion is
    loose: Range = (0.13, 0.18)         # and a back cushion
    thick: Range = (0.13, 0.18)         # the body of the back
    legs: Range = (0.10, 0.16)          # how high the body stands


@dataclass(frozen=True)
class Look:
    """A build in one style at one place, and what goes together there."""

    style: str
    places: tuple[str, ...]
    build: str
    odds: float
    arms: Odds
    backs: Odds
    seats: Odds
    bases: Odds
    covers: Odds
    frames: Odds = field(default_factory=lambda: {"wood": 1})   # what its legs or its frame are of
    corner: float = 0.0                         # the odds of a corner sofa, where the kind has them
    piped: float = 0.4                          # of a cord along the seams
    contrast: float = 0.15                      # and that it is of another colour
    sizes: dict[str, Range] = field(default_factory=dict)       # where it differs from its build: field -> range
    legs: Odds = field(default_factory=dict)        # of a framed one: its legs, and the filling of its back, as ../kinds.py names
    #                                                 them, or `cords` strung up it and `lines` of them across
    fills: Odds = field(default_factory=dict)


@dataclass(frozen=True)
class SoftKind:
    label: str
    bodies: dict[str, Body]
    looks: tuple[Look, ...]
    persons: Odds                               # how many it seats
    corner_persons: Odds                        # and as a corner; empty where the kind has none
    spans: dict[str, Range]                     # the measured sizes it is held to
    triangle_suggestion: int
    coarser_suggestions: tuple[int, ...]    # the same at levels 1 and 2
    triangle_ceiling: int


IN, OUT = ("indoor",), ("outdoor",)
CLOTH: Odds = {"fabric": 1}
HIDE: Odds = {"leather": 3, "fabric": 1}
MOSTLY: Odds = {"fabric": 4, "leather": 1}
METAL: Odds = {"metal": 2, "steel": 1}
DANISH: dict[str, Odds] = {"legs": {"round": 2, "tapered": 2}, "fills": {"ladder": 2, "slats": 2, "spindles": 2}}
GARDEN: dict[str, Odds] = {"legs": {"square": 3, "tapered": 1}, "fills": {"slats": 3, "ladder": 2, "cross": 1}}
PIPES: dict[str, Odds] = {"legs": {"four_tube": 2, "sled": 1}, "fills": {"ladder": 2, "slats": 1, "woven": 3}}
CORDED: dict[str, Odds] = {"legs": {"four_tube": 2, "sled": 1}, "fills": {"cords": 3, "lines": 2, "ladder": 1}}
STRIPS: dict[str, Odds] = {"legs": {"sled": 3, "strap": 2}, "fills": {"slats": 3, "ladder": 2, "cords": 3, "lines": 2}}
BOARDS: dict[str, Odds] = {"legs": {"square": 3, "round": 1, "plank": 2}, "fills": {"slats": 2, "ladder": 3, "cords": 2}}
BROAD: dict[str, Odds] = {"legs": {"square": 3, "plank": 2}, "fills": {"slats": 3, "ladder": 3, "cords": 1}}


def framed(style: str, place: tuple[str, ...], build: str, odds: float, frames: Odds, made: dict[str, Odds], covers: Odds, arms: Odds | None = None) -> Look:
    """An open frame with loose cushions."""
    return Look(style, place, build, odds, arms or {"open": 1}, {"loose": 1}, {"each": 3, "one": 1}, {"frame": 1}, covers, frames, piped=0.6, **made)


def wicker(style: str, odds: float) -> Look:
    return Look(style, OUT, "wicker", odds, {"track": 4, "sloped": 2, "flared": 2, "none": 1}, {"loose": 1}, {"each": 3, "one": 1, "two_over_three": 1},
                {"square": 2, "plinth": 2, "bun": 1}, CANVAS, {"metal": 2, "wood": 1}, corner=0.4, piped=0.4)


CANVAS: Odds = {"canvas": 1}
WOODS: Odds = {"wood": 3, "paint": 1}
FLAT: Odds = {"flat": 1}
LOOPS: Odds = {"open": 4, "flat": 2, "none": 2}         # of the bent bar itself, or with a board on it
DECKS: Odds = {"none": 2, "flat": 1}
OUTDOORS = (
    framed("bistro", OUT, "tube", 1, {"metal": 1}, PIPES, CANVAS),
    framed("bistro", OUT, "bars", 1.2, {"metal": 1}, STRIPS, CANVAS, LOOPS),
    framed("bistro", OUT, "joined", 0.6, {"wood": 1}, GARDEN, CANVAS),
    framed("bistro", OUT, "platform", 0.7, {"wood": 1, "metal": 1}, BOARDS, CANVAS, DECKS),
    wicker("bistro", 1),
    framed("farmhouse", OUT, "joined", 1, WOODS, GARDEN, CANVAS),
    framed("farmhouse", OUT, "lounge", 1.3, WOODS, BROAD, CANVAS, FLAT),
    framed("farmhouse", OUT, "platform", 0.4, {"wood": 1}, BOARDS, CANVAS, DECKS),
    wicker("farmhouse", 0.7),
    framed("mid_century", OUT, "joined", 0.8, {"wood": 1}, DANISH, CANVAS),
    framed("mid_century", OUT, "tube", 0.8, {"metal": 1}, CORDED, CANVAS),
    framed("mid_century", OUT, "lounge", 0.8, {"wood": 1}, BROAD, CANVAS, FLAT),
    framed("mid_century", OUT, "platform", 0.7, {"wood": 1}, BOARDS, CANVAS, DECKS),
    wicker("mid_century", 0.5),
    framed("industrial", OUT, "tube", 0.8, METAL, PIPES, CANVAS),
    framed("industrial", OUT, "bars", 1.2, METAL, STRIPS, CANVAS, LOOPS),
    framed("industrial", OUT, "platform", 0.9, METAL, BOARDS, CANVAS, DECKS),
    framed("industrial", OUT, "lounge", 0.4, {"wood": 1}, BROAD, CANVAS, FLAT),
    framed("modern", OUT, "bars", 1, METAL, STRIPS, CANVAS, LOOPS),
    framed("modern", OUT, "platform", 1.1, {"wood": 2, "metal": 1}, BOARDS, CANVAS, DECKS),
    framed("modern", OUT, "tube", 0.5, {"metal": 1}, CORDED, CANVAS),
    framed("modern", OUT, "lounge", 0.7, {"wood": 1}, BROAD, CANVAS, FLAT),
    wicker("modern", 1),
    framed("traditional", OUT, "joined", 1, WOODS, GARDEN, CANVAS),
    framed("traditional", OUT, "lounge", 1, WOODS, BROAD, CANVAS, FLAT),
    wicker("traditional", 1.2),
)
FRAME = Body((0.58, 0.64), (0.52, 0.57), (0.42, 0.455), (0.76, 0.86), (0.57, 0.635), (14.0, 19.0), (0.12, 0.145), (0.12, 0.16))
DECK = Body((0.58, 0.64), (0.53, 0.60), (0.415, 0.44), (0.68, 0.78), (0.52, 0.58), (12.0, 18.0), (0.13, 0.155), (0.12, 0.16))
WICKER = Body((0.57, 0.64), (0.52, 0.58), (0.42, 0.465), (0.72, 0.84), (0.56, 0.65), (8.0, 14.0), (0.13, 0.17), (0.13, 0.17), (0.07, 0.11), (0.03, 0.09))
FRAMED: dict[str, Body] = {"joined": FRAME, "tube": FRAME, "lounge": FRAME, "bars": FRAME, "platform": DECK, "wicker": WICKER}
LOW: dict[str, Range] = {"height": (0.71, 0.80), "seat": (0.41, 0.45), "arm": (0.55, 0.61)}

SOFA = SoftKind(
    label="Sofa",
    bodies={
        "padded": Body((0.57, 0.66), (0.53, 0.60), (0.43, 0.49), (0.80, 0.92), (0.58, 0.66), (8.0, 14.0), (0.13, 0.17), thick=(0.13, 0.165)),
        **FRAMED,
    },
    looks=(
        Look("bistro", IN, "padded", 1, {"none": 1, "flared": 2, "rolled": 2, "sloped": 1}, {"channelled": 3, "tufted": 2, "tight": 2}, {"one": 1, "each": 1},
             {"round": 1, "plinth": 1, "bun": 1}, HIDE, {"wood": 2, "metal": 1}, sizes={"cushion": (0.11, 0.14)}),
        Look("farmhouse", IN, "padded", 2, {"rolled": 3, "sloped": 1, "track": 1}, {"loose": 4, "camel": 1}, {"each": 3, "two_over_three": 2, "one": 1},
             {"skirt": 3, "bun": 2, "tapered": 1}, CLOTH, piped=0.6),
        Look("mid_century", IN, "padded", 2, {"track": 3, "sloped": 2, "none": 1}, {"tight": 2, "loose": 2, "tufted": 2},
             {"one": 2, "each": 2}, {"round": 3, "tapered": 1, "rod": 1}, MOSTLY, sizes={**LOW, "legs": (0.14, 0.19)}),
        framed("mid_century", IN, "joined", 0.8, {"wood": 1}, DANISH, MOSTLY),
        Look("industrial", IN, "padded", 2, {"track": 2, "rolled": 1}, {"loose": 2, "tufted": 2}, {"each": 2, "two_over_three": 1},
             {"square": 1, "rod": 2, "plinth": 1}, HIDE, {"metal": 3, "wood": 1}, corner=0.3),
        Look("modern", IN, "padded", 3, {"track": 4, "none": 1, "flared": 1}, {"loose": 4, "tight": 1, "channelled": 1},
             {"each": 2, "one": 2, "two_over_three": 1}, {"plinth": 3, "rod": 2, "square": 1}, MOSTLY, {"metal": 2, "steel": 1, "wood": 1},
             corner=0.6, piped=0.2, sizes={**LOW, "depth": (0.56, 0.60)}),
        Look("traditional", IN, "padded", 3, {"rolled": 4, "flared": 1}, {"camel": 3, "tufted": 3, "loose": 2}, {"each": 2, "one": 1},
             {"bun": 3, "tapered": 2, "skirt": 2}, {"fabric": 2, "leather": 1}, piped=0.75, contrast=0.25),
        *OUTDOORS,
    ),
    persons={2: 3, 3: 4, 4: 1},
    corner_persons={4: 1, 5: 1},
    spans={"seat height": (0.40, 0.53), "seat depth": (0.48, 0.71), "height": (0.67, 0.99), "width over all": (1.18, 3.05),
           "depth over all": (0.72, 1.08), "arm height": (0.51, 0.89), "back angle": (5.0, 20.0)},
    triangle_suggestion=22_000,
    coarser_suggestions=(6_100, 1_700),
    triangle_ceiling=150_000,
)


def one_seat(look: Look) -> Look:
    """The same look for one person: a single cushion."""
    return replace(look, seats={"one": 1})


ARMCHAIR = SoftKind(
    label="Armchair",
    bodies={
        "padded": Body((0.52, 0.585), (0.51, 0.57), (0.42, 0.47), (0.76, 0.88), (0.56, 0.64), (9.0, 15.0), (0.12, 0.16), (0.12, 0.16), (0.11, 0.15)),
        "tub": Body((0.50, 0.57), (0.50, 0.56), (0.42, 0.46), (0.70, 0.80), (0.58, 0.68), (5.0, 8.0), (0.12, 0.15), thick=(0.08, 0.11)),
        **FRAMED, "wicker": replace(WICKER, share=(0.52, 0.57)),
    },
    looks=(
        Look("bistro", IN, "tub", 2, {"shell": 1}, {"tight": 1, "channelled": 2}, {"one": 1}, {"round": 2, "plinth": 1, "tapered": 1}, HIDE,
             {"wood": 2, "metal": 1}),
        Look("farmhouse", IN, "padded", 2, {"rolled": 3, "sloped": 2}, {"loose": 2, "tight": 1, "wing": 2}, {"one": 1},
             {"skirt": 2, "bun": 2, "tapered": 1}, CLOTH, piped=0.6),
        one_seat(framed("farmhouse", IN, "joined", 0.7, {"wood": 2, "paint": 1}, GARDEN, CLOTH)),
        Look("mid_century", IN, "padded", 1.5, {"track": 1, "sloped": 2, "none": 1}, {"tight": 2, "tufted": 2, "loose": 1, "wing": 1}, {"one": 1},
             {"round": 3, "tapered": 1, "rod": 1}, MOSTLY, sizes={"legs": (0.15, 0.20)}),
        one_seat(framed("mid_century", IN, "joined", 1.5, {"wood": 1}, DANISH, MOSTLY)),
        Look("mid_century", IN, "tub", 1, {"shell": 1}, {"tight": 2, "channelled": 1}, {"one": 1}, {"round": 2, "tapered": 1}, MOSTLY),
        Look("industrial", IN, "padded", 2, {"track": 2, "rolled": 2}, {"loose": 1, "tufted": 2}, {"one": 1},
             {"square": 1, "rod": 1, "bun": 1}, HIDE, {"metal": 2, "wood": 1}),
        one_seat(framed("industrial", IN, "tube", 1, METAL, {**PIPES, "fills": {"ladder": 1, "slats": 1}}, HIDE)),
        Look("modern", IN, "padded", 2, {"track": 3, "none": 2, "flared": 1}, {"tight": 2, "loose": 2, "channelled": 1}, {"one": 1},
             {"plinth": 2, "rod": 2, "square": 1}, MOSTLY, {"metal": 2, "steel": 1, "wood": 1}, piped=0.2),
        Look("modern", IN, "tub", 2, {"shell": 1}, {"tight": 2, "channelled": 1}, {"one": 1}, {"plinth": 2, "rod": 1, "round": 1}, MOSTLY,
             {"metal": 1, "wood": 1}, piped=0.2),
        Look("traditional", IN, "padded", 3, {"rolled": 3, "flared": 1}, {"wing": 4, "tufted": 2, "loose": 1, "camel": 1}, {"one": 1},
             {"bun": 3, "tapered": 2, "skirt": 1}, {"fabric": 2, "leather": 1}, piped=0.75, contrast=0.25),
        *(one_seat(look) for look in OUTDOORS),
    ),
    persons={1: 1},
    corner_persons={},
    spans={"seat height": (0.40, 0.51), "seat depth": (0.45, 0.63), "height": (0.67, 1.15), "width over all": (0.58, 1.02),
           "depth over all": (0.64, 1.04), "arm height": (0.51, 0.84), "back angle": (4.0, 20.0)},
    triangle_suggestion=12_000,
    coarser_suggestions=(6_700, 2_600),
    triangle_ceiling=100_000,
)

SOFT_KINDS: dict[str, SoftKind] = {"sofa": SOFA, "armchair": ARMCHAIR}
WINGS: Range = (0.96, 1.10)         # how high a wing chair is, m
EDGE_ROLL: Range = (0.068, 0.092)   # the radius of a rolled arm's roll
ARM_WIDE: dict[str, Range] = {"track": (0.09, 0.19), "sloped": (0.08, 0.13), "flared": (0.09, 0.13), "rolled": (0.10, 0.13),
                              "open": (0.0, 0.0), "flat": (0.10, 0.155), "shell": (0.0, 0.0), "none": (0.0, 0.0)}
