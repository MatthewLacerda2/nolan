"""The kinds of seat as data: their designs, with what a seed picks from in each and its odds, and their
measured ranges. Pure Python. Where the numbers come from is in REFERENCES.md.

A **build** is how a seat holds together, and has a recipe each (`recipes/`): `stick`, legs and back
sunk in a solid seat; `joined`, back posts, legs and rails; `bentwood`, a hoop and a ring of steamed wood or cane; `tube`,
bent metal; `folding`, crossed side frames; `perch`, a small seat on three or four legs or a column; `sheet`, pressed
metal; `ends`, a plank on two ends; `park`, slats on cast, concrete or steel supports. A **design** is a build in one
style at one place, with the legs, backs, seats and stretchers that go together there.
"""
from dataclasses import dataclass, field, replace

Range = tuple[float, float]
Odds = dict[str, float]
GRAVITY = 9.81

LEGS: tuple[str, ...] = ("turned", "square", "tapered", "round", "bentwood", "four_tube", "sled", "cantilever",
                         "folding", "pedestal", "star", "tripod", "rod", "sheet", "trestle", "crossed", "plank", "cast", "strap",
                         "concrete")
BACKS: tuple[str, ...] = ("slats", "spindles", "bow", "ladder", "cross", "splat", "panel", "woven", "hoop", "open", "none")
SEATS: tuple[str, ...] = ("solid", "slatted", "woven", "rush", "pad")
# `rear` is the one bar between a folding chair's short legs, `pair` that and one in front; `front` that one alone;
# `beam` one from end to end
STRETCHERS: tuple[str, ...] = ("none", "box", "h", "ring", "rear", "pair", "front", "beam")
OUTLINES: tuple[str, ...] = ("square", "shield", "round", "saddle")


@dataclass(frozen=True)
class Build:
    """The sizes of one way of making a seat, m; what is not here follows from them."""

    width: Range                # of the seat at its front, for one person: it leads
    depth: Range                # over the width
    narrower: Range             # how much narrower the seat's back is than its front, a share
    seat_height: Range | None   # of the seat's top; None: by the kind's `heights`
    height: Range               # overall; of a kind with `heights`, of the back over the seat
    lean: Range                 # of the back, degrees off upright
    curve: Range                # how far the middle of the back stands behind its sides, over the width
    leg: dict[str, Range]       # surface -> a leg's thickness over the width
    splay: Range                # of the legs, degrees
    arm_height: Range = (0.17, 0.20)            # over the seat
    arms_wide: Range | None = None              # over a bentwood's arms; None: a little more than its seat
    rake: Range = (0.0, 0.0)    # how far behind the seat a bentwood's rear feet stand, over the depth
    stacks: bool = False        # whether one is tried on another


@dataclass(frozen=True)
class Height:
    """One of the heights a kind is made at."""

    odds: float
    seat: Range                 # of the seat's top
    footrest: Range | None      # how far under that its top is; None: it needs none
    back: bool = True           # whether it may have one: a low stool with a back is a small chair


@dataclass(frozen=True)
class Company:
    """So many people side by side on one of a kind."""

    odds: float
    width: Range | None         # of the seat, for them all; None: `Build.width`
    armed: Range | None = None  # and with arms, which take some of it; None: not made with them


@dataclass(frozen=True)
class Load:
    """Someone on it, who is not to tip it over: `kg`, at a share of the way from the middle of the seat to `inset`
    short of its edges, who also pushes outward with `push` newtons at its height."""

    at: tuple[float, float]
    kg: float = 80.0
    inset: float = 0.0
    push: float = 0.0
    margin: float = 0.02        # how far inside the feet the weight of both falls, m


@dataclass(frozen=True)
class Design:
    style: str
    places: tuple[str, ...]
    build: str
    odds: float
    legs: Odds
    backs: Odds
    seats: Odds
    frames: Odds                            # the frame's surface
    stretchers: Odds = field(default_factory=lambda: {"none": 1})
    arms: float = 0.0                       # the odds of them
    tops: Odds = field(default_factory=lambda: {"frame": 1})    # what a solid or slatted seat, and a panel,
    #                                         is of: a surface, or the frame's own
    weaves: Odds = field(default_factory=lambda: {"plain": 1, "open": 1})      # of what is woven
    pads: Odds = field(default_factory=lambda: {"fabric": 2, "leather": 1})    # what a pad is covered in
    board: Range = (0.0208, 0.0352)         # how thick a solid seat that holds the legs is, m
    sizes: dict[str, Range] = field(default_factory=dict)       # where it differs from its build: field -> range
    outlines: tuple[str, ...] = ("square",)     # the seat's, from above
    heights: tuple[str, ...] = ()               # those of the kind's it is made at; () for all
    persons: tuple[int, ...] = ()               # and how many it seats
    swivels: float = 0.0                        # the odds that its seat turns


@dataclass(frozen=True)
class Kind:
    label: str
    builds: dict[str, Build]
    designs: tuple[Design, ...]
    loads: tuple[Load, ...]
    triangle_suggestion: int
    coarser_suggestions: tuple[int, ...]    # the same at levels 1 and 2
    triangle_ceiling: int
    heights: dict[str, Height] = field(default_factory=dict)
    persons: dict[int, Company] = field(default_factory=lambda: {1: Company(1.0, None)})      # how many sit on it

    def made_at(self, design: Design, back: str | None) -> list[str]:
        """The heights a design comes at, with the back that is asked for, if one is."""
        bare = back == "none" or back is None and "none" in design.backs
        return [h for h, row in self.heights.items() if h in (design.heights or self.heights) and (row.back or bare)]


IN, OUT, BOTH = ("indoor",), ("outdoor",), ("indoor", "outdoor")
STICK, ROUND = ("shield", "round", "square"), ("round",)      # seats' outlines
OUTDOORS: Odds = {"plain": 1, "checked": 2, "open": 1}     # weaves of plastic

CHAIR = Kind(
    label="Chair",
    builds={
        "stick": Build((0.42, 0.48), (0.90, 0.99), (0.08, 0.22), (0.44, 0.465), (0.78, 0.98), (9.0, 15.0),
                       (0.08, 0.13), {"wood": (0.082, 0.1), "paint": (0.082, 0.1), "metal": (0.058, 0.07),
                                      "steel": (0.058, 0.07)}, (7.0, 13.0)),
        "joined": Build((0.41, 0.48), (0.88, 0.97), (0.06, 0.18), (0.44, 0.475), (0.82, 1.06), (7.8, 12.5),
                        (0.04, 0.08), {"wood": (0.078, 0.096), "paint": (0.078, 0.096), "metal": (0.058, 0.072),
                                       "steel": (0.058, 0.072)}, (2.0, 5.0)),
        "bentwood": Build((0.40, 0.44), (0.96, 1.03), (0.0, 0.06), (0.445, 0.47), (0.83, 0.92), (8.0, 13.0),
                          (0.07, 0.11), {"wood": (0.068, 0.078), "paint": (0.068, 0.078),
                                         "rattan": (0.064, 0.074)}, (4.0, 7.0)),
        "tube": Build((0.42, 0.47), (0.95, 0.97), (0.0, 0.0), (0.44, 0.465), (0.76, 0.88), (9.0, 13.5),
                      (0.05, 0.10), {"metal": (0.046, 0.058), "steel": (0.046, 0.058)}, (5.5, 8.5), stacks=True),
        "folding": Build((0.40, 0.45), (0.88, 0.98), (0.0, 0.0), (0.44, 0.46), (0.79, 0.88), (10.0, 16.0),
                         (0.03, 0.06), {"metal": (0.056, 0.068), "steel": (0.056, 0.068), "wood": (0.075, 0.088),
                                        "paint": (0.075, 0.088)}, (0.0, 0.0)),
    },
    designs=(
        Design("bistro", IN, "bentwood", 5, {"bentwood": 1}, {"hoop": 4, "woven": 3, "open": 2, "slats": 2},
               {"woven": 3, "solid": 3, "pad": 2}, {"wood": 5, "paint": 1}, {"ring": 3, "none": 1}, 0.3,
               weaves={"open": 1},
               outlines=ROUND),
        Design("bistro", IN, "tube", 1, {"four_tube": 1}, {"woven": 3, "ladder": 1}, {"woven": 1}, {"metal": 3, "steel": 1},
               arms=0.4),
        Design("bistro", OUT, "bentwood", 6, {"bentwood": 1}, {"woven": 1}, {"woven": 1}, {"rattan": 1},
               {"ring": 3, "none": 1}, 0.55, weaves={"checked": 4, "plain": 1},
               sizes={"width": (0.41, 0.43), "depth": (1.06, 1.09), "splay": (4.0, 5.5), "seat_height": (0.45, 0.465), "lean": (13.0, 17.0),
                      "arm_height": (0.218, 0.232), "arms_wide": (0.546, 0.58), "rake": (0.14, 0.18)},
               outlines=ROUND),
        Design("bistro", OUT, "folding", 3, {"folding": 1}, {"ladder": 4, "slats": 2, "panel": 1}, {"slatted": 1},
               {"metal": 1}, {"pair": 1}, tops={"frame": 3, "wood": 1}),
        Design("bistro", OUT, "tube", 1, {"four_tube": 1}, {"woven": 4, "ladder": 1}, {"woven": 1},
               {"metal": 2, "steel": 1}, arms=0.45, weaves=OUTDOORS),
        Design("farmhouse", IN, "stick", 5, {"turned": 4, "round": 1}, {"bow": 4, "spindles": 3, "slats": 2},
               {"solid": 1}, {"wood": 3, "paint": 2}, {"h": 3, "box": 1}, 0.25, board=(0.026, 0.044),
               outlines=STICK),
        Design("farmhouse", IN, "joined", 6, {"square": 2, "turned": 2, "tapered": 1},
               {"ladder": 4, "cross": 3, "slats": 2, "spindles": 1}, {"solid": 2, "rush": 3}, {"wood": 3, "paint": 2},
               {"box": 4, "h": 1}, 0.15),
        Design("farmhouse", OUT, "folding", 3, {"folding": 1}, {"ladder": 2, "slats": 2}, {"slatted": 1},
               {"wood": 3, "paint": 1}, {"pair": 1}),
        Design("farmhouse", OUT, "joined", 2, {"square": 3, "tapered": 1}, {"slats": 3, "cross": 3, "ladder": 2},
               {"slatted": 1}, {"wood": 2, "paint": 1}, {"box": 1, "h": 2}, 0.45),
        Design("mid_century", IN, "stick", 5, {"round": 1}, {"open": 3, "spindles": 3, "panel": 2, "slats": 1},
               {"solid": 3, "pad": 1}, {"wood": 5, "paint": 1}, {"none": 3, "h": 1}, 0.25,
               outlines=STICK),
        Design("mid_century", IN, "joined", 5, {"round": 3, "tapered": 1}, {"open": 3, "panel": 2, "ladder": 1},
               {"pad": 2, "rush": 2}, {"wood": 1}, {"none": 2, "box": 1}, 0.35),
        Design("mid_century", IN, "tube", 3, {"four_tube": 2, "sled": 1}, {"panel": 1}, {"solid": 3, "pad": 1},
               {"metal": 1, "steel": 1}, tops={"wood": 1}),
        Design("mid_century", OUT, "tube", 1.5, {"four_tube": 1, "sled": 1}, {"woven": 2, "ladder": 2},
               {"woven": 1, "slatted": 1}, {"metal": 1}, arms=0.35, tops={"wood": 1}, weaves=OUTDOORS),
        Design("mid_century", OUT, "joined", 2, {"round": 1, "tapered": 1}, {"ladder": 2, "slats": 1, "open": 1},
               {"slatted": 1}, {"wood": 1}, {"none": 1, "h": 1}, 0.4),
        Design("industrial", BOTH, "joined", 4, {"tapered": 1}, {"splat": 3, "slats": 2, "ladder": 2, "panel": 1},
               {"solid": 1}, {"metal": 3, "steel": 2}, {"none": 2, "h": 1}, 0.25, {"frame": 2, "wood": 1}),
        *(Design("industrial", place, "tube", odds, {"four_tube": 3, "sled": 1}, {"panel": 2, "ladder": 3, "slats": 1},
                 {"solid": 1, "slatted": 2}, {"metal": 2, "steel": 1}, tops={"wood": 3, "frame": 1})
          for place, odds in ((IN, 4), (OUT, 1))),
        Design("industrial", IN, "stick", 2, {"star": 2, "pedestal": 1}, {"open": 1, "panel": 1, "slats": 1},
               {"solid": 1}, {"metal": 1}, tops={"wood": 1},
               outlines=STICK),
        Design("modern", IN, "tube", 5, {"sled": 2, "cantilever": 3, "four_tube": 1}, {"panel": 3, "woven": 2, "open": 1},
               {"pad": 2, "solid": 2, "woven": 1}, {"metal": 1, "steel": 1}, arms=0.3, tops={"wood": 1}),
        Design("modern", IN, "stick", 3, {"pedestal": 2, "star": 2, "round": 1}, {"panel": 3, "open": 1},
               {"pad": 2, "solid": 1}, {"metal": 2, "steel": 1}, tops={"wood": 1},
               outlines=STICK),
        Design("modern", IN, "joined", 3, {"square": 2, "tapered": 1}, {"panel": 3, "ladder": 1, "open": 1},
               {"pad": 2, "solid": 1}, {"wood": 2, "paint": 1}, {"none": 3, "h": 1}, 0.2),
        Design("modern", OUT, "tube", 1.5, {"sled": 1, "four_tube": 2, "cantilever": 1}, {"ladder": 2, "woven": 2, "slats": 2},
               {"slatted": 2, "woven": 1}, {"metal": 1}, arms=0.4, tops={"wood": 1, "frame": 2}, weaves=OUTDOORS),
        Design("modern", OUT, "folding", 2, {"folding": 1}, {"slats": 1, "ladder": 1, "woven": 1}, {"slatted": 1}, {"metal": 1},
               {"rear": 1}, tops={"frame": 1, "wood": 1}, weaves=OUTDOORS),
        Design("traditional", IN, "joined", 8, {"turned": 3, "tapered": 2, "square": 2},
               {"splat": 4, "ladder": 2, "slats": 2, "spindles": 1, "panel": 2}, {"pad": 4, "solid": 1, "rush": 1},
               {"wood": 6, "paint": 1}, {"h": 2, "box": 1, "none": 2}, 0.3),
        Design("traditional", IN, "stick", 2, {"turned": 1}, {"bow": 3, "spindles": 1}, {"solid": 1}, {"wood": 1}, {"h": 1},
               0.45,
               outlines=STICK),
        Design("traditional", OUT, "joined", 5, {"square": 2, "turned": 1}, {"slats": 4, "cross": 2, "ladder": 1},
               {"slatted": 1}, {"wood": 3, "paint": 1}, {"h": 2, "box": 1}, 0.6),
    ),
    # upright, leaning back, forward and to either side
    loads=tuple(Load(at) for at in ((0.0, 0.0), (0.0, 0.52), (0.0, -0.36), (0.4, 0.0), (-0.4, 0.0))),
    triangle_suggestion=9_000,
    coarser_suggestions=(2_800, 1_100),
    triangle_ceiling=150_000,
)

LEANS = tuple(Load(at, 600.0 / GRAVITY, 0.06, 20.0, 0.0) for at in ((0.0, -1.0), (0.0, 1.0)))     # on its front and rear edges
WOOD: Odds = {"wood": 4, "paint": 1}
TALL = ("counter", "bar")

STOOL = Kind(
    label="Stool",
    builds={
        "perch": Build((0.32, 0.38), (0.97, 1.0), (0.0, 0.0), None, (0.17, 0.27), (6.0, 12.0), (0.08, 0.13),
                       {"wood": (0.098, 0.116), "paint": (0.098, 0.116), "metal": (0.054, 0.07), "steel": (0.054, 0.07)},
                       (0.0, 0.0)),
        "joined": Build((0.36, 0.43), (0.88, 1.0), (0.0, 0.0), None, (0.22, 0.30), (5.0, 10.0), (0.01, 0.04),
                        {"wood": (0.088, 0.104), "paint": (0.088, 0.104), "metal": (0.062, 0.078), "steel": (0.062, 0.078)},
                        (1.5, 3.5)),
        "tube": Build((0.36, 0.42), (0.90, 1.0), (0.0, 0.0), None, (0.17, 0.26), (6.0, 11.0), (0.04, 0.08),
                      {"metal": (0.054, 0.066), "steel": (0.054, 0.066)}, (3.5, 6.0), stacks=True),
        "sheet": Build((0.30, 0.34), (1.0, 1.0), (0.0, 0.0), None, (0.0, 0.0), (0.0, 0.0), (0.0, 0.0),
                       {"metal": (0.125, 0.155), "steel": (0.125, 0.155)}, (0.0, 0.0), stacks=True),
        "ends": Build((0.39, 0.46), (0.70, 0.80), (0.0, 0.0), None, (0.0, 0.0), (0.0, 0.0), (0.0, 0.0),
                      {"wood": (0.088, 0.104), "paint": (0.088, 0.104)}, (0.0, 0.0)),
    },
    designs=(
        Design("bistro", IN, "perch", 4, {"round": 2, "turned": 1}, {"none": 1}, {"solid": 2, "pad": 1}, WOOD,
               {"ring": 1}, outlines=("round",), board=(0.026, 0.036)),
        Design("bistro", IN, "perch", 3, {"pedestal": 1}, {"none": 1}, {"pad": 3, "solid": 1}, {"steel": 2, "metal": 1},
               {"ring": 1}, tops={"wood": 1}, pads={"leather": 1}, outlines=("round",), swivels=0.7),
        Design("bistro", OUT, "tube", 4, {"four_tube": 1, "sled": 1}, {"none": 2, "ladder": 1, "woven": 1, "slats": 1, "open": 1}, {"woven": 1, "slatted": 1},
               {"metal": 2, "steel": 1}, {"pair": 1, "front": 1}, tops={"wood": 1, "frame": 1}, weaves=OUTDOORS),
        Design("bistro", OUT, "perch", 5, {"rod": 1, "square": 1, "tripod": 1}, {"none": 1}, {"solid": 1, "slatted": 1}, {"metal": 1},
               {"ring": 3, "box": 2}, tops={"frame": 1, "wood": 1}, outlines=("round", "square"), board=(0.022, 0.028), sizes={"width": (0.31, 0.355)}),
        Design("bistro", OUT, "perch", 2, {"pedestal": 2, "star": 1}, {"none": 1}, {"solid": 1, "slatted": 1}, {"metal": 2, "steel": 1}, {"ring": 1},
               tops={"frame": 1, "wood": 2}, outlines=("round", "square"), board=(0.022, 0.030), swivels=0.4),
        Design("farmhouse", IN, "perch", 3, {"turned": 3, "round": 1}, {"none": 1}, {"solid": 1}, {"wood": 3, "paint": 2},
               {"box": 1}, outlines=("round", "saddle", "square"), board=(0.030, 0.044)),
        Design("farmhouse", IN, "perch", 2, {"tripod": 1}, {"none": 1}, {"solid": 1}, {"wood": 3, "paint": 1},
               {"none": 1}, outlines=("round",), board=(0.030, 0.046), sizes={"width": (0.30, 0.345)}),
        Design("farmhouse", IN, "joined", 3, {"square": 2, "turned": 1}, {"none": 2, "ladder": 2}, {"rush": 2, "solid": 1},
               {"wood": 3, "paint": 2}, {"box": 3, "h": 1}),
        Design("farmhouse", BOTH, "ends", 3, {"trestle": 3, "crossed": 1, "plank": 1}, {"none": 1}, {"solid": 1}, WOOD, {"beam": 1},
               board=(0.028, 0.040), heights=("low",)),
        Design("farmhouse", BOTH, "ends", 3, {"trestle": 1}, {"none": 1}, {"solid": 1}, WOOD, {"box": 1},
               board=(0.028, 0.040), heights=TALL),
        Design("farmhouse", OUT, "perch", 5, {"turned": 1, "round": 1, "square": 1, "tripod": 2}, {"none": 1}, {"solid": 1, "slatted": 1},
               WOOD, {"box": 2, "ring": 1}, outlines=("round", "square", "saddle"), board=(0.030, 0.044), sizes={"width": (0.31, 0.355)}),
        Design("farmhouse", OUT, "joined", 3, {"square": 1, "tapered": 1}, {"none": 2, "ladder": 1, "slats": 1, "cross": 2}, {"slatted": 1}, WOOD,
               {"box": 1, "h": 1}),
        Design("mid_century", IN, "perch", 3, {"round": 1, "tapered": 1}, {"none": 1}, {"solid": 2, "pad": 1}, {"wood": 5, "paint": 1},
               {"box": 1}, outlines=("saddle",), board=(0.030, 0.040), sizes={"width": (0.40, 0.45), "depth": (0.74, 0.84)}),
        Design("mid_century", IN, "perch", 2, {"tripod": 1}, {"none": 1}, {"solid": 1, "pad": 1}, {"wood": 1}, {"ring": 1},
               outlines=("round",), board=(0.026, 0.036), sizes={"width": (0.30, 0.345)}),
        Design("mid_century", IN, "perch", 3, {"round": 1}, {"open": 2, "spindles": 1}, {"solid": 2, "pad": 1}, {"wood": 1},
               {"box": 1}, outlines=("square",), board=(0.030, 0.038), sizes={"width": (0.40, 0.44), "depth": (0.90, 0.96)}),
        Design("mid_century", OUT, "tube", 2, {"four_tube": 1, "sled": 1}, {"none": 1, "ladder": 1, "woven": 1}, {"slatted": 1, "woven": 1},
               {"metal": 1}, {"front": 1, "pair": 1}, tops={"wood": 1}, weaves=OUTDOORS),
        Design("mid_century", OUT, "joined", 2, {"round": 1, "tapered": 1}, {"none": 2, "ladder": 1, "open": 1}, {"slatted": 1}, {"wood": 1},
               {"box": 1}),
        Design("mid_century", OUT, "perch", 3, {"round": 1, "tapered": 1, "tripod": 1}, {"none": 1}, {"solid": 1, "slatted": 1}, {"wood": 1},
               {"box": 2, "ring": 1}, outlines=("saddle", "round"), board=(0.030, 0.040), sizes={"width": (0.31, 0.355)}),
        *(Design("industrial", place, "sheet", odds, {"sheet": 1}, {"none": 1}, {"solid": 1}, {"metal": 3, "steel": 2}, {"box": 1, "pair": 1},
                 tops={"frame": 3, "wood": 1}) for place, odds in ((IN, 5), (OUT, 2.5))),
        Design("industrial", OUT, "perch", 5, {"rod": 1, "square": 1, "tripod": 1, "pedestal": 1}, {"none": 1}, {"solid": 1, "slatted": 1},
               {"metal": 2, "steel": 1}, {"ring": 1, "box": 1}, tops={"wood": 2, "frame": 1}, outlines=("round", "square"),
               board=(0.024, 0.036), sizes={"width": (0.31, 0.355)}),
        Design("industrial", IN, "perch", 4, {"rod": 2, "square": 1}, {"none": 1}, {"solid": 1}, {"metal": 2, "steel": 1}, {"ring": 1},
               tops={"wood": 3, "frame": 1}, outlines=("round",), board=(0.026, 0.038), swivels=0.6),
        Design("industrial", BOTH, "tube", 2, {"sled": 1, "four_tube": 1}, {"none": 2, "ladder": 1, "panel": 1}, {"slatted": 1, "solid": 1},
               {"metal": 1}, {"front": 1, "pair": 1}, tops={"wood": 1}),
        Design("modern", IN, "perch", 4, {"pedestal": 3, "star": 1}, {"none": 1, "open": 1, "panel": 1}, {"pad": 1},
               {"steel": 2, "metal": 1}, {"ring": 1}, tops={"wood": 1}, outlines=("square",), swivels=0.8,
               sizes={"width": (0.39, 0.43), "depth": (0.92, 1.0), "curve": (0.05, 0.08)}),
        Design("modern", IN, "tube", 4, {"sled": 2, "four_tube": 1}, {"none": 1, "panel": 1, "open": 1}, {"pad": 2, "solid": 2, "woven": 1},
               {"metal": 1, "steel": 1}, {"front": 1}, tops={"wood": 1}),
        Design("modern", IN, "joined", 2, {"square": 1}, {"none": 2, "open": 1}, {"pad": 2, "solid": 1}, WOOD, {"box": 2, "none": 1}),
        Design("modern", OUT, "tube", 3, {"sled": 1, "four_tube": 1}, {"none": 1, "ladder": 1, "slats": 1, "open": 1}, {"slatted": 1, "woven": 1},
               {"metal": 1}, {"front": 1, "pair": 1}, tops={"wood": 1, "frame": 2}, weaves=OUTDOORS),
        Design("modern", OUT, "perch", 3, {"pedestal": 1, "star": 1, "square": 1}, {"none": 1}, {"solid": 1, "slatted": 1}, {"metal": 2, "steel": 1},
               {"ring": 1, "box": 1}, tops={"wood": 2, "frame": 1}, outlines=("square", "round"), board=(0.022, 0.030), swivels=0.4),
        Design("modern", OUT, "joined", 1.5, {"square": 1, "tapered": 1}, {"none": 1, "open": 1, "ladder": 1}, {"slatted": 1}, WOOD, {"box": 1}),
        Design("traditional", IN, "perch", 2, {"turned": 1}, {"bow": 2, "slats": 1}, {"solid": 1}, {"wood": 1}, {"box": 1},
               outlines=("square",), board=(0.030, 0.040), sizes={"width": (0.40, 0.44), "depth": (0.90, 0.96)}),
        Design("traditional", IN, "joined", 4, {"turned": 2, "tapered": 1, "square": 1}, {"none": 2, "slats": 1, "ladder": 1},
               {"pad": 3, "rush": 1, "solid": 1}, {"wood": 6, "paint": 1}, {"box": 2, "h": 1}),
        Design("traditional", OUT, "joined", 4, {"square": 1, "turned": 1}, {"none": 1, "slats": 1, "ladder": 1, "cross": 1}, {"slatted": 1},
               {"wood": 3, "paint": 1}, {"box": 1}),
        Design("traditional", OUT, "perch", 3, {"turned": 1, "tapered": 1}, {"none": 1}, {"solid": 1, "slatted": 1}, {"wood": 3, "paint": 1},
               {"box": 1, "ring": 1}, outlines=("round", "square"), board=(0.030, 0.040)),
    ),
    # leaning on any edge of it, as EN 1022 tries a stool
    loads=(Load((0.0, 0.0)), *LEANS, *(replace(load, at=load.at[::-1]) for load in LEANS)),
    triangle_suggestion=6_000,
    coarser_suggestions=(2_000, 950),
    triangle_ceiling=100_000,
    heights={"low": Height(3, (0.440, 0.485), None, back=False), "counter": Height(3, (0.61, 0.67), (0.262, 0.308)),
             "bar": Height(4, (0.73, 0.79), (0.262, 0.308))},
)

BENCH = Kind(
    label="Bench",
    builds={
        "joined": Build((0.46, 0.52), (0.66, 0.76), (0.0, 0.0), (0.44, 0.47), (0.82, 0.94), (8.0, 14.0), (0.0, 0.0),
                        {"wood": (0.105, 0.125), "paint": (0.105, 0.125)}, (0.0, 1.5)),
        "ends": Build((0.46, 0.52), (0.64, 0.76), (0.0, 0.0), (0.44, 0.47), (0.0, 0.0), (0.0, 0.0), (0.0, 0.0),
                      {"wood": (0.10, 0.125), "paint": (0.10, 0.125)}, (0.0, 0.0)),
        "tube": Build((0.46, 0.52), (0.78, 0.84), (0.0, 0.0), (0.44, 0.465), (0.76, 0.85), (9.0, 14.0), (0.0, 0.0),
                      {"metal": (0.064, 0.076), "steel": (0.064, 0.076)}, (3.0, 6.0)),
        "folding": Build((0.42, 0.46), (0.90, 0.98), (0.0, 0.0), (0.44, 0.46), (0.79, 0.88), (10.0, 16.0), (0.0, 0.0),
                         {"metal": (0.060, 0.070), "wood": (0.082, 0.094), "paint": (0.082, 0.094)}, (0.0, 0.0)),
        "park": Build((0.46, 0.50), (0.90, 1.02), (0.0, 0.0), (0.425, 0.455), (0.76, 0.88), (13.0, 21.0), (0.0, 0.0),
                      {"metal": (0.090, 0.108), "concrete": (0.105, 0.135)}, (0.0, 0.0), arm_height=(0.19, 0.23)),
    },
    designs=(
        Design("bistro", OUT, "folding", 3, {"folding": 1}, {"ladder": 4, "slats": 2}, {"slatted": 1}, {"metal": 1}, {"pair": 1},
               tops={"frame": 3, "wood": 1}, persons=(2,)),
        Design("bistro", OUT, "tube", 2, {"four_tube": 1}, {"ladder": 2, "slats": 1}, {"slatted": 1}, {"metal": 1}, arms=0.6,
               tops={"wood": 2, "frame": 1}, persons=(2, 3), sizes={"depth": (0.88, 0.96)}),
        Design("bistro", IN, "tube", 1, {"sled": 1, "four_tube": 1}, {"none": 1}, {"slatted": 1, "pad": 2}, {"metal": 1, "steel": 1},
               tops={"wood": 1}, pads={"leather": 1}),
        Design("farmhouse", BOTH, "ends", 5, {"trestle": 2, "crossed": 2, "plank": 2}, {"none": 1}, {"solid": 1}, WOOD, {"beam": 1},
               board=(0.032, 0.046)),
        Design("farmhouse", IN, "joined", 4, {"turned": 2, "square": 1, "tapered": 1}, {"none": 1}, {"solid": 1},
               {"wood": 3, "paint": 2}, {"h": 2, "none": 1, "box": 1}),
        Design("farmhouse", OUT, "folding", 1, {"folding": 1}, {"ladder": 1, "slats": 2}, {"slatted": 1}, {"wood": 3, "paint": 1},
               {"pair": 1}, persons=(2,)),
        Design("mid_century", IN, "joined", 3, {"round": 2, "tapered": 1}, {"none": 1}, {"slatted": 2, "pad": 1}, {"wood": 1},
               {"none": 2, "h": 1}),
        Design("mid_century", OUT, "park", 3, {"strap": 1}, {"ladder": 1}, {"slatted": 1}, {"metal": 1}, arms=0.7, tops={"wood": 1}),
        Design("industrial", BOTH, "tube", 3, {"sled": 2, "four_tube": 1}, {"none": 1}, {"slatted": 2, "solid": 1}, {"metal": 1},
               tops={"wood": 1}),
        Design("industrial", OUT, "park", 3, {"concrete": 1}, {"ladder": 3, "none": 1}, {"slatted": 1}, {"concrete": 1}, tops={"wood": 1}),
        Design("modern", IN, "tube", 3, {"sled": 2, "four_tube": 1}, {"none": 1}, {"pad": 2, "solid": 1}, {"metal": 1, "steel": 1},
               tops={"wood": 1}),
        Design("modern", IN, "ends", 2, {"plank": 1}, {"none": 1}, {"solid": 1, "pad": 1}, WOOD, {"beam": 1, "none": 1},
               board=(0.032, 0.046)),
        Design("modern", OUT, "park", 3, {"strap": 1}, {"ladder": 1}, {"slatted": 1}, {"metal": 1}, arms=0.5,
               tops={"wood": 2, "frame": 1}),
        Design("traditional", IN, "joined", 3, {"turned": 2, "tapered": 1}, {"none": 1}, {"pad": 3, "solid": 1}, {"wood": 5, "paint": 1},
               {"h": 2, "none": 1}),
        Design("traditional", OUT, "joined", 5, {"square": 3, "turned": 1}, {"slats": 4, "cross": 2, "spindles": 1}, {"slatted": 1},
               {"wood": 4, "paint": 1}, {"h": 1, "none": 2}, 0.85, persons=(2, 3),
               sizes={"depth": (0.88, 0.95), "seat_height": (0.43, 0.46), "arm_height": (0.19, 0.22)}),
        Design("traditional", OUT, "park", 6, {"cast": 1}, {"ladder": 1}, {"slatted": 1}, {"metal": 1}, arms=0.75, tops={"wood": 1},
               sizes={"depth": (0.98, 1.05), "lean": (12.0, 18.0)}),
    ),
    # the same leans along it, and one person at either end
    loads=(Load((0.0, 0.0)), *LEANS, *(Load((x, 0.0), inset=0.15, margin=0.0) for x in (-1.0, 1.0))),
    triangle_suggestion=8_000,
    coarser_suggestions=(800, 320),
    triangle_ceiling=100_000,
    # between arms each has 46 cm at least, so four of them sit on one of eight feet
    persons={2: Company(3, (0.92, 1.22), (1.10, 1.34)), 3: Company(4, (1.35, 1.60), (1.56, 1.76)),
             4: Company(3, (1.68, 1.75), (2.06, 2.40))},
)

KINDS: dict[str, Kind] = {"chair": CHAIR, "stool": STOOL, "bench": BENCH}
