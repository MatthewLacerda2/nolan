"""A cabinet's sizes, and the spans of measured ones they are held to (REFERENCES.md). Pure Python."""
from .plan import Plan

Span = tuple[float, float]

SPANS: dict[str, dict[str, Span]] = {       # over all, m and kg
    "bedside": {"height": (0.46, 0.80), "width": (0.38, 0.76), "depth": (0.33, 0.51), "weight": (4.0, 60.0)},
    "bookcase": {"height": (0.71, 2.25), "width": (0.53, 2.40), "depth": (0.25, 0.51), "weight": (8.0, 190.0)},
    "dresser": {"height": (0.71, 1.42), "width": (0.46, 1.88), "depth": (0.36, 0.60), "weight": (20.0, 170.0)},
    "sideboard": {"height": (0.44, 2.18), "width": (0.82, 2.30), "depth": (0.35, 0.55), "weight": (22.0, 210.0)},
    "wardrobe": {"height": (1.73, 2.25), "width": (0.71, 2.55), "depth": (0.48, 0.71), "weight": (40.0, 240.0)},
}


def ratios(plan: Plan) -> dict[str, float]:
    return {**dict(zip(("width", "depth", "height"), plan.size)), "weight": plan.weight[0]}
