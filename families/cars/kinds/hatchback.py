"""A short two-box car whose whole tail opens, with three or five doors."""
from dataclasses import replace

from core.streams import Streams

from .. import dress, shape
from ..body import Layout
from ..kind import ALLOY, Kind, Roof, Variants
from ..structure import Draft

ROOFS = {
    "hatch_upright": Roof("Five-door hatch, upright tailgate", 2, rear_run=(0.14, 0.22),
                          quarter=0.45),
    "hatch_sloped": Roof("Five-door hatch, sloped tailgate", 2, rear_run=(0.36, 0.5),
                         quarter=0.3),
    "hatch_3door": Roof("Three-door hatch", 1, rear_run=(0.2, 0.4), quarter=0.9,
                        size=(0.0, 0.6)),
}


def _layout(kind: Kind, v: Variants, k: shape.Keys, seeded: Streams) -> Layout:
    windows = shape.two_door_windows if v.roof == "hatch_3door" else shape.four_door_windows
    top = shape.top_line(k, shape.bonnet_line(kind, k, seeded), seeded("roof fall").draw(kind.roof_drop),
                         shape.tail_line(k))
    return shape.body(
        kind, k, v, seeded, top=top, front=shape.nose(kind, k, seeded),
        rear=replace(shape.tail(kind, k, seeded), drop=0.01),      # the glass runs on over it
        windows=lambda start: windows(k, start, v.quarter_window, seeded))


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
    label="Hatchback", description="Short two-box car with a rear hatch; three or five doors",
    length=(3.8, 4.3), width=(1.68, 1.80), height=(1.42, 1.55), wheelbase=(2.4, 2.65),
    wheel_diameter=(0.58, 0.65), front_share=(0.52, 0.58), clearance=(0.14, 0.17),
    belt=(0.9, 0.98), bonnet=(0.78, 0.84), cowl_rise=(0.03, 0.06), cowl=(0.62, 0.78),
    windscreen_run=(0.7, 0.86), wedge=(0.03, 0.1), tumblehome=(15, 20),
    nose=(0.18, 0.26), nose_drop=(0.05, 0.08), tail=(0.12, 0.18), tail_drop=(0.03, 0.05),
    nose_lean=(0.25, 0.45), wheel_gap=(0.03, 0.045), tyre_width=(0.185, 0.205),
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
    rooflines=ROOFS, recipe=recipe,
)
