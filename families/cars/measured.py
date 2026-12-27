"""The numbers a car is compared with real ones by, read off its plan. Pure Python.

Each kind has beside it (`Kind.measured`) the least and the most found of every ratio and size that
enough real cars gave. REFERENCES.md has the cars, their sources, and what was too thin or not found,
which has no span and is judged by eye. The seed sweep holds every car's `ratios` inside the spans,
whatever the ranges of its design say. Metres and degrees.
"""
import math

from .plan import Plan, plan_to_dict


def ratios(plan: Plan) -> dict[str, float]:
    """A car's own numbers, taken the way the sources take them: overall sizes from its finished
    meshes, the windscreen as the chord of its glass on the centreline."""
    d, on = plan.dims, plan.surface
    foot, head = plan_to_dict(plan)["glass"]["windscreen"]
    z_foot, z_head = on.top(0.0, foot + 1e-3), on.top(0.0, head - 1e-3)
    bed = {}
    if "bed_front" in plan.points:
        (_, front, top), (_, gate, _), (_, _, floor) = (plan.points[f"bed_{p}"] for p in ("front", "gate", "floor"))
        bed = {"bed length": gate - front, "bed depth": top - floor}
    wheel, over = 2 * d.wheel_radius, d.front_overhang + d.rear_overhang
    return {
        "length": d.length, "width": d.width, "height": d.height, "wheelbase": d.wheelbase,
        "height / width": d.height / d.width, "wheelbase / length": d.wheelbase / d.length,
        "front overhang / wheelbase": d.front_overhang / d.wheelbase,
        "rear overhang / wheelbase": d.rear_overhang / d.wheelbase,
        "front share of the overhangs": d.front_overhang / over, "track / width": d.track / d.width,
        "wheel / height": wheel / d.height, "tyre width / wheel": d.tyre_width / wheel, "clearance": d.clearance,
        "beltline": plan.layout.belt.at(foot), "windscreen foot / height": z_foot / d.height,
        "windscreen foot behind the front axle": foot + d.wheelbase / 2,
        "windscreen angle": math.degrees(math.atan2(z_head - z_foot, head - foot)),
        "side glass lean": math.degrees(math.atan(plan.layout.tumble)), **bed,
    }
