"""A cab and an open bed behind it, both on the one shell: the bed is cut out of it."""
from dataclasses import replace

from core.streams import Streams

from .. import dress, shape
from ..body import BUMPER_OUT, Layout
from ..kind import Design, Kind, Roof, Variants
from ..structure import Draft

ROOFS = {
    "single_cab": Roof("Single cab", 1, size=(0.0, 0.55)),
    "extended_cab": Roof("Extended cab", 1, quarter=1.0, size=(0.3, 0.8)),
    "crew_cab": Roof("Crew cab", 2, size=(0.6, 1.0)),
}

CABS = {"single_cab": (0.98, 1.1), "extended_cab": (1.32, 1.45), "crew_cab": (1.62, 1.78)}
# length of the roof, from the windscreen's head to the back of the cab, m


def _windows(k: shape.Keys, start: float, roof: str, seeded: Streams) -> shape.Windows:
    """A window per door, and a small one behind the door of an extended cab."""
    half, door = shape.pillar_width(seeded) / 2, seeded("front door")
    end = k.y_rw - seeded("rear pillar").draw((0.08, 0.12))
    if roof == "single_cab":
        return shape.Windows(((start, end),), (("front", end + 0.06),))
    if roof == "crew_cab":
        y_b = k.door_edge + door.draw((1.08, 1.2))
        doors = (("front", y_b), ("rear", end + 0.06))
    else:
        y_b = end - door.draw((0.3, 0.38))
        doors = (("front", y_b),)
    return shape.Windows(((start, y_b - half), (y_b + half, end)), doors)


def _layout(kind: Kind, v: Variants, k: shape.Keys, seeded: Streams) -> Layout:
    bed = (k.y_rg1, k.deck, 0.06), (k.y1, k.deck, 0.0)
    top = shape.top_line(k, shape.bonnet_line(k),
                         seeded("roof fall").draw(kind.roof_drop), bed)
    gate = replace(shape.tail(kind, k, seeded), y=k.y1 - BUMPER_OUT, bulge=0.0, lean=0.0)
    return shape.body(
        kind, k, v, seeded, top=top, front=shape.nose(kind, k, seeded), rear=gate,
        windows=lambda start: _windows(k, start, v.roof, seeded), cabin_end=k.y_rg1)


def recipe(kind: Kind, v: Variants, seeded: Streams) -> Draft:
    roof = kind.rooflines[v.roof]
    k = shape.bonnet(kind, shape.stance(kind, roof.size, v.options, seeded), seeded)
    y_rw = k.y_ws + seeded("cab").draw(CABS[v.roof])
    k = replace(k, y_rw=y_rw, y_rg1=y_rw + 0.12, deck=k.belt + 0.02)     # the glass is nearly upright
    k, lay = shape.settled(k, lambda k: _layout(kind, v, k, seeded))
    car = Draft(kind, v, k, lay, seeded)
    dress.side_doors(car)
    dress.axles(car)
    bed = k.y_rg1 + 0.05            # where it starts, behind the cab
    dress.bed(car, bed)
    dress.front(car)
    dress.rear(car, dress.bed_gate(car))
    dress.exhaust(car)
    dress.sides(car, filler_at=bed + 0.3, mirror=(0.2, 0.2))
    dress.options(car)
    dress.bed_cover(car, bed)
    return car


# the least and the most found of each on real ones (REFERENCES.md); measured.py reads them off a car
MEASURED = {
    "length": (4.681, 6.025), "width": (1.682, 2.024), "height": (1.592, 1.956), "wheelbase": (2.649, 3.886),
    "height / width": (0.902, 1.016), "wheelbase / length": (0.566, 0.645),
    "front overhang / wheelbase": (0.247, 0.327), "rear overhang / wheelbase": (0.312, 0.418),
    "front share of the overhangs": (0.391, 0.471), "track / width": (0.806, 0.855),
    "wheel / height": (0.39, 0.464), "tyre width / wheel": (0.279, 0.32), "clearance": (0.175, 0.241),
    "beltline": (0.997, 1.265), "windscreen foot behind the front axle": (0.29, 0.43),
    "windscreen angle": (33.0, 42.5),
}

KIND = Kind(
    label="Pickup",
    description="Cab and open bed on a ladder frame: single, extended or crew cab",
    design=Design(
        wheelbase=(3.1, 3.62), tall=(0.925, 0.985), cowl=(0.3, 0.43), belt=(0.625, 0.648),
        width=(1.8, 1.98), overhangs=(0.59, 0.66), front_share=(0.43, 0.465), clearance=(0.2, 0.24),
        wheel=(0.405, 0.43), tyre=(0.309, 0.319), bonnet=(0.96, 1.0),
        screen=(34.5, 41.5), tumblehome=(12, 17)),
    cowl_rise=(0.02, 0.05), wedge=(0.0, 0.02), nose=(0.1, 0.16), nose_drop=(0.03, 0.05),
    tail=(0.08, 0.12), tail_drop=(0.03, 0.05), nose_lean=(0.03, 0.1), wheel_gap=(0.05, 0.07),
    rim_ratio=(0.56, 0.64),
    roofs=("single_cab", "extended_cab", "crew_cab", "crew_cab"),
    wheels=("steel", "steel", "spoke5", "spoke6", "spoke6", "split5"),
    headlights=("rect", "rect", "round_pair", "swept"),
    taillights=("vertical",),
    grilles=("wide", "wide", "arch", "split"),
    intakes=("slot", "wide"),
    bumpers=("chrome", "chrome", "black", "painted"),
    triangle_suggestion=45500, triangle_ceiling=227500,
    options={"bull_bar": 0.2, "bed_cover": 0.15, "running_boards": 0.45,
             "arch_flares": 0.35, "mirror_black": 0.7, "fog_lights": 0.3},
    rooflines=ROOFS, recipe=recipe, measured=MEASURED,
)
