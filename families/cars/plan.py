"""Car plan: turns a CarSpec into the car's geometry and its sidecar. Pure Python, no bpy.

Conventions: metres, Z up, the car stands on z = 0 with its tyres touching the
ground. The front faces -Y. The origin is on the ground, midway between the axles.
The car is symmetric about the YZ plane, apart from the exhaust and the fuel filler.
"Left" and "right" are the driver's: facing -Y, left is +X.

Order of work in plan_car:
  variants (seeded choices) -> dimensions and key stations -> side- and plan-view
  curves -> zones -> body shell -> its dressing (dress.py: lamps, grille, plates, shut
  lines, fittings) and the optional parts, both laid on the shell -> wheels -> sidecar.

Every part and every choice draws from a stream of its own (`core.streams`).
"""
import math
from dataclasses import asdict, dataclass, field, replace
from typing import Any

from core.mesh import FULL, Detail, Vec3, bounds
from core.streams import Streams, streams

from . import dress, geometry, parts
from .body import (BUMPER_OUT, ROWS, Creases, Curve, End, Layout, Surface, Zones, glass_columns,
                   glass_ends, roof_station, row_line)
from .kinds import KINDS, PALETTES, ROOFS, SHOULDERS, Kind, Range, Roof
from .lines import Line
from .spec import CarSpec
from .structure import Door, Draft, Footprint, Light, Part, Wheel

PLAN_VERSION: int = 1

ROLES: tuple[str, ...] = ("body", "glass", "trim", "chrome", "headlight", "taillight",
                          "indicator", "reverse", "plate", "under")
RAKE_FADE: float = 0.8      # steepest change of a window's lean along the car, m per m
END_SHORT: float = 0.05     # the most a car's built length falls short of the one drawn, m
EDGE_GAP: float = 0.05      # least distance between two window edges along the car, m
WINDOW_MIN: float = 0.09    # side glass starts where it is this tall, m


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


@dataclass(frozen=True)
class Dims:
    length: float
    width: float                # body, without mirrors and door handles
    height: float               # highest point, roof rails included
    wheelbase: float
    track: float
    wheel_radius: float
    tyre_width: float
    clearance: float
    front_overhang: float
    rear_overhang: float


@dataclass(frozen=True)
class Plan:
    spec: CarSpec
    variants: Variants
    colors: dict[str, str]          # role -> hex colour (tyre and rim included)
    dims: Dims
    layout: Layout
    parts: tuple[Part, ...]         # what is cut into the body, in this order, and what it wears
    lines: tuple[Line, ...]         # the shut lines, which `parts` cut
    footprints: tuple[Footprint, ...]       # what pockets and lamps cover of the two ends
    wheel: dict[str, Any]           # what parts.wheel_mesh makes the left wheel from
    wheels: tuple[Wheel, ...]       # where the four are plugged in
    lights: tuple[Light, ...]
    doors: tuple[Door, ...]
    points: dict[str, Vec3]         # fuel filler, exhaust, plates, mirrors...
    surface: Surface = field(compare=False, repr=False)     # the shell, which places are found on

    def meshes(self, detail: Detail = FULL) -> geometry.Car:
        """The car's geometry at a level of detail; the plan and its sidecar are the same at all."""
        return geometry.make(self.surface, self.parts, self.wheel, detail)


# ---------- seeded choices -------------------------------------------------

def _along(r: Range, t: float) -> float:
    return r[0] + (r[1] - r[0]) * t


def pick_variants(kind: Kind, spec: CarSpec) -> Variants:
    seeded = streams("cars", spec.kind, spec.seed)
    roof_name = spec.roof or seeded("roof").pick(kind.roofs)
    roof = ROOFS[roof_name]
    wheels = spec.wheels or seeded("wheel style").pick(kind.wheels)
    options = tuple(name for name, p in kind.options.items() if seeded("option", name).chance(p))
    if "roof_rack" in options and "roof_rails" in options:
        options = tuple(o for o in options if o != "roof_rails")
    if "window_chrome" in options and "pillar_black" not in options:
        options += ("pillar_black",)        # one bright frame round all the side windows
    if "spoiler_wing" in options:
        options = tuple(o for o in options if o != "spoiler_lip")
    rim = "steel" if wheels == "steel" else seeded("rim finish").pick(
        ("silver", "silver", "silver", "dark", "black"))
    units = seeded("headlight units").pick(kind.headlight_units)
    plate = seeded("rear plate place").pick(kind.rear_plates)
    if "spare_wheel" in options or roof.side_windows.startswith("van"):
        plate = "bumper"            # a wheel or a line down the middle is where it would be
    headlights = seeded("headlight shape").pick(kind.headlights)
    taillights = seeded("taillight shape").pick(kind.taillights)
    cells = seeded("taillight cells").pick(kind.taillight_cells)
    if headlights == "round_pair" and units != "projector":
        units = "bowls"             # one round unit is all a round lamp holds
    if taillights == "round":
        cells = "rounds"
    grille = seeded("grille shape").pick(kind.grilles)
    fill = seeded("grille fill").pick(kind.grille_fills)
    frame = seeded("grille frame").pick(kind.grille_frames)
    if grille == "none":
        fill = frame = "none"
    corner = "none" if headlights == "round_pair" else seeded("headlight corner").pick(
        # an oval's end is too low for an amber foot
        ("clear", "clear", "stripe" if headlights == "oval" else "amber", "stripe"))
    return Variants(
        roof=roof_name, doors=roof.doors,
        quarter_window=seeded("has a quarter window").chance(roof.quarter),
        shoulder=seeded("shoulder").pick(kind.shoulders),
        headlights=headlights, taillights=taillights,
        grille=grille,
        intake=seeded("intake shape").pick(kind.intakes),
        bumper=seeded("bumper").pick(kind.bumpers),
        wheels=wheels, options=options,
        exhaust_side=seeded("exhaust side").pick(("left", "right")),
        rim_finish=rim,
        headlight_units=units,
        headlight_housing={"fluted": "chrome",
                           "bowls": seeded("headlight housing").pick(("chrome", "trim"))}.get(
            units, "trim"),
        headlight_corner=corner, taillight_cells=cells,
        taillight_surround=seeded("taillight surround").pick(("trim", "trim", "chrome")),
        grille_fill=fill, grille_frame=frame,
        intake_fill=seeded("intake fill").pick(("slats", "blades", "mesh")),
        rear_plate=plate,
        handles=seeded("door handles").pick(kind.handles),
        handle_finish=seeded("handle finish").pick(kind.handle_finishes),
        sill=seeded("sill").pick(("body", "trim")),
        repeater=seeded("repeater").pick(kind.repeaters),
        exhaust=seeded("exhaust tip").pick(kind.exhausts),
    )


def pick_colors(kind: Kind, spec: CarSpec, v: Variants) -> dict[str, str]:
    """Paint comes from color_seed (default: seed), so shape and paint vary apart."""
    paint = streams("cars", spec.kind, spec.seed if spec.color_seed is None else spec.color_seed)
    body = spec.paint or paint("body paint").pick(dict(PALETTES[kind.paints]))
    rims = {"silver": "#b4b8bc", "dark": "#4a4d51", "black": "#1e1f21",
            "steel": paint("steel wheel colour").pick(("#6c7074", "#85898d", "#9a9ea2"))}
    return {
        "body": body,
        "glass": "#10161b",
        "trim": "#1b1c1e",
        "chrome": "#c9cdd1",
        "headlight": "#d9e0e6",
        "taillight": "#a00d12",
        "indicator": "#d9780f",
        "reverse": "#dfe2e4",
        "plate": "#ece9dc",
        "under": "#121212",
        "tyre": "#1a1a1a",
        "rim": rims[v.rim_finish],
        "rim_recess": "#1c1d1f",      # back of a spoked rim, in the rim slot
    }


# ---------- layout ---------------------------------------------------------

@dataclass(frozen=True)
class _Keys:
    """Key stations (y) and heights (z) of the side view."""

    y0: float; y1: float; yf: float; yr: float
    y_cowl: float; y_ws: float; y_rw: float; y_rg1: float
    r: float; ra: float; clear: float
    belt: float; bonnet: float; height: float
    deck: float                 # top height at the tail (deck or tailgate top)
    pickup: bool
    y_bed: float                # pickup: bed front wall
    width: float


def _keys(kind: Kind, roof: Roof, v: Variants, seeded: Streams) -> tuple[_Keys, dict]:
    size = seeded("size").draw(roof.size)
    # length and width are overall: a bull bar, spare wheel, flares or strips take their share
    ahead = 0.14 if "bull_bar" in v.options else 0.0
    behind = 0.19 if "spare_wheel" in v.options else 0.0
    # the rounded ends stop short of the length drawn, by up to END_SHORT
    length = max(_along((kind.length[0] + 0.045, kind.length[1] - 0.02), size),
                 kind.length[0] + END_SHORT) - ahead - behind
    wb_t = min(1.0, max(0.0, size + seeded("wheelbase").draw((-0.25, 0.25))))
    wheelbase = _along((kind.wheelbase[0] + 0.01, kind.wheelbase[1] - 0.01), wb_t)
    proud = 0.012       # what a sill, a strip or a lamp may stand out besides
    width = seeded("width").draw((kind.width[0] + 2 * parts.LIP_OUT + 0.005 + proud,
                                   kind.width[1] - 0.005))
    width -= 2 * (parts.FLARE_OUT if "arch_flares" in v.options else parts.LIP_OUT)
    width -= proud
    extra = max([parts.ROOF_EXTRA.get(o, 0.0) for o in v.options] + [0.0])
    height = seeded("height").draw((kind.height[0] + 0.005, kind.height[1] - 0.005)) - extra
    r = seeded("wheel diameter").draw(kind.wheel_diameter) / 2
    over = length - wheelbase
    fo = over * seeded("front overhang").draw(kind.front_share)
    y0, yf, yr = -wheelbase / 2 - fo, -wheelbase / 2, wheelbase / 2
    y1 = yr + over - fo
    ra = r + seeded("wheel arch").draw(kind.wheel_gap)
    clear = seeded("clearance").draw(kind.clearance)
    belt = seeded("belt").draw(kind.belt)
    bonnet = seeded("bonnet height").draw(kind.bonnet)
    y_cowl = yf + seeded("cowl").draw(kind.cowl)
    y_ws = y_cowl + seeded("windscreen").draw(kind.windscreen_run)
    tail_r = seeded("tail corners").draw(kind.tail)
    pickup = roof.cab[1] > 0
    if pickup:
        y_rw = y_ws + seeded("cab").draw(roof.cab)
        y_rg1 = y_rw + 0.12
        deck = belt + 0.02
        y_bed = y_rg1 + 0.05
    else:
        run = seeded("rear glass").draw(roof.rear_run)
        deck_len = seeded("deck").draw(roof.deck)
        # a hatch's glass runs on into the rounded tail, so the tailgate stays one face
        y_rg1 = y1 - tail_r - deck_len if deck_len > 0 else y1 - 0.3 * tail_r
        y_rw = y_rg1 - run
        min_roof = 0.55
        if y_rw - y_ws < min_roof:        # short car: shorten the tail first, then the screen
            short = min_roof - (y_rw - y_ws)
            y_rw += short
            y_rg1 = min(y1 - tail_r * 0.5, y_rw + run * 0.7)
        deck = belt + seeded("deck height").draw(roof.deck_rise) if roof.deck[1] > 0 else belt + 0.06
        y_bed = 0.0
    extras = {"length": length, "wheelbase": wheelbase, "width": width, "tail_r": tail_r,
              "fo": fo, "chin": seeded("chin").draw(kind.chin), "heel": seeded("heel").draw(kind.heel)}
    return _Keys(y0, y1, yf, yr, y_cowl, y_ws, y_rw, y_rg1, r, ra, clear, belt, bonnet,
                 height, deck, pickup, y_bed, width), extras


def _side_windows(k: _Keys, roof: Roof, v: Variants, y_win0: float, seeded: Streams
                  ) -> tuple[list[tuple[float, float]], list[tuple[float, float]], list[float],
                             float]:
    """Side window spans from y_win0 on, pillar spans between them, door break stations and
    how far the last window's rear edge leans forward."""
    lean = seeded("side window lean").draw(roof.window_lean)
    pillar = seeded("door pillar").draw((0.08, 0.11))
    door = seeded("front door")
    if roof.side_windows.startswith("van"):
        y_b = k.y_ws + door.draw((0.35, 0.5))
        spans = [(y_win0, y_b - pillar / 2)]
        if roof.side_windows == "van_windowed":
            end = k.y_rw - seeded("rear pillar").draw((0.15, 0.25))
            n = 3 if end - y_b > 2.0 else 2
            step = (end - (y_b + pillar / 2)) / n
            for i in range(n):
                a = y_b + pillar / 2 + i * step
                spans.append((a + (0.0 if i == 0 else pillar / 2),
                              a + step - (0.0 if i == n - 1 else pillar / 2)))
        # the sliding door ends on the pillar behind its window
        doors = [y_b, y_b + 1.0 if len(spans) == 1 else 0.5 * (spans[1][1] + spans[2][0])]
    elif k.pickup:
        end = k.y_rw - seeded("rear pillar").draw((0.08, 0.12))
        if roof.doors == 2:
            y_b = y_win0 + (end - y_win0) * door.draw((0.5, 0.55))
            spans = [(y_win0, y_b - pillar / 2), (y_b + pillar / 2, end)]
            doors = [y_b, end + 0.06]
        elif roof.quarter:   # extended cab: small rear window behind the door
            y_b = end - door.draw((0.3, 0.38))
            spans = [(y_win0, y_b - pillar / 2), (y_b + pillar / 2, end)]
            doors = [y_b]
        else:
            spans = [(y_win0, end)]
            doors = [end + 0.06]
    else:
        # the last glass ends ahead of the rear pillar
        rear = k.y_rw - (0.12 if k.y_rg1 - k.y_rw < 0.3 else -0.05)
        if roof.doors == 2:
            if lean:        # ends over the rear glass, whose foot the lean must not reach
                rear = k.y_rg1 - lean / RAKE_FADE
            end = rear - (0.0 if v.quarter_window else seeded("rear pillar").draw((0.12, 0.24)))
            y_b = y_win0 + (end - y_win0) * door.draw((0.48, 0.54))
            spans = [(y_win0, y_b - pillar / 2), (y_b + pillar / 2, end)]
            doors = [y_b, end]
            if v.quarter_window:
                q0 = end - seeded("quarter window").draw((0.22, 0.32))
                spans[-1] = (spans[-1][0], q0 - 0.035)
                spans.append((q0 + 0.035, end))
                doors[-1] = q0
        else:
            y_b = min(y_win0 + door.draw((1.0, 1.2)), rear - 0.25)
            if v.quarter_window:
                spans = [(y_win0, y_b - 0.03), (y_b + 0.04, rear)]
            else:
                spans = [(y_win0, y_b)]
            doors = [y_b]
    pillars = [(a[1], b[0]) for a, b in zip(spans, spans[1:])]
    return spans, pillars, doors, lean


def _creases(kind: Kind, v: Variants, k: _Keys, wedge: float, seeded: Streams) -> Creases:
    """The lines of the body: shoulder, low door crease, bonnet edge and ridge."""
    style = SHOULDERS[v.shoulder]
    shoulder, sill = seeded("shoulder line"), seeded("sill line")
    z_mid = k.belt + 0.4 * wedge - shoulder.draw((0.1, 0.14))
    rise = shoulder.draw(style.rise)
    nose, door, tail = style.sharp
    low = seeded("door crease").draw((0.75, 1.0)) if "door_crease" in v.options else 0.0
    z_sill, climb = k.clear + sill.draw((0.13, 0.17)), sill.draw((0.01, 0.06))
    a, b = k.yf + k.ra, k.yr - k.ra             # the door crease runs between the arches
    lift = seeded("bonnet lift").draw(kind.bonnet_lift)
    ridge = seeded("bonnet ridge").draw((0.01, 0.016)) if "bonnet_ridge" in v.options else 0.0

    def on_bonnet(height: float) -> Curve:
        return Curve(((k.y0, 0.3 * height), (k.y0 + 0.3, height), (k.y_cowl - 0.25, height),
                      (k.y_cowl - 0.09, 0.0), (k.y1, 0.0)), 0.05)

    return Creases(
        shoulder=Curve(((k.y0, z_mid - 0.6 * rise), (k.y1, z_mid + 0.4 * rise))),
        sharp=Curve(((k.y0, nose), (k.y_cowl + 0.3, door), (k.yr, tail), (k.y1, tail)), 0.2),
        turn=shoulder.draw(kind.crease_turn), undercut=shoulder.draw(kind.undercut),
        sill=Curve(((k.y0, z_sill), (k.y1, z_sill + climb))),
        sill_sharp=Curve(((k.y0, 0.0), (a, 0.0), (a + 0.35, low), (b - 0.2, low), (b, 0.0),
                          (k.y1, 0.0)), 0.1),
        bonnet_lift=on_bonnet(lift), ridge=on_bonnet(ridge))


def _apart(s: float, edges: list[float]) -> float:
    """The nearest place to `s` that is EDGE_GAP away from every one of `edges`, so that no
    window frame folds over a column of faces narrower than itself."""
    places = [s, *(e + side * EDGE_GAP for e in edges for side in (-1, 1))]
    free = [p for p in places if all(abs(p - e) > EDGE_GAP - 1e-9 for e in edges)]
    return min(free, key=lambda p: abs(p - s))


def _layout(kind: Kind, roof: Roof, v: Variants, k: _Keys, ex: dict,
            seeded: Streams) -> Layout:
    hw = ex["width"] / 2
    h = k.height
    cowl_z = k.belt + seeded("cowl height").draw(kind.cowl_rise)
    roof_drop = seeded("roof fall").draw(kind.roof_drop) if not roof.side_windows.startswith("van") else 0.01
    mid = 0.5 * (k.y_ws + k.y_rw)
    # the bonnet is highest above the straight line to the windscreen over the front wheels
    bonnet_mid = k.bonnet + (cowl_z - k.bonnet) * (0.1 + 0.9 * (k.yf - k.y0) / (k.y_cowl - k.y0))
    top_pts = [(k.y0, k.bonnet), (k.yf, bonnet_mid), (k.y_cowl, cowl_z), (k.y_ws, h - 0.012),
               (mid, h), (k.y_rw, h - roof_drop)]
    rounds = [0.4, 0.12, 0.16, 0.3, 0.16]
    if k.pickup:
        top_pts += [(k.y_rg1, k.deck), (k.y1, k.deck)]
        rounds += [0.06]
    else:
        top_pts += [(k.y_rg1, k.deck), (k.y1, k.deck + 0.015)]
        rounds += [0.14 if k.y_rg1 - k.y_rw < 0.3 else 0.22]
    top = Curve(tuple(top_pts), tuple(rounds))
    peak = max(top.at(k.y_ws + (k.y_rw - k.y_ws) * i / 40) for i in range(41))
    top_pts[4] = (mid, h + (h - peak))      # the rounding cuts the peak: lift it back
    top = Curve(tuple(top_pts), tuple(rounds))
    wedge = seeded("belt rise").draw(kind.wedge)
    belt = Curve(((k.y0, k.bonnet - 0.03), (k.y_cowl, k.belt), (k.y1, k.belt + wedge)), (0.4,))
    floor = Curve(((k.y0, k.clear + ex["chin"]), (k.yf - k.ra, k.clear + 0.01), (k.yf, k.clear),
                   (k.yr, k.clear), (k.yr + k.ra, k.clear + 0.01), (k.y1, k.clear + ex["heel"])),
                  (0.3, 0.2, 0.2, 0.2))
    taper_f = seeded("front taper").draw(kind.front_taper)
    taper_r = seeded("rear taper").draw(kind.rear_taper)
    half_width = Curve(((k.y0, hw - taper_f), (k.yf, hw), (k.yr, hw), (k.y1, hw - taper_r)),
                       (0.8, 0.8))
    crown_roof = seeded("roof crown").draw((0.035, 0.06))
    crown = Curve(((k.y0, 0.025), (k.y_cowl, 0.03), (k.y_ws, crown_roof), (k.y_rw, crown_roof),
                   (k.y1, 0.025)), (0.2, 0.2, 0.2))
    z_wide = k.clear + 0.55 * (k.belt - k.clear)
    z_bt = k.clear + kind.bumper_top * (k.belt - k.clear)
    z_bumper = (z_bt - 0.1, z_bt)
    nose, tail_end = seeded("nose"), seeded("tail")
    bulge_f = nose.draw((0.015, 0.035))
    front = End(y=k.y0 + bulge_f + BUMPER_OUT, radius=nose.draw(kind.nose),
                drop=nose.draw(kind.nose_drop),
                lift=ex["chin"], lean=nose.draw(kind.nose_lean), z_ref=z_bt, bulge=bulge_f,
                bow=nose.draw(kind.nose_bow))
    hatch = not k.pickup and roof.deck[1] == 0
    # drawn whether the car has a use for them or not, so its bow stays the same
    bulge_r, drop_r = tail_end.draw((0.02, 0.04)), tail_end.draw(kind.tail_drop)
    lean_r, bow_r = tail_end.draw((0.05, 0.2)), tail_end.draw(kind.tail_bow)
    if k.pickup:
        bulge_r = lean_r = 0.0
    rear = End(y=k.y1 - bulge_r - BUMPER_OUT, radius=ex["tail_r"],
               drop=0.01 if hatch else drop_r, lift=ex["heel"] / 1.5,
               lean=lean_r, z_ref=z_bt, bulge=bulge_r,
               bow=bow_r)
    rail = seeded("roof rail").draw((0.045, 0.07))
    y_win0 = k.y_cowl + 0.05            # the glass starts where it is tall enough for a frame
    while top.at(y_win0) - crown.at(y_win0) - rail - belt.at(y_win0) < WINDOW_MIN:
        y_win0 += 0.01
    spans, pillars, door_breaks, lean = _side_windows(k, roof, v, y_win0, seeded)
    rake = Curve(((k.y0, 0.0), (door_breaks[0], 0.0), (spans[-1][1], lean), (k.y_rg1, 0.0),
                  (k.y1, 0.0))) if lean else Curve(((k.y0, 0.0), (k.y1, 0.0)))
    edges = [y for s in spans for y in s]
    s_ws = _apart(k.y_ws, edges)
    s_rw = _apart(roof_station(rake, k.y_rw), edges)
    sunroof = None
    if "sunroof" in v.options and k.y_rw - k.y_ws > 0.9:
        y = k.y_ws + 0.2
        sunroof = tuple(_apart(s, edges) for s in (y, y + min(0.75, k.y_rw - k.y_ws - 0.5)))
    rear_glass = (s_rw, k.y_rg1)
    bow = seeded("screen bow").draw(kind.screen_bow)
    bow_rear = -0.7 * bow if roof.deck[1] > 0 else 0.0
    screen_bow = Curve(((k.y0, 0.0), (k.y_cowl - 0.7, 0.0), (k.y_cowl, bow), (k.y_ws, 0.6 * bow),
                        (mid, 0.0), (k.y_rw, 0.6 * bow_rear), (k.y_rg1, bow_rear),
                        (k.y1 - 0.05, 0.0), (k.y1, 0.0)), 0.1)
    tail = ((edges[-1] + 0.04, 1.0), (k.y_rg1 + (0.3 if roof.deck[1] > 0 else 0.0), 0.0),
            (k.y1, 0.0)) if k.pickup or roof.deck[1] > 0 else ((k.y1, 1.0),)
    cabin = Curve(((k.y0, 0.0), (k.y_cowl - 0.45, 0.0), (y_win0 - 0.04, 1.0), *tail))
    pillar = seeded("windscreen pillar").draw((0.08, 0.11))
    line = Curve(((k.y0, 0.24), (k.y_cowl - 0.09, pillar + 0.03), (k.y_cowl, pillar),
                  (k.y1, pillar)))
    ledge = seeded("window ledge")
    shelf = Curve(((k.y0, 0.06), (k.y_cowl, ledge.draw(kind.shelf[0])),
                   (k.y_rg1, ledge.draw(kind.shelf[1])), (k.y1, 0.07)), 0.2)
    zones = Zones(
        windscreen=(k.y_cowl, s_ws), rear_glass=rear_glass, cowl=(k.y_cowl - 0.08, k.y_cowl),
        side_windows=tuple(spans),
        doors=tuple(zip(("front", "sliding" if roof.side_windows.startswith("van") else "rear"), door_breaks)),
        black_pillars=tuple(pillars) if "pillar_black" in v.options else (),
        sunroof=sunroof, bumper_front=k.yf - k.ra - 0.03,
        bumper_rear=_apart(k.yr + k.ra + 0.03, [*edges, *rear_glass]),
        bumper=v.bumper)
    forced = [k.y_cowl - 0.08, k.y_cowl, s_ws, s_rw, k.y_rg1, zones.bumper_front,
              zones.bumper_rear, *[y for s in spans for y in s], *(sunroof or ())]
    turns = [roof_station(rake, c + o) for c in (k.y_ws, k.y_rw) for o in (-0.07, 0.07)]
    return Layout(top=top, belt=belt, floor=floor, half_width=half_width, crown=crown,
                 z_wide=z_wide, z_bumper=z_bumper,
                 tumble=math.tan(math.radians(seeded("tumblehome").draw(kind.tumblehome))),
                 shelf=shelf, rake=rake, screen_bow=screen_bow, cabin=cabin,
                 creases=_creases(kind, v, k, wedge, seeded), rail=rail, line=line,
                 front=front, rear=rear, zones=zones, stations=tuple(forced),
                 soft_stations=tuple(turns))


# ---------- the plan -------------------------------------------------------

def _dress(car: Draft, roof: Roof) -> None:
    k, van = car.k, roof.side_windows.startswith("van")
    dress.side_doors(car)
    dress.axles(car)
    if k.pickup:
        dress.bed(car)
    dress.front(car)
    dress.rear(car, dress.bed_gate(car) if k.pickup else dress.boot(car) if roof.deck[1] > 0
               else dress.hatch(car, "twin_rear" if van else "tailgate"), badge=not van)
    if van:
        dress.twin_doors(car)
    dress.exhaust(car)
    dress.sides(car, k.y_bed + 0.3 if k.pickup else None, (0.2, 0.2 if van or k.pickup else 0.125))
    dress.options(car)
    if k.pickup:
        dress.bed_cover(car)


def plan_car(spec: CarSpec) -> Plan:
    kind = KINDS[spec.kind]
    v = pick_variants(kind, spec)
    roof = ROOFS[v.roof]
    seeded = streams("cars", spec.kind, spec.seed)
    keys, ex = _keys(kind, roof, v, seeded)
    lay = _layout(kind, roof, v, keys, ex, seeded)
    if not glass_columns(lay, lay.zones.rear_glass):
        # a short, square tail: the roof comes down behind its tip, and the rear glass with
        # it. Bring both in, to end at the tip
        ahead = keys.y_rg1 - lay.rear.y
        keys = replace(keys, y_rw=keys.y_rw - ahead, y_rg1=lay.rear.y)
        lay = _layout(kind, roof, v, keys, ex, seeded)
    car = Draft(kind, v, keys, lay, seeded)
    _dress(car, roof)
    made = car.all_parts()
    return Plan(spec=spec, variants=car.v, colors=pick_colors(kind, spec, car.v),
                dims=_measure(car, geometry.make(car.on, made, car.wheel)), layout=lay, parts=made,
                lines=tuple(car.lines), footprints=tuple(car.footprints), wheel=car.wheel,
                wheels=tuple(car.wheels), lights=tuple(car.lights), doors=tuple(car.doors),
                points=car.points, surface=car.on)


def _measure(car: Draft, full: geometry.Car) -> Dims:
    """The car's size, taken from its meshes at full detail: what stands out furthest can be a
    lamp's lens, a plate or a bull bar's tube."""
    k = car.k
    lo, hi = bounds([full.shell, *(p.mesh for p in full.parts)])
    on_body = [p.mesh for p in full.parts if p.name not in ("mirror", "handle")]
    wheel = car.wheels[0]
    return Dims(length=round(hi[1] - lo[1], 4),
                width=round(2 * max(abs(p[0]) for m in (full.shell, *on_body) for p in m.verts), 4),
                height=round(hi[2], 4), wheelbase=round(k.yr - k.yf, 4),
                track=round(2 * wheel.hub[0], 4), wheel_radius=round(k.r, 4),
                tyre_width=round(car.wheel["width"], 4), clearance=round(k.clear, 4),
                front_overhang=round(k.yf - lo[1], 4), rear_overhang=round(hi[1] - k.yr, 4))


# ---------- sidecar --------------------------------------------------------

def plan_to_dict(plan: Plan) -> dict:
    """Plain-data summary of a car for the engine and the texture program (JSON)."""
    def r(x):
        if isinstance(x, float):
            return round(x, 4)
        if isinstance(x, (tuple, list)):
            return [r(i) for i in x]
        return x

    zones = plan.layout.zones

    def centre(span):       # where the glass starts and ends on the car's centreline
        return span and [r(y) for _, y, _ in row_line(plan.layout, ROWS - 1,
                                                      glass_ends(plan.layout, span))]

    return {
        "version": PLAN_VERSION,
        "family": "cars",
        "spec": asdict(plan.spec),
        "kind": plan.spec.kind,
        "variants": {k: r(x) for k, x in asdict(plan.variants).items()},
        "colors": dict(plan.colors),
        "dimensions": {k: r(x) for k, x in asdict(plan.dims).items()},
        "width_with_mirrors": r(2 * plan.points["mirror_left"][0]),
        "wheels": [{k: r(x) for k, x in asdict(w).items()} for w in plan.wheels],
        "doors": [{k: r(x) for k, x in asdict(d).items()} for d in plan.doors],
        "lights": [{k: r(x) for k, x in asdict(li).items()} for li in plan.lights],
        "points": {k: r(p) for k, p in plan.points.items()},
        "glass": {
            "windscreen": centre(zones.windscreen),
            "rear": centre(zones.rear_glass),
            "side": [r(s) for s in plan.layout.zones.side_windows],
            "side_lean": [[r(plan.layout.rake.at(y)) for y in s]
                          for s in plan.layout.zones.side_windows],
            "sunroof": centre(zones.sunroof),
        },
    }
