"""A short two-box car whose whole tail opens, with three or five doors. Its recipe makes the SUV too."""
from dataclasses import replace

from core.streams import Streams

from .. import dress, shape
from ..body import Layout
from ..kind import Design, Kind, Roof, Variants
from ..structure import Draft


def _layout(kind: Kind, v: Variants, k: shape.Keys, seeded: Streams) -> Layout:
    return shape.body(
        kind, k, v, seeded, top=shape.top_line(kind, k, seeded), front=shape.nose(kind, k, seeded),
        rear=replace(shape.tail(kind, k, seeded), drop=0.01),      # the glass runs on over it
        windows=shape.side_windows(kind, v, k, seeded))


def recipe(kind: Kind, v: Variants, seeded: Streams) -> Draft:
    roof = kind.rooflines[v.roof]
    k = shape.bonnet(kind, shape.stance(kind, roof.size, v.options, seeded), seeded)
    k = shape.hatch(k, roof, seeded)
    k, lay = shape.settled(k, lambda k: _layout(kind, v, k, seeded))
    car = Draft(kind, v, k, lay, seeded)
    dress.side_doors(car)
    dress.axles(car)
    dress.front(car)
    dress.rear(car, dress.hatch(car), grip=True)
    dress.exhaust(car)
    dress.sides(car)
    dress.options(car)
    return car


# the least and the most found of each on real ones (REFERENCES.md); measured.py reads them off a car
MEASURED = {
    "length": (3.626, 4.152), "width": (1.572, 1.735), "height": (1.373, 1.53), "wheelbase": (2.42, 2.615),
    "height / width": (0.829, 0.91), "wheelbase / length": (0.605, 0.68),
    "front overhang / wheelbase": (0.281, 0.351), "rear overhang / wheelbase": (0.235, 0.311),
    "front share of the overhangs": (0.529, 0.571), "track / width": (0.827, 0.874),
    "wheel / height": (0.383, 0.442), "tyre width / wheel": (0.247, 0.317), "beltline": (0.855, 0.975),
    "windscreen foot behind the front axle": (0.07, 0.3), "windscreen angle": (25.0, 31.7),
}

# what the designs have in common, and what one does not say
COMMON = Kind(
    label="Hatchback", description="Short two-box car with a rear hatch, of four designs; three or five doors",
    design=Design(
        wheelbase=(2.43, 2.56), tall=(0.845, 0.885), cowl=(0.08, 0.28), belt=(0.619, 0.636),
        width=(1.64, 1.73), overhangs=(0.56, 0.615), front_share=(0.531, 0.565), clearance=(0.135, 0.155),
        wheel=(0.395, 0.43), tyre=(0.292, 0.315), bonnet=(0.81, 0.86),
        screen=(26, 31), tumblehome=(19, 23)),
    cowl_rise=(0.02, 0.035), wedge=(0.03, 0.07), nose=(0.18, 0.26), nose_drop=(0.05, 0.08),
    tail=(0.12, 0.18), tail_drop=(0.03, 0.05), nose_lean=(0.1, 0.25), wheel_gap=(0.03, 0.045),
    rim_ratio=(0.6, 0.68),
    roofs=("hatch_upright",),
    wheels=("steel", "hubcap", "hubcap", "spoke5", "spoke6"),
    headlights=("rect", "swept", "oval"),
    taillights=("rect", "vertical", "wrap"),
    grilles=("slot", "wide", "arch", "split"),
    intakes=("slot", "wide", "trio"),
    bumpers=("painted", "strip", "black"),
    triangle_suggestion=42000, triangle_ceiling=210000, coarser_suggestions=(17000, 8500),
    bonnet_lift=(0.006, 0.014), front_taper=(0.04, 0.07), rear_taper=(0.03, 0.05),
    nose_bow=(0.07, 0.11), tail_bow=(0.03, 0.06), screen_bow=(0.08, 0.11),
    shelf=((0.055, 0.07), (0.06, 0.08)), bumper_top=0.44, chin=(0.015, 0.04),
    headlight_units=("bowls", "projector", "quad", "fluted"),
    rooflines={}, recipe=recipe, measured=MEASURED,
)


def _design(rooflines: dict[str, Roof], **own) -> Kind:
    """One design: what it has of its own over COMMON. No class of hatchback has the four cars that would
    narrow its span (REFERENCES.md), so all are held to the kind's."""
    return replace(COMMON, rooflines=rooflines, roofs=tuple(rooflines), **own)


DESIGNS = {
    # a square one of the 1980s: flat panels, tight corners, an upright tailgate, black bumpers of its own
    "squareback": _design(
        {"hatch_upright": Roof("Square, five doors", 2, rear_run=(0.12, 0.18), pillar=(0.16, 0.24)),
         "hatch_3door": Roof("Square, three doors", 1, rear_run=(0.12, 0.2), broad=(0.04, 0.12), size=(0.0, 0.7))},
        design=Design(
            wheelbase=(2.43, 2.51), tall=(0.852, 0.87), cowl=(0.2, 0.285), belt=(0.622, 0.634),
            width=(1.62, 1.69), overhangs=(0.58, 0.61), front_share=(0.533, 0.55), clearance=(0.135, 0.155),
            wheel=(0.392, 0.41), tyre=(0.262, 0.285), bonnet=(0.89, 0.93), screen=(29.3, 30.7), tumblehome=(19, 21)),
        wheel_inset=(0.023, 0.028), cowl_rise=(0.015, 0.025), wedge=(0.0, 0.02), nose=(0.07, 0.1),
        nose_drop=(0.015, 0.025), tail=(0.06, 0.09), tail_lean=(0.02, 0.07), nose_lean=(0.02, 0.08),
        front_taper=(0.015, 0.03), rear_taper=(0.01, 0.02), nose_bow=(0.02, 0.04), tail_bow=(0.01, 0.02),
        screen_bow=(0.03, 0.045), shelf=((0.045, 0.055), (0.05, 0.06)), roof_drop=(0.012, 0.022),
        roof_brow=(0.004, 0.01), roof_round=(0.05, 0.08), roof_crown=(0.02, 0.03), roof_edge=(0.028, 0.036),
        bonnet_crown=(0.01, 0.016), bonnet_dome=(0.1, 0.2), wing_edge=3.0, shoulder_drop=(0.08, 0.1),
        arch_form=2.5, bumper_out=0.045, bumper_top=0.42,
        shoulders=("full", "full", "soft"),
        wheels=("steel", "steel", "hubcap", "lattice", "spoke10"),
        headlights=("rect", "rect", "round_pair"), headlight_units=("fluted", "fluted", "bowls"),
        corners=("amber", "stripe", "stripe"), lamp_inner=(0.52, 0.62), lamp_tall=(0.8, 0.95), lamp_wrap=(0.05, 0.08),
        taillights=("block", "rect", "block"), taillight_cells=("stacked", "columns", "band"), surrounds=("trim",),
        grilles=("wide", "slot", "wide"), grille_fills=("slats", "slats", "mesh"), grille_frames=("black", "black", "slim"),
        intakes=("slot", "none"), bumpers=("black", "black", "black", "strip_side"),
        handles=("flap",), handle_finishes=("trim",), sills=("trim",), rims=("silver", "dark"), exhausts=("round",),
        options={"rear_wiper": 0.6, "sunroof": 0.15, "pillar_black": 0.4, "mirror_black": 0.9, "door_crease": 0.5},
    ),
    # a rounded small one of the 1990s: a short soft nose, a roof that arcs into a sloping tail, oval lamps
    "bubble": _design(
        {"hatch_sloped": Roof("Rounded, five doors", 2, rear_run=(0.4, 0.5), deck=(0.05, 0.09),
                              window_lean=(0.1, 0.16), pillar=(0.1, 0.16)),
         "hatch_3door": Roof("Rounded, three doors", 1, rear_run=(0.44, 0.54), deck=(0.05, 0.09),
                             window_lean=(0.12, 0.18), broad=(0.0, 0.06), size=(0.0, 0.7))},
        design=Design(
            wheelbase=(2.42, 2.5), tall=(0.866, 0.88), cowl=(0.1, 0.19), belt=(0.63, 0.638),
            width=(1.61, 1.67), overhangs=(0.55, 0.575), front_share=(0.533, 0.55), clearance=(0.135, 0.155),
            wheel=(0.392, 0.41), tyre=(0.272, 0.295), bonnet=(0.77, 0.81), screen=(26.5, 29), tumblehome=(22, 24)),
        wheel_inset=(0.013, 0.018), cowl_rise=(0.025, 0.04), wedge=(0.03, 0.05), nose=(0.36, 0.44),
        nose_drop=(0.07, 0.09), tail=(0.2, 0.25), tail_lean=(0.15, 0.25), nose_lean=(0.25, 0.4),
        front_taper=(0.08, 0.11), rear_taper=(0.06, 0.09), nose_bow=(0.12, 0.16), tail_bow=(0.08, 0.11),
        screen_bow=(0.11, 0.14), roof_drop=(0.09, 0.12), roof_brow=(0.02, 0.03), roof_peak=(0.3, 0.4),
        roof_round=(0.28, 0.36), roof_crown=(0.06, 0.075), roof_edge=(0.06, 0.07), bonnet_crown=(0.05, 0.065),
        bonnet_dome=(0.3, 0.45), barrel=(0.015, 0.024), bumper_out=0.012, bumper_top=0.42,
        shoulders=("soft",),
        wheels=("hubcap", "hubcap", "steel", "spoke6", "spoke7"), rims=("silver",),
        headlights=("oval", "oval", "drop"), headlight_units=("fluted", "bowls"),
        corners=("clear", "stripe"), lamp_inner=(0.44, 0.54), lamp_tall=(0.95, 1.0),
        taillights=("lobe", "round", "lobe"), taillight_cells=("stacked", "columns"),
        grilles=("none", "oval", "slot"), grille_fills=("mesh", "slats"), grille_frames=("body", "black"),
        intakes=("wide", "slot"), bumpers=("painted", "painted", "strip"), handles=("flap", "pull"),
        handle_finishes=("body", "trim"), sills=("body",),
        options={"rear_wiper": 0.8, "sunroof": 0.2, "pillar_black": 0.25, "mirror_black": 0.4, "fog_lights": 0.3},
    ),
    # a tall one of the 2000s: a stub of a nose in one line with the windscreen, a high roof over a long wheelbase
    "monobox": _design(
        {"hatch_upright": Roof("Tall, with a small third side window", 2, rear_run=(0.22, 0.3), quarter=1.0,
                               pillar=(0.12, 0.18)),
         "hatch_sloped": Roof("Tall, with a broad rear pillar", 2, rear_run=(0.26, 0.34), pillar=(0.18, 0.25))},
        design=Design(
            wheelbase=(2.51, 2.6), tall=(0.89, 0.902), cowl=(0.08, 0.12), belt=(0.619, 0.63),
            width=(1.635, 1.685), overhangs=(0.535, 0.56), front_share=(0.531, 0.545), clearance=(0.135, 0.155),
            wheel=(0.386, 0.4), tyre=(0.29, 0.312), bonnet=(0.85, 0.89), screen=(26.9, 28.2), tumblehome=(19, 21)),
        cowl_rise=(0.05, 0.07), wedge=(0.04, 0.07), nose=(0.26, 0.34), nose_drop=(0.08, 0.1),
        tail=(0.1, 0.14), tail_lean=(0.06, 0.12), nose_lean=(0.3, 0.45), front_taper=(0.06, 0.09),
        rear_taper=(0.03, 0.05), nose_bow=(0.1, 0.14), tail_bow=(0.03, 0.05), screen_bow=(0.09, 0.12),
        roof_drop=(0.03, 0.045), roof_brow=(0.02, 0.03), roof_peak=(0.45, 0.55), roof_round=(0.2, 0.28),
        roof_crown=(0.045, 0.06), bonnet_crown=(0.035, 0.05), bonnet_dome=(0.35, 0.5), barrel=(0.012, 0.02),
        bumper_out=0.014, bumper_top=0.46,
        shoulders=("soft", "rear", "wedge"),
        wheels=("hubcap", "hubcap", "steel", "spoke5", "spoke7"), rims=("silver",),
        headlights=("swept", "drop", "swept"), headlight_units=("bowls", "fluted", "projector"),
        corners=("clear", "amber"), lamp_inner=(0.56, 0.66), lamp_tall=(1.0, 1.0), lamp_wrap=(0.16, 0.23),
        taillights=("vertical",), taillight_cells=("stacked", "band", "columns", "rounds"),
        grilles=("slot", "split", "wide"), grille_fills=("mesh", "slats", "blades"), grille_frames=("body", "slim", "black"),
        intakes=("wide", "trio", "wide"), bumpers=("painted", "painted", "strip"), handles=("pull",),
        handle_finishes=("body", "body", "trim"), sills=("body", "trim"),
        options={"rear_wiper": 0.95, "roof_rails": 0.25, "pillar_black": 0.6, "mirror_black": 0.25, "fog_lights": 0.4,
                 "door_crease": 0.6, "spoiler_roof": 0.3},
    ),
    # a low, wide, sporty one: a rising window line, a fast tail under a spoiler, large wheels
    "hothatch": _design(
        {"hatch_3door": Roof("Sporty, three doors", 1, rear_run=(0.44, 0.56), deck=(0.02, 0.06),
                             deck_rise=(0.0, 0.03), window_lean=(0.16, 0.24), broad=(0.05, 0.14)),
         "hatch_sloped": Roof("Sporty, five doors", 2, rear_run=(0.4, 0.5), deck=(0.02, 0.06),
                              deck_rise=(0.0, 0.03), window_lean=(0.14, 0.2), pillar=(0.12, 0.2))},
        design=Design(
            wheelbase=(2.53, 2.61), tall=(0.832, 0.841), cowl=(0.17, 0.28), belt=(0.632, 0.642),
            width=(1.695, 1.733), overhangs=(0.57, 0.595), front_share=(0.54, 0.562), clearance=(0.13, 0.145),
            wheel=(0.428, 0.439), tyre=(0.306, 0.315), bonnet=(0.8, 0.84), screen=(25.8, 27.3), tumblehome=(22, 25)),
        wheel_inset=(0.01, 0.016), wedge=(0.08, 0.12), nose=(0.2, 0.26), nose_drop=(0.05, 0.07),
        tail=(0.14, 0.19), tail_lean=(0.12, 0.2), nose_lean=(0.15, 0.3), nose_bow=(0.1, 0.14),
        tail_bow=(0.05, 0.08), screen_bow=(0.1, 0.13), shelf=((0.07, 0.085), (0.1, 0.125)), roof_drop=(0.065, 0.09),
        roof_brow=(0.012, 0.02), roof_peak=(0.3, 0.4), roof_round=(0.2, 0.28), bonnet_crown=(0.03, 0.04),
        bonnet_dome=(0.2, 0.3), wing_edge=1.8, barrel=(0.01, 0.018), bumper_out=0.01, bumper_top=0.4,
        rim_ratio=(0.7, 0.76),
        shoulders=("full", "rear", "wedge"),
        wheels=("spoke5", "split5", "spoke10", "spoke7", "lattice"), rims=("silver", "dark", "black"),
        headlights=("wing", "swept", "wing"), headlight_units=("projector", "projector", "bowls", "strip"),
        corners=("clear",), lamp_inner=(0.46, 0.54), lamp_tall=(0.95, 1.0), lamp_wrap=(0.2, 0.28),
        taillights=("fin", "wrap", "block"), taillight_cells=("rounds", "hoop", "columns"),
        grilles=("arch", "tall", "wide"), grille_fills=("mesh", "blades"), grille_frames=("black", "slim", "body"),
        intakes=("trio", "wide", "trio"), bumpers=("painted",), handles=("pull",), handle_finishes=("body",),
        sills=("body",), exhausts=("twin", "oval", "round"),
        options={"rear_wiper": 0.9, "spoiler_roof": 0.85, "sunroof": 0.2, "pillar_black": 0.8, "fog_lights": 0.6,
                 "door_crease": 0.6, "bonnet_ridge": 0.5},
    ),
}

KIND = replace(COMMON, rooflines={name: roof for row in DESIGNS.values() for name, roof in row.rooflines.items()},
               roofs=("hatch_upright", "hatch_sloped", "hatch_3door"), designs=DESIGNS)
