"""A low two-door with a long bonnet, a fast roofline and a short boot."""
from core.streams import Streams

from .. import dress, shape
from ..body import Layout
from ..kind import ALLOY, Design, Kind, Roof, Variants
from ..structure import Draft

ROOFS = {
    "coupe_notch": Roof("Notchback coupe", 1, rear_run=(0.62, 0.76), deck=(0.28, 0.4),
                        deck_rise=(0.04, 0.08), quarter=0.9),
    "coupe_fastback": Roof("Fastback coupe", 1, rear_run=(0.92, 1.1), deck=(0.06, 0.14),
                           deck_rise=(0.03, 0.06), quarter=0.95),
}


def _layout(kind: Kind, v: Variants, k: shape.Keys, seeded: Streams) -> Layout:
    top = shape.top_line(k, shape.bonnet_line(k), seeded("roof fall").draw(kind.roof_drop),
                         shape.tail_line(k))
    return shape.body(
        kind, k, v, seeded, top=top, front=shape.nose(kind, k, seeded), rear=shape.tail(kind, k, seeded),
        windows=lambda start: shape.two_door_windows(k, start, v.quarter_window, seeded),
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
    "length": (4.041, 4.765), "width": (1.71, 1.823), "height": (1.29, 1.415), "wheelbase": (2.422, 2.7),
    "height / width": (0.691, 0.81), "wheelbase / length": (0.523, 0.609),
    "front overhang / wheelbase": (0.278, 0.459), "rear overhang / wheelbase": (0.304, 0.465),
    "front share of the overhangs": (0.429, 0.565), "track / width": (0.808, 0.872),
    "wheel / height": (0.458, 0.482), "tyre width / wheel": (0.307, 0.335), "clearance": (0.112, 0.165),
    "beltline": (0.85, 0.96), "windscreen foot / height": (0.678, 0.711),
    "windscreen foot behind the front axle": (0.02, 0.5),
    "windscreen angle": (22.0, 31.5), "side glass lean": (21.5, 32.0),
}

KIND = Kind(
    label="Coupe", description="Low two-door: long bonnet, fast roofline, short deck",
    design=Design(
        wheelbase=(2.46, 2.68), tall=(0.75, 0.778), cowl=(0.12, 0.48), belt=(0.664, 0.672),
        width=(1.72, 1.82), overhangs=(0.67, 0.77), front_share=(0.46, 0.53), clearance=(0.12, 0.15),
        wheel=(0.46, 0.48), tyre=(0.32, 0.335), bonnet=(0.83, 0.885),
        screen=(24, 30.5), tumblehome=(23, 30)),
    cowl_rise=(0.02, 0.035), wedge=(0.03, 0.08), nose=(0.22, 0.32), nose_drop=(0.05, 0.09),
    tail=(0.16, 0.26), tail_drop=(0.04, 0.07), nose_lean=(0.4, 0.6), wheel_gap=(0.025, 0.04),
    rim_ratio=(0.66, 0.74),
    roofs=("coupe_notch", "coupe_fastback", "coupe_fastback"),
    wheels=(*ALLOY, *ALLOY, *ALLOY),
    headlights=("swept", "swept", "oval", "slim", "round_pair"),
    taillights=("wrap", "round", "round", "bar", "split", "fin"),
    grilles=("slot", "none", "arch", "wide"),
    intakes=("wide", "trio", "trio", "slot"),
    bumpers=("painted",),
    triangle_suggestion=41500, triangle_ceiling=207500,
    options={"spoiler_lip": 0.35, "spoiler_wing": 0.2, "sunroof": 0.15,
             "mirror_black": 0.2, "fog_lights": 0.3},
    rooflines=ROOFS, recipe=recipe, measured=MEASURED,
)
