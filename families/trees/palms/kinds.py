"""The species of palm as data: their measured sizes, trunk, fronds, fruit and colours. Pure Python. Where each number comes
from is in REFERENCES.md here.
"""
from dataclasses import dataclass

Range = tuple[float, float]


@dataclass(frozen=True)
class Stance:
    """How a trunk stands: its angle off upright at the foot and at the top, degrees, and how soon it turns from one to
    the other (1 is evenly, more is sooner)."""
    foot: Range
    top: Range
    soon: Range
    drift: float = 0.0          # how far round it turns on its way up, degrees to either side


@dataclass(frozen=True)
class Crown:
    """How the fronds are held, from the newest to the oldest."""
    count: Range
    lowest: Range               # the oldest one's angle over the horizontal at its foot, degrees
    early: Range                # how soon a frond comes down to it: 1 is evenly, less is sooner
    sag: Range                  # how far an old one bends by its weight, radians; the newest half of it
    blown: float = 0.0          # how much of the crown is swept to one side by the wind


@dataclass(frozen=True)
class Trunk:
    stances: dict[str, Stance]
    stance_odds: dict[str, float]
    height: Range               # to where the fronds leave, m: it leads
    breast: Range               # its diameter at breast height, m
    flare: Range                # how many times that it is at the foot
    flare_rise: Range           # the height by which that has gone down to a third, m
    top: Range                  # its thickness at the top, a share of that at breast height
    surface: str                # what it is covered in: `ringed` with leaf scars, or in `diamonds` of cut leaf bases
    scars: Range                # from one ring to the next at the foot and at the top, m, or a diamond's height
    relief: float               # how far one stands out, m
    wild: float = 0.0           # how uneven it is


@dataclass(frozen=True)
class Feather:
    """A leaf of narrow leaflets along a rib."""
    side: tuple[int, int]       # leaflets on each side
    leaflet: Range              # the longest one's length, m
    width: Range                # and width, m
    profile: tuple[float, float, float]     # the length of the first, and of the last, of the longest; where that is
    off: tuple[float, float, float]         # degrees off the rib: the first, the middle and the last
    ranks: tuple[float, ...]    # degrees over the leaf's plane, by turns: one number is a flat leaf
    untidy: float               # degrees to either side
    sag: Range                  # how far a leaflet bends by its weight on a new frond and on an old one, radians
    hang: float                 # how far an old frond's leaflets fall from their plane, degrees
    fold: float                 # of a leaflet: its edges over its middle, of half its width; negative is a roof
    cuts: int                   # along a leaflet: 2 where it bends


@dataclass(frozen=True)
class Palmate:
    """A round leaf cut into fingers."""
    fingers: tuple[int, int]
    blade: Range                # from its middle to the longest tip, m
    spread: Range               # degrees from the first finger to the last
    split: Range                # how far out they part, of their length
    sag: Range                  # of a finger on a new leaf and on an old one, radians
    pleat: float


@dataclass(frozen=True)
class Fruit:
    form: str                   # `nuts` or `strands`
    odds: float
    bunches: Range
    each: Range                 # nuts, or strands, in one
    size: Range                 # a nut's length, or a strand's, m
    stalk: Range                # m
    colours: tuple[tuple[str, str], ...]    # the youngest bunch and the oldest


@dataclass(frozen=True)
class Palm:
    label: str
    trunk: Trunk
    crowns: dict[str, Crown]
    crown_odds: dict[str, float]
    frond: Range                # the whole length, its stalk included, m; of a fan, its stalk's alone
    stalk: Range                # the share of a frond without leaflets
    rib: tuple[float, float]    # half its width at the foot and at the end of the stalk, m
    leaf: Feather | Palmate
    clasp: float                # the height of trunk that the fronds leave from, m
    clear: float                # the least its fronds leave under them: on a short trunk the low ones are held higher, m
    torn: float                 # the most of an old frond that the wind has taken
    dead: dict[str, float]      # `none`, `few` or `skirt` -> odds
    hanging: Range              # how many `few` is
    boots: dict[str, float]     # old leaf bases that stay under the crown: `none`, `some` or `long` -> odds
    fruit: Fruit | None
    bark: dict[str, str]        # `old`, `pale`, `scar`, `foot` and `crown`, the fibre under the fronds
    greens: tuple[str, ...]
    ribs: tuple[str, ...]       # the colour of a frond's stalk
    dry: tuple[str, str]        # a dead leaf's
    spans: dict[str, Range]     # what a palm is held to (measured.py)
    triangle_suggestion: int
    coarser_suggestions: tuple[int, int]        # the same at levels 1 and 2
    triangle_ceiling: int


COCONUT = Palm(
    label="coconut palm",
    trunk=Trunk(
        stances={"upright": Stance((2.0, 9.0), (0.0, 4.0), (0.8, 1.5), 40.0),
                 "leaning": Stance((14.0, 28.0), (3.0, 10.0), (0.7, 1.3), 30.0),
                 "bowed": Stance((34.0, 56.0), (0.0, 8.0), (1.2, 2.2), 25.0),
                 "crooked": Stance((16.0, 32.0), (4.0, 12.0), (0.8, 1.4), 110.0)},
        stance_odds={"upright": 2, "leaning": 3, "bowed": 2, "crooked": 2},
        height=(5.5, 15.0), breast=(0.22, 0.32), flare=(1.5, 1.9), flare_rise=(0.35, 0.6), top=(0.68, 0.82),
        surface="ringed", scars=(0.075, 0.035), relief=0.004, wild=0.03),
    crowns={"full": Crown((28, 35), (-48.0, -28.0), (0.62, 0.82), (1.1, 1.6)),
            "open": Crown((22, 27), (-22.0, -5.0), (0.65, 0.88), (1.1, 1.6)),
            "blown": Crown((23, 31), (-35.0, -12.0), (0.62, 0.85), (1.1, 1.6), 0.75)},
    crown_odds={"full": 4, "open": 3, "blown": 2},
    frond=(4.2, 5.6), stalk=(0.2, 0.26), rib=(0.075, 0.021),
    leaf=Feather(side=(90, 112), leaflet=(0.7, 0.95), width=(0.04, 0.052), profile=(0.62, 0.3, 0.32), off=(78.0, 62.0, 22.0),
                 ranks=(6.0,), untidy=6.0, sag=(0.35, 1.5), hang=48.0, fold=-0.45, cuts=2),
    clasp=0.45, clear=2.1, torn=0.4,
    dead={"none": 3, "few": 2}, hanging=(1, 4), boots={"none": 1},
    fruit=Fruit("nuts", 0.75, (3, 8), (4, 11), (0.21, 0.28), (0.35, 0.6),
                (("#7f9a35", "#8a6a3a"), ("#b08a2c", "#94682f"), ("#8a9c3c", "#a88a3e"))),
    bark={"foot": "#5d544a", "old": "#857b6e", "pale": "#a89f91", "scar": "#5f564b", "crown": "#7a6246"},
    greens=("#58752c", "#4f6d2a", "#647f31", "#6d8434"), ribs=("#8c9444", "#a29a4a", "#7f8c3e"),
    dry=("#8a6b45", "#a68a62"),
    spans={"trunk height": (5.4, 15.1), "height": (7.5, 20.5), "trunk diameter": (0.2, 0.34), "foot / trunk": (1.35, 2.0),
           "frond": (4.0, 6.0), "fronds": (22, 35), "leaflets a side": (80, 125), "leaflet": (0.6, 1.06),
           "crown width": (6.0, 11.8), "clear height": (1.9, 14.6)},
    triangle_suggestion=70_000, coarser_suggestions=(25_000, 5_700), triangle_ceiling=350_000)

DATE = Palm(
    label="Canary Island date palm",
    trunk=Trunk(
        stances={"upright": Stance((0.0, 1.5), (0.0, 1.5), (0.8, 1.2)), "leaning": Stance((3.0, 8.0), (1.0, 5.0), (0.8, 1.4), 20.0)},
        stance_odds={"upright": 4, "leaning": 1},
        height=(4.0, 13.0), breast=(0.6, 0.95), flare=(1.1, 1.35), flare_rise=(0.25, 0.45), top=(0.92, 1.05),
        surface="diamonds", scars=(0.12, 0.17), relief=0.035, wild=0.03),
    crowns={"globe": Crown((100, 125), (-62.0, -42.0), (0.85, 1.05), (0.6, 0.95)),
            "lifted": Crown((80, 98), (-32.0, -12.0), (0.85, 1.05), (0.65, 1.0)),
            "cut": Crown((50, 78), (2.0, 24.0), (0.9, 1.1), (0.75, 1.15))},
    crown_odds={"globe": 3, "lifted": 3, "cut": 2},
    frond=(4.0, 5.4), stalk=(0.1, 0.14), rib=(0.1, 0.02),
    leaf=Feather(side=(80, 100), leaflet=(0.32, 0.42), width=(0.031, 0.04), profile=(0.22, 0.5, 0.42), off=(62.0, 48.0, 20.0),
                 ranks=(38.0, 4.0, 22.0, -16.0), untidy=7.0, sag=(0.1, 0.35), hang=10.0, fold=0.55, cuts=1),
    clasp=0.75, clear=0.3, torn=0.12,
    dead={"none": 4, "few": 1}, hanging=(3, 9), boots={"some": 1},
    fruit=Fruit("strands", 0.45, (3, 7), (26, 44), (0.3, 0.5), (0.9, 1.5),
                (("#d08a2a", "#b8641f"), ("#d9a436", "#c67a26"))),
    bark={"foot": "#5c4f42", "old": "#7d6b57", "pale": "#a08d74", "scar": "#4d4034", "crown": "#8a6a45"},
    greens=("#4c6430", "#566e36", "#46602f"), ribs=("#8f8f4a", "#a39a55"),
    dry=("#8f744c", "#ab9168"),
    spans={"trunk height": (3.9, 13.1), "height": (7.0, 19.0), "trunk diameter": (0.58, 1.0), "foot / trunk": (1.0, 1.45),
           "frond": (3.8, 6.0), "fronds": (50, 125), "leaflets a side": (78, 102), "leaflet": (0.3, 0.47),
           "crown width": (6.0, 12.0), "clear height": (0.2, 13.8)},
    triangle_suggestion=90_000, coarser_suggestions=(35_000, 10_000), triangle_ceiling=450_000)

FAN = Palm(
    label="Mexican fan palm",
    trunk=Trunk(
        stances={"upright": Stance((0.0, 2.0), (0.0, 2.0), (0.8, 1.2)),
                 "leaning": Stance((3.0, 8.0), (1.0, 5.0), (0.8, 1.4), 25.0),
                 "curved": Stance((8.0, 15.0), (-3.0, 2.0), (0.8, 1.3), 40.0)},
        stance_odds={"upright": 3, "leaning": 2, "curved": 2},
        height=(8.0, 24.0), breast=(0.28, 0.42), flare=(1.4, 1.8), flare_rise=(0.4, 0.8), top=(0.6, 0.72),
        surface="ringed", scars=(0.15, 0.09), relief=0.002, wild=0.03),
    crowns={"globe": Crown((33, 42), (-58.0, -40.0), (0.8, 1.0), (0.45, 0.8)),
            "open": Crown((26, 33), (-35.0, -12.0), (0.85, 1.1), (0.45, 0.8)),
            "tuft": Crown((26, 31), (0.0, 18.0), (0.9, 1.1), (0.4, 0.7))},
    crown_odds={"globe": 4, "open": 3, "tuft": 1},
    frond=(0.75, 1.1), stalk=(1.0, 1.0), rib=(0.04, 0.016),
    leaf=Palmate(fingers=(40, 56), blade=(0.75, 0.96), spread=(250.0, 300.0), split=(0.46, 0.58), sag=(0.3, 1.9), pleat=0.32),
    clasp=0.5, clear=2.1, torn=0.0,
    dead={"none": 3, "few": 3, "skirt": 3}, hanging=(3, 10), boots={"none": 2, "some": 2, "long": 1},
    fruit=None,
    bark={"foot": "#5f574e", "old": "#847a6d", "pale": "#978d80", "scar": "#7a7064", "crown": "#836448"},
    greens=("#58782f", "#64843a", "#4f6f2c"), ribs=("#8f9a46", "#9a8a40"),
    dry=("#8d7148", "#b09a72"),
    spans={"trunk height": (7.9, 24.1), "height": (9.0, 27.5), "trunk diameter": (0.26, 0.44), "foot / trunk": (1.2, 1.9),
           "frond": (1.4, 2.2), "fronds": (26, 42), "leaflets a side": (20, 28), "leaflet": (0.7, 1.0),
           "crown width": (2.5, 4.9), "clear height": (1.9, 23.8)},
    triangle_suggestion=35_000, coarser_suggestions=(15_000, 3_600), triangle_ceiling=250_000)

PALMS: dict[str, Palm] = {"coconut_palm": COCONUT, "date_palm": DATE, "fan_palm": FAN}
