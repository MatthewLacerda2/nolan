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
from ..potted.held import CLUMP, GOLDEN, hang_of, into, line_clears, opening_of, over, raised, round_spots, tilted, toward
from ..potted.opening import Opening
from ..spec import PlantSpec
from ._bare import STEM_ROOT

STEM_WIDE = 0.011       # a stem's radius, m
POLE = 0.02             # and a pole's
BESIDE = 0.003          # a stem and a stalk keep so far off a pole, m
TURNS = 8               # ways tried for a plant none of whose stems has room, each more upright and nearer its middle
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


def _stems(v: Variants, c: int, middle: float, half: float, taken: list[Branch], reach: float, turn: float, seeded: Streams, opening: Opening) -> list[Branch]:
    """What the leaves grow on, and first the pole where there is one: clear of the stems `taken` by the plants beside it, and of the pot.
    None where there is no room for any."""
    if v.form == "pole":
        high = 0.78 * reach
        pole = _stem((*((middle, 0.0, high * k / 8) for k in range(9)), (middle, 0.0, high + 0.002)), POLE, 0.0, (c, 0))
        off = POLE + STEM_WIDE + BESIDE
        x, y = middle + off * math.cos(turn), off * math.sin(turn)
        return [pole, _stem(tuple((x, y, 0.96 * high * k / 12) for k in range(13)), STEM_WIDE, 0.4, (c, 1))]
    ways = (_standing(v, c, middle, half, taken, reach, turn + 2.0 * math.pi * k / TURNS, 1.0 - k / (TURNS - 1), seeded, opening) for k in range(TURNS))
    return next(filter(None, ways), [])


def _standing(v: Variants, c: int, middle: float, half: float, taken: list[Branch], reach: float, turn: float, spread: float, seeded: Streams, opening: Opening) -> list[Branch]:
    """Those stems without a pole that have room, round the plant from `turn` on: as far apart and leaning as they grow, or `spread` as much."""
    out = []
    for k, (way, far) in enumerate(round_spots(1 if v.form == "spreading" else 2 + (half > 0.14), turn)):
        own = seeded("stem", c, k)
        long, lean = own.share(), spread * own.draw((0.25, 0.6))
        long = (0.24 + 0.18 * long) * reach if v.form == "spreading" else 0.1 + 0.06 * long
        off = spread * 0.42 * half * far
        start = (middle + off * math.cos(way), off * math.sin(way), 0.0)
        on = toward(way, math.pi / 2 - (lean if v.form == "spreading" else 0.5 * lean))
        points = bent(start, on, over(on), max(long, 0.1), 6, -0.35 if v.form == "spreading" else 0.0)[0]
        stem = _stem(points, STEM_WIDE * (0.8 + 0.5 * half / 0.2), 0.3, (c, k))
        if all(crossing(stem, other, CLUMP) <= 0.0 for other in (*taken, *out)) and line_clears(points, stem.radii[0], opening):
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
    poles: list[int] = []
    plants = []
    for c, (middle, half) in enumerate(opening.cells()):
        dice = seeded("plant", c)
        reach = min(max(dice.draw(species.tall) * 2 * half, species.reach[0]), species.reach[1])
        count = round(dice.draw(species.leaves) * (0.75 + 0.35 * min(1.0, half / 0.2)))
        toward_light, spun = dice.draw((0.0, 6.2832)), dice.draw((0.0, 6.2832))
        stems = _stems(v, c, middle, half, branches, reach, dice.draw((0.0, 6.2832)), seeded, opening)
        bearing = list(range(len(branches), len(branches) + len(stems)))
        branches += stems
        if v.form == "pole":
            poles.append(bearing.pop(0))
        plants.append((count if bearing else 0, bearing, reach, spun, toward_light))
    # the leaves last, as a stalk keeps off the poles of the plants beside it too
    for c, (count, bearing, reach, spun, toward_light) in enumerate(plants):
        largest = min(max(0.37 * reach, species.blade[0]), species.blade[1])
        for k in range(count):
            leaves += _leaf(spec, v, species, seeded, (c, k), (k + 0.5) / count, bearing[k % len(bearing)], branches, reach, largest,
                            spun, toward_light, opening, [branches[pole] for pole in poles])
    return Growth(v, STEM_ROOT, CLUMP, tuple(branches), (), potted=Potted(opening, tuple(leaves), poles=tuple(poles)))


def _round_pole(foot: Vec3, way: float, pole: Branch, half: float) -> tuple[float, float]:
    """(the azimuth in which a stalk `half` as thick sets out from a stem beside a pole, how far it turns on its way), to end up
    pointing `way`: one that would go through the pole sets out past its side and comes round it."""
    x, y = foot[0] - pole.points[0][0], foot[1] - pole.points[0][1]
    away = math.atan2(y, x)
    off = (way - away + math.pi) % (2.0 * math.pi) - math.pi            # 0 straight away from the pole, pi into it
    free = math.pi - math.asin(min(1.0, (pole.radii[0] + half + BESIDE) / math.hypot(x, y)))
    if abs(off) <= free:
        return way, 0.0
    return away + math.copysign(free, off), off - math.copysign(free, off)


def _leaf(spec: PlantSpec, v: Variants, species: Species, seeded: Streams, place: tuple[int, int], young: float, index: int, branches: list[Branch],
          reach: float, largest: float, spun: float, light: float, opening: Opening, poles: list[Branch]) -> list[Broad]:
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
    half = 0.0028 + 0.0075 * length
    out, bow = _round_pole(foot, way, poles[place[0]], half) if poles else (way, 0.0)

    def made(up: float) -> Broad:
        on = toward(out, min(1.5, rise + up * (1.45 - rise)))
        points, _ = bent(foot, on, over(on), stalk, 7, 0.45 * (1.0 - up), turn=bow * math.cos(rise))
        down = toward(way + askew, pitch * (1.0 - up))
        return broad("monstera", points[-1], down, tilted(down, over(down), turned), length, species.broad * length, carrier=index,
                     stalk=Stalk(points, tuple(half * (1.0 - 0.035 * k) for k in range(8))), sag=sag, twist=twist, turn=turn, fold=fold, curl=curl,
                     wave=wave, phase=phase, tone=min(1.0, max(0.0, tone)), cuts=cuts, holes=holes)
    leaf = raised(made, opening, hang_of(spec, opening), lambda leaf: into(leaf.stalk, poles) <= 0.0)
    return [leaf] if leaf else []
