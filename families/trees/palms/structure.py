"""What a seed picks for a palm before any frond, and its trunk as a line with its radii. Pure Python, no mesh."""
import math
from bisect import bisect_right
from dataclasses import dataclass

from core.mesh import Vec3, add, cross, dot, lerp, norm, scale, sub
from core.streams import Streams, streams

from .spec import PalmSpec

BREAST = 1.3            # the height at which a trunk is measured, m
STEP = 0.2              # metres between two points of a trunk's line


@dataclass(frozen=True)
class Variants:
    """What tells two palms apart before their sizes."""
    trunk: str          # how it stands, of the species' `stances`
    crown: str          # how it holds its fronds, of the species' `crowns`
    dead: str           # none | few | skirt
    boots: str          # old leaf bases under the crown: none | some | long
    fruit: bool


@dataclass(frozen=True)
class Stem:
    """The trunk's line, from the ground to where the newest frond leaves."""
    points: tuple[Vec3, ...]
    radii: tuple[float, ...]
    walk: tuple[float, ...]     # metres along it to each point
    breast: float               # its diameter at breast height, m
    toward: float               # the side its foot leans to, radians
    lean: float                 # from its foot to its top, degrees off upright

    @property
    def length(self) -> float:
        return self.walk[-1]

    @property
    def top(self) -> Vec3:
        return self.points[-1]

    def at(self, gone: float) -> tuple[Vec3, float, Vec3]:
        """The point, the radius and the way up, so many metres along."""
        gone = min(max(gone, 0.0), self.length)
        k = min(bisect_right(self.walk, gone), len(self.walk) - 1) - 1      # the last step is shorter than the others
        t = (gone - self.walk[k]) / (self.walk[k + 1] - self.walk[k])
        one, two = (norm(sub(self.points[min(j + 1, len(self.points) - 1)], self.points[max(j - 1, 0)])) for j in (k, k + 1))
        return lerp(self.points[k], self.points[k + 1], t), self.radii[k] + (self.radii[k + 1] - self.radii[k]) * t, norm(lerp(one, two, t))

    def outside(self, p: Vec3) -> float:
        """Metres from a point to the trunk's surface, negative inside it."""
        best = 1e9
        for a, b, r in zip(self.points, self.points[1:], self.radii):
            if a[2] - 0.6 > p[2] or b[2] + 0.6 < p[2]:
                continue
            ab, ap = sub(b, a), sub(p, a)
            t = min(1.0, max(0.0, dot(ap, ab) / dot(ab, ab)))
            best = min(best, math.dist(p, add(a, scale(ab, t))) - r)
        return best


def seeded_by(spec: PalmSpec) -> Streams:
    return streams("trees", spec.kind, spec.seed)


def paint_of(spec: PalmSpec) -> Streams:
    """The streams of the colours, which `color_seed` picks alone."""
    return streams("trees", spec.kind, spec.seed if spec.color_seed is None else spec.color_seed)


def pick_variants(spec: PalmSpec) -> Variants:
    seeded, species = seeded_by(spec), spec.species
    fruit = species.fruit is not None and seeded("fruit").chance(species.fruit.odds)
    return Variants(trunk=seeded("trunk stance").pick(species.trunk.stance_odds),
                    crown=seeded("crown shape").pick(species.crown_odds),
                    dead=spec.dead or seeded("dead fronds").pick(species.dead),
                    boots=seeded("boots").pick(species.boots),
                    fruit=fruit if spec.fruit is None else spec.fruit)


def plan_stem(spec: PalmSpec, v: Variants) -> Stem:
    """The trunk: its height leads, and it turns from the lean of its foot up towards the light."""
    seeded, species = seeded_by(spec), spec.species
    trunk, stance = species.trunk, species.trunk.stances[v.trunk]
    height = seeded("trunk height").draw(trunk.height) if spec.height is None else spec.height
    line = seeded("trunk line")
    foot, top, soon = (line.draw(span) for span in (stance.foot, stance.top, stance.soon))
    toward, drift = line.draw((0.0, 2 * math.pi)), math.radians(line.draw((-stance.drift, stance.drift)))
    # a short trunk has had less time to lean far
    foot *= 0.6 + 0.4 * (height - trunk.height[0]) / (trunk.height[1] - trunk.height[0])
    points, k, gone = [(0.0, 0.0, 0.0)], 0, 0.0
    walk = [0.0]
    while points[-1][2] < height - 1e-6:
        t = points[-1][2] / height
        off = math.radians(top + (foot - top) * (1.0 - t) ** soon)
        azimuth = toward + drift * t
        step = min(STEP, (height - points[-1][2]) / math.cos(off))
        points.append(add(points[-1], (step * math.sin(off) * math.cos(azimuth), step * math.sin(off) * math.sin(azimuth), step * math.cos(off))))
        gone += step
        walk.append(gone)
    size = seeded("trunk size")
    # a taller trunk is a little the thicker, and no two of a height are alike
    share = 0.35 * (height - trunk.height[0]) / (trunk.height[1] - trunk.height[0]) + 0.65 * size.share()
    breast = trunk.breast[0] + (trunk.breast[1] - trunk.breast[0]) * share
    flare, rise, thin = (size.draw(span) for span in (trunk.flare, trunk.flare_rise, trunk.top))
    left = math.exp(-BREAST / rise)
    radii = tuple(breast / 2 * (1.0 + (flare - 1.0) * (math.exp(-w / rise) - left) / (1.0 - left)) if w < BREAST else
                  breast / 2 * (1.0 - (1.0 - thin) * (w - BREAST) / (gone - BREAST)
                                + (flare - 1.0) * (math.exp(-w / rise) - left) / (1.0 - left)) for w in walk)
    radii = tuple(r * (1.0 - 0.35 * max(0.0, 1.0 - (gone - w) / species.clasp) ** 1.5) for r, w in zip(radii, walk))
    end = points[-1]
    return Stem(tuple(points), radii, tuple(walk), breast, toward, math.degrees(math.atan2(math.hypot(end[0], end[1]), end[2])))


def around(way: Vec3, azimuth: float) -> Vec3:
    """The direction out of a trunk that runs along `way`, towards an azimuth and square to it."""
    out = (math.cos(azimuth), math.sin(azimuth), 0.0)
    return norm(sub(out, scale(way, dot(out, way))))


def beside(way: Vec3, out: Vec3) -> Vec3:
    """The way round the trunk there, to the left of who looks out."""
    return cross(way, out)
