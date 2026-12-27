"""Boston ferns: a crown of long feather leaves that rise from the soil and arch over the pot. Pure Python, no mesh."""
import math
from dataclasses import dataclass

from core.mesh import add, cross, scale, sub
from core.vegetation.frond import bent

from ..growth import Frond, Growth, Potted, seeded_by
from ..potted.held import GOLDEN, TRIES, hang_of, line_clears, opening_of, over, tilted, toward
from ..potted.opening import Opening
from ..spec import PlantSpec
from ._bare import NO_ROOT

STEPS = 14


@dataclass(frozen=True)
class Variants:
    form: str           # mounded | weeping | upright
    crown: str          # full | open
    balance: str        # even | one_sided


def pick_variants(spec: PlantSpec) -> Variants:
    seeded = seeded_by(spec)
    return Variants(spec.form or seeded("form").pick(spec.species.forms), seeded("crown").pick(("full", "full", "open")),
                    seeded("balance").pick(("even", "one_sided")))


def _clears(frond: Frond, opening: Opening, hang: float) -> bool:
    """Its rib, and the ends of its pinnae on either side."""
    lines = [frond.line]
    for side in (-1.0, 1.0):
        edge = []
        for k, (p, up) in enumerate(zip(frond.line, frond.ups)):
            way = sub(frond.line[min(k + 1, STEPS)], frond.line[max(k - 1, 0)])
            edge.append(add(p, scale(cross(way, up), side * (frond.pinna + 0.003) / math.hypot(*way))) if k / STEPS > frond.bare else p)
        lines.append(tuple(edge))
    return all(line_clears(line, 0.012, opening, hang) for line in lines)


def grow(spec: PlantSpec) -> Growth:
    seeded, species, v, opening = seeded_by(spec), spec.species, pick_variants(spec), opening_of(spec)
    fronds: list[Frond] = []
    hang = hang_of(spec, opening)
    for c, (middle, half) in enumerate(opening.cells()):
        dice = seeded("plant", c)
        long = min(max(dice.draw(species.frond) * 2 * half, species.length[0]), species.length[1])
        count = round(dice.draw(species.fronds) * (0.62 if v.crown == "open" else 1.0) * (0.8 + 0.3 * min(1.0, half / 0.17)))
        turn, light, pinna = dice.draw((0.0, 6.2832)), dice.draw((0.0, 6.2832)), dice.draw(species.pinna) * min(1.0, 0.6 + 0.8 * long)
        for k in range(count):
            own, young = seeded("frond", c, k), (k + 0.5) / count           # the outer, old ones first
            way = turn + GOLDEN * k + own.draw((-0.2, 0.2))
            lop = 1.0 + (0.22 * math.cos(way - light) if v.balance == "one_sided" else 0.0)
            length = long * lop * own.draw((0.72, 1.0)) * (1.0 - 0.32 * young)
            rise = {"mounded": 0.62, "weeping": 0.75, "upright": 1.0}[v.form] + 0.62 * young + own.draw((-0.16, 0.16))
            sag = {"mounded": 2.7, "weeping": 4.2, "upright": 1.0}[v.form] * own.draw((0.75, 1.2)) * (1.0 - 0.35 * young)
            near, askew, bow = 0.55 * half * (1.0 - 0.8 * young), own.draw((-0.5, 0.5)), own.draw((-0.35, 0.35))
            bare = max(0.14, (opening.brim + 0.016) / length)       # no pinna among the rim
            foot = (middle + near * math.cos(way), near * math.sin(way), -0.004)
            tone, ripple = 0.2 + 0.5 * young + own.draw((-0.15, 0.3)), own.draw((0.1, 0.3))
            # held higher until it clears the pot, and stiffer where that is not enough
            for limp, more in ((limp, j / (TRIES - 1)) for limp in (1.0, 0.45) for j in range(TRIES)):
                on = toward(way, min(1.5, rise + more * (1.5 - min(rise, 1.5))))
                line, ups = bent(foot, on, tilted(on, over(on), askew), length, STEPS, limp * sag * (1.0 + 0.25 * more), 0.5 + 1.1 * more, bow)
                frond = Frond(line, ups, length, pinna * (0.75 + 0.25 * length / long), max(8, round((1.0 - bare) * length / species.pitch)), bare,
                              ripple, min(1.0, max(0.0, tone)))
                if _clears(frond, opening, hang):
                    fronds.append(frond)
                    break
    return Growth(v, NO_ROOT, 0.0, (), (), potted=Potted(opening, fronds=tuple(fronds)))
