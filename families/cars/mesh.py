"""Pure-Python mesh pieces for the cars family: no bpy.

A Mesh is plain data (vertices, polygons, one material role per polygon), so the
car's geometry can be planned, compared and tested outside Blender. Polygons wind
counter-clockwise seen from outside (outward normals). build.py turns Meshes into
Blender objects.
"""
import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass

Vec3 = tuple[float, float, float]


@dataclass(frozen=True)
class Mesh:
    verts: tuple[Vec3, ...]
    faces: tuple[tuple[int, ...], ...]
    roles: tuple[str, ...]     # material role of each face


class MeshBuilder:
    """Collects vertices and faces; `mesh()` freezes them."""

    def __init__(self) -> None:
        self.verts: list[Vec3] = []
        self.faces: list[tuple[int, ...]] = []
        self.roles: list[str] = []

    def vert(self, p: Sequence[float]) -> int:
        self.verts.append((float(p[0]), float(p[1]), float(p[2])))
        return len(self.verts) - 1

    def face(self, idx: Sequence[int], role: str) -> None:
        self.faces.append(tuple(idx))
        self.roles.append(role)

    def add(self, mesh: Mesh) -> None:
        base = len(self.verts)
        self.verts.extend(mesh.verts)
        self.faces.extend(tuple(i + base for i in f) for f in mesh.faces)
        self.roles.extend(mesh.roles)

    def mesh(self) -> Mesh:
        return Mesh(tuple(self.verts), tuple(self.faces), tuple(self.roles))


# ---------- vector helpers -------------------------------------------------

def add(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def sub(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def scale(a: Vec3, s: float) -> Vec3:
    return (a[0] * s, a[1] * s, a[2] * s)


def dot(a: Vec3, b: Vec3) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a: Vec3, b: Vec3) -> Vec3:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def norm(a: Vec3) -> Vec3:
    n = math.sqrt(dot(a, a))
    return (a[0] / n, a[1] / n, a[2] / n) if n > 1e-12 else (0.0, 0.0, 1.0)


def lerp(a: Vec3, b: Vec3, t: float) -> Vec3:
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)


# ---------- measures (used by tests and the sidecar) -----------------------

def face_normal(mesh: Mesh, f: Sequence[int]) -> Vec3:
    """Newell normal (not normalised: its length is twice the polygon area)."""
    nx = ny = nz = 0.0
    for a, b in zip(f, (*f[1:], f[0])):
        p, q = mesh.verts[a], mesh.verts[b]
        nx += (p[1] - q[1]) * (p[2] + q[2])
        ny += (p[2] - q[2]) * (p[0] + q[0])
        nz += (p[0] - q[0]) * (p[1] + q[1])
    return (nx, ny, nz)


def face_area(mesh: Mesh, f: Sequence[int]) -> float:
    return 0.5 * math.sqrt(dot(*(face_normal(mesh, f),) * 2))


def signed_volume(mesh: Mesh) -> float:
    """Volume enclosed by a closed mesh; positive when the faces point outward."""
    vol = 0.0
    for f in mesh.faces:
        p0 = mesh.verts[f[0]]
        for a, b in zip(f[1:-1], f[2:]):
            vol += dot(p0, cross(mesh.verts[a], mesh.verts[b])) / 6.0
    return vol


def bounds(meshes: Sequence[Mesh]) -> tuple[Vec3, Vec3]:
    pts = [p for m in meshes for p in m.verts]
    lo = (min(p[0] for p in pts), min(p[1] for p in pts), min(p[2] for p in pts))
    hi = (max(p[0] for p in pts), max(p[1] for p in pts), max(p[2] for p in pts))
    return lo, hi


def triangles(mesh: Mesh) -> int:
    return sum(len(f) - 2 for f in mesh.faces)


# ---------- primitives -----------------------------------------------------

def lathe(mb: MeshBuilder, profile: Sequence[tuple[float, float]], segments: int,
          roles: str | Sequence[str], centre: Vec3 = (0.0, 0.0, 0.0),
          phase: float = -math.pi / 2) -> None:
    """Revolve a profile of (radius, x) points about the X axis through `centre`.

    Faces point outward when the profile runs with the outside on its left as it
    goes, seen with +X to the right and +radius up (i.e. drawn clockwise around
    the solid). A point with radius 0 becomes a single pole vertex. `roles` is
    one role or one per profile segment. The first segment starts at angle
    `phase` (default: straight down, so a tyre has a vertex on the ground)."""
    if isinstance(roles, str):
        roles = [roles] * (len(profile) - 1)
    cx, cy, cz = centre
    rings: list[list[int]] = []
    for r, x in profile:
        if r <= 1e-9:
            rings.append([mb.vert((cx + x, cy, cz))] * segments)
            continue
        ring = []
        for s in range(segments):
            a = phase + 2 * math.pi * s / segments
            ring.append(mb.vert((cx + x, cy + r * math.cos(a), cz + r * math.sin(a))))
        rings.append(ring)
    for k in range(len(profile) - 1):
        r0, r1 = rings[k], rings[k + 1]
        for s in range(segments):
            t = (s + 1) % segments
            quad = [r0[s], r0[t], r1[t], r1[s]]
            idx = [v for i, v in enumerate(quad) if v != quad[i - 1]]   # drop pole repeats
            if len(idx) >= 3:
                mb.face(idx, roles[k])


def box(mb: MeshBuilder, lo: Vec3, hi: Vec3, role: str) -> None:
    """Axis-aligned closed box."""
    x0, y0, z0 = lo
    x1, y1, z1 = hi
    c = [mb.vert(p) for p in ((x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
                              (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1))]
    for f in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
        mb.face([c[i] for i in f], role)


def loft(mb: MeshBuilder, rings: Sequence[Sequence[Vec3]], role: str,
         cap_start: bool = True, cap_end: bool = True) -> None:
    """Join closed rings of equal size with quads; cap the ends with a fan.

    Faces point outward when each ring runs counter-clockwise seen from the end
    the rings advance towards (right-hand rule along the loft direction)."""
    ids = [[mb.vert(p) for p in ring] for ring in rings]
    n = len(ids[0])
    for a, b in zip(ids, ids[1:]):
        for s in range(n):
            t = (s + 1) % n
            mb.face([a[s], b[s], b[t], a[t]], role)
    for ring, end in ((ids[0], cap_start), (ids[-1], cap_end)):
        if not end:
            continue
        pts = [mb.verts[i] for i in ring]
        c = mb.vert(scale((sum(p[0] for p in pts), sum(p[1] for p in pts),
                           sum(p[2] for p in pts)), 1.0 / n))
        for s in range(n):
            t = (s + 1) % n
            mb.face([c, ring[t], ring[s]] if ring is ids[0] else [c, ring[s], ring[t]], role)


def tube(mb: MeshBuilder, path: Sequence[Vec3], radius: float, sides: int, role: str,
         up: Vec3 = (0.0, 0.0, 1.0)) -> None:
    """A round tube along a polyline, capped at both ends."""
    rings = []
    for i, p in enumerate(path):
        a = path[max(i - 1, 0)]
        b = path[min(i + 1, len(path) - 1)]
        t = norm(sub(b, a))
        side = cross(t, up)
        if dot(side, side) < 1e-8:
            side = cross(t, (1.0, 0.0, 0.0))
        side = norm(side)
        up2 = cross(side, t)
        # mitre: widen the ring at a bend so the tube keeps its thickness
        k = 1.0
        if 0 < i < len(path) - 1:
            t0, t1 = norm(sub(p, a)), norm(sub(b, p))
            k = 1.0 / max(0.5, math.sqrt((1 + dot(t0, t1)) / 2))
        ring = []
        for s in range(sides):
            ang = 2 * math.pi * s / sides
            off = add(scale(side, math.cos(ang) * radius), scale(up2, math.sin(ang) * radius * k))
            ring.append(add(p, off))
        rings.append(ring)
    loft(mb, rings, role)


# ---------- ray casting ----------------------------------------------------

def _dist2(a: Vec3, b: Vec3) -> float:
    return (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2


# A query skips a triangle only when the triangle's bounds, widened by this much, miss
# it: far more than the 1e-9 barycentric tolerance of `RayMesh.cast` and than any
# rounding, so a skipped triangle is one the full test would also have rejected.
SKIP_MARGIN = 1e-5
LEAF = 8          # triangles per bounding sphere in `RayMesh.near`, consecutive in list order
BEAM_CELLS = 8    # grid cells per axis over the box of a `RayMesh.near` subset


class RayMesh:
    """A triangle soup for casting rays against (Möller-Trumbore), in pure Python.

    Both queries skip triangles they cannot reach and visit the rest in list order, so
    every answer, tie-breaks included, is the one a test of every triangle gives.
    `near` tests LEAF triangles at a time against their bounding sphere; the subset it
    returns keeps a grid of its triangles over the box, so a ray cast along the subset's
    axis tests only the triangles in its cell."""

    def __init__(self, mesh: Mesh, keep: Callable[[str], bool] = lambda role: True) -> None:
        tris: list[tuple[Vec3, Vec3, Vec3]] = []
        for f, role in zip(mesh.faces, mesh.roles):
            if not keep(role):
                continue
            p = [mesh.verts[i] for i in f]
            if len(p) == 4 and _dist2(p[1], p[3]) < _dist2(p[0], p[2]) - 1e-12:
                p = p[1:] + p[:1]      # split along the shorter diagonal: mirror-symmetric
            for a, b in zip(p[1:-1], p[2:]):
                tris.append((p[0], a, b))
        self.tris = tris
        self._groups: list[tuple[float, float, float, float, int, int]] | None = None
        self._edges: list[tuple[Vec3, Vec3, Vec3, Vec3]] | None = None
        self._beam: _Beam | None = None

    def _bounding_spheres(self) -> list[tuple[float, float, float, float, int, int]]:
        """(centre, radius, first, end) of each run of LEAF triangles."""
        if self._groups is None:
            self._groups = []
            for k in range(0, len(self.tris), LEAF):
                xs, ys, zs = zip(*(p for tri in self.tris[k:k + LEAF] for p in tri))
                lo, hi = (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))
                r = 0.5 * math.sqrt(_dist2(lo, hi)) + SKIP_MARGIN
                self._groups.append(((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2,
                                     (lo[2] + hi[2]) / 2, r, k, k + LEAF))
        return self._groups

    def near(self, ua: Vec3, ub: Vec3, box2: tuple[float, float, float, float]) -> "RayMesh":
        """The triangles whose projection on axes (ua, ub) overlaps box2
        (a0, a1, b0, b1): rays cast along ua x ub inside that box need no others."""
        a0, a1, b0, b1 = box2
        la, lb = math.sqrt(dot(ua, ua)), math.sqrt(dot(ub, ub))
        ua0, ua1, ua2 = ua
        ub0, ub1, ub2 = ub
        kept, spans = [], []
        for cx, cy, cz, r, first, end in self._bounding_spheres():
            ca = cx * ua0 + cy * ua1 + cz * ua2
            cb = cx * ub0 + cy * ub1 + cz * ub2
            if ca + r * la < a0 or ca - r * la > a1 or cb + r * lb < b0 or cb - r * lb > b1:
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
        sub_mesh = RayMesh(Mesh((), (), ()))
        sub_mesh.tris = kept
        sub_mesh._beam = _Beam(ua, ub, box2, kept, spans)
        return sub_mesh

    def cast(self, origin: Vec3, direction: Vec3) -> tuple[Vec3, Vec3] | None:
        """Nearest hit (point, unit normal facing the ray) or None. Among hits at the
        same distance the first triangle in list order wins."""
        if self._edges is None:     # corner, both edges from it and unit normal, once
            self._edges = []
            for a, b, c in self.tris:
                e1, e2 = sub(b, a), sub(c, a)
                self._edges.append((a, e1, e2, norm(cross(e1, e2))))
        found = self._beam.candidates(origin, direction) if self._beam else None
        edges = self._edges if found is None else [self._edges[k] for k in found]
        best, hit = 1e30, None
        for a, e1, e2, n in edges:
            pv = cross(direction, e2)
            det = dot(e1, pv)
            if abs(det) < 1e-12:
                continue
            inv = 1.0 / det
            tv = sub(origin, a)
            u = dot(tv, pv) * inv
            if u < -1e-9 or u > 1 + 1e-9:
                continue
            qv = cross(tv, e1)
            v = dot(direction, qv) * inv
            if v < -1e-9 or u + v > 1 + 1e-9:
                continue
            t = dot(e2, qv) * inv
            if 1e-6 < t < best:
                best = t
                facing = n if dot(n, direction) < 0 else scale(n, -1)
                hit = (add(origin, scale(direction, t)), facing)
        return hit


class _Beam:
    """A grid over box2 on axes (ua, ub), each cell listing, in list order, the
    triangles whose projected bounds (widened by SKIP_MARGIN) overlap it."""

    def __init__(self, ua: Vec3, ub: Vec3, box2: tuple[float, float, float, float],
                 tris: Sequence[tuple[Vec3, Vec3, Vec3]],
                 spans: Sequence[tuple[float, float, float, float]]) -> None:
        self.ua, self.ub = ua, ub
        self.a0, self.a1, self.b0, self.b1 = box2
        self.ca = max(self.a1 - self.a0, 1e-9) / BEAM_CELLS
        self.cb = max(self.b1 - self.b0, 1e-9) / BEAM_CELLS
        pts = [p for tri in tris for p in tri] or [(0.0, 0.0, 0.0)]
        self.lo = tuple(min(p[i] for p in pts) for i in range(3))
        self.hi = tuple(max(p[i] for p in pts) for i in range(3))
        self.cells: list[list[int]] = [[] for _ in range(BEAM_CELLS * BEAM_CELLS)]
        for k, (amin, amax, bmin, bmax) in enumerate(spans):
            ia0, ia1 = self._cell(amin - SKIP_MARGIN, self.a0, self.ca), self._cell(amax + SKIP_MARGIN, self.a0, self.ca)
            ib0, ib1 = self._cell(bmin - SKIP_MARGIN, self.b0, self.cb), self._cell(bmax + SKIP_MARGIN, self.b0, self.cb)
            for ia in range(ia0, ia1 + 1):
                for ib in range(ib0, ib1 + 1):
                    self.cells[ia * BEAM_CELLS + ib].append(k)

    @staticmethod
    def _cell(x: float, x0: float, size: float) -> int:
        return min(max(int(math.floor((x - x0) / size)), 0), BEAM_CELLS - 1)

    def candidates(self, origin: Vec3, direction: Vec3) -> list[int] | None:
        """The triangles a ray may hit, in list order; None means all of them (a ray
        not along the beam, or one leaving the grid)."""
        # how far the ray's projection can drift while it is within reach of a triangle
        reach = math.sqrt(sum(max(abs(origin[i] - self.lo[i]), abs(origin[i] - self.hi[i])) ** 2
                              for i in range(3)))
        length = math.sqrt(dot(direction, direction))
        if length < 1e-12:
            return None
        ma = SKIP_MARGIN + reach * abs(dot(direction, self.ua)) / length
        mb = SKIP_MARGIN + reach * abs(dot(direction, self.ub)) / length
        oa, ob = dot(origin, self.ua), dot(origin, self.ub)
        if oa - ma < self.a0 or oa + ma > self.a1 or ob - mb < self.b0 or ob + mb > self.b1:
            return None
        ia0, ia1 = self._cell(oa - ma, self.a0, self.ca), self._cell(oa + ma, self.a0, self.ca)
        ib0, ib1 = self._cell(ob - mb, self.b0, self.cb), self._cell(ob + mb, self.b0, self.cb)
        if ia0 == ia1 and ib0 == ib1:
            return self.cells[ia0 * BEAM_CELLS + ib0]
        return sorted({k for ia in range(ia0, ia1 + 1) for ib in range(ib0, ib1 + 1)
                       for k in self.cells[ia * BEAM_CELLS + ib]})
