"""A three-box saloon: bonnet, cabin and boot, four doors."""
from dataclasses import replace

from core.streams import Streams

from .. import dress, shape
from ..body import Layout
from ..kind import ALLOY, Design, Kind, Roof, Variants
from ..structure import Draft

def _layout(kind: Kind, v: Variants, k: shape.Keys, seeded: Streams) -> Layout:
    return shape.body(
        kind, k, v, seeded, top=shape.top_line(kind, k, seeded), front=shape.nose(kind, k, seeded), rear=shape.tail(kind, k, seeded),
        windows=lambda start: shape.four_door_windows(kind.rooflines[v.roof], k, start, v.quarter_window, seeded),
        cabin_end=k.y_rg1 + 0.3, rear_bow=-0.7)


def recipe(kind: Kind, v: Variants, seeded: Streams) -> Draft:
    roof = kind.rooflines[v.roof]
    k = shape.bonnet(kind, shape.stance(kind, roof.size, v.options, seeded), seeded)
    k = shape.boot(k, roof, seeded)
    k, lay = shape.settled(k, lambda k: _layout(kind, v, k, seeded))
    car = Draft(kind, v, k, lay, seeded)
    dress.side_doors(car)
    dress.axles(car)
    dress.front(car)
    dress.rear(car, dress.boot(car))
    dress.exhaust(car)
    dress.sides(car)
    dress.options(car)
    return car


# the least and the most found of each on real ones (REFERENCES.md); measured.py reads them off a car
MEASURED = {
    "length": (4.145, 5.47), "width": (1.639, 1.986), "height": (1.314, 1.534), "wheelbase": (2.37, 3.04),
    "height / width": (0.727, 0.905), "wheelbase / length": (0.535, 0.619),
    "front overhang / wheelbase": (0.279, 0.432), "rear overhang / wheelbase": (0.343, 0.487),
    "front share of the overhangs": (0.413, 0.527), "track / width": (0.788, 0.884),
    "wheel / height": (0.384, 0.515), "tyre width / wheel": (0.266, 0.376), "clearance": (0.12, 0.165),
    "beltline": (0.855, 0.99), "windscreen foot / height": (0.645, 0.698),
    "windscreen foot behind the front axle": (0.02, 0.6),
    "windscreen angle": (22.5, 36.5), "side glass lean": (20.8, 29.0),
}

# what the designs have in common, and what one does not say
COMMON = Kind(
    label="Sedan", description="Three-box saloon of six designs, from a square one of the 1980s to a fastback",
    design=Design(
        wheelbase=(2.6, 2.8), tall=(0.78, 0.825), cowl=(0.15, 0.5), belt=(0.643, 0.652),
        width=(1.73, 1.86), overhangs=(0.68, 0.77), front_share=(0.43, 0.485), clearance=(0.135, 0.165),
        wheel=(0.435, 0.47), tyre=(0.315, 0.36), bonnet=(0.82, 0.87),
        screen=(24.5, 32), tumblehome=(21, 27)),
    cowl_rise=(0.02, 0.035), wedge=(0.03, 0.07), nose=(0.18, 0.26), nose_drop=(0.04, 0.07),
    tail=(0.12, 0.18), tail_drop=(0.015, 0.04), nose_lean=(0.1, 0.25), wheel_gap=(0.03, 0.045),
    rim_ratio=(0.64, 0.73),
    roofs=("notchback",),
    wheels=(*ALLOY, *ALLOY, "steel", "hubcap", "hubcap"),
    headlights=("rect", "swept", "wing", "drop", "oval", "slim"),
    taillights=("rect", "wrap", "wrap", "split", "split", "fin", "block", "bar", "round"),
    grilles=("slot", "wide", "split", "arch", "arch", "oval", "tall"),
    intakes=("slot", "wide", "trio"),
    bumpers=("painted", "painted", "painted", "strip", "strip_side"),
    triangle_suggestion=45000, triangle_ceiling=225000,
    options={"spoiler_lip": 0.2, "spoiler_wing": 0.06, "sunroof": 0.25,
             "pillar_black": 0.6, "mirror_black": 0.15, "fog_lights": 0.4,
             "window_chrome": 0.35, "door_crease": 0.5, "bonnet_ridge": 0.3},
    bonnet_lift=(0.01, 0.02), front_taper=(0.05, 0.08), rear_taper=(0.04, 0.07),
    nose_bow=(0.08, 0.13), tail_bow=(0.05, 0.08), screen_bow=(0.09, 0.13),
    shelf=((0.06, 0.075), (0.085, 0.115)), roof_drop=(0.045, 0.075),
    bumper_top=0.46, chin=(0.015, 0.04),
    headlight_units=("bowls", "projector", "quad", "fluted", "strip"),
    exhausts=("round", "round", "oval", "twin"),
    rooflines={}, recipe=recipe, measured=MEASURED,
)


def _design(rooflines: dict[str, Roof], measured: dict[str, tuple[float, float]], **own) -> Kind:
    """One design: what it has of its own over COMMON, held to the span of its own class where that has
    at least four cars."""
    return replace(COMMON, rooflines=rooflines, roofs=tuple(rooflines), measured=MEASURED | measured, **own)


DESIGNS = {
    # A: an upright three-box of the late 1980s: flat panels, tight corners, bumpers of their own
    "eighties": _design(
        {"notchback": Roof("Upright notchback", 2, rear_run=(0.36, 0.46), deck=(0.6, 0.76),
                           deck_rise=(0.035, 0.06), window_lean=(0.05, 0.1), pillar=(0.18, 0.25)),
         "six_light": Roof("Upright, with a long cabin and three side windows", 2, rear_run=(0.3, 0.4),
                           deck=(0.42, 0.54), deck_rise=(0.035, 0.06), quarter=1.0, window_lean=(0.05, 0.12))},
        {"length": (4.325, 4.785), "width": (1.645, 1.76), "height": (1.375, 1.43), "wheelbase": (2.475, 2.8),
         "height / width": (0.812, 0.845), "wheelbase / length": (0.564, 0.599),
         "front overhang / wheelbase": (0.288, 0.374), "rear overhang / wheelbase": (0.382, 0.441),
         "front share of the overhangs": (0.424, 0.49), "track / width": (0.832, 0.863),
         "wheel / height": (0.43, 0.452), "tyre width / wheel": (0.291, 0.307),
         "windscreen foot behind the front axle": (0.22, 0.5)},
        design=Design(
            wheelbase=(2.56, 2.74), tall=(0.814, 0.826), cowl=(0.26, 0.47), belt=(0.643, 0.652),
            width=(1.665, 1.735), overhangs=(0.715, 0.745), front_share=(0.43, 0.455), clearance=(0.135, 0.165),
            wheel=(0.436, 0.442), tyre=(0.298, 0.305), bonnet=(0.88, 0.92), screen=(31, 35.5), tumblehome=(21, 23)),
        cowl_rise=(0.015, 0.025), wedge=(0.0, 0.025), belt_kick=(0.0, 0.03), nose=(0.08, 0.11), nose_drop=(0.015, 0.025),
        tail=(0.07, 0.1), tail_drop=(0.008, 0.015), nose_lean=(0.02, 0.08), front_taper=(0.015, 0.03),
        rear_taper=(0.01, 0.02), nose_bow=(0.02, 0.04), tail_bow=(0.01, 0.02), screen_bow=(0.035, 0.05),
        shelf=((0.045, 0.055), (0.05, 0.06)), roof_drop=(0.02, 0.03), roof_brow=(0.004, 0.01),
        roof_round=(0.06, 0.09), roof_crown=(0.02, 0.03), roof_edge=(0.028, 0.036), bonnet_crown=(0.01, 0.016),
        bonnet_dome=(0.1, 0.2), wing_edge=3.0, boot_rise=(0.0, 0.006), shoulder_drop=(0.08, 0.1),
        arch_form=2.5, bumper_out=0.05, bumper_top=0.42,
        shoulders=("full", "full", "soft"),
        wheels=("steel", "hubcap", "hubcap", "lattice", "spoke10"),
        headlights=("rect", "rect", "round_pair"), headlight_units=("fluted", "fluted", "quad", "bowls"),
        corners=("amber", "stripe", "stripe"), lamp_inner=(0.5, 0.6), lamp_tall=(0.75, 0.9), lamp_wrap=(0.06, 0.1),
        taillights=("rect", "split", "block"), taillight_cells=("stacked", "columns", "band"),
        surrounds=("trim",), grilles=("slot", "wide", "wide"), grille_fills=("slats", "slats", "bars", "mesh"),
        intakes=("slot", "none"), bumpers=("black", "black", "chrome", "strip_side"),
        handles=("flap",), handle_finishes=("trim", "chrome"), sills=("trim",), rims=("silver", "silver", "dark"), exhausts=("round",),
        options={"sunroof": 0.3, "pillar_black": 0.5, "mirror_black": 0.7, "window_chrome": 0.4,
                 "door_crease": 0.6, "fog_lights": 0.2},
    ),
    # B: a rounded saloon of the mid 1990s: soft edges everywhere, no hard crease
    "nineties": _design(
        {"notchback": Roof("Rounded notchback", 2, rear_run=(0.62, 0.76), deck=(0.24, 0.36),
                           deck_rise=(0.07, 0.1), window_lean=(0.14, 0.2)),
         "six_light": Roof("Rounded, with three side windows", 2, rear_run=(0.7, 0.8), deck=(0.18, 0.28),
                           deck_rise=(0.07, 0.1), quarter=1.0, window_lean=(0.14, 0.2)),
         "fastback": Roof("Rounded, with a longer rear screen", 2, rear_run=(0.92, 1.04), deck=(0.1, 0.18),
                          deck_rise=(0.05, 0.08), quarter=0.5, window_lean=(0.18, 0.24))},
        {"length": (4.481, 5.016), "width": (1.704, 1.854), "height": (1.38, 1.428), "wheelbase": (2.62, 2.756),
         "height / width": (0.755, 0.835), "wheelbase / length": (0.549, 0.603),
         "front overhang / wheelbase": (0.346, 0.384), "rear overhang / wheelbase": (0.39, 0.438),
         "front share of the overhangs": (0.458, 0.47), "track / width": (0.841, 0.866),
         "wheel / height": (0.417, 0.463), "tyre width / wheel": (0.301, 0.317),
         "windscreen foot behind the front axle": (0.17, 0.31)},
        design=Design(
            wheelbase=(2.64, 2.74), tall=(0.791, 0.802), cowl=(0.19, 0.29), belt=(0.643, 0.65),
            width=(1.72, 1.785), overhangs=(0.765, 0.81), front_share=(0.459, 0.464), clearance=(0.135, 0.165),
            wheel=(0.435, 0.452), tyre=(0.302, 0.307), bonnet=(0.82, 0.86), screen=(26, 30), tumblehome=(24, 28)),
        cowl_rise=(0.02, 0.035), wedge=(0.02, 0.04), belt_kick=(0.0, 0.015), nose=(0.34, 0.42), nose_drop=(0.06, 0.08),
        tail=(0.26, 0.34), tail_drop=(0.05, 0.08), nose_lean=(0.2, 0.3), front_taper=(0.07, 0.1),
        rear_taper=(0.06, 0.09), nose_bow=(0.1, 0.14), tail_bow=(0.08, 0.11), screen_bow=(0.11, 0.14),
        shelf=((0.06, 0.075), (0.085, 0.11)), roof_drop=(0.055, 0.075), roof_brow=(0.02, 0.03),
        roof_round=(0.26, 0.34), roof_crown=(0.06, 0.075), roof_edge=(0.06, 0.07), bonnet_crown=(0.045, 0.06),
        bonnet_dome=(0.25, 0.35), boot_rise=(-0.03, -0.015), barrel=(0.01, 0.018),
        bumper_out=0.012, bumper_top=0.4, rims=("silver",),
        shoulders=("soft",),
        wheels=("hubcap", "hubcap", "steel", "spoke7", "spoke6", "spoke5"),
        headlights=("oval", "oval", "drop"), headlight_units=("fluted", "bowls", "bowls"),
        corners=("clear", "amber", "stripe"), lamp_inner=(0.4, 0.48), lamp_tall=(0.8, 1.0),
        taillights=("lobe", "lobe", "round"), taillight_cells=("stacked", "columns", "rounds"),
        grilles=("oval", "oval", "slot", "none"), grille_fills=("slats", "bars", "mesh"),
        grille_frames=("body", "slim", "black"), intakes=("slot", "wide"), bumpers=("painted", "painted", "strip"),
        handle_finishes=("body", "trim"),
        options={"sunroof": 0.25, "pillar_black": 0.4, "mirror_black": 0.2, "fog_lights": 0.5, "spoiler_lip": 0.15},
    ),
    # C: a low wedge of the 2000s: a rising window line, a short high tail, a bonnet that falls to the nose
    "sporty": _design(
        {"notchback": Roof("Wedge with a high tail", 2, rear_run=(0.62, 0.76), deck=(0.24, 0.34),
                           deck_rise=(0.12, 0.16), quarter=0.3, window_lean=(0.16, 0.22)),
         "fastback": Roof("Wedge with a longer rear screen", 2, rear_run=(0.9, 1.02), deck=(0.1, 0.18),
                          deck_rise=(0.13, 0.17), quarter=0.8, window_lean=(0.18, 0.25))},
        {"length": (4.52, 4.828), "width": (1.75, 1.835), "height": (1.42, 1.441), "wheelbase": (2.675, 2.88),
         "height / width": (0.777, 0.82), "wheelbase / length": (0.57, 0.611),
         "front overhang / wheelbase": (0.279, 0.37), "rear overhang / wheelbase": (0.344, 0.41),
         "front share of the overhangs": (0.435, 0.51), "track / width": (0.826, 0.871),
         "wheel / height": (0.442, 0.454), "tyre width / wheel": (0.307, 0.365),
         "windscreen foot behind the front axle": (0.02, 0.48)},
        design=Design(
            wheelbase=(2.71, 2.77), tall=(0.7965, 0.798), cowl=(0.06, 0.42), belt=(0.648, 0.655),
            width=(1.755, 1.81), overhangs=(0.69, 0.74), front_share=(0.455, 0.49), clearance=(0.13, 0.155),
            wheel=(0.4455, 0.452), tyre=(0.312, 0.338), bonnet=(0.77, 0.81), screen=(23.5, 27.5), tumblehome=(24, 28)),
        cowl_rise=(0.02, 0.035), wedge=(0.08, 0.12), belt_kick=(0.0, 0.03), nose=(0.2, 0.26), nose_drop=(0.05, 0.07),
        tail=(0.12, 0.16), tail_drop=(0.01, 0.02), nose_lean=(0.15, 0.3), front_taper=(0.06, 0.09),
        rear_taper=(0.04, 0.06), nose_bow=(0.1, 0.14), tail_bow=(0.05, 0.08), screen_bow=(0.1, 0.13),
        shelf=((0.075, 0.09), (0.11, 0.14)), roof_drop=(0.05, 0.075), roof_brow=(0.012, 0.02),
        roof_peak=(0.35, 0.45), bonnet_crown=(0.025, 0.035), bonnet_dome=(0.15, 0.25), wing_edge=1.8,
        boot_rise=(0.02, 0.035), barrel=(0.01, 0.02), bumper_out=0.01, bumper_top=0.38,
        rim_ratio=(0.7, 0.76),
        shoulders=("full", "rear", "wedge"),
        wheels=("spoke5", "split5", "spoke10", "spoke7", "lattice"),
        headlights=("swept", "wing", "wing"), headlight_units=("projector", "projector", "bowls", "strip"),
        corners=("clear", "clear", "stripe"), lamp_inner=(0.44, 0.52), lamp_tall=(0.95, 1.0), lamp_wrap=(0.2, 0.28),
        taillights=("fin", "wrap", "wrap"), taillight_cells=("rounds", "hoop", "band", "columns"),
        grilles=("arch", "split", "wide"), grille_fills=("mesh", "blades"), grille_frames=("slim", "black", "body"),
        intakes=("wide", "trio", "trio"), bumpers=("painted",), handles=("pull",), handle_finishes=("body",),
        sills=("body",), exhausts=("round", "twin", "oval"),
        options={"spoiler_lip": 0.45, "spoiler_wing": 0.08, "sunroof": 0.25, "pillar_black": 0.8,
                 "fog_lights": 0.6, "door_crease": 0.6, "bonnet_ridge": 0.4},
    ),
    # D: a long formal saloon: a long bonnet and boot, an upright rear pillar
    "executive": _design(
        {"notchback": Roof("Formal, with a broad rear pillar", 2, rear_run=(0.34, 0.44), deck=(0.78, 0.92),
                           deck_rise=(0.03, 0.06), window_lean=(0.03, 0.07), pillar=(0.2, 0.25)),
         "six_light": Roof("Formal, with a long cabin and three side windows", 2, rear_run=(0.46, 0.56),
                           deck=(0.6, 0.72), deck_rise=(0.03, 0.06), quarter=1.0, window_lean=(0.08, 0.14))},
        {"length": (4.984, 5.47), "width": (1.798, 1.986), "height": (1.314, 1.492), "wheelbase": (2.815, 3.04),
         "height / width": (0.727, 0.791), "wheelbase / length": (0.541, 0.595),
         "front overhang / wheelbase": (0.283, 0.371), "rear overhang / wheelbase": (0.399, 0.478),
         "front share of the overhangs": (0.413, 0.437), "track / width": (0.811, 0.86),
         "wheel / height": (0.454, 0.515), "tyre width / wheel": (0.313, 0.341),
         "windscreen foot behind the front axle": (0.41, 0.6)},
        design=Design(
            wheelbase=(2.85, 2.98), tall=(0.75, 0.764), cowl=(0.44, 0.57), belt=(0.643, 0.652),
            width=(1.83, 1.93), overhangs=(0.77, 0.81), front_share=(0.418, 0.433), clearance=(0.135, 0.16),
            wheel=(0.465, 0.4675), tyre=(0.316, 0.338), bonnet=(0.87, 0.91), screen=(29, 33.5), tumblehome=(22, 25)),
        cowl_rise=(0.015, 0.025), wedge=(0.01, 0.03), nose=(0.14, 0.18), nose_drop=(0.03, 0.045),
        tail=(0.12, 0.16), tail_drop=(0.015, 0.03), nose_lean=(0.05, 0.12), front_taper=(0.03, 0.05),
        rear_taper=(0.04, 0.06), nose_bow=(0.04, 0.07), tail_bow=(0.03, 0.05), screen_bow=(0.06, 0.08),
        shelf=((0.06, 0.07), (0.075, 0.095)), roof_drop=(0.02, 0.035), roof_brow=(0.012, 0.02),
        roof_round=(0.14, 0.18), roof_crown=(0.035, 0.045), roof_edge=(0.04, 0.05), bonnet_crown=(0.02, 0.03),
        bonnet_dome=(0.2, 0.3), wing_edge=1.8, boot_rise=(-0.015, 0.0), barrel=(0.01, 0.015),
        bumper_out=0.028,
        shoulders=("full", "full", "front"),
        wheels=("spoke10", "lattice", "spoke7", "hubcap"),
        headlights=("rect", "rect", "round_pair", "drop"), headlight_units=("quad", "bowls", "projector", "fluted"),
        corners=("amber", "clear", "stripe"), lamp_inner=(0.48, 0.56), lamp_tall=(0.85, 1.0),
        taillights=("rect", "block", "bar", "split"), taillight_cells=("stacked", "band", "columns"),
        surrounds=("chrome", "chrome", "trim"), grilles=("tall", "arch", "arch"), grille_fills=("bars", "bars", "slats", "mesh"),
        grille_frames=("chrome",), intakes=("slot", "slot", "none"), bumpers=("strip_side", "strip", "painted", "chrome"),
        handles=("pull",), handle_finishes=("chrome", "body"), sills=("body", "trim"), rims=("silver",), exhausts=("twin", "oval"),
        options={"sunroof": 0.35, "pillar_black": 0.6, "window_chrome": 0.8, "fog_lights": 0.3, "door_crease": 0.4},
    ),
    # E: a short compact with a tall cabin and a small boot
    "compact": _design(
        {"notchback": Roof("Short notchback", 2, rear_run=(0.34, 0.44), deck=(0.3, 0.4),
                           deck_rise=(0.05, 0.08), quarter=0.2, window_lean=(0.05, 0.1)),
         "fastback": Roof("Short, with a sloping rear screen", 2, rear_run=(0.64, 0.76), deck=(0.12, 0.2),
                          deck_rise=(0.07, 0.1), quarter=0.8, window_lean=(0.14, 0.2))},
        {"length": (4.145, 4.47), "width": (1.639, 1.735), "height": (1.437, 1.534), "wheelbase": (2.37, 2.63),
         "height / width": (0.876, 0.905), "wheelbase / length": (0.568, 0.619),
         "track / width": (0.836, 0.876), "wheel / height": (0.384, 0.406), "tyre width / wheel": (0.266, 0.3)},
        design=Design(
            wheelbase=(2.46, 2.57), tall=(0.88, 0.89), cowl=(0.06, 0.2), belt=(0.632, 0.643),
            width=(1.645, 1.725), overhangs=(0.715, 0.735), front_share=(0.455, 0.475), clearance=(0.145, 0.165),
            wheel=(0.392, 0.403), tyre=(0.276, 0.297), bonnet=(0.84, 0.88), screen=(28, 33), tumblehome=(21, 23.5)),
        cowl_rise=(0.02, 0.035), wedge=(0.02, 0.05), belt_kick=(0.0, 0.03), nose=(0.22, 0.3), nose_drop=(0.06, 0.09),
        tail=(0.12, 0.17), tail_drop=(0.02, 0.04), nose_lean=(0.12, 0.22), front_taper=(0.05, 0.08),
        rear_taper=(0.03, 0.05), nose_bow=(0.07, 0.1), tail_bow=(0.03, 0.05), screen_bow=(0.08, 0.1),
        shelf=((0.05, 0.06), (0.06, 0.075)), roof_drop=(0.03, 0.05), roof_brow=(0.02, 0.03),
        roof_round=(0.18, 0.24), roof_crown=(0.045, 0.06), bonnet_crown=(0.03, 0.045), bonnet_dome=(0.25, 0.4),
        boot_rise=(0.0, 0.015), barrel=(0.015, 0.025), bumper_out=0.018, bumper_top=0.42, rims=("silver", "silver", "dark"),
        shoulders=("soft", "full", "rear"),
        wheels=("steel", "hubcap", "hubcap", "spoke6", "spoke5"),
        headlights=("drop", "swept", "swept"), headlight_units=("fluted", "bowls"),
        corners=("clear", "amber"), lamp_inner=(0.56, 0.66), lamp_tall=(1.0, 1.0), lamp_wrap=(0.12, 0.2),
        taillights=("vertical", "block", "vertical"), taillight_cells=("stacked", "band", "columns"),
        grilles=("slot", "split", "none", "wide"), grille_fills=("mesh", "slats"), grille_frames=("body", "black", "slim"),
        intakes=("wide", "slot"), bumpers=("painted", "painted", "strip", "black"),
        handle_finishes=("body", "trim"),
        options={"pillar_black": 0.5, "mirror_black": 0.4, "fog_lights": 0.3, "door_crease": 0.5},
    ),
    # F: a fastback-like saloon: the roof runs into the tail in one arc, over a stub of a boot
    "streamline": _design(
        {"fastback": Roof("Fastback saloon", 2, rear_run=(1.02, 1.16), deck=(0.08, 0.16),
                          deck_rise=(0.07, 0.1), quarter=0.7, window_lean=(0.18, 0.26), pillar=(0.12, 0.18))},
        {"length": (4.529, 4.969), "width": (1.775, 1.911), "height": (1.403, 1.47), "wheelbase": (2.7, 2.914),
         "height / width": (0.743, 0.808), "wheelbase / length": (0.565, 0.596),
         "front overhang / wheelbase": (0.313, 0.369), "rear overhang / wheelbase": (0.359, 0.408),
         "front share of the overhangs": (0.434, 0.476), "track / width": (0.831, 0.884),
         "wheel / height": (0.442, 0.484), "tyre width / wheel": (0.305, 0.376),
         "windscreen foot behind the front axle": (0.17, 0.47)},
        design=Design(
            wheelbase=(2.74, 2.85), tall=(0.768, 0.779), cowl=(0.2, 0.42), belt=(0.65, 0.658),
            width=(1.8, 1.89), overhangs=(0.72, 0.74), front_share=(0.455, 0.47), clearance=(0.13, 0.15),
            wheel=(0.455, 0.466), tyre=(0.307, 0.328), bonnet=(0.8, 0.84), screen=(23.5, 26.5), tumblehome=(26, 28.5)),
        cowl_rise=(0.02, 0.035), wedge=(0.03, 0.06), belt_kick=(0.0, 0.025), nose=(0.22, 0.3), nose_drop=(0.05, 0.08),
        tail=(0.16, 0.22), tail_drop=(0.02, 0.035), nose_lean=(0.12, 0.25), front_taper=(0.06, 0.09),
        rear_taper=(0.05, 0.08), nose_bow=(0.1, 0.14), tail_bow=(0.07, 0.1), screen_bow=(0.11, 0.14),
        shelf=((0.075, 0.09), (0.12, 0.15)), roof_drop=(0.1, 0.13), roof_brow=(0.01, 0.018),
        roof_peak=(0.2, 0.3), roof_round=(0.3, 0.4), roof_crown=(0.045, 0.06), bonnet_crown=(0.03, 0.045),
        bonnet_dome=(0.2, 0.3), wing_edge=1.4, boot_rise=(0.015, 0.03), barrel=(0.01, 0.016),
        bumper_out=0.01, bumper_top=0.38, rim_ratio=(0.7, 0.76),
        shoulders=("full", "rear", "front"),
        wheels=("split5", "spoke10", "spoke7", "lattice"),
        headlights=("slim", "swept", "wing"), headlight_units=("strip", "strip", "projector"),
        corners=("clear",), lamp_inner=(0.4, 0.48), lamp_tall=(0.8, 0.95), lamp_wrap=(0.22, 0.3),
        taillights=("blade", "blade", "bar"), taillight_cells=("band", "columns", "stacked"),
        grilles=("arch", "tall", "slot"), grille_fills=("blades", "mesh", "slats"), grille_frames=("chrome", "slim"),
        intakes=("wide", "trio"), bumpers=("painted",), handles=("pull",), handle_finishes=("body", "chrome"),
        sills=("body",), exhausts=("twin", "oval"),
        options={"spoiler_lip": 0.3, "sunroof": 0.4, "pillar_black": 0.9, "window_chrome": 0.6, "fog_lights": 0.4,
                 "door_crease": 0.7, "bonnet_ridge": 0.3},
    ),
}

KIND = replace(COMMON, rooflines={name: roof for row in DESIGNS.values() for name, roof in row.rooflines.items()},
               roofs=("notchback", "six_light", "fastback"), designs=DESIGNS)
