"""The mesh of a tree's wood: a tube along every branch, the trunk's flare into the ground, and the
fillet by which each branch grows out of the one that carries it. Pure Python.

A branch's tube starts as a ring laid on its parent's surface, wider than the branch, and bends from
along that surface to along its own line, so that both share one direction where they meet and no
joint shows. The tube is open at that end, which lies just under the parent's bark.
"""
import math

from core.mesh import FULL, Detail, Mesh, Vec3, add, cross, dot, norm, scale, sub

from .growth import BRANCH, LIMB, STEM, Branch
from .structure import Root

ROLE = "bark"
SIDES = ((0.09, 16), (0.022, 8), (0.006, 4), (0.0, 3))      # radius over -> sides; each half the one before
SMOOTH = {STEM: 3, LIMB: 2}                 # steps between two points of the line; else 1
FILLET = ((0.045, 4), (0.018, 3), (0.008, 1))       # radius over -> rings of the fillet; else none
SPREAD = 1.45                               # how much wider a branch is where it leaves its parent
FLARE_RINGS = (0.0, 0.05, 0.12, 0.22, 0.36, 0.55, 0.8, 1.1)      # heights in the trunk's foot, m


def _of(table, radius: float) -> int:
    return next((n for over, n in table if radius > over), 0)


class Tube:
    """A branch's line cut finely enough to look round, with its radii."""

    def __init__(self, branch: Branch, detail: Detail) -> None:
        cuts = detail.steps(SMOOTH.get(branch.order, 1))
        self.points, self.radii = [], []
        line, radii = branch.points, branch.radii
        for k in range(len(line) - 1):
            a, b, c, d = line[max(k - 1, 0)], line[k], line[k + 1], line[min(k + 2, len(line) - 1)]
            for j in range(cuts):
                t = j / cuts
                self.points.append(_spline(a, b, c, d, t))
                self.radii.append(radii[k] + (radii[k + 1] - radii[k]) * t)
        self.points.append(line[-1])
        self.radii.append(radii[-1])
        self.cuts = cuts

    def tangent(self, k: int) -> Vec3:
        return norm(sub(self.points[min(k + 1, len(self.points) - 1)], self.points[max(k - 1, 0)]))

    def onto(self, p: Vec3, near: int, sink: float) -> Vec3:
        """The point of the surface nearest to `p`, `sink` of the way in, looked for about ring `near`."""
        best, where = 1e18, None
        for k in range(max(0, near - 3 * self.cuts), min(len(self.points) - 1, near + 3 * self.cuts)):
            a, b = self.points[k], self.points[k + 1]
            ab = sub(b, a)
            t = min(1.0, max(0.0, dot(sub(p, a), ab) / max(dot(ab, ab), 1e-12)))
            q = add(a, scale(ab, t))
            far = math.dist(p, q)
            if far < best:
                best, where = far, (q, self.radii[k] + (self.radii[k + 1] - self.radii[k]) * t)
        q, r = where
        return add(q, scale(norm(sub(p, q)), r * sink))


def _spline(a: Vec3, b: Vec3, c: Vec3, d: Vec3, t: float) -> Vec3:
    """Catmull and Rom's curve from b to c."""
    return tuple(0.5 * (2 * q + (r - p) * t + (2 * p - 5 * q + 4 * r - s) * t * t
                        + (3 * q - p - 3 * r + s) * t ** 3) for p, q, r, s in zip(a, b, c, d))


class _Wood:
    def __init__(self) -> None:
        self.verts: list[Vec3] = []
        self.faces: list[tuple[int, ...]] = []
        self.uvs: list[tuple] = []
        self.thick: list[float] = []        # the branch's radius at each vertex, for its colour

    def ring(self, points: list[Vec3], radius: float) -> list[int]:
        first = len(self.verts)
        self.verts += points
        self.thick += [radius] * len(points)
        return list(range(first, first + len(points)))

    def band(self, one: list[int], two: list[int], v0: float, v1: float, girth: float) -> None:
        n = len(one)
        for s in range(n):
            t = (s + 1) % n
            u0, u1 = girth * s / n, girth * (s + 1) / n
            self.faces.append((one[s], one[t], two[t], two[s]))
            self.uvs.append(((u0, v0), (u1, v0), (u1, v1), (u0, v1)))

    def narrow(self, one: list[int], two: list[int], v0: float, v1: float, girth: float) -> None:
        """A band to a ring of half as many points."""
        n = len(two)
        for s in range(n):
            a, b, c = one[2 * s], one[2 * s + 1], one[(2 * s + 2) % len(one)]
            d, e = two[s], two[(s + 1) % n]
            u0, u1, u2 = girth * s / n, girth * (s + 0.5) / n, girth * (s + 1) / n
            self.faces += [(a, b, d), (b, c, e), (b, e, d)]
            self.uvs += [((u0, v0), (u1, v0), (u0, v1)), ((u1, v0), (u2, v0), (u2, v1)),
                         ((u1, v0), (u2, v1), (u0, v1))]

    def tip(self, ring: list[int], point: Vec3, v0: float, v1: float, girth: float) -> None:
        n, end = len(ring), self.ring([point], 0.0)[0]
        for s in range(n):
            u0, u1 = girth * s / n, girth * (s + 1) / n
            self.faces.append((ring[s], ring[(s + 1) % n], end))
            self.uvs.append(((u0, v0), (u1, v0), ((u0 + u1) / 2, v1)))


def wood_mesh(branches: tuple[Branch, ...], root: Root, detail: Detail = FULL) -> tuple[Mesh, list[float]]:
    """The mesh of all the wood, and the branch's radius at each of its vertices."""
    wood = _Wood()
    tubes = []
    for branch in branches:
        tube = Tube(branch, detail)
        tubes.append(tube)
        if branch.parent < 0:
            _trunk(wood, tube, root, detail)
        else:
            parent = tubes[branch.parent]
            _branch(wood, tube, parent, branch.node * parent.cuts,
                    _of(SIDES, branches[branch.parent].radii[0]), detail)
    mesh = Mesh(tuple(wood.verts), tuple(wood.faces), (ROLE,) * len(wood.faces), tuple(wood.uvs))
    return mesh, wood.thick


def _frame(axis: Vec3, side: Vec3) -> tuple[Vec3, Vec3]:
    """Two directions square to an axis, the first as near `side` as can be; counter-clockwise."""
    side = sub(side, scale(axis, dot(side, axis)))
    side = norm(side) if dot(side, side) > 1e-9 else norm(cross(axis, (0.3, 1.0, 0.2)))
    return side, cross(axis, side)


def _circle(p: Vec3, r: float, one: Vec3, two: Vec3, n: int) -> list[Vec3]:
    return [add(p, add(scale(one, r * math.cos(2 * math.pi * s / n)), scale(two, r * math.sin(2 * math.pi * s / n))))
            for s in range(n)]


def _run(wood: _Wood, tube: Tube, start: int, last: list[int] | None, walk: float, side: Vec3, n: int) -> None:
    """The tube from ring `start` to its tip; `last` is the ring before it."""
    points, girth = tube.points, 2 * math.pi * tube.radii[start]
    for k in range(start, len(points) - 1):
        one, two = _frame(tube.tangent(k), side)
        side = one
        halve = last is not None and n >= 8 and _of(SIDES, tube.radii[k]) <= n // 2
        n = n // 2 if halve else n
        ring = wood.ring(_circle(points[k], tube.radii[k], one, two, n), tube.radii[k])
        if last is not None:
            gone = math.dist(points[k - 1], points[k]) if k > start else 2 * tube.radii[k]
            (wood.narrow if halve else wood.band)(last, ring, walk, walk + gone, girth)
            walk += gone
        last = ring
    wood.tip(last, points[-1], walk, walk + math.dist(points[-2], points[-1]), girth)


def _trunk(wood: _Wood, tube: Tube, root: Root, detail: Detail) -> None:
    """The first branch from the ground up, its foot flared into a few buttresses."""
    n = detail.turn(16, 8)
    points = tube.points
    top = next(k for k, p in enumerate(points) if p[2] > FLARE_RINGS[-1] + 0.1)
    girth, last, walk, side = 2 * math.pi * tube.radii[top], None, 0.0, (1.0, 0.0, 0.0)
    below = 0.0
    for z in FLARE_RINGS:
        k = next(i for i, p in enumerate(points) if p[2] >= z - 1e-9)
        if k == 0:
            p, r = points[0], tube.radii[0]
        else:
            a, b = points[k - 1], points[k]
            t = (z - a[2]) / (b[2] - a[2])
            p, r = add(a, scale(sub(b, a), t)), tube.radii[k - 1] + (tube.radii[k] - tube.radii[k - 1]) * t
        ring = []
        for s in range(n):
            turn = 2 * math.pi * s / n
            out = r * root.swell(z, turn)
            ring.append((p[0] + out * math.cos(turn), p[1] + out * math.sin(turn), z))
        ids = wood.ring(ring, r)
        if last:
            wood.band(last, ids, walk, walk + z - below, girth)
            walk += z - below
        last, below = ids, z
    _run(wood, tube, top, last, walk, side, n)


def _branch(wood: _Wood, tube: Tube, parent: Tube, at: int, parent_sides: int, detail: Detail) -> None:
    n = detail.turn(_of(SIDES, tube.radii[0]))
    r, points = tube.radii[0], tube.points
    axis, outer = parent.tangent(at), parent.radii[at]
    rings = _of(FILLET, r)
    d = tube.tangent(0)
    slant = max(0.35, math.sqrt(max(0.0, 1.0 - dot(d, axis) ** 2)))
    leaves = outer / slant                  # along its line, where the branch is out of its parent
    sink = math.cos(math.pi / max(3, parent_sides)) * 0.99
    start, gone = 1, math.dist(points[0], points[1])
    clear = leaves + (1.1 * r if rings else 0.0)
    while start < len(points) - 2 and gone < clear:
        gone += math.dist(points[start], points[start + 1])
        start += 1
    one, two = _frame(tube.tangent(start) if rings else d, axis)
    if not rings:
        base = wood.ring(_circle(add(points[0], scale(d, 0.6 * outer)), r, *_frame(d, axis), n), r)
        _run(wood, tube, start, base, 0.0, one, n)
        return
    r1 = tube.radii[start]
    goal = _circle(points[start], r1, one, two, n)
    wide = min(SPREAD, 0.96 * outer / r)
    one, two = _frame(d, axis)
    middle = add(points[0], scale(d, leaves))
    foot = [parent.onto(p, at, sink) for p in _circle(middle, wide * r, one, two, n)]
    bend = [parent.onto(p, at, 1.0) for p in _circle(middle, 1.02 * r, one, two, n)]
    last, girth = wood.ring(foot, outer), 2 * math.pi * r
    span = math.dist(points[start], middle) + 0.4 * r
    for j in range(1, rings):
        t = j / rings
        ring = [tuple(a * (1 - t) ** 2 + 2 * b * t * (1 - t) + c * t * t for a, b, c in zip(*abc))
                for abc in zip(foot, bend, goal)]
        ids = wood.ring(ring, r + (outer - r) * (1 - t) ** 2)
        wood.band(last, ids, span * (j - 1) / rings, span * t, girth)
        last = ids
    one, _ = _frame(tube.tangent(start), axis)
    _run(wood, tube, start, last, span * (rings - 1) / rings, one, n)
