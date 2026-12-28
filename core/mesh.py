"""The mesh every family describes its geometry with, and the few operations that make one.
Pure Python: `core/objects.py` turns a `Mesh` into a Blender object.

An operation (`box`, `extrude`, `loft`, `sweep`, `revolve`) gives a closed mesh whose faces
point outward, whichever way its outline or its path was drawn, or raises ValueError, as it does
for an outline that crosses itself. It cannot see everything: a path that turns tighter than its
section is wide, or rings that run opposite ways, still cross themselves. A shape left open on
purpose, where the opening is out of sight, is put together in a `MeshBuilder`, whose faces wind
as they are given.

How round a thing is, and how small a thing is still made, comes from a `Detail`: a part asks for the
segments it wants at full detail and gets what the level allows. Only code that makes geometry takes
one; `core/levels.py` says what each level of detail gives.
"""
import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace

Vec3 = tuple[float, float, float]
Vec2 = tuple[float, float]

LEAST_FACE = 1e-14      # an operation refuses to make a smaller face, m2
LEAST_VOLUME = 1e-14    # nor a solid that holds less, m3


@dataclass(frozen=True)
class Mesh:
    """Faces wind counter-clockwise seen from outside, each with a material role."""

    verts: tuple[Vec3, ...]
    faces: tuple[tuple[int, ...], ...]
    roles: tuple[str, ...]
    uvs: tuple[tuple[Vec2, ...], ...] = ()      # each face's corners, in metres; () for none
    sharp: tuple[tuple[int, int], ...] = ()     # edges to shade hard, whatever their angle
    soft: tuple[tuple[int, int], ...] = ()      # edges of a round to shade soft, for a family that shades hard by the angle


@dataclass(frozen=True)
class Detail:
    """How finely geometry is cut: `share` of the segments a part asks for, and without what makes a
    difference of `slack` metres or less (a bevel, a bead, a point of a curve). Full detail leaves nothing out."""

    share: float = 1.0
    slack: float = 0.0

    def __post_init__(self) -> None:
        if not 0.0 < self.share <= 1.0:
            raise ValueError(f"Detail: share must be in (0, 1], got {self.share}")
        if not self.slack >= 0.0:
            raise ValueError(f"Detail: slack must be 0 or more, got {self.slack}")

    def turn(self, segments: int, multiple: int = 1) -> int:
        """Segments round a full turn, in a whole number of groups of `multiple`."""
        return multiple * max(math.ceil(3 / multiple), round(segments * self.share / multiple))

    def steps(self, count: int) -> int:
        """Steps along an open arc."""
        return max(1, round(count * self.share))

    def at_most(self, slack: float) -> "Detail":
        """The same with no more than this slack: a wall that keeps two faces apart gives a share of its
        thickness, so that neither passes the other."""
        return self if self.slack <= slack else replace(self, slack=slack)

    def kept(self, rings: Sequence[Sequence[Vec3]], fixed: Iterable[int] = ()) -> list[int]:
        """Which of the rings that a surface runs through this level keeps, by their places: the first, the
        last, those `fixed`, and enough of the rest that no point of one left out lies more than `slack` off
        the straight line between its neighbours in the rings kept. Rings have as many points each."""
        if not self.slack:
            return list(range(len(rings)))
        ends = sorted({0, len(rings) - 1, *fixed})
        out, spans = set(ends), list(zip(ends, ends[1:]))
        while spans:
            i, j = spans.pop()
            far, k = max(((_off(rings[k], rings[i], rings[j]), -k) for k in range(i + 1, j)), default=(0.0, 0))
            if far > self.slack:
                out.add(-k)
                spans += [(i, -k), (-k, j)]
        return sorted(out)


def _off(ring: Sequence[Vec3], one: Sequence[Vec3], two: Sequence[Vec3]) -> float:
    """How far the farthest point of `ring` lies from the straight run between its places in two others, m."""
    most = 0.0
    for (px, py, pz), (ax, ay, az), (bx, by, bz) in zip(ring, one, two):
        x, y, z, dx, dy, dz = px - ax, py - ay, pz - az, bx - ax, by - ay, bz - az
        whole = dx * dx + dy * dy + dz * dz
        f = min(1.0, max(0.0, (x * dx + y * dy + z * dz) / whole)) if whole else 0.0
        x, y, z = x - f * dx, y - f * dy, z - f * dz
        most = max(most, x * x + y * y + z * z)
    return math.sqrt(most)


FULL = Detail()


class MeshBuilder:
    """Collects vertices and faces; `mesh()` freezes them."""

    def __init__(self) -> None:
        self.verts: list[Vec3] = []
        self.faces: list[tuple[int, ...]] = []
        self.roles: list[str] = []

    def vert(self, p: Sequence[float]) -> int:
        self.verts.append((float(p[0]), float(p[1]), float(p[2])))
        return len(self.verts) - 1

    def ring(self, points: Sequence[Sequence[float]]) -> list[int]:
        return [self.vert(p) for p in points]

    def face(self, idx: Sequence[int], role: str) -> None:
        self.faces.append(tuple(idx))
        self.roles.append(role)

    def add(self, mesh: Mesh) -> None:
        """Another mesh beside what is here, without its UVs and its sharp and soft edges."""
        base = len(self.verts)
        self.verts.extend(mesh.verts)
        self.faces.extend(tuple(i + base for i in f) for f in mesh.faces)
        self.roles.extend(mesh.roles)

    def band(self, one: Sequence[int], two: Sequence[int], role: str) -> None:
        """Quads from ring to ring, outward where the rings run counter-clockwise seen from
        `two`'s side. A pole is a ring of one vertex repeated."""
        for s in range(len(one)):
            t = (s + 1) % len(one)
            quad = (one[s], one[t], two[t], two[s])
            self.face([v for i, v in enumerate(quad) if v != quad[i - 1]], role)

    def fan(self, ring: Sequence[int], role: str, point: Vec3 | None = None) -> None:
        """Triangles that close a ring at `point`, or at its middle, facing who sees it
        counter-clockwise."""
        middle = self.vert(point or scale(tuple(map(sum, zip(*(self.verts[i] for i in ring)))),
                                          1.0 / len(ring)))
        for s, v in enumerate(ring):
            self.face((v, ring[(s + 1) % len(ring)], middle), role)

    def spin(self, outline: Sequence[Vec2], segments: int, roles: str | Sequence[str],
             start: float = math.pi / 2) -> None:
        """An outline of (radius, z) points turned about Z from the angle `start`, open where it
        is; `roles` is one or one per step of it. Outward where the outline runs up its outside."""
        roles = _each(roles, len(outline) - 1)
        turns = [start + 2 * math.pi * s / segments for s in range(segments)]
        rings = [[self.vert((0.0, 0.0, z))] * segments if r <= 1e-9 else
                 self.ring([(r * math.cos(a), r * math.sin(a), z) for a in turns])
                 for r, z in outline]
        for one, two, role in zip(rings, rings[1:], roles):
            self.band(one, two, role)

    def mesh(self) -> Mesh:
        return Mesh(tuple(self.verts), tuple(self.faces), tuple(self.roles))


def _each(roles: str | Sequence[str], count: int) -> Sequence[str]:
    if isinstance(roles, str):
        return [roles] * count
    if len(roles) != count:
        raise ValueError(f"mesh: {len(roles)} roles for {count} places")
    return roles


# ---------- vectors ----------------------------------------------------------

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


# ---------- measures ---------------------------------------------------------

def face_normal(mesh: Mesh, f: Sequence[int]) -> Vec3:
    """Newell normal (not normalised: its length is twice the polygon area)."""
    nx = ny = nz = 0.0
    for a, b in zip(f, (*f[1:], f[0])):
        p, q = mesh.verts[a], mesh.verts[b]
        nx += (p[1] - q[1]) * (p[2] + q[2])
        ny += (p[2] - q[2]) * (p[0] + q[0])
        nz += (p[0] - q[0]) * (p[1] + q[1])
    return (nx, ny, nz)


def cut(mesh: Mesh, f: Sequence[int]) -> list[tuple[int, int, int]]:
    """The places in a face of the corners of the triangles it is drawn as: a fan, or for one with a hollow its ears one after another."""
    left, out = list(range(len(f))), []
    if len(f) < 5:
        return [(0, k, k + 1) for k in left[1:-1]]
    normal = face_normal(mesh, f)
    up = max(range(3), key=lambda axis: abs(normal[axis]))
    way, (one, two) = math.copysign(1.0, normal[up]), ((up + 1) % 3, (up + 2) % 3)
    at = [(way * mesh.verts[i][one], mesh.verts[i][two]) for i in f]        # as seen against its normal

    def side(a: int, b: int, c: int) -> float:
        return (at[b][0] - at[a][0]) * (at[c][1] - at[a][1]) - (at[b][1] - at[a][1]) * (at[c][0] - at[a][0])
    turns = [side(a, b, c) for a, b, c in zip(left, left[1:] + left[:1], left[2:] + left[:2])]
    if min(turns) >= 0:
        return [(0, k, k + 1) for k in left[1:-1]]
    hollow = {(k + 1) % len(f) for k, turn in enumerate(turns) if turn < 0}         # what can lie in an ear is one of these
    k = missed = 0
    while len(left) > 3:
        a, b, c = left[k - 1], left[k], left[(k + 1) % len(left)]
        if missed < len(left) and (side(a, b, c) <= 0 or any(p not in (a, b, c) and side(a, b, p) >= 0 and side(b, c, p) >= 0 and side(c, a, p) >= 0 for p in hollow)):
            k, missed = (k + 1) % len(left), missed + 1         # a face that crosses itself has no ear in the end, and any will do
            continue
        out.append((a, b, c))
        del left[k]
        hollow.discard(b)
        k, missed = k % len(left), 0
    return [*out, tuple(left)]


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
    xs, ys, zs = zip(*(p for m in meshes for p in m.verts))
    return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))


def triangles(mesh: Mesh) -> int:
    return sum(len(f) - 2 for f in mesh.faces)


# ---------- transforms -------------------------------------------------------

def flipped(mesh: Mesh) -> Mesh:
    return replace(mesh, faces=tuple(f[::-1] for f in mesh.faces),
                   uvs=tuple(c[::-1] for c in mesh.uvs))


def outward(mesh: Mesh) -> Mesh:
    """Flip a closed mesh whose faces point inward."""
    return mesh if signed_volume(mesh) >= 0 else flipped(mesh)


def moved(mesh: Mesh, offset: Vec3) -> Mesh:
    return replace(mesh, verts=tuple(add(p, offset) for p in mesh.verts))


def turned(mesh: Mesh, axis: str) -> Mesh:
    """Turn a mesh made along +Z to lie along +X or +Y; what faced -Y then faces down."""
    if axis == "x":
        return replace(mesh, verts=tuple((z, x, y) for x, y, z in mesh.verts))
    if axis == "y":
        return replace(mesh, verts=tuple((-x, z, y) for x, y, z in mesh.verts))
    raise ValueError(f"turned: the axis is x or y, not {axis!r}")


def mirror_x(mesh: Mesh) -> Mesh:
    """Mirror across the YZ plane, keeping the faces outward."""
    return flipped(replace(mesh, verts=tuple((-x, y, z) for x, y, z in mesh.verts)))


def with_mirror(mesh: Mesh) -> Mesh:
    """The mesh plus its mirror image across the YZ plane, UVs, sharp and soft edges with it."""
    twin, n = mirror_x(mesh), len(mesh.verts)
    return Mesh(mesh.verts + twin.verts, mesh.faces + tuple(tuple(i + n for i in f) for f in twin.faces),
                mesh.roles + twin.roles, mesh.uvs + twin.uvs,
                mesh.sharp + tuple((a + n, b + n) for a, b in twin.sharp),
                mesh.soft + tuple((a + n, b + n) for a, b in twin.soft))


# ---------- operations -------------------------------------------------------

BOX_FACES: dict[str, tuple[int, int, int, int]] = {     # corners, outward, by the side they face
    "-z": (0, 3, 2, 1), "+z": (4, 5, 6, 7), "-y": (0, 1, 5, 4),
    "+x": (1, 2, 6, 5), "+y": (2, 3, 7, 6), "-x": (3, 0, 4, 7),
}


def box_corners(lo: Vec3, hi: Vec3) -> tuple[Vec3, ...]:
    """The corners of an axis-aligned box, as BOX_FACES counts them."""
    (x0, y0, z0), (x1, y1, z1) = lo, hi
    return ((x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
            (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1))


def box(lo: Vec3, hi: Vec3, roles: str | Mapping[str, str]) -> Mesh:
    """The axis-aligned box between two opposite corners, in one role or one per side."""
    if isinstance(roles, str):
        roles = dict.fromkeys(BOX_FACES, roles)
    return _solid(Mesh(box_corners(lo, hi), tuple(BOX_FACES.values()),
                       tuple(roles[side] for side in BOX_FACES)))


def extrude(outline: Sequence[Vec3], along: Vec3, role: str) -> Mesh:
    """A flat outline pushed `along`."""
    _check_ring(outline, "extrude")
    return _solid(_loft((outline, [add(p, along) for p in outline]), role, closed=False))


def loft(rings: Sequence[Sequence[Vec3]], roles: str | Sequence[str], closed: bool = False,
         fan: bool = False) -> Mesh:
    """A solid through rings of as many points each, its flat ends capped, or `closed` from the
    last ring to the first. `roles` is one, or one per side of the ring; a cap wears the first.
    A cap is one face, or a `fan` round its middle where the sides turn softly into it: smooth
    shading leans to the widest face, and one wide cap would pull theirs along."""
    for ring in rings:
        _check_ring(ring, "loft")
    return _solid(_loft(rings, roles, closed, fan))


def _loft(rings: Sequence[Sequence[Vec3]], roles: str | Sequence[str], closed: bool,
          fan: bool = False) -> Mesh:
    n = len(rings[0]) if rings else 0
    if n < 3 or len(rings) < (3 if closed else 2) or any(len(ring) != n for ring in rings):
        raise ValueError(f"loft: rings of {[len(ring) for ring in rings]} points: needs two (three "
                         "when closed) or more, of the same three points or more")
    roles = _each(roles, n)
    mb = MeshBuilder()
    ids = [mb.ring(ring) for ring in rings]
    for one, two in zip(ids, [*ids[1:], ids[0]] if closed else ids[1:]):
        for k in range(n):
            j = (k + 1) % n
            mb.face((one[k], two[k], two[j], one[j]), roles[k])
    for cap in () if closed else (ids[0], ids[-1][::-1]):
        if fan:
            mb.fan(cap, roles[0])
        else:
            mb.face(cap, roles[0])
    return mb.mesh()


def ellipse(a: float, b: float, sides: int, detail: Detail = FULL, squareness: float = 2.0
            ) -> list[Vec2]:
    """An outline of half-sizes (a, b), counter-clockwise; `squareness` above 2 fills it out
    towards a rounded rectangle."""
    sides, e = detail.turn(sides), 2.0 / squareness
    turns = [2 * math.pi * k / sides for k in range(sides)]
    return [(a * math.copysign(abs(math.cos(t)) ** e, math.cos(t)),
             b * math.copysign(abs(math.sin(t)) ** e, math.sin(t))) for t in turns]


def sweep(path: Sequence[Vec3], section: Sequence[Vec2], ups: Sequence[Vec3],
          roles: str | Sequence[str], closed: bool = False, grow: Sequence[float] | None = None,
          mitre: bool = False) -> Mesh:
    """`section`, an outline of (side, up) points, carried along `path`. `ups` has one direction
    per point of the path: up is the part of it square to the path. `grow` scales the section at
    each point; `mitre` widens it in a bend, so that the solid keeps its thickness. `roles` and
    `closed` are `loft`'s. UVs: U round the section, V along the path."""
    n = len(path)
    if not len(ups) == len(grow or path) == n:
        raise ValueError(f"sweep: {n} points, {len(ups)} ups and {len(grow or path)} sizes")
    _check_outline(section, "sweep")
    rings, walk = [], [0.0]
    for i, p in enumerate(path):
        before = path[i - 1 if closed or i else 0]
        after = path[(i + 1) % n if closed or i < n - 1 else i]
        along, bend = sub(after, before), mitre and before != p != after
        if bend:        # square to the middle of the turn, however long the two sides of it are
            t0, t1 = norm(sub(p, before)), norm(sub(after, p))
            along = add(t0, t1)
        t = _direction(along, "sweep: the path stops or turns back on itself")
        up = _direction(sub(ups[i], scale(t, dot(ups[i], t))), "sweep: an up runs along the path")
        side = cross(up, t)
        size = grow[i] if grow else 1.0
        ring = [add(scale(side, u * size), scale(up, v * size)) for u, v in section]
        if bend:
            turn = sub(t1, t0)
            turn = sub(turn, scale(t, dot(turn, t)))
            if dot(turn, turn) > 1e-12:
                turn, more = norm(turn), 1.0 / max(0.5, math.sqrt((1 + dot(t0, t1)) / 2)) - 1.0
                ring = [add(q, scale(turn, dot(q, turn) * more)) for q in ring]
        rings.append([add(p, q) for q in ring])
        walk.append(walk[-1] + math.dist(p, path[(i + 1) % n]))
    around = [0.0]
    for p, q in zip(section, (*section[1:], section[0])):
        around.append(around[-1] + math.dist(p, q))
    uvs = [((u0, v0), (u0, v1), (u1, v1), (u1, v0))
           for v0, v1 in zip(walk, walk[1:] if closed else walk[1:-1])
           for u0, u1 in zip(around, around[1:])]
    caps = [] if closed else [tuple(section), tuple(section[::-1])]
    return _solid(replace(_loft(rings, roles, closed), uvs=(*uvs, *caps)))


def revolve(outline: Sequence[Vec2], segments: int, roles: str | Sequence[str],
            detail: Detail = FULL, start: float = math.pi / 2, sharp: Sequence[int] = ()) -> Mesh:
    """An outline of (radius, z) points turned about Z, from one point of the axis to another.
    `segments` go round it at full detail, the seam at the angle `start` (the back). `roles` is
    one or one per step of the outline; the points `sharp` names shade hard. UVs: U round at the
    walls' mean radius, V along the outline; the two ends are seen from above."""
    last = len(outline) - 1
    if last < 2 or any((r > 1e-9) == (k in (0, last)) or r < 0 for k, (r, _) in enumerate(outline)):
        raise ValueError("revolve: the outline must start and end on the axis and leave it in "
                         f"between, got {list(outline)}")
    if segments < 3:
        raise ValueError(f"revolve: segments must be at least 3, got {segments}")
    _check_outline(outline, "revolve")
    n = detail.turn(segments)
    mb = MeshBuilder()
    mb.spin(outline, n, roles, start)
    mesh = mb.mesh()
    lengths = [math.dist(p, q) for p, q in zip(outline, outline[1:])]
    walls = list(zip(lengths, outline, outline[1:]))[1:-1]
    around = 2 * math.pi * (sum(d * (p[0] + q[0]) / 2 for d, p, q in walls)
                            / (sum(lengths[1:-1]) or 1.0))
    uvs, v0 = [], 0.0
    for k, length in enumerate(lengths):
        v1 = v0 + length
        for s, f in enumerate(mesh.faces[k * n:(k + 1) * n]):
            u0, u1 = around * s / n, around * (s + 1) / n
            uvs.append(((u0, v0), (u1, v0), (u1, v1), (u0, v1)) if len(f) == 4
                       else tuple(mesh.verts[i][:2] for i in f))
        v0 = v1
    hard = tuple((1 + (k - 1) * n + s, 1 + (k - 1) * n + (s + 1) % n)
                 for k in sharp if 0 < k < last for s in range(n))
    return _solid(replace(mesh, uvs=tuple(uvs), sharp=hard))


def _direction(v: Vec3, why: str) -> Vec3:
    if dot(v, v) < 1e-18:
        raise ValueError(why)
    return norm(v)


def _check_outline(points: Sequence[Vec2], who: str) -> None:
    """Raise where two neighbours coincide or two sides of the closed outline cross."""
    n = len(points)
    sides = [(p, points[(k + 1) % n]) for k, p in enumerate(points)]
    if any(math.dist(p, q) < 1e-9 for p, q in sides):
        raise ValueError(f"{who}: two points in a row coincide in {list(points)}")
    _check_crossing(sides, who)


def _check_ring(ring: Sequence[Vec3], who: str) -> None:
    """Raise where two sides of a closed outline in space cross, seen square to the plane that a
    point, the one furthest from it and the one furthest from the line of both lie in."""
    if len(ring) < 4:
        return
    first = ring[0]
    reach = max((sub(p, first) for p in ring), key=lambda v: dot(v, v))
    normal = max((cross(reach, sub(p, first)) for p in ring), key=lambda v: dot(v, v))
    k = max(range(3), key=lambda i: abs(normal[i]))
    flat = [(p[(k + 1) % 3], p[(k + 2) % 3]) for p in ring]
    _check_crossing(list(zip(flat, (*flat[1:], flat[0]))), who)


def _check_crossing(sides: Sequence[tuple[Vec2, Vec2]], who: str) -> None:
    """Raise where two of a closed outline's sides cross."""
    def left(p: Vec2, side: tuple[Vec2, Vec2]) -> float:
        (ax, ay), (bx, by) = side
        return (bx - ax) * (p[1] - ay) - (by - ay) * (p[0] - ax)
    for i, one in enumerate(sides):
        for two in sides[i + 2:]:
            if (left(one[0], two) * left(one[1], two) < -1e-18
                    and left(two[0], one) * left(two[1], one) < -1e-18):
                raise ValueError(f"{who}: the outline crosses itself between {one} and {two}")


def _solid(mesh: Mesh) -> Mesh:
    """The mesh an operation gives, its faces outward; one with no body to it is refused."""
    volume = 0.0
    for f in mesh.faces:
        n = face_normal(mesh, f)
        if not dot(n, n) > 4 * LEAST_FACE ** 2:
            raise ValueError(f"mesh: a face without area at {mesh.verts[f[0]]}")
        volume += dot(mesh.verts[f[0]], n) / 6.0        # the pyramid from the origin to the face
    if not abs(volume) > LEAST_VOLUME:
        raise ValueError(f"mesh: a solid without volume at {mesh.verts[0]}")
    return mesh if volume > 0 else flipped(mesh)
