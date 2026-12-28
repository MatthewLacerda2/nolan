"""What describes one kind of car, as plain data. Pure Python. The kinds themselves are in kinds/, a
module each, with the recipe that makes a car of these numbers.

Dimensions are metres, heights are above the ground. A (lo, hi) pair is a range
the seed draws from. Tuples of names are the options the seed picks from; repeat
a name to make it more likely. `options` maps an optional part to the chance that
the seed fits it.

Every kind declares its triangle counts. `triangle_suggestion` is what a typical seed
of the kind takes: a signal, printed beside the actual count, raised when quality work
needs more. `coarser_suggestions` are the same for its coarser levels. `triangle_ceiling` is a hard limit the tests hold for the kind's heaviest
spec, set several times higher: reaching it means the asset needs optimising, never
trimming the shape to fit.
"""
from collections.abc import Callable
from dataclasses import dataclass, field

Range = tuple[float, float]

NO_DESIGN = "none"      # what a kind of one design calls it
END_SHORT = 0.05        # the most a car's built length falls short of the one drawn, m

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
    deck: Range = (0.0, 0.0)        # boot deck behind the rear glass, before the tail rounding; of a hatch, the ledge
    deck_rise: Range = (0.0, 0.0)   # boot deck height above the beltline, of a hatch above the least it can be
    quarter: float = 0.0        # chance of a quarter window behind the last door window
    window_lean: Range = (0.0, 0.0)     # how far the last side window's rear edge leans forward
    pillar: Range = (0.12, 0.24)        # behind the last side glass, with no quarter window, m
    broad: Range = (0.0, 0.0)           # how much sooner the last side glass of a two-door ends than it could, m
    cab: Range = (0.0, 0.0)     # length of a pickup's roof, from the windscreen's head to the back of the cab, m
    panes: int = 0              # a van's side windows behind its front doors: none, one in the sliding door, or more, to the tail
    blind: bool = False         # no glass in its rear doors
    size: Range = (0.0, 1.0)    # part of the design's wheelbase and width ranges it uses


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
class Design:
    """How a car is proportioned. A few numbers lead: the size within the kind, the height, the place
    of the windscreen's foot and the beltline's share of the height. The rest are shares of those, so
    a low roof cannot meet a high beltline. `Kind.measured` holds what real cars have, and
    REFERENCES.md where that was read; a range with no span there is judged by eye.

    A recipe reads all of it through its `Kind`."""

    # these lead
    wheelbase: Range            # m, by the car's size
    tall: Range                 # height / width
    cowl: Range                 # the windscreen's foot behind the front axle, m, on the centreline
    belt: Range                 # beltline (bottom of the side glass) / height
    # these follow
    width: Range                # m, by the car's size too
    overhangs: Range            # both together / wheelbase
    front_share: Range          # of the front one in them
    clearance: Range            # underside above the ground, m
    wheel: Range                # a wheel's diameter / height
    tyre: Range                 # a tyre's width / a wheel's diameter
    bonnet: Range               # bonnet height at the front, before the nose rounding / beltline
    screen: Range               # the windscreen, degrees from horizontal
    tumblehome: Range           # side-glass lean, degrees from vertical
    raised: Range = (0.0, 0.0)  # what a high roof adds over `tall`, m; nothing is a share of it

    @property
    def height(self) -> Range:
        """The least and the most it comes to, m; as `length`."""
        return self.width[0] * self.tall[0] + self.raised[0], self.width[1] * self.tall[1] + self.raised[1]

    @property
    def length(self) -> Range:
        return self.wheelbase[0] * (1 + self.overhangs[0]) - END_SHORT, self.wheelbase[1] * (1 + self.overhangs[1])

    @property
    def wheel_diameter(self) -> Range:
        return (self.width[0] * self.tall[0] * self.wheel[0], self.width[1] * self.tall[1] * self.wheel[1])


@dataclass(frozen=True)
class Kind:
    """One body type: its ranges, what a seed picks from, and the recipe that makes a car of them.

    A kind may hold several `designs`: each a whole row like this one, with its own proportions and its
    own form language, of which a stream picks one. The kind's own row is then what they have in common."""

    label: str
    description: str
    design: Design
    # side view
    cowl_rise: Range            # windscreen base above the beltline
    wedge: Range                # beltline rise from front to back
    nose: Range                 # front plan-view corner radius
    nose_drop: Range            # bonnet edge rounding, down to the front face
    tail: Range                 # rear plan-view corner radius
    tail_drop: Range
    nose_lean: Range            # front face lean (m back per m up)
    wheel_gap: Range            # tyre to wheel-arch gap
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
    coarser_suggestions: tuple[int, ...]        # what a typical seed takes at levels 1 and 2 (core/levels.py)
    rooflines: dict[str, Roof]
    recipe: "Callable[[Kind, Variants, Streams], Draft]"    # structure.Draft: the car, put together
    measured: dict[str, Range]  # what real ones have of each of measured.py's `ratios`, least and most
    designs: "dict[str, Kind]" = field(default_factory=dict)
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
    tail_lean: Range = (0.05, 0.2)      # rear face lean (m forward per m up)
    screen_bow: Range = (0.0, 0.0)      # how far a screen's middle stands ahead of its edges
    shelf: tuple[Range, Range] = ((0.06, 0.06), (0.06, 0.06))   # ledge below the windows:
                                        # at the windscreen, at the rear glass
    roof_drop: Range = (0.02, 0.06)     # fall of the roof from its top to the rear glass
    roof_brow: Range = (0.012, 0.012)   # and to the windscreen
    roof_peak: Range = (0.5, 0.5)       # where its top is, from the one screen to the other
    climbs: tuple[str, ...] = ("none",)     # how a high roof climbs behind the windscreen (shape.CLIMBS)
    roof_round: Range = (0.16, 0.16)    # how far each screen's head is rounded, m
    roof_crown: Range = (0.035, 0.06)   # its fall from the middle to the sides
    roof_edge: Range = (0.05, 0.05)     # width of the turn from the roof to the side, m
    bonnet_crown: Range = (0.025, 0.025)    # the same fall of the bonnet and the boot
    bonnet_dome: Range = (0.1, 0.1)     # how far the bonnet stands over the straight line from the nose to
                                        # the windscreen, as a share of its climb
    wing_edge: float = 1.0              # the edge from the bonnet or the boot to the side: 1 round, 4 crisp
    boot_rise: Range = (0.015, 0.015)   # climb of the boot from the rear glass to the tail
    barrel: Range = (0.0, 0.0)          # how far the side curves in towards the sill and the windows
    shoulder_drop: Range = (0.1, 0.14)  # the shoulder line under the beltline
    belt_kick: Range = (0.0, 0.0)       # a step up of the beltline over the rear door
    long_door: Range = (0.57, 0.64)     # the one side door of a two-door: its share of the side glass
    wheel_inset: Range = (0.016, 0.026)     # a tyre's face inside the body just over its arch, m
    arch_form: float = 2.0              # a wheel arch's outline: 2 a circle, more is squarer
    bumper_out: float = 0.022           # how far the bumpers stand proud of the body
    bumper_top: float = 0.4             # a bumper's upper edge, as a share of the way from the
                                        # underside to the beltline
    chin: Range = (0.03, 0.05)          # rise of the underside to the front bumper's lip
    heel: Range = (0.05, 0.08)          # and to the rear one's
    # head lamps, as shares: the inner end's place of the body's half width, the height of the room for it
    lamp_inner: Range = (0.46, 0.56)
    lamp_tall: Range = (0.8, 1.0)
    lamp_wrap: Range | None = None      # how far it runs back along the wing, m; None: as its shape has it (dress.LAMP_WRAP)
    lamp_most: float = 0.105            # half its height, at most, m
    # an upright tail lamp: how far it reaches in from the corner, m, and its share of the height over the bumper
    upright_wide: Range = (0.15, 0.15)
    upright_tall: Range = (1.0, 1.0)
    bed_depth: Range = (0.0, 0.0)       # of an open bed, from its walls' upper edge to its floor, m
    # what the lamps, the grille and the doors are made of (lamps.py, fittings.py)
    headlight_units: tuple[str, ...] = ("bowls", "bowls", "projector", "fluted")
    taillight_cells: tuple[str, ...] = ("stacked", "columns", "band", "rounds", "hoop")
    grille_fills: tuple[str, ...] = ("slats", "blades", "bars", "mesh")
    grille_frames: tuple[str, ...] = ("chrome", "slim", "black", "body")
    rear_plates: tuple[str, ...] = ("boot", "bumper")
    rims: tuple[str, ...] = ("silver", "silver", "silver", "dark", "black")     # finish of an alloy wheel
    sills: tuple[str, ...] = ("body", "trim")
    surrounds: tuple[str, ...] = ("trim", "trim", "chrome")     # of a tail lamp's cells
    corners: tuple[str, ...] = ("clear", "clear", "amber", "stripe")    # of a head lamp (lamps.CORNERS)
    handles: tuple[str, ...] = ("pull", "pull", "flap")
    handle_finishes: tuple[str, ...] = ("body", "chrome", "trim")
    repeaters: tuple[str, ...] = ("wing", "none")
    exhausts: tuple[str, ...] = ("round",)
    pressings: tuple[str, ...] = ("none",)      # panels pressed into the large plain faces (dress.PRESSINGS)

    @property
    def rows(self) -> "dict[str, Kind]":
        """Every row a car of this kind can be made from, by the name of its design."""
        return self.designs or {NO_DESIGN: self}

    def rows_for(self, design: str | None = None, roof: str | None = None) -> "dict[str, Kind]":
        """Those of a design and with a roofline, where these are asked for."""
        return {name: row for name, row in self.rows.items()
                if design in (None, name) and (roof is None or roof in row.roofs)}


@dataclass(frozen=True)
class Variants:
    """Structure and style choices for one car, all picked by the seed."""

    design: str                 # of `Kind.designs`, or none
    roof: str
    doors: int                  # side doors per side
    quarter_window: bool
    shoulder: str               # crease along the side (kind.SHOULDERS)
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
    pressing: str               # dress.PRESSINGS
    roof_climb: str             # shape.CLIMBS
