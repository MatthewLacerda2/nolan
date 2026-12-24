"""A three-box saloon: bonnet, cabin and boot, four doors."""
from core.streams import Streams

from .. import dress, shape
from ..body import Layout
from ..kind import ALLOY, Design, Kind, Roof, Variants
from ..structure import Draft

ROOFS = {
    "notchback": Roof("Notchback saloon", 2, rear_run=(0.6, 0.74), deck=(0.38, 0.5),
                      deck_rise=(0.09, 0.14), quarter=0.35, window_lean=(0.12, 0.22)),
    "fastback": Roof("Fastback saloon", 2, rear_run=(0.85, 0.98), deck=(0.18, 0.28),
                     deck_rise=(0.08, 0.12), quarter=0.6, window_lean=(0.18, 0.28)),
}


def _layout(kind: Kind, v: Variants, k: shape.Keys, seeded: Streams) -> Layout:
    top = shape.top_line(k, shape.bonnet_line(k), seeded("roof fall").draw(kind.roof_drop),
                         shape.tail_line(k))
    return shape.body(
        kind, k, v, seeded, top=top, front=shape.nose(kind, k, seeded), rear=shape.tail(kind, k, seeded),
        windows=lambda start: shape.four_door_windows(k, start, v.quarter_window, seeded,
                                                      kind.rooflines[v.roof].window_lean),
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

KIND = Kind(
    label="Sedan", description="Three-box saloon: bonnet, cabin, boot; notchback or fastback",
    design=Design(
        wheelbase=(2.6, 2.8), tall=(0.78, 0.825), cowl=(0.15, 0.5), belt=(0.638, 0.658),
        width=(1.73, 1.86), overhangs=(0.68, 0.77), front_share=(0.43, 0.485), clearance=(0.135, 0.165),
        wheel=(0.435, 0.47), tyre=(0.315, 0.36), bonnet=(0.82, 0.87),
        screen=(24.5, 32), tumblehome=(21, 27)),
    cowl_rise=(0.02, 0.035), wedge=(0.03, 0.07), nose=(0.18, 0.26), nose_drop=(0.04, 0.07),
    tail=(0.12, 0.18), tail_drop=(0.015, 0.04), nose_lean=(0.1, 0.25), wheel_gap=(0.03, 0.045),
    rim_ratio=(0.64, 0.73),
    roofs=("notchback", "notchback", "fastback"),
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
    shoulders=("soft", "full", "full", "rear", "front", "wedge"),
    bonnet_lift=(0.01, 0.02), front_taper=(0.05, 0.08), rear_taper=(0.04, 0.07),
    nose_bow=(0.08, 0.13), tail_bow=(0.05, 0.08), screen_bow=(0.09, 0.13),
    shelf=((0.06, 0.075), (0.085, 0.115)), roof_drop=(0.045, 0.075),
    bumper_top=0.46, chin=(0.015, 0.04),
    headlight_units=("bowls", "projector", "quad", "fluted", "strip"),
    exhausts=("round", "round", "oval", "twin"),
    rooflines=ROOFS, recipe=recipe, measured=MEASURED,
)
