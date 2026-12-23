"""Laying parts on the car's shell: outlines, pockets, lenses, beads and grooves. Pure Python.

A `Face` is the shell seen along one direction, with two axes across it: `a` (outward on the
front and tail, rearward on the sides) and `b` (up; rearward seen from above). A part is
drawn there as a flat outline, and every point of it takes its depth from a ray cast at the
shell, so the part follows whatever shape the body has. A `Path` is a line on the shell with
its normals: a shut line, a bumper's edge, a moulding.
"""
import math
from collections.abc import Sequence

from .mesh import (Mesh, MeshBuilder, RayMesh, Vec3, add, cross, dot, norm, outward, scale, sub)

Point2 = tuple[float, float]
Outline = list[Point2]                  # closed, counter-clockwise in (a, b)
Path = list[tuple[Vec3, Vec3]]          # points on the shell, each with its outward normal

STAND_OFF = 4.0         # a face's rays start this far out from its centre, m
CLEAR_OUT = 0.05        # a pocket's cutter starts this far outside the body, m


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


def ellipse(hw: float, hh: float, n: int = 24) -> Outline:
    return [(hw * math.cos(2 * math.pi * k / n), hh * math.sin(2 * math.pi * k / n))
            for k in range(n)]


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


def tidy(points: Sequence[Point2], least: float = 1.5e-3) -> Outline:
    """The outline without points closer together than `least`."""
    out: Outline = []
    for p in points:
        if not out or math.dist(p, out[-1]) > least:
            out.append(p)
    while len(out) > 1 and math.dist(out[0], out[-1]) <= least:
        out.pop()
    return out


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


# ---------- the shell seen along one direction -----------------------------

class Face:
    """The shell seen along `direction`; (0, 0) is `centre`, `half` the reach on each axis."""

    def __init__(self, rays: RayMesh, centre: Vec3, direction: Vec3, half: Point2) -> None:
        self.d = d = norm(direction)
        if abs(d[2]) > 0.99:
            self.ua, self.ub = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)
        else:
            ua = norm(cross(d, (0.0, 0.0, 1.0)))
            if ua[0] < -1e-9 or (abs(ua[0]) <= 1e-9 and ua[1] < 0):
                ua = scale(ua, -1.0)
            ub = cross(ua, d)
            self.ua, self.ub = ua, ub if ub[2] > 0 else scale(ub, -1.0)
        self.centre = centre
        self.flip = dot(cross(self.ua, self.ub), d) > 0
        ca, cb = dot(centre, self.ua), dot(centre, self.ub)
        self.near = rays.near(self.ua, self.ub, (ca - half[0], ca + half[0],
                                                 cb - half[1], cb + half[1]))
        self._hits: dict[Point2, tuple[float, Vec3] | None] = {}

    def plane(self, a: float, b: float, depth: float) -> Vec3:
        """The point at (a, b), `depth` along the view from the centre's plane."""
        return add(add(self.centre, scale(self.ua, a)),
                   add(scale(self.ub, b), scale(self.d, depth)))

    def hit(self, a: float, b: float) -> tuple[float, Vec3] | None:
        """(depth, normal) of the shell at (a, b), or None beside it."""
        key = (a, b)
        if key not in self._hits:
            found = self.near.cast(self.plane(a, b, -STAND_OFF), self.d)
            self._hits[key] = found and (dot(sub(found[0], self.centre), self.d), found[1])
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


# ---------- solids and surfaces on a face ----------------------------------

def _rings(face: Face, rings: Sequence[Sequence[Vec3]], middle: Vec3 | None,
           roles: Sequence[str], start: Vec3 | None = None) -> Mesh:
    """Rings joined by quads, each band in its role, from the outside in as the view sees
    them; `middle` closes the last ring and `start` the first."""
    mb = MeshBuilder()
    ids = [[mb.vert(p) for p in ring] for ring in rings]
    n = len(ids[0])
    for outer, inner, role in zip(ids, ids[1:], roles):
        for k in range(n):
            j = (k + 1) % n
            mb.face(face._wind([outer[k], outer[j], inner[j], inner[k]]), role)
    for ring, point, turn in ((ids[-1], middle, 1), (ids[0], start, -1)):
        if point is not None:
            c = mb.vert(point)
            role = roles[-1] if turn == 1 else roles[0]
            for k in range(n):
                mb.face(face._wind([ring[k], ring[(k + 1) % n], c][::turn]), role)
    return mb.mesh()


def pocket(face: Face, points: Sequence[Point2], depth: float, wall: str, floor: str) -> Mesh:
    """A closed cutter that leaves a pocket `depth` deep with a floor shaped as the body is."""
    ca, cb = centre_of(points)
    shares = (1.0, 0.66, 0.33)
    grid = [[(ca + (a - ca) * s, cb + (b - cb) * s) for a, b in points] for s in shares]
    front = min(face.depth(*p) for ring in grid for p in ring)
    front = min(front, face.depth(ca, cb)) - CLEAR_OUT
    rings = [[face.plane(a, b, front) for a, b in points]]
    rings += [[face.at(a, b, depth) for a, b in ring] for ring in grid]
    return outward(_rings(face, rings, face.at(ca, cb, depth), (wall, *(floor,) * 3),
                          start=face.plane(ca, cb, front)))


def lens(face: Face, points: Sequence[Point2], profile: Sequence[tuple[float, float]],
         roles: str | Sequence[str]) -> Mesh:
    """A surface that follows the body: rings at (share of the outline, sink into the body)
    from the rim to the middle, which has the last ring's sink."""
    ca, cb = centre_of(points)
    if isinstance(roles, str):
        roles = (roles,) * len(profile)
    rings = [[face.at(ca + (a - ca) * s, cb + (b - cb) * s, sink) for a, b in points]
             for s, sink in profile]
    return _rings(face, rings, face.at(ca, cb, profile[-1][1]), roles)


def cup(face: Face, points: Sequence[Point2], front: float,
        profile: Sequence[tuple[float, float]], roles: Sequence[str]) -> Mesh:
    """A rigid unit square to the view, a lamp's reflector: rings at (share of the outline,
    depth behind `front`)."""
    ca, cb = centre_of(points)
    rings = [[face.plane(ca + (a - ca) * s, cb + (b - cb) * s, front + t) for a, b in points]
             for s, t in profile]
    return _rings(face, rings, face.plane(ca, cb, front + profile[-1][1]), roles)


def slab(face: Face, points: Sequence[Point2], role: str, proud: float,
         bevel: float = 0.0, front: float | None = None) -> Mesh:
    """A flat plate over the body, its face `proud` of the body's nearest point (or at the
    given depth) and its back sunk in it everywhere."""
    depths = [face.depth(*p) for p in (*points, centre_of(points))]
    front = min(depths) - proud if front is None else front
    back = max(max(depths), front) + 0.012
    ca, cb = centre_of(points)
    rings = [[face.plane(a, b, back) for a, b in points],
             [face.plane(a, b, front + bevel) for a, b in points]]
    if bevel:
        rings.append([face.plane(a, b, front) for a, b in inset_ring(points, bevel)])
    return outward(_rings(face, rings, face.plane(ca, cb, front), (role,) * (len(rings) - 1),
                          start=face.plane(ca, cb, back)))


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


def bead(face: Face, points: Sequence[Point2], section: Sequence[tuple[float, float]],
         role: str) -> Mesh:
    """A closed rim round an outline: `section` is a loop of (out from the outline, sink)."""
    rings = []
    for (a, b), (na, nb) in zip(points, _edge_normals(points)):
        rings.append([face.at(a + na * out, b + nb * out, sink) for out, sink in section])
    return outward(_tube(rings, role, closed=True))


def bar(face: Face, p: Point2, q: Point2, section: Sequence[tuple[float, float]], role: str,
        step: float = 0.12) -> Mesh:
    """A straight bar from p to q that follows the body: `section` is a loop of (across,
    sink)."""
    m = max(1, math.ceil(math.dist(p, q) / step))
    length = math.dist(p, q)
    na, nb = (p[1] - q[1]) / length, (q[0] - p[0]) / length
    rings = []
    for k in range(m + 1):
        a, b = _toward(p, q, k / m)
        depth = face.depth(a, b)
        rings.append([face.plane(a + na * u, b + nb * u, depth + sink) for u, sink in section])
    return outward(_tube(rings, role))


# ---------- along a path ---------------------------------------------------

def _tube(rings: Sequence[Sequence[Vec3]], role: str, closed: bool = False) -> Mesh:
    """A solid through rings of equal size, joined end to end or capped."""
    mb = MeshBuilder()
    ids = [[mb.vert(p) for p in ring] for ring in rings]
    n = len(ids[0])
    for one, two in zip(ids, [*ids[1:], ids[0]] if closed else ids[1:]):
        for k in range(n):
            j = (k + 1) % n
            mb.face([one[k], two[k], two[j], one[j]], role)
    if not closed:
        mb.face(ids[0], role)
        mb.face(ids[-1][::-1], role)
    return mb.mesh()


def ribbon(path: Path, section: Sequence[tuple[float, float]], role: str,
           closed: bool = False) -> Mesh:
    """A solid swept along a path: `section` is a loop of (across, out of the body)."""
    n = len(path)
    rings = []
    for i, (p, normal) in enumerate(path):
        before = path[i - 1 if closed or i else 0][0]
        after = path[(i + 1) % n if closed or i < n - 1 else i][0]
        t = norm(sub(after, before))
        up = norm(sub(normal, scale(t, dot(normal, t))))
        side = cross(up, t)
        rings.append([add(p, add(scale(side, u), scale(up, v))) for u, v in section])
    return outward(_tube(rings, role, closed))


def groove(path: Path, width: float, depth: float, closed: bool = False,
           out: float = 0.012) -> Mesh:
    """The cutter of a shut line along a path."""
    h = width / 2
    return ribbon(path, ((-h, -depth), (h, -depth), (h, out), (-h, out)), "trim", closed)
