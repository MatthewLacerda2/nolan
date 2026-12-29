"""Large leaves, seen close and shaped one by one: a rib that bends by its own weight, with narrow blades along it (a feather
leaf) or a pleated fan at its end. Pure Python.

A plan holds them as data (`Rib`, `Blade`, `Fan`) and a `Foliage` turns them into one mesh with a colour per vertex, dark at
a blade's foot or dry at its tip as the plant's own colours say. Blades and fans are single sheets, seen from both sides; a
rib is a thin tube, open where it leaves the plant.

At a coarser level a leaf has fewer and wider blades, each of two triangles or one (`BLADES`), and a fan no pleats and in the end
fewer fingers (`FINGERS`), over the area they had; a rib keeps the points that the level's slack tells apart.
"""
import math
from collections.abc import Sequence
from typing import NamedTuple

from core.mesh import FULL, Detail, Mesh, Vec3, add, cross, dot, lerp, norm, scale, sub

from .coarser import kept
from .leaf import ROLE

Tint = tuple[Vec3, Vec3]                # the colours of a part's foot and of its tip, linear
# (how far along a blade, its width there), by how many cuts it has between its foot and its tip
OUTLINES: dict[int, tuple[tuple[float, float], ...]] = {1: ((0.38, 1.0),), 2: ((0.24, 1.0), (0.66, 0.78))}
KITE, CHIP = 0, -1          # a blade of fewer triangles than one cut makes: two, which meet along its rib or, where it bends, across it, or one
# what a blade is at levels 1 and 2, by its cuts at level 0, and the share of them that is left there
BLADES: dict[int, tuple[tuple[int, float], tuple[int, float]]] = {2: ((1, 0.66), (KITE, 0.35)), 1: ((KITE, 0.66), (CHIP, 0.4))}
FINGERS = (1.0, 0.6)    # the share of a fan's fingers that is left there
VALLEY = 0.72           # the colour of a fan's folds on their low side, of the rest's
KEEL = 1.1              # how deep a rib is under its flat top, of its half width
FLAT = 1.24             # a rib's top alone is so much wider, to be as wide in the picture, from all sides together, as with its keel


class Rib(NamedTuple):
    """The line a large leaf grows along."""
    points: tuple[Vec3, ...]
    ups: tuple[Vec3, ...]       # its upper side at each, square to the line
    halves: tuple[float, ...]   # half its width at each, m

    def at(self, share: float) -> tuple[Vec3, Vec3, Vec3]:
        """The point, the way on and the upper side, a share of the way along."""
        place = min(max(share, 0.0), 1.0) * (len(self.points) - 1)
        k = min(int(place), len(self.points) - 2)
        t = place - k
        way = norm(sub(self.points[k + 1], self.points[k]))
        up = lerp(self.ups[k], self.ups[k + 1], t)
        return lerp(self.points[k], self.points[k + 1], t), way, norm(sub(up, scale(way, dot(up, way))))


class Blade(NamedTuple):
    """A narrow blade folded along its middle."""
    foot: Vec3
    along: Vec3
    face: Vec3          # its upper side, square to `along`
    length: float
    width: float
    sag: float          # how far it would turn down by its own weight, held level, radians


class Ray(NamedTuple):
    """One finger of a fan, from the fan's middle to its own tip."""
    way: Vec3
    length: float
    sag: float


class Fan(NamedTuple):
    middle: Vec3
    face: Vec3
    rays: tuple[Ray, ...]       # in order across the blade
    split: float                # how far out the fingers part, a share of their length
    pleat: float                # how deep it is folded, a share of a finger's width


def fall(way: Vec3, angle: float) -> Vec3:
    """A direction turned down by its weight: by `angle` where it is level, not at all where it hangs."""
    x, y, z = way
    return norm((x + angle * z * x, y + angle * z * y, z - angle * (1.0 - z * z)))


def bent(start: Vec3, way: Vec3, up: Vec3, length: float, steps: int, sag: float, limp: float = 1.0, turn: float = 0.0,
         twist: float = 0.0, arch: float = 0.0) -> tuple[tuple[Vec3, ...], tuple[Vec3, ...]]:
    """The line of a rib held at its foot, and its upper side at each point. Held level it would turn down by `sag` radians in
    all, the more of it towards its tip the greater `limp`; `turn` bends it to its left and `twist` turns it about itself.
    `arch` bends it towards its upper side as it has grown, whichever way it hangs: a petal's cup."""
    points, ups = [start], [norm(sub(up, scale(way, dot(up, way))))]
    for k in range(steps):
        share = ((k + 1) / steps) ** (1.0 + limp) - (k / steps) ** (1.0 + limp)
        left = cross(ups[-1], way)
        way = norm(add(fall(way, sag * share), scale(left, turn / steps)))
        up = norm(sub(ups[-1], scale(way, dot(ups[-1], way))))
        if arch:
            way, up = (add(scale(way, math.cos(arch / steps)), scale(up, math.sin(arch / steps))),
                       add(scale(up, math.cos(arch / steps)), scale(way, -math.sin(arch / steps))))
        points.append(add(points[-1], scale(way, length / steps)))
        side = cross(way, up)
        ups.append(add(scale(up, math.cos(twist / steps)), scale(side, math.sin(twist / steps))))
    return tuple(points), tuple(ups)


def blade_line(blade: Blade, cuts: int) -> list[tuple[Vec3, Vec3]]:
    """(point, way on) at a blade's foot, at each cut and at its tip."""
    stops = (0.0, *(at for at, _ in OUTLINES[cuts]), 1.0)
    p, way = blade.foot, blade.along
    line = [(p, way)]
    for a, b in zip(stops, stops[1:]):
        way = fall(way, blade.sag * (b * b - a * a))
        p = add(p, scale(way, (b - a) * blade.length))
        line.append((p, way))
    return line


def _area(cuts: int, fold: float) -> float:
    """Of a blade, for its length and width: a CHIP lies flat."""
    ends = ((0.0, 0.0), *OUTLINES[cuts], (1.0, 0.0)) if cuts > 0 else ((0.0, 0.0), (1.0, 1.0))
    return sum((b - a) * (one + two) / 2 for (a, one), (b, two) in zip(ends, ends[1:])) * (1.0 if cuts == CHIP else math.hypot(1.0, fold))


def _seen(rib: Rib, places: Sequence[int]) -> float:
    """The area of a rib's picture, half of it, drawn through some of its points down to a tip."""
    ends = [(rib.points[k], rib.halves[k]) for k in places]
    ends[-1] = ends[-1][0], 0.0
    return sum(math.dist(p, q) * (a + b) for (p, a), (q, b) in zip(ends, ends[1:]))


def fan_lines(fan: Fan) -> list[list[Vec3]]:
    """The middle line of each finger: halfway to where they part, there, halfway on, and its tip."""
    stops, lines = (0.0, fan.split / 2, fan.split, (1.0 + fan.split) / 2, 1.0), []
    for ray in fan.rays:
        p, way, line = fan.middle, ray.way, []
        for a, b in zip(stops, stops[1:]):
            way = fall(way, ray.sag * (b ** 3 - a ** 3))
            p = add(p, scale(way, (b - a) * ray.length))
            line.append(p)
        lines.append(line)
    return lines


def _between(rays: tuple[Ray, ...], place: float) -> Ray:
    """The finger a fan has at a place among those of the plan."""
    k = min(int(place), len(rays) - 2)
    one, two, t = rays[k], rays[k + 1], place - k
    return Ray(norm(lerp(one.way, two.way, t)), one.length + (two.length - one.length) * t, one.sag + (two.sag - one.sag) * t)


class Foliage:
    """The mesh so far, of one role, at a level of detail; `detail` is that level's for the object."""

    def __init__(self, detail: Detail = FULL, level: int = 0) -> None:
        self.detail, self.level = detail, level
        self.verts: list[Vec3] = []
        self.faces: list[tuple[int, ...]] = []
        self.uvs: list[tuple] = []
        self.colors: list[Vec3] = []
        self.sharp: list[tuple[int, int]] = []

    def _faces(self, faces, flat: list[tuple[float, float]], first: int) -> None:
        """Faces that count from the vertex `first`, `flat` the UV of each of those."""
        for face in faces:
            self.faces.append(tuple(first + i for i in face))
            self.uvs.append(tuple(flat[i] for i in face))

    def add(self, mesh: Mesh, color: Vec3) -> None:
        """A small thing beside the leaves, such as a fruit, in one colour; its UVs a spot in the middle of a leaf's."""
        first = len(self.verts)
        self.verts += mesh.verts
        self.colors += [color] * len(mesh.verts)
        self.faces += [tuple(first + i for i in face) for face in mesh.faces]
        self.uvs += [tuple((0.45 + 0.1 * k / len(face), 0.5 + 0.05 * (k % 2)) for k in range(len(face))) for face in mesh.faces]

    def rib(self, rib: Rib, tint: Tint, thin: bool = False) -> None:
        """Flat above, keeled below, down to a point. At a coarser level one so `thin` that its keel does not show is its flat top alone."""
        first, last = len(self.verts), len(rib.points) - 1
        keep = self.detail.kept([(p, add(p, scale(up, half))) for p, up, half in zip(*rib)]) if self.level else self._kept(last)
        wider = _seen(rib, range(last + 1)) / _seen(rib, keep) if self.level else 1.0      # as wide in the picture as all of it
        flat, round_ = [], 2 if thin and self.level else 3
        for k in keep[:-1]:
            p, up, half = rib.points[k], rib.ups[k], wider * (FLAT if round_ == 2 else 1.0) * rib.halves[k]
            way = norm(sub(rib.points[min(k + 1, last)], rib.points[max(k - 1, 0)]))
            side = cross(way, up)
            self.verts += [add(p, scale(side, half)), add(p, scale(side, -half)), add(p, scale(up, -KEEL * half))][:round_]
            self.colors += [lerp(*tint, k / last)] * round_
            flat += [(1.0, k / last), (0.0, k / last), (0.5, k / last)][:round_]
        self.verts.append(rib.points[-1])
        self.colors.append(tint[1])
        flat.append((0.5, 1.0))
        rings, sides, faces = len(keep) - 1, 3 if round_ == 3 else 1, []
        for r in range(rings - 1):
            for s in range(sides):
                a, b = round_ * r + s, round_ * r + (s + 1) % round_
                faces.append((a, a + round_, b + round_, b))
        end = round_ * rings
        faces += [(end - round_ + s, end, end - round_ + (s + 1) % round_) for s in range(sides)]
        self._faces(faces, flat, first)

    def _kept(self, last: int) -> list[int]:
        """Which of a rib's points this level draws, its two ends among them."""
        steps = self.detail.steps(last)
        return [round(last * k / steps) for k in range(steps + 1)]

    def blades(self, blades: tuple[Blade, ...], cuts: int, fold: float, tint: Tint, forms: tuple[tuple[int, float], tuple[int, float]] | None = None) -> None:
        """The blades of one leaf, those that this level keeps. `forms` is what they are at levels 1 and 2, if not as `BLADES` has it."""
        if self.level and blades:
            form, share = (forms or BLADES[cuts])[self.level - 1]
            some = [blades[k] for k in kept(len(blades), share)]
            had, has = (sum(one.length * one.width for one in own) for own in (blades, some))
            wider = _area(cuts, fold) * had / (_area(form, fold) * has)
            blades, cuts = [one._replace(width=wider * one.width) for one in some], form
        for one in blades:
            self.blade(one, cuts, fold, tint)

    def blade(self, blade: Blade, cuts: int, fold: float, tint: Tint) -> None:
        """Four triangles for one cut and eight for two, or a KITE or a CHIP. `fold` is how far its edges stand over its middle, of half its width;
        under it where negative."""
        if cuts <= 0:
            self._plain(blade, cuts, fold, tint)
            return
        cuts = self.detail.steps(cuts) if not self.level else cuts
        first, line = len(self.verts), blade_line(blade, cuts)
        side = cross(blade.along, blade.face)
        self.verts.append(blade.foot)
        self.colors.append(tint[0])
        flat, faces = [(0.5, 0.0)], []
        for (at, wide), (p, way) in zip(OUTLINES[cuts], line[1:]):
            half, face, color = wide * blade.width / 2, cross(side, way), lerp(*tint, at)
            over = scale(face, fold * half)
            self.verts += [add(add(p, scale(side, -half)), over), p, add(add(p, scale(side, half)), over)]
            self.colors += [color] * 3
            flat += [(0.5 - wide / 2, at), (0.5, at), (0.5 + wide / 2, at)]
        self.verts.append(line[-1][0])
        self.colors.append(tint[1])
        flat.append((0.5, 1.0))
        faces += [(0, 2, 1), (0, 3, 2)]
        for k in range(1, 3 * (cuts - 1), 3):
            faces += [(k, k + 1, k + 4, k + 3), (k + 1, k + 2, k + 5, k + 4)]
        k = 3 * cuts - 2
        faces += [(k, k + 1, k + 3), (k + 1, k + 2, k + 3)]
        self._faces(faces, flat, first)

    def _plain(self, blade: Blade, form: int, fold: float, tint: Tint) -> None:
        """A blade of two triangles, or of one, which is widest at its foot. Its ends are where those of a finer one are. One that
        hangs lower than its fold is deep bends across: along its rib its two triangles would span the bow of it."""
        first, line = len(self.verts), blade_line(blade, 1)
        side = cross(blade.along, blade.face)
        at = OUTLINES[1][0][0]
        p, way = line[1] if form == KITE else (add(blade.foot, scale(blade.along, 0.02 * blade.length)), blade.along)
        chord = sub(line[-1][0], blade.foot)
        bow = math.dist(p, add(blade.foot, scale(chord, dot(sub(p, blade.foot), chord) / dot(chord, chord))))
        deep = fold * blade.width / 2 if form == KITE and bow < abs(fold) * blade.width / 2 else 0.0
        over, half = scale(cross(side, way), deep), scale(side, blade.width / 2)
        edges = [add(add(p, scale(half, -1.0)), over), add(add(p, half), over)]
        if form == KITE:
            self.verts += [blade.foot, *edges, line[-1][0]]
            self.colors += [tint[0], *(lerp(*tint, at),) * 2, tint[1]]
            self._faces(((0, 3, 1), (0, 2, 3)) if deep else ((0, 2, 1), (1, 2, 3)), [(0.5, 0.0), (0.0, at), (1.0, at), (0.5, 1.0)], first)
            return
        self.verts += [*edges, line[-1][0]]
        self.colors += [lerp(*tint, at / 2)] * 2 + [tint[1]]        # so light that all of it is as a finer one's
        self._faces(((0, 1, 2),), [(0.0, 0.0), (1.0, 0.0), (0.5, 1.0)], first)

    def _flat_fan(self, fan: Fan, tint: Tint) -> None:
        """A fan without pleats: four triangles a finger, or two."""
        share = FINGERS[self.level - 1]
        count = max(5, round(share * len(fan.rays)))
        rays = [_between(fan.rays, (k + 0.5) / count * len(fan.rays) - 0.5) for k in range(count)]
        lines, first, flat, rows = fan_lines(fan._replace(rays=tuple(rays))), len(self.verts), [(0.5, 0.0)], []
        self.verts.append(fan.middle)
        self.colors.append(tint[0])
        for stop, v in ((0, fan.split / 2), (1, fan.split))[self.level - 1:]:
            middles = [line[stop] for line in lines]
            low = scale(fan.face, -fan.pleat / 2 * math.dist(middles[count // 2 - 1], middles[count // 2]) * share)
            ends = (lerp(middles[0], middles[1], -0.5), *(lerp(a, b, 0.5) for a, b in zip(middles, middles[1:])), lerp(middles[-1], middles[-2], -0.5))
            rows.append(range(len(flat), len(flat) + count + 1))
            self.verts += [add(p, low) for p in ends]
            self.colors += [scale(lerp(*tint, v), (1.0 + VALLEY) / 2)] * (count + 1)
            flat += [(k / count, v) for k in range(count + 1)]
        faces = []
        for k, line in enumerate(lines):
            tip = len(flat)
            self.verts.append(line[3])
            self.colors.append(tint[1])
            flat.append(((k + 0.5) / count, 1.0))
            faces.append((0, rows[0][k + 1], rows[0][k]))
            faces += [(near[k], near[k + 1], far[k + 1], far[k]) for near, far in zip(rows, rows[1:])]
            faces.append((rows[-1][k], rows[-1][k + 1], tip))
        self._faces(faces, flat, first)

    def fan(self, fan: Fan, tint: Tint) -> None:
        """Ten triangles a finger, eight from half the detail down. Neighbours share an edge as far as they are joined, the pleats' low side: a
        little darker, and shaded hard, or the pleats would not show."""
        if self.level:
            self._flat_fan(fan, tint)
            return
        first, count, lines = len(self.verts), len(fan.rays), fan_lines(fan)
        flat = [(0.5, 0.0)]
        self.verts.append(fan.middle)
        self.colors.append(tint[0])

        def lay(p: Vec3, u: float, v: float, shade: float = 1.0) -> int:
            self.verts.append(p)
            self.colors.append(scale(lerp(*tint, v), shade))
            flat.append((u, v))
            return len(flat) - 1
        rows = []
        for stop, v in ((0, fan.split / 2), (1, fan.split)):
            middles = [line[stop] for line in lines]
            gaps = [sub(b, a) for a, b in zip(middles, middles[1:])]
            low = scale(fan.face, -fan.pleat * math.dist(middles[count // 2 - 1], middles[count // 2]))
            edges = [add(p, low) for p in (add(middles[0], scale(gaps[0], -0.5)), *(lerp(a, b, 0.5) for a, b in zip(middles, middles[1:])),
                                          add(middles[-1], scale(gaps[-1], 0.5)))]
            rows.append(([lay(p, (k + 0.5) / count, v) for k, p in enumerate(middles)],
                         [lay(p, k / count, v, VALLEY) for k, p in enumerate(edges)]))
        faces = []
        (near, near_edges), (far, far_edges) = rows
        for k, line in enumerate(lines):
            m0, a0, b0, m1, a1, b1 = near[k], near_edges[k], near_edges[k + 1], far[k], far_edges[k], far_edges[k + 1]
            faces += [(0, m0, a0), (0, b0, m0), (a0, m0, m1, a1), (m0, b0, b1, m1)]
            self.sharp += [(first + i, first + j) for i, j in ((0, m0), (0, a0), (m0, m1), (a0, a1))]
            left, right = self.verts[first + a1], self.verts[first + b1]
            across = scale(sub(right, left), 0.3)
            if self.detail.steps(2) == 1:       # a finger that does not droop
                tip = lay(line[3], (k + 0.5) / count, 1.0)
                faces += [(a1, m1, tip), (m1, b1, tip)]
                continue
            v = (1.0 + fan.split) / 2
            a2, b2 = lay(sub(line[2], across), (k + 0.2) / count, v), lay(add(line[2], across), (k + 0.8) / count, v)
            tip = lay(line[3], (k + 0.5) / count, 1.0)
            faces += [(a1, m1, a2), (m1, b2, a2), (m1, b1, b2), (a2, b2, tip)]
        self._faces(faces, flat, first)

    def mesh(self) -> tuple[Mesh, list[Vec3]]:
        """All of it, and the colour of each vertex."""
        return Mesh(tuple(self.verts), tuple(self.faces), (ROLE,) * len(self.faces), tuple(self.uvs), tuple(self.sharp)), self.colors
