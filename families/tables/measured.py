"""A table's sizes, and the spans of measured ones they are held to (REFERENCES.md). Pure Python."""
from .plan import Plan

Span = tuple[float, float]

SPANS: dict[str, dict[str, Span]] = {
    "cafe": {"height": (0.71, 0.77), "width": (0.57, 1.00), "depth": (0.57, 1.00), "top thickness": (0.009, 0.045), "weight": (5.0, 115.0)},
    "dining": {"height": (0.71, 0.79), "width": (0.88, 3.05), "depth": (0.74, 1.70), "top thickness": (0.009, 0.076), "weight": (12.0, 330.0)},
    "bar": {"height": (1.00, 1.09), "width": (0.57, 1.95), "depth": (0.55, 1.00), "top thickness": (0.009, 0.045), "weight": (8.0, 160.0)},
}


def ratios(plan: Plan) -> dict[str, float]:
    s = plan.sizes
    return {"height": s.height, "width": s.width, "depth": s.depth, "top thickness": s.thick, "weight": plan.weight[0]}
