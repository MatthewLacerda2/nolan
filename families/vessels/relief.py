"""What a cup's wall carries: a waist, a step, raised bands or grooves, turned with the wall;
facets, flutes, ribs or a swirl, cut or pressed into the outside. Pure Python, no bpy.

The turned ones move the wall's radius at a height, and are part of the profile. A `Cut` moves
the points of the turned solid instead (`carve`), as it changes round the cup too; the inside
stays round, and the wall is made thicker behind a cut or a groove, never thinner. A cut runs
down to the ground, so a cup with facets stands on a polygon.
"""
import math
from collections.abc import Callable
from dataclasses import dataclass, replace

from core.mesh import Mesh
from core.streams import Streams

ARCH_REACH: float = 2.6     # how far under a cut's top its arch still moves points, in arches
ARCH_ABOVE: float = 1.7     # and how far above, in arches: enough that no point passes another
PAINT: float = 0.006        # under the rim no arch reaches this: a painted band's edge stays level, m
SLOPE: float = 3.0          # the inside comes back over at least this many depths
FACET_FADE: float = 0.0012  # a facet ends in this height, a flute in FLUTE_FADE, m
FLUTE_FADE: float = 0.004
BEHIND: float = 0.006       # the wall thickens over this height, under the lowest groove, m
AROUND: int = 90            # the least points round a cup with cuts, so an arch stays smooth close up
# shape: (how many round the cup, depth as a share of its width; a facet's
# follows from its count)
CUTS: dict[str, tuple[tuple[int, ...], tuple[float, float]]] = {
    "facets": ((8, 9, 10, 12), (0.0, 0.0)),
    "flutes": ((12, 14, 16, 20), (0.08, 0.12)),
    "ribs": ((14, 18, 22), (0.08, 0.12)),
    "swirl": ((14, 16, 20), (0.08, 0.12)),
}

LEAST_BAND: float = 0.0018  # the least a band is made narrower to, m
OFF_END: float = 0.0005     # a band stands this far off a handle's end, m

Shift = Callable[[float], float]    # height to metres outward


def smooth(t: float) -> float:
    """0 to 1 as t runs from 0 to 1, level at both ends."""
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


@dataclass(frozen=True)
class Cut:
    """`count` equal cuts round the outside, from the ground to the height `hi`."""
    shape: str
    count: int
    across: int         # points across one
    depth: float        # at its deepest, as a share of the radius
    hi: float
    fade: float         # the height in which its top comes to nothing
    room: float         # the height above it where the wall is whole again, under the rim, m
    arch: float         # how much lower a cut's top stands at its edges than at its middle, m
    twist: float        # how far round the cuts turn on the way up, radians

    @property
    def segments(self) -> int:
        return self.count * self.across

    def reach(self, z: float) -> float:
        """The share of its depth a cut has at height z."""
        return smooth((self.hi - z) / self.fade)

    def sink(self, u: float) -> float:
        """How far in the surface lies at `u` across a cut (0 to 1), as a share of the radius."""
        if self.shape == "facets":      # flat between two corners that stay on the round
            half = math.pi / self.count
            return 1.0 - math.cos(half) / math.cos((2 * u - 1) * half)
        bow = (2 * u - 1) ** 2
        return self.depth * (bow if self.shape == "ribs" else 1.0 - bow)


@dataclass(frozen=True)
class Relief:
    """What to do to the wall. `outside` and `inside` move its two faces, `rows` are the heights
    where the wall needs points for it, `creases` those that shade hard."""
    outside: Shift = lambda z: 0.0
    inside: Shift = lambda z: 0.0
    rows: tuple[float, ...] = ()
    creases: tuple[float, ...] = ()
    cut: Cut | None = None


def plan_relief(feature: str, seeded: Streams, lo: float, hi: float, rim: float, radius: float,
                thickness: float, ends: tuple[float, ...] = ()) -> Relief:
    """The feature's sizes. It has the wall from height `lo` to `hi`; what thickens it is
    gone at the height `rim`, where the rim's round starts. `ends` are the
    heights a handle's ends take: the top one's, low and high, then the bottom one's."""
    tall = hi - lo
    if feature == "waist":
        waist = seeded("waist")
        depth, k = radius * waist.draw((0.07, 0.13)), math.log(0.5) / math.log(waist.draw((0.42, 0.62)))
        pinch = lambda z: -depth * math.sin(math.pi * min(1.0, max(0.0, (z - lo) / tall)) ** k) ** 2  # noqa: E731
        return Relief(pinch, pinch, tuple(lo + tall * i / 14 for i in range(15)))
    if feature == "step":
        step = seeded("step")
        at, by, over = lo + tall * step.draw((0.3, 0.72)), step.draw((0.0018, 0.003)), 0.0022
        rows = tuple(at + over * f for f in (-0.5, -0.3, 0.0, 0.3, 0.5))
        return Relief(lambda z: -by * (1 - smooth((z - at) / over + 0.5)),
                      lambda z: -by * (1 - smooth((z - at) / (5 * over))),     # later, so never thinner
                      (*rows, at + 1.5 * over, at + 2.5 * over, at + 4 * over, at + 5 * over))
    if feature == "bands":
        return _bands(seeded("bands"), lo, tall, ends)
    if feature == "grooves":
        return _grooves(seeded("grooves"), lo, tall, rim, thickness)
    if feature in CUTS:
        return _cut(feature, seeded, lo, hi, rim, radius)
    return Relief()


def _bands(band, lo: float, tall: float, ends: tuple[float, ...]) -> Relief:
    """One to three hoops, half-round, that stand out from the wall. They go round a cup with a
    handle unbroken, between its two ends or else under or over both, where one of these has room."""
    first, count = band.draw((0.1, 0.9)), 1 + int(3 * band.share())
    width, out = band.draw((0.0028, 0.005)), band.draw((0.0009, 0.0015))
    gap = band.draw((1.6, 3.2)) * width
    # behind it if they fit there, or else in the tallest place, narrower if need be; where there is
    # none they fade out beside it (join.py)
    places = [(ends[3], ends[0]), (lo - OFF_END, ends[2]), (ends[1], lo + tall)] if ends else []
    places = [(b - a - 2 * OFF_END, a + OFF_END) for a, b in places]
    fits = [p for p in places if p[0] >= width][:1] or [p for p in [max(places, default=(0.0, 0.0))] if p[0] >= LEAST_BAND]
    if fits:
        tall, lo = fits[0]
        out = min(out, 0.35 * min(width, tall))
    width = min(width, tall)        # as many as the place takes, and no farther apart
    count = min(count, 1 + int((tall - width) / (1.6 * width)))
    gap = min(gap, (tall - width) / max(1, count - 1))
    room = tall - width - gap * (count - 1)
    centres = [lo + width / 2 + room * first + gap * i for i in range(count)]
    across = (-1.0, -0.88, -0.5, 0.0, 0.5, 0.88, 1.0)

    def outside(z: float) -> float:
        near = min(abs(z - c) for c in centres) / (width / 2)
        return out * math.sqrt(max(0.0, 1.0 - near * near))
    return Relief(outside, rows=tuple(c + width / 2 * f for c in centres for f in across),
                  creases=tuple(c + width / 2 * f for c in centres for f in (-1.0, 1.0)))


def _grooves(groove, lo: float, tall: float, rim: float, thickness: float) -> Relief:
    """A run of turned grooves, close or wide apart."""
    first, last = groove.draw((0.0, 0.45)), groove.draw((0.6, 1.0))
    width, pitch = groove.draw((0.0018, 0.003)), groove.draw((0.0045, 0.0095))
    depth = min(groove.draw((0.0006, 0.0011)), 0.3 * thickness)
    run = tall * (last - first)
    count = max(3, 1 + int(run / pitch))
    pitch = min(pitch, tall * (1 - first) / count)
    centres = [lo + tall * first + pitch * (i + 0.5) for i in range(count)]

    def outside(z: float) -> float:
        near = min(abs(z - c) for c in centres) / (width / 2)
        return -depth * math.cos(math.pi / 2 * near) if near < 1 else 0.0
    low, high = centres[0] - width / 2, centres[-1] + width / 2

    def inside(z: float) -> float:      # as deep behind the grooves, so they leave a whole wall
        return -depth * smooth((z - low) / BEHIND + 1) * (1 - smooth((z - high) / (rim - high)))
    rows = [c + width / 2 * f for c in centres for f in (-1.0, -0.5, 0.0, 0.5, 1.0)]
    rows += [high + (rim - high) * f for f in (0.3, 0.6, 0.9)]
    return Relief(outside, inside, rows=tuple(rows),
                  creases=tuple(c + width / 2 * f for c in centres for f in (-1.0, 1.0)))


def _cut(shape: str, seeded: Streams, lo: float, hi: float, rim: float, radius: float) -> Relief:
    counts, depths = CUTS[shape]
    cut = seeded("cut")
    high = cut.draw((0.55, 1.0))
    deep, arched, turn = cut.draw(depths), cut.draw((0.15, 0.5)), cut.draw((0.35, 0.9))
    count = seeded("cut count").pick(counts)
    facet = shape == "facets"
    fade = FACET_FADE if facet else FLUTE_FADE
    depth = 1 - math.cos(math.pi / count) if facet else deep * 2 * math.pi / count
    arch = arched * math.pi * radius / count
    hi = min(lo + (hi - lo) * high, rim - max(SLOPE * depth * radius, ARCH_ABOVE * arch + PAINT))
    across = 2 * math.ceil(AROUND / count / 2)      # even, so a point stands at an arch's middle
    made = Cut(shape, count, across, depth, hi, fade, rim - hi, arch, turn if shape == "swirl" else 0.0)

    def inside(z: float) -> float:      # as deep behind the cut, and back to thin above it
        return -made.depth * radius * (1 - smooth((z - hi) / made.room))
    rows = [hi - fade * f for f in (0.0, 0.5, 1.0)] + [hi + made.room * f for f in (0.25, 0.5, 0.75)]
    rows += [hi + arch * f for f in (0.6, 1.2, ARCH_ABOVE)]
    rows += [hi - arch * f for f in (1.0, 2.0, ARCH_REACH)]
    if shape == "swirl":
        rows += [lo + (hi - lo) * i / 24 for i in range(25)]
    return Relief(inside=inside, rows=tuple(rows), creases=(hi,) if facet else (), cut=made)


def carve(mesh: Mesh, outline: list[tuple[float, float]], top: int, segments: int, cut: Cut) -> Mesh:
    """`mesh`, the turned `outline`, with `cut` taken out of its outside, which runs up to the
    outline's point `top`. A cut's edges shade hard."""
    verts, hard = list(mesh.verts), list(mesh.sharp)
    outer = outline[1:top + 1]

    def ring(k: int, s: int) -> int:
        return 1 + (k - 1) * segments + s % segments
    for k in range(1, top + 1):
        r0, z0 = outline[k]
        for s in range(segments):
            u = (s * cut.count / segments) % 1.0
            # the top of a cut is an arch, so its points lie on a curve
            reach = (ARCH_ABOVE if z0 > cut.hi else ARCH_REACH) * cut.arch
            near = max(0.0, 1.0 - abs(z0 - cut.hi) / reach)
            z = z0 - cut.arch * (2 * u - 1) ** 2 * near
            r = (r0 if z == z0 else _radius(outer, z)) * (1.0 - cut.sink(u) * cut.reach(z0))
            a = math.pi / 2 + 2 * math.pi * s / segments
            a += cut.twist * min(1.0, z0 / cut.hi)
            verts[ring(k, s)] = (r * math.cos(a), r * math.sin(a), z)
        if k < top and max(cut.reach(r[1]) for r in outline[k:k + 2]) > 0.4 and segments % cut.count == 0:
            hard += [(ring(k, s), ring(k + 1, s)) for s in range(0, segments, segments // cut.count)]
    if cut.twist:       # the rim's two edges stay face to face, so the inside turns as far
        c, t = math.cos(cut.twist), math.sin(cut.twist)
        verts[ring(top + 1, 0):] = [(x * c - y * t, x * t + y * c, z) for x, y, z in verts[ring(top + 1, 0):]]
    return replace(mesh, verts=tuple(verts), sharp=tuple(hard))


def _radius(outer: list[tuple[float, float]], z: float) -> float:
    for a, b in zip(outer, outer[1:]):
        if a[1] <= z <= b[1] and b[1] > a[1]:
            return a[0] + (b[0] - a[0]) * (z - a[1]) / (b[1] - a[1])
    return outer[0][0] if z < outer[0][1] else outer[-1][0]
