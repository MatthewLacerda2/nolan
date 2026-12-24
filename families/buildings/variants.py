"""What the seed chose for a building, for its plan and its sidecar. No bpy."""
from dataclasses import dataclass, fields, replace


@dataclass(frozen=True)
class Variants:
    """Component, massing and dimension choices for one building, all picked by the seed. In the
    plan of a row building or a deco tower they say what was built, and are none, false, 0 or
    empty where it has no such part."""

    window: str          # glazing pattern, modelled on full faces
    lintel: str
    cornice: str
    paired: bool         # a bracketed cornice has its brackets in pairs
    door: str            # leaves of the street door: double | single
    door_style: str      # six_panel | four_panel | half_glass | full_glass (row styles, as are the
    transom: str         # none | light | bars                              nine after it)
    surround: str        # none | architrave | hood | pilasters | pediment
    stoop: str           # the steps up to the door: none | straight | side
    railing: str         # none | iron | balustrade | solid
    base_height: float   # how far the ground storey's floor is over the pavement
    under_door: bool     # a service door under the stoop
    shops: tuple[str, ...]     # layout of every shop, left to right (shopfront.LAYOUTS, or shutter)
    signs: tuple[str, ...]
    awnings: tuple[str, ...]
    courses: str
    shopfront_panes: int     # deco tower: the fewest in a shop window
    pier: str            # flat | ribbed | fluted | prow (deco tower), flat | panelled | fluted (shops)
    rhythm: str          # uniform | wide_center | paired_outer, or a deco tower's single | pair |
                         # triple, the windows between two piers
    rooftop: tuple[str, ...]   # the kinds of part on the roof, by name; none on a glass tower
    raised_parapet: bool
    attic: bool
    ground_shops: bool
    entrance_side: int   # 0 = left end, 1 = right end (side entrances)
    crown: str
    rear_flat: bool
    setback_shift: float
    bay_width: float     # the narrowest bay
    window_ratio: float
    sill: float
    head: float
    storey_height: float
    ground_height: float
    # massing (tower styles use the whole list; row styles only "slab")
    massing: str         # slab | podium | setbacks | notch | slot | shaft | shoulders
    corner: str          # square | stepped | chamfer (towers)
    corner_size: float   # share of the narrower side a corner cut takes
    setback_count: int
    podium: int          # storeys of podium
    notch: tuple[int, int]   # corner notch size in modules
    notch_corner: int
    slot_pick: float     # which full face gets the slot
    slot_width: int      # modules
    slot_depth: int      # modules
    curtain: str         # glass | spandrel | ribbon | fins (glass tower facade)
    fin_step: int        # a fin on every n-th bay boundary
    ground: str          # arcade | piers: the columns round a glass tower's lobby
    column: str          # round | square (arcade)
    lobby_doors: str     # revolving | swing
    lobby_stone: float   # odds that a side bay of the lobby is stone, not glass
    mechanical_shift: float   # moves the mechanical floors up or down
    mast: float          # height of the mast, as a share of the roof's
    lean: int            # side a wedge top rises to: 0 left, 1 right, 2 front, 3 back
    spandrel: str        # plain | ribbed | panel | chevron (deco tower)
    portal: str          # stepped | fluted | corbelled (deco tower)
    window_width: float  # the narrowest window
    loft_triple: bool    # storefront: wide triple window in the centre bays
    escape_front: bool
    escape_rear: bool
    escape_bays: int     # platform spans 1 or 2 bays
    escape_pick: float
    escape_dir: int


def only(v: Variants, **built: object) -> Variants:
    """The variants with the fields in `built` and nothing in any other, so that a choice this
    building has no use for never reads as something it has."""
    def nothing(value: object) -> object:
        if isinstance(value, tuple):
            return tuple(nothing(x) for x in value)
        return "none" if isinstance(value, str) else type(value)(0)

    return replace(v, **{f.name: built.get(f.name, nothing(getattr(v, f.name))) for f in fields(v)})
