"""A loose flowering shrub: stems that rise from the ground side by side and arch out to a mound, broad leaves in pairs along
them, each pair turned a quarter from the last, and a domed flower head on the ends. Pure Python, no mesh.

The seasons take from the summer's plant and add nothing: in autumn some leaves are down, in winter all, and most of the heads.
"""
import math
from dataclasses import dataclass

from core.mesh import Vec3, add, cross, norm, scale, sub
from core.streams import Streams
from core.vegetation.branches import BRANCH, STEM, Branch, Root, Stems, crossing
from core.vegetation.foliage import thinned
from core.vegetation.leaf import Leaf, lowest
from core.vegetation.seasons import pick_autumn

from ..growth import Foliage, Growth, Head, seeded_by
from ..kinds import Loose
from ..shapes import SHAPES
from ..spec import PlantSpec

GOLDEN = math.pi * (3.0 - math.sqrt(5.0))
CLUMP = 0.12            # stems may touch under this height, m
OVER = 0.006            # the least a leaf is over the ground, m
BARE = 0.12             # of a stem's length without leaves, about
PATCH = 0.3             # the size of the parts of a bush whose leaves fall together, m
DRY_HEADS = 0.45        # the odds that a head is still there in winter
STRAY = (1.03, 1.1)     # how high a stray leader ends, of the highest of the rest


@dataclass(frozen=True)
class Variants:
    """What tells two loose bushes apart before their sizes."""
    form: str           # mounded | upright | open: a gap where stems are missing
    balance: str        # even | one_sided
    leader: str         # none | stray: a stem or two a little over the rest
    bloom: str          # full | scattered


@dataclass(frozen=True)
class Size:
    height: float
    spread: float


def pick_variants(spec: PlantSpec) -> Variants:
    seeded = seeded_by(spec)
    return Variants(spec.form or seeded("form").pick(spec.species.forms), seeded("balance").pick(("even", "one_sided")),
                    seeded("leader").pick(("none", "none", "stray")), seeded("bloom").pick(("full", "full", "scattered")))


def _curve(foot: Vec3, end: Vec3, bend: float, sway: Vec3) -> tuple[Vec3, ...]:
    """A stem's line: up first, then over to its end, a little crooked."""
    out = []
    for t in (j / 9 for j in range(10)):
        off = math.sin(2.0 * math.pi * t) * (1.0 - t)
        out.append((foot[0] + (end[0] - foot[0]) * t ** bend + off * sway[0], foot[1] + (end[1] - foot[1]) * t ** bend + off * sway[1],
                    end[2] * (1.22 * t - 0.22 * t * t)))
    return tuple(out)


def _stems(species: Loose, v: Variants, size: Size, seeded: Streams) -> list[Branch]:
    """The stems, spread evenly over the ground under the bush; one that would run through another is left out."""
    dice = seeded("clump")
    turn, toward, dense, gap = dice.draw((0.0, 6.2832)), dice.draw((0.0, 6.2832)), dice.draw(species.stems), dice.draw((0.45, 0.7))
    half = size.spread / 2
    count = max(9, round(dense * math.pi * half * half))
    drop = {"mounded": 0.42, "upright": 0.3, "open": 0.3}[v.form]
    lop = 0.24 if v.balance == "one_sided" else 0.05
    tall = {round(count * share) for share in (0.12, 0.45)[:1 + (gap > 0.6)]} if v.leader == "stray" else ()
    stems: list[Branch] = []
    for k in sorted(range(count), key=lambda k: k in tall):         # the stray ones last, to be over the rest
        own, out = seeded("stem", k), math.sqrt((k + 0.5) / count)
        way = turn + GOLDEN * k + own.draw((-0.2, 0.2))
        reach = 0.86 * half * out * (1.0 + lop * math.cos(way - toward)) * own.draw((0.88, 1.08))
        x, y = reach * math.cos(way), reach * math.sin(way)
        if v.form == "open" and math.hypot(x - gap * half * math.cos(toward + 2.2), y - gap * half * math.sin(toward + 2.2)) < 0.42 * half:
            continue
        high = (size.height - 0.08) * (1.0 - drop * out ** 2.4 - 0.12 * (out > 0.8 and k % 3 == 0) * (1.0 + drop)) * own.draw((0.84, 1.0))
        if k in tall:
            high = max(stem.points[-1][2] for stem in stems if stem.place[0] not in tall) * seeded("stray leader", k).draw(STRAY)
        near = 0.42 * reach + 0.02
        foot = (near * math.cos(way), near * math.sin(way), 0.0)
        sway = tuple(0.03 * own.draw((-1.0, 1.0)) for _ in range(2))
        thick = own.draw(species.stem) * (0.7 + 0.3 * high)
        line = _curve(foot, (x, y, high), own.draw((1.2, 1.9)), sway)
        stem = Branch(STEM, -1, 0, line, tuple(max(0.0028, thick * (1.0 - 0.066 * j)) for j in range(10)), (k,))
        if all(crossing(stem, other, CLUMP) <= 0.0 for other in stems):
            stems.append(stem)
    return stems


def _side_shoots(stems: list[Branch], seeded: Streams) -> list[Branch]:
    """One to three shoots from the upper half of each stem, to its outer sides."""
    solid, shoots = Stems(tuple(stems)), []
    for index, stem in enumerate(stems):
        out = math.atan2(stem.points[-1][1], stem.points[-1][0])
        for j, node in enumerate((4, 5, 6)):
            dice = seeded("side shoot", *stem.place, j)
            if dice.share() < 0.3:
                continue
            way = out + (1 if (j + stem.place[0]) % 2 else -1) * dice.draw((0.5, 1.5))
            long, start = dice.draw((0.18, 0.3)) * (0.55 + 0.45 * stem.points[-1][2]), stem.points[node]
            points = tuple(add(start, (0.75 * long * t * math.cos(way), 0.75 * long * t * math.sin(way), long * t ** 1.3))
                           for t in (0.0, 0.25, 0.5, 0.75, 1.0))
            r = min(0.0036, 0.8 * stem.radii[node])
            shoot = Branch(BRANCH, index, node, points, (r, r, 0.9 * r, 0.8 * r, 0.75 * r), (*stem.place, j))
            if not solid.hit(shoot):
                shoots.append(shoot)
    return shoots


def _pairs(index: int, branch: Branch, species: Loose, first: float, seeded: Streams, middle: float) -> list[Leaf]:
    """Leaves in pairs from `first` of a branch's length on; the last pair stands under its end."""
    dice, shape = seeded("leaves", branch.order, *branch.place), SHAPES[species.leaf]
    steps = [math.dist(p, q) for p, q in zip(branch.points, branch.points[1:])]
    whole, turn, out = sum(steps), dice.draw((0.0, math.pi)), []
    left = 0.012            # from the end back
    while left < (1.0 - first) * whole:
        gone, k = whole - left, 0
        while k < len(steps) - 1 and gone > steps[k]:
            gone -= steps[k]
            k += 1
        p, q = branch.points[k], branch.points[k + 1]
        axis = scale(sub(q, p), 1.0 / steps[k])
        foot = add(p, scale(axis, gone))
        one = norm(cross(axis, (0.31, 0.95, 0.05)))
        two = cross(axis, one)
        # the young ones at the end are smaller, the old ones at the foot too
        size = min(1.0, 0.68 + 1.6 * left) * (0.8 + 0.2 * min(1.0, 2.0 * foot[2]))
        for side in (0.0, math.pi):
            way = turn + side + dice.draw((-0.25, 0.25))
            beside = add(scale(one, math.cos(way)), scale(two, math.sin(way)))
            stalk = norm(add(beside, scale(axis, dice.draw((0.35, 0.8)))))
            width, long = size * dice.draw(species.leaf_width), dice.draw(species.petiole)
            along = norm(add(stalk, (0.0, 0.0, dice.draw((-0.75, -0.2)))))
            up = norm(add((0.35 * foot[0], 0.35 * foot[1], 1.0), (dice.draw((-0.3, 0.3)), dice.draw((-0.3, 0.3)), 0.0)))
            across = norm(cross(along, up))
            face = cross(across, along)
            tone = min(1.0, max(0.0, 0.12 + 0.6 * foot[2] / middle * 0.6 + 0.25 * min(1.0, math.hypot(foot[0], foot[1]) / middle)
                                + dice.draw((-0.12, 0.25)) - 0.25 * min(1.0, left / 0.6)))
            leaf = Leaf(index, foot, add(foot, scale(stalk, long)), along, face, width, tone)
            if lowest(leaf, shape.points) > OVER:
                out.append(leaf)
        turn += 0.5 * math.pi
        left += dice.draw(species.internode) * (0.45 if left < 0.03 else 1.0)
    return out


def _head(index: int, branch: Branch, species: Loose, seeded: Streams) -> Head:
    """A dome of florets on the end of a branch, the heavier for a thin one the more it nods."""
    dice = seeded("head", branch.order, *branch.place)
    radius = dice.draw(species.head) * (1.0 if branch.order == STEM else 0.85)
    rise, nod = radius * dice.draw((0.65, 0.95)), dice.draw((0.1, 0.5))
    end = branch.points[-1]
    axis = norm(add(norm(sub(end, branch.points[-2])), (nod * end[0], nod * end[1], 0.5)))
    one = norm(cross(axis, (0.31, 0.95, 0.05)))
    two = cross(axis, one)
    wide = dice.draw(species.floret)
    count = round(2.0 * math.pi * radius * (0.45 * radius + 0.8 * rise) / (0.42 * wide * wide))
    florets, turn = [], dice.draw((0.0, 6.2832))
    for k in range(count):
        # from the top of the dome to a little under its edge
        high = 1.0 - 1.22 * (k + 0.5) / count
        flat, way = math.sqrt(max(0.0, 1.0 - high * high)), turn + GOLDEN * k
        out = add(scale(one, flat * math.cos(way)), scale(two, flat * math.sin(way)))
        size = 1.0 + dice.draw((-0.1, 0.09)) + 0.05 * math.sin(3.0 * way + turn) * flat
        spot = add(add(end, scale(out, radius * size)), scale(axis, rise * high * size))
        face = norm(add(add(scale(out, 1.0 / radius), scale(axis, high / rise)), scale(add(one, two), dice.draw((-5.0, 5.0)))))
        along = norm(cross(face, add(one, scale(axis, dice.draw((-1.0, 1.0))))))
        florets.append(Leaf(index, end, spot, along, face, wide * dice.draw((0.85, 1.1)),
                            min(1.0, max(0.0, 0.45 + 0.3 * high + dice.draw((-0.35, 0.3))))))
    return Head(index, end, axis, radius, rise, tuple(florets))


def grow(spec: PlantSpec) -> Growth:
    seeded, species, v = seeded_by(spec), spec.species, pick_variants(spec)
    dice = seeded("size")
    spread = dice.draw(species.spread)
    lo, hi = species.slender
    lo, hi = {"upright": (0.5 * (lo + hi), hi)}.get(v.form, (lo, lo + 0.75 * (hi - lo)))
    size = Size(spread * dice.draw((lo, hi)), spread)
    stems = _stems(species, v, size, seeded)
    branches = (*stems, *_side_shoots(stems, seeded))
    middle = 0.5 * (size.height + size.spread / 2)
    leaves, heads = [], []
    for index, branch in enumerate(branches):
        stem = branch.order == STEM
        leaves += _pairs(index, branch, species, BARE if stem else 0.2, seeded, middle)
        if seeded("bears a head", branch.order, *branch.place).chance((0.9 if stem else 0.55) * (1.0 if v.bloom == "full" else 0.45)):
            heads.append(_head(index, branch, species, seeded))
    autumn = pick_autumn(seeded) if spec.season == "autumn" else None
    if autumn:
        leaves = thinned(tuple(leaves), autumn.fallen, autumn.salt, PATCH)
    elif spec.season == "winter":
        leaves = ()
        heads = [h for h in heads if seeded("dry head", branches[h.branch].order, *branches[h.branch].place).chance(DRY_HEADS)]
    foliage = (Foliage(species.leaf, tuple(leaves), "leaf"),) if leaves else ()
    return Growth(v, Root(0.3, 0.01, 0.03, 5, 0.2, 0.0), CLUMP, branches, foliage, tuple(heads), autumn=autumn)
