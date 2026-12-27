"""A low spreading conifer: long branches that leave one foot to every side, rise a little and lie out in layers, with shorter
ones to either side of them and flat sprays along all of it. Pure Python, no mesh.
"""
import math
from dataclasses import dataclass

from core.mesh import add, cross, dot, norm, scale, sub
from core.streams import Streams
from core.vegetation.branches import BRANCH, STEM, Branch, Root, Stems, crossing
from core.vegetation.leaf import Leaf, lowest

from ..growth import Foliage, Growth, seeded_by
from ..kinds import Spreading
from ..shapes import SHAPES
from ..spec import PlantSpec

GOLDEN = math.pi * (3.0 - math.sqrt(5.0))
OVER = 0.004            # the least a spray is over the ground, m
CLUMP = 0.06            # the long branches may touch under this height, m
LOW = 0.085             # the least a long branch rises, m
POINTS = 13             # of its line
ASIDE = (0.0, 0.1, -0.1, 0.2, -0.2, 0.3, -0.3)      # how far one that would run through another is turned away, radians


@dataclass(frozen=True)
class Variants:
    """What tells two spreading bushes apart before their sizes."""
    form: str           # arching | tiered | carpet
    balance: str        # even | one_sided
    gap: str            # none | notched: a side with fewer branches
    leader: str         # none | stray: a long branch or two out of the rest
    tips: str           # nodding | rising


def pick_variants(spec: PlantSpec) -> Variants:
    seeded = seeded_by(spec)
    return Variants(spec.form or seeded("form").pick(spec.species.forms), seeded("balance").pick(("even", "one_sided")),
                    seeded("gap").pick(("none", "none", "notched")), seeded("leader").pick(("none", "stray")),
                    seeded("tips").pick(("nodding", "rising")))


def _mains(species: Spreading, v: Variants, spread: float, height: float, seeded: Streams) -> list[Branch]:
    """The long branches, the lowest the longest; one that would run through another turns aside."""
    dice = seeded("crown")
    turn, toward, missing = dice.draw((0.0, 6.2832)), dice.draw((0.0, 6.2832)), dice.draw((0.0, 6.2832))
    count = round(dice.draw(species.mains) * (0.75 + 0.2 * spread))
    lop = 0.3 if v.balance == "one_sided" else 0.06
    out: list[Branch] = []
    for k in range(count):
        own, layer = seeded("main", k), (k + 0.5) / count
        way = turn + GOLDEN * k + own.draw((-0.25, 0.25))
        reach = 0.5 * spread * (1.0 - (0.14 if v.form == "arching" else 0.4) * layer ** 1.5) * (1.0 + lop * math.cos(way - toward)) * own.draw((0.72, 1.0))
        rise = max(LOW, (height - 0.05) * (0.22 + 0.78 * layer) * own.draw((0.85, 1.05)))
        steep, wag, thick = own.draw((2.2, 3.2) if v.form == "arching" else (1.5, 2.3)), own.draw((-0.16, 0.16)), own.draw(species.main)
        if v.gap == "notched" and math.cos(way - missing) > 0.72 and layer > 0.12:
            continue
        if v.leader == "stray" and k in (2, count - 2):
            reach, rise = 1.22 * reach, max(LOW, 1.12 * rise)
        end = (-0.3 if v.tips == "nodding" else 0.1) * min(rise - 0.05, 0.3 * reach) if v.form != "carpet" else 0.0
        r = thick * (0.4 + 0.6 * reach)
        radii = tuple(max(0.002, r * (1.0 - 0.075 * j)) for j in range(POINTS))
        for aside in ASIDE:
            line = []
            for t in (j / (POINTS - 1) for j in range(POINTS)):
                at, far = way + aside + wag * math.sin(math.pi * t), 0.03 + (reach - 0.03) * t
                line.append((far * math.cos(at), far * math.sin(at), rise * (1.0 - (1.0 - t) ** steep) + end * max(0.0, t - 0.55) ** 2 / 0.2))
            main = Branch(STEM, -1, 0, tuple(line), radii, (k,))
            if all(crossing(main, other, CLUMP) <= 0.0 for other in out):
                out.append(main)
                break
    return out


def _laterals(mains: list[Branch], seeded: Streams) -> list[Branch]:
    """Shorter branches to either side of the long ones, less than half what is left of those; none runs through one."""
    solid, out = Stems(tuple(mains)), []
    for index, main in enumerate(mains):
        length = math.dist((0.0, 0.0), main.points[-1][:2])
        for node in range(1, POINTS - 2):
            for side in (-1, 1):
                dice = seeded("lateral", *main.place, node, side)
                long = (0.5 * length * (1.0 - node / (POINTS - 1)) + 0.06) * dice.draw((0.65, 1.1))
                axis = norm(sub(main.points[node + 1], main.points[node]))
                beside = norm(cross(axis, (0.0, 0.0, float(side))))
                angle, lift = dice.draw((0.7, 1.05)), dice.draw((-0.08, 0.3))
                way = add(scale((axis[0], axis[1], 0.5 * axis[2]), math.cos(angle)), scale(beside, math.sin(angle)))
                start = main.points[node]
                points = []
                for t in (0.0, 0.25, 0.5, 0.75, 1.0):
                    x, y, z = add(start, scale(way, long * t))
                    # it swings forward along the long one, and never lies on the ground
                    x, y = x + 0.18 * long * t * t * axis[0], y + 0.18 * long * t * t * axis[1]
                    points.append((x, y, max(z + lift * long * t * (1.0 - 0.5 * t), min(start[2], 0.03))))
                r = min(0.0045, 0.6 * main.radii[node])
                branch = Branch(BRANCH, index, node, tuple(points), tuple(r * (1.0 - 0.15 * j) for j in range(5)), (*main.place, node, side))
                if not solid.hit(branch):
                    out.append(branch)
    return out


def _sprays(index: int, branch: Branch, species: Spreading, first: float, height: float, seeded: Streams) -> list[Leaf]:
    """Sprays to either side by turns from `first` of a branch's length on, forward and a little up, and one at its end."""
    dice, shape, out = seeded("sprays", branch.order, *branch.place), SHAPES[species.spray], []
    steps = [math.dist(p, q) for p, q in zip(branch.points, branch.points[1:])]
    whole, side = sum(steps), 1.0
    want = first * whole + species.apart * dice.share()
    while True:
        last = want >= whole
        gone, k = min(want, whole), 0
        while k < len(steps) - 1 and gone > steps[k]:
            gone -= steps[k]
            k += 1
        axis = scale(sub(branch.points[k + 1], branch.points[k]), 1.0 / steps[k])
        foot = add(branch.points[k], scale(axis, gone))
        beside = norm(cross(axis, (0.0, 0.0, 1.0)))
        open_ = side * dice.draw((0.45, 0.95)) * (not last)
        along = norm(add(add(axis, scale(beside, open_)), (0.0, 0.0, dice.draw((0.0, 0.55)) + 0.7 * max(0.0, 0.3 - want / whole))))
        up = norm(add((0.0, 0.0, 1.0), add(scale(beside, dice.draw((-0.55, 0.55))), scale(axis, dice.draw((-0.3, 0.2))))))
        face = norm(sub(up, scale(along, dot(up, along))))
        width, own = dice.draw(species.spray_width), dice.draw((-0.16, 0.2))
        tone = min(1.0, max(0.0, 0.02 + 0.5 * foot[2] / height + 0.42 * min(1.0, want / whole) + own))
        leaf = Leaf(index, foot, foot, along, face, width, tone)
        low = OVER - lowest(leaf, shape.points)
        if low > 0.0:           # by the ground it lies flat, or turns up
            along = norm((along[0], along[1], max(0.0, along[2]) + 0.12))
            face = norm(sub((0.0, 0.0, 1.0), scale(along, along[2])))
            leaf = leaf._replace(along=along, face=face)
        if lowest(leaf, shape.points) > OVER:
            out.append(leaf)
        if last:
            return out
        side = -side
        want += species.apart * dice.draw((0.75, 1.25))


def grow(spec: PlantSpec) -> Growth:
    seeded, species, v = seeded_by(spec), spec.species, pick_variants(spec)
    dice = seeded("size")
    spread = dice.draw(species.spread)
    height = max(species.least, spread * dice.draw(species.sizes[v.form]))
    mains = _mains(species, v, spread, height, seeded)
    branches = (*mains, *_laterals(mains, seeded))
    sprays: list[Leaf] = []
    for index, branch in enumerate(branches):
        sprays += _sprays(index, branch, species, 0.1 if branch.order == STEM else 0.08, height, seeded)
    return Growth(v, Root(0.3, 0.006, 0.018, 5, 0.2, 0.0), CLUMP, branches, (Foliage(species.spray, tuple(sprays), "leaf"),))
