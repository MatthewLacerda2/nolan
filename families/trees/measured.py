"""A tree's sizes beside those of measured trees, and the spans they are held to (REFERENCES.md).
Pure Python.

The first three compare a size with its species' regression on the trunk's diameter: the logarithm
of one over the other, in units of the regression's own error. Two of them hold 95 trees in 100.
"""
import math

from core.vegetation.leaf import SHAPES
from core.vegetation.seasons import MOST_FALLEN

from .plan import Plan
from .spec import TreeSpec

COMMON = {"height for its trunk": (-2.0, 2.0), "crown width for its trunk": (-2.0, 2.0),
          "crown length for its trunk": (-2.0, 2.0), "clear height": (2.4, 6.0)}
AREA = "leaf area over the crown's ground"
SPANS: dict[str, dict[str, tuple[float, float]]] = {
    "london_plane": {**COMMON, AREA: (1.3, 2.6)},
    "honey_locust": {**COMMON, AREA: (0.7, 2.4)},
    "pin_oak": {**COMMON, AREA: (1.3, 2.6)},
    "ginkgo": {**COMMON, "clear height": (2.1, 5.0), AREA: (0.9, 2.8)},
    "american_elm": {**COMMON, "clear height": (2.4, 7.0), AREA: (1.3, 2.6)},
}
# under an open-grown crown, where no one has pruned for traffic
PARK_CLEAR = {"london_plane": (1.2, 4.0), "honey_locust": (1.2, 3.8), "pin_oak": (0.2, 1.9), "ginkgo": (0.9, 3.4),
              "american_elm": (1.3, 5.0)}


def spans(spec: TreeSpec) -> dict[str, tuple[float, float]]:
    """What a tree of this spec is held to."""
    held = dict(SPANS[spec.kind])
    if spec.site == "park":
        held["clear height"] = PARK_CLEAR[spec.kind]
    if spec.season == "autumn":
        held[AREA] = ((1.0 - MOST_FALLEN) * held[AREA][0], held[AREA][1])
    return held


def ratios(plan: Plan) -> dict[str, float]:
    d, species = plan.dims, plan.spec.species

    def off(size, value: float) -> float:
        return (math.log(value) - math.log(size.at(d.trunk_diameter))) / size.spread
    found = {"height for its trunk": off(species.height, d.height),
             "crown width for its trunk": off(species.crown_width, d.crown_width),
             "crown length for its trunk": off(species.crown_length, d.height - d.crown_base),
             "clear height": d.crown_base}
    if plan.leaves:
        ground = math.pi * d.crown_width ** 2 / 4
        found[AREA] = (
            SHAPES[species.leaf].area * sum(leaf.width ** 2 for leaf in plan.leaves) / ground)
    return found
