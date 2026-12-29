"""Facade plan: turns a BuildingSpec into tiers, cutters and parts.

Pure bookkeeping, no bpy, so the layout can be reasoned about and tested on
its own. Conventions: Z is up, the footprint is centred on the origin, the
street ("front") faces -Y, and the building stands on z = 0.

Walls and windows are axis-aligned boxes given as (lo, hi) corner tuples; mouldings, doors,
shops, steps, ironwork and most of a tower are quads given by four corners. A box may list only the faces that can be seen (`Box.faces`);
hidden faces are not built. This module lays out the row styles; the towers have their own,
tower.py (glass) and deco.py.

Each face has a level (see spec.py): full, plain or blank. Cornices and courses
run along full faces only. Each face has one bay grid, shared by every storey.

Order of work in plan_building for a row style:
  storeys -> bay grids -> fire escapes -> shops and their openings -> tiers (a raised base,
  clad base storeys, the rest) -> openings and their parts per face level -> courses ->
  entrance and stoop -> cornice, raised parapet -> the roof, the blank side walls -> what was built (`Variants`).

Nothing here knows of levels of detail: what draws a part is kept in `Plan.drawings` with what it was given, and
detail.py has it drawn again, coarser.

Every part and every choice draws from a stream of its own (`core.streams`); one that
repeats (a window's blind, a shop) has its place in the stream's name.
"""
import math
from collections.abc import Callable
from dataclasses import asdict, dataclass, field, replace
from functools import partial
from typing import Literal

from core.streams import Stream, Streams, streams

from .art import Art, building, facade, run
from .cornice import COURSE_OUT, PROFILES, UNDER_ESCAPE, WALL, WATER_TABLE, course, plan_cornice, shop_cornice
from .deco import plan_deco
from .detail import WHOLE, Fine, Sketch, once
from .doors import HOOD_OUT, LOBBY_MIN, door_unit, leaves, lobby_door, surround, surround_of, transom_of
from .face import FACES, U_AXIS, Bay, Box, Opening, Quad, RoofPart, Solid, Tier, Vec3, face_box
from .fire_escape import IRON, Escape, escape_run, fire_escape
from .fittings import fittings
from .glazing import air_conditioner_fits, glaze, plainer
from .grid import bays_between
from .outline import Wall
from .roof.place import Roof, kinds_on, plan_roof
from .shopfront import PIER, SIGN_ZONE, STEP, Shop, plan_shops, shop_runs
from .side_wall import COPING_IN, THICK, end_wall, side_wall
from .spec import BuildingSpec
from .stoop import Stoop, flanks, plan_stoop, sides
from .styles import STYLES, Style
from .tower import plan_tower
from .variants import Variants, only
from .windows import DRESS_OUT, DRESS_REACH, FRAME, PANE_IN, framed, window_dressing

PLAN_VERSION: int = 2

CUTTER_OVERSHOOT: float = 0.3          # cutters poke this far out past the wall
DOOR_RECESS: float = 0.35              # depth of a street door's hole
DOOR_BACK: float = 0.18                # of its frame in it
BASEMENT_WINDOWS: float = 1.4          # lowest basement that has windows
# how much of a window a drawn blind covers; most stop part-way
BLINDS: tuple[float, ...] = (0.2, 0.3, 0.35, 0.45, 0.5, 0.65, 0.8, 1.0)
WINDOW_MIN: float = 0.5                # narrowest window, unless its bay never had room for that
PAIR_GAP: float = 0.3                  # wall between two windows of a bay
LOW_SHOP_GROUND: float = 3.9           # lowest ground storey with shops and an escape's brackets over them
LOBBY_FLOORS: int = 8                  # buildings this tall get a lobby entrance

# entrance type -> (width of a single door, of a double one, wall each side within its bay)
ENTRANCES: dict[str, tuple[float, float, float]] = {
    "stoop": (1.15, 1.5, 0.45),
    "surround": (1.1, 1.5, 0.5),
    "shop_side": (1.0, 1.0, 0.3),
    "lobby": (3.2, 3.2, 0.6),
}
DOOR_HEIGHT: float = 2.65              # of a door's hole, its transom included
LOBBY_HEIGHT: float = 3.4
LOBBY_GROUND: float = LOBBY_MIN + 0.8  # lowest ground storey with a lobby
OVER_DOOR: dict[str, float] = {        # least wall from a door's hole to the storey's top
    "stoop": 0.6, "surround": 0.55, "shop_side": SIGN_ZONE, "lobby": 0.75}

# where a style has no colours of its own: a tower's frames, and its bronze or nickel doors
FRAME_COLORS: dict[str, tuple[str, ...]] = {
    "row": ("#e6e0d2", "#23262a", "#3e5247", "#6b2f28"),
    "glass": ("#2b2f33",),
    "deco": ("#2e3130", "#3d4a42", "#4a4038", "#8f8f88")}      # painted steel
DOOR_COLORS: dict[str, tuple[str, ...]] = {
    "row": ("#4a3020",),
    "glass": ("#8d9296", "#57452f", "#3a3f45"),
    "deco": ("#4f4230", "#42382b", "#85888a")}

# a tank's staves: new cedar goes from brown to silver grey
WOOD_COLORS: tuple[str, ...] = ("#6e5340", "#7d6a55", "#5a4636", "#857a6c", "#6b6259", "#8a6a48")
MOST_OFF: float = 20.0                 # of 255: between a wall and the trace of its old neighbour
CLEAR: float = 0.18                    # between a parapet and what stands on the roof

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
    modules: dict[str, float]         # curtain-wall module width per face (glass towers)
    mechanical: tuple[int, ...] = ()  # storeys that are louvred plant floors (glass towers)
    shops: tuple[Shop, ...] = ()
    stoop: Stoop | None = None        # the steps up to the door
    solids: tuple[Solid, ...] = ()    # closed meshes: what stands on the roof, and traces on a side wall
    rooftop: tuple[RoofPart, ...] = ()
    drawings: tuple[Callable, ...] = field(default=(), compare=False, repr=False)     # what drew the parts, quads and solids (detail.py)


# ---------- seeded choices -------------------------------------------------

def pick_variants(st: Style, spec: BuildingSpec) -> Variants:
    seeded = streams("buildings", spec.archetype, spec.seed)

    def jitter(size: Stream, base: float, amount: float) -> float:
        return round(base + size.draw((-amount, amount)), 3)

    ground_shops = seeded("ground shops").chance(st.shops_chance)
    mast = seeded("mast")
    return Variants(
        window=seeded("window").pick(st.windows),
        lintel=seeded("lintel").pick(st.lintels),
        cornice=seeded("cornice").pick(st.cornices),
        door=seeded("door").pick(st.doors),
        courses=seeded("courses").pick(st.courses) if st.courses else "none",
        shopfront_panes=seeded("shopfront panes").pick((2, 3, 4)),
        pier=seeded("pier").pick(st.piers),
        rhythm=seeded("rhythm").pick(st.rhythms),
        raised_parapet=seeded("raised parapet").chance(st.parapet_chance),
        attic=seeded("attic").chance(st.attic_chance),
        ground_shops=ground_shops,
        entrance_side=seeded("entrance side").pick((0, 1)),
        paired=seeded("paired brackets").chance(0.5),
        crown=seeded("crown").pick(st.crowns),
        rear_flat=seeded("flat rear").chance(st.rear_flat_chance),
        setback_shift=round(seeded("setback shift").draw((-st.setback_jitter, st.setback_jitter)), 3),
        bay_width=jitter(seeded("bay width"), st.bay_width, 0.12 * st.bay_width),
        window_ratio=jitter(seeded("window ratio"), st.window_ratio, 0.06),
        sill=jitter(seeded("sill"), st.sill, 0.1),
        head=round(st.head + seeded("head").draw((0.0, 0.15)), 3),
        storey_height=jitter(seeded("storey height"), st.storey_height, 0.15),
        ground_height=jitter(seeded("ground height"), st.ground_height, 0.2) + (0.6 if ground_shops else 0.0),
        massing=seeded("massing").pick(st.massing),
        setback_count=seeded("setback count").pick(
            range(min(st.setbacks_min, len(st.setbacks)), len(st.setbacks) + 1)),
        podium=seeded("podium").pick((2, 3, 4, 5)),
        notch=(seeded("notch width").pick((2, 3)), seeded("notch depth").pick((2, 3))),
        notch_corner=seeded("notch corner").pick((0, 1, 2, 3)),
        slot_pick=round(seeded("slot face").share(), 3),
        slot_width=seeded("slot width").pick((2, 3, 4)),
        slot_depth=seeded("slot depth").pick((2, 3)),
        curtain=seeded("curtain").pick(st.curtains),
        fin_step=seeded("fin step").pick((1, 2)),
        loft_triple=seeded("loft triple").chance(st.loft_triple_chance),
        escape_front=seeded("front escape").chance(st.escape_chance),
        escape_rear=seeded("rear escape").chance(st.escape_rear_chance),
        escape_bays=seeded("escape bays").pick((1, 2)),
        escape_pick=round(seeded("escape place").share(), 3),
        escape_dir=seeded("escape direction").pick((0, 1)),
        corner=seeded("corner").pick(st.corners),
        corner_size=round(seeded("corner size").draw((0.08, 0.2)), 3),
        ground=seeded("lobby columns").pick(st.grounds),
        column=seeded("column shape").pick(("round", "square")),
        lobby_doors=seeded("lobby doors").pick(("revolving", "revolving", "swing")),
        lobby_stone=round(seeded("lobby stone").draw((0.1, 0.5)), 3),
        mechanical_shift=round(seeded("mechanical shift").draw((-1.0, 1.0)), 3),
        mast=round(mast.draw((0.12, 0.25)), 3) if mast.chance(0.5) else 0.0,
        lean=seeded("wedge side").pick((0, 1, 2, 3)),
        spandrel=seeded("spandrel").pick(st.spandrels),
        portal=seeded("portal").pick(st.portals),
        window_width=round(seeded("window width").draw((1.15, 1.4)), 3),
        door_style=seeded("door style").pick(st.door_styles),
        transom=seeded("transom").pick(st.transoms),
        surround=seeded("surround").pick(st.surrounds),
        stoop=seeded("stoop").pick(st.stoops),
        railing=seeded("railing").pick(st.railings),
        base_height=seeded("base height").pick(st.base_heights),
        under_door=seeded("under door").chance(st.under_door_chance),
        shops=(), signs=(), awnings=(), rooftop=(),
    )


def _shade(color: str, way: str, share: float) -> str:
    """A colour a little off `color`: by no more than MOST_OFF in any channel."""
    rgb = [int(color[i:i + 2], 16) for i in (1, 3, 5)]
    grey, by = sum(rgb) / 3, 0.6 + 0.4 * share
    aim = {"darker": [0.82 * c for c in rgb], "lighter": [1.16 * c for c in rgb],
           "duller": [0.94 * (c + 0.25 * (grey - c)) for c in rgb]}[way]
    off = [max(-MOST_OFF, min(MOST_OFF, by * (a - c))) for a, c in zip(aim, rgb)]
    return "#" + "".join(f"{max(0, min(255, round(c + d))):02x}" for c, d in zip(rgb, off))


def _pick_colors(st: Style, spec: BuildingSpec) -> dict[str, str]:
    """The palette comes from color_seed (default: seed), so geometry and paint vary apart."""
    paint = streams("buildings", spec.archetype,
                    spec.seed if spec.color_seed is None else spec.color_seed)
    colors = {
        "facade": paint("facade colour").pick(st.facade_colors),
        "trim": paint("trim colour").pick(st.trim_colors),
        "base": paint("base colour").pick(st.base_colors or st.trim_colors),
        "roof": "#3b3a38",
        "frame": paint("frame colour").pick(FRAME_COLORS[st.layout]),
        "glass": "#20282e",
        "door": paint("door colour").pick(st.door_colors or DOOR_COLORS[st.layout]),
        "metal": "#26292c",
        "curtain": paint("curtain colour").pick(st.curtain_colors or ("#5d7385",)),
        "blind": paint("blind colour").pick(("#b9b09c", "#c4c1b8", "#a08c6c", "#8d9088")),
        "brick": paint("brick colour").pick(st.brick_colors),
        "wood": paint("wood colour").pick(WOOD_COLORS),
        "ac": paint("air conditioner colour").pick(("#b8b3a4", "#a3a6a6", "#c6c1b4")),
    }
    old = paint("old wall colour")
    colors["old_wall"] = _shade(colors["facade"], old.pick(("darker", "lighter", "duller")), old.share())
    if st.awning_colors:
        colors["awning"] = paint("awning colour").pick(st.awning_colors)
        colors["shutter"] = paint("shutter colour").pick(("#8d9092", "#6f7476", "#5b6163"))
    return colors


# ---------- windows ---------------------------------------------------------

def _window_parts(lo: Vec3, hi: Vec3, o: Opening, pattern: str, glazing: bool, fine: Fine = WHOLE) -> list[Box]:
    """`glazing` models the window's pattern (glazing.py); otherwise it is a frame and one pane."""
    if glazing:
        parts = glaze(lo, hi, o, pattern, fine)
    else:
        parts = plainer(lo, hi, o, framed(lo, hi, o.face, o.u0, o.u1, o.z0, o.z1, 0.6 * o.recess), fine, FRAME - PANE_IN)
    return parts + window_dressing(lo, hi, o, fine)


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


def _window_spans(bay: Bay, v: Variants, ratio: float, ends: tuple[float, float]) -> list[tuple[float, float]]:
    """The windows of one bay, each kept DRESS_REACH inside the bay so its sill and
    head stay inside the bay too (and so off a party wall at the end of a facade), and
    between `ends`. What `ends` takes is shared: the windows stay as wide as each other and move
    over no further than they must. Where they would be narrower than a real one a pair is a single
    window, and a bay with no room for that is blank."""
    uc, bw = (bay.u0 + bay.u1) / 2, bay.u1 - bay.u0
    reach = bw / 2 - DRESS_REACH
    lo, hi = max(uc - reach, ends[0]), min(uc + reach, ends[1])
    for count, share in ((2, 0.55 * bw), (1, min(bw, 1.3 * v.bay_width))):
        gap = PAIR_GAP * (count - 1)
        free = min(share * v.window_ratio, (2 * reach - gap) / count)        # with nothing round the corner
        least = min(WINDOW_MIN, free) if count == 1 else WINDOW_MIN
        full = min(free, (hi - lo - gap) / count)
        if count > bay.windows or full < least - 1e-9:
            continue
        ww = min(share * ratio, full)        # an attic's are narrower, but as many
        half = (count * ww + gap) / 2
        mid = min(max(uc, lo + half), hi - half)
        return [(mid - half + k * (ww + gap), mid - half + k * (ww + gap) + ww) for k in range(count)]
    return []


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


def _front_grid(st: Style, v: Variants, width: float, entrance: str) -> tuple[list[Bay], float]:
    """The bays of the front and the width of the hole of its door."""
    single, double, margin = ENTRANCES.get(entrance, (0.0, 0.0, 0.0))
    door_w = min(double if v.door == "double" else single, width - 2 * margin)
    beside = entrance == "shop_side"
    return _layout(st, v, -width / 2, width / 2, v.rhythm, door_w + 2 * margin if entrance else None,
                   "side" if beside else st.entrance_pos, beside), door_w


# ---------- the plan -------------------------------------------------------

def plan_building(spec: BuildingSpec) -> Plan:
    st: Style = STYLES[spec.archetype]
    v = pick_variants(st, spec)
    colors = _pick_colors(st, spec)
    levels = spec.face_levels()
    if st.layout != "row":
        t = (plan_tower if st.layout == "glass" else plan_deco)(spec, st, v, levels)
        return Plan(spec, t.tiers, t.parts, t.quads, t.openings, colors, t.variants, t.storeys,
                    "lobby" if any(o.kind == "door" for o in t.openings) else "",
                    tuple(sorted({round(z, 6) for z in t.roof_levels})), levels, st.allowance,
                    t.bays, (), {f: round(m, 4) for f, m in t.modules.items()}, t.mechanical,
                    solids=t.solids, rooftop=t.rooftop, drawings=t.drawings)
    seeded = streams("buildings", spec.archetype, spec.seed)
    full = tuple(f for f in FACES if levels[f] == "full")
    n = spec.floors
    w2, d2 = spec.width / 2, spec.depth / 2
    street = facade(-d2)

    # entrance (street face only, and only if the front is a full face)
    entrance = ""
    if st.door and levels["front"] == "full":
        entrance = "lobby" if n >= LOBBY_FLOORS else st.entrance
    # where the openings of the front and the back end: off the reveals of the windows round a corner
    corner = st.recess + 0.05
    ends = (-w2 + corner * (levels["left"] != "blank"), w2 - corner * (levels["right"] != "blank"))

    # one bay grid per face, shared by every storey. A front too narrow for shops beside a door in its
    # middle has the plain door of a storefront at one side, and one wide shop
    wanted = levels["front"] == "full" and (st.shopfront or v.ground_shops)
    grid_x, door_w = _front_grid(st, v, spec.width, entrance)
    shop_bays, shopless = shop_runs(grid_x, ends) if wanted else ([], grid_x)
    if wanted and entrance == "surround" and any(not b.entrance for b in shopless):
        found, width = _front_grid(st, v, spec.width, "shop_side")
        runs_there, left_over = shop_runs(found, ends)
        if runs_there:
            entrance, grid_x, door_w, shop_bays, shopless = "shop_side", found, width, runs_there, left_over
    has_shops = bool(shop_bays)
    shopfront = has_shops or wanted and st.shopfront       # piers and a cornice, if only round a lobby
    grid_back = [Bay(b.u0, b.u1, b.windows) for b in grid_x]
    grid_y = _layout(st, v, -d2, d2, "uniform", None, st.entrance_pos)
    grids = {"front": grid_x, "back": grid_back, "left": grid_y, "right": grid_y}

    # which bays the fire escapes hang over (front on a full face, rear unless blank)
    runs: dict[str, list[Bay]] = {}
    for face, asked in (("front", v.escape_front), ("back", v.escape_rear)):
        if asked and levels[face] != "blank" and n >= 2:
            found = escape_run(grids[face], v.escape_bays, v.escape_pick)
            if found:
                runs[face] = found
    # the cornice over the shops goes under the brackets of an escape, and the ground floor with it
    low = shopfront and any(f in full for f in runs)
    drop = UNDER_ESCAPE if low else 0.0

    # storeys. A basement lifts the ground storey; without one a raised door lifts its floor, and
    # with it its windows, over the pavement
    base = v.base_height if st.basement else 0.0
    lift = v.base_height if not st.basement and entrance == "surround" and not has_shops else 0.0
    heights: list[float] = [v.storey_height] * n
    heights[0] = round(max(v.ground_height, LOBBY_GROUND + drop if entrance == "lobby" else 0.0,
                           LOW_SHOP_GROUND if low else 0.0) + lift, 3)
    if v.attic and n >= 4:
        heights[-1] = round(0.8 * v.storey_height, 3)
    storey_z: list[float] = []
    z = base
    for h in heights:
        storey_z.append(z)
        z += h
    top = z

    bs = min(st.base_storeys, n - 1) if n > 1 else st.base_storeys
    starts = [0, bs] if 0 < bs < n else [0]

    tiers: list[Tier] = []
    sketch = Sketch()
    openings: list[Opening] = []
    roof_levels: list[float] = []
    bay_rows: list[BayRow] = []
    escapes: list[Escape] = []
    triples: list[float] = []

    def record(index: int, tb: dict[str, list[Bay]]) -> None:
        for face in FACES:
            bay_rows.append((index, face, tuple((round(b.u0, 4), round(b.u1, 4))
                                                for b in tb[face])))

    def tier_bays(lo: Vec3, hi: Vec3) -> dict[str, list[Bay]]:
        """Bays of every face of a tier: the whole bays of the grid between its edges."""
        return {f: bays_between(grids[f], lo[U_AXIS[f]], hi[U_AXIS[f]]) for f in FACES}

    # the ground floor's own openings: the street door with its steps, and the shops
    door: Opening | None = None
    steps: Stoop | None = None
    beside: tuple[float, float] | None = None       # the steps' two sides, along the front wall
    ground: list[Opening] = []
    shops: list[Shop] = []
    if entrance:
        bay = next(b for b in grid_x if b.entrance)
        room = heights[0] - drop - lift - OVER_DOOR[entrance]
        foot = lift or (0.0 if st.basement else STEP)
        head = lift + (room if entrance == "shop_side" else min(
            LOBBY_HEIGHT if entrance == "lobby" else DOOR_HEIGHT, room))
        uc = (bay.u0 + bay.u1) / 2
        door = Opening("door", "front", uc - door_w / 2, uc + door_w / 2, base + foot, base + head,
                       0.5 if entrance == "lobby" else DOOR_RECESS, uc, entrance, bay.u0, bay.u1)
        taken: tuple[float, ...] = ()
        if base + lift > 0:
            half = (bay.u1 - bay.u0) / 2
            stairs = once(partial(plan_stoop, street, uc, door_w, base + lift, v.stoop, v.railing, st.landing,
                                  half, (-w2, w2), st.allowance, v.under_door))
            taken = sides(stairs()[0], uc, -d2, base + lift, HOOD_OUT)
        _, v = sketch.draw(_entrance, street, door, v, storey_z[0] + heights[0] - drop, base + lift, taken)
        ground.append(door)
        if base + lift > 0:
            _, steps = sketch.draw(stairs)
            left, right = flanks(uc, door_w, half, steps.kind)
            beside = left + w2, right + w2
    if shopfront:
        under = runs.get("front")
        _, found_openings, shops = sketch.draw(
            plan_shops, street, grid_x, shop_bays, heights[0] - drop, st, v.pier if st.shopfront else "none", v.door_style,
            seeded, (under[0].u0, under[-1].u1) if under else None, (-w2, w2), ends)
        ground += found_openings

    blind_share = seeded("blind share").draw(st.blind_share)
    ac_share = seeded("air conditioner share").draw(st.ac_share)

    def dressed(o: Opening, storey: int, bay: int, k: int) -> Opening:
        """The window, the `k`th of its bay, with its seeded blind and air conditioner. A
        storey -1 is the basement."""
        if not st.glazing or levels[o.face] != "full":
            return o
        place = o.face, storey, bay, k
        blind = seeded("blind", *place).chance(blind_share)
        ac = seeded("air conditioner", *place).chance(ac_share)
        under = any(b.u0 < o.u1 and o.u0 < b.u1 for b in runs.get(o.face, ()))
        return replace(o, blind=seeded("blind length", *place).pick(BLINDS) if blind else 0.0,
                       air_conditioner=ac and not under
                       and air_conditioner_fits(o, v.window))

    def add_opening(lo: Vec3, hi: Vec3, o: Opening, cutters: list[Box]) -> None:
        if o.kind == "window":
            sketch.draw(_window_parts, lo, hi, o, v.window, st.glazing and levels[o.face] == "full")
        openings.append(o)
        # a hole down to its tier's foot is cut through it: its floor is the tier below
        z0 = o.z0 - 0.2 if o.z0 < lo[2] + 1e-6 else o.z0
        cutters.append(face_box(lo, hi, o.face, o.u0, o.u1, z0, o.z1, CUTTER_OVERSHOOT, -o.recess, "cut"))

    def storey_windows(face: str, bays: list[Bay], storey: int, level: str) -> list[Opening]:
        out: list[Opening] = []
        up = lift if storey == 0 else 0.0
        w0, w1, ratio = _window_z(st, v, storey, n, storey_z[storey] + up,
                                  heights[storey] - up - (drop if storey == 0 else 0.0))
        dress = "plain" if level == "plain" else v.lintel
        nb = len(bays)
        triple: list[int] = []
        if v.loft_triple and face == "front" and storey > 0 and nb >= 3:
            triple = [nb // 2] if nb % 2 else [nb // 2 - 1, nb // 2]
            # nor over two bays where an escape's bracket stands between them
            if any(bays[i].entrance or len(triple) == 2 and bays[i] in runs.get(face, ()) for i in triple):
                triple = []
        for i, b in enumerate(bays):
            if i in triple:
                if i == triple[0]:
                    a, c = bays[triple[0]].u0, bays[triple[-1]].u1
                    ww = min(c - a - 0.6, 4.2)
                    m = (a + c) / 2
                    triples.append(m)
                    out.append(dressed(Opening("window", face, m - ww / 2, m + ww / 2, w0, w1,
                                               st.recess, m, dress), storey, i, 0))
            elif storey > 0 or face != "front" or b in shopless and not (b.entrance and entrance):
                low_u, high_u = ends if face in ("front", "back") else (-d2, d2)
                if b in runs.get(face, ()):         # an escape's brackets stand on the ends of its bays
                    low_u, high_u = max(low_u, b.u0 + IRON + DRESS_REACH), min(high_u, b.u1 - IRON - DRESS_REACH)
                if storey == 0 and face == "front" and st.shopfront:       # between the piers
                    b = replace(b, u0=b.u0 + PIER / 2, u1=b.u1 - PIER / 2)
                spans = _window_spans(b, v, ratio, (low_u, high_u))
                for k, (a, c) in enumerate(spans):
                    out.append(dressed(Opening("window", face, a, c, w0, w1, st.recess, (a + c) / 2, dress),
                                       storey, i, k))
        return out

    # raised stone base (brownstone), with garden-level windows where it is high enough
    if base > 0:
        lo, hi = (-w2, -d2, 0.0), (w2, d2, base)
        cutters: list[Box] = []
        tb = tier_bays(lo, hi)
        for face in FACES:
            if levels[face] == "blank" or base < BASEMENT_WINDOWS:
                continue
            for i, b in enumerate(tb[face]):
                for a, c in _window_spans(replace(b, windows=1), v, v.window_ratio,
                                          ends if face in ("front", "back") else (-d2, d2)):
                    # none behind the steps, nor where a flight comes down along the wall
                    if b.entrance or (face == "front" and steps and steps.u0 < c + DRESS_REACH
                                      and a - DRESS_REACH < steps.u1):
                        continue
                    o = Opening("window", face, a, c, 0.3, base - 0.3, st.recess, (a + c) / 2,
                                "plain" if levels[face] == "plain" else "sill_only")
                    add_opening(lo, hi, dressed(o, -1, i, 0), cutters)
        record(len(tiers), tb)
        tiers.append(Tier(lo=lo, hi=hi, role="base", cutters=tuple(cutters)))

    for i, s in enumerate(starts):
        e = starts[i + 1] if i + 1 < len(starts) else n
        lo: Vec3 = (-w2, -d2, storey_z[s])
        hi: Vec3 = (w2, d2, storey_z[e - 1] + heights[e - 1])
        role: Literal["facade", "base", "curtain"] = "base" if s < bs else "facade"
        tb = tier_bays(lo, hi)
        cutters = []
        for o in ground if s == 0 else ():
            add_opening(lo, hi, o, cutters)
        for storey in range(s, e):
            for face in FACES:
                if levels[face] != "blank":
                    for o in storey_windows(face, tb[face], storey, levels[face]):
                        add_opening(lo, hi, o, cutters)
        record(len(tiers), tb)
        tiers.append(Tier(lo=lo, hi=hi, role=role, cutters=tuple(cutters)))

    # mouldings: a water table over a raised floor, up to the sides of the steps, string courses, the cornice
    tlo, thi = tiers[-1].lo, tiers[-1].hi
    walls = building(tlo, thi, full)
    if base + lift > 0:
        sketch.draw(run, walls, tuple((off, h + base + lift) for off, h in WATER_TABLE), -0.05, "trim", "water_table",
                    beside)
    courses = [k for k in range(n - 1) if v.courses == "every" or v.courses == "alternate" and k % 2 == 0
               or k == 0 and (v.courses == "ground" or shopfront)] if full else []
    for k in courses:
        z = storey_z[k] + heights[k]
        sketch.draw(*((shop_cornice, walls, z, low) if k == 0 and shopfront else (course, walls, z)))
    plain_courses = any(k > 0 or not shopfront for k in courses)
    raised = v.raised_parapet and levels["front"] == "full"
    sketch.draw(plan_cornice, tlo, thi, v.cornice, v.paired, raised, full, tuple(f for f in FACES if levels[f] != "blank"))

    roof, relief = _top(st, v, n, tlo, thi, levels, raised, storey_z[1] if n > 1 else None, seeded, sketch)
    tiers[-1] = replace(tiers[-1], cutters=(*tiers[-1].cutters, *relief))

    for face, bays in runs.items():
        dressed = [DRESS_OUT.get(o.variant, 0.0) for o in openings if o.kind == "window" and o.face == face]
        *_, info = sketch.draw(fire_escape, tlo, thi, face, bays, storey_z, v.escape_dir,
                               COURSE_OUT if plain_courses and face in full else 0.0, max(dressed, default=0.0))
        escapes.append(info)

    roof_levels.extend(t.hi[2] for t in tiers)
    return Plan(
        spec=spec,
        tiers=tuple(tiers),
        parts=tuple(sketch.boxes),
        quads=tuple(sketch.quads),
        openings=tuple(openings),
        colors=colors,
        variants=_built(st, v, n, heights, grid_x, grid_y, openings, levels, courses, shops, steps,
                        door, runs, kinds_on(roof.parts), raised, bool(triples), base + lift),
        storeys=tuple(zip(storey_z, heights)),
        entrance=entrance,
        roof_levels=tuple(sorted(set(round(z, 6) for z in roof_levels))),
        levels=levels,
        allowance=st.allowance,
        bays=tuple(bay_rows),
        escapes=tuple(escapes),
        modules={},
        shops=tuple(shops),
        stoop=steps,
        solids=tuple(sketch.solids),
        rooftop=tuple(roof.parts),
        drawings=tuple(sketch.drawings),
    )


def _top(st: Style, v: Variants, floors: int, lo: Vec3, hi: Vec3, levels: dict[str, str], raised: bool,
         second: float | None, seeded: Streams, sketch: Sketch) -> tuple[Roof, list[Box]]:
    """What is over the roof of a row building whose top tier is lo..hi: the parts on it, the parapets
    of its blank faces, and what is cut from that tier for their relief, which begins over the floor at `second`
    but where an old neighbour stood."""
    crest = PROFILES[v.cornice][-1][1]
    walled = {f: level == "full" or level == "plain" and v.cornice == "parapet" for f, level in levels.items()}
    # how far each face's parapet reaches in
    inside = {f: WALL + 0.03 if walled[f] else THICK + COPING_IN if levels[f] == "blank" else 0.0 for f in FACES}
    if raised:
        inside["front"] = 0.36
    clear = {f: at + CLEAR for f, at in inside.items()}
    roof = Roof((lo[0] + clear["left"], hi[0] - clear["right"], lo[1] + clear["front"], hi[1] - clear["back"]),
                lo[1], hi[1] - lo[1], hi[2])
    chimneys = {f: (at, seeded("chimney", f).chance(st.chimney_chance)) for f, at in (
        ("left", lo[0] if levels["left"] == "blank" else roof.clear[0]),
        ("right", hi[0] if levels["right"] == "blank" else roof.clear[1]))}     # a blank face has it in its plane
    plan_roof(roof, floors, dict(st.rooftop), chimneys, seeded)
    for make in roof.drawings:
        sketch.draw(make)

    relief: list[Box] = []
    wall = {f: WALL if walled[f] else THICK if levels[f] == "blank" else 0.0 for f in FACES}
    for face in (f for f in FACES if levels[f] == "blank"):
        if face in ("front", "back"):       # between the parapets of full and plain sides, before those of blank ones
            ends = lo[0] + WALL * walled["left"], hi[0] - WALL * walled["right"]
            sketch.draw(end_wall, lo, hi, face, ends)
            continue
        stacks = [p for p in roof.parts if p.kind == "chimney" and (p.position[0] < (lo[0] + hi[0]) / 2) == (face == "left")]
        _, _, cutters = sketch.draw(side_wall, lo, hi, face, (lo[1] + wall["front"], hi[1] - wall["back"]), crest, stacks,
                                     lo[2] + 1.2 if second is None else second, v.storey_height if floors > 1 else math.inf, seeded)
        relief += cutters
    return roof, relief


def _entrance(street: Wall, o: Opening, v: Variants, top: float, floor: float, taken: tuple[float, ...] = (),
              fine: Fine = WHOLE) -> tuple[list[Quad], Variants]:
    """The street door in the hole `o` and what is round it, under a storey that ends at `top`
    and over a `floor`, clear of the planes `taken` by its steps; and the variants with what the hole and the wall had room for."""
    art = Art(street, "door", fine=fine)
    if o.variant == "lobby":
        lobby_door(art, o)
        return art.quads, replace(v, door="double", door_style="full_glass", transom="light",
                                  surround="none", lobby_doors="swing")
    door = leaves(o.u1 - o.u0, v.door)
    transom = transom_of(o.z1 - o.z0, v.transom)
    side = (o.bay_u1 - o.bay_u0 - o.u1 + o.u0) / 2
    kind = "none" if o.variant == "shop_side" else surround_of(v.surround, o.u1 - o.u0, side, top - o.z1 - 0.12)
    door_unit(art, o.u0, o.u1, o.z0, o.z1, DOOR_BACK, door, v.door_style, transom)
    surround(art.on(street, "surround"), replace(o, z0=floor), kind, side, taken)
    return art.quads, replace(v, door=door, transom=transom, surround=kind, lobby_doors="none")


def _built(st: Style, v: Variants, n: int, heights: list[float], grid_x: list[Bay], grid_y: list[Bay],
           openings: list[Opening], levels: dict[str, str], courses: list[int], shops: list[Shop],
           steps: Stoop | None, door: Opening | None, runs: dict[str, list[Bay]], rooftop: tuple[str, ...],
           raised: bool, triple: bool, base: float) -> Variants:
    """The variants of a row building as it was built."""
    windows = [o for o in openings if o.kind == "window"]
    full = [o for o in windows if levels[o.face] == "full"]
    some = "full" in levels.values()
    over = n > 1 and windows              # a storey with v.sill, if any
    kept: dict[str, object] = {}
    if door:
        kept = {k: getattr(v, k) for k in ("door", "door_style", "transom", "surround", "lobby_doors")}
        kept["entrance_side"] = int(door.uc > 1e-6)
    if steps:
        kept |= {"stoop": steps.kind, "railing": steps.railing, "under_door": steps.under_door}
    if shops:
        kept |= {"ground_shops": True, "shops": tuple(s.layout for s in shops),
                 "signs": tuple(s.sign for s in shops), "awnings": tuple(s.awning for s in shops)}
    if st.shopfront and levels["front"] == "full":
        kept["pier"] = v.pier if len(grid_x) > 1 else "flat"
    if runs:
        kept |= {"escape_front": "front" in runs, "escape_rear": "back" in runs,
                 "escape_bays": max(map(len, runs.values())), "escape_dir": v.escape_dir}
    if windows:
        kept |= {"sill": v.sill if over or st.ground_sill is None else st.ground_sill, "head": v.head,
                 "window_width": round(min(o.u1 - o.u0 for o in windows), 3)}
    return only(
        v, **kept, massing="slab", base_height=base, storey_height=v.storey_height if n > 1 else 0.0,
        ground_height=heights[0], attic=v.attic and n >= 4,
        bay_width=round(min(b.u1 - b.u0 for b in (*grid_x, *grid_y)), 3),
        rhythm=v.rhythm if len(grid_x) >= (3 if v.rhythm == "paired_outer" else 1) and (
            v.rhythm != "wide_center" or len(grid_x) >= 3 and len(grid_x) % 2) else "uniform",
        window=v.window if full else "none",
        lintel=v.lintel if any(o.z0 > base for o in full) else "none",
        cornice=v.cornice if some or v.cornice == "parapet" and "plain" in levels.values() else "none",
        paired=v.paired and v.cornice == "bracketed" and some,
        courses="none" if not courses else "ground" if courses == [0] else "every" if len(courses) == n - 1
        else "alternate",
        raised_parapet=raised, loft_triple=triple, rooftop=rooftop)


def _tier_to_dict(t: Tier) -> dict:
    doc = {"role": t.role, "lo": [round(c, 4) for c in t.lo], "hi": [round(c, 4) for c in t.hi]}
    if t.outline:
        doc["outline"] = [[round(c, 4) for c in p] for p in t.outline]
    if t.slope:
        doc["slope"] = [round(c, 5) for c in t.slope]
    return doc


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
        "tiers": [_tier_to_dict(t) for t in plan.tiers],
        "bays": [{"tier": i, "face": f, "bays": [list(b) for b in bs]}
                 for i, f, bs in plan.bays],
        "openings": [{k: (round(x, 4) if isinstance(x, float) else x)
                      for k, x in asdict(o).items()} for o in plan.openings],
        "fire_escapes": [{k: ([round(z, 4) for z in x] if isinstance(x, tuple) else x)
                          for k, x in asdict(e).items()} for e in plan.escapes],
        "shops": [asdict(shop) for shop in plan.shops],
        "stoop": asdict(plan.stoop) if plan.stoop else None,
        "rooftop": [asdict(part) for part in plan.rooftop],
        "fittings": [asdict(f) for f in fittings(plan)] if STYLES[plan.spec.archetype].layout == "row" else None,
    }
    if plan.modules:   # curtain wall: one texture panel per module
        doc["curtain"] = {"module_width": dict(plan.modules),
                          "mechanical_storeys": list(plan.mechanical),
                          "storey_height": round(plan.variants.storey_height, 4),
                          "ground_height": round(plan.variants.ground_height, 4),
                          "variant": plan.variants.curtain}
    return doc
