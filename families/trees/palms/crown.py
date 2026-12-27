"""The fronds of a palm: where each leaves the trunk, how it is held and bends, and its leaflets or fingers. Pure Python, no mesh.

They leave the top one after the other by the golden angle, the newest upright in the middle, and come down as they age. A
frond is held at its foot and bends by its own weight (core/vegetation/frond.py). One that would run into the trunk, or hang
too near the ground, is held a little higher.
"""
import math
from typing import NamedTuple

from core.mesh import Vec3, add, cross, lerp, norm, scale
from core.streams import Stream, Streams
from core.vegetation.frond import Blade, Fan, Ray, Rib, bent

from .kinds import Feather, Palm, Palmate
from .spec import PalmSpec
from .structure import Stem, Variants, around, seeded_by

GOLDEN = math.radians(137.5)
UPRIGHT = 86.0          # the newest frond's angle over the horizontal, degrees
HIGHER = 6.0            # by which a frond is held higher when it is in the way, degrees
STEPS, STALK_STEPS = 14, 7      # of the line of a feather leaf's rib, and of a fan's
OFF_TRUNK = 0.03        # a frond stays this far off the trunk, once it has left it, m
COSTA = 0.3             # how far a fan's stalk runs on under its blade, a share of that
DEAD_PER_METRE = 15     # leaves in a metre of skirt


class Frond(NamedTuple):
    place: int              # from the newest, 0; dead ones after the living
    age: float              # 0 the newest to 1 the oldest living
    dead: bool
    rib: Rib
    stalk: float            # the share of it without leaflets, or before the fan
    blades: tuple[Blade, ...]
    fan: Fan | None
    tone: float             # of its own, 0 to 1
    foot: float             # how far along the trunk it leaves, m


class _Held(NamedTuple):
    """How one frond is held."""
    place: int
    age: float
    dead: bool
    foot: float
    azimuth: float
    rise: float             # degrees over the horizontal
    length: float
    sag: float
    turn: float
    twist: float


def plan_crown(spec: PalmSpec, v: Variants, stem: Stem, skirt: float) -> tuple[Frond, ...]:
    species, seeded = spec.species, seeded_by(spec)
    how, size = species.crowns[v.crown], seeded("crown")
    count = round(size.draw((how.count[0] - 0.49, how.count[1] + 0.49)))
    lowest, early, sag = size.draw(how.lowest), size.draw(how.early), size.draw(how.sag)
    length, turned, wind = size.draw(species.frond), size.draw((0.0, 2 * math.pi)), size.draw((0.0, 2 * math.pi))
    stalk, whole = size.draw(species.stalk), size.draw(species.leaf.blade if isinstance(species.leaf, Palmate) else species.leaf.leaflet)
    held = []
    for k in range(count):
        dice, age = seeded("frond", k), (k + 0.5) / count
        azimuth = turned + k * GOLDEN + dice.draw((-0.16, 0.16))
        blown = how.blown * math.sin(wind - azimuth)
        grown = 0.55 + 0.45 * min(1.0, age / 0.1)
        held.append(_Held(k, age, False, stem.length - species.clasp * age ** 0.8, azimuth + 0.7 * blown,
                          UPRIGHT + (lowest - UPRIGHT) * age ** early + dice.draw((-8.0, 8.0)) * min(1.0, 4 * age),
                          length * grown * dice.draw((0.92, 1.05)), sag * (0.5 + 0.5 * min(1.0, 1.4 * age)) * dice.draw((0.72, 1.28)),
                          0.8 * blown + dice.draw((-0.3, 0.3)), dice.draw((-0.8, 0.8)) * min(1.0, 3 * age)))
    dead = _dead(v, species, stem, skirt, seeded)
    for k, foot in enumerate(dead):
        dice = seeded("dead frond", k)
        held.append(_Held(count + k, 1.0, True, foot, turned + (count + k) * GOLDEN + dice.draw((-0.3, 0.3)),
                          min(dice.draw((-80.0, -66.0)) + 35.0 * max(0.0, 1.0 - k / 14), -48.0), length * dice.draw((0.75, 0.98)), dice.draw((0.3, 0.8)),
                          dice.draw((-0.25, 0.25)), dice.draw((-0.9, 0.9))))
    return tuple(_frond(one, species, stem, stalk, whole, seeded) for one in held)


def skirt_of(v: Variants, stem: Stem, seeded: Streams) -> float:
    """The metres of trunk under the crown that a skirt of dead leaves covers: a tall palm has dropped most of it."""
    if v.dead != "skirt":
        return 0.0
    share = seeded("skirt").share()
    return stem.length * (0.12 + 0.3 * share) if stem.length < 11.0 else 1.0 + 2.6 * share


def _dead(v: Variants, species: Palm, stem: Stem, skirt: float, seeded: Streams) -> list[float]:
    """Where along the trunk each dead frond leaves it."""
    under = stem.length - species.clasp
    if v.dead == "few":
        few = round(seeded("dead count").draw((species.hanging[0] - 0.49, species.hanging[1] + 0.49)))
        return [under - 0.02 * k for k in range(few)]
    top = under + 0.6 * species.clasp if skirt else under           # its first leaves are still among the living
    return [top - (k + 0.5) / DEAD_PER_METRE for k in range(round(DEAD_PER_METRE * (skirt + top - under)))]


def _frond(held: _Held, species: Palm, stem: Stem, stalk: float, whole: float, seeded: Streams) -> Frond:
    """`whole` is the longest leaflet of this palm's, or its fan's blade."""
    leaf, p = species.leaf, stem.at(held.foot)
    middle, radius, way = p
    out = around(way, held.azimuth)
    foot = add(middle, scale(out, 0.6 * radius * min(1.0, 5 * held.age)))
    axis = norm(lerp(way, (0.0, 0.0, 1.0), 0.5))
    out = around(axis, held.azimuth)
    fan = isinstance(leaf, Palmate)
    dice = seeded("leaf", held.place)
    tone = dice.share()
    whole *= dice.draw((0.95, 1.03))
    blade = whole if fan else 0.0
    length, steps = held.length + COSTA * blade, STALK_STEPS if fan else STEPS
    stalk = held.length / length if fan else stalk
    hangs = blade if fan else 0.6 * whole      # under the rib
    rise = held.rise
    while True:
        e = math.radians(rise)
        points, ups = bent(foot, add(scale(out, math.cos(e)), scale(axis, math.sin(e))),
                           add(scale(axis, math.cos(e)), scale(out, -math.sin(e))), length, steps, held.sag, 0.75, held.turn, held.twist)
        # all keep off the trunk, dead ones too, but the newest, which stand over its end
        clear = min(stem.outside(q) for q in points[2:]) > OFF_TRUNK if held.age > 0.2 else True
        if clear and min(q[2] for q in points) - hangs > species.clear or rise > 60.0:
            break
        rise += HIGHER
    halves = tuple(_half(k / steps, stalk, species.rib) for k in range(steps + 1))
    rib = Rib(points, ups, halves)
    return Frond(held.place, held.age, held.dead, rib, stalk, () if fan else _leaflets(rib, held, stalk, whole, leaf, species, seeded("leaflets", held.place)),
                 _fan(rib, held, stalk, blade, leaf, seeded("fingers", held.place)) if fan else None, tone, held.foot)


def _half(share: float, stalk: float, rib: tuple[float, float]) -> float:
    if share < stalk:
        return rib[0] + (rib[1] - rib[0]) * (share / stalk) ** 0.6
    return rib[1] * (1.0 - 0.75 * (share - stalk) / (1.0 - stalk))


def _leaflets(rib: Rib, held: _Held, stalk: float, longest: float, leaf: Feather, species: Palm, dice: Stream) -> tuple[Blade, ...]:
    """The leaflets to either side of the rib, denser and shorter towards its tip, hanging more as the frond ages. Of an old
    one the wind has taken some, whole runs of them."""
    age = held.age
    width = dice.draw(leaf.width)
    count = round(dice.draw(leaf.side))
    open_ = min(1.0, 0.25 + age / 0.08)         # the newest is still folded
    hang = leaf.hang * age ** 1.3 * dice.draw((0.6, 1.3)) + (25.0 if held.dead else 0.0)
    sag = (leaf.sag[0] + (leaf.sag[1] - leaf.sag[0]) * age) * (1.4 if held.dead else 1.0)
    taken = species.torn * max(0.0, dice.draw((-1.0, 1.0))) * min(1.0, max(0.0, 2 * age - 0.7)) + (0.15 if held.dead else 0.0)
    gaps = [(dice.share(), dice.draw((0.2, 0.5)) * taken) for _ in range(4)]     # two on each side: the middle, and how wide
    first, last, peak = leaf.profile
    blades = []
    for k in range(count):
        u = (k + 0.5) / count
        share = stalk + (1.0 - stalk) * (1.0 - (1.0 - u) ** 1.15)
        p, way, up = rib.at(share)
        across = cross(way, up)
        long_ = first + (1.0 - first) * math.sin(math.pi / 2 * u / peak) if u < peak else (
            last + (1.0 - last) * math.cos(math.pi / 2 * (u - peak) / (1.0 - peak)) ** 0.8)
        off = _bend(leaf.off, u) * open_
        for side in (0, 1):
            shift, lift, size, swing = (dice.draw((-1.0, 1.0)) for _ in range(4))
            if any(abs(u - at) < wide / 2 for at, wide in gaps[2 * side:2 * side + 2]):
                continue
            rank = leaf.ranks[(k + 2 * side) % len(leaf.ranks)]
            a = math.radians(off + leaf.untidy * shift * open_)
            b = math.radians((rank + leaf.untidy * lift - hang) * open_)
            sign = 1.0 if side else -1.0
            aside = add(scale(across, sign * math.cos(b)), scale(up, math.sin(b)))
            along = norm(add(scale(way, math.cos(a)), scale(aside, math.sin(a))))
            face = scale(cross(aside, way), sign)       # the rib's upper side, tilted with the leaflet: the two halves mirror each other
            face = norm(add(face, scale(cross(along, face), 0.25 * swing)))
            blades.append(Blade(p, along, face, longest * long_ * (1.0 + 0.07 * size), width * (0.55 + 0.45 * long_), sag * long_))
    return tuple(blades)


def _bend(three: tuple[float, float, float], u: float) -> float:
    a, b, c = three
    return a + (b - a) * u / 0.5 if u < 0.5 else b + (c - b) * ((u - 0.5) / 0.5) ** 1.5


def _fan(rib: Rib, held: _Held, stalk: float, blade: float, leaf: Palmate, dice: Stream) -> Fan:
    middle, way, up = rib.at(stalk)
    across = cross(way, up)
    fingers = round(dice.draw(leaf.fingers))
    if held.dead:
        fingers = round(0.55 * fingers)         # shrivelled: one is drawn for two
    spread = math.radians(dice.draw(leaf.spread)) * (0.32 if held.dead else min(1.0, 0.12 + held.age / 0.1))
    split, cup = dice.draw(leaf.split), dice.draw((-0.1, 0.35)) * (1.0 - held.age)
    sag = leaf.sag[0] + (leaf.sag[1] - leaf.sag[0]) * held.age ** 0.8
    rays = []
    for k in range(fingers):
        turn = spread * ((k + 0.5) / fingers - 0.5)
        size, droop = dice.draw((0.95, 1.0)), dice.draw((0.7, 1.3))
        out = add(scale(way, math.cos(turn)), scale(across, math.sin(turn)))
        out = norm(add(out, scale(up, cup * abs(math.sin(turn / 2)))))
        rays.append(Ray(out, blade * size * (0.72 + 0.28 * math.cos(turn / 2)), sag * droop))
    return Fan(middle, up, tuple(rays), split, leaf.pleat * (1.8 if held.dead else 1.0))

