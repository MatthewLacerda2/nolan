"""A cab and an open bed behind it: one shell, parted by a slot, with the bed cut out of it."""
from dataclasses import replace

from core.streams import Streams

from .. import dress, shape
from ..body import Layout
from ..kind import Design, Kind, Roof, Variants
from ..structure import Draft


def _windows(k: shape.Keys, start: float, roof: Roof, seeded: Streams) -> shape.Windows:
    """A window per door, and a small one behind the door of an extended cab."""
    half = shape.pillar_width(seeded) / 2
    end = k.y_rw - seeded("rear pillar").draw((0.08, 0.12))
    if roof.doors == 2:
        y_b = shape.between_doors(k, start, end, seeded)
        doors = (("front", y_b), ("rear", end + 0.06))
    elif roof.quarter:
        y_b = end - seeded("front door").draw((0.3, 0.38))
        doors = (("front", y_b),)
    else:
        return shape.Windows(((start, end),), (("front", end + 0.06),))
    return shape.Windows(((start, y_b - half), (y_b + half, end)), doors)


def _layout(kind: Kind, v: Variants, k: shape.Keys, seeded: Streams) -> Layout:
    bed = (k.y_rg1, k.deck, 0.06), (k.y1, k.deck, 0.0)
    # the gate stands upright, and the step bumper takes the place of the body's own
    gate = replace(shape.tail(kind, k, seeded), y=k.y1 - 0.004, bulge=0.0, lean=0.0, proud=0.004)
    return shape.body(
        kind, k, v, seeded, top=shape.top_line(kind, k, seeded, bed), front=shape.nose(kind, k, seeded), rear=gate,
        windows=lambda start: _windows(k, start, kind.rooflines[v.roof], seeded), cabin_end=k.y_rg1)


def recipe(kind: Kind, v: Variants, seeded: Streams) -> Draft:
    roof = kind.rooflines[v.roof]
    k = shape.bonnet(kind, shape.stance(kind, roof.size, v.options, seeded), seeded)
    y_rw = k.y_ws + seeded("cab").draw(roof.cab)
    k = replace(k, y1=k.y1 - dress.STEP_OUT, y_rw=y_rw, y_rg1=y_rw + seeded("rear glass").draw(roof.rear_run),
                deck=k.belt + seeded("deck height").draw(roof.deck_rise))
    k, lay = shape.settled(k, lambda k: _layout(kind, v, k, seeded))
    car = Draft(kind, v, k, lay, seeded)
    dress.side_doors(car)
    dress.axles(car, housed=True)
    start = dress.cab_gap(car)
    dress.bed(car, start)
    dress.front(car)
    gate = dress.bed_gate(car)
    dress.rear(car, gate, badge=False, reflectors=False)
    dress.bed_gate_dress(car, gate)
    dress.step_bumper(car)
    dress.exhaust(car)
    dress.sides(car, filler_at=start + 0.3, mirror=(0.2, 0.2))
    dress.options(car)
    return car


# the least and the most found of each on real ones (REFERENCES.md); measured.py reads them off a car
MEASURED = {
    "length": (4.681, 6.025), "width": (1.682, 2.192), "height": (1.592, 1.991), "wheelbase": (2.649, 3.886),
    "height / width": (0.896, 1.016), "wheelbase / length": (0.566, 0.645),
    "front overhang / wheelbase": (0.247, 0.327), "rear overhang / wheelbase": (0.312, 0.418),
    "front share of the overhangs": (0.391, 0.471), "track / width": (0.806, 0.855),
    "wheel / height": (0.39, 0.464), "tyre width / wheel": (0.279, 0.361), "clearance": (0.175, 0.284),
    "beltline": (0.997, 1.265), "windscreen foot behind the front axle": (0.29, 0.43),
    "windscreen angle": (33.0, 42.5), "bed length": (1.52, 2.482), "bed depth": (0.419, 0.566),
}

# what the designs have in common, and what one does not say
COMMON = Kind(
    label="Pickup", description="Cab and open bed on a ladder frame, of four designs; single, extended or crew cab",
    design=Design(
        wheelbase=(3.1, 3.4), tall=(0.925, 0.985), cowl=(0.3, 0.42), belt=(0.625, 0.648),
        width=(1.8, 1.98), overhangs=(0.6, 0.64), front_share=(0.43, 0.46), clearance=(0.2, 0.24),
        wheel=(0.405, 0.43), tyre=(0.309, 0.319), bonnet=(0.96, 1.0),
        screen=(34.5, 41), tumblehome=(12, 17)),
    wheel_inset=(0.0175, 0.026), cowl_rise=(0.02, 0.05), wedge=(0.0, 0.02), nose=(0.1, 0.16), nose_drop=(0.03, 0.05),
    tail=(0.05, 0.07), tail_drop=(0.012, 0.02), rear_taper=(0.005, 0.015), nose_lean=(0.03, 0.1), wheel_gap=(0.05, 0.07),
    rim_ratio=(0.56, 0.64),
    roofs=("crew_cab",),
    wheels=("steel", "spoke5", "spoke6"),
    headlights=("rect",), taillights=("vertical",), taillight_cells=("stacked", "columns", "band"),
    grilles=("wide",), intakes=("slot", "wide"),
    bumpers=("chrome", "black", "painted"),
    rear_plates=("bumper",), bed_depth=(0.43, 0.5),
    triangle_suggestion=45500, triangle_ceiling=227500, coarser_suggestions=(18000, 9600),
    rooflines={}, recipe=recipe, measured=MEASURED,
)


def _design(rooflines: dict[str, Roof], measured: dict[str, tuple[float, float]] | None = None, **own) -> Kind:
    """One design: what it has of its own over COMMON, held to the span of its own class where that has
    at least four trucks."""
    return replace(COMMON, rooflines=rooflines, measured=MEASURED | (measured or {}), **{"roofs": tuple(rooflines)} | own)


DESIGNS = {
    # an American full-size one: a tall square front, an upright grille between stacked lamps, a long flat bonnet
    "fullsize": _design(
        {"crew_cab": Roof("Full-size, crew cab", 2, rear_run=(0.06, 0.09), cab=(1.6, 1.68), deck_rise=(-0.01, 0.02), size=(0.35, 1.0)),
         "extended_cab": Roof("Full-size, extended cab", 1, rear_run=(0.06, 0.09), cab=(1.28, 1.4), deck_rise=(-0.01, 0.02),
                              quarter=1.0, size=(0.0, 0.7))},
        {"length": (5.591, 6.025), "height": (1.819, 1.956), "wheelbase": (3.429, 3.886),
         "height / width": (0.902, 0.967), "wheelbase / length": (0.602, 0.645)},
        design=Design(
            wheelbase=(3.53, 3.7), tall=(0.92, 0.935), cowl=(0.3, 0.36), belt=(0.638, 0.65),
            width=(1.985, 2.024), overhangs=(0.605, 0.622), front_share=(0.43, 0.455), clearance=(0.21, 0.24),
            wheel=(0.405, 0.425), tyre=(0.309, 0.33), bonnet=(0.985, 1.0), screen=(36, 41), tumblehome=(13, 16)),
        cowl_rise=(0.03, 0.05), nose=(0.07, 0.1), nose_drop=(0.02, 0.03), nose_lean=(0.0, 0.04), nose_bow=(0.02, 0.04),
        front_taper=(0.01, 0.025), bonnet_lift=(0.035, 0.05), bonnet_dome=(0.45, 0.65), bonnet_crown=(0.015, 0.025),
        wing_edge=2.6, shoulder_drop=(0.09, 0.12), bumper_out=0.06, bumper_top=0.41, arch_form=2.5,
        roof_drop=(0.02, 0.035), roof_round=(0.12, 0.16), roof_crown=(0.025, 0.035),
        shoulders=("full", "full", "front"),
        wheels=("spoke5", "spoke6", "split5", "spoke6"), rims=("silver", "silver", "dark"),
        headlights=("stack", "stack", "tower"), headlight_units=("bowls", "projector"), lamp_most=0.17, lamp_tall=(0.85, 1.0),
        taillight_cells=("stacked", "columns", "band", "hoop"), upright_wide=(0.15, 0.18), upright_tall=(0.72, 0.9),
        grilles=("wide", "arch", "wide", "split"), grille_fills=("blades", "mesh", "bars"), grille_frames=("chrome", "chrome", "body"),
        intakes=("slot", "wide", "trio"), bumpers=("chrome", "chrome", "painted"), handles=("pull",),
        handle_finishes=("chrome", "body"), sills=("trim", "body"), pressings=("panel", "none", "panel"), bed_depth=(0.52, 0.56),
        options={"running_boards": 0.5, "bonnet_ridge": 0.4, "door_crease": 0.5, "mirror_black": 0.3, "fog_lights": 0.5,
                 "bed_cover": 0.25, "bed_cap": 0.2, "tool_box": 0.3, "rail_caps": 0.5},
    ),
    # a mid-size Japanese one, with any of the three cabs: lower and rounder, a sloping nose between slim swept lamps, round flanks
    "midsize": _design(
        {"crew_cab": Roof("Mid-size, crew cab", 2, rear_run=(0.08, 0.12), cab=(1.03, 1.16), deck_rise=(0.0, 0.03), size=(0.4, 1.0)),
         "extended_cab": Roof("Mid-size, extended cab", 1, rear_run=(0.08, 0.12), cab=(0.9, 1.08), deck_rise=(0.0, 0.03),
                              quarter=1.0),
         "single_cab": Roof("Mid-size, single cab", 1, rear_run=(0.08, 0.12), cab=(0.62, 0.72), deck_rise=(0.0, 0.03), size=(0.0, 0.6))},
        {"length": (5.0, 5.286), "width": (1.75, 1.895), "height": (1.669, 1.879), "wheelbase": (3.0, 3.246),
         "height / width": (0.91, 1.016), "wheelbase / length": (0.587, 0.614)},
        design=Design(
            wheelbase=(3.07, 3.21), tall=(0.955, 0.985), cowl=(0.3, 0.35), belt=(0.628, 0.64),
            width=(1.81, 1.88), overhangs=(0.635, 0.647), front_share=(0.394, 0.407), clearance=(0.2, 0.23),
            wheel=(0.405, 0.425), tyre=(0.309, 0.32), bonnet=(0.86, 0.9), screen=(35, 37), tumblehome=(16, 19)),
        cowl_rise=(0.02, 0.035), wedge=(0.02, 0.04), nose=(0.26, 0.34), nose_drop=(0.06, 0.08), nose_lean=(0.15, 0.28),
        nose_bow=(0.1, 0.14), front_taper=(0.03, 0.05), screen_bow=(0.05, 0.08), bonnet_crown=(0.035, 0.05),
        bonnet_lift=(0.012, 0.022), bonnet_dome=(0.25, 0.4), barrel=(0.012, 0.02), bumper_out=0.016, bumper_top=0.45,
        roof_drop=(0.05, 0.07), roof_brow=(0.02, 0.03), roof_peak=(0.35, 0.45), roof_round=(0.2, 0.28), roof_crown=(0.05, 0.065),
        shoulders=("soft", "rear", "soft"),
        wheels=("spoke6", "spoke5", "spoke7", "steel"), rims=("silver",),
        headlights=("swept", "wing", "drop"), headlight_units=("bowls", "projector", "bowls"), corners=("clear", "amber"),
        lamp_inner=(0.5, 0.6), lamp_tall=(0.75, 0.9), lamp_wrap=(0.16, 0.26), taillight_cells=("stacked", "rounds", "columns"), upright_wide=(0.12, 0.15), upright_tall=(0.8, 1.0),
        grilles=("arch", "slot", "split", "tall", "wide", "oval"), grille_fills=("slats", "mesh", "blades", "bars"), grille_frames=("body", "chrome", "slim"),
        intakes=("wide", "trio", "slot"), bumpers=("painted", "painted", "chrome", "black"), handles=("pull", "flap"), handle_finishes=("body", "trim"),
        sills=("body",), repeaters=("wing",), pressings=("none", "ribs", "panel"), bed_depth=(0.44, 0.47),
        options={"arch_flares": 0.45, "running_boards": 0.3, "roll_bar": 0.45, "fog_lights": 0.6, "mirror_black": 0.4,
                 "bed_cover": 0.2, "bed_cap": 0.25, "bonnet_ridge": 0.3},
    ),
    # an older square work truck: flat panels, one sealed row of square lamps and grille, steel wheels, a long bed
    "worktruck": _design(
        {"single_cab": Roof("Work truck, single cab", 1, rear_run=(0.05, 0.07), cab=(0.83, 0.9), deck_rise=(-0.05, -0.03), size=(0.0, 1.0)),
         "extended_cab": Roof("Work truck, extended cab", 1, rear_run=(0.05, 0.07), cab=(1.1, 1.2), deck_rise=(-0.05, -0.03),
                              quarter=1.0, size=(0.45, 1.0))},
        design=Design(
            wheelbase=(2.9, 3.33), tall=(0.925, 0.96), cowl=(0.3, 0.37), belt=(0.632, 0.645),
            width=(1.75, 1.96), overhangs=(0.62, 0.65), front_share=(0.415, 0.44), clearance=(0.19, 0.22),
            wheel=(0.4, 0.418), tyre=(0.285, 0.302), bonnet=(0.94, 0.97), screen=(39, 42), tumblehome=(12, 14)),
        cowl_rise=(0.015, 0.025), wedge=(-0.005, 0.005), nose=(0.045, 0.07), nose_drop=(0.012, 0.02), nose_lean=(-0.02, 0.02),
        nose_bow=(0.005, 0.015), front_taper=(0.005, 0.015), screen_bow=(0.01, 0.02), bonnet_crown=(0.006, 0.012),
        bonnet_dome=(0.1, 0.25), wing_edge=3.8, wheel_inset=(0.025, 0.032), shoulder_drop=(0.07, 0.09), arch_form=3.0, bumper_out=0.075, bumper_top=0.36,
        roof_drop=(0.008, 0.015), roof_brow=(0.004, 0.01), roof_round=(0.05, 0.08), roof_crown=(0.018, 0.028), roof_edge=(0.03, 0.038),
        shoulders=("full", "full", "soft"),
        wheels=("steel", "steel", "hubcap", "steel"),
        headlights=("rect", "rect", "round", "round_pair"), headlight_units=("fluted", "bowls", "fluted"), corners=("amber", "stripe"),
        lamp_inner=(0.62, 0.68), lamp_tall=(0.6, 0.75), lamp_wrap=(0.03, 0.05), lamp_most=0.1,
        upright_wide=(0.1, 0.13), upright_tall=(0.5, 0.75), surrounds=("trim", "chrome"),
        grilles=("wide", "slot", "wide"), grille_fills=("bars", "slats", "mesh"), grille_frames=("chrome", "black", "slim"),
        intakes=("none", "slot"), bumpers=("chrome", "black", "chrome"), handles=("flap",), handle_finishes=("chrome", "trim"),
        sills=("body",), pressings=("panel", "pair", "ribs"), bed_depth=(0.46, 0.5),
        options={"ladder_rack": 0.45, "tool_box": 0.5, "rail_caps": 0.4, "mirror_black": 0.7, "door_crease": 0.6},
    ),
    # a lifted off-road one: high over large tyres in black flares, a stub of a nose over a skid plate, a bar behind the cab
    "offroad": _design(
        {"crew_cab": Roof("Off-road, crew cab", 2, rear_run=(0.06, 0.1), cab=(1.11, 1.2), deck_rise=(0.02, 0.05), size=(0.4, 1.0)),
         "extended_cab": Roof("Off-road, extended cab", 1, rear_run=(0.06, 0.1), cab=(0.96, 1.05), deck_rise=(0.02, 0.05),
                              quarter=1.0, size=(0.0, 0.7))},
        design=Design(
            wheelbase=(3.18, 3.36), tall=(0.925, 0.96), cowl=(0.34, 0.39), belt=(0.63, 0.638),
            width=(1.96, 2.07), overhangs=(0.6, 0.62), front_share=(0.419, 0.435), clearance=(0.262, 0.282),
            wheel=(0.445, 0.462), tyre=(0.335, 0.358), bonnet=(0.93, 0.96), screen=(35, 38), tumblehome=(14, 17)),
        wheel_inset=(0.0, 0.006), cowl_rise=(0.03, 0.045), wedge=(0.03, 0.05), nose=(0.16, 0.2), nose_drop=(0.03, 0.045),
        nose_lean=(0.02, 0.08), nose_bow=(0.05, 0.08), front_taper=(0.05, 0.07), screen_bow=(0.03, 0.05), bonnet_crown=(0.02, 0.03),
        bonnet_lift=(0.045, 0.06), bonnet_dome=(0.3, 0.5), wing_edge=2.0, bumper_out=0.07, bumper_top=0.4, chin=(0.05, 0.07),
        heel=(0.06, 0.09), wheel_gap=(0.07, 0.085), arch_form=2.4, roof_drop=(0.03, 0.045),
        shoulders=("wedge", "rear", "full"),
        wheels=("spoke6", "lattice", "spoke5", "steel"), rims=("dark", "black", "silver"), rim_ratio=(0.5, 0.54),
        headlights=("slim", "rect", "round", "tower"), headlight_units=("projector", "bowls", "quad"), corners=("clear", "amber"),
        lamp_inner=(0.56, 0.62), lamp_tall=(0.7, 0.85), lamp_wrap=(0.05, 0.08), lamp_most=0.13,
        taillight_cells=("rounds", "hoop", "band"), upright_wide=(0.14, 0.17), upright_tall=(0.65, 0.85), surrounds=("trim",),
        grilles=("wide", "arch", "wide"), grille_fills=("mesh", "blades", "bars"), grille_frames=("black", "black", "body"),
        intakes=("wide", "slot"), bumpers=("black",), handles=("pull",), handle_finishes=("trim",), sills=("trim",),
        pressings=("ribs", "panel", "none"), bed_depth=(0.45, 0.5),
        options={"arch_flares": 1.0, "roll_bar": 0.75, "bull_bar": 0.4, "skid_plate": 0.8, "fog_lights": 0.6, "mirror_black": 1.0,
                 "rail_caps": 0.5, "bonnet_ridge": 0.4},
    ),
}

KIND = replace(COMMON, rooflines={name: roof for row in DESIGNS.values() for name, roof in row.rooflines.items()},
               roofs=("single_cab", "extended_cab", "crew_cab"), designs=DESIGNS)
