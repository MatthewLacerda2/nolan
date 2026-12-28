"""The wood of a plant as data: its branches, each a line with its radii, and the foot it stands on. Pure Python, no mesh."""
import math
from dataclasses import dataclass

from core.mesh import Vec3, add, dot, lerp, scale, sub

STEM, LIMB, BRANCH, BRANCHLET, TWIG = range(5)


@dataclass(frozen=True)
class Branch:
    order: int                          # STEM to TWIG; a plant has those it needs
    parent: int                         # its index in the skeleton, -1 for one that stands on the ground
    node: int                           # the point of the parent it leaves from
    points: tuple[Vec3, ...]            # the first is that point
    radii: tuple[float, ...]
    place: tuple[int, ...]              # where it stands, for the names of its streams


@dataclass(frozen=True)
class Root:
    """How the foot of a trunk, or of each stem that stands on the ground, widens into it: a few buttresses, and
    no root under it. The stem's line rises all the way to `top` and some way over it."""
    flare: float        # how much wider it is at the ground, as a share of its radius
    rise: float         # the height by which that is down to a third, m
    top: float          # the height where it is gone, m
    ridges: int
    ridge: float        # how much further those reach, as a share of the flare
    turn: float

    def swell(self, z: float, azimuth: float) -> float:
        """The trunk's radius at a height towards an azimuth, as a share of its line's."""
        t = min(1.0, z / self.top)
        left = math.exp(-z / self.rise) * (1.0 - t * t * (3.0 - 2.0 * t))
        return 1.0 + self.flare * left * (1.0 + self.ridge * math.cos(self.ridges * azimuth + self.turn)
                                          + 0.5 * self.ridge * math.cos((self.ridges - 2) * azimuth))


class Stems:
    """A plant's stems, to ask what else runs into them."""

    def __init__(self, branches: tuple[Branch, ...]) -> None:
        self.thickest = max((branch.radii[0] for branch in branches), default=0.0)
        self.floors: dict[int, list] = {}           # a metre of height -> the pieces of stem in it
        for index, stem in enumerate(branches):
            if stem.order == STEM:
                for a, b, wide in zip(stem.points, stem.points[1:], stem.radii):
                    box = (min(a[0], b[0]) - wide, max(a[0], b[0]) + wide, min(a[1], b[1]) - wide, max(a[1], b[1]) + wide)
                    for floor in range(math.floor(min(a[2], b[2])), math.floor(max(a[2], b[2])) + 1):
                        self.floors.setdefault(floor, []).append((index, *box, a, b, wide))

    def hit(self, branch: Branch, near: float = 0.0) -> tuple[int, float] | None:
        """A stem that a branch does not grow on and that it runs into, or comes nearer to than `near`,
        and how far their surfaces overlap there, m."""
        (x0, x1), (y0, y1), (z0, z1) = ((min(line), max(line)) for line in zip(*branch.points))
        thick = branch.radii[0] + near
        reach = self.thickest + thick
        x0, x1, y0, y1 = x0 - thick, x1 + thick, y0 - thick, y1 + thick
        for floor in range(math.floor(z0 - reach), math.floor(z1 + reach) + 1):
            for index, left, right, front, back, a, b, wide in self.floors.get(floor, ()):
                if index == branch.parent or right < x0 or left > x1 or back < y0 or front > y1:
                    continue
                for c, d, r in zip(branch.points, branch.points[1:], branch.radii):
                    over = wide + r - _apart(a, b, c, d)
                    if over > -near:
                        return index, over
        return None


def crossing(one: Branch, two: Branch, foot: float) -> float:
    """How far the surfaces of two stems overlap where both are higher than `foot`, m; 0 where they do not."""
    first, second = ([(*_over(a, b, foot), r) for a, b, r in zip(stem.points, stem.points[1:], stem.radii) if max(a[2], b[2]) > foot]
                     for stem in (one, two))
    most = 0.0
    for a, b, wide in first:
        for c, d, r in second:
            near = wide + r
            if any(min(a[k], b[k]) - near > max(c[k], d[k]) or max(a[k], b[k]) + near < min(c[k], d[k]) for k in range(3)):
                continue
            most = max(most, near - _apart(a, b, c, d))
    return most


def _over(a: Vec3, b: Vec3, foot: float) -> tuple[Vec3, Vec3]:
    """What of a piece of line, one of whose ends is higher than `foot`, is over that height."""
    if min(a[2], b[2]) >= foot:
        return a, b
    cut = lerp(a, b, (foot - a[2]) / (b[2] - a[2]))
    return (cut, b) if a[2] < foot else (a, cut)


def _apart(a: Vec3, b: Vec3, c: Vec3, d: Vec3) -> float:
    """The least distance between two pieces of line, a to b and c to d."""
    one, two, gap = sub(b, a), sub(d, c), sub(a, c)
    aa, bb, ab = dot(one, one), dot(two, two), dot(one, two)
    ag, bg = dot(one, gap), dot(two, gap)
    square = aa * bb - ab * ab
    s = min(1.0, max(0.0, (ab * bg - bb * ag) / square)) if square > 1e-12 else 0.0
    t = min(1.0, max(0.0, (ab * s + bg) / bb))
    s = min(1.0, max(0.0, (ab * t - ag) / aa))
    return math.dist(add(a, scale(one, s)), add(c, scale(two, t)))
