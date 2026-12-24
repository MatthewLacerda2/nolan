"""A tall box with a short bonnet: a sliding door on the kerb side and two doors at the rear."""
from dataclasses import replace

from core.streams import Streams

from .. import dress, shape
from ..body import Layout
from ..kind import Design, Kind, Roof, Variants
from ..structure import Draft

ROOFS = {
    "van_windowed": Roof("Windowed van", 1, rear_run=(0.05, 0.08)),
    "van_panel": Roof("Panel van", 1, rear_run=(0.05, 0.08)),
}

PAINTS = (
    ("#f2f2ef", 40), ("#e8e6df", 10),
    ("#b6b9bc", 10), ("#5d6166", 8), ("#0d0e10", 6),
    ("#1f3a66", 6), ("#9c1b1f", 4), ("#2f4f3a", 2), ("#c99a2e", 1),
)


def _windows(k: shape.Keys, start: float, glazed: bool, seeded: Streams) -> shape.Windows:
    """The front doors' windows and, on a `glazed` van, two or three behind them. The sliding
    door ends on the pillar behind its window."""
    half = shape.pillar_width(seeded) / 2
    y_b = max(k.door_edge + seeded("front door").draw((0.95, 1.1)), k.y_ws + 0.2)
    spans = [(start, y_b - half)]
    if not glazed:
        return shape.Windows(tuple(spans), (("front", y_b), ("sliding", y_b + 1.0)))
    end, first = k.y_rw - seeded("rear pillar").draw((0.15, 0.25)), y_b + half
    n = 3 if end - y_b > 2.0 else 2
    step = (end - first) / n
    for i in range(n):
        a = first + i * step
        spans.append((a + (0.0 if i == 0 else half), a + step - (0.0 if i == n - 1 else half)))
    return shape.Windows(tuple(spans), (("front", y_b), ("sliding", 0.5 * (spans[1][1] + spans[2][0]))))


def _layout(kind: Kind, v: Variants, k: shape.Keys, seeded: Streams) -> Layout:
    top = shape.top_line(k, shape.bonnet_line(k), 0.01, shape.tail_line(k))
    return shape.body(
        kind, k, v, seeded, top=top, front=shape.nose(kind, k, seeded),
        rear=replace(shape.tail(kind, k, seeded), drop=0.01),      # the glass runs on over it
        windows=lambda start: _windows(k, start, v.roof == "van_windowed", seeded))


def recipe(kind: Kind, v: Variants, seeded: Streams) -> Draft:
    roof = kind.rooflines[v.roof]
    k = shape.bonnet(kind, shape.stance(kind, roof.size, v.options, seeded), seeded)
    k = shape.hatch(k, roof, seeded)
    k, lay = shape.settled(k, lambda k: _layout(kind, v, k, seeded))
    car = Draft(kind, v, k, lay, seeded)
    dress.side_doors(car)
    dress.axles(car)
    dress.front(car)
    dress.rear(car, dress.hatch(car, "twin_rear"), badge=False)
    dress.twin_doors(car)
    dress.exhaust(car)
    dress.sides(car, mirror=(0.2, 0.2))
    dress.options(car)
    return car


# the least and the most found of each on real ones (REFERENCES.md); measured.py reads them off a car
MEASURED = {
    "length": (4.65, 5.382), "width": (1.84, 2.014), "height": (1.75, 2.05), "wheelbase": (2.82, 3.505),
    "height / width": (0.877, 1.054), "wheelbase / length": (0.592, 0.674),
    "front overhang / wheelbase": (0.214, 0.325), "rear overhang / wheelbase": (0.277, 0.408),
    "front share of the overhangs": (0.399, 0.54), "track / width": (0.802, 0.875),
    "wheel / height": (0.337, 0.392), "tyre width / wheel": (0.295, 0.326), "clearance": (0.139, 0.18),
    "windscreen foot behind the front axle": (-0.28, 0.05),
}

KIND = Kind(
    label="Van", description="Tall one-and-a-half-box van: short bonnet, laid-back windscreen",
    design=Design(
        wheelbase=(2.95, 3.3), tall=(0.96, 1.025), cowl=(-0.24, 0.0), belt=(0.57, 0.595),
        width=(1.86, 2.0), overhangs=(0.585, 0.635), front_share=(0.42, 0.505), clearance=(0.15, 0.178),
        wheel=(0.345, 0.38), tyre=(0.305, 0.325), bonnet=(0.84, 0.89),
        screen=(35, 44), tumblehome=(9, 14)),
    cowl_rise=(0.03, 0.06), wedge=(0.0, 0.02), nose=(0.16, 0.24), nose_drop=(0.05, 0.08),
    tail=(0.08, 0.14), tail_drop=(0.02, 0.04), nose_lean=(0.3, 0.5), wheel_gap=(0.04, 0.055),
    rim_ratio=(0.58, 0.64),
    roofs=("van_windowed", "van_panel", "van_panel"),
    wheels=("steel", "steel", "hubcap", "hubcap", "spoke5", "spoke10"),
    headlights=("rect", "swept", "swept", "oval"),
    taillights=("vertical",),
    grilles=("wide", "slot", "arch", "split"),
    intakes=("slot", "wide"),
    bumpers=("black", "black", "painted", "strip"),
    triangle_suggestion=44000, triangle_ceiling=220000,
    options={"roof_rack": 0.25, "mirror_black": 0.8, "pillar_black": 0.3,
             "fog_lights": 0.15},
    paints=PAINTS,
    rear_plates=("bumper",),        # a line down the middle is where it would be
    rooflines=ROOFS, recipe=recipe, measured=MEASURED,
)
