"""What describes one kind of car, as plain data. Pure Python. The kinds themselves are in kinds/, a
module each, with the recipe that makes a car of these numbers.

Dimensions are metres, heights are above the ground. A (lo, hi) pair is a range
the seed draws from. Tuples of names are the options the seed picks from; repeat
a name to make it more likely. `options` maps an optional part to the chance that
the seed fits it.

Every kind declares two triangle counts. `triangle_suggestion` is what a typical seed
of the kind takes: a signal, printed beside the actual count, raised when quality work
needs more. `triangle_ceiling` is a hard limit the tests hold for the kind's heaviest
spec, set several times higher: reaching it means the asset needs optimising, never
trimming the shape to fit.
"""
from collections.abc import Callable
from dataclasses import dataclass, field

Range = tuple[float, float]

ALLOY = ("spoke5", "spoke6", "spoke7", "spoke10", "split5")

# Paint: (hex, weight). Weights follow the world fleet: white, black, grey and
# silver make up about three cars in four.
PAINTS: tuple[tuple[str, float], ...] = (
    ("#f2f2ef", 14), ("#e8e6df", 7), ("#d9dadb", 3),          # whites
    ("#0d0e10", 14), ("#1b1c1f", 7),                          # blacks
    ("#5d6166", 8), ("#44484d", 6), ("#7b7f83", 4),            # greys
    ("#b6b9bc", 8), ("#a3a7aa", 5),                            # silvers
    ("#1f3a66", 4), ("#2c5d9a", 3), ("#16223b", 2),            # blues
    ("#9c1b1f", 4), ("#c4282a", 3), ("#5e1418", 2),            # reds
    ("#6b5a45", 2), ("#c7b79a", 2),                            # browns, beige
    ("#2f4f3a", 1.5), ("#c99a2e", 0.8), ("#d8641c", 0.7),      # green, gold, orange
)


@dataclass(frozen=True)
class Roof:
    """A roofline: the glasshouse and tail of one body variant."""

    label: str
    doors: int                  # side doors per side
    rear_run: Range = (0.1, 0.1)    # horizontal run of the rear glass or hatch
    deck: Range = (0.0, 0.0)        # boot deck behind the rear glass, before the tail rounding
    deck_rise: Range = (0.0, 0.0)   # boot deck height above the beltline
    quarter: float = 0.0        # chance of a quarter window behind the last door window
    window_lean: Range = (0.0, 0.0)     # how far the last side window's rear edge leans forward
    size: Range = (0.0, 1.0)    # part of the kind's length and wheelbase ranges it uses


@dataclass(frozen=True)
class Shoulder:
    """A style of the crease along the body's side, under the windows."""

    label: str
    sharp: tuple[float, float, float]   # at the nose, the front door, the tail: 0 round, 1 crisp
    rise: Range = (0.0, 0.0)            # how much higher it is at the tail than at the nose


SHOULDERS: dict[str, Shoulder] = {
    "soft": Shoulder("Round shoulder, no line", (0.0, 0.0, 0.0), rise=(0.04, 0.08)),
    "full": Shoulder("Crisp from headlamp to tail lamp", (0.9, 1.0, 1.0), rise=(0.05, 0.1)),
    "rear": Shoulder("Grows out of the front door", (0.0, 0.45, 1.0), rise=(0.06, 0.12)),
    "front": Shoulder("Dies away over the rear door", (1.0, 0.9, 0.1), rise=(0.02, 0.06)),
    "wedge": Shoulder("Climbs steeply to the tail", (0.5, 0.9, 1.0), rise=(0.14, 0.2)),
}


@dataclass(frozen=True)
class Kind:
    """One body type: its ranges, what a seed picks from, and the recipe that makes a car of them."""

    label: str
    description: str
    # overall proportions
    length: Range
    width: Range
    height: Range
    wheelbase: Range
    wheel_diameter: Range
    front_share: Range          # front overhang as a share of (length - wheelbase)
    clearance: Range            # underside above the ground
    # side view
    belt: Range                 # beltline (bottom of the side glass)
    bonnet: Range               # bonnet height at the front, before the nose rounding
    cowl_rise: Range            # windscreen base above the beltline
    cowl: Range                 # windscreen base behind the front axle
    windscreen_run: Range       # horizontal run of the windscreen
    wedge: Range                # beltline rise from front to back
    tumblehome: Range           # side-glass lean, degrees from vertical
    nose: Range                 # front plan-view corner radius
    nose_drop: Range            # bonnet edge rounding, down to the front face
    tail: Range                 # rear plan-view corner radius
    tail_drop: Range
    nose_lean: Range            # front face lean (m back per m up)
    wheel_gap: Range            # tyre to wheel-arch gap
    tyre_width: Range
    rim_ratio: Range            # rim radius / tyre radius
    # seeded options
    roofs: tuple[str, ...]      # of `rooflines`, repeated where likelier
    wheels: tuple[str, ...]
    headlights: tuple[str, ...]
    taillights: tuple[str, ...]
    grilles: tuple[str, ...]
    intakes: tuple[str, ...]
    bumpers: tuple[str, ...]
    # triangle counts (see the module docstring)
    triangle_suggestion: int
    triangle_ceiling: int
    rooflines: dict[str, Roof]
    recipe: "Callable[[Kind, Variants, Streams], Draft]"    # structure.Draft: the car, put together
    options: dict[str, float] = field(default_factory=dict)
    paints: tuple[tuple[str, float], ...] = PAINTS      # (hex, weight)
    # surface: plan-view curvature and the lines pressed into the body
    shoulders: tuple[str, ...] = ("soft",)
    crease_turn: Range = (0.3, 0.45)    # lean of the body above the crease, m per m of height
    undercut: Range = (0.006, 0.012)    # hollow below the crease
    bonnet_lift: Range = (0.0, 0.0)     # height of the bonnet above the wings
    front_taper: Range = (0.02, 0.05)   # half-width lost towards the nose
    rear_taper: Range = (0.01, 0.04)
    nose_bow: Range = (0.02, 0.04)      # how far the sides stand back from the nose's middle
    tail_bow: Range = (0.0, 0.0)
    screen_bow: Range = (0.0, 0.0)      # how far a screen's middle stands ahead of its edges
    shelf: tuple[Range, Range] = ((0.06, 0.06), (0.06, 0.06))   # ledge below the windows:
                                        # at the windscreen, at the rear glass
    roof_drop: Range = (0.02, 0.06)     # fall of the roof from its top to the rear glass
    bumper_top: float = 0.4             # a bumper's upper edge, as a share of the way from the
                                        # underside to the beltline
    chin: Range = (0.03, 0.05)          # rise of the underside to the front bumper's lip
    heel: Range = (0.05, 0.08)          # and to the rear one's
    # what the lamps, the grille and the doors are made of (lamps.py, fittings.py)
    headlight_units: tuple[str, ...] = ("bowls", "bowls", "projector", "fluted")
    taillight_cells: tuple[str, ...] = ("stacked", "columns", "band", "rounds", "hoop")
    grille_fills: tuple[str, ...] = ("slats", "blades", "bars", "mesh")
    grille_frames: tuple[str, ...] = ("chrome", "slim", "black", "body")
    rear_plates: tuple[str, ...] = ("boot", "bumper")
    handles: tuple[str, ...] = ("pull", "pull", "flap")
    handle_finishes: tuple[str, ...] = ("body", "chrome", "trim")
    repeaters: tuple[str, ...] = ("wing", "none")
    exhausts: tuple[str, ...] = ("round",)


@dataclass(frozen=True)
class Variants:
    """Structure and style choices for one car, all picked by the seed."""

    roof: str
    doors: int                  # side doors per side
    quarter_window: bool
    shoulder: str               # crease along the side (kinds.SHOULDERS)
    headlights: str
    taillights: str
    grille: str
    intake: str
    bumper: str
    wheels: str
    options: tuple[str, ...]    # optional parts fitted (see Kind.options)
    exhaust_side: str           # left | right
    rim_finish: str             # silver | dark | black | steel (painted steel)
    headlight_units: str        # what stands in a head lamp (lamps.UNITS)
    headlight_housing: str      # trim (smoked) | chrome (bright)
    headlight_corner: str       # what closes its outer end (lamps.CORNERS)
    taillight_cells: str        # how a tail lamp is divided (tails.CELLS)
    taillight_surround: str     # trim (dark) | chrome (bright), round its cells
    grille_fill: str            # fittings.FILLS
    grille_frame: str           # fittings.FRAMES
    intake_fill: str
    rear_plate: str             # boot | bumper
    handles: str                # fittings.HANDLES
    handle_finish: str          # body | chrome | trim
    sill: str                   # body | trim: the moulding below the doors
    repeater: str               # wing | none
    exhaust: str                # fittings.TIPS
