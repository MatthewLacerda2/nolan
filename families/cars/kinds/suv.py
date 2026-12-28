"""A tall two-box car with a high clearance and big wheels, five doors or three. The hatchback's recipe makes it."""
from dataclasses import replace

from ..kind import ALLOY, Design, Kind, Roof
from .hatchback import recipe

# the least and the most found of each on real ones (REFERENCES.md); measured.py reads them off a car
MEASURED = {
    "length": (4.23, 4.81), "width": (1.735, 1.958), "height": (1.59, 1.839), "wheelbase": (2.49, 2.89),
    "height / width": (0.902, 1.0), "wheelbase / length": (0.567, 0.61),
    "front overhang / wheelbase": (0.271, 0.361), "rear overhang / wheelbase": (0.341, 0.422),
    "front share of the overhangs": (0.423, 0.48), "track / width": (0.812, 0.877),
    "wheel / height": (0.399, 0.432), "tyre width / wheel": (0.304, 0.327),
    "beltline": (0.966, 1.135), "windscreen foot behind the front axle": (0.09, 0.55),
    "windscreen angle": (28.1, 61.3),
}

# what the designs have in common, and what one does not say
COMMON = Kind(
    label="SUV", description="Tall two-box car of four designs, from a square off-roader to a modern crossover",
    design=Design(
        wheelbase=(2.56, 2.78), tall=(0.91, 0.96), cowl=(0.14, 0.5), belt=(0.61, 0.629),
        width=(1.76, 1.88), overhangs=(0.662, 0.735), front_share=(0.43, 0.475), clearance=(0.18, 0.205),
        wheel=(0.405, 0.426), tyre=(0.31, 0.32), bonnet=(0.95, 0.99),
        screen=(30, 40), tumblehome=(12, 16)),
    cowl_rise=(0.02, 0.04), wedge=(0.0, 0.06), nose=(0.14, 0.22), nose_drop=(0.04, 0.07),
    tail=(0.12, 0.18), tail_drop=(0.04, 0.07), nose_lean=(0.05, 0.15), wheel_gap=(0.045, 0.065),
    rim_ratio=(0.6, 0.68),
    roofs=("suv_boxy",),
    wheels=(*ALLOY, "steel"),
    headlights=("rect", "swept", "oval"),
    taillights=("vertical", "wrap", "rect"),
    grilles=("wide", "arch", "slot"),
    intakes=("slot", "wide", "trio"),
    bumpers=("black", "painted", "strip"),
    triangle_suggestion=46000, triangle_ceiling=230000, coarser_suggestions=(19500, 10600),
    bonnet_lift=(0.015, 0.028), front_taper=(0.04, 0.07), rear_taper=(0.02, 0.04),
    nose_bow=(0.06, 0.1), tail_bow=(0.03, 0.05), screen_bow=(0.07, 0.1),
    bumper_top=0.46, chin=(0.03, 0.06),
    rooflines={}, recipe=recipe, measured=MEASURED,
)


def _design(rooflines: dict[str, Roof], measured: dict[str, tuple[float, float]] | None = None, **own) -> Kind:
    """One design: what it has of its own over COMMON, held to the span of its own class where that has
    at least four cars."""
    return replace(COMMON, rooflines=rooflines, measured=MEASURED | (measured or {}),
                   **{"roofs": tuple(rooflines)} | own)


DESIGNS = {
    # a square off-roader: an upright screen, flat glass, a flat bonnet, flares of their own and a spare wheel on the tail
    "offroader": _design(
        {"suv_boxy": Roof("Off-roader, five doors", 2, rear_run=(0.05, 0.09), quarter=0.5, pillar=(0.14, 0.24)),
         "suv_3door": Roof("Off-roader, three doors", 1, rear_run=(0.05, 0.09), size=(0.0, 0.4), broad=(0.02, 0.1))},
        design=Design(
            wheelbase=(2.5, 2.64), tall=(0.958, 0.982), cowl=(0.42, 0.53), belt=(0.622, 0.636),
            width=(1.74, 1.81), overhangs=(0.7, 0.72), front_share=(0.43, 0.447), clearance=(0.19, 0.21),
            wheel=(0.418, 0.43), tyre=(0.312, 0.325), bonnet=(0.95, 0.98), screen=(47, 55), tumblehome=(8, 11)),
        wheel_inset=(0.001, 0.008), cowl_rise=(0.015, 0.025), wedge=(-0.005, 0.01), nose=(0.05, 0.08), nose_drop=(0.012, 0.022), tail=(0.05, 0.08),
        tail_drop=(0.01, 0.02), tail_lean=(0.0, 0.03), nose_lean=(0.0, 0.03), front_taper=(0.01, 0.025),
        rear_taper=(0.005, 0.015), nose_bow=(0.01, 0.025), tail_bow=(0.005, 0.015), screen_bow=(0.01, 0.02),
        shelf=((0.04, 0.05), (0.045, 0.055)), roof_drop=(0.006, 0.014), roof_brow=(0.003, 0.008), roof_round=(0.04, 0.06),
        roof_crown=(0.015, 0.025), roof_edge=(0.028, 0.034), bonnet_crown=(0.008, 0.014), bonnet_dome=(0.4, 0.6),
        wing_edge=3.6, shoulder_drop=(0.08, 0.1), arch_form=3.0, wheel_gap=(0.055, 0.07), bumper_out=0.05,
        shoulders=("full", "full", "soft"),
        wheels=("steel", "steel", "spoke5", "spoke6"), rims=("silver", "dark", "black"),
        headlights=("round", "round", "rect", "round_pair"), headlight_units=("bowls", "fluted"),
        corners=("amber", "stripe"), lamp_inner=(0.6, 0.68), lamp_tall=(0.8, 0.95), lamp_wrap=(0.03, 0.05),
        taillights=("vertical", "block", "vertical"), taillight_cells=("stacked", "columns", "band"), surrounds=("trim",),
        grilles=("wide", "slot", "wide"), grille_fills=("bars", "bars", "slats", "mesh"), grille_frames=("black", "body", "slim"),
        intakes=("none", "slot"), bumpers=("black", "black", "chrome"), handles=("flap",), handle_finishes=("trim",),
        sills=("trim",), exhausts=("round",),
        options={"spare_wheel": 0.75, "arch_flares": 0.8, "roof_rack": 0.25, "running_boards": 0.35, "bull_bar": 0.2,
                 "mirror_black": 1.0, "fog_lights": 0.3, "door_crease": 0.3},
    ),
    # a long, upright family one: three side windows, a tall grille, rails along the roof
    "wagon": _design(
        {"suv_wagon": Roof("Long, with three side windows", 2, rear_run=(0.12, 0.18), quarter=1.0),
         "suv_boxy": Roof("Long, with a forward-leaning third window", 2, rear_run=(0.2, 0.28), quarter=1.0,
                          window_lean=(0.1, 0.16))},
        {"length": (4.666, 4.81), "width": (1.83, 1.958), "height": (1.717, 1.839), "wheelbase": (2.781, 2.89),
         "height / width": (0.917, 1.0), "wheelbase / length": (0.585, 0.605), "front overhang / wheelbase": (0.283, 0.325),
         "rear overhang / wheelbase": (0.354, 0.392), "front share of the overhangs": (0.423, 0.472),
         "track / width": (0.812, 0.85), "wheel / height": (0.399, 0.432), "tyre width / wheel": (0.318, 0.327),
         "windscreen foot behind the front axle": (0.37, 0.41)},
        design=Design(
            wheelbase=(2.796, 2.864), tall=(0.925, 0.95), cowl=(0.375, 0.405), belt=(0.61, 0.62),
            width=(1.85, 1.92), overhangs=(0.67, 0.685), front_share=(0.43, 0.46), clearance=(0.185, 0.205),
            wheel=(0.405, 0.425), tyre=(0.32, 0.325), bonnet=(0.96, 0.99), screen=(33, 38), tumblehome=(13, 16)),
        wheel_inset=(0.017, 0.026), wedge=(0.0, 0.03), nose=(0.13, 0.18), nose_drop=(0.035, 0.05), tail=(0.1, 0.14),
        tail_lean=(0.04, 0.1), nose_lean=(0.02, 0.1), roof_drop=(0.015, 0.03), roof_brow=(0.012, 0.02),
        roof_round=(0.13, 0.18), roof_edge=(0.04, 0.05), bonnet_dome=(0.35, 0.5), wing_edge=2.0, barrel=(0.008, 0.014),
        arch_form=2.3, bumper_out=0.028,
        shoulders=("full", "front", "full"),
        wheels=("spoke5", "spoke6", "spoke7", "spoke10", "split5"), rims=("silver", "silver", "dark"),
        headlights=("rect", "swept", "drop"), headlight_units=("quad", "bowls", "projector"),
        corners=("amber", "clear", "stripe"), lamp_inner=(0.54, 0.62), lamp_tall=(0.75, 0.9), lamp_wrap=(0.08, 0.14),
        taillights=("vertical", "block", "rect"), taillight_cells=("stacked", "band", "columns", "rounds"),
        surrounds=("trim", "chrome"), grilles=("tall", "wide", "arch"), grille_fills=("bars", "mesh", "slats", "blades"),
        grille_frames=("chrome", "chrome", "slim"), intakes=("wide", "slot", "trio"),
        bumpers=("painted", "strip", "strip_side", "black"), handles=("pull",), handle_finishes=("chrome", "body"),
        sills=("trim", "body"), exhausts=("round", "twin", "oval"),
        options={"roof_rails": 0.85, "running_boards": 0.6, "pillar_black": 0.6, "fog_lights": 0.6, "sunroof": 0.3,
                 "window_chrome": 0.45, "door_crease": 0.5, "rear_wiper": 0.95, "spoiler_roof": 0.25, "bonnet_ridge": 0.3},
    ),
    # a small rounded one: a short soft nose, a rounded roof and tail, oval lamps
    "softroader": _design(
        {"suv_crossover": Roof("Small and rounded, five doors", 2, rear_run=(0.22, 0.29), quarter=0.85,
                               window_lean=(0.05, 0.08), pillar=(0.1, 0.13)),
         "suv_3door": Roof("Small and rounded, three doors", 1, rear_run=(0.24, 0.32), size=(0.0, 0.3),
                           window_lean=(0.08, 0.14), broad=(0.0, 0.06))},
        {"length": (4.23, 4.52), "width": (1.735, 1.78), "height": (1.59, 1.702), "wheelbase": (2.49, 2.62),
         "height / width": (0.916, 0.961), "wheelbase / length": (0.567, 0.597), "front overhang / wheelbase": (0.309, 0.361),
         "rear overhang / wheelbase": (0.341, 0.412), "front share of the overhangs": (0.466, 0.48),
         "track / width": (0.835, 0.877), "wheel / height": (0.399, 0.421), "tyre width / wheel": (0.304, 0.324),
         "windscreen foot behind the front axle": (0.25, 0.32)},
        design=Design(
            wheelbase=(2.5, 2.61), tall=(0.932, 0.952), cowl=(0.26, 0.31), belt=(0.612, 0.622),
            width=(1.735, 1.78), overhangs=(0.7, 0.725), front_share=(0.4728, 0.4748), clearance=(0.18, 0.2),
            wheel=(0.408, 0.419), tyre=(0.308, 0.316), bonnet=(0.86, 0.9), screen=(31.4, 33), tumblehome=(16, 19)),
        wheel_inset=(0.0, 0.004), wedge=(0.02, 0.04), nose=(0.32, 0.4), nose_drop=(0.08, 0.1), tail=(0.13, 0.17), tail_lean=(0.1, 0.16),
        nose_lean=(0.2, 0.35), front_taper=(0.025, 0.04), rear_taper=(0.05, 0.08), nose_bow=(0.12, 0.16),
        tail_bow=(0.07, 0.1), screen_bow=(0.1, 0.13), roof_drop=(0.06, 0.085), roof_brow=(0.03, 0.04),
        roof_peak=(0.4, 0.5), roof_round=(0.28, 0.36), roof_crown=(0.06, 0.075), roof_edge=(0.06, 0.07),
        bonnet_crown=(0.05, 0.06), bonnet_dome=(0.4, 0.55), barrel=(0.012, 0.02), bumper_out=0.014,
        shoulders=("soft",),
        wheels=("spoke5", "spoke6", "steel", "spoke7"), rims=("silver",),
        headlights=("oval", "drop", "oval"), headlight_units=("bowls", "fluted"),
        corners=("clear", "stripe"), lamp_inner=(0.48, 0.56), lamp_tall=(0.8, 0.9),
        taillights=("lobe", "vertical", "round"), taillight_cells=("stacked", "columns", "band"),
        grilles=("slot", "oval", "split"), grille_fills=("mesh", "slats"), grille_frames=("body", "black"),
        intakes=("wide", "slot"), bumpers=("painted", "black", "strip"), handles=("flap", "pull"),
        handle_finishes=("body", "trim"), sills=("trim", "body"),
        options={"roof_rails": 0.5, "spare_wheel": 0.35, "fog_lights": 0.5, "pillar_black": 0.3, "mirror_black": 0.6,
                 "sunroof": 0.2, "rear_wiper": 0.9, "arch_flares": 0.3},
    ),
    # a modern crossover: a window line that climbs to a fast tail, slim lamps, black cladding round its foot
    "crossover": _design(
        {"suv_crossover": Roof("Crossover with a rising window line", 2, rear_run=(0.38, 0.5), deck=(0.02, 0.05),
                               deck_rise=(0.06, 0.09), window_lean=(0.18, 0.25), pillar=(0.12, 0.2)),
         "suv_wagon": Roof("Crossover with a third side window", 2, rear_run=(0.32, 0.42), deck_rise=(0.05, 0.08),
                           quarter=1.0, window_lean=(0.18, 0.25))},
        design=Design(
            wheelbase=(2.62, 2.72), tall=(0.907, 0.92), cowl=(0.12, 0.24), belt=(0.63, 0.64),
            width=(1.8, 1.86), overhangs=(0.685, 0.715), front_share=(0.46, 0.474), clearance=(0.18, 0.2),
            wheel=(0.422, 0.43), tyre=(0.312, 0.324), bonnet=(0.88, 0.92), screen=(30.4, 32), tumblehome=(18, 21)),
        wheel_inset=(0.004, 0.01), front_taper=(0.03, 0.05), wedge=(0.1, 0.14), belt_kick=(0.0, 0.03),
        nose=(0.2, 0.26), nose_drop=(0.055, 0.075), tail=(0.15, 0.2),
        tail_lean=(0.12, 0.2), nose_lean=(0.08, 0.2), nose_bow=(0.1, 0.14), tail_bow=(0.06, 0.09), screen_bow=(0.1, 0.13),
        shelf=((0.065, 0.08), (0.1, 0.125)), roof_drop=(0.1, 0.13), roof_brow=(0.015, 0.025), roof_peak=(0.25, 0.35),
        roof_round=(0.24, 0.32), bonnet_crown=(0.035, 0.05), bonnet_dome=(0.3, 0.45), wing_edge=1.6, barrel=(0.014, 0.022),
        bumper_out=0.012, bumper_top=0.44, rim_ratio=(0.7, 0.76), arch_form=2.2,
        shoulders=("rear", "wedge", "full"),
        wheels=("split5", "spoke5", "spoke10", "spoke7"), rims=("silver", "dark", "silver"),
        headlights=("slim", "wing", "swept"), headlight_units=("strip", "projector", "strip"),
        corners=("clear",), lamp_inner=(0.46, 0.54), lamp_tall=(0.8, 0.95), lamp_wrap=(0.24, 0.32),
        taillights=("blade", "fin", "wrap"), taillight_cells=("band", "hoop", "columns"),
        grilles=("arch", "tall", "split"), grille_fills=("mesh", "blades"), grille_frames=("slim", "chrome", "black"),
        intakes=("trio", "wide"), bumpers=("painted",), handles=("pull",), handle_finishes=("body", "chrome"),
        sills=("trim",), exhausts=("twin", "oval"),
        options={"cladding": 0.85, "roof_rails": 0.6, "spoiler_roof": 0.7, "pillar_black": 0.9, "fog_lights": 0.6,
                 "sunroof": 0.3, "window_chrome": 0.35, "door_crease": 0.5, "rear_wiper": 1.0, "bonnet_ridge": 0.4},
    ),
}

KIND = replace(COMMON, rooflines={name: roof for row in DESIGNS.values() for name, roof in row.rooflines.items()},
               roofs=("suv_boxy", "suv_wagon", "suv_crossover", "suv_3door"), designs=DESIGNS)
