"""A bed's sizes, by the names of the spans they are held to (`Kind.spans`, REFERENCES.md). Pure Python."""
from .plan import Plan


def ratios(plan: Plan) -> dict[str, float]:
    s, (x, y, z) = plan.sizes, plan.size
    return {"sleeping height": s.top, "height": z, "width": x, "length": y, "mattress thickness": s.mattress, "weight": plan.weight[0]}
