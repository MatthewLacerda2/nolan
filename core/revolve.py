"""A profile spun around the Z axis into one closed, thick-walled solid.

Pure Python up to `build_revolve`, the only function that touches Blender (it imports
`bpy` when called), so a family's plan can describe and measure a vessel without it.

The profile is drawn in the (r, z) half-plane: r the distance from the axis, z the
height. The **outer** wall runs from the axis at the bottom (the centre of the
underside) out and up to the rim; the **inner** wall runs from the rim back down to
the axis (the centre of the inner floor). Together they are one open polyline whose
two ends sit on the axis: spun around Z it closes into a solid with no holes. The
inner wall is either an offset of the outer one by a wall thickness (`wall`), or a
profile of its own (`inner`) when the inside differs from the outside: a thick foot,
a goblet's solid stem.

Each point is a sharp corner (`round=0`), shaded hard by split normals; a rounded
one, a circular fillet of that radius resolved here into points so the triangle
count is known from the plan; or a smooth point (`smooth=True`), for a curve the
family samples itself. Segments around the axis are an argument.

    tumbler = Profile(outer=(Point(0, 0), Point(0.04, 0, round=0.004),
                             Point(0.0415, 0.089, round=0.001)), wall=0.0025)
    solid = revolve(tumbler)            # plain data: verts, faces, UVs, sharp edges
    obj = build_revolve(solid, "Cup")   # inside Blender: the mesh object
"""
import math
from collections.abc import Sequence
from dataclasses import dataclass, field

DEFAULT_SEGMENTS: int = 48      # around the axis; a 9 cm cup's rim shows no facets at 1280x720
ARC_STEP: float = math.radians(22.5)   # by default a fillet turns at most this much per point
MIN_SEGMENTS: int = 3
EPS: float = 1e-9
MIN_WALL: float = 0.0005    # the thinnest a wall (or any gap between two surfaces) may be, m

RZ = tuple[float, float]


@dataclass(frozen=True)
class Point:
    """One corner of a profile, in metres: `r` from the axis, `z` up. `round` is the
    radius of the fillet that replaces the corner; with `round=0` the corner is sharp
    unless `smooth`, which shades it smooth as it is (a point of a finely sampled curve)."""
    r: float
    z: float
    round: float = 0.0
    smooth: bool = False


@dataclass(frozen=True)
class OutlinePoint:
    """A point of the resolved profile: fillets turned into points. `sharp` marks a
    corner whose ring of edges shades hard."""
    r: float
    z: float
    sharp: bool


@dataclass(frozen=True)
class Profile:
    """A vessel's cross-section. `outer` runs from the axis at the bottom to the rim;
    give exactly one of `wall` (a thickness, offset inward from `outer`, the floor
    included) or `inner` (from the rim down to the axis at the inner floor).

    In `wall` mode the last outer point's `round` rounds both rim corners (`wall / 2`
    gives a half-round rim), and the rim face is square to the last wall segment: on a
    wall that flares outward the inner rim corner sits above `outer[-1].z`, so read
    the solid's height from `outline`, not from `outer`.

    Either the profile raises ValueError or its solid has no zero-area face and no
    wall thinner than MIN_WALL. It raises when: both axis ends do not start a flat
    segment (the underside and the inner floor are flat discs), a point goes below
    z = 0 or onto or across the axis, two points coincide, a rounded corner folds back
    on itself, the outline crosses or touches itself, or two of its surfaces come
    closer than MIN_WALL. MIN_WALL bounds the gap between surfaces of the faceted
    outline that are not neighbours: a sharp corner's tip (a knife-edge rim) may be
    thinner, so a family refuses a rim thinner than its material holds. A fillet turns
    at most `arc_step` radians per point (fewer points for a distant prop)."""
    outer: tuple[Point, ...]
    wall: float | None = None
    inner: tuple[Point, ...] | None = None
    arc_step: float = ARC_STEP
    _outline: tuple[OutlinePoint, ...] = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "outer", tuple(self.outer))
        if self.inner is not None:
            object.__setattr__(self, "inner", tuple(self.inner))
        if (self.wall is None) == (self.inner is None):
            raise ValueError("Profile: give exactly one of wall= (a thickness) or inner= (a profile)")
        if not 0 < self.arc_step <= math.pi / 2:
            raise ValueError(f"Profile: arc_step must be in (0, pi/2] radians, got {self.arc_step}")
        if self.wall is not None and not self.wall > 0:
            raise ValueError(f"Profile: wall must be positive, got {self.wall}")
        object.__setattr__(self, "_outline", _resolve(self))

    @property
    def outline(self) -> tuple[OutlinePoint, ...]:
        """The resolved profile, from the underside's centre to the inner floor's."""
        return self._outline


@dataclass(frozen=True)
class Solid:
    """A revolved mesh as plain data. Faces wind counter-clockwise seen from outside;
    `uvs[i]` holds face i's corner UVs in metres; `sharp_edges` are vertex pairs."""
    verts: tuple[tuple[float, float, float], ...]
    faces: tuple[tuple[int, ...], ...]
    uvs: tuple[tuple[RZ, ...], ...]
    sharp_edges: tuple[tuple[int, int], ...]
    segments: int

    @property
    def triangles(self) -> int:
        return sum(len(f) - 2 for f in self.faces)


def curve(through: Sequence[RZ], per_span: int = 4) -> tuple[Point, ...]:
    """Smooth points on a Catmull-Rom spline through the (r, z) points `through`,
    `per_span` points per span, ends included: a belly or a neck drawn from a few
    measured points. Splice them into a profile's walls; where the curve meets a
    straight segment, make that end a rounded corner (`dataclasses.replace(p, round=..)`)
    so the join has no kink."""
    if len(through) < 2 or per_span < 1:
        raise ValueError("curve: needs at least 2 points and per_span >= 1")
    pts = [through[0], *through, through[-1]]
    out = []
    for i in range(1, len(pts) - 2):
        p0, p1, p2, p3 = pts[i - 1], pts[i], pts[i + 1], pts[i + 2]
        for k in range(per_span + (1 if i == len(pts) - 3 else 0)):
            t = k / per_span
            r, z = (0.5 * (2 * p1[c] + (p2[c] - p0[c]) * t
                           + (2 * p0[c] - 5 * p1[c] + 4 * p2[c] - p3[c]) * t * t
                           + (3 * p1[c] - p0[c] - 3 * p2[c] + p3[c]) * t * t * t) for c in (0, 1))
            out.append(Point(r, z, smooth=True))
    return tuple(out)


# ---------- profile resolution ----------------------------------------------

def _sub(a: RZ, b: RZ) -> RZ:
    return (a[0] - b[0], a[1] - b[1])


def _cross(a: RZ, b: RZ) -> float:
    return a[0] * b[1] - a[1] * b[0]


def _unit(a: RZ) -> RZ:
    n = math.hypot(a[0], a[1])
    if n < EPS:
        raise ValueError("Profile: two consecutive points coincide")
    return (a[0] / n, a[1] / n)


def _inward(a: RZ, b: RZ) -> RZ:
    """The unit normal left of a->b: into the solid, as the outline runs anticlockwise."""
    d = _unit(_sub(b, a))
    return (-d[1], d[0])


def _offset_inner(outer: Sequence[Point], t: float) -> tuple[Point, ...]:
    """The inner wall at distance `t` inside `outer`, from the rim down to the axis.
    A convex corner's radius shrinks by t, a concave one's grows: the fillets are
    concentric unless a segment too short for its fillet clamps one of the pair."""
    pts = [(p.r, p.z) for p in outer]
    normals = [_inward(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
    inner: list[Point] = []
    for i, p in enumerate(outer):
        if i == 0 or i == len(pts) - 1:
            n = normals[0] if i == 0 else normals[-1]
            q = (p.r + t * n[0], p.z + t * n[1])
            rnd = p.round if i == len(pts) - 1 else 0.0   # the inner rim corner
        else:
            n0, n1 = normals[i - 1], normals[i]
            denom = 1.0 + n0[0] * n1[0] + n0[1] * n1[1]   # miter: n0 + n1 scaled
            if denom < 1e-6:
                raise ValueError(f"Profile: outer point {i} folds back on itself")
            q = (p.r + t * (n0[0] + n1[0]) / denom, p.z + t * (n0[1] + n1[1]) / denom)
            convex = _cross(_sub(pts[i], pts[i - 1]), _sub(pts[i + 1], pts[i])) > 0
            rnd = 0.0 if p.round == 0 else max(0.0, p.round - t if convex else p.round + t)
        inner.append(Point(q[0] if i else 0.0, q[1], rnd, p.smooth))
    return tuple(reversed(inner))


def _fillet(a: RZ, b: RZ, c: RZ, radius: float, room_in: float, room_out: float,
            step: float) -> list[RZ]:
    """Points of the arc of `radius` that replaces corner b between a->b and b->c,
    shrunk so it takes at most `room_in` of the segment in and `room_out` of the one out."""
    u, v = _unit(_sub(a, b)), _unit(_sub(c, b))
    cos_full = max(-1.0, min(1.0, u[0] * v[0] + u[1] * v[1]))
    half = math.acos(cos_full) / 2              # half the angle between the segments
    if half < 1e-6:
        raise ValueError(f"Profile: the rounded corner at r={b[0]:.4f}, z={b[1]:.4f} folds "
                         "straight back on itself")
    turn = math.pi - 2 * half
    if turn < 1e-6:
        return [b]                               # straight through: nothing to round
    tangent = radius / math.tan(half)
    limit = min(room_in, room_out)
    if tangent > limit:
        tangent, radius = limit, limit * math.tan(half)
    p0 = (b[0] + u[0] * tangent, b[1] + u[1] * tangent)
    p1 = (b[0] + v[0] * tangent, b[1] + v[1] * tangent)
    bis = _unit((u[0] + v[0], u[1] + v[1]))
    dist = radius / math.sin(half)
    centre = (b[0] + bis[0] * dist, b[1] + bis[1] * dist)
    a0 = math.atan2(p0[1] - centre[1], p0[0] - centre[0])
    a1 = math.atan2(p1[1] - centre[1], p1[0] - centre[0])
    sweep = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi   # the short way round
    steps = max(1, math.ceil(turn / step - 1e-9))
    return [(centre[0] + radius * math.cos(a0 + sweep * k / steps),
             centre[1] + radius * math.sin(a0 + sweep * k / steps)) for k in range(steps + 1)]


def _check_control(points: Sequence[Point], outer_len: int, both_ends: bool = True) -> None:
    """Every point finite and at or above z = 0, the first (and with `both_ends` the
    last) on the axis starting a flat segment, every other point off the axis."""
    n = len(points)
    for i, p in enumerate(points):
        if not all(math.isfinite(x) for x in (p.r, p.z, p.round)):
            raise ValueError(f"Profile: point {i} is not finite: {p}")
        if p.round < 0:
            raise ValueError(f"Profile: point {i} has a negative round: {p}")
        if p.z < 0:
            raise ValueError(f"Profile: point {i} is below z = 0: {p}")
        on_axis = abs(p.r) < EPS
        if i == 0 or (both_ends and i == n - 1):
            if not on_axis:
                wall = "outer" if i == 0 else "inner"
                raise ValueError(f"Profile: the {wall} wall must end on the axis (r = 0), got {p}")
        elif p.r <= EPS:
            side = "outer" if i < outer_len else "inner (is the wall thicker than the radius?)"
            raise ValueError(f"Profile: {side} point at {p} touches or crosses the axis")
    for i, j in ((0, 1), (n - 1, n - 2))[:2 if both_ends else 1]:
        if abs(points[i].z - points[j].z) > EPS:
            raise ValueError("Profile: the underside and the inner floor must be flat: the "
                             f"point next to the axis at z = {points[i].z} sits at z = {points[j].z}")
    if both_ends and points[-1].z <= points[0].z:
        raise ValueError(f"Profile: the inner floor (z = {points[-1].z}) must sit above "
                         f"the underside (z = {points[0].z})")


def _segments_cross(p1: RZ, p2: RZ, q1: RZ, q2: RZ) -> bool:
    d1, d2 = _cross(_sub(q2, q1), _sub(p1, q1)), _cross(_sub(q2, q1), _sub(p2, q1))
    d3, d4 = _cross(_sub(p2, p1), _sub(q1, p1)), _cross(_sub(p2, p1), _sub(q2, p1))
    return d1 * d2 < -EPS * EPS and d3 * d4 < -EPS * EPS


def _point_segment(p: RZ, a: RZ, b: RZ) -> float:
    ab = _sub(b, a)
    t = max(0.0, min(1.0, ((p[0] - a[0]) * ab[0] + (p[1] - a[1]) * ab[1])
                     / (ab[0] * ab[0] + ab[1] * ab[1])))
    return math.dist(p, (a[0] + ab[0] * t, a[1] + ab[1] * t))


def _check_simple(pts: Sequence[RZ]) -> None:
    """The closed outline (the axis closes it) must not cross itself and must run
    anticlockwise (outer wall outside, inner wall inside), and no two parts of the
    open outline may come closer than MIN_WALL where the outline between them is much
    longer than the gap: two walls touching, as opposed to the two sides of one fillet."""
    loop = list(pts)
    n = len(loop)
    segs = [(loop[i], loop[(i + 1) % n]) for i in range(n)]
    # each segment's box: two segments whose boxes are more than MIN_WALL apart can
    # neither cross nor come too close, so only pairs of near boxes are checked, found
    # by a sweep along r (an outline of n points then costs about n, not n squared)
    box = [(min(a[0], b[0]), max(a[0], b[0]), min(a[1], b[1]), max(a[1], b[1]))
           for a, b in segs]
    order = sorted(range(n), key=lambda k: box[k][0])
    near = []
    for at, i in enumerate(order):
        for j in order[at + 1:]:
            if box[j][0] > box[i][1] + MIN_WALL:
                break
            if box[i][2] <= box[j][3] + MIN_WALL and box[j][2] <= box[i][3] + MIN_WALL:
                near.append((min(i, j), max(i, j)))
    near.sort()
    for i, j in near:
        if j < i + 2 or (i == 0 and j == n - 1):
            continue                          # neighbours, or neighbours through the axis
        if _segments_cross(*segs[i], *segs[j]):
            raise ValueError(f"Profile: the outline crosses itself near r={segs[i][0][0]:.4f}, "
                             f"z={segs[i][0][1]:.4f} (is the wall too thick for a curve?)")
    area = sum(_cross(a, b) for a, b in segs) / 2
    if area <= 0:
        raise ValueError("Profile: the inner wall lies outside the outer one")
    for i in range(1, n - 1):                 # a spike: the outline doubling back on itself
        u, v = _unit(_sub(loop[i - 1], loop[i])), _unit(_sub(loop[i + 1], loop[i]))
        if u[0] * v[0] + u[1] * v[1] > 1 - 1e-9:
            raise ValueError(f"Profile: the outline folds straight back at r={loop[i][0]:.4f}, "
                             f"z={loop[i][1]:.4f}")
    walk = [0.0]                              # the outline's length up to each point
    for i in range(n - 1):
        walk.append(walk[-1] + math.dist(loop[i], loop[i + 1]))
    for i, j in near:                         # the open outline: the axis is no surface
        if j < i + 2 or j >= n - 1:
            continue
        (a0, a1), (b0, b1) = segs[i], segs[j]
        gap, at = min((_point_segment(a0, b0, b1), a0), (_point_segment(a1, b0, b1), a1),
                      (_point_segment(b0, a0, a1), b0), (_point_segment(b1, a0, a1), b1))
        between = walk[j] - walk[i + 1]
        if gap < MIN_WALL and gap < 0.5 * between:
            raise ValueError(f"Profile: two surfaces come {gap * 1000:.2f} mm apart near "
                             f"r={at[0]:.4f}, z={at[1]:.4f}; walls must be at least "
                             f"{MIN_WALL * 1000:.1f} mm thick")


def _resolve(profile: Profile) -> tuple[OutlinePoint, ...]:
    outer = profile.outer
    if len(outer) < 3:
        raise ValueError("Profile: outer needs at least 3 points (axis, a wall, the rim)")
    if profile.wall is not None:
        _check_control(outer, len(outer), both_ends=False)   # offsetting needs sane input first
        inner = _offset_inner(outer, profile.wall)
    else:
        inner = profile.inner or ()
        if len(inner) < 2:
            raise ValueError("Profile: inner needs at least 2 points (the rim, the axis)")
    control = (*outer, *inner)
    _check_control(control, len(outer))
    pts = [(p.r, p.z) for p in control]
    lengths = [math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
    for i, length in enumerate(lengths):
        if length <= EPS:
            raise ValueError(f"Profile: two points in a row coincide at r={pts[i][0]:.5f}, "
                             f"z={pts[i][1]:.5f} (is inner[0] the same point as outer[-1]?)")
    out: list[OutlinePoint] = [OutlinePoint(0.0, pts[0][1], True)]
    for i in range(1, len(pts) - 1):
        p = control[i]
        if p.round <= 0:
            out.append(OutlinePoint(p.r, p.z, not p.smooth))
            continue
        arc = _fillet(pts[i - 1], pts[i], pts[i + 1], p.round, lengths[i - 1] / 2, lengths[i] / 2,
                      profile.arc_step)
        for r, z in arc:      # two fillets that share a segment meet at one point
            if math.dist((r, z), (out[-1].r, out[-1].z)) > 1e-7:
                out.append(OutlinePoint(r, z, False))
    out.append(OutlinePoint(0.0, pts[-1][1], True))
    _check_simple([(p.r, p.z) for p in out])
    return tuple(out)


# ---------- measures ----------------------------------------------------------

def solid_volume(profile: Profile) -> float:
    """The volume of the profile's outline spun a full turn (Pappus), in m³: what a
    mesh of infinitely many segments would hold."""
    pts = [(p.r, p.z) for p in profile.outline]
    total = 0.0
    for (r0, z0), (r1, z1) in zip(pts, pts[1:] + pts[:1]):
        # integral of r over the polygon, edge by edge (Green's theorem)
        total += (r0 * z1 - r1 * z0) * (r0 + r1)
    return 2 * math.pi * total / 6


def mean_radius(profile: Profile) -> float:
    """The profile's length-weighted mean radius, without the two flat discs on the
    axis: the radius at which U is in true metres."""
    pts = [(p.r, p.z) for p in profile.outline][1:-1]
    weight = total = 0.0
    for a, b in zip(pts, pts[1:]):
        seg = math.dist(a, b)
        weight += seg
        total += seg * (a[0] + b[0]) / 2
    return total / weight if weight > 0 else max(p[0] for p in pts)


# ---------- the solid -----------------------------------------------------------

def revolve(profile: Profile, segments: int = DEFAULT_SEGMENTS) -> Solid:
    """Spin `profile` around Z into a closed solid of `segments` faces around.

    Every outline point but the two on the axis is a ring of `segments` vertices;
    neighbouring rings are joined by quads, and each axis point closes the nearest
    ring with a flat fan of triangles. The seam faces +Y (the back). UVs: on the walls
    U runs around at the profile's mean radius and V along the profile, both in
    metres; the two flat discs on the axis are projected from above (x, y)."""
    if segments < MIN_SEGMENTS:
        raise ValueError(f"revolve: segments must be at least {MIN_SEGMENTS}, got {segments}")
    outline = profile.outline
    n = len(outline)
    angles = [math.pi / 2 + 2 * math.pi * j / segments for j in range(segments)]
    trig = [(math.cos(a), math.sin(a)) for a in angles]

    verts: list[tuple[float, float, float]] = [(0.0, 0.0, outline[0].z)]
    ring_start: list[int] = [0]                 # index of each outline point's first vertex
    for p in outline[1:-1]:
        ring_start.append(len(verts))
        verts.extend((p.r * c, p.r * s, p.z) for c, s in trig)
    ring_start.append(len(verts))
    verts.append((0.0, 0.0, outline[-1].z))

    arc = [0.0]
    for a, b in zip(outline, outline[1:]):
        arc.append(arc[-1] + math.hypot(b.r - a.r, b.z - a.z))
    u_len = 2 * math.pi * mean_radius(profile)

    def vid(k: int, j: int) -> int:
        return 0 if k == 0 else len(verts) - 1 if k == n - 1 else ring_start[k] + j % segments

    def top(v: int) -> RZ:
        return (verts[v][0], verts[v][1])

    faces: list[tuple[int, ...]] = []
    uvs: list[tuple[RZ, ...]] = []
    for k in range(n - 1):
        for j in range(segments):
            ring = (vid(k, j), vid(k, j + 1), vid(k + 1, j + 1), vid(k + 1, j))
            if k == 0:
                face = (ring[0], ring[2], ring[3])            # the underside's fan
            elif k == n - 2:
                face = (ring[0], ring[1], ring[2])            # the inner floor's fan
            else:
                face = ring
            faces.append(face)
            if k in (0, n - 2):
                uvs.append(tuple(top(v) for v in face))
            else:
                u0, u1 = u_len * j / segments, u_len * (j + 1) / segments
                uvs.append(((u0, arc[k]), (u1, arc[k]), (u1, arc[k + 1]), (u0, arc[k + 1])))

    sharp = tuple((vid(k, j), vid(k, j + 1)) for k in range(1, n - 1) if outline[k].sharp
                  for j in range(segments))
    return Solid(tuple(verts), tuple(faces), tuple(uvs), sharp, segments)


def build_revolve(solid: Solid, name: str, collection=None):
    """Make `solid` a Blender mesh object named `name`, linked into `collection` (the
    scene's by default): smooth shading, split normals at sharp rings, one UV map
    `UVMap`. Returns the object; materials and the colour attribute are the family's."""
    import bpy

    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(list(solid.verts), [], [list(f) for f in solid.faces])
    mesh.shade_smooth()
    if solid.sharp_edges:
        wanted = {tuple(sorted(e)) for e in solid.sharp_edges}
        attr = mesh.attributes.new("sharp_edge", "BOOLEAN", "EDGE")
        attr.data.foreach_set("value", [tuple(sorted(e.vertices)) in wanted for e in mesh.edges])
    layer = mesh.uv_layers.new(name="UVMap")
    flat = [c for poly_uvs in solid.uvs for uv in poly_uvs for c in uv]
    layer.data.foreach_set("uv", flat)
    mesh.validate()
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    (collection or bpy.context.scene.collection).objects.link(obj)
    return obj
