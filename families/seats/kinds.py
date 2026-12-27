"""The kinds of seat as data: their designs, with what a seed picks from in each and its odds, and their
measured ranges. Pure Python. Where the numbers come from is in REFERENCES.md.

A **build** is how a chair holds together, and has a recipe each (`recipes/`): `stick`, legs and back
sunk in a solid seat; `joined`, back posts, legs and rails; `bentwood`, a hoop and a ring of steamed wood or cane; `tube`,
bent metal; `folding`, crossed side frames. A **design** is a build in one style at one place, with the
legs, backs, seats and stretchers that go together there.
"""
from dataclasses import dataclass, field

Range = tuple[float, float]
Odds = dict[str, float]

LEGS: tuple[str, ...] = ("turned", "square", "tapered", "round", "bentwood", "four_tube", "sled", "cantilever",
                         "folding", "pedestal", "star")
BACKS: tuple[str, ...] = ("slats", "spindles", "bow", "ladder", "cross", "splat", "panel", "woven", "hoop", "open")
SEATS: tuple[str, ...] = ("solid", "slatted", "woven", "rush", "pad")
# `rear` is the one bar between a folding chair's short legs, `pair` that and one between the long ones
STRETCHERS: tuple[str, ...] = ("none", "box", "h", "ring", "rear", "pair")


@dataclass(frozen=True)
class Build:
    """The sizes of one way of making a chair, m; what is not here follows from them."""

    width: Range                # of the seat at its front: it leads
    depth: Range                # over the width
    narrower: Range             # how much narrower the seat's back is than its front, a share
    seat_height: Range          # of the seat's top
    height: Range               # overall
    lean: Range                 # of the back, degrees off upright
    curve: Range                # how far the middle of the back stands behind its sides, over the width
    leg: dict[str, Range]       # surface -> a leg's thickness over the width
    splay: Range                # of the legs, degrees
    arm_height: Range = (0.17, 0.20)            # over the seat
    arms_wide: Range | None = None              # over a bentwood's arms; None: a little more than its seat
    rake: Range = (0.0, 0.0)    # how far behind the seat a bentwood's rear feet stand, over the depth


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


@dataclass(frozen=True)
class Kind:
    label: str
    builds: dict[str, Build]
    designs: tuple[Design, ...]
    triangle_suggestion: int
    triangle_ceiling: int


IN, OUT, BOTH = ("indoor",), ("outdoor",), ("indoor", "outdoor")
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
                      (0.05, 0.10), {"metal": (0.046, 0.058), "steel": (0.046, 0.058)}, (5.5, 8.5)),
        "folding": Build((0.40, 0.45), (0.88, 0.98), (0.0, 0.0), (0.44, 0.46), (0.79, 0.88), (10.0, 16.0),
                         (0.03, 0.06), {"metal": (0.056, 0.068), "steel": (0.056, 0.068), "wood": (0.075, 0.088),
                                        "paint": (0.075, 0.088)}, (0.0, 0.0)),
    },
    designs=(
        Design("bistro", IN, "bentwood", 5, {"bentwood": 1}, {"hoop": 4, "woven": 3, "open": 2, "slats": 2},
               {"woven": 3, "solid": 3, "pad": 2}, {"wood": 5, "paint": 1}, {"ring": 3, "none": 1}, 0.3,
               weaves={"open": 1}),
        Design("bistro", IN, "tube", 1, {"four_tube": 1}, {"woven": 3, "ladder": 1}, {"woven": 1}, {"metal": 3, "steel": 1},
               arms=0.4),
        Design("bistro", OUT, "bentwood", 6, {"bentwood": 1}, {"woven": 1}, {"woven": 1}, {"rattan": 1},
               {"ring": 3, "none": 1}, 0.55, weaves={"checked": 4, "plain": 1},
               sizes={"width": (0.41, 0.43), "depth": (1.06, 1.09), "splay": (4.0, 5.5), "seat_height": (0.45, 0.465), "lean": (13.0, 17.0),
                      "arm_height": (0.218, 0.232), "arms_wide": (0.546, 0.58), "rake": (0.14, 0.18)}),
        Design("bistro", OUT, "folding", 3, {"folding": 1}, {"ladder": 4, "slats": 2, "panel": 1}, {"slatted": 1},
               {"metal": 1}, {"pair": 1}, tops={"frame": 3, "wood": 1}),
        Design("bistro", OUT, "tube", 1, {"four_tube": 1}, {"woven": 4, "ladder": 1}, {"woven": 1},
               {"metal": 2, "steel": 1}, arms=0.45, weaves=OUTDOORS),
        Design("farmhouse", IN, "stick", 5, {"turned": 4, "round": 1}, {"bow": 4, "spindles": 3, "slats": 2},
               {"solid": 1}, {"wood": 3, "paint": 2}, {"h": 3, "box": 1}, 0.25, board=(0.026, 0.044)),
        Design("farmhouse", IN, "joined", 6, {"square": 2, "turned": 2, "tapered": 1},
               {"ladder": 4, "cross": 3, "slats": 2, "spindles": 1}, {"solid": 2, "rush": 3}, {"wood": 3, "paint": 2},
               {"box": 4, "h": 1}, 0.15),
        Design("farmhouse", OUT, "folding", 3, {"folding": 1}, {"ladder": 2, "slats": 2}, {"slatted": 1},
               {"wood": 3, "paint": 1}, {"pair": 1}),
        Design("farmhouse", OUT, "joined", 2, {"square": 3, "tapered": 1}, {"slats": 3, "cross": 3, "ladder": 2},
               {"slatted": 1}, {"wood": 2, "paint": 1}, {"box": 1, "h": 2}, 0.45),
        Design("mid_century", IN, "stick", 5, {"round": 1}, {"open": 3, "spindles": 3, "panel": 2, "slats": 1},
               {"solid": 3, "pad": 1}, {"wood": 5, "paint": 1}, {"none": 3, "h": 1}, 0.25),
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
               {"solid": 1}, {"metal": 1}, tops={"wood": 1}),
        Design("modern", IN, "tube", 5, {"sled": 2, "cantilever": 3, "four_tube": 1}, {"panel": 3, "woven": 2, "open": 1},
               {"pad": 2, "solid": 2, "woven": 1}, {"metal": 1, "steel": 1}, arms=0.3, tops={"wood": 1}),
        Design("modern", IN, "stick", 3, {"pedestal": 2, "star": 2, "round": 1}, {"panel": 3, "open": 1},
               {"pad": 2, "solid": 1}, {"metal": 2, "steel": 1}, tops={"wood": 1}),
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
               0.45),
        Design("traditional", OUT, "joined", 5, {"square": 2, "turned": 1}, {"slats": 4, "cross": 2, "ladder": 1},
               {"slatted": 1}, {"wood": 3, "paint": 1}, {"h": 2, "box": 1}, 0.6),
    ),
    triangle_suggestion=9_000,
    triangle_ceiling=150_000,
)

KINDS: dict[str, Kind] = {"chair": CHAIR}
