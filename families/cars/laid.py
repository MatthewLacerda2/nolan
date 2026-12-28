"""Laying parts on the car's shell: outlines, pockets, lenses, beads and grooves. Pure Python.

A `Face` is the shell seen along one direction, with two axes across it: `a` (outward on the
front and tail, rearward on the sides) and `b` (up; rearward seen from above). A part is
drawn there as a flat outline, and every point of it takes its depth from a ray cast at the
shell, so the part follows whatever shape the body has. A `Path` is a line on the shell with
its normals: a shut line, a bumper's edge, a moulding.

At a coarser level a part is drawn as at level 0, on the shell of that level, and what makes its mesh here leaves
out the points and the rings that make no difference (`around`, `_thin_rings`). Where an outline is sized by the room the body
leaves, that is asked of `Face.full`, so that no level lays a lamp out another way.
"""
import copy
import math
from collections.abc import Sequence
from dataclasses import dataclass

from core.mesh import (FULL, Detail, Mesh, MeshBuilder, Vec3, add, cross, dot, face_normal, flipped, loft, norm,
                       outward, scale, sub, sweep)
from core.rays import RayMesh

Point2 = tuple[float, float]
Outline = list[Point2]                  # closed, counter-clockwise in (a, b)
Path = list[tuple[Vec3, Vec3]]          # points on the shell, each with its outward normal
Made = tuple[Mesh | None, Sequence[Mesh]]       # what makes a part gives: its cutter, its meshes

CLEAR_OUT = 0.05        # a pocket's cutter starts this far outside the body, m
VIEW_CELL = 0.14        # side of a View's grid cells, m
LAY_REACH = 0.05        # a coarser level's shell is this near to level 0's, m


# ---------- outlines -------------------------------------------------------

def rounded(points: Sequence[Point2], radius: float | Sequence[float], step: float = 0.04,
            closed: bool = True) -> Outline:
    """The polygon (or open line) with its corners rounded, each by its own radius, and a
    point at least every `step`."""
    n = len(points)
    radii = [radius] * n if isinstance(radius, (int, float)) else radius
    line: Outline = []
    for i, p in enumerate(points):
        if not closed and i in (0, n - 1):
            line.append(p)
            continue
        before, after = points[i - 1], points[(i + 1) % n]
        l0, l1 = math.dist(before, p), math.dist(p, after)
        reach = min(radii[i], 0.48 * l0, 0.48 * l1)
        if reach < 1e-4:
            line.append(p)
            continue
        p0, p1 = _toward(p, before, reach / l0), _toward(p, after, reach / l1)
        turns = max(2, min(5, math.ceil(reach / 0.012)))
        for k in range(turns + 1):
            u = k / turns
            line.append(tuple((1 - u) ** 2 * p0[c] + 2 * u * (1 - u) * p[c] + u * u * p1[c]
                              for c in (0, 1)))
    out: Outline = []
    for p, q in zip(line, [*line[1:], line[0]] if closed else line[1:]):
        m = max(1, math.ceil(math.dist(p, q) / step - 1e-9))
        out += [_toward(p, q, k / m) for k in range(m)]
    return out if closed else [*out, line[-1]]


def _toward(p: Point2, q: Point2, t: float) -> Point2:
    return (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)


def shifted(points: Sequence[Point2], a: float, b: float) -> Outline:
    return [(p + a, q + b) for p, q in points]


def spread(points: Sequence[Point2]) -> tuple[float, float, float, float]:
    """The bounds (a0, a1, b0, b1) of an outline."""
    xs, ys = zip(*points)
    return min(xs), max(xs), min(ys), max(ys)


def clip(points: Sequence[Point2], na: float, nb: float, limit: float) -> Outline:
    """The part of a convex outline where na * a + nb * b <= limit."""
    out: Outline = []
    for p, q in zip(points, [*points[1:], points[0]]):
        dp, dq = na * p[0] + nb * p[1] - limit, na * q[0] + nb * q[1] - limit
        if dp <= 0:
            out.append(p)
        if (dp < 0 < dq) or (dq < 0 < dp):
            out.append(_toward(p, q, dp / (dp - dq)))
    return out


def inset(points: Sequence[Point2], gap: float) -> Outline:
    """A convex outline moved in by `gap` on every side; empty where nothing is left."""
    out = list(points)
    for (a0, b0), (a1, b1) in zip(points, [*points[1:], points[0]]):
        length = math.hypot(a1 - a0, b1 - b0)
        if length < 1e-6 or not out:
            continue
        na, nb = (b1 - b0) / length, (a0 - a1) / length     # out of a counter-clockwise edge
        out = clip(out, na, nb, na * a0 + nb * b0 - gap)
    return tidy(out)


def hull(points: Sequence[Point2]) -> Outline:
    """The least convex outline round the points, counter-clockwise."""
    ordered = sorted(set(points))

    def chain(line: Sequence[Point2]) -> Outline:
        out: Outline = []
        for p in line:
            while len(out) > 1 and ((out[-1][0] - out[-2][0]) * (p[1] - out[-2][1])
                                    <= (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0])):
                out.pop()
            out.append(p)
        return out[:-1]
    return chain(ordered) + chain(ordered[::-1])


def tidy(points: Sequence[Point2], least: float = 1.5e-3) -> Outline:
    """The outline without points closer together than `least`."""
    out: Outline = []
    for p in points:
        if not out or math.dist(p, out[-1]) > least:
            out.append(p)
    while len(out) > 1 and math.dist(out[0], out[-1]) <= least:
        out.pop()
    return out


def area(points: Sequence[Point2]) -> float:
    return abs(sum(a * d - c * b for (a, b), (c, d) in zip(points, (*points[1:], *points[:1])))) / 2


def across(points: Sequence[Point2], axis: int, at: float) -> tuple[float, float] | None:
    """Where the line through `at` on one axis enters and leaves the outline on the other."""
    hits = []
    for p, q in zip(points, [*points[1:], points[0]]):
        if (p[axis] > at) != (q[axis] > at):
            t = (at - p[axis]) / (q[axis] - p[axis])
            hits.append(p[1 - axis] + (q[1 - axis] - p[1 - axis]) * t)
    return (min(hits), max(hits)) if len(hits) > 1 else None


def centre_of(points: Sequence[Point2]) -> Point2:
    n = len(points)
    return sum(p[0] for p in points) / n, sum(p[1] for p in points) / n


# ---------- a coarser level ------------------------------------------------

def sides(detail: Detail, radius: float, full: int, least: int = 6) -> int:
    """How many sides a round thing has that has `full` of them at level 0: no more than its slack asks for."""
    n = detail.turn(full)
    if detail.slack:
        n = min(n, math.ceil(math.pi / math.acos(1.0 - min(0.5, detail.slack / radius))))
    return min(full, max(least, n))


def _corners(columns: Sequence[Sequence[Vec3]]) -> list[int]:
    """Three places of a closed outline that hold it open whatever is left out: two far apart, and the farthest from both."""
    def far(one: Sequence[Vec3], two: Sequence[Vec3]) -> float:
        return max(map(math.dist, one, two))
    n = len(columns)
    first = max(range(n), key=lambda k: far(columns[k], columns[0]))
    second = max(range(n), key=lambda k: far(columns[k], columns[first]))
    third = max(range(n), key=lambda k: min(far(columns[k], columns[first]), far(columns[k], columns[second])))
    return sorted({first, second, third})


LOOSE = 0.0025          # the slack of a lamp at level 1, m


def loose(detail: Detail) -> float:
    """How much more than at level 1 a small part, held nearer to its own shape than its slack asks, may stray at a level."""
    return max(1.0, detail.slack / LOOSE)


def around(rings: Sequence[Sequence[Vec3]], detail: Detail) -> list[int]:
    """Which points of closed rings, the same of each, a level keeps."""
    n = len(rings[0])
    if not detail.slack:
        return list(range(n))
    columns = [[ring[k] for ring in rings] for k in range(n)]
    first, *rest = _corners(columns)
    turned = detail.kept([*columns[first:], *columns[:first + 1]], [k - first for k in rest])[:-1]
    return sorted((k + first) % n for k in turned)


def lofted(detail: Detail, rings: Sequence[Sequence[Vec3]], role: str, fan: bool = False) -> Mesh:
    """`core.mesh.loft` in one role, of the rings and the points of each that a level keeps."""
    if not detail.slack:
        return loft(rings, role, fan=fan)
    ks = detail.kept(rings)
    keep = around([rings[k] for k in ks], detail)
    return loft([[rings[k][s] for s in keep] for k in ks], role)


def boxed(section: Sequence[Point2], detail: Detail) -> Sequence[Point2]:
    """The section of a bar or a rim, at a coarser level the box round it: its flat faces keep the light."""
    if not detail.slack or len(section) == 4:
        return section
    a0, a1, b0, b1 = spread(section)
    box = [(a0, b0), (a1, b0), (a1, b1), (a0, b1)]
    turn = sum(p * v - u * q for (p, q), (u, v) in zip(section, (*section[1:], section[0])))
    return box if turn > 0 else box[::-1]


def thinned_path(on: "Skin", path: Path, slack: float) -> Path:
    """The points of a line that a level keeps, within `slack` of it, on that level's shell."""
    detail = on.detail.at_most(slack)
    if not detail.slack:
        return path
    return [(on.lay(p, n), n) for p, n in (path[k] for k in detail.kept([[p] for p, _ in path]))]


# ---------- the shell seen along one direction -----------------------------

@dataclass(frozen=True)
class Place:
    """Where on the body a part goes: at `centre` as seen along `toward`, on whatever surface the
    shell has there."""

    centre: Vec3
    toward: Vec3


class Skin(RayMesh):
    """The car's shell as parts are laid on it, at the `detail` they are made with."""

    def __init__(self, shell: Mesh, detail: Detail = FULL, full: "Skin | None" = None) -> None:
        super().__init__(shell)
        self.detail, self.full = detail, full or self      # the shell of level 0, which outlines are measured on
        self._views: dict[Vec3, View] = {}
        self._faces: dict[Place, Face] = {}

    def at(self, detail: Detail) -> "Skin":
        """The same shell for a part of another `detail`; what was seen of it is shared."""
        out = copy.copy(self)
        out.detail, out._faces = detail, {}
        return out

    def view(self, direction: Vec3) -> "View":
        """The triangles seen along `direction` (a unit vector), kept for the next caller."""
        if direction not in self._views:
            self._views[direction] = View(self.verts, self.corners, direction)
        return self._views[direction]

    def face(self, at: Place) -> "Face":
        """The shell seen from a place, kept with the rays cast there."""
        if at not in self._faces:
            self._faces[at] = Face(self, at.centre, at.toward)
            if self.full is not self:
                self._faces[at].full = self.full.face(at)
        return self._faces[at]

    def lay(self, p: Vec3, n: Vec3) -> Vec3:
        """Where the shell is at a point of level 0's, along the normal there."""
        ua = norm(cross(n, (0.0, 0.0, 1.0) if abs(n[2]) < 0.9 else (1.0, 0.0, 0.0)))
        ub = cross(n, ua)
        a, b = dot(p, ua), dot(p, ub)
        hit = self.near(ua, ub, (a, a, b, b)).cast(add(p, scale(n, LAY_REACH)), scale(n, -1.0))
        return hit[0] if hit and math.dist(hit[0], p) < LAY_REACH else p


class View:
    """Triangles seen along one direction, for many rays along it: each is laid flat on the
    two axes across (`ua`, `ub`), so a ray is a point on a grid. Only triangles in the
    nearer half (all of them from above) that face the view count, as on a closed shell seen
    from outside."""

    def __init__(self, verts: Sequence[Vec3], tris: Sequence[tuple[int, int, int]], d: Vec3
                 ) -> None:
        if abs(d[2]) > 0.99:
            ua, ub = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)
        else:                                   # ua points to +X, or to +Y from the side
            ua = norm(cross(d, (0.0, 0.0, 1.0)))
            if ua[0] < -1e-9 or (abs(ua[0]) <= 1e-9 and ua[1] < 0):
                ua = scale(ua, -1.0)
            ub = cross(ua, d)
            ub = ub if ub[2] > 0 else scale(ub, -1.0)
        self.d, self.ua, self.ub = d, ua, ub
        self.flip = dot(cross(ua, ub), d) > 0   # counter-clockwise in (a, b) faces away
        self.verts, self.tris = verts, tris
        a0, a1, a2 = ua
        b0, b1, b2 = ub
        d0, d1, d2 = d
        self.flat = flat = [(x * a0 + y * a1 + z * a2, x * b0 + y * b1 + z * b2,
                             x * d0 + y * d1 + z * d2) for x, y, z in verts]
        self.cells: dict[tuple[int, int], list[int]] = {}
        cells, sign = self.cells, -1.0 if self.flip else 1.0
        depths = [p[2] for p in flat]
        # from above a low bonnet can lie in the farther half
        middle = 0.5 * (min(depths) + max(depths)) if abs(d[2]) < 0.99 else max(depths)
        for k, (i, j, m) in enumerate(tris):
            pa, pb, pd = flat[i]
            if pd > middle:
                continue
            qa, qb, _ = flat[j]
            ra, rb, _ = flat[m]
            if ((qa - pa) * (rb - pb) - (qb - pb) * (ra - pa)) * sign <= 1e-12:
                continue
            v0 = math.floor(min(pb, qb, rb) / VIEW_CELL)
            v1 = math.floor(max(pb, qb, rb) / VIEW_CELL)
            for u in range(math.floor(min(pa, qa, ra) / VIEW_CELL),
                           math.floor(max(pa, qa, ra) / VIEW_CELL) + 1):
                for v in range(v0, v1 + 1):
                    cells.setdefault((u, v), []).append(k)

    def hit(self, a: float, b: float) -> tuple[float, Vec3] | None:
        """(distance along the view from the origin's plane, outward normal) of the nearest
        triangle at (a, b), or None."""
        best, found = 1e30, -1
        for k in self.cells.get((math.floor(a / VIEW_CELL), math.floor(b / VIEW_CELL)), ()):
            i, j, m = self.tris[k]
            pa, pb, pd = self.flat[i]
            qa, qb, qd = self.flat[j]
            ra, rb, rd = self.flat[m]
            e1a, e1b, e2a, e2b = qa - pa, qb - pb, ra - pa, rb - pb
            inv = 1.0 / (e1a * e2b - e1b * e2a)
            u = ((a - pa) * e2b - (b - pb) * e2a) * inv
            v = (e1a * (b - pb) - e1b * (a - pa)) * inv
            if u < -1e-7 or v < -1e-7 or u + v > 1 + 1e-7:
                continue
            depth = pd + u * (qd - pd) + v * (rd - pd)
            if depth < best:
                best, found = depth, k
        if found < 0:
            return None
        p, q, r = (self.verts[i] for i in self.tris[found])
        return best, norm(cross(sub(q, p), sub(r, p)))


class Face:
    """The shell seen along `direction`, with (0, 0) at `centre`."""

    def __init__(self, skin: Skin, centre: Vec3, direction: Vec3) -> None:
        self.detail, self.full = skin.detail, self      # `Skin.face` says which one is level 0's
        self.view = view = skin.view(norm(direction))
        self.d, self.ua, self.ub, self.flip = view.d, view.ua, view.ub, view.flip
        self.centre = centre
        self._from = dot(centre, self.ua), dot(centre, self.ub), dot(centre, self.d)
        self._hits: dict[Point2, tuple[float, Vec3] | None] = {}

    def plane(self, a: float, b: float, depth: float) -> Vec3:
        """The point at (a, b), `depth` along the view from the centre's plane."""
        return add(add(self.centre, scale(self.ua, a)),
                   add(scale(self.ub, b), scale(self.d, depth)))

    def hit(self, a: float, b: float) -> tuple[float, Vec3] | None:
        """(depth, normal) of the shell at (a, b), or None beside it."""
        key = (a, b)
        if key not in self._hits:
            ca, cb, cd = self._from
            found = self.view.hit(ca + a, cb + b)
            self._hits[key] = found and (found[0] - cd, found[1])
        return self._hits[key]

    def depth(self, a: float, b: float) -> float:
        found = self.hit(a, b)
        if found is None:
            raise ValueError(f"no body at ({a:.3f}, {b:.3f}) of the face at {self.centre}")
        return found[0]

    def at(self, a: float, b: float, sink: float = 0.0) -> Vec3:
        """The point of the shell at (a, b), moved `sink` into the body."""
        return self.plane(a, b, self.depth(a, b) + sink)

    def fit(self, points: Sequence[Point2], deepest: float = 0.3, steepest: float = 0.16
            ) -> Outline:
        """The outline with each point drawn in until it lies on the body, no more than
        `deepest` behind the middle and where the body still faces the view."""
        ca, cb = centre_of(points)
        middle = self.depth(ca, cb)

        def good(t: float, p: Point2) -> bool:
            found = self.hit(ca + (p[0] - ca) * t, cb + (p[1] - cb) * t)
            return (found is not None and found[0] < middle + deepest
                    and -dot(found[1], self.d) > steepest)
        shares = []
        for p in points:
            t = 1.0
            while not good(t, p):
                t -= 0.05
                if t < 0.3:
                    raise ValueError(f"an outline at {self.centre} is off the body")
            shares.append(t)
        return tidy([(ca + (p[0] - ca) * t, cb + (p[1] - cb) * t) for p, t in zip(points, shares)])

    def path(self, points: Sequence[Point2]) -> Path:
        """The line drawn on the shell. A normal is the mean of its neighbourhood's, so that a
        groove turns smoothly from one flat of the body to the next."""
        hits = [(self.at(a, b), self.hit(a, b)[1]) for a, b in points]
        out = []
        for i, (p, n) in enumerate(hits):
            before, after = hits[max(i - 1, 0)][1], hits[min(i + 1, len(hits) - 1)][1]
            out.append((p, norm(add(add(before, after), scale(n, 2.0)))))
        return out

    def _wind(self, ids: Sequence[int]) -> Sequence[int]:
        return ids[::-1] if self.flip else ids


class Tilt(Face):
    """A face whose depths count from a plane that leans as the body does at (a, b), a middle
    `reach` wide: what stands flat on it faces the way the body does there."""

    def __init__(self, face: Face, a: float, b: float, reach: float) -> None:
        self.__dict__.update(face.__dict__)
        self._under, self._middle = face, (a, b)
        full = face.full        # so that it faces one way at every level
        self._lean = ((full.depth(a + reach, b) - full.depth(a - reach, b)) / (2 * reach),
                      (full.depth(a, b + reach) - full.depth(a, b - reach)) / (2 * reach))

    def _off(self, a: float, b: float) -> float:
        return self._lean[0] * (a - self._middle[0]) + self._lean[1] * (b - self._middle[1])

    def plane(self, a: float, b: float, depth: float) -> Vec3:
        return self._under.plane(a, b, depth + self._off(a, b))

    def hit(self, a: float, b: float) -> tuple[float, Vec3] | None:
        found = self._under.hit(a, b)
        return found and (found[0] - self._off(a, b), found[1])


class Bridge(Face):
    """A face with a straight span laid over it from height b0 to b1: what stands on it runs
    over a step in the body instead of folding down it."""

    def __init__(self, face: Face, b0: float, b1: float) -> None:
        self.__dict__.update(face.__dict__)
        self._under, self._b = face, (b0, b1)

    def hit(self, a: float, b: float) -> tuple[float, Vec3] | None:
        found, (b0, b1) = self._under.hit(a, b), self._b
        if found is None or not b0 < b < b1:
            return found
        low, high = self._under.hit(a, b0), self._under.hit(a, b1)
        if low is None or high is None:
            return found
        t = (b - b0) / (b1 - b0)
        near = [hit[0] for d in (-0.05, -0.025, 0.025, 0.05)    # clear of a step close by
                if b0 < b + d < b1 and (hit := self._under.hit(a, b + d))]
        return min(found[0], low[0] + (high[0] - low[0]) * t, *near), found[1]


# ---------- solids and surfaces on a face ----------------------------------

def _rings(face: Face, rings: Sequence[Sequence[Vec3]], middle: Vec3, roles: Sequence[str],
           start: Vec3 | None = None, fixed: Sequence[int] = (), slack: float = math.inf,
           like: Sequence[Sequence[Vec3]] | None = None) -> Mesh:
    """Rings joined by quads, each band in its role, from the outside in as the view sees
    them; `middle` closes the last ring and `start` the first. Every level keeps the rings `fixed`, those that a flat
    face ends at. What it leaves out is chosen on `like`, the rings and the middle as they are at level 0, where the caller has them:
    a coarser level's are then some of a finer one's."""
    if face.detail.slack:
        rings, roles = _thin_rings(face.detail.at_most(slack), rings, like or [*rings, [middle] * len(rings[0])], roles, fixed)
    mb = MeshBuilder()
    ids = [mb.ring(ring) for ring in rings]
    for outer, inner, role in zip(ids, ids[1:], roles):
        mb.band(outer, inner, role)
    mb.fan(ids[-1], roles[-1], middle)
    if start is not None:
        mb.fan(ids[0][::-1], roles[0], start)
    return flipped(mb.mesh()) if face.flip else mb.mesh()


def _thin_rings(detail: Detail, rings: Sequence[Sequence[Vec3]], like: Sequence[Sequence[Vec3]], roles: Sequence[str], fixed: Sequence[int]
                ) -> tuple[list[list[Vec3]], list[str]]:
    """What a level keeps of `_rings`' own: the first ring, those where the role changes, and what makes a difference."""
    bands = [*(roles[k] for k in range(len(rings) - 1)), roles[-1]]       # the last closes on the middle
    ks = detail.kept(like, [*fixed, *(k for k in range(1, len(rings)) if bands[k] != bands[k - 1])])[:-1]
    keep = around(like, detail)
    return [[rings[k][s] for s in keep] for k in ks], [bands[k] for k in ks]


DEEP = 0.025            # a pocket this deep keeps its floor in the body whichever level's shell that is measured from, m


def pocket(face: Face, points: Sequence[Point2], depth: float, wall: str, floor: str) -> Mesh:
    """A closed cutter that leaves a pocket `depth` deep with a floor shaped as the body is."""
    ca, cb = centre_of(points)
    shares = (1.0, 0.66, 0.33)
    grid = [[(ca + (a - ca) * s, cb + (b - cb) * s) for a, b in points] for s in shares]
    front = min(face.depth(*p) for ring in grid for p in ring)
    front = min(front, face.depth(ca, cb)) - CLEAR_OUT
    rings = [[face.plane(a, b, front) for a, b in points]]
    under = face.full if depth > DEEP else face     # a deep floor turns as level 0's does, whatever the level
    rings += [[under.at(a, b, depth) for a, b in ring] for ring in grid]
    return outward(_rings(face, rings, under.at(ca, cb, depth), (wall, *(floor,) * 3),
                          start=face.plane(ca, cb, front), slack=min(WALL_MOST * depth, max(WALL_OFF * depth, WALL_LEAST) * loose(face.detail))))


def pressing(face: Face, points: Sequence[Point2], depth: float, slope: float = 0.018) -> Made:
    """A panel pressed into the paint: a shallow cutter in the body's colour, whose sides slope in by `slope` so that
    they catch the light. Its floor keeps the body's curve."""
    ca, cb = centre_of(points)
    floor = [[(ca + (a - ca) * s, cb + (b - cb) * s) for a, b in inset_ring(points, slope)]
             for s in (1.0, 0.9, 0.75, 0.55, 0.35, 0.15)]
    front = min(face.depth(*p) for ring in (points, *floor) for p in ring) - CLEAR_OUT
    rings = [[face.plane(a, b, front) for a, b in points], [face.at(a, b, -0.003) for a, b in points],
             *([face.at(a, b, depth) for a, b in ring] for ring in floor)]
    return outward(_rings(face, rings, face.at(ca, cb, depth), ("body",) * len(rings),
                          start=face.plane(ca, cb, front), fixed=(1, 2, 3))), []        # the light turns at its edge, not over all of it


LENS_OFF = 0.12         # the outline of a coarser one is this near to its own / the narrower way across it: a badge stays an oval
SUNK = 0.03             # a lens whose rim goes down so far stands in a pocket, m


def lens(face: Face, points: Sequence[Point2], profile: Sequence[tuple[float, float]],
         roles: str | Sequence[str], crest: Sequence[float] = (), slack: float = math.inf) -> Mesh:
    """A surface that follows the body: rings at (share of the outline, sink into the body)
    from the rim to the middle, which has the last ring's sink. A level leaves out what makes a difference of less than `slack`,
    and never the rings at the shares `crest`, ridges that catch the light."""
    (ca, cb), (a0, a1, b0, b1) = centre_of(points), spread(points)
    if isinstance(roles, str):
        roles = (roles,) * len(profile)
    if face.detail.slack and profile[0][1] > SUNK:      # without its side, which its pocket hides
        profile, roles = profile[1:], roles[1:]

    def drawn(on: Face) -> tuple[list[list[Vec3]], Vec3]:
        return ([[on.at(ca + (a - ca) * s, cb + (b - cb) * s, sink) for a, b in points] for s, sink in profile],
                on.at(ca, cb, profile[-1][1]))
    rings, middle = drawn(face)
    like = [*drawn(face.full)[0], [drawn(face.full)[1]] * len(points)] if face.detail.slack else None
    return _rings(face, rings, middle, roles, like=like, slack=min(slack, LENS_OFF * min(a1 - a0, b1 - b0)),
                  fixed=[int(profile[0][1] > 0), *(k for k, (share, _) in enumerate(profile) if share in crest)])


FEW_RIBS = 3            # a coarser pane has no ribs, but where it is so narrow that these are all it has to catch the light, ..
MERGED = (2, 3)         # .. or where it is bright: then each stands for so many, at level 1 and at 2
CROWN_OFF, SLACK_OFF = 0.1, 0.1         # a coarser pane is this near to its own surface / how far it bulges, and / the slack more
PANE_LOOSE = 1.8        # and at most so many times as much at a coarser level than 1
NARROW_OFF = 0.045      # .. but no farther than this / the narrower way across it
WALL_OFF, WALL_LEAST, WALL_MOST = 0.04, 0.0018, 0.25         # and a pocket's outline / how deep it is, or m: its floor stays in the body


def relief(face: Face, points: Sequence[Point2], role: str, back: float, crown: float,
           ribs: int | None, edge: float = 0.016, pitch: float = 0.015,
           sink: float = 0.002, press: float | None = None) -> Mesh | None:
    """A moulded pane that fills a convex outline and bulges `crown` out of the body, rounded
    off within `edge` of its rim, its sides going down to `back`. `ribs` presses half-round
    ribs in it, each at one place on that axis (0: upright flutes, 1: level ribs). Its rim
    lies `sink` under the body, the ribs' feet `press` under their tops.
    None where the outline has no room for one."""
    axis = ribs or 0
    lo, hi = spread(points)[2 * axis:2 * axis + 2]
    soft = min(edge, 0.3 * (hi - lo))
    rim = (0.1 * soft, 0.35 * soft, 0.7 * soft) if soft > 0.0125 else (0.35 * soft,)

    def round_off(t: float) -> float:
        return math.sqrt(1.0 - (1.0 - min(1.0, max(0.0, t))) ** 2)
    if ribs is None:
        n = max(2, math.ceil((hi - lo - 2 * soft) / 0.03))
        places = [(lo + soft + (hi - lo - 2 * soft) * k / n, 0.0) for k in range(n + 1)]
    else:
        n = max(2, round((hi - lo - 2 * soft) / pitch))
        valley = foot = 0.35 * crown + 0.002 if press is None else press     # the last one lies at the foot of the pane's edge
        if face.detail.slack and role == "chrome":      # a bright one shows by its ribs: fewer, as steep
            less = max(2, round(n / MERGED[face.detail.slack > 1.5 * LOOSE]))
            n, valley = less, valley * n / less
        elif face.detail.slack and n > FEW_RIBS:
            valley = foot = 0.0
        places = [(lo + soft + (hi - lo - 2 * soft) * k / (3 * n), 0.0 if k % 3 else valley if 0 < k < 3 * n else foot) for k in range(3 * n + 1)]
    places = [*((lo + r, 0.0) for r in rim), *places, *((hi - r, 0.0) for r in rim[::-1])]
    b0, b1 = spread(points)[2 - 2 * axis:4 - 2 * axis]
    inside = max(2, math.ceil((b1 - b0 - 2 * edge) / 0.028))
    mb = MeshBuilder()
    rows, drawn = [], []        # of vertices, and of where on the face each is and how far under the body
    for s, low in places:
        t0, t1 = across(points, axis, s)
        length = t1 - t0
        if length < 0.014:
            continue
        near = min(edge, 0.3 * length)
        steps = [0.0, 0.3 * near, 0.65 * near]
        steps += [near + (length - 2 * near) * k / inside for k in range(inside + 1)]
        steps += [length - 0.65 * near, length - 0.3 * near, length]
        side = round_off(min(s - lo, hi - s) / soft)
        row = []
        for d in steps:
            swell = side * round_off(min(d, length - d) / near)
            q = (s, t0 + d) if axis == 0 else (t0 + d, s)
            row.append((q, sink - (crown - low) * swell))
        ends = [(s, t) if axis == 0 else (t, s) for t in (t0, t1)]
        drawn.append([(ends[0], back), *row, (ends[1], back)])
        rows.append([mb.vert(face.at(*q, by)) for q, by in drawn[-1]])

    def wind(ids: Sequence[int]) -> Sequence[int]:
        return face._wind(ids if axis == 0 else ids[::-1])
    if len(rows) < 2:
        return None
    if face.detail.slack:       # the same surface, of fewer of its points
        detail = face.detail.at_most(min(CROWN_OFF * crown + SLACK_OFF * face.detail.slack, NARROW_OFF * min(hi - lo, b1 - b0)) * min(PANE_LOOSE, loose(face.detail)) if role != "chrome" or ribs is None else 0.25 * valley)
        at = [[mb.verts[i] for i in row] for row in rows]
        # chosen on level 0's surface, so that a coarser level's are some of a finer one's
        like = [[face.full.at(*q, by) for q, by in row] for row in drawn]
        ks = detail.kept(like)
        line = detail.kept(list(zip(*like)), (1, len(at[0]) - 2))
        mb = MeshBuilder()
        rows = [[mb.vert(at[k][s]) for s in line[1:-1]] for k in ks]        # without its sides, which its pocket hides
    for one, two in zip(rows, rows[1:]):
        for k in range(len(one) - 1):
            mb.face(wind([one[k], two[k], two[k + 1], one[k + 1]]), role)
    if not face.detail.slack:
        mb.face(wind(rows[0]), role)
        mb.face(wind(rows[-1][::-1]), role)
    return mb.mesh()


def cup(face: Face, points: Sequence[Point2], front: float,
        profile: Sequence[tuple[float, float]], roles: Sequence[str], slack: float = math.inf) -> Mesh:
    """A rigid unit square to the view, a lamp's reflector: rings at (share of the outline,
    depth behind `front`), of which a level leaves out what makes a difference of less than `slack`."""
    ca, cb = centre_of(points)
    if face.detail.slack:       # without its side, which its pocket hides
        profile, roles = profile[1:], roles[1:]
    rings = [[face.plane(ca + (a - ca) * s, cb + (b - cb) * s, front + t) for a, b in points]
             for s, t in profile]
    return _rings(face, rings, face.plane(ca, cb, front + profile[-1][1]), roles, slack=slack,
                  like=[[(ca + (a - ca) * s, cb + (b - cb) * s, t) for a, b in points] for s, t in (*profile, (0.0, profile[-1][1]))])


def slab(face: Face, points: Sequence[Point2], role: str, proud: float,
         bevel: float = 0.0, front: float | None = None) -> Mesh:
    """A flat plate over the body, its face `proud` of the body's nearest point (or at the
    given depth) and its back sunk in it everywhere."""
    depths = [face.depth(*p) for p in (*points, centre_of(points))]
    front = min(depths) - proud if front is None else front
    back = max(max(depths), front) + 0.012
    bevel = bevel if bevel > face.detail.slack else 0.0
    ca, cb = centre_of(points)
    rings = [[face.plane(a, b, back) for a, b in points],
             [face.plane(a, b, front + bevel) for a, b in points]]
    if bevel:
        rings.append([face.plane(a, b, front) for a, b in inset_ring(points, bevel)])
    return outward(_rings(face, rings, face.plane(ca, cb, front), (role,) * (len(rings) - 1),
                          start=face.plane(ca, cb, back), fixed=(len(rings) - 1,)))


def _edge_normals(points: Sequence[Point2]) -> list[Point2]:
    """The outward normal at each point of a counter-clockwise outline."""
    n = len(points)
    out = []
    for k in range(n):
        (a0, b0), (a1, b1) = points[k - 1], points[(k + 1) % n]
        length = math.hypot(a1 - a0, b1 - b0) or 1.0
        out.append(((b1 - b0) / length, (a0 - a1) / length))
    return out


def inset_ring(points: Sequence[Point2], gap: float) -> Outline:
    """The outline moved in by a small `gap`, point for point (out, where negative)."""
    return [(a - na * gap, b - nb * gap) for (a, b), (na, nb) in
            zip(points, _edge_normals(points))]


RIM_OFF = 0.4           # a rim shows how its outline turns on all its sides: the share of the slack that it may stray, ..
SMALL_RIM = 0.03        # .. but no more than this / the narrower way across it


def bead(face: Face, points: Sequence[Point2], section: Sequence[tuple[float, float]],
         role: str) -> Mesh:
    """A closed rim round an outline: `section` is a loop of (out from the outline, sink)."""
    rings = []
    if len(section) > 5:
        section = boxed(section, face.detail)
    for (a, b), (na, nb) in zip(points, _edge_normals(points)):
        rings.append([face.at(a + na * out, b + nb * out, sink) for out, sink in section])
    if face.detail.slack:
        a0, a1, b0, b1 = spread(points)
        detail = face.detail.at_most(min(RIM_OFF * face.detail.slack, SMALL_RIM * min(a1 - a0, b1 - b0)))
        return _strip(face, [rings[k] for k in around(list(zip(*rings)), detail)], section, role, True)
    return loft(rings, role, closed=True)


def _strip(face: Face, rings: Sequence[Sequence[Vec3]], section: Sequence[Point2], role: str, closed: bool = False) -> Mesh:
    """A coarser bar or rim on the body, without its back and its ends, which are out of sight."""
    mb, n, deep = MeshBuilder(), len(section), max(sink for _, sink in section)
    ids = [mb.ring(ring) for ring in rings]
    for one, two in zip(ids, [*ids[1:], *(ids[:1] if closed else [])]):
        for k in range(n):
            j = (k + 1) % n
            if not section[k][1] == section[j][1] == deep:
                mb.face((one[k], two[k], two[j], one[j]), role)
    strip = mb.mesh()
    seen = sum(dot(face_normal(strip, f), face.d) for f in strip.faces)
    return strip if seen < 0 else flipped(strip)


def bar(face: Face, p: Point2, q: Point2, section: Sequence[tuple[float, float]], role: str,
        step: float = 0.12, box: bool = True) -> Mesh:
    """A straight bar from p to q that follows the body: `section` is a loop of (across,
    sink). A coarser one is a `box` where its edges may go."""
    m = max(1, math.ceil(math.dist(p, q) / step))
    if box:
        section = boxed(section, face.detail)
    length = math.dist(p, q)
    na, nb = (p[1] - q[1]) / length, (q[0] - p[0]) / length
    rings = []
    for k in range(m + 1):
        a, b = _toward(p, q, k / m)
        depth = face.depth(a, b)
        rings.append([face.plane(a + na * u, b + nb * u, depth + sink) for u, sink in section])
    if face.detail.slack:
        return _strip(face, [rings[k] for k in face.detail.kept(rings)], section, role)
    return loft(rings, role)


# ---------- along a path ---------------------------------------------------

def ribbon(path: Path, section: Sequence[tuple[float, float]], role: str | Sequence[str],
           closed: bool = False) -> Mesh:
    """A solid swept along a path: `section` is a loop of (across, out of the body)."""
    return sweep([p for p, _ in path], section, [n for _, n in path], role, closed)


PANEL_EDGE = 0.003      # the bevel at each side of a shut line, m


def groove(path: Path, width: float, depth: float, closed: bool = False,
           out: float = 0.012) -> Mesh:
    """The cutter of a shut line along a path: a black slot `width` wide between the two
    panels' rounded edges, which catch the light."""
    h, w = width / 2, width / 2 + PANEL_EDGE + out
    return ribbon(path, ((-h, -depth), (h, -depth), (h, -PANEL_EDGE), (w, out), (-w, out),
                         (-h, -PANEL_EDGE)),
                  ("trim", "trim", "body", "body", "body", "trim"), closed)
