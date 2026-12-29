"""The mesh of a plant's wood: a tube along every branch, a stem's flare into the ground, and the
way each branch grows out of the one that carries it. Pure Python.

Where a branch leaves another, both tubes are drawn onto one surface, the smooth union of the two
(the distance to each, blended over a few centimetres), and take their normals from it. So they meet
in a fillet and no joint shows, though the mesh stays two tubes: what is inside the other is hidden.
Thin branches start inside the wood that carries them, without a fillet.

At a coarser level (core/levels.py) a line keeps the points that its `slack` tells apart, or that its bark's patches need,
a branch starts on the line its parent has there, and a fillet that would not show is left out. What is left is as wide in the
picture as before: a tube of fewer sides, or one that runs to its tip in fewer steps, is made so much thicker.
"""
import math
from collections.abc import Collection, Mapping
from typing import NamedTuple

from core.mesh import FULL, Detail, Mesh, Vec3, add, cross, dot, face_normal, lerp, norm, scale, sub

from .branches import Branch, Root

ROLE = "bark"
SIDES = ((0.2, 32), (0.09, 16), (0.028, 8), (0.009, 4), (0.0, 3))    # radius over -> sides, halving
CUTS = ((0.2, 0.09), (0.09, 0.13), (0.045, 0.2), (0.0, 1.0))         # radius over -> longest step, m
JOINED = 0.02                       # a branch thicker than this is blended into its parent, m
BLEND = 0.75                        # over this much of its radius
# where the rings of the flare are, as shares of its height
FLARE_RINGS = (0.0, 0.035, 0.08, 0.135, 0.2, 0.27, 0.34, 0.41, 0.48, 0.55, 0.62, 0.69, 0.76, 0.84, 0.92, 1.0)
THIN_FOOT = 0.05                    # a stem thinner than this at the ground, m, has its flare in FEW_RINGS steps, and follows its
#                                     line from there on, however slowly that climbs
FEW_RINGS = 4
CLEAR = 0.05                        # a stem on the ground rises at least this far over its foot, m
APART = 10.0                        # from branch to branch along the grain, m, so that no two have the same bark
PATCHED = 0.045                     # a branch thicker than this has patches in its bark: at a coarser level its rings are ..
STEP = 5.0                          # .. at most so many times the slack apart, or the patches would run together
SQUARE = 5.0                        # a thin tube over so many times the slack keeps its four sides: the corners of three would show
FILLET = 0.25                       # how far a blend stands off its two tubes, about, of the length it is blended over
TRIES = 3                           # a point that turns a face over goes half back so often, then all the way


def _of(table, radius: float):
    return next(value for over, value in table if radius >= over)


def _sides(detail: Detail, radius: float) -> int:
    """The points round a tube at its start, a number that halves down to its thin end's."""
    sides = _of(SIDES, radius)
    if sides == 4 and radius > SQUARE * detail.slack > 0.0:
        return sides
    return detail.turn(sides, max(1, sides // 4))


class Tube:
    """A branch's line cut finely enough to look round, with its radii. It starts at `start`, where the line of the one that
    carries it runs at this level."""

    def __init__(self, branch: Branch, detail: Detail, start: Vec3 | None = None, stay: Collection[int] = ()) -> None:
        self.points, self.radii, self.nodes = [], [], []        # nodes: where each point of the line is
        line, radii = branch.points if start is None else (start, *branch.points[1:]), branch.radii
        for k in range(len(line) - 1):
            a, b, c, d = line[max(k - 1, 0)], line[k], line[k + 1], line[min(k + 2, len(line) - 1)]
            cuts = detail.steps(math.ceil(math.dist(b, c) / _of(CUTS, radii[k])))
            self.nodes.append(len(self.points))
            for j in range(cuts):
                t = j / cuts
                self.points.append(_spline(a, b, c, d, t) if j else b)
                self.radii.append(radii[k] + (radii[k + 1] - radii[k]) * t)
        self.nodes.append(len(self.points))
        self.points.append(line[-1])
        self.radii.append(radii[-1])
        self.stands = [self.points[k] for k in self.nodes]      # where on this line a branch leaves each of those points
        if detail.slack:
            self._thin_out(detail, [self.nodes[k] for k in stay])

    def _thin_out(self, detail: Detail, stay: Collection[int]) -> None:
        """Keep the points that this level tells apart, and those that `stay`."""
        points, radii, seen = self.points, self.radii, self._seen()
        keep = detail.kept([(p, (p[0], p[1], p[2] + r)) for p, r in zip(points, radii)], [*_patches(points, radii, detail), *stay])
        self.points, self.radii = [points[k] for k in keep], [radii[k] for k in keep]
        thicker = seen / self._seen()
        self.radii = [thicker * r for r in self.radii]
        nodes, self.nodes, self.stands, at = self.nodes, [], [], 0
        for node in nodes:
            while at < len(keep) - 1 and keep[at + 1] <= node:
                at += 1
            a, b = points[keep[at]], points[keep[min(at + 1, len(keep) - 1)]]
            ab, near = sub(b, a), sub(points[node], a)
            t = min(1.0, max(0.0, dot(near, ab) / dot(ab, ab))) if a != b else 0.0
            self.nodes.append(at)
            self.stands.append(add(a, scale(ab, t)))

    def _seen(self) -> float:
        """The area of its picture, half of it: it narrows to a point from its last ring but one."""
        ends = (*self.radii[:-1], 0.0)
        return sum(math.dist(p, q) * (r + s) for p, q, r, s in zip(self.points, self.points[1:], ends, ends[1:]))

    def tangent(self, k: int) -> Vec3:
        return norm(sub(self.points[min(k + 1, len(self.points) - 1)], self.points[max(k - 1, 0)]))

    def at(self, length: float) -> tuple[Vec3, float, Vec3, int]:
        """The point, the radius and the direction so far along the line, and the next point's index."""
        for k in range(len(self.points) - 1):
            a, b = self.points[k], self.points[k + 1]
            step = math.dist(a, b)
            if length < step or k == len(self.points) - 2:
                t = min(1.0, length / step)
                return (add(a, scale(sub(b, a), t)), self.radii[k] + (self.radii[k + 1] - self.radii[k]) * t,
                        norm(add(scale(self.tangent(k), 1 - t), scale(self.tangent(k + 1), t))), k + 1)
            length -= step

    def near(self, p: Vec3, first: int, last: int) -> tuple[float, Vec3]:
        """How far a point is outside the surface between two rings, and the way out."""
        x, y, z = p
        points = self.points
        nearest, k = 1e18, first
        for i in range(first, last + 1):
            q = points[i]
            far = (q[0] - x) ** 2 + (q[1] - y) ** 2 + (q[2] - z) ** 2
            if far < nearest:
                nearest, k = far, i
        best = (1e18, (0.0, 0.0, 1.0))
        for i in range(max(first, k - 1), min(last, k + 1)):
            a, b = points[i], points[i + 1]
            ab, ap = sub(b, a), sub(p, a)
            t = min(1.0, max(0.0, dot(ap, ab) / dot(ab, ab)))
            out = sub(ap, scale(ab, t))
            far = math.sqrt(dot(out, out)) - self.radii[i] - (self.radii[i + 1] - self.radii[i]) * t
            if far < best[0]:
                best = (far, out)
        return best[0], norm(best[1])


def _patches(points: list[Vec3], radii: list[float], detail: Detail) -> list[int]:
    """The places along a line of which the patches in the bark need a ring each, where it is thick enough to have them."""
    out, gone = [], 0.0
    for k in range(1, len(points)):
        gone += math.dist(points[k - 1], points[k])
        if gone >= STEP * detail.slack:
            gone = 0.0
            if radii[k] >= PATCHED:
                out.append(k)
    return out


def _spline(a: Vec3, b: Vec3, c: Vec3, d: Vec3, t: float) -> Vec3:
    """Catmull and Rom's curve from b to c."""
    return tuple(0.5 * (2 * q + (r - p) * t + (2 * p - 5 * q + 4 * r - s) * t * t
                        + (3 * q - p - 3 * r + s) * t ** 3) for p, q, r, s in zip(a, b, c, d))


class _Ring(NamedTuple):
    """One of the rings a blend may move."""
    middle: Vec3
    radius: float
    ids: list[int]
    walk: int           # which of the tube's points it is nearest


class Wood:
    """The mesh so far. `normals` has those of the points on a blend; the rest are the faces'."""

    def __init__(self) -> None:
        self.verts: list[Vec3] = []
        self.faces: list[tuple[int, ...]] = []
        self.uvs: list[tuple] = []
        self.thick: list[float] = []        # the branch's radius at each vertex, for its colour
        self.grain: list[Vec3] = []         # and its place on the branch: across it, twice, and along it
        self.normals: dict[int, Vec3] = {}
        self.laid: dict[int, Vec3] = {}     # where a point that a blend moved was on its tube

    def ring(self, points: list[Vec3], radius: float, grain: list[Vec3]) -> list[int]:
        first = len(self.verts)
        self.verts += points
        self.grain += grain
        self.thick += [radius] * len(points)
        return list(range(first, first + len(points)))

    def band(self, one: list[int], two: list[int], v0: float, v1: float, girth: float) -> None:
        """Faces from ring to ring; the second may have half as many points."""
        n = len(two)
        for s in range(n):
            d, e = two[s], two[(s + 1) % n]
            u0, u2 = girth * s / n, girth * (s + 1) / n
            if len(one) == n:
                self.faces.append((one[s], one[(s + 1) % n], e, d))
                self.uvs.append(((u0, v0), (u2, v0), (u2, v1), (u0, v1)))
                continue
            a, b, c = one[2 * s], one[2 * s + 1], one[(2 * s + 2) % len(one)]
            u1 = (u0 + u2) / 2
            self.faces += [(a, b, d), (b, c, e), (b, e, d)]
            self.uvs += [((u0, v0), (u1, v0), (u0, v1)), ((u1, v0), (u2, v0), (u2, v1)),
                         ((u1, v0), (u2, v1), (u0, v1))]

    def tip(self, ring: list[int], point: Vec3, v0: float, v1: float, girth: float, start: float) -> None:
        n, end = len(ring), self.ring([point], 0.0, [(0.0, 0.0, start + v1)])[0]
        for s in range(n):
            u0, u1 = girth * s / n, girth * (s + 1) / n
            self.faces.append((ring[s], ring[(s + 1) % n], end))
            self.uvs.append(((u0, v0), (u1, v0), ((u0 + u1) / 2, v1)))

    def blend(self, rings: list[_Ring], own: Tube, other: Tube, first: int, last: int, over: float) -> None:
        """Move the points of `rings`, which are on the tube `own`, out onto its smooth union with the
        part of `other` between two of its rings."""
        for ring in rings:
            near = max(0, ring.walk - 3), min(len(own.points) - 1, ring.walk + 3)
            for i in ring.ids:
                p = self.verts[i]
                b, to = other.near(p, first, last)
                a = math.dist(p, ring.middle) - ring.radius
                if abs(a - b) >= over:
                    continue        # out of reach of the other, or deep in it
                for _ in range(6):
                    a, way = own.near(p, *near)
                    gap = max(over - abs(a - b), 0.0) / over
                    share = gap / 2 if a <= b else 1.0 - gap / 2        # the other's, in the way out
                    out = add(scale(way, 1.0 - share), scale(to, share))
                    slope = math.sqrt(dot(out, out))
                    field = min(a, b) - gap * gap * over / 4
                    if abs(field) < 2e-4 or slope < 0.15:
                        break
                    p = add(p, scale(out, -max(-0.3 * over, min(0.3 * over, field / slope)) / slope))
                    b, to = other.near(p, first, last)
                if abs(field) > 0.02 * over + 1e-3 or p[2] < 0.0:
                    continue
                self.laid.setdefault(i, self.verts[i])
                self.verts[i] = p
                self.normals[i] = norm(add(scale(self.normals.get(i, way), 1.0 - share), scale(to, share)))


    def unfold(self) -> None:
        """Move points of the blends back towards their tubes, until no face there is turned over."""
        faces = [f for f in self.faces if any(i in self.laid for i in f)]
        tries: dict[int, int] = {}
        look = faces
        while back := {i for f in look if self._over(f) for i in f if i in self.laid}:
            look = [f for f in faces if any(i in back for i in f)]
            for i in back:
                tries[i] = tries.get(i, 0) + 1
                if tries[i] <= TRIES:
                    self.verts[i] = lerp(self.laid[i], self.verts[i], 0.5)
                else:
                    self.verts[i] = self.laid.pop(i)
                    self.normals.pop(i, None)

    def _over(self, face: tuple[int, ...]) -> bool:
        """Whether a face, or a triangle at one of its corners, looks the other way than its surface."""
        out = [self.normals[i] for i in face if i in self.normals]
        corners = (face,) if len(face) == 3 else [(face[k - 1], face[k], face[(k + 1) % 4]) for k in range(4)]
        ways = [face_normal(self, corner) for corner in corners]
        return any(sum(dot(way, normal) for normal in out) < 0.0 for way in ways)


def wood_mesh(branches: tuple[Branch, ...], root: Root, detail: Detail = FULL,
              without: Collection[int] = (), stay: Mapping[int, Collection[int]] | None = None) -> tuple[Mesh, list[float], list[Vec3], dict]:
    """The mesh of all the wood, the branch's radius at each of its vertices, their places along the
    grain, and the normals of those on a blend. The branches whose indices are in `without`, which carry no other, are left out;
    of those in `stay` the points it names are kept at every level, as where a stem goes round an edge."""
    wood, stay = Wood(), stay or {}
    joins = max(JOINED, detail.slack / (FILLET * BLEND))
    tubes, rings = [], []
    joined: dict[int, list[int]] = {}       # a branch -> those blended into it so far
    for index, branch in enumerate(branches):
        if index in without:
            tubes.append(None)
            rings.append([])
            continue
        tube = Tube(branch, detail, tubes[branch.parent].stands[branch.node] if branch.parent >= 0 and detail.slack else None, stay.get(index, ()))
        tubes.append(tube)
        if branch.parent < 0:
            rings.append(_trunk(wood, tube, root, detail, index * APART))
            continue
        parent = tubes[branch.parent]
        rings.append(_branch(wood, tube, parent, parent.nodes[branch.node], rings[branch.parent], detail, index * APART, joins))
        if tube.radii[0] < joins:
            continue
        beside = joined.setdefault(branch.parent, [])
        for k in beside:
            if math.dist(tubes[k].points[0], tube.points[0]) < 2.0 * (tubes[k].radii[0] + tube.radii[0]):
                _beside(wood, tubes[k], rings[k], tube, rings[-1])
        beside.append(index)
    wood.unfold()
    mesh = Mesh(tuple(wood.verts), tuple(wood.faces), (ROLE,) * len(wood.faces), tuple(wood.uvs))
    return mesh, wood.thick, wood.grain, wood.normals


def _frame(axis: Vec3, side: Vec3) -> tuple[Vec3, Vec3]:
    """Two directions square to an axis, the first as near `side` as can be; counter-clockwise."""
    side = sub(side, scale(axis, dot(side, axis)))
    side = norm(side) if dot(side, side) > 1e-9 else norm(cross(axis, (0.3, 1.0, 0.2)))
    return side, cross(axis, side)


def _leaning(axis: Vec3) -> Vec3:
    """Where the X of a level ring goes when the ring leans over to stand square to `axis`, without a turn about itself: a line that
    hardly climbs would twist its tube there."""
    return sub((1.0, 0.0, 0.0), scale(add(axis, (0.0, 0.0, 1.0)), axis[0] / (1.0 + axis[2])))


def _circle(p: Vec3, r: float, one: Vec3, two: Vec3, n: int) -> list[Vec3]:
    return [add(p, add(scale(one, r * math.cos(2 * math.pi * s / n)), scale(two, r * math.sin(2 * math.pi * s / n))))
            for s in range(n)]


def _wider(radius: float, n: int, detail: Detail) -> float:
    """How much further out the corners of a tube of `n` sides are than those of a finer one, to be as wide as that from all sides
    together."""
    full = _of(SIDES, radius)
    return full * math.sin(math.pi / full) / (n * math.sin(math.pi / n)) if detail.slack and n < full else 1.0


class _Run:
    """Lays a tube ring by ring, halving its sides as it thins."""

    def __init__(self, wood: Wood, side: Vec3, n: int, girth: float, detail: Detail, start: float = 0.0) -> None:
        self.wood, self.side, self.n, self.girth, self.detail = wood, side, n, girth, detail
        self.start = start          # where along the grain it begins
        self.last, self.middle, self.walk = None, None, 0.0
        self.rings: list[_Ring] = []

    def lay(self, points: list[Vec3], middle: Vec3, radius: float, one: Vec3, two: Vec3, at: int) -> None:
        """A ring of points round a middle; `one` and `two` are square to the branch there."""
        gone = math.dist(self.middle, middle) if self.last is not None else 0.0
        out = [sub(p, middle) for p in points]
        ids = self.wood.ring(points, radius, [(dot(o, one), dot(o, two), self.start + self.walk + gone) for o in out])
        if self.last is not None:
            self.wood.band(self.last, ids, self.walk, self.walk + gone, self.girth)
            self.walk += gone
        self.last, self.middle = ids, middle
        self.rings.append(_Ring(middle, radius, ids, at))

    def circle(self, middle: Vec3, radius: float, axis: Vec3, at: int) -> None:
        one, two = _frame(axis, self.side)
        self.side = one
        fewer = self.n // 2 if self.n >= 6 and self.n % 2 == 0 else 0
        if self.last is not None and self.detail.turn(_of(SIDES, radius)) <= fewer:
            self.n //= 2
        self.lay(_circle(middle, radius * _wider(radius, self.n, self.detail), one, two, self.n), middle, radius, one, two, at)

    def to_the_tip(self, tube: Tube, start: int) -> None:
        for k in range(start, len(tube.points) - 1):
            self.circle(tube.points[k], tube.radii[k], tube.tangent(k), k)
        end = tube.points[-1]
        self.wood.tip(self.last, end, self.walk, self.walk + math.dist(self.middle, end), self.girth, self.start)


def _trunk(wood: Wood, tube: Tube, root: Root, detail: Detail, start: float = 0.0) -> list[_Ring]:
    """A branch that nothing carries, from the ground up, its foot flared into a few buttresses; its grain begins at `start`."""
    points, n = tube.points, _sides(detail, tube.radii[0])
    run = _Run(wood, (1.0, 0.0, 0.0), n, 2 * math.pi * tube.radii[0], detail, start)
    few = detail.steps(FEW_RINGS)
    thin = tube.radii[0] < THIN_FOOT
    rings = tuple((k / few) ** 1.5 for k in range(few + 1)) if thin else FLARE_RINGS
    laid = []
    for z in (share * root.top for share in rings):
        k = max(1, next(i for i, p in enumerate(points) if p[2] >= z - 1e-9))
        a, b = points[k - 1], points[k]
        t = (z - a[2]) / (b[2] - a[2])
        p, r = add(a, scale(sub(b, a), t)), tube.radii[k - 1] + (tube.radii[k] - tube.radii[k - 1]) * t
        ring = []
        for s in range(n):
            turn = 2 * math.pi * s / n
            out = r * root.swell(z, turn)
            ring.append((p[0] + out * math.cos(turn), p[1] + out * math.sin(turn), z))
        laid.append((ring, p, r, k))
    for j in detail.kept([ring for ring, *_ in laid], _patches([p for _, p, *_ in laid], [r for *_, r, _ in laid], detail) if detail.slack else ()):
        ring, p, r, k = laid[j]
        run.lay(ring, p, r, (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), k)
    # the next ring stands square to the line: two radii on it is clear of the last one, which lies level; a stub ends before that
    first = next((k for k, q in enumerate(points) if q[2] > root.top + (0.0 if thin else CLEAR)
                  and (not thin or math.dist(q, p) > 2.0 * r)), len(points) - 1)
    if thin:
        run.side = _leaning(tube.tangent(first))
    run.to_the_tip(tube, first)
    return run.rings


def _branch(wood: Wood, tube: Tube, parent: Tube, at: int, carrying: list[_Ring], detail: Detail,
            start: float, joins: float) -> list[_Ring]:
    """A tube from inside its parent out, the two blended where it is `joins` thick or more; its grain begins at `start`."""
    r, outer = tube.radii[0], parent.radii[at]
    d = tube.tangent(0)
    run = _Run(wood, parent.tangent(at), _sides(detail, r), 2 * math.pi * r, detail, start)
    if r < joins:
        run.circle(add(tube.points[0], scale(d, 0.55 * outer)), r, d, 0)
        first, gone = 1, math.dist(tube.points[0], tube.points[1])
        while first < len(tube.points) - 1 and gone < 1.5 * outer:
            first += 1
            gone += math.dist(tube.points[first - 1], tube.points[first])
        run.to_the_tip(tube, first)
        return run.rings
    over = BLEND * r
    reach = outer + r + over                # from the parent's line, past which nothing is blended
    first = max(0, _walk(parent, at, -2.0 * reach))
    last = _walk(parent, at, 3.0 * reach)
    step, gone, nearby = max(0.5 * r, 0.03), 0.25 * outer, []
    whole = sum(math.dist(p, q) for p, q in zip(tube.points, tube.points[1:]))
    while True:
        p, radius, axis, k = tube.at(gone)
        run.circle(p, radius, axis, k)
        nearby.append(run.rings[-1])
        gone += step
        if parent.near(p, first, last)[0] > r + over or gone > 0.8 * whole:
            break
    end = min(len(tube.points) - 1, k + 1)
    wood.blend(nearby, tube, parent, first, last, over)
    around = [ring for ring in carrying if first <= ring.walk <= last]
    wood.blend(around, parent, tube, 0, end, over)
    while k < len(tube.points) - 1 and math.dist(p, tube.points[k]) < 0.5 * step:
        k += 1
    run.to_the_tip(tube, k)
    return run.rings


def _beside(wood: Wood, one: Tube, its: list[_Ring], two: Tube, rings: list[_Ring]) -> None:
    """Two branches that leave their parent side by side, blended where they still touch."""
    over = BLEND * min(one.radii[0], two.radii[0])
    reach = 4.0 * (one.radii[0] + two.radii[0])
    ends = [_walk(tube, 0, reach) for tube in (one, two)]
    wood.blend([ring for ring in its if ring.walk < ends[0]], one, two, 0, ends[1], over)
    wood.blend([ring for ring in rings if ring.walk < ends[1]], two, one, 0, ends[0], over)


def _walk(tube: Tube, k: int, length: float) -> int:
    """The ring `length` metres on from ring k, back when it is negative."""
    way, left = (1 if length > 0 else -1), abs(length)
    while left > 0 and 0 <= k + way < len(tube.points):
        left -= math.dist(tube.points[k], tube.points[k + way])
        k += way
    return k
