"""The kinds of tree, each a species, as data: its measured sizes, how it branches, its leaf, its
colours. Pure Python. Where each number comes from is in REFERENCES.md. The palms' are in palms/kinds.py;
`RECIPES` has every kind, and what makes it.
"""
import math
from dataclasses import dataclass, replace

from .palms.kinds import PALMS

Range = tuple[float, float]

FORMS: tuple[str, ...] = ("leader", "fork", "open_head", "vase")
SITES: tuple[str, ...] = ("street", "park")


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
    squattest: float                    # the least a crown is long, for its width
    clear: Range                        # the height under the crown: what pruning or shade has cleared, m
    first_limb: Range                   # how far over that its trunk divides, or its lowest limb leaves, m
    forms: dict[str, float]             # form -> odds
    crowns: dict[str, CrownShape]
    lean: Range                         # degrees
    one_sided: float                    # odds of a crown that leans to one side
    limb_spacing: Range                 # metres up a stem between two limbs
    limb_angle: Range                   # degrees off the stem, of the lowest and of the highest
    limb_goal: tuple[Range, Range]      # how far over where it leaves a limb ends, of what is left to the top:
    #                                     the lowest and the highest limb; a negative one hangs
    limb_reach: Range                   # and how far out, a share of the envelope: wide apart, the outline is spiky
    limb_wander: float
    pull: float                         # how strongly a line is drawn to its end from the start: a little, and it
    #                                     goes its own way first, then bends over
    arch: float                         # how far a limb or a stem may rise over its end, m
    bare_stems: float                   # how far up its crown the stems of a divided trunk carry no limb, a share
    steps: Range                        # metres between two points of a stem's line, and of a limb's: a branch
    #                                     leaves from one, so its spacing is no less
    orders: tuple[Order, Order, Order]  # branches, branchlets, twigs
    low_limbs: float                    # the load on the lowest limb, times its own wood's: more, and it is thicker
    share: float                        # the exponent of da Vinci's rule: r^share adds up at a fork
    leaf: str                           # its shape, of SHAPES in core/vegetation/leaf.py
    leaf_width: Range                   # of the blade, m
    leaf_spacing: float                 # the least metres of twig between two leaves, but in a crown with
    #                                     too few shoots (foliage.leaf_count)
    cluster: int                        # the most leaves at the end of a twig that is a spur, but in such a crown; 0: none is
    leaf_area: Range                    # over the ground under the crown
    petiole: Range                      # m
    flaking: bool                       # a bark that sheds in patches; else it is furrowed
    bark: dict[str, str]                # what of the bark -> colour
    greens: tuple[str, ...]
    autumn: tuple[tuple[str, str], ...] # what a tree's leaves turn to, and what the furthest turned do
    triangle_suggestion: int
    coarser_suggestions: tuple[int, int]        # the same at levels 1 and 2
    triangle_ceiling: int

    @property
    def middling(self) -> float:
        """The trunk that the spacings of its limbs and branches are for, m."""
        return math.sqrt(self.dbh[0] * self.dbh[1])


LONDON_PLANE = Species(
    label="London plane",
    dbh=(0.35, 0.9),
    height=Allometry(0.79063, 0.55053, 0.14),
    crown_width=Allometry(-0.29154, 0.7523, 0.19),
    crown_length=Allometry(-0.005759, 0.695841, 0.20),
    squattest=0.75,
    clear=(2.9, 4.6),
    first_limb=(0.0, 0.9),
    forms={"leader": 4, "fork": 3, "open_head": 3},
    crowns={"rounded": CrownShape((0.42, 0.52), (0.45, 0.6), (2.1, 2.5), 0.0, 0.0),
            "spreading": CrownShape((0.45, 0.6), (0.4, 0.55), (2.2, 2.8), 0.7, -0.7),
            "oval": CrownShape((0.36, 0.46), (0.5, 0.65), (1.9, 2.2), -0.7, 0.6)},
    lean=(0.0, 6.0),
    one_sided=0.45,
    limb_spacing=(0.6, 1.2),
    limb_angle=(56.0, 30.0),
    limb_goal=((0.12, 0.34), (0.12, 0.34)),
    limb_reach=(0.84, 1.08),
    limb_wander=0.2,
    pull=0.12,
    arch=1.0,
    bare_stems=0.14,
    steps=(0.5, 0.45),
    orders=(Order(0.14, (0.4, 0.75), (35.0, 60.0), 0.68, (0.5, 1.0), 0.2, 0.45, 0.4),
            Order(0.12, (0.27, 0.42), (35.0, 65.0), 0.5, (0.3, 0.65), 0.24, 0.35, 0.36),
            Order(0.1, (0.12, 0.22), (35.0, 68.0), 0.25, (0.28, 0.52), 0.2, 0.25, 0.4)),
    low_limbs=1.0,
    share=2.3,
    leaf="palmate",
    leaf_width=(0.19, 0.25),
    leaf_spacing=0.055,
    cluster=0,
    leaf_area=(2.3, 2.55),
    petiole=(0.03, 0.07),
    flaking=True,
    bark={"foot": "#6f6455", "old": "#857a66", "olive": "#8f8d6d", "pale": "#c9c3a5", "twig": "#6b5d49"},
    greens=("#5f7f35", "#557733", "#698a3c", "#4d6d30"),
    autumn=(("#b39b3c", "#8a6836"), ("#a88a3a", "#7d5b31"), ("#9c9040", "#86693a")),
    triangle_suggestion=250_000, coarser_suggestions=(82_500, 30_000),
    triangle_ceiling=1_000_000,
)

HONEY_LOCUST = Species(
    label="honey locust",
    dbh=(0.2, 0.6),
    height=Allometry(0.655, 0.55, 0.15),
    crown_width=Allometry(-0.176, 0.75, 0.2),
    crown_length=Allometry(-0.333, 0.741, 0.2),
    squattest=0.58,
    clear=(2.6, 4.2),
    first_limb=(0.0, 0.7),
    forms={"open_head": 4, "fork": 4, "leader": 2},
    crowns={"spreading": CrownShape((0.6, 0.72), (0.3, 0.45), (2.2, 2.8), 0.4, -0.4),
            "rounded": CrownShape((0.5, 0.6), (0.35, 0.5), (2.0, 2.4), 0.0, 0.0),
            "flat": CrownShape((0.7, 0.8), (0.25, 0.4), (2.6, 3.2), 0.6, -0.7)},
    lean=(0.0, 6.0),
    one_sided=0.45,
    limb_spacing=(0.45, 0.85),
    limb_angle=(60.0, 40.0),
    limb_goal=((0.15, 0.4), (0.1, 0.3)),
    limb_reach=(0.8, 1.1),
    limb_wander=0.24,
    pull=0.12,
    arch=0.8,
    bare_stems=0.2,
    steps=(0.42, 0.4),
    orders=(Order(0.2, (0.38, 0.65), (40.0, 65.0), 0.62, (0.6, 1.1), 0.2, 0.15, 0.3),
            Order(0.15, (0.26, 0.42), (40.0, 70.0), 0.5, (0.4, 0.8), 0.2, 0.05, 0.2),
            Order(0.1, (0.17, 0.3), (40.0, 70.0), 0.25, (0.28, 0.5), 0.22, 0.0, 0.3)),
    low_limbs=1.0,
    share=2.3,
    leaf="pinnate",
    leaf_width=(0.085, 0.1),
    leaf_spacing=0.022,
    cluster=0,
    leaf_area=(1.25, 1.55),
    petiole=(0.02, 0.05),
    flaking=False,
    bark={"foot": "#3d352e", "old": "#41382f", "pale": "#75685a", "twig": "#54412f"},
    greens=("#86a146", "#7c9a3f", "#90a94f", "#739139"),
    autumn=(("#d9b431", "#c4962c"), ("#dfc044", "#caa035"), ("#cfa92f", "#b58a2c")),
    triangle_suggestion=475_000, coarser_suggestions=(156_750, 57_000),
    triangle_ceiling=2_000_000,
)

PIN_OAK = Species(
    label="pin oak",
    dbh=(0.3, 0.8),
    height=Allometry(-0.496, 0.794, 0.15),
    crown_width=Allometry(-1.254, 0.9, 0.2),
    crown_length=Allometry(-1.756, 1.043, 0.2),
    squattest=0.86,
    clear=(2.6, 3.3),
    first_limb=(0.2, 0.8),
    forms={"leader": 1},
    crowns={"pyramid": CrownShape((0.12, 0.2), (0.75, 0.9), (2.0, 2.3), 0.0, 0.0),
            "steeple": CrownShape((0.1, 0.18), (0.75, 0.9), (1.8, 2.0), -0.4, 0.4),
            "broad": CrownShape((0.2, 0.3), (0.7, 0.85), (1.9, 2.2), 0.6, -0.5)},
    lean=(0.0, 2.0),
    one_sided=0.15,
    limb_spacing=(0.24, 0.42),
    limb_angle=(108.0, 42.0),
    limb_goal=((-0.28, -0.14), (0.15, 0.35)),
    limb_reach=(0.86, 1.06),
    limb_wander=0.11,
    pull=0.12,
    arch=0.5,
    bare_stems=0.14,
    steps=(0.28, 0.3),
    orders=(Order(0.14, (0.24, 0.4), (40.0, 65.0), 0.5, (0.45, 0.8), 0.14, 0.0, 0.24),
            Order(0.12, (0.2, 0.32), (40.0, 70.0), 0.45, (0.3, 0.55), 0.16, 0.0, 0.17),
            Order(0.1, (0.12, 0.2), (45.0, 75.0), 0.2, (0.2, 0.38), 0.18, 0.05, 0.3)),
    low_limbs=1.0,
    share=2.2,
    leaf="lobed",
    leaf_width=(0.09, 0.11),
    leaf_spacing=0.03,
    cluster=0,
    leaf_area=(2.2, 2.5),
    petiole=(0.02, 0.05),
    flaking=False,
    bark={"foot": "#3a3631", "old": "#3f3a35", "pale": "#706a61", "twig": "#4e4033"},
    greens=("#4a6b2c", "#42632a", "#547531", "#3c5a27"),
    autumn=(("#8c4527", "#643a24"), ("#8f3322", "#66281d"), ("#96602f", "#6b482c")),
    triangle_suggestion=275_000, coarser_suggestions=(90_750, 33_000),
    triangle_ceiling=2_000_000,
)

GINKGO = Species(
    label="ginkgo",
    dbh=(0.25, 0.65),
    height=Allometry(1.014, 0.45, 0.15),
    crown_width=Allometry(-1.201, 0.9, 0.2),
    crown_length=Allometry(0.364, 0.564, 0.2),
    squattest=1.0,
    clear=(2.4, 3.3),
    first_limb=(0.0, 0.7),
    forms={"leader": 4, "fork": 1},
    crowns={"narrow": CrownShape((0.3, 0.42), (0.5, 0.7), (1.2, 1.5), 0.0, 0.0),
            "column": CrownShape((0.4, 0.55), (0.6, 0.8), (1.7, 2.1), -0.7, 0.5),
            "cone": CrownShape((0.2, 0.3), (0.6, 0.8), (1.15, 1.4), 0.4, 0.0)},
    lean=(0.0, 3.0),
    one_sided=0.3,
    limb_spacing=(0.36, 0.7),
    limb_angle=(50.0, 28.0),
    limb_goal=((0.24, 0.44), (0.4, 0.75)),
    limb_reach=(0.7, 1.4),
    limb_wander=0.09,
    pull=0.12,
    arch=0.4,
    bare_stems=0.1,
    steps=(0.35, 0.28),
    orders=(Order(0.12, (0.15, 0.3), (32.0, 55.0), 0.3, (0.3, 0.75), 0.08, 0.35, 0.13),
            Order(0.1, (0.11, 0.18), (40.0, 62.0), 0.36, (0.28, 0.55), 0.08, 0.25, 0.055),
            Order(0.06, (0.04, 0.065), (60.0, 90.0), 0.0, (0.02, 0.045), 0.0, 0.0, 0.4)),
    low_limbs=1.0,
    share=2.2,
    leaf="fan",
    leaf_width=(0.08, 0.1),
    leaf_spacing=0.03,
    cluster=6,
    leaf_area=(2.2, 2.6),
    petiole=(0.04, 0.07),
    flaking=False,
    bark={"foot": "#4d463c", "old": "#544c40", "pale": "#8d8272", "twig": "#6e604f"},
    greens=("#7a9a3e", "#6f9038", "#86a348", "#668634"),
    autumn=(("#e6c32c", "#d4a926"), ("#ecce43", "#dcb431"), ("#dcb92e", "#c89d2a")),
    triangle_suggestion=300_000, coarser_suggestions=(99_000, 36_000),
    triangle_ceiling=1_500_000,
)

AMERICAN_ELM = Species(
    label="American elm",
    dbh=(0.4, 1.1),
    height=Allometry(1.21, 0.42, 0.15),
    crown_width=Allometry(0.87, 0.5, 0.2),
    crown_length=Allometry(0.576, 0.52, 0.2),
    squattest=0.68,
    clear=(3.0, 4.6),
    first_limb=(0.0, 1.2),
    forms={"vase": 1},
    crowns={"vase": CrownShape((0.54, 0.64), (0.16, 0.26), (1.7, 2.0), 0.0, 0.0),
            "fountain": CrownShape((0.48, 0.6), (0.18, 0.28), (1.6, 1.9), 0.6, -0.2),
            "goblet": CrownShape((0.64, 0.76), (0.14, 0.24), (1.9, 2.3), -0.6, 0.6)},
    lean=(0.0, 4.0),
    one_sided=0.3,
    limb_spacing=(0.4, 0.75),
    limb_angle=(38.0, 30.0),
    limb_goal=((0.2, 0.5), (0.0, 0.25)),
    limb_reach=(0.85, 1.05),
    limb_wander=0.13,
    pull=0.04,
    arch=2.2,
    bare_stems=0.24,
    steps=(0.5, 0.42),
    orders=(Order(0.2, (0.42, 0.7), (30.0, 55.0), 0.62, (0.6, 1.1), 0.16, -0.55, 0.32),
            Order(0.12, (0.27, 0.42), (35.0, 60.0), 0.5, (0.4, 0.8), 0.16, -0.7, 0.2),
            Order(0.08, (0.15, 0.26), (40.0, 65.0), 0.25, (0.3, 0.55), 0.16, -0.6, 0.3)),
    low_limbs=1.0,
    share=2.4,
    leaf="oval",
    leaf_width=(0.065, 0.08),
    leaf_spacing=0.025,
    cluster=0,
    leaf_area=(2.2, 2.5),
    petiole=(0.004, 0.008),
    flaking=False,
    bark={"foot": "#413b34", "old": "#474038", "pale": "#7f766a", "twig": "#4f4033"},
    greens=("#4f7030", "#47682c", "#5a7b36", "#406028"),
    autumn=(("#d0b03a", "#b08a32"), ("#c6a43c", "#a07a32"), ("#d6ba48", "#b89338")),
    triangle_suggestion=550_000, coarser_suggestions=(181_500, 66_000),
    triangle_ceiling=2_500_000,
)

KINDS: dict[str, Species] = {"london_plane": LONDON_PLANE, "honey_locust": HONEY_LOCUST, "pin_oak": PIN_OAK,
                            "ginkgo": GINKGO, "american_elm": AMERICAN_ELM}

# every kind of the family -> the recipe that grows it (recipes.py)
RECIPES: dict[str, str] = {**dict.fromkeys(KINDS, "branching"), **dict.fromkeys(PALMS, "palm")}

# The same species grown in the open, where nothing shades or prunes them: lower, wider and a little shorter.
PARK: dict[str, Species] = {
    "london_plane": replace(
        LONDON_PLANE,
        low_limbs=1.8,
        height=Allometry(0.741, 0.55053, 0.14),
        crown_width=Allometry(-0.178, 0.7523, 0.19),
        crown_length=Allometry(0.2, 0.655, 0.20),
        clear=(1.7, 2.9),
        crowns={"rounded": CrownShape((0.36, 0.46), (0.6, 0.75), (2.1, 2.5), 0.0, 0.0),
                "spreading": CrownShape((0.36, 0.5), (0.6, 0.75), (2.2, 2.7), 0.7, -0.7),
                "dome": CrownShape((0.26, 0.36), (0.7, 0.85), (1.9, 2.2), -0.2, 0.4)},
        limb_angle=(66.0, 30.0),
        limb_goal=((0.04, 0.24), (0.12, 0.34)),
        triangle_suggestion=275_000, coarser_suggestions=(90_750, 33_000)),
    "honey_locust": replace(
        HONEY_LOCUST,
        low_limbs=1.8,
        height=Allometry(0.575, 0.55, 0.15),
        crown_width=Allometry(0.077, 0.7, 0.2),
        crown_length=Allometry(-0.15, 0.69, 0.2),
        squattest=0.56,
        clear=(1.6, 2.6),
        crowns={"spreading": CrownShape((0.48, 0.6), (0.5, 0.65), (2.2, 2.8), 0.4, -0.4),
                "rounded": CrownShape((0.4, 0.5), (0.55, 0.7), (2.0, 2.4), 0.0, 0.0),
                "flat": CrownShape((0.6, 0.72), (0.45, 0.6), (2.6, 3.2), 0.6, -0.7)},
        limb_angle=(68.0, 40.0),
        limb_goal=((0.06, 0.3), (0.1, 0.3))),
    "pin_oak": replace(
        PIN_OAK,
        low_limbs=1.8,
        crown_width=Allometry(-1.124, 0.9, 0.2),
        crown_length=Allometry(-0.9, 0.88, 0.2),
        clear=(0.4, 1.1),
        first_limb=(0.8, 1.2),
        crowns={"pyramid": CrownShape((0.08, 0.15), (0.85, 0.95), (2.0, 2.3), 0.0, 0.0),
                "steeple": CrownShape((0.06, 0.13), (0.85, 0.95), (1.8, 2.0), -0.4, 0.4),
                "broad": CrownShape((0.14, 0.24), (0.8, 0.95), (1.9, 2.2), 0.6, -0.5)},
        limb_goal=((-0.3, -0.12), (0.15, 0.35)),
        triangle_suggestion=350_000, coarser_suggestions=(115_500, 42_000)),
    "ginkgo": replace(
        GINKGO,
        low_limbs=1.8,
        height=Allometry(0.974, 0.45, 0.15),
        crown_width=Allometry(-0.026, 0.65, 0.2),
        crown_length=Allometry(0.6, 0.52, 0.2),
        squattest=0.85,
        clear=(1.2, 2.2),
        forms={"leader": 3, "fork": 2},
        crowns={"broad": CrownShape((0.26, 0.38), (0.6, 0.8), (1.6, 2.0), 0.4, -0.3),
                "column": CrownShape((0.34, 0.48), (0.7, 0.85), (1.8, 2.2), -0.4, 0.5),
                "cone": CrownShape((0.14, 0.24), (0.7, 0.9), (1.2, 1.5), 0.2, 0.0)},
        limb_angle=(60.0, 30.0),
        limb_goal=((0.16, 0.38), (0.35, 0.7)),
        triangle_suggestion=425_000, coarser_suggestions=(140_250, 51_000)),
    "american_elm": replace(
        AMERICAN_ELM,
        low_limbs=2.8,
        height=Allometry(1.13, 0.42, 0.15),
        crown_width=Allometry(0.95, 0.5, 0.2),
        crown_length=Allometry(0.73, 0.48, 0.2),
        squattest=0.64,
        clear=(1.8, 3.0),
        first_limb=(0.0, 0.9),
        crowns={"vase": CrownShape((0.48, 0.58), (0.26, 0.38), (1.7, 2.0), 0.0, 0.0),
                "fountain": CrownShape((0.42, 0.54), (0.28, 0.42), (1.6, 1.9), 0.6, -0.2),
                "goblet": CrownShape((0.56, 0.68), (0.22, 0.34), (1.9, 2.3), -0.6, 0.6)},
        limb_angle=(44.0, 30.0),
        bare_stems=0.2),
}
