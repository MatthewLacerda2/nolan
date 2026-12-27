"""Echeverias: thick leaves in a tight spiral, one rosette, one with its offsets, or a potful of several sizes. Pure Python, no mesh."""
import math
from dataclasses import dataclass

from core.streams import Streams

from ..growth import Growth, Potted, seeded_by
from ..potted.broad import Broad, broad
from ..potted.held import GOLDEN, opening_of, over, raised, tilted, toward
from ..potted.opening import KEEP
from ..spec import PlantSpec
from ._bare import NO_ROOT

PLACES = 60             # tried for each rosette of a cluster
LEAST = 0.013           # the smallest rosette's radius, m
Round = tuple[float, float, float]      # where a rosette stands, and its radius


@dataclass(frozen=True)
class Variants:
    form: str           # single | offsets | cluster
    habit: str          # cupped | flat | open: how far the leaves stand up
    leaf: str           # broad | narrow


def pick_variants(spec: PlantSpec) -> Variants:
    seeded = seeded_by(spec)
    return Variants(spec.form or seeded("form").pick(spec.species.forms), seeded("habit").pick(("cupped", "flat", "open")),
                    seeded("leaf shape").pick(("broad", "narrow")))


def _rounds(v: Variants, c: int, half: float, largest: float, seeded: Streams) -> list[Round]:
    """Rosettes side by side in a round of radius `half`: a wide one takes more than a rosette grows to cover."""
    dice, room = seeded("plant", c), half - KEEP - 0.003
    span = {"single": (0.84, 0.97), "offsets": (0.6, 0.76), "cluster": (0.48, 0.64)}[v.form]
    main = max(LEAST, min(room * dice.draw(span), largest * dice.draw((0.8, 1.0))))
    off, way = (room - main) * dice.draw((0.0, 0.0) if v.form == "single" else (0.4, 1.0)), dice.draw((0.0, 6.2832))
    out = [(off * math.cos(way), off * math.sin(way), main)]
    if v.form == "single" and main > 0.6 * room:
        return out
    small = (0.34, 0.6) if v.form == "offsets" else (0.45, 0.98)
    for k in range(6 + min(34, round(7 * (room / main) ** 2))):
        own = seeded("rosette", c, k)
        radius = max(LEAST, main * own.draw(small))
        spots = []
        for _ in range(PLACES):
            far, way = (room - radius) * own.share() ** 0.42, own.draw((0.0, 6.2832))
            x, y = far * math.cos(way), far * math.sin(way)
            if all(math.hypot(x - a, y - b) > 0.86 * (radius + r) for a, b, r in out):
                spots.append((x, y, radius))
        if spots:           # a plant's offsets stand round it; a potful is spread
            out.append(min(spots, key=lambda spot: math.dist(spot[:2], out[0][:2])) if v.form == "offsets" else spots[0])
    return out


def grow(spec: PlantSpec) -> Growth:
    seeded, species, v, opening = seeded_by(spec), spec.species, pick_variants(spec), opening_of(spec)
    leaves: list[Broad] = []
    for c, (middle, half) in enumerate(opening.cells()):
        for k, (x, y, radius) in enumerate(_rounds(v, c, half - opening.inward, species.largest, seeded)):
            dice = seeded("spiral", c, k)
            count = round(dice.draw(species.leaves) * (0.62 + 0.38 * min(1.0, radius / 0.05)))
            turn, broadness = dice.draw((0.0, 6.2832)), dice.draw(species.broad) * (0.82 if v.leaf == "narrow" else 1.15)
            flat = {"cupped": 0.42, "flat": 0.12, "open": 0.25}[v.habit]
            for j in range(count):
                own, young = seeded("leaf", c, k, j), j / count
                way = turn + GOLDEN * j + own.draw((-0.06, 0.06))
                length = radius * (1.0 - 0.74 * young ** 1.15) * own.draw((0.93, 1.0)) / math.cos(flat * 0.6)
                rise = flat + (1.42 - flat) * young ** 1.1 + own.draw((-0.05, 0.05))
                high, askew, tone = 0.004 + 0.26 * radius * young, own.draw((-0.12, 0.12)), 0.3 + 0.4 * (1.0 - young) + own.draw((-0.15, 0.25))

                def made(up: float) -> Broad:
                    on = toward(way, rise + up * max(0.0, 1.3 - rise))
                    foot = (middle + x + 0.04 * radius * math.cos(way), y + 0.04 * radius * math.sin(way), high)
                    return broad("spatula", foot, on, tilted(on, over(on), askew), length, broadness * length * (1.0 + 0.25 * young), arch=0.35 + 0.3 * flat,
                                 fold=0.16, curl=-0.1, tone=min(1.0, max(0.0, tone)), plump=0.17, steps=6)
                leaf = raised(made, opening, 0.0)
                if leaf:
                    leaves.append(leaf)
    return Growth(v, NO_ROOT, 0.0, (), (), potted=Potted(opening, tuple(leaves)))
