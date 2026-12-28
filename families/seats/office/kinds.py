"""The office chairs as data: their types, looks, odds and ranges. Pure Python. Where the numbers come from is in ../REFERENCES.md.

A **type** is what one is for: `task`, a desk's; `executive`, high and padded; `conference`, low; `drafting`, high, with a ring for the feet;
`wooden`, the old oak one. A **look** is a type in one style, with what goes together there.
"""
from dataclasses import dataclass, field

from ..kinds import GRAVITY, Odds, Range

TYPES: tuple[str, ...] = ("task", "executive", "conference", "drafting", "wooden")
BACKS: tuple[str, ...] = ("mesh", "padded", "tufted", "rolls", "ribbed", "slats", "spindles", "bow", "panel")
ARMS: tuple[str, ...] = ("post", "fixed", "loop", "none")
BASES: tuple[str, ...] = ("moulded", "tubular", "cast", "wood")
SUPPORTS: tuple[str, ...] = ("bar", "yoke", "struts", "posts")      # what holds the back; `posts` stand in a wooden seat
SHAPES: tuple[str, ...] = ("square", "tapered", "broad", "waisted", "rounded", "none")
FEET: tuple[str, ...] = ("castors", "glides")
TURNED: tuple[str, ...] = ("slats", "spindles", "bow", "panel")     # the backs of a wooden one
SOLID: tuple[str, ...] = ("tufted", "rolls", "ribbed")              # and those that are on a padded body, not on a shell


@dataclass(frozen=True)
class Body:
    """The sizes of one type, m and degrees."""

    width: Range                # of the seat's cushion
    depth: Range
    seat: Range                 # the height of its top, in the middle of its travel
    travel: Range               # from its lowest to its highest
    back: Range                 # how high the back goes over the seat, without a headrest
    back_wide: Range            # over the seat's width
    lean: Range
    cushion: Range              # how thick the seat's padding is
    arm: Range                  # the arms' tops over the seat
    reach: Range                # of the base, from its middle to where a castor turns
    starts: Range = (0.045, 0.015)      # how far over the seat the back starts: on a shell or a net, and on a padded body
    foot: float = 0.004                 # how far a back stands out at its foot, where it is the least over the small, and at its top
    dip: tuple[float, float] = (0.40, 0.0)      # (how high over the seat, how far out)
    head: float = 0.007
    shelled: bool = True                # a padded back is on a shell, not on a body of its own
    thick: float = 0.062                # of such a body
    top_roll: float = 0.022             # how full the uppermost of a back's rolls is
    arm_pad: float = 0.008              # how much thicker than 24 mm an arm's pad may be
    covered_arms: bool = False          # that pad is in the leather of the seat, where it has any
    tube: float = 0.025                 # the radius of a bare column
    works: str = "plastic"              # what the mechanism is in; of metal, the column is painted as it is
    footring: Range | None = None       # how far under the seat, of one that has it


@dataclass(frozen=True)
class Look:
    type: str
    style: str
    odds: float
    backs: Odds
    arms: Odds
    bases: dict[tuple[str, str], float]         # (the star, what it is of) -> odds
    covers: Odds
    shells: Odds = field(default_factory=lambda: {"plastic": 1})        # what holds the seat and the back is of
    headrest: float = 0.0
    glides: float = 0.0
    piped: float = 0.3
    contrast: float = 0.2


MOULDED, CAST, TUBES = ("moulded", "plastic"), ("cast", "steel"), ("tubular", "steel")
PAINTED, IRON, OAK = ("tubular", "metal"), ("cast", "metal"), ("wood", "wood")
CLOTH: Odds = {"fabric": 1}
HIDE: Odds = {"leather": 1}
MOSTLY: Odds = {"fabric": 3, "leather": 1}
ADJUSTED: Odds = {"post": 4, "fixed": 2, "loop": 2, "none": 3}
CARVED: Odds = {"slats": 3, "spindles": 2, "bow": 2, "panel": 1}

LOOKS: tuple[Look, ...] = (
    Look("task", "modern", 5, {"mesh": 3, "padded": 2}, ADJUSTED, {MOULDED: 4, CAST: 2, TUBES: 1}, CLOTH, headrest=0.4, piped=0.1),
    Look("task", "industrial", 3, {"mesh": 1, "padded": 2}, ADJUSTED, {MOULDED: 2, PAINTED: 1, IRON: 1}, CLOTH, {"plastic": 2, "metal": 1}, headrest=0.2),
    Look("task", "mid_century", 2, {"padded": 1}, {"none": 2, "loop": 2, "fixed": 1}, {TUBES: 1, CAST: 1}, MOSTLY, {"metal": 1, "plastic": 1}, piped=0.5),
    Look("executive", "modern", 3, {"rolls": 3, "padded": 1, "ribbed": 1}, {"loop": 3, "fixed": 2, "post": 1}, {CAST: 3, MOULDED: 2}, {"leather": 4, "fabric": 1}),
    Look("executive", "traditional", 4, {"tufted": 4, "rolls": 1, "padded": 1}, {"loop": 3, "fixed": 2}, {OAK: 3, MOULDED: 1, CAST: 1}, HIDE, {"wood": 2, "plastic": 1}, piped=0.6),
    Look("executive", "mid_century", 1.5, {"tufted": 1, "rolls": 2, "ribbed": 1}, {"loop": 2, "fixed": 1}, {CAST: 1}, HIDE, {"steel": 1}),
    Look("conference", "modern", 2.5, {"ribbed": 2, "mesh": 1, "rolls": 1, "padded": 1}, {"loop": 4, "none": 1, "fixed": 1}, {CAST: 3, TUBES: 1}, {"leather": 2, "fabric": 1},
         {"steel": 2, "plastic": 1}, glides=0.35),
    Look("conference", "mid_century", 2, {"ribbed": 1, "padded": 2, "tufted": 1}, {"loop": 2, "none": 2}, {CAST: 1, TUBES: 1}, MOSTLY, {"steel": 1}, glides=0.4),
    Look("conference", "bistro", 2, {"padded": 2, "tufted": 1}, {"none": 2, "loop": 1}, {TUBES: 1, IRON: 1}, {"leather": 1, "fabric": 1}, {"metal": 1}, glides=0.3, piped=0.6),
    Look("drafting", "modern", 1.5, {"mesh": 2, "padded": 2}, {"none": 3, "loop": 1, "post": 1}, {MOULDED: 2, CAST: 1}, CLOTH, glides=0.2),
    Look("drafting", "industrial", 3, {"padded": 3, "mesh": 1}, {"none": 4, "loop": 1}, {MOULDED: 1, PAINTED: 2, TUBES: 1}, MOSTLY, {"metal": 2, "plastic": 1}, glides=0.4),
    Look("wooden", "farmhouse", 3, CARVED, {"fixed": 3, "none": 1}, {OAK: 3, IRON: 1}, CLOTH, {"wood": 1}),
    Look("wooden", "traditional", 2, CARVED, {"fixed": 4, "none": 1}, {OAK: 4, IRON: 1}, HIDE, {"wood": 1}),
    Look("wooden", "industrial", 1.5, CARVED, {"fixed": 1, "none": 2}, {IRON: 2, OAK: 1}, HIDE, {"wood": 1}),
    Look("wooden", "bistro", 1, CARVED, {"fixed": 1, "none": 1}, {OAK: 1, IRON: 1}, HIDE, {"wood": 1}),
)

BODIES: dict[str, Body] = {
    "task": Body((0.465, 0.50), (0.445, 0.48), (0.475, 0.50), (0.09, 0.125), (0.46, 0.57), (0.86, 0.97), (7.0, 10.3), (0.066, 0.086), (0.19, 0.24), (0.295, 0.325)),
    "executive": Body((0.50, 0.53), (0.455, 0.49), (0.485, 0.515), (0.08, 0.10), (0.66, 0.75), (0.90, 1.0), (5.5, 8.4), (0.085, 0.11), (0.19, 0.235), (0.305, 0.335),
                      starts=(-0.055, -0.055), foot=0.0, dip=(0.42, 0.004), head=0.030, shelled=False, thick=0.072, top_roll=0.030, arm_pad=0.018, covered_arms=True),
    "conference": Body((0.47, 0.52), (0.435, 0.465), (0.46, 0.49), (0.08, 0.12), (0.35, 0.47), (0.90, 1.0), (8.0, 12.0), (0.062, 0.082), (0.18, 0.225), (0.285, 0.32)),
    "drafting": Body((0.44, 0.49), (0.43, 0.465), (0.70, 0.745), (0.19, 0.25), (0.36, 0.50), (0.84, 0.97), (7.0, 11.0), (0.062, 0.080), (0.19, 0.235), (0.31, 0.335),
                     footring=(0.40, 0.44)),
    "wooden": Body((0.455, 0.495), (0.44, 0.465), (0.455, 0.485), (0.06, 0.10), (0.38, 0.49), (1.0, 1.0), (12.0, 17.0), (0.0, 0.0), (0.18, 0.21), (0.30, 0.325),
                   tube=0.019, works="metal"),
}
TRAIL: Range = (0.016, 0.022)       # how far a castor's wheels run behind where it turns
WHEEL: Range = (0.025, 0.031)       # the radius of one

SPANS: dict[str, dict[str, Range]] = {
    "task": {"seat height": (0.45, 0.53), "seat depth": (0.37, 0.51), "seat width": (0.45, 0.53), "height": (0.88, 1.32), "width over all": (0.58, 0.75),
             "depth over all": (0.56, 0.80), "arm height": (0.62, 0.79)},
    "executive": {"seat height": (0.45, 0.54), "seat depth": (0.40, 0.53), "seat width": (0.48, 0.57), "height": (1.09, 1.33), "width over all": (0.61, 0.76),
                  "depth over all": (0.62, 0.82), "arm height": (0.64, 0.79)},
    "conference": {"seat height": (0.44, 0.53), "seat depth": (0.36, 0.49), "seat width": (0.45, 0.55), "height": (0.77, 1.02), "width over all": (0.54, 0.75),
                   "depth over all": (0.56, 0.79), "arm height": (0.61, 0.76)},
    "drafting": {"seat height": (0.68, 0.79), "seat depth": (0.35, 0.475), "seat width": (0.42, 0.53), "height": (1.02, 1.28), "width over all": (0.58, 0.75),
                 "depth over all": (0.60, 0.77), "arm height": (0.86, 1.04), "footrest under the seat": (0.36, 0.48)},
    "wooden": {"seat height": (0.42, 0.51), "seat depth": (0.38, 0.51), "seat width": (0.41, 0.52), "height": (0.80, 1.07), "width over all": (0.58, 0.75),
               "depth over all": (0.56, 0.75), "arm height": (0.62, 0.72)},
}
EDGE, DOWN, OUT = 0.06, 600.0 / GRAVITY, 20.0       # who sits on an edge: how far in from it, kg, and the newtons they push outward with
MARGIN = 0.02                       # how far inside its feet the weight falls, m
TRIANGLE_SUGGESTION, TRIANGLE_CEILING = 18_000, 90_000
COARSER_SUGGESTIONS = (9_200, 4_700)      # at levels 1 and 2
