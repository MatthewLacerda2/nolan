"""A low two-door with long doors, a fast roofline and a short boot. The saloon's recipe makes it."""
from dataclasses import replace

from ..kind import ALLOY, Design, Kind, Roof
from .sedan import recipe

# the least and the most found of each on real ones (REFERENCES.md); measured.py reads them off a car
MEASURED = {
    "length": (4.041, 4.765), "width": (1.71, 1.823), "height": (1.29, 1.415), "wheelbase": (2.422, 2.7),
    "height / width": (0.691, 0.81), "wheelbase / length": (0.523, 0.609),
    "front overhang / wheelbase": (0.278, 0.459), "rear overhang / wheelbase": (0.304, 0.465),
    "front share of the overhangs": (0.429, 0.565), "track / width": (0.808, 0.872),
    "wheel / height": (0.458, 0.482), "tyre width / wheel": (0.307, 0.335), "clearance": (0.112, 0.165),
    "beltline": (0.85, 0.96), "windscreen foot / height": (0.678, 0.711),
    "windscreen foot behind the front axle": (0.02, 0.5),
    "windscreen angle": (22.0, 31.5), "side glass lean": (21.5, 32.0),
}

# what the designs have in common, and what one does not say
COMMON = Kind(
    label="Coupe", description="Low two-door of four designs, from a flat wedge of the 1980s to a high-waisted modern one",
    design=Design(
        wheelbase=(2.46, 2.68), tall=(0.75, 0.778), cowl=(0.12, 0.48), belt=(0.664, 0.672),
        width=(1.72, 1.82), overhangs=(0.67, 0.77), front_share=(0.46, 0.53), clearance=(0.12, 0.15),
        wheel=(0.46, 0.48), tyre=(0.32, 0.335), bonnet=(0.83, 0.885),
        screen=(24, 30.5), tumblehome=(23, 30)),
    cowl_rise=(0.02, 0.035), wedge=(0.03, 0.08), nose=(0.22, 0.32), nose_drop=(0.05, 0.09),
    tail=(0.16, 0.26), tail_drop=(0.04, 0.07), nose_lean=(0.2, 0.35), wheel_gap=(0.025, 0.04),
    rim_ratio=(0.7, 0.76),
    roofs=("coupe_notch",),
    wheels=ALLOY,
    headlights=("swept", "oval", "slim"),
    taillights=("wrap", "round", "split"),
    grilles=("slot", "none", "arch", "wide"),
    intakes=("wide", "trio", "slot"),
    bumpers=("painted",),
    triangle_suggestion=43000, triangle_ceiling=215000,
    bonnet_lift=(0.01, 0.02), front_taper=(0.05, 0.08), rear_taper=(0.04, 0.07),
    nose_bow=(0.08, 0.13), tail_bow=(0.05, 0.08), screen_bow=(0.09, 0.13),
    shelf=((0.06, 0.075), (0.09, 0.12)), roof_drop=(0.045, 0.075), bumper_top=0.42, chin=(0.0, 0.02),
    long_door=(1.34, 1.5),
    headlight_units=("bowls", "projector", "quad", "strip"),
    exhausts=("round", "oval", "twin"),
    rooflines={}, recipe=recipe, measured=MEASURED,
)


def _design(rooflines: dict[str, Roof], measured: dict[str, tuple[float, float]] | None = None, **own) -> Kind:
    """One design: what it has of its own over COMMON, held to the span of its own class where that has
    at least four cars."""
    return replace(COMMON, rooflines=rooflines, measured=MEASURED | (measured or {}),
                   **{"roofs": tuple(rooflines)} | own)


DESIGNS = {
    # a long bonnet, the cabin set well back over a short boot
    "longnose": _design(
        {"coupe_notch": Roof("Long bonnet, a cabin set back and a short boot", 1, rear_run=(0.36, 0.45), deck=(0.28, 0.38),
                             deck_rise=(0.05, 0.08), window_lean=(0.08, 0.14), broad=(0.04, 0.12)),
         "coupe_fastback": Roof("Long bonnet under a fastback", 1, rear_run=(0.8, 0.92), deck=(0.04, 0.1),
                                deck_rise=(0.05, 0.08), window_lean=(0.18, 0.26), broad=(0.06, 0.14))},
        {"length": (4.433, 4.61), "width": (1.71, 1.823), "height": (1.29, 1.366), "wheelbase": (2.525, 2.7),
         "height / width": (0.731, 0.799), "wheelbase / length": (0.558, 0.609), "track / width": (0.823, 0.864),
         "wheel / height": (0.459, 0.482), "tyre width / wheel": (0.317, 0.327)},
        design=Design(
            wheelbase=(2.61, 2.68), tall=(0.738, 0.75), cowl=(0.45, 0.494), belt=(0.664, 0.672),
            width=(1.745, 1.81), overhangs=(0.704, 0.722), front_share=(0.434, 0.455), clearance=(0.12, 0.14),
            wheel=(0.468, 0.48), tyre=(0.319, 0.325), bonnet=(0.87, 0.91), screen=(26, 29.5), tumblehome=(24, 27)),
        roofs=("coupe_notch", "coupe_notch", "coupe_fastback"),
        wheel_inset=(0.01, 0.018), wedge=(0.02, 0.045), nose=(0.16, 0.22), nose_drop=(0.035, 0.055), tail=(0.13, 0.18),
        tail_drop=(0.02, 0.035), nose_lean=(0.02, 0.12), front_taper=(0.05, 0.07), nose_bow=(0.07, 0.1),
        roof_brow=(0.02, 0.03), roof_peak=(0.5, 0.6), roof_round=(0.16, 0.22), bonnet_crown=(0.03, 0.04),
        bonnet_dome=(0.3, 0.45), bonnet_lift=(0.018, 0.028), wing_edge=1.8, boot_rise=(0.0, 0.015),
        barrel=(0.012, 0.02), bumper_out=0.012,
        shoulders=("full", "full", "rear"),
        wheels=("spoke5", "split5", "lattice", "spoke10"),
        headlights=("rect", "round_pair", "drop"), headlight_units=("quad", "projector", "bowls"),
        corners=("clear", "amber", "stripe"), lamp_inner=(0.54, 0.62), lamp_tall=(0.85, 1.0), lamp_wrap=(0.08, 0.14),
        taillights=("rect", "split", "block"), taillight_cells=("columns", "stacked", "hoop"),
        grilles=("wide", "arch", "wide"), grille_fills=("mesh", "bars", "blades"), grille_frames=("black", "slim", "chrome"),
        intakes=("wide", "trio"), bumpers=("painted", "painted", "strip"), handles=("pull", "flap"),
        handle_finishes=("body", "chrome"), sills=("body",), exhausts=("twin", "twin", "oval"),
        options={"bonnet_ridge": 0.85, "spoiler_lip": 0.4, "spoiler_wing": 0.1, "sunroof": 0.15, "fog_lights": 0.5,
                 "pillar_black": 0.6, "door_crease": 0.5, "window_chrome": 0.25},
    ),
    # a flat, sharp wedge of the 1980s: a long low nose that comes to an edge, flat panels, one long rear screen
    "angular": _design(
        {"coupe_fastback": Roof("Wedge with a long flat rear screen", 1, rear_run=(1.0, 1.14), deck=(0.08, 0.14),
                                deck_rise=(0.07, 0.1), window_lean=(0.2, 0.28), broad=(0.1, 0.2)),
         "coupe_notch": Roof("Wedge with a square boot", 1, rear_run=(0.42, 0.52), deck=(0.36, 0.46),
                             deck_rise=(0.07, 0.1), window_lean=(0.06, 0.1), broad=(0.06, 0.14))},
        {"length": (4.166, 4.765), "width": (1.71, 1.823), "height": (1.29, 1.403), "wheelbase": (2.45, 2.627),
         "wheelbase / length": (0.526, 0.592), "front overhang / wheelbase": (0.381, 0.459),
         "rear overhang / wheelbase": (0.304, 0.442), "front share of the overhangs": (0.501, 0.565),
         "track / width": (0.815, 0.844), "windscreen angle": (25.9, 31.5), "side glass lean": (21.5, 31.5)},
        design=Design(
            wheelbase=(2.47, 2.57), tall=(0.7295, 0.739), cowl=(0.38, 0.47), belt=(0.674, 0.678),
            width=(1.74, 1.79), overhangs=(0.74, 0.77), front_share=(0.53, 0.555), clearance=(0.125, 0.145),
            wheel=(0.46, 0.468), tyre=(0.324, 0.334), bonnet=(0.735, 0.775), screen=(27, 29.5), tumblehome=(22, 25)),
        roofs=("coupe_fastback", "coupe_fastback", "coupe_notch"),
        wheel_inset=(0.032, 0.038), cowl_rise=(0.015, 0.022), wedge=(0.07, 0.1), nose=(0.08, 0.12), nose_drop=(0.02, 0.03),
        tail=(0.06, 0.1), tail_drop=(0.008, 0.015), tail_lean=(0.0, 0.04), nose_lean=(0.0, 0.1), front_taper=(0.02, 0.04),
        rear_taper=(0.01, 0.025), nose_bow=(0.03, 0.05), tail_bow=(0.01, 0.03), screen_bow=(0.03, 0.05),
        shelf=((0.05, 0.06), (0.055, 0.075)), roof_drop=(0.035, 0.055), roof_brow=(0.006, 0.012), roof_peak=(0.25, 0.35),
        roof_round=(0.06, 0.1), roof_crown=(0.02, 0.03), roof_edge=(0.028, 0.036), bonnet_crown=(0.01, 0.016),
        bonnet_dome=(0.05, 0.12), wing_edge=3.2, boot_rise=(0.0, 0.01), shoulder_drop=(0.09, 0.12), arch_form=2.6,
        bumper_out=0.03, bumper_top=0.33, heel=(0.01, 0.03),
        shoulders=("full", "wedge", "full"),
        wheels=("lattice", "spoke10", "spoke7", "split5"), rims=("silver", "dark", "silver"),
        headlights=("slim", "slim", "rect"), headlight_units=("quad", "fluted", "bowls"),
        corners=("amber", "stripe"), lamp_inner=(0.42, 0.52), lamp_tall=(0.6, 0.75), lamp_wrap=(0.05, 0.08),
        taillights=("bar", "rect", "bar"), taillight_cells=("stacked", "columns", "band"), surrounds=("trim",),
        grilles=("none", "slot", "slot"), grille_fills=("slats", "mesh"), grille_frames=("black",),
        intakes=("slot", "wide"), bumpers=("black", "strip_side", "strip_side"), handles=("flap",),
        handle_finishes=("trim",), sills=("trim",), exhausts=("round", "twin"),
        options={"spoiler_lip": 0.5, "spoiler_wing": 0.2, "sunroof": 0.35, "pillar_black": 0.9, "mirror_black": 0.7,
                 "door_crease": 0.4},
    ),
    # a rounded one of the 1990s: no edge anywhere, one arc from the bonnet to the tail, oval lamps
    "curvy": _design(
        {"coupe_fastback": Roof("Rounded fastback", 1, rear_run=(0.94, 1.08), deck=(0.06, 0.12),
                                deck_rise=(0.03, 0.06), window_lean=(0.2, 0.25)),
         "coupe_notch": Roof("Rounded, with a stub of a boot", 1, rear_run=(0.66, 0.78), deck=(0.18, 0.28),
                             deck_rise=(0.03, 0.06), window_lean=(0.14, 0.2), broad=(0.0, 0.06))},
        design=Design(
            wheelbase=(2.46, 2.56), tall=(0.76, 0.772), cowl=(0.2, 0.32), belt=(0.662, 0.669),
            width=(1.735, 1.785), overhangs=(0.69, 0.72), front_share=(0.505, 0.53), clearance=(0.12, 0.145),
            wheel=(0.46, 0.473), tyre=(0.312, 0.33), bonnet=(0.8, 0.84), screen=(25, 28), tumblehome=(27, 30.5)),
        wheel_inset=(0.01, 0.015), cowl_rise=(0.025, 0.035), wedge=(0.03, 0.05), nose=(0.42, 0.5), nose_drop=(0.09, 0.12),
        tail=(0.34, 0.42), tail_drop=(0.07, 0.1), nose_lean=(0.25, 0.4), front_taper=(0.09, 0.12),
        rear_taper=(0.09, 0.12), nose_bow=(0.13, 0.17), tail_bow=(0.1, 0.13), screen_bow=(0.13, 0.16),
        shelf=((0.07, 0.085), (0.12, 0.15)), roof_drop=(0.08, 0.11), roof_brow=(0.02, 0.03), roof_peak=(0.3, 0.4),
        roof_round=(0.3, 0.4), roof_crown=(0.06, 0.075), roof_edge=(0.06, 0.07), bonnet_crown=(0.06, 0.075),
        bonnet_dome=(0.4, 0.55), boot_rise=(-0.04, -0.02), barrel=(0.018, 0.028), bumper_out=0.008,
        shoulders=("soft",),
        wheels=("spoke5", "spoke6", "spoke7"), rims=("silver",),
        headlights=("oval", "oval", "drop"), headlight_units=("bowls", "projector", "fluted"),
        corners=("clear", "stripe"), lamp_inner=(0.42, 0.5), lamp_tall=(0.9, 1.0),
        taillights=("round", "lobe", "round"), taillight_cells=("stacked", "columns"),
        grilles=("none", "slot", "oval"), grille_fills=("mesh", "slats", "bars"), grille_frames=("body", "black"),
        intakes=("wide", "trio", "slot"), handles=("flap", "pull"), handle_finishes=("body",), sills=("body",),
        options={"spoiler_lip": 0.3, "spoiler_wing": 0.2, "sunroof": 0.3, "fog_lights": 0.6, "pillar_black": 0.2,
                 "mirror_black": 0.1},
    ),
    # a modern one: a high waist that climbs to the tail, a narrow band of glass under an arched roof, large wheels
    "muscular": _design(
        {"coupe_fastback": Roof("High waist under an arched roof", 1, rear_run=(0.76, 0.84), deck=(0.14, 0.2),
                                deck_rise=(0.13, 0.155), window_lean=(0.18, 0.21)),
         "coupe_notch": Roof("High waist, with a short high boot", 1, rear_run=(0.58, 0.7), deck=(0.24, 0.34),
                             deck_rise=(0.13, 0.17), window_lean=(0.16, 0.22), broad=(0.0, 0.08))},
        design=Design(
            wheelbase=(2.62, 2.69), tall=(0.765, 0.776), cowl=(0.2, 0.36), belt=(0.673, 0.681),
            width=(1.77, 1.82), overhangs=(0.7, 0.74), front_share=(0.46, 0.49), clearance=(0.12, 0.14),
            wheel=(0.473, 0.481), tyre=(0.324, 0.334), bonnet=(0.86, 0.9), screen=(24, 26.5), tumblehome=(26, 29)),
        wheel_inset=(0.006, 0.012), cowl_rise=(0.015, 0.025), wedge=(0.09, 0.12), belt_kick=(0.0, 0.02), nose=(0.2, 0.26),
        nose_drop=(0.05, 0.07), tail=(0.14, 0.19), tail_drop=(0.015, 0.03), nose_lean=(0.05, 0.2), nose_bow=(0.1, 0.14),
        shelf=((0.085, 0.1), (0.14, 0.17)), roof_drop=(0.09, 0.11), roof_brow=(0.015, 0.025), roof_peak=(0.24, 0.34),
        roof_round=(0.28, 0.36), roof_crown=(0.045, 0.055), bonnet_crown=(0.035, 0.05), bonnet_dome=(0.3, 0.4),
        wing_edge=1.6, boot_rise=(0.02, 0.035), barrel=(0.018, 0.026), bumper_out=0.01, rim_ratio=(0.74, 0.79),
        shoulders=("rear", "wedge", "full"),
        wheels=("split5", "spoke5", "spoke10", "spoke7"), rims=("silver", "dark", "black"),
        headlights=("slim", "wing", "swept"), headlight_units=("strip", "projector", "strip"),
        corners=("clear",), lamp_inner=(0.5, 0.58), lamp_tall=(0.8, 0.95), lamp_wrap=(0.22, 0.3),
        taillights=("blade", "fin", "blade"), taillight_cells=("hoop", "band", "columns"),
        grilles=("tall", "arch", "tall"), grille_fills=("mesh", "blades"), grille_frames=("black", "slim"),
        intakes=("trio", "wide", "trio"), handles=("pull",), handle_finishes=("body",), sills=("body", "trim"),
        exhausts=("twin", "twin", "oval"),
        options={"spoiler_lip": 0.5, "sunroof": 0.2, "fog_lights": 0.5, "pillar_black": 0.7, "bonnet_ridge": 0.6,
                 "door_crease": 0.8},
    ),
}

KIND = replace(COMMON, rooflines={name: roof for row in DESIGNS.values() for name, roof in row.rooflines.items()},
               roofs=("coupe_notch", "coupe_fastback"), designs=DESIGNS)
