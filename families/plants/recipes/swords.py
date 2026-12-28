"""Snake plants: clumps of stiff leaves straight from the soil, tall swords, a low nest or round spears. Pure Python, no mesh."""
import math
from dataclasses import dataclass

from core.mesh import add

from ..growth import Growth, Potted, seeded_by
from ..potted.broad import Broad, broad
from ..potted.held import GOLDEN, opening_of, over, raised, round_spots, tilted, toward
from ..spec import PlantSpec
from ._bare import NO_ROOT


@dataclass(frozen=True)
class Variants:
    form: str           # sword | nest | spear
    crowd: str          # full | sparse
    heights: str        # even | stepped: one clump much over the rest | mixed


def pick_variants(spec: PlantSpec) -> Variants:
    seeded = seeded_by(spec)
    return Variants(spec.form or seeded("form").pick(spec.species.forms), seeded("crowd").pick(("full", "full", "sparse")),
                    seeded("heights").pick(("even", "stepped", "mixed")))


def grow(spec: PlantSpec) -> Growth:
    seeded, species, v, opening = seeded_by(spec), spec.species, pick_variants(spec), opening_of(spec)
    nest, spear = v.form == "nest", v.form == "spear"
    leaves: list[Broad] = []
    for c, (middle, half) in enumerate(opening.cells()):
        dice = seeded("plant", c)
        turn, tall, crowd = dice.draw((0.0, 6.2832)), dice.draw(species.tall[v.form][0]) * 2 * half, dice.share()
        least, most = species.tall[v.form][1]
        tall = min(max(tall, least), most)
        clumps = max(1, round((0.8 if v.crowd == "sparse" else 1.6) * (0.75 + 0.5 * crowd) * (half / (0.07 if nest else 0.048)) ** 1.5))
        clumps = min(clumps, 6 if nest else 16)
        for k, (way, out) in enumerate(round_spots(clumps, turn)):
            own = seeded("clump", c, k)
            count = round(own.draw(species.leaves[v.form]))
            lo, hi = {"even": (0.85, 1.0), "stepped": (1.0, 1.0) if k == 0 else (0.4, 0.68), "mixed": (0.85, 1.0) if k == 0 else (0.5, 1.0)}[v.heights]
            high = tall * own.draw((lo, hi))
            spun, reach = own.draw((0.0, 6.2832)), (0.4 if nest else 0.62) * half * out
            spot = (middle + reach * math.cos(way), reach * math.sin(way), 0.0)
            for j in range(count):
                leaf = seeded("leaf", c, k, j)
                age = (j + 0.5) / count                 # the outer ones first
                stray = leaf.draw((-0.5, 0.5))
                side = spun + (GOLDEN * j + 0.2 * stray if nest or spear else math.pi * j + stray)
                length = high * (leaf.draw((0.72, 1.0)) * (1.0 - 0.45 * age ** 2 if nest else 0.55 + 0.45 * math.sin(math.pi * (0.2 + 0.65 * age))))
                width = leaf.draw(species.leaf_width[v.form]) * min(1.0, 0.55 + length / (0.18 if nest else 0.6))
                lean = (1.15 - 0.95 * age if nest else 0.17 - 0.1 * age + 0.16 * out) * leaf.draw((0.75, 1.15))
                foot = add(spot, (0.012 * (1.2 - age) * math.cos(side), 0.012 * (1.2 - age) * math.sin(side), -0.004))
                twist, turned, bow = leaf.draw((-1.1, 1.1)), leaf.draw((-0.35, 0.35)), leaf.draw((-0.25, 0.12))
                wave, phase, tone = leaf.draw((0.03, 0.14)), leaf.draw((0.0, 6.2832)), leaf.draw((0.15, 1.0))

                def made(up: float) -> Broad:
                    on = toward(side, math.pi / 2 - lean * (1.0 - up))
                    return broad("sword", foot, on, tilted(on, over(on), turned), length, width, arch=(-0.7 if nest else 1.0) * abs(bow) if nest else bow,
                                 twist=0.3 * twist if nest else twist, fold=0.12 if spear else 0.42 if nest else 0.34, wave=0.0 if spear else wave,
                                 phase=phase, tone=tone, steps=10, plump=0.62 if spear else 0.0)
                got = raised(made, opening, 0.0)
                if got:
                    leaves.append(got)
    return Growth(v, NO_ROOT, 0.0, (), (), potted=Potted(opening, tuple(leaves)))
