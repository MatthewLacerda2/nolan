"""A plant's sizes beside those of real ones, and the spans they are held to (REFERENCES.md). Pure Python."""
import math

from core.vegetation.seasons import MOST_FALLEN

from .climbing.kinds import Climbing
from .kinds import Loose
from .plan import Plan
from .shapes import SHAPES
from .spec import PlantSpec

HEIGHT, SPREAD, SLENDER = "height", "spread", "height for its spread"
COVER = "leaf area over its ground"         # of one that is not clipped
LAYERS = "leaf area over the wall it takes"     # of a climber
PACKED = 1.75           # the wall to each place of a climber's stems, of the square of their least distance
SPANS: dict[str, dict[str, tuple[float, float]]] = {
    "boxwood": {HEIGHT: (0.25, 1.65), SPREAD: (0.25, 2.6)},
    "yew": {HEIGHT: (0.42, 2.4), SPREAD: (0.45, 2.7)},
    "hydrangea": {HEIGHT: (0.5, 2.5), SPREAD: (0.6, 2.3), SLENDER: (0.55, 1.75), COVER: (1.6, 12.5)},
    "juniper": {HEIGHT: (0.12, 1.85), SPREAD: (0.8, 3.0), SLENDER: (0.08, 0.95), COVER: (1.2, 7.0)},
    "ivy": {HEIGHT: (0.15, 15.1), SPREAD: (0.01, 8.1), LAYERS: (0.6, 6.0)},
    "boston_ivy": {HEIGHT: (0.15, 15.1), SPREAD: (0.01, 8.1), LAYERS: (0.6, 5.0)},
    "bougainvillea": {HEIGHT: (0.15, 8.5), SPREAD: (0.01, 8.1), LAYERS: (0.6, 9.0)},
}


def spans(spec: PlantSpec) -> dict[str, tuple[float, float]]:
    """What a plant of this spec is held to."""
    held = dict(SPANS[spec.kind])
    if isinstance(spec.species, Climbing) and spec.species.autumn and spec.season != "summer":
        del held[LAYERS]
    if isinstance(spec.species, Loose) and spec.season != "summer":
        held.pop(COVER) if spec.season == "winter" else held.update({COVER: ((1.0 - MOST_FALLEN) * held[COVER][0], held[COVER][1])})
    return held


def ratios(plan: Plan) -> dict[str, float]:
    dims, found = plan.dims, {HEIGHT: plan.dims.height, SPREAD: plan.dims.spread}
    found[SLENDER] = dims.height / dims.spread
    if plan.growth.climb:
        area = sum(SHAPES[part.shape].area * leaf.width ** 2 for part in plan.growth.foliage for leaf in part.pieces)
        found[LAYERS] = area / (max(1, sum(z > plan.growth.climb.bare for _, z in plan.growth.climb.taken)) * PACKED * plan.spec.species.apart ** 2)
    elif plan.growth.foliage and not plan.growth.outline:
        area = sum(SHAPES[part.shape].area * leaf.width ** 2 for part in plan.growth.foliage for leaf in part.pieces)
        found[COVER] = area / (math.pi * dims.spread ** 2 / 4)
    return found
