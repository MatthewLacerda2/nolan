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
    return {**SPANS[plan.spec.kind], **OWN.get((v.frame, v.arms), {})}


def ratios(plan: Plan) -> dict[str, float]:
    d = plan.dims
    found = {"seat height": d.seat_height, "seat width": d.seat_width, "seat depth": d.seat_depth, "height": d.height,
             "width over all": d.width, "depth over all": d.depth, "back angle": math.degrees(plan.sizes.lean),
             "leg thickness": d.leg_thickness}
    if d.arm_height is not None:
        found["arm height"] = d.arm_height
    return found
