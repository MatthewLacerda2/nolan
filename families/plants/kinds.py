"""The kinds of plant, each a species, as data: its measured sizes, its foliage, its colours. Pure Python. Where each number
comes from is in REFERENCES.md. A species grows by one of the recipes (recipes/), whose numbers its class holds.
"""
from collections.abc import Mapping
from dataclasses import dataclass

Range = tuple[float, float]

ENDS: tuple[str, ...] = ("clipped", "joined", "left", "right")


@dataclass(frozen=True, kw_only=True)
class Species:
    label: str
    forms: Mapping[str, float]          # what it is grown or clipped to, and the odds
    greens: tuple[str, ...]
    winter: str                         # what an evergreen's green goes towards in winter
    bark: Mapping[str, str]             # the colours of `core.vegetation.paint.furrowed`
    triangle_suggestion: int
    triangle_ceiling: int


@dataclass(frozen=True)
class Form:
    """The sizes a clipped plant is cut to."""
    width: Range                        # m; a hedge's thickness
    height: Range
    slender: Range                      # its height for its width
    shapes: tuple[str, ...]
    length: Range = (0.0, 0.0)          # a hedge's


@dataclass(frozen=True, kw_only=True)
class Clipped(Species):
    """An outline filled with sprays, dense at the skin and hollow inside."""
    sizes: Mapping[str, Form]
    spray: str                          # of shapes.SHAPES; what stands out of the outline is its "shoot"
    spray_width: Range                  # m
    apart: float                        # from spray to spray, m
    shoot_width: Range
    fresh: str                          # the green of a shoot since the last clipping
    core: float                         # how far under its skin the dark inside begins, m
    plants: float                       # from one plant of a hedge to the next, m
    stem: Range                         # the radius of a stem at the ground, for each metre of the plant's girth and height


@dataclass(frozen=True, kw_only=True)
class Loose(Species):
    """Many stems from the ground, leaves in pairs along them and a flower head on their ends."""
    spread: Range                       # m
    slender: Range                      # its height for its spread
    stems: Range                        # to a square metre of the ground under it
    stem: Range                         # the radius at the ground, m
    internode: Range                    # from pair to pair, m
    leaf: str                           # of shapes.SHAPES
    leaf_width: Range                   # m
    petiole: Range
    head: Range                         # a flower head's radius, m
    floret: Range                       # across one flower, m
    flowers: Mapping[str, tuple[str, str]]      # a bush's colour -> its two shades
    faded: tuple[str, str]              # what they turn to in autumn
    dry: str                            # and are in winter
    autumn: tuple[tuple[str, str], ...]


@dataclass(frozen=True, kw_only=True)
class Spreading(Species):
    """Long low branches from one foot, in layers, with sprays along them."""
    spread: Range                       # m
    sizes: Mapping[str, Range]          # form -> its height for its spread
    least: float                        # height, m
    mains: Range
    main: Range                         # a branch's radius at the ground, for each metre of its length
    spray: str
    spray_width: Range                  # m
    apart: float                        # from spray to spray along a branch, m


BOX_BARK = {"foot": "#5a4f40", "old": "#75684f", "pale": "#a39575", "twig": "#7a7146"}
YEW_BARK = {"foot": "#4a3326", "old": "#6b4632", "pale": "#93654a", "twig": "#5d5a35"}

BALL = Form((0.3, 0.95), (0.28, 0.95), (0.78, 1.18), ("round", "flattened", "full", "tall"))

KINDS: dict[str, Species] = {
    "boxwood": Clipped(
        label="Boxwood", forms={"ball": 4, "hedge": 3, "cone": 2, "cube": 1},
        sizes={"ball": BALL,
               "cone": Form((0.35, 0.8), (0.6, 1.5), (1.35, 2.5), ("slender", "domed", "straight")),
               "cube": Form((0.35, 0.8), (0.35, 0.85), (0.85, 1.25), ("sharp", "soft", "tapered")),
               "hedge": Form((0.3, 0.6), (0.3, 0.9), (0.7, 2.4), ("flat", "domed", "battered"), (0.5, 4.0))},
        spray="box", spray_width=(0.038, 0.05), apart=0.03, shoot_width=(0.034, 0.05), core=0.05, plants=0.3, stem=(0.008, 0.013),
        greens=("#4f6b2a", "#45632b", "#58702f", "#3f5c2c"), fresh="#748f3a", winter="#6a6a33", bark=BOX_BARK,
        triangle_suggestion=50_000, triangle_ceiling=1_500_000),
    "yew": Clipped(
        label="Yew", forms={"hedge": 4, "cone": 2, "cube": 2, "ball": 1},
        sizes={"ball": Form((0.5, 1.1), (0.45, 1.15), (0.8, 1.15), ("round", "flattened", "full")),
               "cone": Form((0.5, 0.95), (1.1, 2.2), (1.7, 2.9), ("slender", "domed", "straight")),
               "cube": Form((0.5, 1.1), (0.5, 1.2), (0.8, 1.4), ("sharp", "soft", "tapered")),
               "hedge": Form((0.45, 0.9), (0.8, 1.9), (1.2, 2.8), ("flat", "domed", "battered"), (0.6, 4.0))},
        spray="yew", spray_width=(0.04, 0.052), apart=0.034, shoot_width=(0.036, 0.046), core=0.085, plants=0.45, stem=(0.011, 0.018),
        greens=("#2c4427", "#2f4a2c", "#38502b", "#26402a"), fresh="#6d8a3c", winter="#46482a", bark=YEW_BARK,
        triangle_suggestion=175_000, triangle_ceiling=3_500_000),
    "hydrangea": Loose(
        label="Bigleaf hydrangea", forms={"mounded": 3, "upright": 2, "open": 2},
        spread=(0.9, 1.9), slender=(0.68, 1.0), stems=(17.0, 27.0), stem=(0.0055, 0.0085), internode=(0.065, 0.1),
        leaf="broad", leaf_width=(0.075, 0.115), petiole=(0.02, 0.04), head=(0.07, 0.11), floret=(0.034, 0.042),
        flowers={"blue": ("#6f8fd0", "#9a90d6"), "pink": ("#d9799f", "#e8a5b8"), "white": ("#eeeee2", "#dfe6c8"),
                 "green": ("#c9d69a", "#e6e8c4")},
        faded=("#a08a6a", "#9b6f72"), dry="#8d7452", autumn=(("#b09a3a", "#8a5a34"), ("#a8923c", "#7c4a4a"), ("#8f8a3e", "#6f4040")),
        greens=("#4c7030", "#557a36", "#44682f", "#5f7f3a"), winter="#6a6a33",
        bark={"foot": "#75664f", "old": "#927e60", "pale": "#b39e7c", "twig": "#9a8460"},
        triangle_suggestion=45_000, triangle_ceiling=600_000),
    "juniper": Spreading(
        label="Spreading juniper", forms={"arching": 2, "tiered": 3, "carpet": 2},
        spread=(1.0, 2.4), sizes={"arching": (0.5, 0.68), "tiered": (0.3, 0.45), "carpet": (0.09, 0.15)}, least=0.14,
        mains=(12, 19), main=(0.007, 0.011), spray="scale", spray_width=(0.07, 0.095), apart=0.034,
        greens=("#5f7f78", "#688a7c", "#6b8451", "#768648", "#567a66"), winter="#6f6a62",
        bark={"foot": "#4f3d31", "old": "#6e5442", "pale": "#94755c", "twig": "#7a6a45"},
        triangle_suggestion=90_000, triangle_ceiling=1_200_000),
}
