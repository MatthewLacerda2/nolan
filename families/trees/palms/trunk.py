"""The mesh of a palm's trunk and of the old leaf bases on it, with their colours. Pure Python.

A trunk is ringed with the scars of its leaves, each ring a small step and its line in the colours; or covered in the diamonds
that cut leaf bases leave, each a low point of its own. Both are deep enough to show in its outline. At level 1 a scar is
drawn with two rings for three; at level 2, where they would run together, a trunk is plain and as light as all of its bark was.
"""
import math
from dataclasses import dataclass
from typing import NamedTuple

from core.mesh import FULL, Detail, Mesh, MeshBuilder, Vec3, add, cross, lerp, norm, scale
from core.streams import Streams
from core.vegetation.coarser import kept
from core.vegetation.paint import linear, noise
from core.vegetation.wood import ROLE, STEP

from .crown import GOLDEN
from .kinds import Palm
from .structure import Stem, Variants, around, beside

SIDES = 16              # round a ringed trunk
DIAMOND = 0.21          # how wide one is, about, m
LEVEL = 1.1             # the metres of trunk over which its rings turn from level, on the ground, to square to it
BOOTS = {"none": (0.0, 0.0), "some": (0.35, 1.3), "long": (2.0, 6.0)}       # metres of trunk under the crown that carry them
PER_METRE = 26          # boots
STUBBY = 0.6            # the share of the boots at level 2, each one face
BARE = 1.0              # the metres of trunk from the ground that carry none
FOOT = 0.7              # the height up to which the trunk's foot is darker, m
TIP = 0.08              # how far the trunk's end stands over its top, m


class Boot(NamedTuple):
    """The base of a leaf that is gone."""
    gone: float         # how far along the trunk it sits, m
    azimuth: float
    length: float
    rise: float         # its angle off the trunk, degrees


@dataclass(frozen=True)
class Bark:
    scars: tuple[float, ...]    # how far along the trunk each ring, or row of diamonds, is, m
    around: int                 # diamonds in a row
    boots: tuple[Boot, ...]
    salt: int                   # where it is uneven, and where its patches lie


def plan_bark(v: Variants, stem: Stem, species: Palm, skirt: float, seeded: Streams) -> Bark:
    """`skirt` is the metres under the crown that dead leaves hide: the boots are under it."""
    trunk, dice = species.trunk, seeded("scars")
    low, high = trunk.scars
    diamonds = trunk.surface == "diamonds"
    scars, gone = [], 0.0 if diamonds else 0.12
    while gone < stem.length - 0.02:
        scars.append(gone)
        step = low + (high - low) * gone / stem.length
        gone += step / 2 if diamonds else step * dice.draw((0.75, 1.25))
    if diamonds:
        scars = [s * stem.length / scars[-1] for s in scars]
    size, under = seeded("boot length"), stem.length - species.clasp - skirt
    metres = min(size.draw(BOOTS[v.boots]), 0.6 * stem.length, under - BARE)
    boots = []
    for k in range(round(metres * PER_METRE)):
        one = seeded("boot", k)
        boots.append(Boot(under - k / PER_METRE, k * GOLDEN + one.draw((-0.12, 0.12)), one.draw((0.16, 0.3)), one.draw((16.0, 34.0))))
    return Bark(tuple(scars), max(8, round(math.pi * stem.breast / DIAMOND)), tuple(boots), int(seeded("bark").draw((0, 1e6))))


class _Trunk:
    """The mesh so far, with a colour and a place on the bark for each vertex."""

    def __init__(self, stem: Stem, species: Palm, bark: Bark) -> None:
        self.stem, self.trunk, self.bark = stem, species.trunk, bark
        self.tone = {name: linear(c) for name, c in species.bark.items()}
        self.fibre = species.clasp
        self.mb, self.colors, self.flat = MeshBuilder(), [], []

    def place(self, gone: float, turn: float, out: float, color: Vec3) -> int:
        """A vertex `out` metres over the trunk's surface."""
        middle, radius, way = self.stem.at(gone)
        level = min(1.0, gone / LEVEL)
        way = norm(lerp((0.0, 0.0, 1.0), way, level * level * (3 - 2 * level)))
        aside = around(way, turn)
        p = add(middle, scale(aside, radius))
        uneven = self.trunk.wild * radius * 2 * (noise(p, 0.35, self.bark.salt) - 0.5)
        p = add(p, scale(aside, out + uneven))
        patch = noise((p[0], p[1], 0.35 * p[2]), 0.16, self.bark.salt + 1)
        color = lerp(color, self.tone["pale"], 0.55 * max(0.0, patch - 0.35))
        color = lerp(color, self.tone["foot"], 0.75 * max(0.0, 1.0 - gone / FOOT))
        color = lerp(color, self.tone["crown"], min(0.8, max(0.0, 1.0 - (self.stem.length - gone) / (1.6 * self.fibre))))
        self.colors.append(color)
        self.flat.append((turn * self.stem.breast / 2, gone))
        return self.mb.vert((p[0], p[1], max(0.0, p[2]) if gone > 0.0 else 0.0))

    def tip(self) -> int:
        p, _, way = self.stem.at(self.stem.length)
        self.colors.append(self.tone["crown"])
        self.flat.append((0.0, self.stem.length + TIP))
        return self.mb.vert(add(p, scale(way, TIP)))

    def face(self, *idx: int) -> None:
        self.mb.face(idx, ROLE)


def trunk_mesh(stem: Stem, species: Palm, bark: Bark, level: int = 0, detail: Detail = FULL) -> tuple[Mesh, list[Vec3]]:
    """The trunk and its boots at a level of detail, `detail` what that gives a trunk of this size, and a colour per vertex."""
    made, forked = _Trunk(stem, species, bark), species.trunk.surface != "diamonds"
    if level == 2:
        _plain(made, detail)
        for k in kept(len(bark.boots), STUBBY):
            _flap(made, bark.boots[k])
    else:
        (_ringed if forked else _diamonds)(made, level)
        for boot in bark.boots:
            _boot(made, boot, forked)
    mesh = made.mb.mesh()
    girth = math.pi * stem.breast
    uvs = []
    for face in mesh.faces:
        around_ = [made.flat[i] for i in face]
        most = max(u for u, _ in around_)
        uvs.append(tuple((u + girth if most - u > girth / 2 else u, v) for u, v in around_))      # over the seam
    return Mesh(mesh.verts, mesh.faces, mesh.roles, tuple(uvs)), made.colors


def _ringed(made: _Trunk, level: int) -> None:
    n, relief, tone = (10 if level else SIDES), made.trunk.relief, made.tone
    old, scar, pale = tone["old"], tone["scar"], tone["pale"]
    drawn = ((0.0, relief, old), (0.3, -0.3 * relief, scar), (0.5, 0.0, pale))      # how far to the next scar, m out, colour
    if level:       # as light in the mean
        drawn = ((0.0, relief / 2, lerp(old, pale, 0.5)), (0.4, -relief / 4, _mixed(tone, 0.3, 0.5, 0.2)))
    turns = [2 * math.pi * s / n for s in range(n)]
    scars = made.bark.scars
    rings = [[made.place(0.0, t, 0.0, tone["foot"]) for t in turns]]
    for k, (gone, after) in enumerate(zip(scars, (*scars[1:], made.stem.length))):
        step = after - gone
        tilt = [0.12 * step * math.cos(t - k * GOLDEN) for t in turns]          # a leaf's scar is a little lower on one side
        for at, out, color in drawn:
            rings.append([made.place(min(made.stem.length, gone + at * step + d), t, out, color) for t, d in zip(turns, tilt)])
    _skin(made, rings)


def _mixed(tone: dict[str, Vec3], old: float, scar: float, pale: float) -> Vec3:
    """A colour of so much of each of a ringed bark's."""
    return tuple(old * a + scar * b + pale * c for a, b, c in zip(tone["old"], tone["scar"], tone["pale"]))


def _skin(made: _Trunk, rings: list[list[int]]) -> None:
    """The faces from ring to ring, and to the trunk's tip."""
    n = len(rings[0])
    for one, two in zip(rings, rings[1:]):
        for s in range(n):
            made.face(one[s], one[(s + 1) % n], two[(s + 1) % n], two[s])
    end = made.tip()
    for s in range(n):
        made.face(rings[-1][s], rings[-1][(s + 1) % n], end)


def _plain(made: _Trunk, detail: Detail) -> None:
    """A trunk without scars, rings only where its line, its width or its patches need one; its colour and how far it stands
    out are the mean of the bark's."""
    stem, tone, n = made.stem, made.tone, detail.turn(SIDES, 4)
    if made.trunk.surface == "diamonds":
        out, color = made.trunk.relief / 3, lerp(tone["scar"], tone["old"], 1 / 3)
    else:
        out, color = 0.0, _mixed(tone, 0.4, 0.25, 0.35)
    gone, patched = 0.0, []
    for k, at in enumerate(stem.walk):
        if at - gone >= STEP * detail.slack:
            gone = at
            patched.append(k)
    keep = detail.kept([(p, (p[0], p[1], p[2] + r)) for p, r in zip(stem.points, stem.radii)], patched)
    _skin(made, [[made.place(stem.walk[k], 2 * math.pi * s / n, out if k else 0.0, color) for s in range(n)] for k in keep])


def _diamonds(made: _Trunk, _level: int) -> None:
    n, rows, tone = made.bark.around, made.bark.scars, made.tone
    half = math.pi / n
    grid = [[made.place(gone, 2 * half * s + half * (j % 2), 0.0, tone["scar"]) for s in range(n)] for j, gone in enumerate(rows)]
    length = made.stem.length

    def beyond(j: int, s: int) -> int:
        """The vertex of a neighbouring row that is halfway between the vertices s and s + 1 of row j."""
        return s if j % 2 == 0 else (s + 1) % n
    for s in range(n):
        made.face(grid[0][s], grid[0][(s + 1) % n], grid[1][beyond(0, s)])
    for j in range(1, len(rows) - 1):
        fresh = max(0.0, 1.0 - (length - rows[j]) / 2.2)        # the newest stand out the most
        for s in range(n):
            turn = 2 * half * s + half * (j % 2) + half
            tall = made.trunk.relief * (0.6 + 1.5 * fresh) * (0.7 + 0.6 * noise((3.0 * s, 0.7 * j, 0.0), 1.0, made.bark.salt + 2))
            middle = made.place(rows[j] + 0.45 * (rows[j + 1] - rows[j]), turn, tall, tone["old"])
            left, right = grid[j][s], grid[j][(s + 1) % n]
            low, high = grid[j - 1][beyond(j, s)], grid[j + 1][beyond(j, s)]
            for a, b in ((low, right), (right, high), (high, left), (left, low)):
                made.face(a, b, middle)
    last, j, end = grid[-1], len(rows) - 1, made.tip()
    for s in range(n):
        made.face(last[(s + 1) % n], last[s], grid[j - 1][beyond(j, s)])
        made.face(last[s], last[(s + 1) % n], end)


def _boot(made: _Trunk, boot: Boot, forked: bool) -> None:
    """A stub that stands off the trunk, on two legs where the leaf's base has split."""
    middle, radius, way = made.stem.at(boot.gone)
    a = math.radians(boot.rise)

    def leave(turn: float) -> tuple[Vec3, Vec3, Vec3]:
        out = around(way, boot.azimuth + turn)
        return out, beside(way, out), add(scale(way, math.cos(a)), scale(out, math.sin(a)))
    out, aside, up = leave(0.0)
    wide = min(0.075, 0.4 * radius)
    apex = add(add(middle, scale(out, 0.94 * radius)), scale(up, 0.55 * boot.length))
    end = add(apex, scale(up, 0.45 * boot.length))
    if not forked:
        _bar(made, (add(add(middle, scale(out, 0.9 * radius)), scale(way, -0.05)), end), (1.3 * wide, 0.9 * wide), 0.028, aside, out, boot)
        return
    for side in (-1.0, 1.0):
        foot, _, _ = leave(side * 0.62)
        start = add(add(middle, scale(foot, 0.93 * radius)), scale(way, -0.12 * boot.length))
        _bar(made, (start, add(apex, scale(aside, side * 0.012))), (0.3 * wide, 0.42 * wide), 0.012, aside, out, boot)
    _bar(made, (add(apex, scale(up, -0.03)), end), (0.62 * wide, 0.5 * wide), 0.014, aside, out, boot)


def _flap(made: _Trunk, boot: Boot) -> None:
    """A stub's outer face alone, which is all of it that is a point or two of the picture wide."""
    middle, radius, way = made.stem.at(boot.gone)
    out, a, wide = around(way, boot.azimuth), math.radians(boot.rise), min(0.075, 0.4 * radius) / math.sqrt(STUBBY)
    aside, foot = beside(way, out), add(middle, scale(out, radius))
    end = add(foot, scale(add(scale(way, math.cos(a)), scale(out, math.sin(a))), boot.length))
    corners = []
    for p, u, share in ((foot, -wide, 0.25), (foot, wide, 0.25), (end, 0.6 * wide, 0.6), (end, -0.6 * wide, 0.6)):
        made.colors.append(lerp(made.tone["crown"], made.tone["pale"], share))
        made.flat.append((u, boot.gone + (boot.length if p is end else 0.0)))
        corners.append(made.mb.vert(add(p, scale(aside, u))))
    made.face(*corners)


def _bar(made: _Trunk, ends: tuple[Vec3, Vec3], halves: tuple[float, float], thick: float, aside: Vec3, out: Vec3, boot: Boot) -> None:
    """A flat stub from inside the trunk, closed at its far end."""
    way = norm(tuple(b - a for a, b in zip(*ends)))
    across = norm(cross(cross(way, aside), way))
    over = cross(across, way)
    over = over if sum(a * b for a, b in zip(over, out)) > 0 else scale(over, -1.0)
    rings = []
    for k, (p, half) in enumerate(zip(ends, halves)):
        ring = []
        for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            made.colors.append(lerp(made.tone["crown"], made.tone["pale"], 0.25 + 0.35 * k))
            made.flat.append((u * half, boot.gone + k * boot.length))
            ring.append(made.mb.vert(add(p, add(scale(across, u * half), scale(over, v * thick)))))
        rings.append(ring)
    one, two = rings
    ways = cross(tuple(b - a for a, b in zip(made.mb.verts[one[0]], made.mb.verts[one[1]])), tuple(b - a for a, b in zip(made.mb.verts[one[1]], made.mb.verts[one[2]])))
    straight = sum(a * b for a, b in zip(ways, way)) > 0       # the ring runs counter-clockwise seen from the far end
    for s in range(4):
        quad = (one[s], one[(s + 1) % 4], two[(s + 1) % 4], two[s])
        made.face(*(quad if straight else quad[::-1]))
    made.face(*(two if straight else two[::-1]))
