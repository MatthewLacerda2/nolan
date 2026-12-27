"""The outline shears give a clipped plant: a ball, a cone, a block or a piece of hedge, as one surface that can be walked
over and asked how deep a point is under it. Pure Python, no mesh.

Seen from above every height is one rounded rectangle, drawn in by an inset; the profile says how far at which height. A
ball's rectangle has corners as round as it is wide. The end of a hedge that goes on is not drawn in: the outline stops
there at its full section, which over the last `FADE` metres becomes the one that every piece of that size has.
"""
import functools
import math
from bisect import bisect_right
from collections.abc import Iterator
from dataclasses import dataclass
from typing import NamedTuple

from core.mesh import Mesh, MeshBuilder, Vec3, add, face_area, scale, sub
from core.vegetation.paint import noise
from core.vegetation.wood import ROLE

FADE = 0.3              # m
CUT = 0.02              # so far outside the outline a spot of it is cut away, m
THINNEST = 2e-5         # a face of the inside is wider than this, m
Profile = tuple[tuple[float, float], ...]       # (inset, height) from the foot to the middle of the top


class Dent(NamedTuple):
    """A hollow where a part of the plant is thin or was cut too deep."""
    middle: Vec3
    radius: float
    depth: float


class Spot(NamedTuple):
    """A place on the outline."""
    point: Vec3
    out: Vec3


def _sides(profile: Profile) -> tuple[tuple[float, ...], ...]:
    """The lines of a profile, for the distance to them: where each starts, its way, and its length, squared too. Under its foot stand
    a plant's stems, which counts as inside, so the first goes down from there."""
    points = ((profile[0][0], -1.0), *profile)
    return tuple((a, b, c - a, d - b, (c - a) ** 2 + (d - b) ** 2, math.hypot(c - a, d - b)) for (a, b), (c, d) in zip(points, points[1:]))


@dataclass(frozen=True)
class Outline:
    half: tuple[float, float]           # of its length along X and its width along Y, at its widest, m
    corner: float                       # the radius of the rectangle's corners
    profile: Profile
    plain: Profile                      # the one it has where it goes on: as many points
    joins: tuple[bool, bool]            # whether its end at -X, and at +X, goes on
    salt: int
    wave: float                         # how far shears stray, over a hand's breadth or two, m
    sway: float                         # and over the whole plant
    dents: tuple[Dent, ...] = ()
    steady: float = 0.0                 # so far under the top it begins to stray less, down to nothing: by a cone's tip, m

    @property
    def top(self) -> float:
        return self.profile[-1][1]

    @property
    def foot(self) -> float:
        return self.profile[0][1]

    @functools.cached_property
    def _gone(self) -> tuple[float, ...]:
        """The length of the profile up to each of its points."""
        gone = [0.0]
        for p, q in zip(self.profile, self.profile[1:]):
            gone.append(gone[-1] + math.dist(p, q))
        return tuple(gone)

    @property
    def rise(self) -> float:
        """The length of the profile, from the foot to the middle of the top."""
        return self._gone[-1]

    def _own(self, x: float) -> float:
        """How much of the plant's own shape is left at a place along it: 0 where it goes on, 1 a little way from there."""
        near = min([FADE] + [self.half[0] - side * x for side, joined in zip((-1.0, 1.0), self.joins) if joined])
        t = max(0.0, near / FADE)
        return t * t * (3.0 - 2.0 * t)

    def _profile(self, x: float) -> Profile:
        own = self._own(x) if any(self.joins) else 1.0
        if own >= 1.0:
            return self.profile
        return tuple((a + (c - a) * own, b + (d - b) * own) for (a, b), (c, d) in zip(self.plain, self.profile))

    def stray(self, p: Vec3) -> float:
        """How far the surface is off the plain one at a place, outward."""
        off = self.wave * (2.0 * noise(p, 0.16, self.salt) - 1.0) + self.sway * (2.0 * noise(p, 0.55, self.salt + 1) - 1.0)
        for dent in self.dents:
            t = math.dist(p, dent.middle) / dent.radius
            if t < 1.0:
                off -= dent.depth * (1.0 - t * t) ** 2
        if self.steady > 0.0:
            off *= min(1.0, max(0.0, self.top - p[2]) / self.steady)
        return off * (self._own(p[0]) if any(self.joins) else 1.0)

    @functools.cached_property
    def _sides(self) -> tuple[tuple[float, ...], ...]:
        return _sides(self.profile)

    def depth(self, p: Vec3) -> float:
        """Metres from a point to the outline, negative outside it."""
        x, y = abs(p[0]), abs(p[1])
        a, b = self.half
        qx, qy = x - (a - self.corner), y - (b - self.corner)
        if self.joins[p[0] > 0.0]:
            inset = b - y
        else:
            inset = self.corner - math.hypot(max(qx, 0.0), max(qy, 0.0)) - min(max(qx, qy), 0.0)
        z, best, side = p[2], 1e18, 1.0
        for d0, z0, dd, dz, square, length in self._sides if not any(self.joins) else _sides(self._profile(p[0])):
            u, v = inset - d0, z - z0
            t = (u * dd + v * dz) / square
            t = 0.0 if t < 0.0 else 1.0 if t > 1.0 else t
            u, v = u - t * dd, v - t * dz
            far = u * u + v * v
            if far < best + 1e-12:
                within = (u * dz - v * dd) / length
                # nearest to a corner, both its sides are as far: the one it is more squarely before says which way out is
                if far < best - 1e-12 or abs(within) > abs(side):
                    best, side = far, within
        far = math.sqrt(best)
        return (far if side > 0.0 else -far) + self.stray(p)

    @functools.cached_property
    def _heart(self) -> tuple[float, float]:
        """From which to which height the plant is thick about its middle; where it goes on, as every piece of its size is."""
        x = self.half[0] * (self.joins[1] - (self.joins[0] and not self.joins[1]))
        low, high = self.plain[0][1], self.plain[-1][1]
        thick, half = 0.7 * min(self.half[1], 0.5 * (high - low)), 0.5 * (low + high)
        lows = [z for z in (low + (high - low) * k / 40 for k in range(41)) if self.depth((x, 0.0, z)) > thick]
        return (lows[0], lows[-1]) if lows else (half, half)

    def middle(self, p: Vec3) -> Vec3:
        """The nearest place to a point on the plant's middle where that is thick: a line along a hedge, or up a tall plant."""
        a, b = self.half
        x = min(max(p[0], -a if self.joins[0] else b - a), a if self.joins[1] else a - b)
        return x, 0.0, min(max(p[2], self._heart[0]), self._heart[1])

    def inside(self, p: Vec3, under: float) -> float:
        """How far a point is into the dark inside, `under` metres under the skin or, by the tip of a cone, as deep as it goes."""
        deep = self.depth(p)
        if deep >= under:
            return deep - under
        return deep - max(0.0, min(under, 0.8 * self.depth((self.middle(p)[0], 0.0, p[2]))))

    def _place(self, inset: float, share: float) -> tuple[float, float, float, float]:
        """A point of the front half of the rectangle, `share` of the way from its -X end to its +X end, and the way out."""
        a, b = self.half[0] - inset, self.half[1] - inset
        round_ = min(max(self.corner - inset, 0.0), b)
        ends = [(0.0, 0.0) if joined else (b - round_, 0.5 * math.pi * round_) for joined in self.joins]
        edges = [self.half[0] if joined else a - round_ for joined in self.joins]
        line = edges[0] + edges[1]
        s = share * (line + sum(map(sum, ends)))
        straight, bend = ends[0]
        if s < straight:
            return -a, -s, -1.0, 0.0
        s -= straight
        if s < bend:
            t = s / round_
            return -edges[0] - round_ * math.cos(t), -(b - round_) - round_ * math.sin(t), -math.cos(t), -math.sin(t)
        s -= bend
        if s <= line or self.joins[1]:
            return min(-edges[0] + s, edges[1]), -b, 0.0, -1.0
        s -= line
        straight, bend = ends[1]
        if s < bend:
            t = s / round_
            return edges[1] + round_ * math.sin(t), -(b - round_) - round_ * math.cos(t), math.sin(t), -math.cos(t)
        return a, -(b - round_) + min(s - bend, straight), 1.0, 0.0

    def girth(self, inset: float) -> float:
        """The length of the front half of the rectangle."""
        a, b = self.half[0] - inset, self.half[1] - inset
        round_ = min(max(self.corner - inset, 0.0), b)
        return sum(self.half[0] if joined else a - round_ + b - round_ + 0.5 * math.pi * round_ for joined in self.joins)

    def _at(self, along: float, profile: Profile) -> tuple[float, float, float, float]:
        """The inset and the height so many metres along a profile, by the lengths of the plant's own, and the way out there."""
        gone = self._gone
        k = min(max(bisect_right(gone, along) - 1, 0), len(profile) - 2)
        (d0, z0), (d1, z1) = profile[k], profile[k + 1]
        t, size = (along - gone[k]) / (gone[k + 1] - gone[k]), math.hypot(d1 - d0, z1 - z0)
        return d0 + (d1 - d0) * t, z0 + (z1 - z0) * t, (z1 - z0) / size, (d1 - d0) / size

    def spot(self, along: float, share: float, back: bool) -> Spot:
        """The place so many metres up the profile and so far round the front half, or the back one."""
        inset, z, out, up = self._at(along, self.profile)
        x, y, nx, ny = self._place(inset, share)
        if any(self.joins) and self._own(x) < 1.0:
            other, z, out, up = self._at(along, self._profile(x))
            y += (other - inset) if ny < 0.0 else 0.0
        way = (nx * out, ny * out, up)
        p = (x, y, z)
        by = self.stray((x, -y if back else y, z))
        q = tuple(c + by * w for c, w in zip(p, way))
        return Spot((q[0], -q[1], q[2]), (way[0], -way[1], way[2])) if back else Spot(q, way)

    def cut_away(self, p: Vec3) -> bool:
        """Whether a spot is none: a hollow by an edge took from the other face the place where it would be."""
        return bool(self.dents) and self.depth(p) < -CUT

    def rows(self, apart: float) -> Iterator[tuple[int, float, float]]:
        """Rows about `apart` metres from each other, from the foot up: their number, their place on the profile, m, and
        the length of the front half there."""
        count = max(1, round(self.rise / apart))
        for row in range(count):
            along = (row + 0.5) * self.rise / count
            yield row, along, self.girth(self._at(along, self.profile)[0])

    def _sunk(self, spot: Spot, under: float) -> Vec3:
        """The place under a spot of the outline that is `under` metres from the whole of it, or as deep as a thin part goes."""
        p = add(spot.point, scale(spot.out, -min(under, 0.6 * math.dist(spot.point, self.middle(spot.point)))))
        for _ in range(6):
            short = -self.inside(p, under)
            if short < 1e-3:
                break
            to = sub(self.middle(p), p)
            p = add(p, scale(to, min(0.8, short / max(1e-6, math.hypot(*to)))))
        return p

    def core(self, under: float, cell: float) -> Mesh:
        """The dark inside of the plant, `under` metres under its surface: what shows between its sprays, so that no gap is seen
        through. Closed but for the ends where it goes on, which the next piece closes."""
        mesh = MeshBuilder()
        # by the plain profile, so that two pieces of a size have the same rings where they meet
        steps = [math.dist(p, q) for p, q in zip(self.plain, self.plain[1:])]
        whole = sum(steps)
        rows = max(4, math.ceil(whole / cell))
        round_ = max(3, math.ceil(self.girth(0.0) / cell))
        last = min(whole - 0.4 * self.half[1], whole * (1.0 - 0.5 / rows))

        def along(gone: float) -> float:
            """So far along the plain profile, on the plant's own."""
            k = 0
            while k < len(steps) - 1 and gone > steps[k]:
                gone -= steps[k]
                k += 1
            return self._gone[k] + gone / steps[k] * (self._gone[k + 1] - self._gone[k])
        grid = {back: [mesh.ring([self._sunk(self.spot(along(last * k / rows), s / round_, back), under) for s in range(round_ + 1)])
                       for k in range(rows + 1)] for back in (False, True)}

        def quads(one: list[int], two: list[int], turned: bool, cap: bool = False) -> None:
            for s in range(round_):
                corners = [one[s], one[s + 1], two[s + 1], two[s]]
                if cap and s == 0 and not self.joins[0]:            # there the two halves are one point
                    corners = corners[1:]
                    corners[-1] = one[0]
                elif cap and s == round_ - 1 and not self.joins[1]:
                    corners = [one[s], one[s + 1], two[s]]
                # at the tip of a cone the rings come together: a face with no width is left out
                points = [mesh.verts[i] for i in corners]
                if 2.0 * face_area(mesh, corners) > THINNEST * max(map(math.dist, points, points[1:] + points[:1])):
                    mesh.face(corners[::-1] if turned else corners, ROLE)
        for back in (False, True):
            for one, two in zip(grid[back], grid[back][1:]):
                quads(one, two, back)
        quads(grid[False][-1], grid[True][-1], False, cap=True)
        quads(grid[False][0], grid[True][0], True, cap=True)
        return mesh.mesh()


# ---------- profiles ----------------------------------------------------------

def bent(corners: tuple[tuple[float, float], ...], rounds: tuple[float, ...], cuts: int = 4) -> Profile:
    """A profile through some corners, each but the ends rounded so far to either side of it."""
    out = [corners[0]]
    for a, b, c, r in zip(corners, corners[1:], corners[2:], rounds):
        one, two = min(r, 0.49 * math.dist(a, b)) / math.dist(a, b), min(r, 0.49 * math.dist(b, c)) / math.dist(b, c)
        p, q = (tuple(m + (n - m) * t for m, n in zip(b, end)) for end, t in ((a, one), (c, two)))
        for k in range(cuts + 1):
            t = k / cuts
            out.append(tuple((1 - t) ** 2 * m + 2 * t * (1 - t) * n + t * t * o for m, n, o in zip(p, b, q)))
    return (*out, corners[-1])


def ball(radius: float, low: float, high: float, foot: float, fullness: float, cuts: int = 14) -> Profile:
    """A ball from `low` to `high`, cut off below where it is `foot` of its radius wide; `fullness` 2 is an ellipse."""
    start = math.asin(min(1.0, foot ** (fullness / 2)))
    whole = 1.0 + math.cos(start) ** (2 / fullness)
    rise = (high - low) / whole
    middle = high - rise
    out = []
    for k in range(cuts + 1):
        t = start + (math.pi - start) * k / cuts
        wide, up = max(0.0, math.sin(t)) ** (2 / fullness), abs(math.cos(t)) ** (2 / fullness)
        out.append((radius * (1.0 - wide) if k < cuts else radius, middle - math.copysign(up, math.cos(t)) * rise))
    return tuple(out)
