"""Archetype rules as plain data. plan.py reads these; nothing here touches bpy.

Dimensions are metres. To add an archetype with a structure
that exists, copy one entry and tweak it; a new structure gets modules of its own.

The tuples of names (windows, lintels, cornices, ...) are the options the seed
picks from; repeat a name to make it more likely. The *_chance fields are the
probability that the seed turns that feature on.

Every archetype declares two triangle counts. `triangle_suggestion` is what a typical
seed takes on its `typical_lot`: a signal, printed beside the actual count, raised when
quality work needs more. `triangle_ceiling` is a hard limit the tests hold for the
largest spec the archetype accepts, set several times higher: reaching it means the
asset needs optimising, never trimming the shape to fit.
"""
from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class Style:
    """One archetype. Immutable."""

    label: str
    description: str
    # proportions
    bay_width: float            # target width of one window bay, m
    bays: tuple[int, int]       # min and max bays across a facade
    window_ratio: float         # window width as a fraction of its bay
    sill: float                 # window bottom above its storey floor, m
    ground_sill: float | None   # sill on the ground storey, None = same as sill
    head: float                 # gap between window top and storey top, m
    taper: float                # extra head gap on the top storey, m (windows shrink upwards)
    recess: float               # depth of the window reveal, m
    storey_height: float        # m
    ground_height: float        # storey 0 (parlor floor / shopfront / lobby), m
    # ground and entrance
    base_heights: tuple[float, ...]   # how far storey 0's floor is over the pavement, 0 = level
    base_storeys: int           # storeys at the bottom clad in the base colour
    basement: bool              # that height is a storey of its own, in stone, with windows if high
    door: bool                  # one entrance on the front
    entrance: str               # "stoop" | "surround" | "shop_side" (tall buildings get "lobby")
    entrance_pos: str           # "center" | "side"
    shopfront: bool             # storey 0 is glazed shopfront bays
    # massing
    setbacks: tuple[tuple[float, float], ...]  # (fraction of storeys, inset m)
    setback_jitter: float       # seeded shift of the setback fractions
    # seeded options
    windows: tuple[str, ...]    # glazing pattern (modelled where `glazing`: glazing.py)
    lintels: tuple[str, ...]
    cornices: tuple[str, ...]
    doors: tuple[str, ...]
    courses: tuple[str, ...]    # empty = never
    rhythms: tuple[str, ...]    # bay rhythm on the front
    crowns: tuple[str, ...]
    shops_chance: float         # ground-floor shops either side of the door
    attic_chance: float         # short top storey with small windows
    parapet_chance: float       # raised parapet block over the centre of the front
    rear_flat_chance: float     # setbacks leave the rear wall flush
    facade_colors: tuple[str, ...]
    trim_colors: tuple[str, ...]
    # lot rules
    face_levels: tuple[str, str, str, str]   # default level of front, back, left, right
    allowance: float            # how far a full face may project past its plane, m
    typical_lot: tuple[float, float, int]    # width, depth (m) and floors where the spec gives none
    max_width: float            # spec limits for this style
    max_floors: int
    massing: tuple[str, ...]    # allowed massing: slab podium setbacks notch slot shaft shoulders
    # triangle counts (see the module docstring)
    triangle_suggestion: int    # a typical seed on the typical lot
    coarser_suggestions: tuple[int, int]     # the same at levels 1 and 2
    triangle_ceiling: int       # the largest spec, every face full
    # optional extras
    glazing: bool = False            # full faces get the modelled glazing pattern
    blind_share: tuple[float, float] = (0.0, 0.0)   # share of a building's windows with a blind
    ac_share: tuple[float, float] = (0.0, 0.0)      # and with an air conditioner (sash windows)
    escape_chance: float = 0.0       # fire escape on the front
    escape_rear_chance: float = 0.0  # fire escape on a non-blank rear
    loft_triple_chance: float = 0.0  # wide triple window in the centre of the upper floors
    setbacks_min: int = 99           # fewest setbacks the seed may use (99 = all of them)
    layout: Literal["row", "glass", "deco"] = "row"  # which module plans it: plan.py tower.py deco.py
    curtains: tuple[str, ...] = ("glass",)   # tower facade variants
    curtain_colors: tuple[str, ...] = ()
    base_colors: tuple[str, ...] = ()        # of the stone base (empty = the trim colours)
    corners: tuple[str, ...] = ("square",)   # tower corners: square stepped chamfer
    grounds: tuple[str, ...] = ("arcade",)   # columns round a tower's lobby: arcade piers
    piers: tuple[str, ...] = ("none",)       # deco pier fronts: flat ribbed fluted prow; a storefront's: flat panelled fluted
    spandrels: tuple[str, ...] = ("none",)   # and what is cast between windows: plain ribbed panel chevron
    portals: tuple[str, ...] = ("none",)     # and the entrance: stepped fluted corbelled
    # the roof: the odds of each small part (roof.place.SMALL) and of a chimney at either side wall
    rooftop: tuple[tuple[str, float], ...] = ()
    chimney_chance: float = 0.0
    tank_chance: float = 0.0    # a tower that ends in a flat roof with a water tank, whatever crown it drew
    brick_colors: tuple[str, ...] = ("#8a4a38",)     # common brick: chimneys, bulkheads
    # what a pedestrian walks past, on the row styles
    door_styles: tuple[str, ...] = ("none",)     # leaves: six_panel four_panel half_glass full_glass
    transoms: tuple[str, ...] = ("none",)        # light over a street door: none light bars
    surrounds: tuple[str, ...] = ("none",)       # none architrave hood pilasters pediment
    stoops: tuple[str, ...] = ("none",)          # steps: straight side
    landing: float = 0.45                        # depth of a straight flight's landing at the door, m
    railings: tuple[str, ...] = ("none",)        # iron balustrade solid
    under_door_chance: float = 0.0               # a service door under the landing, where there is the height
    shop_layouts: tuple[str, ...] = ("none",)    # splayed centre side flush window (shopfront.LAYOUTS)
    awnings: tuple[str, ...] = ("none",)         # none open closed shallow
    shutter_chance: float = 0.0                  # a shop is closed behind its shutter
    awning_colors: tuple[str, ...] = ()
    door_colors: tuple[str, ...] = ()


ROW_LEVELS = ("full", "plain", "blank", "blank")   # street face, rear yard, party walls
FREE_LEVELS = ("full", "full", "full", "full")
ROW_LOT = (6.5, 14.0, 4)


STYLES = {
    "brownstone": Style(
        label="Brownstone",
        description="Row house on a raised base, tall stoop to the parlor floor, bracketed cornice",
        bay_width=2.1, bays=(2, 3), window_ratio=0.5,
        sill=0.62, ground_sill=0.35, head=0.5, taper=0.55, recess=0.3,
        storey_height=3.1, ground_height=3.8,
        base_heights=(1.75, 1.85, 1.9, 1.7, 0.74), base_storeys=0, basement=True, door=True,
        entrance="stoop", entrance_pos="side", shopfront=False,
        setbacks=(), setback_jitter=0.0,
        windows=("sash", "two_over_two", "sash"),
        lintels=("hood", "keystone", "surround", "flat"),
        cornices=("bracketed", "bracketed", "dentil", "modillion"),
        doors=("single", "double", "double"),
        courses=("every", "ground", "none", "alternate"),
        rhythms=("uniform",),
        crowns=("none",),
        shops_chance=0.0, attic_chance=0.0, parapet_chance=0.0,
        rear_flat_chance=0.0,
        facade_colors=("#6e4b35", "#7f5c40", "#5e4331"),
        trim_colors=("#9c8b76", "#b3a48e"),
        door_styles=("six_panel", "four_panel", "half_glass", "full_glass"),
        transoms=("light", "bars", "none"), surrounds=("hood", "pilasters", "pediment", "architrave"),
        stoops=("straight", "straight", "straight", "side"), landing=1.0, under_door_chance=0.62,
        railings=("iron", "iron", "balustrade", "solid"),
        door_colors=("#4a3020", "#1f2a24", "#20242b", "#5a1f1c", "#6a4526", "#22364a"),
        face_levels=ROW_LEVELS, allowance=3.6, typical_lot=ROW_LOT, max_width=40.0, max_floors=30, massing=("slab",),
        triangle_suggestion=3900, coarser_suggestions=(2900, 2250), triangle_ceiling=490000,
        glazing=True, blind_share=(0.2, 0.6),
        rooftop=(("skylight", 0.6), ("hatch", 0.45), ("pipe", 0.75)), chimney_chance=0.8,
        brick_colors=("#8a4a38", "#7a4334", "#9a6a4e", "#a3876a", "#6f4a3e"),
    ),
    "tenement": Style(
        label="Tenement",
        description="Wide red-brick walk-up, central door with surround, bracketed cornice",
        bay_width=2.3, bays=(3, 99), window_ratio=0.48,
        sill=0.8, ground_sill=None, head=0.4, taper=0.2, recess=0.25,
        storey_height=3.0, ground_height=3.1,
        base_heights=(0.0, 0.37, 0.55, 0.74), base_storeys=0, basement=False, door=True,
        entrance="surround", entrance_pos="center", shopfront=False,
        setbacks=(), setback_jitter=0.0,
        windows=("sash", "two_over_two", "casement", "sash"),
        lintels=("flat", "hood", "keystone", "sill_only", "surround"),
        cornices=("bracketed", "bracketed", "dentil", "corbelled", "parapet"),
        doors=("single", "double"),
        courses=("every", "alternate", "none", "ground"),
        rhythms=("uniform", "wide_center", "paired_outer"),
        crowns=("none",),
        shops_chance=0.4, attic_chance=0.3, parapet_chance=0.4,
        rear_flat_chance=0.0,
        facade_colors=("#8e3f2a", "#9a4b33", "#7a3424"),
        trim_colors=("#c8bfb0", "#d6cdbd"),
        face_levels=ROW_LEVELS, allowance=1.5, typical_lot=ROW_LOT, max_width=40.0, max_floors=30, massing=("slab",),
        triangle_suggestion=5300, coarser_suggestions=(3600, 2600), triangle_ceiling=1100000,
        escape_chance=0.8, escape_rear_chance=0.4,
        door_styles=("six_panel", "half_glass", "full_glass"), transoms=("light", "bars", "light"),
        surrounds=("pilasters", "hood", "architrave", "pediment"), stoops=("straight",), railings=("iron", "solid"),
        shop_layouts=("splayed", "centre", "side", "flush"), awnings=("none", "none", "open", "closed", "shallow"),
        shutter_chance=0.12,
        awning_colors=("#2f4a38", "#6e2420", "#22324d", "#9a8f78", "#3a3a3c", "#8a4a26"),
        door_colors=("#4a3020", "#1f2a24", "#20242b", "#5a1f1c", "#6a4526", "#22364a"),
        glazing=True, blind_share=(0.25, 0.7), ac_share=(0.03, 0.2),
        rooftop=(("skylight", 0.5), ("hatch", 0.35), ("pipe", 0.8)), chimney_chance=0.7,
        brick_colors=("#a2705a", "#6f3a2e", "#a88a6c", "#8a5a48", "#77706a"),
    ),
    "storefront": Style(
        label="Storefront loft",
        description="Mixed-use block: shops between iron piers, sign boards, loft windows above",
        bay_width=3.0, bays=(2, 99), window_ratio=0.78,
        sill=0.55, ground_sill=None, head=0.4, taper=0.1, recess=0.3,
        storey_height=3.4, ground_height=4.4,
        base_heights=(0.0,), base_storeys=1, basement=False, door=True,
        entrance="shop_side", entrance_pos="side", shopfront=True,
        setbacks=(), setback_jitter=0.0,
        windows=("two_over_two", "loft", "triple"),
        lintels=("flat", "hood", "sill_only", "surround"),
        cornices=("modillion", "corbelled", "dentil", "bracketed", "parapet"),
        doors=("single",),
        courses=("ground",),
        rhythms=("uniform", "uniform", "wide_center"),
        crowns=("none",),
        shops_chance=0.0, attic_chance=0.25, parapet_chance=0.5,
        rear_flat_chance=0.0,
        facade_colors=("#d8cbb0", "#b9b3a6", "#c7bfa8"),
        trim_colors=("#4b4f57", "#5a5e66"),
        face_levels=ROW_LEVELS, allowance=1.5, typical_lot=ROW_LOT, max_width=40.0, max_floors=30, massing=("slab",),
        triangle_suggestion=3900, coarser_suggestions=(2700, 2150), triangle_ceiling=1000000,
        escape_chance=0.35, escape_rear_chance=0.25, loft_triple_chance=0.4,
        door_styles=("four_panel", "half_glass", "full_glass"), transoms=("light", "bars"),
        piers=("flat", "panelled", "fluted"),
        shop_layouts=("splayed", "splayed", "centre", "side", "flush"),
        awnings=("none", "none", "open", "closed", "shallow"), shutter_chance=0.1,
        awning_colors=("#2f4a38", "#6e2420", "#22324d", "#9a8f78", "#3a3a3c", "#8a4a26"),
        door_colors=("#4a3020", "#1f2a24", "#20242b", "#5a1f1c", "#6a4526", "#22364a"),
        glazing=True, blind_share=(0.1, 0.5),
        rooftop=(("skylight", 0.5), ("hatch", 0.25), ("unit", 0.7), ("pipe", 0.65)), chimney_chance=0.45,
        brick_colors=("#9a5a44", "#8a4a38", "#a88a6c", "#857a6e"),
    ),
    "deco_setback": Style(
        label="Art Deco setback",
        description="Limestone or brick tower: piers past the parapet, dark spandrels, setbacks, a portal and a crown",
        # laid out by deco.py: its bays come from `rhythms` (deco.RHYTHMS), not from these
        bay_width=2.6, bays=(1, 99), window_ratio=0.55,
        sill=0.85, ground_sill=None, head=0.4, taper=0.0, recess=0.5,
        storey_height=3.6, ground_height=5.0,
        base_heights=(0.0,), base_storeys=2, basement=False, door=True,
        entrance="lobby", entrance_pos="center", shopfront=False,
        setbacks=((0.48, 3.0), (0.66, 6.0), (0.82, 9.0)), setback_jitter=0.07,
        windows=("casement", "transom", "sash"),
        lintels=("none",),
        cornices=("none",),
        doors=("double",),
        courses=(),
        rhythms=("single", "pair", "pair", "triple"),
        crowns=("ziggurat", "fins", "lantern", "pyramid"),
        corners=("square", "stepped"),
        shops_chance=0.0, attic_chance=0.0, parapet_chance=0.0,
        rear_flat_chance=0.3,
        # limestone, pale grey stone, buff brick; terracotta one in nine
        facade_colors=("#bfb6a2", "#b5ad9d", "#c8c0b0", "#aeaaa1", "#a3a19b", "#ab9674", "#a08867",
                       "#94806a", "#a88268"),
        # the spandrels: dark bronze, black iron, dull aluminium, green copper
        trim_colors=("#453d34", "#33363a", "#6f7274", "#4f5a52", "#574539"),
        base_colors=("#b8ae9b", "#c4bcab", "#9d9991", "#8a8279"),
        face_levels=FREE_LEVELS, allowance=1.5, typical_lot=(24.0, 30.0, 23), max_width=40.0, max_floors=30,
        massing=("setbacks", "setbacks", "shaft", "shoulders"), setbacks_min=2,
        triangle_suggestion=115000, coarser_suggestions=(17500, 12500), triangle_ceiling=1500000,
        layout="deco", glazing=True, blind_share=(0.1, 0.4),
        piers=("flat", "ribbed", "fluted", "prow"),
        spandrels=("plain", "ribbed", "panel", "chevron"),
        portals=("stepped", "fluted", "corbelled"),
        rooftop=(("unit", 0.85), ("pipe", 0.7)), tank_chance=0.17,
        brick_colors=("#a88a6c", "#94806a", "#a3988a", "#8a6a54"),
    ),
    "glass_tower": Style(
        label="Glass tower",
        description="Modern office tower: curtain wall on a module grid, lobby behind columns, louvred plant floors",
        bay_width=1.5, bays=(3, 99), window_ratio=1.0,
        sill=0.0, ground_sill=None, head=0.0, taper=0.0, recess=0.0,
        storey_height=3.9, ground_height=7.8,
        base_heights=(0.0,), base_storeys=0, basement=False, door=True,
        entrance="lobby", entrance_pos="center", shopfront=False,
        setbacks=((0.68, 4.5), (0.86, 9.0)), setback_jitter=0.06,
        windows=("curtain",),
        lintels=("none",),
        cornices=("none",),
        doors=("double",),
        courses=(),
        rhythms=("uniform",),
        crowns=("louvred", "stepped", "screen", "frame", "wedge"),
        corners=("square", "square", "stepped", "chamfer"), grounds=("arcade", "piers"),
        shops_chance=0.0, attic_chance=0.0, parapet_chance=0.0,
        rear_flat_chance=0.0,
        facade_colors=("#6c7278", "#565c63", "#b9b4a8", "#8c8577", "#d0cdc4"),
        trim_colors=("#2b2f33", "#3a3f45", "#6a5540", "#9da2a5", "#c9cac7"),
        base_colors=("#8f8c86", "#55524f", "#b5ab98", "#726a61"),
        face_levels=FREE_LEVELS, allowance=1.5, typical_lot=(40.0, 36.0, 38), max_width=90.0, max_floors=60,
        massing=("slab", "podium", "setbacks", "setbacks", "notch", "slot"),
        triangle_suggestion=11200, coarser_suggestions=(6500, 5200), triangle_ceiling=100000,
        setbacks_min=1,
        layout="glass",
        curtains=("glass", "spandrel", "ribbon", "fins"),
        curtain_colors=("#4a7a96", "#3f6f8a", "#5a8c8f", "#2f5568", "#5d6d74", "#7fa3b3", "#54483a"),
    ),
}
