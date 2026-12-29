"""The plants of a pot and the flowers of a vase, as data. Pure Python. Where each number comes from is in REFERENCES.md of the family.

Sizes hang on the opening, as a nursery sells a plant by its pot: a range "of the opening" is a share of its width (of a long one's depth), held
to what the species measures. Each species is of the class whose recipe grows it.
"""
from collections.abc import Mapping
from dataclasses import dataclass

from ..species import Range, Species

CLOSED = 0.75           # a pot closes in over its soil to so much of its opening at least; the planters of `families/vessels`, to 0.78


@dataclass(frozen=True, kw_only=True)
class Potted(Species):
    """What a plant that is sized to an opening says beside what every species does."""
    opening: Range                      # what it is drawn for by itself, m
    takes: Range                        # and what it can be asked for; of a long one, its depth. A jar whose mouth is under `narrowest` is refused all the same:
    #                                     of a species with a wide mouth, some of those near the least opening are
    mouth: float = 0.0                  # the narrowest place over the soil that it comes out of, m
    hang: float = 0.0                   # how far leaves may hang under the soil's height, outside the pot, of the opening's width
    heaped: float = 0.0                 # how far over the soil a leaf may start, of the longest one's length: a rosette's inner ones stand on the outer
    greens: tuple[str, ...] = ()        # of small leaves, and of a bunch; large leaves have `skins`
    skins: Mapping[str, tuple[tuple[str, ...], ...]]        # form or "", or a flower -> the ways it is coloured; what each colour is, its recipe says

    def narrowest(self, depth: float) -> float:
        """The least mouth it grows in, of an opening so deep, m."""
        return max(self.mouth, CLOSED * depth)


@dataclass(frozen=True, kw_only=True)
class Swords(Potted):
    """Stiff upright leaves from the soil, in a few clumps."""
    tall: Mapping[str, tuple[Range, Range]]     # form -> the longest leaf, of the opening and in m
    leaf_width: Mapping[str, Range]             # m
    leaves: Mapping[str, Range]                 # to a clump


@dataclass(frozen=True, kw_only=True)
class Stalked(Potted):
    """Large leaves on long stalks from a short stem, or up a pole."""
    tall: Range                         # its leaves' reach, of the opening
    reach: Range                        # and in m
    leaves: Range
    blade: Range                        # the largest leaf's length, m
    broad: float                        # its width, of its length


@dataclass(frozen=True, kw_only=True)
class Caned(Potted):
    """Upright woody stems with large leaves all round them."""
    tall: Range                         # of the opening
    height: Range                       # m
    outline: str
    leaf: Range                         # the length, m
    broad: Range                        # the width, of the length
    petiole: Range
    internode: Range                    # from leaf to leaf along a stem, m
    stem: Range                         # its radius for each metre of height, m
    wave: float


@dataclass(frozen=True, kw_only=True)
class Fronded(Potted):
    """A crown of long feather leaves."""
    frond: Range                        # the length, of the opening
    length: Range                       # and in m
    fronds: Range
    pinna: Range                        # half a frond's width, m
    pitch: float                        # from pinna to pinna, m


@dataclass(frozen=True, kw_only=True)
class Rosettes(Potted):
    """Thick leaves in a spiral, one rosette or several."""
    leaves: Range
    broad: Range                        # a leaf's width, of its length
    largest: float                      # a rosette's radius, m


@dataclass(frozen=True, kw_only=True)
class Standard(Potted):
    """A little tree: a bare trunk and a round head of small leaves."""
    trunk: Range                        # its height, m
    head: Range                         # the head's width, of the opening
    across: Range                       # and in m
    spray: str
    spray_width: Range


@dataclass(frozen=True, kw_only=True)
class Bunch(Potted):
    """Cut flowers in a vase. `forms` are what is in it."""
    over: Range                         # how far they stand over the mouth, of the vase's depth
    height: Range                       # and in m


GREEN_BARK = {"foot": "#5b4a36", "old": "#6d5a42", "pale": "#8b775a", "twig": "#5e7340"}
FIG_BARK = {"foot": "#5d5347", "old": "#76695a", "pale": "#a09382", "twig": "#7b7350"}
OLIVE_BARK = {"foot": "#6a6257", "old": "#7d7566", "pale": "#a9a08d", "twig": "#8d8b70"}

POTTED: dict[str, Potted] = {
    "snake_plant": Swords(
        label="Snake plant", forms={"sword": 5, "nest": 2, "spear": 2}, opening=(0.12, 0.32), takes=(0.1, 0.6), mouth=0.09,
        tall={"sword": ((2.0, 4.2), (0.3, 1.1)), "nest": ((0.75, 1.25), (0.13, 0.24)), "spear": ((2.0, 4.0), (0.3, 1.0))},
        leaf_width={"sword": (0.045, 0.07), "nest": (0.055, 0.075), "spear": (0.018, 0.026)},
        leaves={"sword": (4, 7), "nest": (9, 14), "spear": (4, 8)},
        # the middle, its bands, the margin
        skins={"": (("#4a6a45", "#2a4530", "#c9b858"), ("#4c6c4a", "#2c4631", "#4c6c4a"), ("#8fa58c", "#7d957c", "#4e6d50"),
                    ("#335239", "#25402c", "#335239")), "spear": (("#5a7a58", "#3a5a40", "#5a7a58"), ("#6b8468", "#4b6a4f", "#6b8468"))},
        bark=GREEN_BARK, triangle_suggestion=9_000, coarser_suggestions=(2_800, 1_200), triangle_ceiling=450_000),
    "monstera": Stalked(
        label="Monstera", forms={"bushy": 4, "spreading": 2, "pole": 3}, opening=(0.2, 0.42), takes=(0.16, 0.6), mouth=0.12, hang=0.25,
        tall=(2.1, 3.4), reach=(0.45, 1.5), leaves=(9, 17), blade=(0.2, 0.5), broad=0.9,
        skins={"": (("#2f5a2c", "#8aa765"), ("#356332", "#93ad6a"), ("#2b5230", "#7d9d62"))},
        bark=GREEN_BARK, triangle_suggestion=6_000, coarser_suggestions=(2_700, 1_200), triangle_ceiling=150_000),
    "rubber_plant": Caned(
        label="Rubber plant", forms={"single": 3, "cluster": 4, "branched": 2}, opening=(0.18, 0.4), takes=(0.14, 0.6), mouth=0.11,
        tall=(3.2, 5.6), height=(0.5, 2.0), outline="elliptic", leaf=(0.18, 0.32), broad=(0.46, 0.58), petiole=(0.03, 0.055),
        internode=(0.022, 0.038), stem=(0.0065, 0.0085), wave=0.0,
        skins={"": (("#27452a", "#7f8f56"), ("#2b2f26", "#7a4038"), ("#335433", "#93a068"))},
        bark=FIG_BARK, triangle_suggestion=8_000, coarser_suggestions=(2_400, 1_000), triangle_ceiling=200_000),
    "boston_fern": Fronded(
        label="Boston fern", forms={"mounded": 4, "weeping": 3, "upright": 2}, opening=(0.14, 0.34), takes=(0.12, 0.6), mouth=0.11, hang=0.7,
        frond=(1.8, 2.7), length=(0.3, 0.95), fronds=(56, 90), pinna=(0.028, 0.045), pitch=0.0125,
        skins={"": (("#5c8638", "#86a955"), ("#4f7a34", "#7b9f4c"), ("#699040", "#9ab963"))},
        bark=GREEN_BARK, triangle_suggestion=18_000, coarser_suggestions=(8_000, 4_500), triangle_ceiling=400_000),
    "echeveria": Rosettes(
        label="Echeveria", forms={"single": 3, "offsets": 3, "cluster": 3}, opening=(0.09, 0.22), takes=(0.06, 0.6), mouth=0.05, heaped=0.3,
        leaves=(34, 58), broad=(0.48, 0.66), largest=0.11,
        # a leaf, its tip
        skins={"": (("#8fae9c", "#b9786f"), ("#9db7a8", "#c7cfbf"), ("#7f9c78", "#a3524c"), ("#a89aa8", "#c48f9b"), ("#a5bd86", "#c98a62"))},
        bark=GREEN_BARK, triangle_suggestion=19_000, coarser_suggestions=(10_000, 4_000), triangle_ceiling=1_000_000),
    "olive": Standard(
        label="Olive standard", forms={"ball": 4, "loose": 3, "twin": 2}, opening=(0.22, 0.45), takes=(0.18, 0.6), mouth=0.14,
        trunk=(0.4, 1.0), head=(1.1, 1.6), across=(0.3, 0.8), spray="olive", spray_width=(0.062, 0.078),
        skins={}, greens=("#6c7f55", "#74855e", "#647a55"), bark=OLIVE_BARK,
        triangle_suggestion=45_000, coarser_suggestions=(24_000, 9_000), triangle_ceiling=1_200_000),
    "fiddle_leaf_fig": Caned(
        label="Fiddle-leaf fig", forms={"single": 3, "cluster": 3, "tree": 4}, opening=(0.22, 0.45), takes=(0.18, 0.6), mouth=0.14,
        tall=(3.2, 5.4), height=(0.6, 2.1), outline="fiddle", leaf=(0.22, 0.38), broad=(0.6, 0.74), petiole=(0.02, 0.045),
        internode=(0.032, 0.055), stem=(0.0065, 0.009), wave=0.16,
        skins={"": (("#3b6330", "#a9b878"), ("#446c33", "#b4c17f"), ("#345a30", "#9caf70"))},
        bark=FIG_BARK, triangle_suggestion=10_000, coarser_suggestions=(2_700, 1_200), triangle_ceiling=250_000),
    "cut_flowers": Bunch(
        label="Cut flowers", forms={"tulips": 3, "roses": 3, "daisies": 3, "eucalyptus": 2, "mixed": 5}, opening=(0.045, 0.15), takes=(0.008, 0.26),
        over=(0.75, 1.25), height=(0.1, 0.48),
        # tulips, roses, daisies: each two shades of the petal
        skins={"tulip": (("#d9433f", "#e9705c"), ("#f0c23d", "#f6da7a"), ("#e58fae", "#f4c3d2"), ("#f2efe4", "#dfe4bd"), ("#7a3f86", "#a06bb0"), ("#ec7f3a", "#f6b05e")),
               "rose": (("#b3202e", "#d24650"), ("#f1e6d8", "#f8f3ea"), ("#e7a0a8", "#f3cdcf"), ("#eab27c", "#f5d5ac"), ("#d3447a", "#e98aad")),
               "daisy": (("#f4f3ee", "#ffffff"), ("#e2648c", "#ef9bb4"), ("#f0a530", "#f7c765"), ("#d8402f", "#ea735a"), ("#f3d94e", "#f8e88c"))},
        greens=("#5d8040", "#668a48", "#557a3f"), bark=GREEN_BARK, triangle_suggestion=5_000, coarser_suggestions=(1_600, 950), triangle_ceiling=200_000),
}
