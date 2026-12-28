"""Cut flowers in a vase: stems that meet in it and lean out over its mouth to a dome of tulips, roses, daisies and eucalyptus, of
one sort or mixed. Pure Python, no mesh.

The stems go down side by side, each on a line of its own from the middle out, so that none crosses another, and inside what a
vase's opening, neck and depth say of its inside.
"""
import math
from dataclasses import dataclass

from core.mesh import Vec3, add, cross, norm, scale, sub
from core.streams import Streams
from core.vegetation.frond import bent

from ..growth import Disc, Growth, Potted, seeded_by
from ..potted.broad import Broad, Stalk, broad
from ..potted.held import clears, opening_of, over, round_spots, toward
from ..potted.opening import OVER, Opening
from ..spec import PlantSpec
from ._bare import NO_ROOT

FLOWERS = ("tulip", "rose", "daisy")
SORTS = {"tulips": "tulip", "roses": "rose", "daisies": "daisy", "eucalyptus": "eucalyptus"}
STEM = {"tulip": 0.0033, "rose": 0.003, "daisy": 0.0026, "eucalyptus": 0.0022}      # a stem's radius, m
WIDE = {"tulip": 0.024, "rose": 0.034, "daisy": 0.042, "eucalyptus": 0.03}          # the room a flower takes, m
TAPER = (0.82, 0.5)     # a vase without a neck is at least so wide inside, of its opening: at its mouth, and by its floor
CLEAR = 0.0012          # between a stem and the wall, m
LEAST = 0.08            # a flower's stem reaches so far out of the vase, or its petals would lie on the rim, m
LOWEST = (0.72, 0.88)   # how far down a stem ends, of the depth
DEEP = (0.09, 0.32)     # a vase nobody gave the depth of, m


@dataclass(frozen=True)
class Variants:
    form: str           # tulips | roses | daisies | eucalyptus | mixed
    sorts: tuple[str, ...]
    shape: str          # dome | loose: of many heights | one_sided
    fill: str           # full | few


def pick_variants(spec: PlantSpec) -> Variants:
    seeded = seeded_by(spec)
    form = spec.form or seeded("form").pick(spec.species.forms)
    sorts = (SORTS[form],) if form in SORTS else seeded("sorts").pick(
        (FLOWERS, ("rose", "daisy"), ("tulip", "rose"), ("tulip", "daisy"), ("rose", "eucalyptus"), ("daisy", "eucalyptus"), ("tulip", "eucalyptus"),
         (*FLOWERS, "eucalyptus"), ("rose", "daisy", "eucalyptus")))
    return Variants(form, sorts, seeded("shape").pick(("dome", "loose", "one_sided")), seeded("fill").pick(("full", "full", "few")))


def inside_of(spec: PlantSpec, opening: Opening, depth: float) -> tuple[tuple[float, float], ...]:
    """(how far under the mouth, how wide the inside surely is there / 2), from the mouth to the floor. It narrows fast to a
    neck, as a trumpet does, and is as wide as the neck under it at least, but for what any vase narrows to its floor."""
    half, out = opening.width / 2, []
    for k in range(21):
        share = k / 20
        wide = half * (TAPER[0] + (TAPER[1] - TAPER[0]) * share)
        if spec.neck is not None:
            to_neck = min(1.0, share * depth / (depth - spec.neck_height))
            wide = min(wide, 0.97 * (spec.neck / 2 + (half - spec.neck / 2) * (1.0 - to_neck) ** 2.6))
        out.append((share * depth, wide))
    return tuple(out)


def grow(spec: PlantSpec) -> Growth:
    seeded, species, v, opening = seeded_by(spec), spec.species, pick_variants(spec), opening_of(spec)
    dice = seeded("bunch")
    deep, tall, many, turn, light = (dice.share() for _ in range(5))
    depth = spec.depth or min(DEEP[1], max(DEEP[0], opening.width * (1.7 + 1.3 * deep)))
    inside = inside_of(spec, opening, depth)
    high = min(max((species.over[0] + (species.over[1] - species.over[0]) * tall) * depth, species.height[0]), species.height[1])
    narrow = min(wide for down, wide in inside if down <= LOWEST[1] * depth)
    thin = min(1.0, 0.42 * (narrow - CLEAR) / max(STEM[s] for s in v.sorts))
    thick = max(STEM[s] for s in v.sorts) * thin
    # as many as stand side by side at the narrowest, and as the size of the bunch asks for
    fits = max(1, int(0.55 * ((narrow - CLEAR) / thick - 1.0) ** 2))
    wide = max(0.75 * opening.width, 0.42 * high)
    asked = (0.85 + 0.9 * many) * (wide / (1.15 * max(WIDE[s] for s in v.sorts))) ** 2 * (0.5 if v.fill == "few" else 1.0)
    count = max(1, min(fits, 26, round(asked)))
    room = max(WIDE[s] for s in v.sorts) * math.sqrt(count) * 0.98 if count > 1 else 0.0
    stalks, leaves, petals, discs = [], [], [], []
    for k, (way, out) in enumerate(round_spots(count, 6.2832 * turn)):
        own = seeded("stem", k)
        sort = v.sorts[k % len(v.sorts)]
        r, long = STEM[sort] * thin, own.draw((0.62, 1.12) if v.shape == "loose" else (0.9, 1.06))
        if v.shape == "one_sided":
            long *= 1.0 + 0.22 * math.cos(way - 6.2832 * light)
        end = depth * own.draw(LOWEST)
        under = [(down, out * (wide_ - r - CLEAR)) for down, wide_ in inside if down < end]
        points = [(far * math.cos(way), far * math.sin(way), -down) for down, far in reversed(under)]
        rim = out * (inside[0][1] - r - CLEAR)
        points.append((rim * math.cos(way), rim * math.sin(way), OVER + r + 0.004))
        rise = high * long * (1.0 - 0.3 * out * out) - OVER
        lean = min(0.95, math.atan2(max(0.0, room * out - rim), rise))
        on = toward(way + own.draw((-0.12, 0.12)), math.pi / 2 - 0.75 * lean)
        line = bent(points[-1], on, over(on), max(LEAST, rise), 8, 0.0, turn=own.draw((-0.25, 0.25)), arch=-0.5 * lean)[0]
        points += line[1:]
        stalks.append(Stalk(tuple(points), (r,) * (len(points) - 1) + (0.85 * r,)))
        axis = norm(sub(points[-1], points[-2]))
        MAKERS[sort](points[-1], axis, seeded, k, petals, discs)
        LEAFING[sort](line, r, seeded, k, leaves, opening)
    return Growth(v, NO_ROOT, 0.0, (), (), potted=Potted(opening, tuple(leaves), (), tuple(stalks), tuple(petals), tuple(discs), inside=inside))


def _frame(axis: Vec3) -> tuple[Vec3, Vec3]:
    one = norm(cross(axis, (0.31, 0.95, 0.05)))
    return one, cross(axis, one)


def _petal(stem: int, outline: str, at: Vec3, axis: Vec3, way: float, open_: float, off: float, length: float, width: float, skin: str, **bend) -> Broad:
    """A petal of the flower on a `stem`, or a leaf held like one (-1), that starts `off` its flower's middle and points `open_` radians away from the axis, its upper side inward."""
    one, two = _frame(axis)
    side = add(scale(one, math.cos(way)), scale(two, math.sin(way)))
    on = add(scale(axis, math.cos(open_)), scale(side, math.sin(open_)))
    up = add(scale(axis, math.sin(open_)), scale(side, -math.cos(open_)))
    return broad(outline, add(at, scale(side, off)), on, up, length, width, carrier=stem, skin=skin, steps=6, **bend)


def _tulip(at: Vec3, axis: Vec3, seeded: Streams, place: int, petals: list, discs: list) -> None:
    dice = seeded("tulip", place)
    turn, length, blown = dice.draw((0.0, 6.2832)), dice.draw((0.046, 0.06)), dice.draw((0.0, 1.0)) ** 2
    for k in range(6):
        inner = k % 2
        petals.append(_petal(place, "tulip", at, axis, turn + math.pi / 3 * k, 1.12 - 0.1 * inner + 0.25 * blown, 0.0015, length * dice.draw((0.95, 1.05)),
                             0.74 * length, "tulip", arch=1.55 - 0.75 * blown, curl=-0.42, fold=0.12, tone=dice.draw((0.2, 0.9))))


def _rose(at: Vec3, axis: Vec3, seeded: Streams, place: int, petals: list, discs: list) -> None:
    dice = seeded("rose", place)
    turn, size, blown = dice.draw((0.0, 6.2832)), dice.draw((0.034, 0.043)), dice.draw((0.0, 1.0))
    rows = ((3, 0.12), (4, 0.3), (5, 0.52), (6, 0.8), (7, 1.12))
    for row, (count, open_) in enumerate(rows[:4 + (blown > 0.35)]):
        for k in range(count):
            t = row / 4
            petals.append(_petal(place, "rose", at, axis, turn + 2.0 * math.pi * k / count + 0.7 * row + dice.draw((-0.12, 0.12)), open_ * (0.5 + 0.42 * blown) + 0.2,
                                 0.0012 + 0.0022 * row, size * (0.86 + 0.16 * t) * dice.draw((0.95, 1.05)), size * (0.7 + 0.42 * t), "rose",
                                 arch=1.0 - 0.75 * t * (0.35 + 0.65 * blown), curl=-0.55 + 0.45 * t, wave=0.05, phase=dice.draw((0.0, 6.2832)),
                                 tone=min(1.0, 0.15 + 0.6 * t + dice.draw((0.0, 0.25)))))
    for k in range(5):
        petals.append(_petal(place, "lance", at, axis, turn + 1.2566 * k, 1.75, 0.002, 0.6 * size, 0.2 * size, "sepal", arch=-0.6, tone=0.4))


def _daisy(at: Vec3, axis: Vec3, seeded: Streams, place: int, petals: list, discs: list) -> None:
    dice = seeded("daisy", place)
    turn, size, count, flat = dice.draw((0.0, 6.2832)), dice.draw((0.034, 0.046)), round(dice.draw((15, 21))), dice.draw((1.12, 1.45))
    middle = 0.27 * size
    for row in range(2):
        for k in range(count):
            petals.append(_petal(place, "ray", add(at, scale(axis, 0.0012 * row)), axis, turn + 2.0 * math.pi * (k + 0.5 * row) / count, flat - 0.16 * row + dice.draw((-0.06, 0.06)),
                                 0.62 * middle, (size - 0.4 * middle) * (1.0 - 0.14 * row) * dice.draw((0.94, 1.04)), 5.2 * size / count, "daisy",
                                 arch=dice.draw((-0.35, 0.05)), curl=0.12, tone=dice.draw((0.3, 1.0))))
    discs.append(Disc(add(at, scale(axis, 0.001)), axis, middle, 0.55 * middle))


def _no_flower(at: Vec3, axis: Vec3, seeded: Streams, place: int, petals: list, discs: list) -> None:
    """A branch of leaves ends in its last pair."""


def _keep(leaf: Broad, leaves: list, opening: Opening) -> None:
    if clears(leaf, opening, 0.0):
        leaves.append(leaf)


def _tulip_leaves(line: tuple[Vec3, ...], r: float, seeded: Streams, place: int, leaves: list, opening: Opening) -> None:
    dice = seeded("tulip leaves", place)
    whole = math.dist(line[0], line[-1])
    for k in range(2):
        way, length, lean = dice.draw((0.0, 6.2832)), min(0.2, whole * dice.draw((0.55, 0.85))), dice.draw((0.18, 0.5))
        on = toward(way, math.pi / 2 - lean)
        _keep(broad("lance", line[1 + k], on, over(on), length, 0.034 * min(1.0, 0.4 + length / 0.2), sag=0.7, fold=0.55, twist=dice.draw((-0.7, 0.7)), curl=0.0,
                    wave=0.08, phase=dice.draw((0.0, 6.2832)), tone=dice.draw((0.3, 0.9))), leaves, opening)


def _rose_leaves(line: tuple[Vec3, ...], r: float, seeded: Streams, place: int, leaves: list, opening: Opening) -> None:
    """Two or three leaves of three leaflets."""
    dice = seeded("rose leaves", place)
    turn = dice.draw((0.0, 6.2832))
    for k, node in enumerate((2, 4, 6)):
        way, lift, size = turn + 2.4 * k + dice.draw((-0.3, 0.3)), dice.draw((0.2, 0.7)), dice.draw((0.038, 0.052))
        on = toward(way, lift)
        stalk = bent(line[node], on, over(on), 0.75 * size, 3, 0.2)[0]
        for side, long in ((0.0, 1.0), (1.05, 0.82), (-1.05, 0.82)):
            to = toward(way + side, lift - 0.35)
            foot = stalk[-1] if side == 0.0 else stalk[2]
            _keep(broad("round", foot, to, over(to), long * size, 0.62 * long * size, stalk=Stalk(stalk, (0.0009,) * 4) if side == 0.0 else None, sag=0.5,
                        fold=0.2, tone=dice.draw((0.2, 0.8)), skin="rose leaf"), leaves, opening)


def _no_leaves(line: tuple[Vec3, ...], r: float, seeded: Streams, place: int, leaves: list, opening: Opening) -> None:
    """A gerbera's stem is bare."""


def _coins(line: tuple[Vec3, ...], r: float, seeded: Streams, place: int, leaves: list, opening: Opening) -> None:
    """Round leaves in pairs, each pair turned a quarter from the last, smaller towards the end."""
    dice = seeded("eucalyptus leaves", place)
    whole = sum(map(math.dist, line, line[1:]))
    pairs, turn, wide = max(3, round(0.92 * whole / 0.021)), dice.draw((0.0, 6.2832)), dice.draw((0.034, 0.046))
    for k in range(pairs):
        share = 0.08 + 0.92 * (k + 1) / pairs
        at = min(int(share * (len(line) - 1)), len(line) - 2)
        foot = add(line[at], scale(sub(line[at + 1], line[at]), share * (len(line) - 1) - at))
        axis = norm(sub(line[at + 1], line[at]))
        size = wide * (1.0 - 0.62 * share ** 2) * dice.draw((0.88, 1.08))
        for side in (0.0, math.pi):
            leaf = _petal(-1, "round", foot, axis, turn + 1.5708 * k + side + dice.draw((-0.2, 0.2)), dice.draw((0.75, 1.25)), 0.0005, size, 0.98 * size, "eucalyptus",
                          sag=0.2, fold=0.1, curl=0.05, tone=0.35 + 0.35 * share + dice.draw((-0.2, 0.25)))
            _keep(leaf, leaves, opening)


MAKERS = {"tulip": _tulip, "rose": _rose, "daisy": _daisy, "eucalyptus": _no_flower}
LEAFING = {"tulip": _tulip_leaves, "rose": _rose_leaves, "daisy": _no_leaves, "eucalyptus": _coins}
