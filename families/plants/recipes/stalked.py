"""Monsteras: large cut leaves on long stalks, from short stems in the soil, one leaning stem or a stem up a pole. Pure Python, no mesh.

The leaves of a plant are of every age: the first are low, large and lie flat, the last stand up, smaller and paler, and a small leaf
is hardly cut.
"""
import math
from dataclasses import dataclass

from core.mesh import Vec3, add, scale
from core.streams import Stream, Streams
from core.vegetation.branches import STEM, Branch, crossing
from core.vegetation.frond import bent

from ..growth import Growth, Potted, seeded_by
from ..kinds import Species
from ..potted.broad import OUTLINES, Broad, Stalk, broad
from ..potted.held import GOLDEN, hang_of, opening_of, over, raised, round_spots, tilted, toward
from ..spec import PlantSpec
from ._bare import STEM_ROOT

STEM_WIDE = 0.011       # a stem's radius, m
POLE = 0.02             # and a pole's
UNCUT = 0.15            # a leaf shorter than this is whole, m


@dataclass(frozen=True)
class Variants:
    form: str           # bushy | spreading | pole
    balance: str        # even | one_sided
    age: str            # young: few cuts, no holes | grown


def pick_variants(spec: PlantSpec) -> Variants:
    seeded = seeded_by(spec)
    form = spec.form or seeded("form").pick(spec.species.forms)
    return Variants(form, seeded("balance").pick(("even", "even", "one_sided")), seeded("age").pick(("grown", "grown", "young")))


def _stem(points: tuple[Vec3, ...], wide: float, taper: float, place: tuple[int, ...]) -> Branch:
    last = len(points) - 1
    return Branch(STEM, -1, 0, points, tuple(wide * (1.0 - taper * k / last) for k in range(last + 1)), place)


def _stems(v: Variants, c: int, middle: float, half: float, taken: list[Branch], reach: float, turn: float, seeded: Streams) -> list[Branch]:
    """What the leaves grow on, and first the pole where there is one."""
    if v.form == "pole":
        high = 0.78 * reach
        pole = _stem((*((middle, 0.0, high * k / 8) for k in range(9)), (middle, 0.0, high + 0.002)), POLE, 0.0, (c, 0))
        off = POLE + STEM_WIDE + 0.003
        x, y = middle + off * math.cos(turn), off * math.sin(turn)
        return [pole, _stem(tuple((x, y, 0.96 * high * k / 12) for k in range(13)), STEM_WIDE, 0.4, (c, 1))]
    out = []
    for k, (way, far) in enumerate(round_spots(1 if v.form == "spreading" else 2 + (half > 0.14), turn)):
        own = seeded("stem", c, k)
        long, lean = own.share(), own.draw((0.25, 0.6))
        long = (0.24 + 0.18 * long) * reach if v.form == "spreading" else 0.1 + 0.06 * long
        start = (middle + 0.42 * half * far * math.cos(way), 0.42 * half * far * math.sin(way), 0.0)
        on = toward(way, math.pi / 2 - (lean if v.form == "spreading" else 0.5 * lean))
        points = bent(start, on, over(on), max(long, 0.1), 6, -0.35 if v.form == "spreading" else 0.0)[0]
        stem = _stem(points, STEM_WIDE * (0.8 + 0.5 * half / 0.2), 0.3, (c, k))
        if all(crossing(stem, other, 0.03) <= 0.0 for other in (*taken, *out)):
            out.append(stem)
    return out


def _cuts(length: float, v: Variants, leaf: Stream) -> tuple[tuple, tuple]:
    """Where a leaf is cut, and where it has holes, past each of its lobes and on either side."""
    lobes, last = OUTLINES["monstera"].veins, len(OUTLINES["monstera"].across) - 1
    grown = min(1.0, max(0.0, (length - UNCUT) / 0.11)) * (0.62 if v.age == "young" else 1.0)
    cuts, holes = [], []
    for k in range(1, lobes):
        both = []
        for _ in range(2):
            much, hole = leaf.share(), leaf.share()
            near = 0.35 if k == 1 else 0.6 if k == lobes - 1 else 1.0       # by the stalk and the tip it is hardly cut
            at = last - round(4.9 * grown * near * (0.55 + 0.6 * much))
            both.append((min(last, max(3, at)), int(grown > 0.75 and at > 3 and 1 < k < lobes - 1 and hole < 0.4)))
        cuts.append(tuple(cut for cut, _ in both))
        holes.append(tuple(hole for _, hole in both))
    return tuple(cuts), tuple(holes)


def grow(spec: PlantSpec) -> Growth:
    seeded, species, v, opening = seeded_by(spec), spec.species, pick_variants(spec), opening_of(spec)
    branches: list[Branch] = []
    leaves: list[Broad] = []
    for c, (middle, half) in enumerate(opening.cells()):
        dice = seeded("plant", c)
        reach = min(max(dice.draw(species.tall) * 2 * half, species.reach[0]), species.reach[1])
        count = round(dice.draw(species.leaves) * (0.75 + 0.35 * min(1.0, half / 0.2)))
        toward_light, spun = dice.draw((0.0, 6.2832)), dice.draw((0.0, 6.2832))
        stems = _stems(v, c, middle, half, branches, reach, dice.draw((0.0, 6.2832)), seeded)
        first = len(branches)
        branches += stems
        bearing = [first + k for k in range(len(stems))][v.form == "pole":]
        largest = min(max(0.37 * reach, species.blade[0]), species.blade[1])
        for k in range(count):
            leaves += _leaf(spec, v, species, seeded, (c, k), (k + 0.5) / count, bearing[k % len(bearing)], branches, reach, largest,
                            spun, toward_light, opening)
    return Growth(v, STEM_ROOT, 0.03, tuple(branches), (), potted=Potted(opening, tuple(leaves)))


def _leaf(spec: PlantSpec, v: Variants, species: Species, seeded: Streams, place: tuple[int, int], young: float, index: int, branches: list[Branch],
          reach: float, largest: float, spun: float, light: float, opening) -> list[Broad]:
    """One leaf, `young` 0 for the oldest to 1; none where it has no room."""
    dice, stem = seeded("leaf", *place), branches[index]
    way = spun + GOLDEN * place[1] + dice.draw((-0.3, 0.3))
    if v.balance == "one_sided" or v.form == "spreading":
        off = (way - light + math.pi) % (2.0 * math.pi) - math.pi
        way = light + 0.62 * off
    along = young if v.form == "pole" else 0.35 + 0.65 * young
    at = min(int(along * (len(stem.points) - 1)), len(stem.points) - 2)
    t = along * (len(stem.points) - 1) - at
    foot = add(scale(stem.points[at], 1.0 - t), scale(stem.points[at + 1], t))
    length = largest * (0.62 + 0.42 * math.sin(math.pi * (0.22 + 0.62 * young))) * dice.draw((0.76, 1.0))
    stalk = (0.3 if v.form == "pole" else 0.62) * reach * dice.draw((0.72, 1.08)) * (0.78 + 0.22 * young if v.form != "pole" else 1.0 - 0.35 * young)
    rise = (0.35 + 0.35 * young if v.form == "pole" else 0.72 + 0.62 * young) + dice.draw((-0.16, 0.16))
    pitch, turned, sag = dice.draw((-1.05, -0.4)) + 0.35 * young, dice.draw((-0.4, 0.4)), dice.draw((0.35, 0.9))
    twist, turn, fold = dice.draw((-0.3, 0.3)), dice.draw((-0.25, 0.25)), dice.draw((0.08, 0.32)) + 0.15 * young
    curl, wave, phase, tone = dice.draw((0.05, 0.22)), dice.draw((0.02, 0.07)), dice.draw((0.0, 6.2832)), 0.25 + 0.5 * young + dice.draw((-0.2, 0.25))
    askew = dice.draw((-0.45, 0.45))
    cuts, holes = _cuts(length, v, seeded("leaf cuts", *place))

    def made(up: float) -> Broad:
        on = toward(way, min(1.5, rise + up * (1.45 - rise)))
        points, _ = bent(foot, on, over(on), stalk, 7, 0.45 * (1.0 - up))
        half = 0.0028 + 0.0075 * length
        down = toward(way + askew, pitch * (1.0 - up))
        return broad("monstera", points[-1], down, tilted(down, over(down), turned), length, species.broad * length, carrier=index,
                     stalk=Stalk(points, tuple(half * (1.0 - 0.035 * k) for k in range(8))), sag=sag, twist=twist, turn=turn, fold=fold, curl=curl,
                     wave=wave, phase=phase, tone=min(1.0, max(0.0, tone)), cuts=cuts, holes=holes)
    leaf = raised(made, opening, hang_of(spec, opening))
    return [leaf] if leaf else []
