"""A tree's sizes beside those of measured trees, and the spans they are held to (REFERENCES.md).
Pure Python.

The first three compare a size with its species' regression on the trunk's diameter: the logarithm
of one over the other, in units of the regression's own error. Two of them hold 95 trees in 100.
"""
import math

from .kinds import KINDS
from .leaf import BLADE
from .plan import Plan

SPANS: dict[str, dict[str, tuple[float, float]]] = {
    "london_plane": {
        "height for its trunk": (-2.0, 2.0),
        "crown width for its trunk": (-2.0, 2.0),
        "crown length for its trunk": (-2.0, 2.0),
        "clear height": (2.4, 6.0),
        "leaf area over the crown's ground": (1.9, 2.6),
    },
}


def ratios(plan: Plan) -> dict[str, float]:
    d, species = plan.dims, KINDS[plan.spec.kind]

    def off(size, value: float) -> float:
        return (math.log(value) - math.log(size.at(d.trunk_diameter))) / size.spread
    found = {"height for its trunk": off(species.height, d.height),
             "crown width for its trunk": off(species.crown_width, d.crown_width),
             "crown length for its trunk": off(species.crown_length, d.height - d.crown_base),
             "clear height": d.crown_base}
    if plan.leaves:
        ground = math.pi * d.crown_width ** 2 / 4
        found["leaf area over the crown's ground"] = (
            sum(BLADE * leaf.width ** 2 for leaf in plan.leaves) / ground)
    return found
