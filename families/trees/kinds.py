"""The kinds of tree, each a species, as data: its measured sizes, how it branches, its leaf, its
colours. Pure Python. Where each number comes from is in REFERENCES.md.
"""
import math
from dataclasses import dataclass

Range = tuple[float, float]

FORMS: tuple[str, ...] = ("leader", "fork", "open_head")
FOLIAGE: tuple[str, ...] = ("leafy", "bare")


@dataclass(frozen=True)
class Allometry:
    """A size that follows the trunk: exp(a + b ln d), d the diameter at breast height in cm.
    `spread` is the regression's residual error, of the size's logarithm."""

    a: float
    b: float
    spread: float

    def at(self, dbh: float, share: float = 0.0) -> float:
        """Metres, of a trunk `dbh` metres thick; `share` of the spread off the mean."""
        return math.exp(self.a + self.b * math.log(dbh * 100) + share * self.spread)


@dataclass(frozen=True)
class CrownShape:
    """The outline of a crown: how high it is widest, as a share of its length, how wide it is at its
    foot, and how full its shoulders are (2 is an ellipse)."""

    widest: Range
    foot: Range
    fullness: Range
    wider: float            # than the species' mean of the same trunk
    taller: float


@dataclass(frozen=True)
class Order:
    """How the branches of one order leave what carries them."""

    first: float            # how far along its parent the first one stands, a share of its length
    spacing: Range          # metres between two, on a tree of the median size
    angle: Range            # degrees off the parent
    length: float           # of the parent's length past where it leaves
    least: Range            # metres on top of that
    wander: float           # how crooked: a step's turn, as a share of it
    rise: float             # how much of a turn upward along the way
    step: float             # metres between two points of its line


@dataclass(frozen=True)
class Species:
    label: str
    dbh: Range                          # the trunk's diameter at breast height, m: it leads
    height: Allometry
    crown_width: Allometry
    crown_length: Allometry
    clear: Range                        # the height under the crown of a pruned street tree, m
    forms: dict[str, float]             # form -> odds
    crowns: dict[str, CrownShape]
    lean: Range                         # degrees
    one_sided: float                    # odds of a crown that leans to one side
    limb_spacing: Range                 # metres up a stem between two limbs
    limb_angle: Range                   # degrees off the stem, of the lowest and of the highest
    limb_wander: float
    orders: tuple[Order, Order, Order]  # branches, branchlets, twigs
    share: float                        # the exponent of da Vinci's rule: r^share adds up at a fork
    leaf_width: Range                   # of the blade, m
    blade: float                        # its area as the mesh has it, of its width squared
    leaf_spacing: float                 # the least metres of twig between two leaves
    leaf_area: Range                    # over the ground under the crown
    petiole: Range                      # m
    bark: dict[str, str]                # what of the bark -> colour
    greens: tuple[str, ...]
    triangle_suggestion: int
    triangle_ceiling: int


LONDON_PLANE = Species(
    label="London plane",
    dbh=(0.35, 0.9),
    height=Allometry(0.79063, 0.55053, 0.14),
    crown_width=Allometry(-0.29154, 0.7523, 0.19),
    crown_length=Allometry(-0.005759, 0.695841, 0.20),
    clear=(2.9, 4.6),
    forms={"leader": 4, "fork": 3, "open_head": 3},
    crowns={"rounded": CrownShape((0.42, 0.52), (0.45, 0.6), (2.1, 2.5), 0.0, 0.0),
            "spreading": CrownShape((0.45, 0.6), (0.4, 0.55), (2.2, 2.8), 0.7, -0.7),
            "oval": CrownShape((0.36, 0.46), (0.5, 0.65), (1.9, 2.2), -0.7, 0.6)},
    lean=(0.0, 6.0),
    one_sided=0.45,
    limb_spacing=(0.6, 1.2),
    limb_angle=(56.0, 30.0),
    limb_wander=0.2,
    orders=(Order(0.14, (0.4, 0.75), (35.0, 60.0), 0.68, (0.5, 1.0), 0.2, 0.45, 0.4),
            Order(0.12, (0.27, 0.42), (35.0, 65.0), 0.5, (0.3, 0.65), 0.24, 0.35, 0.36),
            Order(0.1, (0.12, 0.22), (35.0, 68.0), 0.25, (0.28, 0.52), 0.2, 0.25, 0.4)),
    share=2.3,
    leaf_width=(0.19, 0.25),
    blade=0.37,
    leaf_spacing=0.055,
    leaf_area=(2.1, 2.6),
    petiole=(0.03, 0.07),
    bark={"foot": "#6f6455", "old": "#857a66", "olive": "#8f8d6d", "pale": "#c9c3a5", "twig": "#6b5d49"},
    greens=("#5f7f35", "#557733", "#698a3c", "#4d6d30"),
    triangle_suggestion=240_000,
    triangle_ceiling=1_000_000,
)

KINDS: dict[str, Species] = {"london_plane": LONDON_PLANE}
