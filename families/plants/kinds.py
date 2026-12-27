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
        greens=("#4f6b2a", "#45632b", "#58702f", "#3f5c2c"), fresh="#86a03c", winter="#6a6a33", bark=BOX_BARK,
        triangle_suggestion=40_000, triangle_ceiling=1_000_000),
}
