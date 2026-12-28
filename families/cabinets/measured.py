"""A cabinet's sizes, and the spans of measured ones they are held to (REFERENCES.md). Pure Python."""
from .plan import Plan

Span = tuple[float, float]

SPANS: dict[str, dict[str, Span]] = {       # over all, m and kg
    "bedside": {"height": (0.46, 0.80), "width": (0.38, 0.76), "depth": (0.33, 0.51), "weight": (4.0, 60.0)},
    "bookcase": {"height": (0.71, 2.25), "width": (0.53, 2.40), "depth": (0.25, 0.51), "weight": (8.0, 190.0)},
    "dresser": {"height": (0.71, 1.42), "width": (0.46, 1.88), "depth": (0.36, 0.60), "weight": (20.0, 170.0)},
    "filing vertical": {"height": (0.69, 1.60), "width": (0.37, 0.52), "depth": (0.58, 0.74), "weight": (18.0, 85.0)},
    "filing lateral": {"height": (0.68, 1.75), "width": (0.74, 1.56), "depth": (0.44, 0.54), "weight": (22.0, 160.0)},
    "filing mobile": {"height": (0.52, 0.61), "width": (0.37, 0.48), "depth": (0.45, 0.58), "weight": (10.0, 40.0)},
    "kitchen base": {"height": (0.87, 2.46), "width": (0.28, 4.90), "depth": (0.60, 0.70), "weight": (15.0, 700.0)},
    "kitchen both": {"height": (1.70, 2.46), "width": (0.30, 4.95), "depth": (0.60, 0.70), "weight": (20.0, 900.0)},
    "kitchen wall": {"height": (0.33, 1.08), "width": (0.20, 4.95), "depth": (0.23, 0.68), "weight": (1.0, 250.0)},
    "sideboard": {"height": (0.44, 2.18), "width": (0.82, 2.30), "depth": (0.35, 0.55), "weight": (22.0, 210.0)},
    "wardrobe": {"height": (1.73, 2.25), "width": (0.71, 2.55), "depth": (0.48, 0.71), "weight": (40.0, 240.0)},
}


def spans_of(plan: Plan) -> dict[str, Span]:
    """Those of its kind, or of its form where the forms of a kind differ that much."""
    return SPANS.get(f"{plan.spec.kind} {plan.variants.form}") or SPANS[plan.spec.kind]


def ratios(plan: Plan) -> dict[str, float]:
    return {**dict(zip(("width", "depth", "height"), plan.size)), "weight": plan.weight[0]}
