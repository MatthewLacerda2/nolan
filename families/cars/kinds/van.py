"""A tall box behind a short bonnet: a sliding door on the kerb side and two doors at the rear."""
import math
from dataclasses import replace

from core.streams import Streams

from .. import dress, shape
from ..body import Layout
from ..kind import Design, Kind, Roof, Variants
from ..structure import Draft

PAINTS = (
    ("#f2f2ef", 40), ("#e8e6df", 10),
    ("#b6b9bc", 10), ("#5d6166", 8), ("#0d0e10", 6),
    ("#1f3a66", 6), ("#9c1b1f", 4), ("#2f4f3a", 2), ("#c99a2e", 1),
)


def _windows(k: shape.Keys, start: float, roof: Roof, seeded: Streams) -> shape.Windows:
    """The front doors' windows and the roofline's `panes` behind them. The sliding door ends on the pillar behind
    its window."""
    half = shape.pillar_width(seeded) / 2
    length = k.y1 - k.y0
    # a door is no longer on a long body
    y_b = max(k.door_edge + min(LONG_DOORS[0], seeded("front door").draw((0.185, 0.21)) * length), k.y_ws + 0.2)
    slide = y_b + min(LONG_DOORS[1], seeded("sliding door").draw((0.195, 0.215)) * length)
    first, end = y_b + half, k.y_rw - seeded("rear pillar").draw((0.15, 0.25))
    if roof.panes < 2:
        panes = [(first + 0.02, slide - half)][:roof.panes]
    else:
        n = max(2, min(roof.panes, round((end - y_b) / 0.75)))
        step = (end - first) / n
        panes = [(first + i * step + (half if i else 0.0), first + (i + 1) * step - (half if i < n - 1 else 0.0)) for i in range(n)]
        slide = 0.5 * (panes[0][1] + panes[1][0])
    return shape.Windows(((start, y_b - half), *panes), (("front", y_b), ("sliding", slide)))


def _layout(kind: Kind, v: Variants, k: shape.Keys, brow: float, seeded: Streams) -> Layout:
    roof = kind.rooflines[v.roof]
    top = shape.top_line(kind, k, seeded, brow=brow, climb=shape.climb_line(k, v.roof_climb, seeded))
    return shape.body(
        kind, k, v, seeded, top=top, front=shape.nose(kind, k, seeded),
        rear=replace(shape.tail(kind, k, seeded), drop=0.01),      # the glass runs on over it
        windows=lambda start: _windows(k, start, roof, seeded), blind=roof.blind,
        glass_under=math.inf if v.roof_climb in ("none", "cap") else top.at(k.y_ws + 0.1))


LONG_DOORS = (1.12, 1.25)       # a front and a sliding door, from the one's front edge to the other's rear one, at most, m


def recipe(kind: Kind, v: Variants, seeded: Streams) -> Draft:
    roof = kind.rooflines[v.roof]
    k = shape.stance(kind, roof.size, v.options, seeded)
    capped = v.roof_climb == "cap"
    if capped:          # the body is a low van's, under the cap
        k = replace(k, height=k.height - k.raised)
    brow = seeded("roof brow").draw(kind.roof_brow) + (0.0 if capped else k.raised)         # the screen ends under it
    k = replace(shape.bonnet(kind, replace(k, height=k.height - brow), seeded), height=k.height)
    k = shape.hatch(k, roof, seeded)
    k, lay = shape.settled(k, lambda k: _layout(kind, v, k, brow, seeded))
    car = Draft(kind, v, k, lay, seeded)
    dress.side_doors(car)
    dress.axles(car)
    dress.front(car)
    dress.rear(car, dress.hatch(car, "twin_rear"), badge=False)
    dress.twin_doors(car)
    dress.load_sides(car, roof.panes)
    if capped:
        dress.roof_cap(car)
    dress.exhaust(car)
    dress.sides(car, mirror=(0.2, 0.24))
    dress.options(car)
    return car


# the least and the most found of each on real ones (REFERENCES.md); measured.py reads them off a car
MEASURED = {
    "length": (4.035, 6.945), "width": (1.672, 2.05), "height": (1.75, 2.93), "wheelbase": (2.605, 4.325),
    "height / width": (0.877, 1.47), "wheelbase / length": (0.586, 0.674),
    "front overhang / wheelbase": (0.214, 0.325), "rear overhang / wheelbase": (0.277, 0.408),
    "front share of the overhangs": (0.399, 0.54), "track / width": (0.802, 0.883),
    "wheel / height": (0.243, 0.392), "tyre width / wheel": (0.287, 0.33), "clearance": (0.139, 0.196),
    "windscreen foot behind the front axle": (-0.28, 0.05),
}

# what the designs have in common, and what one does not say
COMMON = Kind(
    label="Van", description="Tall one-and-a-half-box van of four designs, for loads or passengers",
    design=Design(
        wheelbase=(2.95, 3.3), tall=(0.96, 1.025), cowl=(-0.24, 0.0), belt=(0.57, 0.595),
        width=(1.86, 2.0), overhangs=(0.585, 0.635), front_share=(0.42, 0.505), clearance=(0.15, 0.178),
        wheel=(0.345, 0.38), tyre=(0.305, 0.325), bonnet=(0.84, 0.89),
        screen=(35, 44), tumblehome=(9, 14)),
    cowl_rise=(0.03, 0.06), wedge=(0.0, 0.02), nose=(0.16, 0.24), nose_drop=(0.05, 0.08),
    tail=(0.08, 0.14), tail_drop=(0.02, 0.04), nose_lean=(0.3, 0.5), wheel_gap=(0.04, 0.055),
    rim_ratio=(0.58, 0.64),
    roofs=("van_panel",),
    wheels=("steel", "hubcap"),
    headlights=("rect",), taillights=("vertical",), taillight_cells=("stacked", "columns", "band"),
    grilles=("wide",), intakes=("slot", "wide"), roof_drop=(0.01, 0.01),
    bumpers=("black", "painted", "strip"),
    rear_plates=("bumper",),        # a line down the middle is where it would be
    triangle_suggestion=48500, triangle_ceiling=242500, coarser_suggestions=(17500, 10100),
    paints=PAINTS, rooflines={}, recipe=recipe, measured=MEASURED,
)


def _design(rooflines: dict[str, Roof], measured: dict[str, tuple[float, float]] | None = None, **own) -> Kind:
    """One design: what it has of its own over COMMON, held to the span of its own class where that has
    at least four vans."""
    return replace(COMMON, rooflines=rooflines, measured=MEASURED | (measured or {}), **{"roofs": tuple(rooflines)} | own)


RUN = (0.05, 0.08)      # of the upright rear, m

DESIGNS = {
    # an American full-size cargo van: a long square nose with an upright grille, flat sides, chrome
    "cargo": _design(
        {"van_panel": Roof("Full-size, glass in the rear doors only", 1, rear_run=RUN),
         "van_blind": Roof("Full-size, no glass behind the front doors", 1, rear_run=RUN, blind=True)},
        design=Design(
            wheelbase=(3.42, 3.52), tall=(1.0, 1.03), cowl=(-0.02, 0.04), belt=(0.588, 0.602),
            width=(1.98, 2.02), overhangs=(0.56, 0.6), front_share=(0.45, 0.48), clearance=(0.165, 0.19),
            wheel=(0.35, 0.372), tyre=(0.305, 0.325), bonnet=(0.9, 0.94), screen=(42, 47), tumblehome=(9, 11)),
        cowl_rise=(0.03, 0.045), nose=(0.08, 0.12), nose_drop=(0.03, 0.045), nose_lean=(0.02, 0.08), nose_bow=(0.02, 0.04),
        front_taper=(0.02, 0.035), tail=(0.06, 0.09), tail_lean=(0.0, 0.04), roof_brow=(0.02, 0.035), roof_round=(0.14, 0.2),
        roof_crown=(0.03, 0.045), bonnet_crown=(0.02, 0.03), bonnet_dome=(0.15, 0.3), wing_edge=2.6, shoulder_drop=(0.1, 0.13),
        arch_form=2.4, bumper_out=0.05, bumper_top=0.36,
        shoulders=("full", "soft", "full"),
        headlights=("rect", "stack", "rect"), headlight_units=("fluted", "bowls", "quad"), corners=("amber", "stripe"),
        lamp_inner=(0.6, 0.67), lamp_tall=(0.65, 0.85), lamp_wrap=(0.03, 0.06), lamp_most=0.13,
        upright_wide=(0.11, 0.13), upright_tall=(0.55, 0.75), surrounds=("trim", "chrome"),
        grilles=("wide", "arch", "wide"), grille_fills=("bars", "slats", "mesh"), grille_frames=("chrome", "chrome", "black"),
        intakes=("none", "slot"), bumpers=("chrome", "chrome", "black"), handles=("flap",), handle_finishes=("trim", "chrome"),
        sills=("body",), pressings=("panel", "panel", "ribs"),
        options={"roof_rack": 0.35, "mirror_black": 0.9, "door_crease": 0.6},
    ),
    # a tall European one, short to very long: a roof to stand under that climbs in a step, in a slope or as a moulded cap,
    # a nose from a stub to a short bonnet, lamps low in it or tall ones up the wing
    "highroof": _design(
        {"van_blind": Roof("High roof, no glass behind the front doors", 1, rear_run=RUN, blind=True),
         "van_crew": Roof("High roof, a window in the sliding door", 1, rear_run=RUN, panes=1, blind=True),
         "van_windowed": Roof("High roof, windows all round", 1, rear_run=RUN, panes=4, blind=True, size=(0.25, 1.0))},
        {"length": (4.963, 6.945), "width": (1.974, 2.05), "height": (2.254, 2.93), "wheelbase": (3.0, 4.325),
         "height / width": (1.1, 1.47), "wheelbase / length": (0.586, 0.638)},
        design=Design(
            wheelbase=(3.15, 4.12), tall=(0.965, 0.98), raised=(0.42, 0.7), cowl=(-0.26, 0.03), belt=(0.596, 0.606),
            width=(1.975, 2.045), overhangs=(0.59, 0.65), front_share=(0.42, 0.45), clearance=(0.17, 0.195),
            wheel=(0.352, 0.37), tyre=(0.3, 0.328), bonnet=(0.78, 0.88), screen=(43, 49), tumblehome=(5, 7)),
        cowl_rise=(0.04, 0.07), nose=(0.2, 0.28), nose_drop=(0.07, 0.1), nose_lean=(0.25, 0.4), nose_bow=(0.1, 0.14),
        front_taper=(0.06, 0.09), rear_taper=(0.0, 0.01), tail=(0.04, 0.06), tail_lean=(0.0, 0.02), screen_bow=(0.08, 0.12),
        climbs=("step", "slope", "cap"), roof_peak=(0.2, 0.5), roof_round=(0.2, 0.28), roof_crown=(0.03, 0.05), bonnet_dome=(0.3, 0.45),
        bonnet_crown=(0.04, 0.05), shoulder_drop=(0.12, 0.16), bumper_out=0.02, bumper_top=0.42,
        shoulders=("soft", "full", "soft"),
        headlights=("climb", "drop", "climb", "swept"), headlight_units=("bowls", "projector", "fluted"), corners=("clear", "amber"),
        lamp_inner=(0.56, 0.64), lamp_tall=(0.85, 1.0), lamp_wrap=(0.14, 0.22), lamp_most=0.2,
        upright_wide=(0.1, 0.13), upright_tall=(0.75, 1.0), surrounds=("trim",),
        grilles=("slot", "arch", "split"), grille_fills=("blades", "slats", "mesh"), grille_frames=("black", "body"),
        intakes=("wide", "slot", "wide"), bumpers=("black", "black", "painted"), handles=("pull",), handle_finishes=("trim",),
        sills=("trim",), pressings=("pair", "ribs", "panel"),
        options={"cladding": 0.4, "mirror_black": 1.0, "fog_lights": 0.3},
    ),
    # a compact one for the city: a car's round nose, a tall box behind it, small wheels
    "city": _design(
        {"van_panel": Roof("Compact, glass in the rear doors only", 1, rear_run=RUN),
         "van_crew": Roof("Compact, a window in the sliding door", 1, rear_run=RUN, panes=1)},
        {"length": (4.035, 4.587), "width": (1.672, 1.802), "height": (1.81, 2.014), "wheelbase": (2.605, 2.912),
         "height / width": (1.017, 1.122), "wheelbase / length": (0.608, 0.651)},
        design=Design(
            wheelbase=(2.65, 2.85), tall=(1.045, 1.1), cowl=(-0.06, 0.03), belt=(0.57, 0.585),
            width=(1.71, 1.797), overhangs=(0.575, 0.605), front_share=(0.492, 0.505), clearance=(0.145, 0.165),
            wheel=(0.325, 0.345), tyre=(0.295, 0.315), bonnet=(0.8, 0.85), screen=(35, 39), tumblehome=(9, 11)),
        cowl_rise=(0.03, 0.05), nose=(0.26, 0.36), nose_drop=(0.07, 0.1), nose_lean=(0.15, 0.3), nose_bow=(0.12, 0.16),
        front_taper=(0.05, 0.08), rear_taper=(0.01, 0.025), tail=(0.05, 0.08), tail_lean=(0.0, 0.03), screen_bow=(0.08, 0.12),
        roof_brow=(0.06, 0.09), roof_peak=(0.25, 0.4), roof_round=(0.2, 0.28), roof_crown=(0.03, 0.045), bonnet_dome=(0.3, 0.45),
        bonnet_crown=(0.04, 0.055), barrel=(0.008, 0.014), bumper_out=0.014, bumper_top=0.46,
        shoulders=("soft", "rear"),
        wheels=("hubcap", "steel", "hubcap"),
        headlights=("oval", "swept", "drop"), headlight_units=("bowls", "fluted"), corners=("clear", "stripe"),
        lamp_inner=(0.5, 0.58), lamp_tall=(0.85, 1.0), lamp_wrap=(0.12, 0.2), lamp_most=0.13,
        upright_wide=(0.09, 0.12), upright_tall=(0.8, 1.0), surrounds=("trim",),
        grilles=("slot", "split", "none", "oval"), grille_fills=("mesh", "slats"), grille_frames=("body", "black"),
        intakes=("wide", "trio", "slot"), bumpers=("black", "painted", "strip"), handles=("flap", "pull"),
        handle_finishes=("trim", "body"), sills=("trim", "body"), pressings=("panel", "none", "panel"),
        options={"roof_rack": 0.3, "mirror_black": 0.7, "fog_lights": 0.3, "roof_rails": 0.15},
    ),
    # one for passengers: longer and lower, a fast screen, windows all round, alloy wheels
    "passenger": _design(
        {"van_windowed": Roof("Passenger, windows all round", 1, rear_run=(0.1, 0.16), panes=3),
         "van_lounge": Roof("Passenger, two broad windows a side", 1, rear_run=(0.1, 0.16), panes=2)},
        {"length": (4.748, 5.093), "width": (1.901, 1.995), "height": (1.75, 1.959), "wheelbase": (3.0, 3.2),
         "height / width": (0.877, 1.029), "wheelbase / length": (0.595, 0.674)},
        design=Design(
            wheelbase=(3.01, 3.08), tall=(0.915, 0.96), cowl=(-0.02, 0.04), belt=(0.575, 0.592),
            width=(1.91, 1.99), overhangs=(0.62, 0.64), front_share=(0.465, 0.475), clearance=(0.142, 0.16),
            wheel=(0.36, 0.385), tyre=(0.305, 0.315), bonnet=(0.8, 0.85), screen=(31, 34), tumblehome=(13, 16)),
        cowl_rise=(0.03, 0.05), wedge=(0.02, 0.04), nose=(0.28, 0.36), nose_drop=(0.06, 0.09), nose_lean=(0.15, 0.3),
        nose_bow=(0.12, 0.17), front_taper=(0.05, 0.08), rear_taper=(0.02, 0.035), tail=(0.12, 0.17), tail_lean=(0.03, 0.08),
        screen_bow=(0.1, 0.14), roof_drop=(0.03, 0.05), roof_brow=(0.03, 0.05), roof_peak=(0.3, 0.45), roof_round=(0.2, 0.28),
        roof_crown=(0.05, 0.06), bonnet_dome=(0.35, 0.5), bonnet_crown=(0.04, 0.05), barrel=(0.012, 0.02), bumper_out=0.012,
        bumper_top=0.45,
        shoulders=("soft", "full", "rear"),
        wheels=("spoke5", "spoke7", "spoke10", "hubcap"), rims=("silver",),
        headlights=("swept", "wing", "drop"), headlight_units=("bowls", "projector", "quad"), corners=("clear", "amber"),
        lamp_inner=(0.48, 0.56), lamp_tall=(0.75, 0.95), lamp_wrap=(0.18, 0.26),
        taillight_cells=("stacked", "band", "rounds", "hoop"), upright_wide=(0.14, 0.18), upright_tall=(0.75, 1.0),
        grilles=("split", "arch", "slot", "wide"), grille_fills=("blades", "mesh", "slats"), grille_frames=("chrome", "slim", "body"),
        intakes=("wide", "trio"), bumpers=("painted", "painted", "strip_side"), handles=("pull",), handle_finishes=("body", "chrome"),
        sills=("body", "trim"), exhausts=("round", "oval"),
        options={"roof_rails": 0.6, "roof_rack": 0.15, "pillar_black": 0.8, "window_chrome": 0.3, "mirror_black": 0.1,
                 "fog_lights": 0.5, "door_crease": 0.5, "sunroof": 0.2},
    ),
}

KIND = replace(COMMON, rooflines={name: roof for row in DESIGNS.values() for name, roof in row.rooflines.items()},
               roofs=("van_panel", "van_blind", "van_crew", "van_windowed", "van_lounge"), designs=DESIGNS)
