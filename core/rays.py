"""Rays cast at a mesh, and what they tell: where a part meets another, and which of its faces
lie buried in one. Pure Python."""
import math
from collections.abc import Iterator, Sequence
from itertools import chain

from .mesh import Mesh, Vec3, add, bounds, cross, dot, face_normal, lerp, norm, scale, sub


def _dist2(a: Vec3, b: Vec3) -> float:
    return (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2


# A query skips a triangle only when the triangle's bounds, widened by this much, miss
# it: far more than the 1e-9 barycentric tolerance of `RayMesh.cast` and than any
# rounding, so a skipped triangle is one the full test would also have rejected.
SKIP_MARGIN = 1e-5
LEAF = 8           # triangles per bounding box in `RayMesh.near`, consecutive in list order
BEAM_CELLS = 12    # least grid cells per axis over the box of a `RayMesh.near` subset
BEAM_MIN = 32      # a subset of no more triangles than this is not worth a grid


class RayMesh:
    """A triangle soup for casting rays against (Möller-Trumbore), in pure Python.

    Both queries skip triangles they cannot reach and visit the rest in list order, so
    every answer, tie-breaks included, is the one a test of every triangle gives.
    `near` tests LEAF triangles at a time against their bounding box; the subset it
    returns, unless it is small, keeps a grid of its triangles over the box it was asked
    for (`_Beam`), so a ray cast along the subset's axis tests only the triangles in its
    cell."""

    def __init__(self, mesh: Mesh) -> None:
        self.verts = verts = mesh.verts
        self.corners: list[tuple[int, int, int]] = []       # of each triangle, in `verts`
        for f in mesh.faces:
            if (len(f) == 4 and _dist2(verts[f[1]], verts[f[3]])
                    < _dist2(verts[f[0]], verts[f[2]]) - 1e-12):
                f = f[1:] + f[:1]      # split along the shorter diagonal: mirror-symmetric
            for a, b in zip(f[1:-1], f[2:]):
                self.corners.append((f[0], a, b))
        self._set([(verts[i], verts[j], verts[m]) for i, j, m in self.corners], None)

    @staticmethod
    def _subset(tris: list[tuple[Vec3, Vec3, Vec3]], beam: "_Beam | None") -> "RayMesh":
        rm = RayMesh.__new__(RayMesh)
        rm._set(tris, beam)
        return rm

    def _set(self, tris: list[tuple[Vec3, Vec3, Vec3]], beam: "_Beam | None") -> None:
        self.tris = tris
        self._groups: list[tuple[float, float, float, float, float, float, int, int]] | None = None
        self._edges: list[tuple[Vec3, Vec3, Vec3, Vec3]] | None = None
        self._beam = beam

    def _bounding_boxes(self) -> list[tuple[float, float, float, float, float, float, int, int]]:
        """(centre, half size, first, end) of each run of LEAF triangles."""
        if self._groups is None:
            self._groups = []
            for k in range(0, len(self.tris), LEAF):
                xs, ys, zs = zip(*chain.from_iterable(self.tris[k:k + LEAF]))
                x0, y0, z0, x1, y1, z1 = min(xs), min(ys), min(zs), max(xs), max(ys), max(zs)
                self._groups.append(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2,
                                     (x1 - x0) / 2, (y1 - y0) / 2, (z1 - z0) / 2, k, k + LEAF))
        return self._groups

    def near(self, ua: Vec3, ub: Vec3, box2: tuple[float, float, float, float]) -> "RayMesh":
        """The triangles whose projection on axes (ua, ub) overlaps box2
        (a0, a1, b0, b1): rays cast along ua x ub inside that box need no others."""
        a0, a1, b0, b1 = box2
        ua0, ua1, ua2 = ua
        ub0, ub1, ub2 = ub
        sa0, sa1, sa2, sb0, sb1, sb2 = (abs(c) for c in (*ua, *ub))
        kept, spans = [], []
        for cx, cy, cz, hx, hy, hz, first, end in self._bounding_boxes():
            # the run's box projected on each axis, widened by SKIP_MARGIN
            ca = cx * ua0 + cy * ua1 + cz * ua2
            ra = hx * sa0 + hy * sa1 + hz * sa2 + SKIP_MARGIN
            if ca + ra < a0 or ca - ra > a1:
                continue
            cb = cx * ub0 + cy * ub1 + cz * ub2
            rb = hx * sb0 + hy * sb1 + hz * sb2 + SKIP_MARGIN
            if cb + rb < b0 or cb - rb > b1:
                continue
            for tri in self.tris[first:end]:
                # dot(p, ua) and dot(p, ub) of each corner, written out
                p, q, w = tri
                pa = p[0] * ua0 + p[1] * ua1 + p[2] * ua2
                qa = q[0] * ua0 + q[1] * ua1 + q[2] * ua2
                wa = w[0] * ua0 + w[1] * ua1 + w[2] * ua2
                if (pa < a0 and qa < a0 and wa < a0) or (pa > a1 and qa > a1 and wa > a1):
                    continue
                pb = p[0] * ub0 + p[1] * ub1 + p[2] * ub2
                qb = q[0] * ub0 + q[1] * ub1 + q[2] * ub2
                wb = w[0] * ub0 + w[1] * ub1 + w[2] * ub2
                if (pb < b0 and qb < b0 and wb < b0) or (pb > b1 and qb > b1 and wb > b1):
                    continue
                kept.append(tri)
                spans.append((min(pa, qa, wa), max(pa, qa, wa), min(pb, qb, wb), max(pb, qb, wb)))
        beam = _Beam(ua, ub, box2, kept, spans) if len(kept) > BEAM_MIN else None
        return RayMesh._subset(kept, beam)

    def cast(self, origin: Vec3, direction: Vec3) -> tuple[Vec3, Vec3] | None:
        """Nearest hit (point, unit normal facing the ray) or None. Among hits at the
        same distance the first triangle in list order wins."""
        best, normal = 1e30, None
        for t, n in self._hits(origin, direction):
            if t < best:
                best, normal = t, n
        if normal is None:
            return None
        return (add(origin, scale(direction, best)),
                normal if dot(normal, direction) < 0 else scale(normal, -1))

    def depth_in(self, origin: Vec3, direction: Vec3) -> int:
        """How many more surfaces the ray leaves by than it enters by: 1 from inside a closed
        mesh, 0 from outside. Another number says the ray ran through an edge."""
        return sum(1 if dot(n, direction) > 0 else -1 for _, n in self._hits(origin, direction))

    def _hits(self, origin: Vec3, direction: Vec3) -> Iterator[tuple[float, Vec3]]:
        """(distance, unit normal) of every triangle the ray meets, in list order."""
        if self._edges is None:     # corner, both edges from it and unit normal, once
            self._edges = []
            for a, b, c in self.tris:
                e1, e2 = sub(b, a), sub(c, a)
                self._edges.append((a, e1, e2, norm(cross(e1, e2))))
        found = self._beam.candidates(origin, direction) if self._beam else None
        edges = self._edges if found is None else [self._edges[k] for k in found]
        # sub, cross and dot written out, in the same order of operations
        ox, oy, oz = origin
        dx, dy, dz = direction
        for a, e1, e2, n in edges:
            pvx, pvy, pvz = (dy * e2[2] - dz * e2[1], dz * e2[0] - dx * e2[2],
                             dx * e2[1] - dy * e2[0])
            det = e1[0] * pvx + e1[1] * pvy + e1[2] * pvz
            if abs(det) < 1e-12:
                continue
            inv = 1.0 / det
            tx, ty, tz = ox - a[0], oy - a[1], oz - a[2]
            u = (tx * pvx + ty * pvy + tz * pvz) * inv
            if u < -1e-9 or u > 1 + 1e-9:
                continue
            qx, qy, qz = ty * e1[2] - tz * e1[1], tz * e1[0] - tx * e1[2], tx * e1[1] - ty * e1[0]
            v = (dx * qx + dy * qy + dz * qz) * inv
            if v < -1e-9 or u + v > 1 + 1e-9:
                continue
            t = (e2[0] * qx + e2[1] * qy + e2[2] * qz) * inv
            if t > 1e-6:
                yield t, n


class _Beam:
    """A grid over box2 on axes (ua, ub), each cell listing, in list order, the
    triangles whose projected bounds (widened by SKIP_MARGIN) overlap it."""

    def __init__(self, ua: Vec3, ub: Vec3, box2: tuple[float, float, float, float],
                 tris: Sequence[tuple[Vec3, Vec3, Vec3]],
                 spans: Sequence[tuple[float, float, float, float]]) -> None:
        self.ua, self.ub = ua, ub
        self.a0, self.a1, self.b0, self.b1 = box2
        self.count = n = max(BEAM_CELLS, int(math.sqrt(len(tris))))
        self.ca = max(self.a1 - self.a0, 1e-9) / n
        self.cb = max(self.b1 - self.b0, 1e-9) / n
        xs, ys, zs = zip(*(p for tri in tris for p in tri)) if tris else ((0.0,),) * 3
        self.lo, self.hi = (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))
        self.cells: list[list[int]] = [[] for _ in range(n * n)]
        for k, (amin, amax, bmin, bmax) in enumerate(spans):
            ia0, ia1 = self._cells(amin, amax, self.a0, self.ca)
            ib0, ib1 = self._cells(bmin, bmax, self.b0, self.cb)
            for ia in range(ia0, ia1 + 1):
                for ib in range(ib0, ib1 + 1):
                    self.cells[ia * n + ib].append(k)

    def _cells(self, x0: float, x1: float, start: float, size: float) -> tuple[int, int]:
        """The first and last cell (clamped to the grid) that [x0, x1], widened by
        SKIP_MARGIN, overlaps."""
        last = self.count - 1
        i0 = int((x0 - SKIP_MARGIN - start) / size)   # truncation: negatives clamp to 0
        i1 = int((x1 + SKIP_MARGIN - start) / size)
        return min(max(i0, 0), last), min(max(i1, 0), last)

    def candidates(self, origin: Vec3, direction: Vec3) -> list[int] | None:
        """The triangles a ray may hit, in list order; None means all of them (a ray
        not along the beam, or one leaving the grid)."""
        # how far the ray's projection can drift while it is within reach of a triangle
        reach = math.sqrt(sum(max(abs(origin[i] - self.lo[i]), abs(origin[i] - self.hi[i])) ** 2
                              for i in range(3)))
        length = math.sqrt(dot(direction, direction))
        if length < 1e-12:
            return None
        ma = reach * abs(dot(direction, self.ua)) / length
        mb = reach * abs(dot(direction, self.ub)) / length
        oa, ob = dot(origin, self.ua), dot(origin, self.ub)
        m = SKIP_MARGIN
        if (oa - ma - m < self.a0 or oa + ma + m > self.a1
                or ob - mb - m < self.b0 or ob + mb + m > self.b1):
            return None
        ia0, ia1 = self._cells(oa - ma, oa + ma, self.a0, self.ca)
        ib0, ib1 = self._cells(ob - mb, ob + mb, self.b0, self.cb)
        if ia0 == ia1 and ib0 == ib1:
            return self.cells[ia0 * self.count + ib0]
        return sorted({k for ia in range(ia0, ia1 + 1) for ib in range(ib0, ib1 + 1)
                       for k in self.cells[ia * self.count + ib]})


# ---------- buried faces -----------------------------------------------------

IN_FRONT = 1e-5         # how far off a face the space before it is looked at, m
LOOKS = tuple(norm(d) for d in ((0.31, 0.17, 0.94), (-0.83, 0.42, 0.37), (0.23, -0.91, 0.35)))
#                         askew, so that a ray seldom runs along a face or through an edge


class Inside:
    """Whether a point is inside a closed mesh with outward faces. Made once per mesh: that is
    the slow part."""

    def __init__(self, solid: Mesh) -> None:
        self.rays = rays = RayMesh(solid)
        self.lo, self.hi = bounds((solid,))
        self.beams = []
        for d in LOOKS:
            ua = norm(cross(d, (0.0, 0.0, 1.0)))
            ub = cross(ua, d)
            a, b = zip(*((dot(p, ua), dot(p, ub)) for p in solid.verts))
            self.beams.append((d, rays.near(ua, ub, (min(a), max(a), min(b), max(b)))))

    def __call__(self, p: Vec3) -> bool:
        if any(not low < c < high for low, c, high in zip(self.lo, p, self.hi)):
            return False
        count = 0
        for d, beam in self.beams:
            count = beam.depth_in(p, d)
            if count in (0, 1):
                break
        return count > 0


def _pierces(p: Vec3, q: Vec3, tri: tuple[Vec3, Vec3, Vec3]) -> bool:
    """Whether the segment from p to q goes through a triangle."""
    def side(a: Vec3, b: Vec3, c: Vec3, d: Vec3) -> float:
        return dot(cross(sub(b, a), sub(c, a)), sub(d, a))
    a, b, c = tri
    if side(a, b, c, p) * side(a, b, c, q) >= 0.0:
        return False
    turns = (side(p, q, a, b), side(p, q, b, c), side(p, q, c, a))
    return min(turns) >= 0.0 or max(turns) <= 0.0


def _meets_surface(polygon: Sequence[Vec3], rays: RayMesh) -> bool:
    """Whether a flat polygon meets the surface that `rays` holds: a side of either goes through
    the other."""
    lo, hi = (tuple(map(f, zip(*polygon))) for f in (min, max))
    sides = list(zip(polygon, (*polygon[1:], polygon[0])))
    fan = [(polygon[0], b, c) for b, c in zip(polygon[1:-1], polygon[2:])]
    flat = Mesh(tuple(polygon), (tuple(range(len(polygon))),), ("",))
    n = norm(face_normal(flat, flat.faces[0]))
    for cx, cy, cz, hx, hy, hz, first, end in rays._bounding_boxes():
        if (cx + hx < lo[0] or cx - hx > hi[0] or cy + hy < lo[1] or cy - hy > hi[1]
                or cz + hz < lo[2] or cz - hz > hi[2]):
            continue
        for tri in rays.tris[first:end]:
            if any(max(c) < low or min(c) > high for low, c, high in zip(lo, zip(*tri), hi)):
                continue
            if any(_pierces(p, q, tri) for p, q in sides):
                return True
            # through a concave polygon's fan: an odd number of its triangles, by which way they turn
            if any(sum((1 if dot(cross(sub(b, a), sub(c, a)), n) > 0 else -1) * _pierces(p, q, (a, b, c))
                       for a, b, c in fan) for p, q in zip(tri, (*tri[1:], tri[0]))):
                return True
    return False


def buried_faces(mesh: Mesh, inside: Inside) -> list[int]:
    """The faces of `mesh`, by their index, that cannot be seen because the space right before
    them is `inside` another solid: a stalk's end sunk in a door, the side of a box that lies on
    another. A face that shares the solid's surface and looks the same way is seen, and so is
    one that comes out into the open anywhere: its corners, drawn in a little, are inside and the
    solid's surface does not go through what is between them."""
    found = []
    for k, f in enumerate(mesh.faces):
        off = scale(norm(face_normal(mesh, f)), IN_FRONT)
        corners = [mesh.verts[i] for i in f]
        middle = scale(tuple(map(sum, zip(*corners))), 1.0 / len(corners))
        before = [add(lerp(p, middle, 0.01), off) for p in corners]
        if all(map(inside, before)) and not _meets_surface(before, inside.rays):
            found.append(k)
    return found
