"""A table's sizes, and the spans of measured ones they are held to (REFERENCES.md). Pure Python."""
from .plan import Plan

Span = tuple[float, float]

SPANS: dict[str, dict[str, Span]] = {
    "cafe": {"height": (0.71, 0.77), "width": (0.57, 1.00), "depth": (0.57, 1.00), "top thickness": (0.009, 0.045), "weight": (5.0, 115.0)},
    "dining": {"height": (0.71, 0.79), "width": (0.88, 3.05), "depth": (0.74, 1.70), "top thickness": (0.009, 0.076), "weight": (12.0, 330.0)},
    "bar": {"height": (1.00, 1.09), "width": (0.57, 1.95), "depth": (0.55, 1.00), "top thickness": (0.009, 0.045), "weight": (8.0, 160.0)},
    # over all: with its pigeonholes; as wide and as deep as an L, and as a nest with its lower table pulled out
    "desk": {"height": (0.71, 0.78), "over all": (0.71, 1.10), "width": (0.98, 1.90), "depth": (0.53, 1.85), "top thickness": (0.009, 0.050), "weight": (12.0, 190.0)},
    "coffee": {"height": (0.34, 0.50), "width": (0.50, 1.65), "depth": (0.45, 1.50), "top thickness": (0.009, 0.065), "weight": (5.0, 260.0)},
}


def ratios(plan: Plan) -> dict[str, float]:
    s = plan.sizes
    return {"height": s.height, "width": s.width, "depth": s.depth, "top thickness": s.thick, "weight": plan.weight[0], "over all": plan.size[2]}
