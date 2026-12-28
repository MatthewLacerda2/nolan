"""A plant's sizes beside those of real ones, and the spans they are held to (REFERENCES.md). Pure Python."""
import math

from core.vegetation.seasons import MOST_FALLEN

from .climbing.kinds import Climbing
from .kinds import Loose
from .plan import Plan
from .potted.kinds import Potted
from .shapes import SHAPES
from .spec import PlantSpec

HEIGHT, SPREAD, SLENDER = "height", "spread", "height for its spread"
COVER = "leaf area over its ground"         # of one that is not clipped
LEAVES, LEAF = "leaves", "the longest leaf"      # of a potted one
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
    "snake_plant": {HEIGHT: (0.05, 1.2), SPREAD: (0.05, 2.0), LEAVES: (3, 400), LEAF: (0.09, 1.2)},
    "monstera": {HEIGHT: (0.3, 2.0), SPREAD: (0.3, 3.2), LEAVES: (6, 100), LEAF: (0.15, 0.6)},
    "rubber_plant": {HEIGHT: (0.4, 2.6), SPREAD: (0.2, 2.6), LEAVES: (8, 700), LEAF: (0.1, 0.35)},
    "boston_fern": {HEIGHT: (0.1, 1.1), SPREAD: (0.12, 3.0), LEAVES: (15, 800), LEAF: (0.2, 1.5)},
    "echeveria": {HEIGHT: (0.007, 0.16), SPREAD: (0.015, 1.4), LEAVES: (18, 8000), LEAF: (0.01, 0.13)},
    "olive": {HEIGHT: (0.5, 2.2), SPREAD: (0.25, 2.2)},
    "fiddle_leaf_fig": {HEIGHT: (0.45, 2.7), SPREAD: (0.25, 2.8), LEAVES: (6, 700), LEAF: (0.12, 0.45)},
    "cut_flowers": {HEIGHT: (0.05, 0.66), SPREAD: (0.01, 0.9)},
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
    if isinstance(plan.spec.species, Potted):
        potted = plan.growth.potted
        blades = [leaf.length for leaf in (*potted.leaves, *potted.fronds)]
        found |= {LEAVES: len(blades), LEAF: max(blades, default=0.0)}
    elif plan.growth.climb:
        area = sum(SHAPES[part.shape].area * leaf.width ** 2 for part in plan.growth.foliage for leaf in part.pieces)
        found[LAYERS] = area / (max(1, sum(z > plan.growth.climb.bare for _, z in plan.growth.climb.taken)) * PACKED * plan.spec.species.apart ** 2)
    elif plan.growth.foliage and not plan.growth.outline:
        area = sum(SHAPES[part.shape].area * leaf.width ** 2 for part in plan.growth.foliage for leaf in part.pieces)
        found[COVER] = area / (math.pi * dims.spread ** 2 / 4)
    return found
