"""A short two-box car whose whole tail opens, with three or five doors."""
from dataclasses import replace

from core.streams import Streams

from .. import dress, shape
from ..body import Layout
from ..kind import ALLOY, Design, Kind, Roof, Variants
from ..structure import Draft

ROOFS = {
    "hatch_upright": Roof("Five-door hatch, upright tailgate", 2, rear_run=(0.14, 0.22),
                          quarter=0.45),
    "hatch_sloped": Roof("Five-door hatch, sloped tailgate", 2, rear_run=(0.36, 0.5),
                         quarter=0.3),
    "hatch_3door": Roof("Three-door hatch", 1, rear_run=(0.2, 0.4), quarter=1.0,
                        size=(0.0, 0.6)),
}


def _layout(kind: Kind, v: Variants, k: shape.Keys, seeded: Streams) -> Layout:
    def windows(start: float) -> shape.Windows:
        if v.roof == "hatch_3door":
            return shape.two_door_windows(k, start, seeded)
        return shape.four_door_windows(k, start, v.quarter_window, seeded)
    top = shape.top_line(k, shape.bonnet_line(k), seeded("roof fall").draw(kind.roof_drop),
                         shape.tail_line(k))
    return shape.body(
        kind, k, v, seeded, top=top, front=shape.nose(kind, k, seeded),
        rear=replace(shape.tail(kind, k, seeded), drop=0.01),      # the glass runs on over it
        windows=windows)


def recipe(kind: Kind, v: Variants, seeded: Streams) -> Draft:
    roof = kind.rooflines[v.roof]
    k = shape.bonnet(kind, shape.stance(kind, roof.size, v.options, seeded), seeded)
    k = shape.hatch(k, roof, seeded)
    k, lay = shape.settled(k, lambda k: _layout(kind, v, k, seeded))
    car = Draft(kind, v, k, lay, seeded)
    dress.side_doors(car)
    dress.axles(car)
    dress.front(car)
    dress.rear(car, dress.hatch(car))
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

KIND = Kind(
    label="Hatchback", description="Short two-box car with a rear hatch; three or five doors",
    design=Design(
        wheelbase=(2.42, 2.56), tall=(0.845, 0.885), cowl=(0.08, 0.28), belt=(0.619, 0.636),
        width=(1.64, 1.73), overhangs=(0.56, 0.615), front_share=(0.531, 0.565), clearance=(0.135, 0.155),
        wheel=(0.395, 0.43), tyre=(0.285, 0.315), bonnet=(0.81, 0.86),
        screen=(26, 31), tumblehome=(19, 23)),
    cowl_rise=(0.03, 0.06), wedge=(0.03, 0.1), nose=(0.18, 0.26), nose_drop=(0.05, 0.08),
    tail=(0.12, 0.18), tail_drop=(0.03, 0.05), nose_lean=(0.25, 0.45), wheel_gap=(0.03, 0.045),
    rim_ratio=(0.6, 0.68),
    roofs=("hatch_upright", "hatch_sloped", "hatch_3door"),
    wheels=(*ALLOY, "steel", "hubcap", "hubcap", "hubcap"),
    headlights=("rect", "swept", "oval", "round_pair", "swept"),
    taillights=("rect", "vertical", "vertical", "wrap", "fin", "block"),
    grilles=("slot", "slot", "wide", "arch", "split"),
    intakes=("slot", "wide", "trio"),
    bumpers=("painted", "painted", "strip", "strip_side", "black"),
    triangle_suggestion=43500, triangle_ceiling=217500,
    options={"spoiler_roof": 0.4, "sunroof": 0.15, "pillar_black": 0.4,
             "mirror_black": 0.4, "fog_lights": 0.3, "roof_rails": 0.1},
    rooflines=ROOFS, recipe=recipe, measured=MEASURED,
)
