"""Facade plan: turns a BuildingSpec into tiers, cutters and parts.

Pure bookkeeping, no bpy, so the layout can be reasoned about and tested on
its own. Conventions: Z is up, the footprint is centred on the origin, the
street ("front") faces -Y, and the building stands on z = 0.

Everything is an axis-aligned box given as (lo, hi) corner tuples, except the
fire-escape bars, slats and stairs, which are quads given by four corners. A box may
list only the faces that can be seen (`Box.faces`); hidden faces are not built.

Each face has a level (see spec.py): full, plain or blank. Cornices, courses
and copings run along full faces only. Each face has one bay grid, shared by
every storey; a setback tier keeps whole bays of the grid below.

Order of work in plan_building:
  storeys -> bay grids -> tiers (setbacks snapped to the grid, clad base
  storeys) -> openings and their parts per face level -> courses, piers,
  spandrels, tower overlays -> cornice, raised parapet, bulkhead, crown ->
  stoop -> fire escapes.
"""
import random
from dataclasses import asdict, dataclass, replace
from typing import Literal

from .face import (FACES, NO_BACK, OUT_ONLY, STEP_FACES, U_AXIS, Bay, Box, BoxRole, Opening,
                   OpeningKind, Quad, Vec3, face_box,
                   face_ring)
from .fire_escape import Escape, escape_run, fire_escape
from .glazing import air_conditioner_fits, glaze
from .spec import BuildingSpec
from .styles import STYLES, Style
from .windows import (DRESS_REACH, FRAME, bar, frame_ring, framed, pane, window_dressing)

PLAN_VERSION: int = 2

CUTTER_OVERSHOOT: float = 0.3          # cutters poke this far out past the wall
DOOR_RECESS: float = 0.3
SHOPFRONT_RECESS: float = 0.45
STALL_RISER: float = 0.5               # solid wall under the shop glass
SHOP_HEAD: float = 0.7                 # wall above the shop glass (fascia zone)
FASCIA_HEIGHT: float = 0.6
FASCIA_OUT: float = 0.22
GROUND_PIER: float = 0.35              # pier width between shop bays
STOOP_STEP: float = 0.2                # target riser height
STOOP_RUN: float = 0.28
STOOP_MAX_WIDTH: float = 1.8
STOOP_CHEEK: float = 0.22              # stepped side wall of the stoop
PARAPET_HEIGHT: float = 0.7
PARAPET_THICK: float = 0.25
PIER_WIDTH: float = 0.25
CORNICE_OUT: float = 0.25
CORNICE_IN: float = 0.15
# how much of a window a drawn blind covers; most stop part-way
BLINDS: tuple[float, ...] = (0.2, 0.3, 0.35, 0.45, 0.5, 0.65, 0.8, 1.0)
LOBBY_FLOORS: int = 8                  # buildings this tall get a lobby entrance

# entrance type -> (door width, door height, wall margin each side within its bay)
ENTRANCES: dict[str, tuple[float, float, float]] = {
    "stoop": (1.2, 2.6, 0.4),
    "surround": (1.3, 2.4, 0.5),
    "shop_side": (1.0, 2.3, 0.225),
    "lobby": (3.2, 3.4, 0.6),
}


@dataclass(frozen=True)
class Tier:
    lo: Vec3
    hi: Vec3
    role: Literal["facade", "base", "curtain"]   # material of the solid
    cutters: tuple[Box, ...]          # role "cut", subtracted from this solid


@dataclass(frozen=True)
class Variants:
    """Component, massing and dimension choices for one building, all picked by the seed."""

    window: str          # glazing pattern; modelled on full faces of the row styles
    lintel: str
    cornice: str
    door: str
    courses: str
    shopfront_panes: int
    sign_band: bool
    piers: bool
    rhythm: str
    bulkhead: bool
    bulkhead_pos: tuple[float, float]
    raised_parapet: bool
    attic: bool
    ground_shops: bool
    entrance_side: int   # 0 = left end, 1 = right end (side entrances)
    shopdoor_phase: int
    crown: str
    rear_flat: bool
    setback_shift: float
    bay_width: float
    window_ratio: float
    sill: float
    head: float
    storey_height: float
    ground_height: float
    # massing (tower styles use the whole list; row styles only "slab")
    massing: str         # slab | podium | setbacks | notch | slot
    setback_count: int
    podium: int          # storeys of podium
    notch: tuple[int, int]   # corner notch size in modules
    notch_corner: int
    slot_pick: float     # which full face gets the slot
    slot_width: int      # modules
    slot_depth: int      # modules
    curtain: str         # glass | spandrel | ribbon | fins (glass tower facade)
    fin_step: int        # a fin on every n-th bay boundary
    loft_triple: bool    # storefront: wide triple window in the centre bays
    escape_front: bool
    escape_rear: bool
    escape_bays: int     # platform spans 1 or 2 bays
    escape_pick: float
    escape_dir: int


BayRow = tuple[int, str, tuple[tuple[float, float], ...]]   # (tier index, face, bays)


@dataclass(frozen=True)
class Plan:
    spec: BuildingSpec
    tiers: tuple[Tier, ...]
    parts: tuple[Box, ...]            # every other role, added not cut
    quads: tuple[Quad, ...]
    openings: tuple[Opening, ...]
    colors: dict[str, str]            # role -> hex colour
    variants: Variants
    storeys: tuple[tuple[float, float], ...]  # (floor z, height) per storey
    entrance: str                     # entrance type, "" if none
    roof_levels: tuple[float, ...]    # z of upward faces that get the roof material
    levels: dict[str, str]            # face -> full | plain | blank
    allowance: float                  # how far full faces may project past their plane
    bays: tuple[BayRow, ...]          # bay grid of every tier and face
    escapes: tuple[Escape, ...]
    modules: dict[str, float]         # curtain-wall module width per face (towers)


# ---------- seeded choices -------------------------------------------------

def _stream(spec: BuildingSpec, concern: str) -> random.Random:
    """One random stream per concern, so the archetypes and concerns don't share draws."""
    return random.Random(f"{spec.archetype}:{concern}:{spec.seed}")


def pick_variants(st: Style, spec: BuildingSpec) -> Variants:
    trim, dims, mass = _stream(spec, "trim"), _stream(spec, "dims"), _stream(spec, "massing")
    extra = _stream(spec, "extra")

    def jitter(base: float, amount: float) -> float:
        return round(base + dims.uniform(-amount, amount), 3)

    def chance(p: float) -> bool:
        return mass.random() < p

    piers = trim.random() < st.piers_chance
    courses = "none" if piers or not st.courses else trim.choice(st.courses)
    ground_shops = chance(st.shops_chance)
    return Variants(
        window=trim.choice(st.windows),
        lintel="none" if piers else trim.choice(st.lintels),
        cornice=trim.choice(st.cornices),
        door=trim.choice(st.doors),
        courses=courses,
        shopfront_panes=trim.randint(2, 4),
        sign_band=trim.random() < st.sign_band_chance or ground_shops,
        piers=piers,
        rhythm=mass.choice(st.rhythms),
        bulkhead=chance(st.bulkhead_chance),
        bulkhead_pos=(round(mass.random(), 3), round(mass.random(), 3)),
        raised_parapet=chance(st.parapet_chance),
        attic=chance(st.attic_chance),
        ground_shops=ground_shops,
        entrance_side=mass.randint(0, 1),
        shopdoor_phase=mass.randint(0, 1),
        crown=mass.choice(st.crowns),
        rear_flat=chance(st.rear_flat_chance),
        setback_shift=round(mass.uniform(-st.setback_jitter, st.setback_jitter), 3),
        bay_width=jitter(st.bay_width, 0.12 * st.bay_width),
        window_ratio=jitter(st.window_ratio, 0.06),
        sill=jitter(st.sill, 0.1),
        head=round(st.head + dims.uniform(0.0, 0.15), 3),
        storey_height=jitter(st.storey_height, 0.15),
        ground_height=jitter(st.ground_height, 0.2) + (0.6 if ground_shops else 0.0),
        massing=extra.choice(st.massing),
        setback_count=extra.randint(min(st.setbacks_min, len(st.setbacks)), len(st.setbacks))
        if st.setbacks else 0,
        podium=extra.randint(2, 5),
        notch=(extra.randint(2, 3), extra.randint(2, 3)),
        notch_corner=extra.randint(0, 3),
        slot_pick=round(extra.random(), 3),
        slot_width=extra.randint(1, 3),
        slot_depth=extra.randint(2, 3),
        curtain=extra.choice(st.curtains),
        fin_step=extra.randint(1, 2),
        loft_triple=extra.random() < st.loft_triple_chance,
        escape_front=extra.random() < st.escape_chance,
        escape_rear=extra.random() < st.escape_rear_chance,
        escape_bays=extra.randint(1, 2),
        escape_pick=round(extra.random(), 3),
        escape_dir=extra.randint(0, 1),
    )


def _pick_colors(st: Style, spec: BuildingSpec) -> dict[str, str]:
    """The palette comes from color_seed (default: seed), so geometry and paint vary apart."""
    cs = spec.seed if spec.color_seed is None else spec.color_seed
    rng = random.Random(f"{spec.archetype}:colors:{cs}")
    colors = {
        "facade": rng.choice(st.facade_colors),
        "trim": rng.choice(st.trim_colors),
        "base": rng.choice(st.trim_colors),
        "roof": "#3b3a38",
        "frame": rng.choice(("#e6e0d2", "#23262a", "#3e5247", "#6b2f28")),
        "glass": "#20282e",
        "door": "#4a3020",
        "metal": "#26292c",
        "curtain": rng.choice(st.curtain_colors) if st.curtain_colors else "#5d7385",
    }
    colors["blind"] = rng.choice(("#b9b09c", "#c4c1b8", "#a08c6c", "#8d9088"))
    colors["ac"] = rng.choice(("#b8b3a4", "#a3a6a6", "#c6c1b4"))
    if st.curtain:
        colors["frame"] = "#2b2f33"
    return colors


# ---------- doors and shopfronts --------------------------------------------

def _door_parts(lo: Vec3, hi: Vec3, o: Opening, style: str) -> list[Box]:
    """Frame, leaf (or leaves) and optional transom / hood for a street door."""
    depth = 0.18

    def box(u0: float, u1: float, z0: float, z1: float, role: BoxRole, keep: tuple[str, ...],
            off: float = 0.0, thick: float = 0.05) -> Box:
        return face_box(lo, hi, o.face, u0, u1, z0, z1, -depth - off, -depth - off - thick,
                         role, keep)

    iu0, iu1, top = o.u0 + 0.08, o.u1 - 0.08, o.z1 - 0.08
    parts = [box(o.u0, iu0, o.z0, o.z1, "frame", ("out", "u+"), thick=0.12),
             box(iu1, o.u1, o.z0, o.z1, "frame", ("out", "u-"), thick=0.12),
             box(iu0, iu1, top, o.z1, "frame", ("out", "z-"), thick=0.12)]
    leaf_top = top
    if style == "transom":
        leaf_top = o.z0 + 0.8 * (o.z1 - o.z0)
        parts.append(box(iu0, iu1, leaf_top, leaf_top + 0.07, "frame", ("out", "z-", "z+"), thick=0.12))
        parts.append(box(iu0, iu1, leaf_top + 0.07, top, "glass", OUT_ONLY, 0.02, 0.03))
    if style == "double":
        parts.append(box(iu0, o.uc - 0.02, o.z0, leaf_top, "door", OUT_ONLY))
        parts.append(box(o.uc + 0.02, iu1, o.z0, leaf_top, "door", OUT_ONLY))
        parts.append(box(o.uc - 0.02, o.uc + 0.02, o.z0, leaf_top, "frame", OUT_ONLY))
    else:
        parts.append(box(iu0, iu1, o.z0, leaf_top, "door", OUT_ONLY))
    if style == "hood":
        parts.append(face_box(lo, hi, o.face, o.u0 - 0.25, o.u1 + 0.25,
                               o.z1 + 0.02, o.z1 + 0.18, 0.4, 0.0, "trim", NO_BACK))
    return parts


def _entrance_parts(lo: Vec3, hi: Vec3, o: Opening, v: Variants) -> list[Box]:
    def trim(u0: float, u1: float, z0: float, z1: float, out: float) -> Box:
        return face_box(lo, hi, o.face, u0, u1, z0, z1, out, 0.0, "trim", NO_BACK)

    if o.variant == "lobby":
        # glazed double doors under a transom, metal kick plates, canopy slab
        door_frac = min(0.75, 2.3 / (o.z1 - o.z0))
        parts = framed(lo, hi, o.face, o.u0, o.u1, o.z0, o.z1, 0.6 * o.recess,
                        (0.25, 0.5, 0.75), (door_frac,))
        for a, b in ((o.u0 + 0.8, o.uc - 0.03), (o.uc + 0.03, o.u1 - 0.8)):
            parts.append(face_box(lo, hi, o.face, a, b, o.z0 + FRAME, o.z0 + 0.35,
                                   -0.6 * o.recess + 0.01, -0.6 * o.recess - 0.02, "door", OUT_ONLY))
        parts.append(trim(o.u0 - 0.4, o.u1 + 0.4, o.z1 + 0.15, o.z1 + 0.35, 1.2))
        return parts
    if o.variant == "shop_side":
        return _door_parts(lo, hi, o, "transom")
    if o.variant == "surround":
        style = "single" if v.door == "hood" else v.door
        # the surround fills the bay: pilasters out to the bay edge (0.26 to 0.7 wide)
        spare = (o.bay_u1 - o.bay_u0 - (o.u1 - o.u0)) / 2 if o.bay_u1 > o.bay_u0 else 0.5
        side = min(0.7, max(0.26, spare - 0.16))
        return _door_parts(lo, hi, o, style) + [
            trim(o.u0 - 0.06 - side, o.u0 - 0.06, o.z0, o.z1 + 0.1, 0.12),
            trim(o.u1 + 0.06, o.u1 + 0.06 + side, o.z0, o.z1 + 0.1, 0.12),
            trim(o.u0 - 0.16 - side, o.u1 + 0.16 + side, o.z1 + 0.1, o.z1 + 0.42, 0.18),
        ]
    return _door_parts(lo, hi, o, v.door)  # stoop door


def _shopdoor_parts(lo: Vec3, hi: Vec3, o: Opening) -> list[Box]:
    """Shop bay with a recessed door in the middle: glass either side, transom over."""
    depth = 0.6 * o.recess
    iu0, iu1, iz0, iz1 = o.u0 + FRAME, o.u1 - FRAME, o.z0 + FRAME, o.z1 - FRAME
    d0, d1 = o.uc - 0.5, o.uc + 0.5
    dz = min(o.z0 + 2.3, iz1 - 0.4)
    parts = frame_ring(lo, hi, o.face, o.u0, o.u1, o.z0, o.z1, depth)
    parts += [bar(lo, hi, o.face, d0 - FRAME, d0, iz0, iz1, depth),
              bar(lo, hi, o.face, d1, d1 + FRAME, iz0, iz1, depth),
              bar(lo, hi, o.face, d0, d1, dz, dz + FRAME, depth)]
    if d0 - FRAME - iu0 > 0.1:
        parts.append(pane(lo, hi, o.face, iu0, d0 - FRAME, iz0, iz1, depth))
        parts.append(pane(lo, hi, o.face, d1 + FRAME, iu1, iz0, iz1, depth))
    parts.append(pane(lo, hi, o.face, d0, d1, dz + FRAME, iz1, depth))
    parts.append(face_box(lo, hi, o.face, d0, d1, iz0, dz, -depth - 0.1, -depth - 0.15,
                           "door", OUT_ONLY))
    return parts


def _opening_boxes(lo: Vec3, hi: Vec3, o: Opening, v: Variants, glazing: bool) -> tuple[Box, list[Box]]:
    """Return (cutter, [added parts]) for one opening. `glazing` models the window's
    pattern (glazing.py); otherwise a window is a frame and one pane."""
    z0 = o.z0 - 0.2 if o.kind in ("door", "shopdoor") else o.z0
    cutter = face_box(lo, hi, o.face, o.u0, o.u1, z0, o.z1,
                       CUTTER_OVERSHOOT, -o.recess, "cut")
    if o.kind == "door":
        return cutter, _entrance_parts(lo, hi, o, v)
    if o.kind == "shopdoor":
        return cutter, _shopdoor_parts(lo, hi, o)
    if o.kind == "shopfront":
        n = v.shopfront_panes
        return cutter, framed(lo, hi, o.face, o.u0, o.u1, o.z0, o.z1, 0.6 * o.recess,
                               tuple(k / n for k in range(1, n)), (0.76,))
    if glazing:
        parts = glaze(lo, hi, o, v.window)
    else:
        parts = framed(lo, hi, o.face, o.u0, o.u1, o.z0, o.z1, 0.6 * o.recess)
    return cutter, parts + window_dressing(lo, hi, o)


# ---------- layout ---------------------------------------------------------

def _layout(st: Style, v: Variants, u0: float, u1: float, rhythm: str,
            entrance_width: float | None, entrance_pos: str, narrow: bool = False) -> list[Bay]:
    """Split one facade into bays. The entrance bay (if any) is made wide
    enough for the entrance (exactly that wide if `narrow`) and the other bays
    share what is left."""
    total = u1 - u0
    nb = min(max(round(total / v.bay_width), st.bays[0]), st.bays[1])
    nb = max(nb, 1)
    while True:
        w = [1.0] * nb
        if rhythm == "wide_center" and nb >= 3 and nb % 2 == 1:
            w[nb // 2] = 1.5
        if rhythm == "paired_outer" and nb >= 3:
            w[0] = w[-1] = 1.6
        ent = None
        if entrance_width:
            ent = nb // 2 if entrance_pos == "center" else (0 if v.entrance_side == 0 else nb - 1)
        widths = [total * x / sum(w) for x in w]
        if ent is not None and nb > 1 and (narrow or widths[ent] < entrance_width):
            rest = total - entrance_width
            others = sum(x for i, x in enumerate(w) if i != ent)
            widths = [entrance_width if i == ent else rest * x / others for i, x in enumerate(w)]
        if nb == 1 or min(widths) >= 1.2:
            break
        nb -= 1
    bays: list[Bay] = []
    u = u0
    for i, bw in enumerate(widths):
        paired = rhythm == "paired_outer" and nb >= 3 and i in (0, nb - 1)
        k = 2 if paired or bw >= 1.7 * v.bay_width else 1
        bays.append(Bay(u, u + bw, k, i == ent))
        u += bw
    return bays


def _module_layout(u0: float, u1: float, module: float, odd: bool, entrance: bool) -> list[Bay]:
    """Curtain-wall modules: a whole number of equal bays near `module` wide.
    `odd` makes the count odd, so the centre module can take the entrance."""
    total = u1 - u0
    nb = max(2, round(total / module))
    if odd:
        nb = max(3, nb)
        nb += 1 - nb % 2
    w = total / nb
    return [Bay(u0 + i * w, u0 + (i + 1) * w, 1, entrance and i == nb // 2) for i in range(nb)]


def _bounds(bays: list[Bay]) -> list[float]:
    return [b.u0 for b in bays] + [bays[-1].u1]


def _slice(bays: list[Bay], a: float, b: float) -> list[Bay]:
    """The whole bays of a grid that lie between a and b."""
    return [x for x in bays if x.u0 >= a - 1e-6 and x.u1 <= b + 1e-6]


def _snap(value: float, bounds: list[float]) -> float:
    return min(bounds, key=lambda x: abs(x - value))


def _window_spans(bay: Bay, v: Variants, ratio: float) -> list[tuple[float, float]]:
    """The windows of one bay, each kept DRESS_REACH inside the bay so its sill and
    head stay inside the bay too (and so off a party wall at the end of a facade)."""
    uc, bw = (bay.u0 + bay.u1) / 2, bay.u1 - bay.u0
    room = bw / 2 - DRESS_REACH      # how far from the centre a window may reach
    if bay.windows == 1:
        ww = min(min(bw, 1.3 * v.bay_width) * ratio, 2 * room)
        return [(uc - ww / 2, uc + ww / 2)]
    gap = 0.3
    ww = min(bw * ratio * 0.55, room - gap / 2)
    return [(uc - gap / 2 - ww, uc - gap / 2), (uc + gap / 2, uc + gap / 2 + ww)]


def _window_z(st: Style, v: Variants, storey: int, n: int, z: float, h: float
              ) -> tuple[float, float, float]:
    """(bottom, top, width ratio) of the windows on one storey."""
    sill, head, ratio = v.sill, v.head, v.window_ratio
    if storey == 0 and st.ground_sill is not None:
        sill = st.ground_sill
    if n > 1:
        head += st.taper * storey / (n - 1)
    if v.attic and n >= 4 and storey == n - 1:
        sill, head, ratio = 0.5, 0.3, ratio * 0.8
    return z + sill, z + h - head, ratio


# ---------- the plan -------------------------------------------------------

def plan_building(spec: BuildingSpec) -> Plan:
    st: Style = STYLES[spec.archetype]
    v = pick_variants(st, spec)
    colors = _pick_colors(st, spec)
    levels = spec.face_levels()
    full = tuple(f for f in FACES if levels[f] == "full")

    # storeys
    n = spec.floors
    w2, d2 = spec.width / 2, spec.depth / 2
    heights: list[float] = [v.storey_height] * n
    heights[0] = v.ground_height
    if v.attic and n >= 4:
        heights[-1] = round(0.8 * v.storey_height, 3)
    storey_z: list[float] = []
    z = st.base_height
    for h in heights:
        storey_z.append(z)
        z += h
    top = z

    # entrance (street face only, and only if the front is a full face)
    entrance = ""
    if st.door and levels["front"] == "full":
        entrance = "lobby" if n >= LOBBY_FLOORS else st.entrance
    door_w, door_h, margin = ENTRANCES.get(entrance, (0.0, 0.0, 0.0))
    if entrance == "stoop" and v.door == "double":
        door_w = 1.5
    if entrance == "lobby":
        door_w = min(door_w, spec.width - 2 * margin)
        door_h = min(door_h, heights[0] - 0.6)
    if entrance == "shop_side":
        door_h = max(door_h, heights[0] - SHOP_HEAD)   # door and transom fill the bay
    entrance_bay = door_w + 2 * margin if entrance else None

    # one bay grid per face, shared by every storey and tier
    if st.curtain:
        grid_x = _module_layout(-w2, w2, v.bay_width, True, bool(entrance))
        grid_back = _module_layout(-w2, w2, v.bay_width, True, False)
        grid_y = _module_layout(-d2, d2, v.bay_width, False, False)
        if entrance:   # the lobby glazing fills the three centre modules, floor to ceiling
            door_w = 3 * (grid_x[0].u1 - grid_x[0].u0) - 0.5
            door_h = heights[0] - 0.8
    else:
        grid_x = _layout(st, v, -w2, w2, v.rhythm, entrance_bay, st.entrance_pos,
                         entrance == "shop_side")
        grid_back = [Bay(b.u0, b.u1, b.windows) for b in grid_x]
        grid_y = _layout(st, v, -d2, d2, "uniform", None, st.entrance_pos)
    grids = {"front": grid_x, "back": grid_back, "left": grid_y, "right": grid_y}
    bx, by = _bounds(grid_x), _bounds(grid_y)
    modules = ({"front": grid_x[0].u1 - grid_x[0].u0, "back": grid_back[0].u1 - grid_back[0].u0,
                "left": grid_y[0].u1 - grid_y[0].u0, "right": grid_y[0].u1 - grid_y[0].u0}
               if st.curtain else {})

    # tower voids (corner notch or vertical slot), sized in whole modules
    ov = CUTTER_OVERSHOOT
    cut_rects: list[tuple[float, float, float, float]] = []
    if st.curtain:
        nbx, nby = len(bx) - 1, len(by) - 1
        if v.massing == "notch" and n >= 3:
            nx, ny = v.notch
            if nbx >= 2 * nx + 1 and nby >= 2 * ny + 1:
                xa, xb = (-w2 - ov, bx[nx]) if v.notch_corner % 2 == 0 else (bx[-1 - nx], w2 + ov)
                ya, yb = (-d2 - ov, by[ny]) if v.notch_corner // 2 == 0 else (by[-1 - ny], d2 + ov)
                cut_rects.append((xa, ya, xb, yb))
        elif v.massing == "slot" and n >= 3 and full:
            face = full[min(len(full) - 1, int(v.slot_pick * len(full)))]
            m = v.slot_depth
            along, across = (nbx, nby) if face in ("front", "back") else (nby, nbx)
            k = v.slot_width
            k += (along - k) % 2          # centred on the face
            if k <= along - 2 and across >= 2 * m + 1:
                i0 = (along - k) // 2
                if face in ("front", "back"):
                    ya, yb = (-d2 - ov, by[m]) if face == "front" else (by[-1 - m], d2 + ov)
                    cut_rects.append((bx[i0], ya, bx[i0 + k], yb))
                else:
                    xa, xb = (-w2 - ov, bx[m]) if face == "left" else (bx[-1 - m], w2 + ov)
                    cut_rects.append((xa, by[i0], xb, by[i0 + k]))
        if v.massing in ("notch", "slot") and not cut_rects:
            v = replace(v, massing="slab")
        if v.massing == "podium" and n < v.podium + 3:
            v = replace(v, massing="slab")
        if cut_rects:
            v = replace(v, curtain="glass")   # bands and fins would float across the void

    def cut_boxes(z0: float, z1: float) -> list[Box]:
        return [Box("cut", (xa, ya, z0 - ov), (xb, yb, z1 + ov)) for xa, ya, xb, yb in cut_rects]

    # tiers: setbacks (seed shifts them, snapped to the grid) and clad base storeys
    bs = min(st.base_storeys, n - 1) if n > 1 else st.base_storeys
    steps: list[tuple[int, float]] = []
    if v.massing == "setbacks":
        for frac, inset in st.setbacks[:v.setback_count]:
            idx = round((frac + v.setback_shift) * n)
            if max(bs, 1) <= idx < n and (not steps or idx > steps[-1][0]):
                steps.append((idx, inset))
    elif v.massing == "podium":
        steps.append((v.podium, max(3.0, 0.15 * min(spec.width, spec.depth))))
    deepest = max((m for _, m in steps), default=0.0)
    cap = 0.25 * min(spec.width, spec.depth)
    scale = min(1.0, cap / deepest) if deepest > 0 else 1.0

    Footprint = tuple[float, float, float, float]   # x0, x1, y0, y1
    whole: Footprint = (-w2, w2, -d2, d2)

    def footprint(ins: float) -> Footprint | None:
        """The footprint inset by about `ins`, moved to the nearest bay boundaries."""
        x0, x1 = _snap(-w2 + ins, bx), _snap(w2 - ins, bx)
        y0 = _snap(-d2 + ins, by)
        y1 = d2 if v.rear_flat else _snap(d2 - ins, by)
        return (x0, x1, y0, y1) if x1 > x0 and y1 > y0 else None

    kept: list[tuple[int, Footprint]] = []
    prev = whole
    for idx, ins in steps:
        fp = footprint(ins * scale)
        if fp is not None and fp != prev:
            kept.append((idx, fp))
            prev = fp

    def footprint_at(s: int) -> Footprint:
        fp = whole
        for idx, f in kept:
            if idx <= s:
                fp = f
        return fp

    starts = sorted({0, *(i for i, _ in kept), *([bs] if 0 < bs < n else []),
                     *([1] if st.curtain and n > 1 else [])})

    tiers: list[Tier] = []
    main_tiers: list[Tier] = []
    main_bays: list[dict[str, list[Bay]]] = []
    parts: list[Box] = []
    quads: list[Quad] = []
    openings: list[Opening] = []
    roof_levels: list[float] = []
    bay_rows: list[BayRow] = []
    escapes: list[Escape] = []

    def record(index: int, tb: dict[str, list[Bay]]) -> None:
        for face in FACES:
            bay_rows.append((index, face, tuple((round(b.u0, 4), round(b.u1, 4))
                                                for b in tb[face])))

    def tier_bays(lo: Vec3, hi: Vec3) -> dict[str, list[Bay]]:
        """Bays of every face of a tier: the whole bays of the grid between its edges."""
        return {f: _slice(grids[f], lo[U_AXIS[f]], hi[U_AXIS[f]]) for f in FACES}

    # which bays the fire escapes hang over (front on a full face, rear unless blank)
    runs: dict[str, list[Bay]] = {}
    for face, wanted in (("front", v.escape_front), ("back", v.escape_rear)):
        if wanted and levels[face] != "blank" and not st.curtain and n >= 2:
            runs[face] = escape_run(grids[face], v.escape_bays, v.escape_pick)

    dress_rng = _stream(spec, "windows")
    blind_share, ac_share = dress_rng.uniform(*st.blind_share), dress_rng.uniform(*st.ac_share)

    def dressed(o: Opening) -> Opening:
        """The window with its seeded blind and air conditioner. Every window takes the
        same number of draws, so one window's outcome never shifts the next one's."""
        blind, ac, height = dress_rng.random(), dress_rng.random(), dress_rng.choice(BLINDS)
        under = any(b.u0 < o.u1 and o.u0 < b.u1 for b in runs.get(o.face, ()))
        return replace(o, blind=height if blind < blind_share else 0.0,
                       air_conditioner=ac < ac_share and not under
                       and air_conditioner_fits(o, v.window))

    def add_opening(lo: Vec3, hi: Vec3, o: Opening, cutters: list[Box]) -> None:
        glazing = st.glazing and o.kind == "window" and levels[o.face] == "full"
        if glazing:
            o = dressed(o)
        openings.append(o)
        cut, extra = _opening_boxes(lo, hi, o, v, glazing)
        cutters.append(cut)
        parts.extend(extra)

    def storey_openings(face: str, bays: list[Bay], storey: int, level: str,
                        lo: Vec3, hi: Vec3) -> list[Opening]:
        out: list[Opening] = []
        zb, h = storey_z[storey], heights[storey]
        w0, w1, ratio = _window_z(st, v, storey, n, zb, h)
        dress = "plain" if level == "plain" else v.lintel
        shop_ground = (storey == 0 and face == "front" and level == "full"
                       and (st.shopfront or v.ground_shops))
        shop_j = 0
        nb = len(bays)
        triple: list[int] = []
        if v.loft_triple and face == "front" and storey > 0 and nb >= 3:
            triple = [nb // 2] if nb % 2 else [nb // 2 - 1, nb // 2]
            if any(bays[i].entrance for i in triple):
                triple = []
        for i, b in enumerate(bays):
            uc = (b.u0 + b.u1) / 2
            if storey == 0 and face == "front" and b.entrance and entrance:
                out.append(Opening("door", face, uc - door_w / 2, uc + door_w / 2,
                                   zb, zb + door_h, 0.5 if entrance == "lobby" else DOOR_RECESS,
                                   uc, entrance, b.u0, b.u1))
            elif st.curtain:
                continue
            elif i in triple:
                if i == triple[0]:
                    a, c = bays[triple[0]].u0, bays[triple[-1]].u1
                    ww = min(c - a - 0.6, 4.2)
                    m = (a + c) / 2
                    out.append(Opening("window", face, m - ww / 2, m + ww / 2, w0, w1,
                                       st.recess, m, dress))
            elif shop_ground:
                ww = (b.u1 - b.u0) - GROUND_PIER - 0.3
                kind: OpeningKind = "shopdoor" if shop_j % 2 == v.shopdoor_phase else "shopfront"
                shop_j += 1
                z0 = zb if kind == "shopdoor" else zb + STALL_RISER
                out.append(Opening(kind, face, uc - ww / 2, uc + ww / 2, z0, zb + h - SHOP_HEAD,
                                   SHOPFRONT_RECESS, uc))
            else:
                for a, c in _window_spans(b, v, ratio):
                    out.append(Opening("window", face, a, c, w0, w1, st.recess, (a + c) / 2, dress))
        return out

    def wrap(face: str, ext: float) -> tuple[float, float]:
        """How far a band on this face runs past each end: only round a corner
        where the neighbouring side face is full too."""
        if face not in ("front", "back"):
            return 0.0, 0.0
        return (ext if "left" in full else 0.0), (ext if "right" in full else 0.0)

    def courses(lo: Vec3, hi: Vec3, storey: int) -> None:
        wanted = (v.courses == "every"
                  or (v.courses == "alternate" and storey % 2 == 0)
                  or (v.courses == "ground" and storey == 0))
        if not wanted or storey >= n - 1:
            return
        zt = storey_z[storey] + heights[storey]
        for face in full:
            ua = U_AXIS[face]
            e0, e1 = wrap(face, 0.08)
            parts.append(face_box(lo, hi, face, lo[ua] - e0, hi[ua] + e1,
                                   zt - 0.04, zt + 0.08, 0.08, 0.0, "trim", NO_BACK))

    # raised stone base (brownstone) with garden-level windows
    base_tier: Tier | None = None
    if st.base_height > 0:
        lo, hi = (-w2, -d2, 0.0), (w2, d2, st.base_height)
        cutters: list[Box] = []
        tb = tier_bays(lo, hi)
        for face in FACES:
            if levels[face] == "blank":
                continue
            for b in tb[face]:
                if b.entrance:
                    continue
                uc = (b.u0 + b.u1) / 2
                ww = (b.u1 - b.u0) * v.window_ratio
                add_opening(lo, hi, Opening("window", face, uc - ww / 2, uc + ww / 2, 0.3,
                                            st.base_height - 0.3, st.recess, uc,
                                            "plain" if levels[face] == "plain" else "sill_only"),
                            cutters)
        base_tier = Tier(lo=lo, hi=hi, role="base", cutters=tuple(cutters))
        record(len(tiers), tb)
        tiers.append(base_tier)

    for i, s in enumerate(starts):
        e = starts[i + 1] if i + 1 < len(starts) else n
        x0, x1, y0, y1 = footprint_at(s)
        lo: Vec3 = (x0, y0, storey_z[s])
        hi: Vec3 = (x1, y1, storey_z[e - 1] + heights[e - 1])
        role: Literal["facade", "base", "curtain"] = "base" if s < bs else "facade"
        if st.curtain:
            role = "facade" if (s > 0 and v.curtain == "ribbon") else "curtain"
        tb = tier_bays(lo, hi)
        main_bays.append(tb)
        cutters = []
        if cut_rects and s > 0:
            cutters.extend(cut_boxes(lo[2], hi[2]))
        tier_windows: list[Opening] = []
        for storey in range(s, e):
            for face in FACES:
                if levels[face] == "blank":
                    continue
                for o in storey_openings(face, tb[face], storey, levels[face], lo, hi):
                    add_opening(lo, hi, o, cutters)
                    if o.kind == "window" and levels[face] == "full":
                        tier_windows.append(o)
            courses(lo, hi, storey)

        if v.piers and role == "facade":
            for face in full:
                ua = U_AXIS[face]
                for u in _bounds(tb[face]):
                    u = min(max(u - PIER_WIDTH / 2, lo[ua]), hi[ua] - PIER_WIDTH)
                    parts.append(face_box(lo, hi, face, u, u + PIER_WIDTH,
                                           lo[2], hi[2], 0.1, 0.0, "trim", NO_BACK))
            # spandrel panels join each window to the one above it
            columns: dict[tuple[str, float], list[Opening]] = {}
            for o in tier_windows:
                columns.setdefault((o.face, round(o.u0, 3)), []).append(o)
            for col in columns.values():
                col.sort(key=lambda o: o.z0)
                for a, b in zip(col, col[1:]):
                    parts.append(face_box(lo, hi, a.face, a.u0, a.u1, a.z1, b.z0,
                                           0.04, 0.0, "trim", NO_BACK))

        if s == 0 and (st.shopfront or v.ground_shops) and levels["front"] == "full":
            zt = storey_z[0] + heights[0]
            if st.shopfront:   # piers between the shop bays, on bay boundaries
                for u in _bounds(tb["front"]):
                    u = min(max(u - GROUND_PIER / 2, lo[0]), hi[0] - GROUND_PIER)
                    parts.append(face_box(lo, hi, "front", u, u + GROUND_PIER, storey_z[0],
                                           zt - (FASCIA_HEIGHT if v.sign_band else 0.0), 0.1, 0.0,
                                           "trim", NO_BACK))
            if v.sign_band:    # fascia over the shops
                parts.append(face_box(lo, hi, "front", lo[0] + 0.1, hi[0] - 0.1,
                                       zt - FASCIA_HEIGHT - 0.05, zt - 0.05, FASCIA_OUT, 0.0,
                                       "trim", NO_BACK))

        if st.curtain and s > 0:   # tower facade variants, on full faces only
            for face in full:
                ua = U_AXIS[face]
                if v.curtain == "spandrel":
                    for k in range(s, e):
                        parts.append(face_box(lo, hi, face, lo[ua], hi[ua], storey_z[k] - 0.3,
                                               storey_z[k] + 0.3, 0.05, 0.0, "trim",
                                               ("out", "z-", "z+")))
                elif v.curtain == "ribbon":
                    for k in range(s, e):
                        parts.append(face_box(lo, hi, face, lo[ua], hi[ua], storey_z[k] + 1.0,
                                               storey_z[k] + heights[k] - 0.35, 0.03, 0.0,
                                               "glass", OUT_ONLY))
                elif v.curtain == "fins":
                    for j, u in enumerate(_bounds(tb[face])):
                        if j % v.fin_step:
                            continue
                        u = min(max(u, lo[ua] + 0.06), hi[ua] - 0.06)
                        parts.append(face_box(lo, hi, face, u - 0.06, u + 0.06, lo[2], hi[2],
                                               0.25, 0.0, "trim", ("out", "u-", "u+")))

        tier = Tier(lo=lo, hi=hi, role=role, cutters=tuple(cutters))
        record(len(tiers), tb)
        tiers.append(tier)
        main_tiers.append(tier)

    # cornice on the top tier (a tower has a parapet and a mechanical storey instead)
    top_tier = main_tiers[-1]
    tlo, thi = top_tier.lo, top_tier.hi
    top_bays = main_bays[-1]
    cornice_top = top
    if st.curtain:
        if not cut_rects:
            wall = face_ring(tlo, thi, top, top + PARAPET_HEIGHT, 0.0, PARAPET_THICK, "facade")
            wall += face_ring(tlo, thi, top + PARAPET_HEIGHT, top + PARAPET_HEIGHT + 0.12, 0.08,
                          PARAPET_THICK + 0.05, faces=full)
            parts.extend(wall)
            cornice_top = top + PARAPET_HEIGHT + 0.12
    else:
        cornice_parts, cornice_top = _cornice(tlo, thi, top, v.cornice, full)
        parts.extend(cornice_parts)

    # setback ledges get a thin coping, on full faces where the tier above steps in
    for below, above in zip(main_tiers, main_tiers[1:]):
        stepped = {"front": above.lo[1] > below.lo[1] + 1e-6, "back": above.hi[1] < below.hi[1] - 1e-6,
                   "left": above.lo[0] > below.lo[0] + 1e-6, "right": above.hi[0] < below.hi[0] - 1e-6}
        ledge_faces = tuple(f for f in full if stepped[f])
        if ledge_faces:
            parts.extend(face_ring(below.lo, below.hi, below.hi[2], below.hi[2] + 0.18, 0.08, 0.2,
                               faces=ledge_faces))

    # raised parapet block over the centre of the front
    if v.raised_parapet and levels["front"] == "full":
        pw = 0.38 * (thi[0] - tlo[0])
        pz1 = cornice_top + 0.7
        parts.append(face_box(tlo, thi, "front", -pw / 2, pw / 2, cornice_top - 0.05, pz1,
                               0.0, -0.3, "facade"))
        parts.append(face_box(tlo, thi, "front", -pw / 2 - 0.08, pw / 2 + 0.08, pz1, pz1 + 0.12,
                               0.08, -0.38, "trim"))

    # stair bulkhead on the roof
    bw, bd = min(2.6, 0.4 * (thi[0] - tlo[0])), min(3.2, 0.3 * (thi[1] - tlo[1]))
    if v.bulkhead and bw >= 1.6 and bd >= 2.0:
        fx, fy = v.bulkhead_pos
        x0 = tlo[0] + 0.8 + fx * max(0.0, (thi[0] - tlo[0]) - 1.6 - bw)
        y0 = (tlo[1] + thi[1]) / 2 + fy * max(0.0, (thi[1] - 0.8 - bd) - (tlo[1] + thi[1]) / 2)
        blo, bhi = (x0, y0, top), (x0 + bw, y0 + bd, top + 2.5)
        parts.append(Box("facade", blo, bhi))
        parts.extend(face_ring(blo, bhi, bhi[2], bhi[2] + 0.18, 0.08, 0.1))
        roof_levels.append(bhi[2])

    # tower crown: a mechanical storey one module in from the top tier, taller than the others
    if st.curtain:
        bxs, bys = _bounds(top_bays["front"]), _bounds(top_bays["left"])
        mx0, mx1 = (bxs[1], bxs[-2]) if len(bxs) >= 4 else (bxs[0], bxs[-1])
        my0, my1 = (bys[1], bys[-2]) if len(bys) >= 4 else (bys[0], bys[-1])
        mlo: Vec3 = (mx0, my0, top)
        mhi: Vec3 = (mx1, my1, top + 1.7 * v.storey_height)
        mech = Tier(lo=mlo, hi=mhi, role="facade", cutters=tuple(cut_boxes(mlo[2], mhi[2])))
        record(len(tiers), {f: _slice(grids[f], mlo[U_AXIS[f]], mhi[U_AXIS[f]]) for f in FACES})
        tiers.append(mech)
        if not cut_rects:
            parts.extend(face_ring(mlo, mhi, mhi[2], mhi[2] + 0.35, 0.1, 0.15, faces=full))
            if v.crown == "louvred":
                z0 = mlo[2] + 0.25 * (mhi[2] - mlo[2])
                parts.extend(face_ring(mlo, mhi, z0, mlo[2] + 0.75 * (mhi[2] - mlo[2]), 0.04, 0.0,
                                   "frame", faces=full, keep=NO_BACK))

    # deco crown on the roof
    elif v.crown != "none" and n >= 8:
        cw, cd = thi[0] - tlo[0], thi[1] - tlo[1]
        if v.crown == "tower":
            # a tier of whole bays about a third of the way in from each side
            xs, ys = _bounds(top_bays["front"]), _bounds(top_bays["left"])

            def middle(bounds: list[float], a: float, b: float) -> tuple[float, float]:
                c0, c1 = _snap(a, bounds), _snap(b, bounds)
                if c1 > c0:
                    return c0, c1
                nb = len(bounds) - 1
                c = nb // 2
                return (bounds[c], bounds[c + 1]) if nb % 2 else (bounds[c - 1], bounds[c + 1])

            cx0, cx1 = middle(xs, tlo[0] + 0.3 * cw, thi[0] - 0.3 * cw)
            cy0, cy1 = middle(ys, tlo[1] + 0.3 * cd, thi[1] - 0.3 * cd)
            clo: Vec3 = (cx0, cy0, top)
            chi: Vec3 = (cx1, cy1, top + 1.5 * v.storey_height)
            cutters = []
            ctb = {f: _slice(top_bays[f], clo[U_AXIS[f]], chi[U_AXIS[f]]) for f in FACES}
            for face in FACES:
                if levels[face] == "blank":
                    continue
                for b in ctb[face]:
                    uc = (b.u0 + b.u1) / 2
                    ww = min(0.44, 0.5 * (b.u1 - b.u0))
                    add_opening(clo, chi, Opening("window", face, uc - ww / 2, uc + ww / 2,
                                                  top + 0.6, chi[2] - 0.5, 0.2, uc,
                                                  "plain" if levels[face] == "plain" else "none"),
                                cutters)
            record(len(tiers), ctb)
            tiers.append(Tier(lo=clo, hi=chi, role="facade", cutters=tuple(cutters)))
            parts.extend(face_ring(clo, chi, chi[2], chi[2] + 0.3, 0.12, 0.12, faces=full))
        else:  # stepped stone blocks
            for k, (f, hgt) in enumerate(((0.15, 0.9), (0.3, 0.9))):
                z0 = top + k * 0.9
                parts.append(Box("base", (tlo[0] + f * cw, tlo[1] + f * cd, z0),
                                 (thi[0] - f * cw, thi[1] - f * cd, z0 + hgt)))

    # brownstone stoop: steps up to the parlor door, stepped cheek walls either side
    door = next((o for o in openings if o.kind == "door"), None)
    if st.stoop and base_tier is not None and door is not None:
        blo, bhi = base_tier.lo, base_tier.hi
        bay = next(b for b in grid_x if b.entrance)
        room = min(door.uc - bay.u0, bay.u1 - door.uc) * 2
        width = max(door.u1 - door.u0 + 0.2, min(STOOP_MAX_WIDTH, room - 2 * STOOP_CHEEK))
        cheeks = width + 2 * STOOP_CHEEK <= room + 1e-6
        count = max(3, round(st.base_height / STOOP_STEP))
        rise = st.base_height / count
        for k in range(count):
            outer, inner = (count - k) * STOOP_RUN, (count - k - 1) * STOOP_RUN
            zk = (k + 1) * rise
            parts.append(face_box(blo, bhi, "front", door.uc - width / 2, door.uc + width / 2,
                                   0.0, zk, outer, inner, "trim", STEP_FACES))
            if cheeks:
                for a in (door.uc - width / 2 - STOOP_CHEEK, door.uc + width / 2):
                    parts.append(face_box(blo, bhi, "front", a, a + STOOP_CHEEK, 0.0, zk + 0.85,
                                           outer, inner, "trim", STEP_FACES))

    for face, run in runs.items():
        if run:
            boxes, qs, info = fire_escape(top_tier.lo, top_tier.hi, face, run, storey_z,
                                          v.escape_dir)
            parts.extend(boxes)
            quads.extend(qs)
            escapes.append(info)

    roof_levels.extend(t.hi[2] for t in tiers)
    return Plan(
        spec=spec,
        tiers=tuple(tiers),
        parts=tuple(parts),
        quads=tuple(quads),
        openings=tuple(openings),
        colors=colors,
        variants=v,
        storeys=tuple(zip(storey_z, heights)),
        entrance=entrance,
        roof_levels=tuple(sorted(set(round(z, 6) for z in roof_levels))),
        levels=levels,
        allowance=st.allowance,
        bays=tuple(bay_rows),
        escapes=tuple(escapes),
        modules={f: round(m, 4) for f, m in modules.items()},
    )


def _cornice(lo: Vec3, hi: Vec3, top: float, style: str, full: tuple[str, ...]
             ) -> tuple[list[Box], float]:
    """Cornice parts and the height of their top.

    The profile runs along full faces only. It wraps a corner where two full
    faces meet and stops flush at a face that is not full, so nothing pokes past
    a party wall. A parapet wall is built on every face (it stays inside the
    planes); its coping follows the full faces.
    """
    if style == "none":
        return [], top
    if style == "parapet":
        wall = top + PARAPET_HEIGHT
        return (face_ring(lo, hi, top, wall, 0.0, PARAPET_THICK, "facade")
                + face_ring(lo, hi, wall, wall + 0.12, 0.08, PARAPET_THICK + 0.05,
                             faces=full)), wall + 0.12

    def ring(z0: float, z1: float, out: float) -> list[Box]:
        return face_ring(lo, hi, z0, z1, out, CORNICE_IN, faces=full)

    if style == "slab":
        parts, height = ring(top, top + 0.42, CORNICE_OUT), 0.42
    elif style == "bracketed":
        parts, height = ring(top, top + 0.25, 0.2) + ring(top + 0.25, top + 0.6, 0.5), 0.6
        for face in full:
            ua = U_AXIS[face]
            span = hi[ua] - lo[ua] - 0.3
            count = max(2, round(span / 1.6)) + 1
            for k in range(count):
                u = lo[ua] + 0.15 + k * span / (count - 1)
                parts.append(face_box(lo, hi, face, u - 0.1, u + 0.1, top - 0.4, top,
                                       0.3, 0.0, "trim", NO_BACK))
    else:   # stepped, dentil
        parts, height = ring(top, top + 0.18, 0.15) + ring(top + 0.18, top + 0.42, 0.34), 0.42
        if style == "dentil":
            for face in full:
                ua = U_AXIS[face]
                count = max(1, int((hi[ua] - lo[ua]) / 0.36))
                step = (hi[ua] - lo[ua]) / count
                for k in range(count):
                    u = lo[ua] + (k + 0.5) * step
                    parts.append(face_box(lo, hi, face, u - 0.08, u + 0.08,
                                           top - 0.14, top, 0.14, 0.0, "trim", NO_BACK))
    return parts, top + height


def plan_to_dict(plan: Plan) -> dict:
    """Plain-data summary of a plan for the texture program (written as JSON)."""
    doc = {
        "version": PLAN_VERSION,
        "family": "buildings",
        "spec": asdict(plan.spec),
        "kind": plan.spec.archetype,
        "variants": asdict(plan.variants),
        "colors": dict(plan.colors),
        "entrance": plan.entrance,
        "levels": dict(plan.levels),
        "allowance": plan.allowance,
        "storeys": [{"z": round(z, 4), "height": round(h, 4)} for z, h in plan.storeys],
        "tiers": [{"role": t.role, "lo": [round(c, 4) for c in t.lo],
                   "hi": [round(c, 4) for c in t.hi]} for t in plan.tiers],
        "bays": [{"tier": i, "face": f, "bays": [list(b) for b in bs]}
                 for i, f, bs in plan.bays],
        "openings": [{k: (round(x, 4) if isinstance(x, float) else x)
                      for k, x in asdict(o).items()} for o in plan.openings],
        "fire_escapes": [{k: ([round(z, 4) for z in x] if isinstance(x, tuple) else x)
                          for k, x in asdict(e).items()} for e in plan.escapes],
    }
    if plan.modules:   # curtain wall: one texture panel per module
        doc["curtain"] = {"module_width": dict(plan.modules),
                          "storey_height": round(plan.variants.storey_height, 4),
                          "ground_height": round(plan.variants.ground_height, 4),
                          "variant": plan.variants.curtain}
    return doc
