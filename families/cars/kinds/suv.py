"""A tall two-box car with a high clearance and big wheels, five doors."""
from dataclasses import replace

from core.streams import Streams

from .. import dress, shape
from ..body import Layout
from ..kind import ALLOY, Kind, Roof, Variants
from ..structure import Draft

ROOFS = {
    "suv_boxy": Roof("Boxy SUV", 2, rear_run=(0.08, 0.13), quarter=1.0),
    "suv_crossover": Roof("Crossover SUV", 2, rear_run=(0.22, 0.34), quarter=0.8),
}


def _layout(kind: Kind, v: Variants, k: shape.Keys, seeded: Streams) -> Layout:
    top = shape.top_line(k, shape.bonnet_line(kind, k, seeded), seeded("roof fall").draw(kind.roof_drop),
                         shape.tail_line(k))
    return shape.body(
        kind, k, v, seeded, top=top, front=shape.nose(kind, k, seeded),
        rear=replace(shape.tail(kind, k, seeded), drop=0.01),      # the glass runs on over it
        windows=lambda start: shape.four_door_windows(k, start, v.quarter_window, seeded))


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


KIND = Kind(
    label="SUV", description="Tall two-box off-roader or crossover: high clearance, big wheels",
    length=(4.4, 4.9), width=(1.82, 1.95), height=(1.65, 1.82), wheelbase=(2.65, 2.9),
    wheel_diameter=(0.70, 0.78), front_share=(0.48, 0.56), clearance=(0.21, 0.25),
    belt=(1.08, 1.16), bonnet=(1.04, 1.12), cowl_rise=(0.03, 0.06), cowl=(0.62, 0.78),
    windscreen_run=(0.5, 0.62), wedge=(0.0, 0.06), tumblehome=(7, 11),
    nose=(0.14, 0.22), nose_drop=(0.04, 0.07), tail=(0.12, 0.18), tail_drop=(0.04, 0.07),
    nose_lean=(0.1, 0.22), wheel_gap=(0.045, 0.065), tyre_width=(0.235, 0.265),
    rim_ratio=(0.56, 0.64),
    roofs=("suv_boxy", "suv_crossover", "suv_crossover"),
    wheels=(*ALLOY, "spoke5", "spoke6", "steel"),
    headlights=("rect", "rect", "swept", "oval", "round_pair"),
    taillights=("vertical", "vertical", "wrap", "rect", "block"),
    grilles=("wide", "wide", "arch", "slot"),
    intakes=("slot", "wide", "trio"),
    bumpers=("black", "painted", "painted", "strip"),
    triangle_suggestion=46000, triangle_ceiling=230000,
    options={"roof_rails": 0.6, "roof_rack": 0.1, "spare_wheel": 0.3, "bull_bar": 0.15,
             "running_boards": 0.3, "arch_flares": 0.4, "pillar_black": 0.5,
             "mirror_black": 0.5, "fog_lights": 0.5, "sunroof": 0.15},
    rooflines=ROOFS, recipe=recipe,
)
