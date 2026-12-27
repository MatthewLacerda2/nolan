"""A seat's sizes, and the spans of measured ones they are held to (REFERENCES.md). Pure Python."""
import math

from .plan import Plan

SPANS: dict[str, dict[str, tuple[float, float]]] = {
    "chair": {
        "seat height": (0.43, 0.50),
        "seat width": (0.37, 0.54),
        "seat depth": (0.33, 0.48),
        "height": (0.735, 1.10),
        "width over all": (0.39, 0.67),
        "depth over all": (0.40, 0.64),
        "back angle": (5.0, 20.0),
        "arm height": (0.60, 0.70),
        "leg thickness": (0.012, 0.05),
    },
    "stool": {
        "seat width": (0.28, 0.47),
        "seat depth": (0.25, 0.46),
        "height": (0.43, 1.12),
        "width over all": (0.30, 0.60),
        "depth over all": (0.26, 0.60),
        "back angle": (3.0, 14.0),
        "leg thickness": (0.012, 0.065),
    },
    "bench": {
        "seat height": (0.41, 0.49),
        "seat width": (0.88, 2.44),
        "seat depth": (0.28, 0.52),
        "height": (0.41, 0.98),
        "width over all": (0.88, 2.46),
        "depth over all": (0.28, 0.74),
        "back angle": (5.0, 22.0),
        "arm height": (0.60, 0.72),
        "leg thickness": (0.011, 0.14),
    },
}

# a seat too high for the feet to reach the floor has something under it for them
FOOTREST = (0.25, 0.32)
HEIGHTS: dict[str, dict[str, tuple[float, float]]] = {
    "none": {},
    "low": {"seat height": (0.43, 0.50)},
    "counter": {"seat height": (0.60, 0.68), "footrest under the seat": FOOTREST},
    "bar": {"seat height": (0.72, 0.80), "footrest under the seat": FOOTREST},
}

# what is narrower than its kind, by the frame's surface and whether it has arms
RATTAN = {"seat height": (0.445, 0.47), "depth over all": (0.52, 0.62)}
OWN: dict[tuple[str, bool], dict[str, tuple[float, float]]] = {
    ("rattan", False): {**RATTAN, "width over all": (0.41, 0.50)},
    ("rattan", True): {**RATTAN, "width over all": (0.54, 0.585), "arm height": (0.665, 0.70)},
}


def spans(plan: Plan) -> dict[str, tuple[float, float]]:
    """Those a plan is held to: its kind's, and its own type's where that was measured by itself."""
    v = plan.variants
    return {**SPANS[plan.spec.kind], **HEIGHTS[v.height], **OWN.get((v.frame, v.arms), {})}


def ratios(plan: Plan) -> dict[str, float]:
    d = plan.dims
    found = {"seat height": d.seat_height, "seat width": d.seat_width, "seat depth": d.seat_depth, "height": d.height,
             "width over all": d.width, "depth over all": d.depth,
             "leg thickness": d.leg_thickness}
    if plan.variants.back != "none":
        found["back angle"] = math.degrees(plan.sizes.lean)
    if plan.sizes.footrest is not None:         # without one, all of the way down to the floor
        found["footrest under the seat"] = d.seat_height - (d.footrest_height or 0.0)
    if d.arm_height is not None:
        found["arm height"] = d.arm_height
    return found
