"""The fruit of a palm: bunches between the feet of its older fronds. Pure Python.

It is of the leaves' object and role, not one of its own: it hangs from the crown, so the wind has to move the two together,
and what tells it from a leaf is its colour.
"""
import math
from typing import NamedTuple

from core.mesh import Mesh, Vec3, add, cross, lerp, norm, scale
from core.streams import Stream, Streams
from core.vegetation.frond import Blade, Rib, bent, blade_line

from .crown import GOLDEN, Frond
from .kinds import Palm
from .structure import Stem, Variants, around

AGES = (0.42, 0.95)         # of the fronds that a bunch hangs beside
PLUMP = 0.8                 # a nut's width for its length
STRAND = 0.006              # a strand's width, m
DATE = (0.024, 0.017)       # a date's length and width, m
APART = 0.042               # between two dates on a strand, m
# a nut's rings, as shares of its half length, and its sides, by level
NUT = (((-0.72, -0.2, 0.36, 0.8), 8), ((-0.4, 0.5), 5), ((0.0,), 4))


class Nut(NamedTuple):
    middle: Vec3
    way: Vec3               # to its lower end
    length: float


class Bunch(NamedTuple):
    stalk: Rib
    nuts: tuple[Nut, ...]
    strands: tuple[Blade, ...]
    ripe: float             # 0 the youngest to 1


def plan_fruit(v: Variants, stem: Stem, fronds: tuple[Frond, ...], species: Palm, seeded: Streams) -> tuple[Bunch, ...]:
    if not v.fruit:
        return ()
    fruit, dice = species.fruit, seeded("bunches")
    count = round(dice.draw((fruit.bunches[0] - 0.49, fruit.bunches[1] + 0.49)))
    size = dice.draw(fruit.size)
    living = [f for f in fronds if not f.dead and AGES[0] < f.age < AGES[1]]
    return tuple(_bunch(k, (k + 0.5) / count, living[int((k + 0.5) / count * len(living))], size, stem, species, seeded) for k in range(count))


def _bunch(k: int, ripe: float, frond: Frond, size: float, stem: Stem, species: Palm, seeded: Streams) -> Bunch:
    fruit, dice = species.fruit, seeded("bunch", k)
    middle, radius, way = stem.at(frond.foot)
    p, q = frond.rib.points[0], frond.rib.points[3]
    out = around(way, math.atan2(q[1] - p[1], q[0] - p[0]) + dice.draw((0.25, 0.5)))
    nuts = fruit.form == "nuts"
    rise = math.radians((5.0 if nuts else 48.0) - 45.0 * ripe + dice.draw((-10.0, 10.0)))
    length, each = dice.draw(fruit.stalk), round(dice.draw((fruit.each[0] - 0.49, fruit.each[1] + 0.49)))
    points, ups = bent(add(middle, scale(out, 0.8 * radius)), add(scale(out, math.cos(rise)), scale(way, math.sin(rise))),
                       (0.0, 0.0, 1.0), length, 6, 1.0 + 0.5 * ripe if nuts else 1.3)
    stalk = Rib(points, ups, tuple((0.02 if nuts else 0.022) * (1.0 - 0.09 * n) for n in range(7)))
    if nuts:
        return Bunch(stalk, _nuts(stalk, each, size * (0.72 + 0.28 * min(1.0, 2.5 * ripe)), stem, out, seeded("nuts", k)), (), ripe)
    strands = []
    for j in range(each):
        here, on, up = stalk.at(0.62 + 0.38 * (j + 0.5) / each)
        turn, wide = j * GOLDEN, dice.draw((0.25, 0.75))
        side = add(scale(up, math.cos(turn)), scale(cross(on, up), math.sin(turn)))
        along = norm(add(on, scale(side, wide)))
        strands.append(Blade(here, along, norm(cross(along, cross(side, along))), size * dice.draw((0.75, 1.05)), STRAND, 1.5))
    return Bunch(stalk, (), tuple(strands), ripe)


def _nuts(stalk: Rib, count: int, size: float, stem: Stem, out: Vec3, dice: Stream) -> tuple[Nut, ...]:
    """Round the end of the stalk in a spiral, side by side, each out from it and down."""
    end, half = stalk.points[-1], PLUMP * size / 2
    one = norm(cross(out, (0.0, 0.0, 1.0)))
    turn, sizes = dice.draw((0.0, 2 * math.pi)), [size * dice.draw((0.9, 1.05)) for _ in range(count)]
    nuts = []
    for j, length in enumerate(sizes):
        aside = add(scale(out, math.cos(turn + j * GOLDEN)), scale(one, math.sin(turn + j * GOLDEN)))
        middle = add(end, add(scale(aside, 1.12 * half), (0.0, 0.0, 0.3 * size - 0.31 * size * j)))
        nuts.append(Nut(middle, norm(add(scale(aside, 0.45), (0.0, 0.0, -1.0))), length))
    # the whole bunch off the trunk
    short = max(0.0, max(half + 0.01 - stem.outside(nut.middle) for nut in nuts))
    return tuple(nut._replace(middle=add(nut.middle, scale(out, 1.1 * short))) for nut in nuts)


def nut_mesh(nut: Nut, level: int = 0) -> Mesh:
    """A nut in its husk: an egg a little three-sided, its lower end the narrower."""
    one = norm(cross(nut.way, (0.3, 1.0, 0.2)))
    two, half = cross(nut.way, one), nut.length / 2
    verts, faces = [add(nut.middle, scale(nut.way, -half))], []
    rings, sides = NUT[level]
    for at in rings:
        wide = PLUMP * half * math.sqrt(1.0 - at * at) * (1.0 - 0.1 * at)
        for s in range(sides):
            turn = 2 * math.pi * s / sides
            r = wide * (1.0 + 0.05 * math.cos(3 * turn))
            verts.append(add(add(nut.middle, scale(nut.way, at * half)), add(scale(one, r * math.cos(turn)), scale(two, r * math.sin(turn)))))
    verts.append(add(nut.middle, scale(nut.way, half)))
    last = len(verts) - 1
    for s in range(sides):
        t = (s + 1) % sides
        faces.append((0, 1 + t, 1 + s))
        for r in range(len(rings) - 1):
            a, b = 1 + r * sides, 1 + (r + 1) * sides
            faces.append((a + s, a + t, b + t, b + s))
        a = 1 + (len(rings) - 1) * sides
        faces.append((a + s, a + t, last))
    return Mesh(tuple(verts), tuple(faces), ("leaves",) * len(faces))


def clad(strand: Blade) -> Blade:
    """A strand as wide as it and its dates are together, for a level that draws no date."""
    return strand._replace(width=strand.width + DATE[0] * DATE[1] / APART)


def dates_of(strand: Blade) -> list[Mesh]:
    """The dates along a strand, to either side by turns, each of eight triangles."""
    line = [p for p, _ in blade_line(strand, 2)]
    lengths = [math.dist(a, b) for a, b in zip(line, line[1:])]
    out = []
    for k in range(2, int(sum(lengths) / APART)):
        left, j = k * APART, 0
        while j < len(lengths) - 1 and left > lengths[j]:
            left -= lengths[j]
            j += 1
        way = norm(tuple(b - a for a, b in zip(line[j], line[j + 1])))
        side = norm(cross(way, strand.face))
        side = side if k % 2 else scale(side, -1.0)
        middle = add(lerp(line[j], line[j + 1], left / lengths[j]), scale(side, 0.6 * DATE[1]))
        other = cross(way, side)
        long_, wide = scale(way, DATE[0] / 2), DATE[1] / 2
        ring = [scale(side, wide), scale(other, wide), scale(side, -wide), scale(other, -wide)]
        verts = (add(middle, scale(long_, -1.0)), *(add(middle, r) for r in ring), add(middle, long_))
        out.append(Mesh(verts, tuple(f for s in range(4) for f in ((0, 1 + (s + 1) % 4, 1 + s), (1 + s, 1 + (s + 1) % 4, 5))),
                        ("leaves",) * 8))
    return out
