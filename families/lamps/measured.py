"""A lamp's sizes, and the spans of measured ones they are held to (REFERENCES.md). Pure Python."""
from .plan import Plan

Span = tuple[float, float]

SPANS: dict[str, dict[str, Span]] = {
    "table": {"height": (0.23, 0.82), "width": (0.07, 0.49), "depth": (0.06, 0.49), "weight": (0.4, 15.0)},
    "floor": {"height": (1.10, 2.20), "width": (0.22, 1.50), "depth": (0.22, 0.86), "weight": (2.5, 45.0)},
    "pendant": {"height": (0.09, 1.60), "width": (0.09, 1.60), "depth": (0.09, 1.10), "weight": (0.3, 16.0)},
    "wall": {"height": (0.09, 0.60), "width": (0.08, 0.62), "depth": (0.09, 0.62), "weight": (0.3, 5.0)},
    "desk": {"height": (0.23, 0.80), "width": (0.18, 0.80), "depth": (0.035, 0.24), "weight": (0.8, 10.0)},
}


def ratios(plan: Plan) -> dict[str, float]:
    """Its height is without the cord, rod or chain of what hangs."""
    width, depth, height = plan.size
    return {"height": height - plan.sizes.drop, "width": width, "depth": depth, "weight": plan.weight[0]}
