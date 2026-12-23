"""Car body types as plain data. plan.py reads these; nothing here touches bpy.

Dimensions are metres, heights are above the ground. A (lo, hi) pair is a range
the seed draws from. Tuples of names are the options the seed picks from; repeat
a name to make it more likely. `options` maps an optional part to the chance that
the seed fits it. To add a kind, copy one entry and tweak it.

Every kind declares two triangle counts. `triangle_suggestion` is what a typical seed
of the kind takes: a signal, printed beside the actual count, raised when quality work
needs more. `triangle_ceiling` is a hard limit the tests hold for the kind's heaviest
spec, set several times higher: reaching it means the asset needs optimising, never
trimming the shape to fit.
"""
from dataclasses import dataclass, field

Range = tuple[float, float]


@dataclass(frozen=True)
class Roof:
    """A roofline: the glasshouse and tail of one body variant."""

    label: str
    doors: int                  # side doors per side
    rear_run: Range = (0.1, 0.1)    # horizontal run of the rear glass or hatch
    deck: Range = (0.0, 0.0)        # boot deck behind the rear glass, before the tail rounding
    deck_rise: Range = (0.0, 0.0)   # boot deck height above the beltline
    quarter: float = 0.0        # chance of a quarter window behind the last door window
    cab: Range = (0.0, 0.0)     # pickups: roof length from windscreen top to cab back
    side_windows: str = "doors"     # doors | van_windowed | van_panel
    window_lean: Range = (0.0, 0.0)     # how far the last side window's rear edge leans forward
    size: Range = (0.0, 1.0)    # part of the kind's length and wheelbase ranges it uses


ROOFS: dict[str, Roof] = {
    "notchback": Roof("Notchback saloon", 2, rear_run=(0.6, 0.74), deck=(0.38, 0.5),
                      deck_rise=(0.09, 0.14), quarter=0.35, window_lean=(0.12, 0.22)),
    "fastback": Roof("Fastback saloon", 2, rear_run=(0.85, 0.98), deck=(0.18, 0.28),
                     deck_rise=(0.08, 0.12), quarter=0.6, window_lean=(0.18, 0.28)),
    "hatch_upright": Roof("Five-door hatch, upright tailgate", 2, rear_run=(0.14, 0.22),
                          quarter=0.45),
    "hatch_sloped": Roof("Five-door hatch, sloped tailgate", 2, rear_run=(0.36, 0.5),
                         quarter=0.3),
    "hatch_3door": Roof("Three-door hatch", 1, rear_run=(0.2, 0.4), quarter=0.9,
                        size=(0.0, 0.6)),
    "coupe_notch": Roof("Notchback coupe", 1, rear_run=(0.62, 0.76), deck=(0.28, 0.4),
                        deck_rise=(0.04, 0.08), quarter=0.6),
    "coupe_fastback": Roof("Fastback coupe", 1, rear_run=(0.92, 1.1), deck=(0.06, 0.14),
                           deck_rise=(0.03, 0.06), quarter=0.75),
    "suv_boxy": Roof("Boxy SUV", 2, rear_run=(0.08, 0.13), quarter=1.0),
    "suv_crossover": Roof("Crossover SUV", 2, rear_run=(0.22, 0.34), quarter=0.8),
    "single_cab": Roof("Single cab", 1, cab=(0.98, 1.1), size=(0.0, 0.55)),
    "extended_cab": Roof("Extended cab", 1, cab=(1.32, 1.45), quarter=1.0, size=(0.3, 0.8)),
    "crew_cab": Roof("Crew cab", 2, cab=(1.62, 1.78), size=(0.6, 1.0)),
    "van_windowed": Roof("Windowed van", 1, rear_run=(0.05, 0.08), side_windows="van_windowed"),
    "van_panel": Roof("Panel van", 1, rear_run=(0.05, 0.08), side_windows="van_panel"),
}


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
    """One body type. Immutable."""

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
    roofs: tuple[str, ...]
    wheels: tuple[str, ...]
    headlights: tuple[str, ...]
    taillights: tuple[str, ...]
    grilles: tuple[str, ...]
    intakes: tuple[str, ...]
    bumpers: tuple[str, ...]
    # triangle counts (see the module docstring)
    triangle_suggestion: int
    triangle_ceiling: int
    options: dict[str, float] = field(default_factory=dict)
    paints: str = "car"         # palette name in PALETTES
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
    handle_finishes: tuple[str, ...] = ("body", "body", "trim")
    repeaters: tuple[str, ...] = ("wing", "none")
    exhausts: tuple[str, ...] = ("round",)


ALLOY = ("spoke5", "spoke6", "spoke7", "spoke10", "split5")

KINDS: dict[str, Kind] = {
    "sedan": Kind(
        label="Sedan", description="Three-box saloon: bonnet, cabin, boot; notchback or fastback",
        length=(4.5, 4.88), width=(1.75, 1.85), height=(1.42, 1.48), wheelbase=(2.6, 2.8),
        wheel_diameter=(0.63, 0.68), front_share=(0.43, 0.48), clearance=(0.16, 0.19),
        belt=(0.9, 0.95), bonnet=(0.76, 0.82), cowl_rise=(0.02, 0.05), cowl=(0.6, 0.78),
        windscreen_run=(0.74, 0.88), wedge=(0.03, 0.07), tumblehome=(18, 23),
        nose=(0.18, 0.26), nose_drop=(0.04, 0.07), tail=(0.12, 0.18), tail_drop=(0.015, 0.04),
        nose_lean=(0.1, 0.25), wheel_gap=(0.03, 0.045), tyre_width=(0.2, 0.225),
        rim_ratio=(0.64, 0.73),
        roofs=("notchback", "notchback", "fastback"),
        wheels=(*ALLOY, *ALLOY, "steel", "hubcap", "hubcap"),
        headlights=("rect", "swept", "wing", "drop", "oval", "slim"),
        taillights=("rect", "wrap", "wrap", "split", "split", "fin", "block", "bar", "round"),
        grilles=("slot", "wide", "split", "arch", "arch", "oval", "tall", "none"),
        intakes=("slot", "wide", "trio", "none"),
        bumpers=("painted", "painted", "painted", "strip", "strip_side"),
        triangle_suggestion=35200, triangle_ceiling=176000,
        options={"spoiler_lip": 0.2, "spoiler_wing": 0.06, "sunroof": 0.25,
                 "pillar_black": 0.6, "mirror_black": 0.15, "fog_lights": 0.4,
                 "window_chrome": 0.35, "door_crease": 0.5, "bonnet_ridge": 0.3},
        shoulders=("soft", "full", "full", "rear", "front", "wedge"),
        bonnet_lift=(0.01, 0.02), front_taper=(0.05, 0.08), rear_taper=(0.04, 0.07),
        nose_bow=(0.08, 0.13), tail_bow=(0.05, 0.08), screen_bow=(0.09, 0.13),
        shelf=((0.06, 0.075), (0.085, 0.115)), roof_drop=(0.045, 0.075),
        bumper_top=0.46, chin=(0.015, 0.04),
        headlight_units=("bowls", "projector", "quad", "fluted", "strip"),
        handle_finishes=("body", "body", "chrome", "trim"),
        exhausts=("round", "round", "oval", "twin"),
    ),
    "hatchback": Kind(
        label="Hatchback", description="Short two-box car with a rear hatch; three or five doors",
        length=(3.8, 4.3), width=(1.68, 1.80), height=(1.42, 1.55), wheelbase=(2.4, 2.65),
        wheel_diameter=(0.58, 0.65), front_share=(0.52, 0.58), clearance=(0.14, 0.17),
        belt=(0.9, 0.98), bonnet=(0.78, 0.84), cowl_rise=(0.03, 0.06), cowl=(0.62, 0.78),
        windscreen_run=(0.7, 0.86), wedge=(0.03, 0.1), tumblehome=(15, 20),
        nose=(0.18, 0.26), nose_drop=(0.05, 0.08), tail=(0.12, 0.18), tail_drop=(0.03, 0.05),
        nose_lean=(0.25, 0.45), wheel_gap=(0.03, 0.045), tyre_width=(0.185, 0.205),
        rim_ratio=(0.6, 0.68),
        roofs=("hatch_upright", "hatch_sloped", "hatch_3door"),
        wheels=(*ALLOY, "steel", "hubcap", "hubcap", "hubcap"),
        headlights=("rect", "swept", "oval", "round_pair", "swept"),
        taillights=("rect", "vertical", "vertical", "wrap", "fin", "block"),
        grilles=("slot", "slot", "wide", "none", "split"),
        intakes=("slot", "wide", "trio", "none"),
        bumpers=("painted", "painted", "strip", "strip_side", "black"),
        triangle_suggestion=34000, triangle_ceiling=170000,
        options={"spoiler_roof": 0.4, "sunroof": 0.15, "pillar_black": 0.4,
                 "mirror_black": 0.4, "fog_lights": 0.3, "roof_rails": 0.1},
    ),
    "coupe": Kind(
        label="Coupe", description="Low two-door: long bonnet, fast roofline, short deck",
        length=(4.3, 4.7), width=(1.78, 1.88), height=(1.27, 1.38), wheelbase=(2.5, 2.75),
        wheel_diameter=(0.62, 0.70), front_share=(0.46, 0.54), clearance=(0.12, 0.14),
        belt=(0.83, 0.9), bonnet=(0.72, 0.78), cowl_rise=(0.02, 0.04), cowl=(1.0, 1.15),
        windscreen_run=(0.86, 1.0), wedge=(0.03, 0.08), tumblehome=(20, 26),
        nose=(0.22, 0.32), nose_drop=(0.05, 0.09), tail=(0.16, 0.26), tail_drop=(0.04, 0.07),
        nose_lean=(0.4, 0.6), wheel_gap=(0.025, 0.04), tyre_width=(0.225, 0.245),
        rim_ratio=(0.66, 0.74),
        roofs=("coupe_notch", "coupe_fastback", "coupe_fastback"),
        wheels=(*ALLOY, *ALLOY, *ALLOY),
        headlights=("swept", "swept", "oval", "slim", "round_pair"),
        taillights=("wrap", "round", "round", "bar", "split", "fin"),
        grilles=("slot", "none", "none", "wide"),
        intakes=("wide", "trio", "trio", "slot"),
        bumpers=("painted",),
        triangle_suggestion=33500, triangle_ceiling=167500,
        options={"spoiler_lip": 0.35, "spoiler_wing": 0.2, "sunroof": 0.15,
                 "mirror_black": 0.2, "fog_lights": 0.3},
    ),
    "suv": Kind(
        label="SUV", description="Tall two-box off-roader or crossover: high clearance, big wheels",
        length=(4.4, 4.9), width=(1.82, 1.95), height=(1.65, 1.82), wheelbase=(2.65, 2.9),
        wheel_diameter=(0.70, 0.78), front_share=(0.48, 0.56), clearance=(0.21, 0.25),
        belt=(1.08, 1.16), bonnet=(1.04, 1.12), cowl_rise=(0.03, 0.06), cowl=(0.62, 0.78),
        windscreen_run=(0.5, 0.62), wedge=(0.0, 0.06), tumblehome=(7, 11),
        nose=(0.14, 0.22), nose_drop=(0.04, 0.07), tail=(0.12, 0.18), tail_drop=(0.04, 0.07),
        nose_lean=(0.1, 0.22), wheel_gap=(0.045, 0.065), tyre_width=(0.235, 0.265),
        rim_ratio=(0.56, 0.64),
        roofs=("suv_boxy", "suv_crossover", "suv_crossover"),
        wheels=(*ALLOY, "spoke5", "spoke6", "steel"),
        headlights=("rect", "rect", "swept", "oval", "round_pair"),
        taillights=("vertical", "vertical", "wrap", "rect", "block"),
        grilles=("wide", "wide", "arch", "slot"),
        intakes=("slot", "wide", "trio", "none"),
        bumpers=("black", "painted", "painted", "strip"),
        triangle_suggestion=35700, triangle_ceiling=178500,
        options={"roof_rails": 0.6, "roof_rack": 0.1, "spare_wheel": 0.3, "bull_bar": 0.15,
                 "running_boards": 0.3, "arch_flares": 0.4, "pillar_black": 0.5,
                 "mirror_black": 0.5, "fog_lights": 0.5, "sunroof": 0.15},
    ),
    "pickup": Kind(
        label="Pickup",
        description="Cab and open bed on a ladder frame: single, extended or crew cab",
        length=(5.2, 5.9), width=(1.90, 2.02), height=(1.80, 1.95), wheelbase=(3.2, 3.7),
        wheel_diameter=(0.74, 0.82), front_share=(0.42, 0.5), clearance=(0.22, 0.26),
        belt=(1.14, 1.24), bonnet=(1.12, 1.2), cowl_rise=(0.02, 0.05), cowl=(0.85, 1.0),
        windscreen_run=(0.52, 0.64), wedge=(0.0, 0.02), tumblehome=(8, 12),
        nose=(0.1, 0.16), nose_drop=(0.03, 0.05), tail=(0.08, 0.12), tail_drop=(0.03, 0.05),
        nose_lean=(0.03, 0.1), wheel_gap=(0.05, 0.07), tyre_width=(0.255, 0.275),
        rim_ratio=(0.56, 0.64),
        roofs=("single_cab", "extended_cab", "crew_cab", "crew_cab"),
        wheels=("steel", "steel", "spoke5", "spoke6", "spoke6", "split5"),
        headlights=("rect", "rect", "round_pair", "swept"),
        taillights=("vertical",),
        grilles=("wide", "wide", "arch", "split"),
        intakes=("none", "slot", "wide"),
        bumpers=("chrome", "chrome", "black", "painted"),
        triangle_suggestion=35800, triangle_ceiling=179000,
        options={"bull_bar": 0.2, "bed_cover": 0.15, "running_boards": 0.45,
                 "arch_flares": 0.35, "mirror_black": 0.7, "fog_lights": 0.3},
    ),
    "van": Kind(
        label="Van", description="Tall one-and-a-half-box van: short bonnet, steep windscreen",
        length=(4.8, 5.4), width=(1.90, 2.00), height=(1.85, 2.05), wheelbase=(2.9, 3.3),
        wheel_diameter=(0.66, 0.72), front_share=(0.5, 0.58), clearance=(0.16, 0.19),
        belt=(1.08, 1.16), bonnet=(0.92, 1.0), cowl_rise=(0.03, 0.06), cowl=(0.1, 0.25),
        windscreen_run=(0.48, 0.62), wedge=(0.0, 0.02), tumblehome=(5, 9),
        nose=(0.16, 0.24), nose_drop=(0.05, 0.08), tail=(0.08, 0.14), tail_drop=(0.02, 0.04),
        nose_lean=(0.3, 0.5), wheel_gap=(0.04, 0.055), tyre_width=(0.205, 0.225),
        rim_ratio=(0.58, 0.64),
        roofs=("van_windowed", "van_panel", "van_panel"),
        wheels=("steel", "steel", "hubcap", "hubcap", "spoke5", "spoke10"),
        headlights=("rect", "swept", "swept", "oval"),
        taillights=("vertical",),
        grilles=("wide", "slot", "arch", "split"),
        intakes=("slot", "wide", "none"),
        bumpers=("black", "black", "painted", "strip"),
        triangle_suggestion=34200, triangle_ceiling=171000,
        options={"roof_rack": 0.25, "mirror_black": 0.8, "pillar_black": 0.3,
                 "fog_lights": 0.15},
        paints="van",
    ),
}

# Paint: (hex, weight). Weights follow the world fleet: white, black, grey and
# silver make up about three cars in four.
PALETTES: dict[str, tuple[tuple[str, float], ...]] = {
    "car": (
        ("#f2f2ef", 14), ("#e8e6df", 7), ("#d9dadb", 3),          # whites
        ("#0d0e10", 14), ("#1b1c1f", 7),                          # blacks
        ("#5d6166", 8), ("#44484d", 6), ("#7b7f83", 4),            # greys
        ("#b6b9bc", 8), ("#a3a7aa", 5),                            # silvers
        ("#1f3a66", 4), ("#2c5d9a", 3), ("#16223b", 2),            # blues
        ("#9c1b1f", 4), ("#c4282a", 3), ("#5e1418", 2),            # reds
        ("#6b5a45", 2), ("#c7b79a", 2),                            # browns, beige
        ("#2f4f3a", 1.5), ("#c99a2e", 0.8), ("#d8641c", 0.7),      # green, gold, orange
    ),
    "van": (
        ("#f2f2ef", 40), ("#e8e6df", 10),
        ("#b6b9bc", 10), ("#5d6166", 8), ("#0d0e10", 6),
        ("#1f3a66", 6), ("#9c1b1f", 4), ("#2f4f3a", 2), ("#c99a2e", 1),
    ),
}
