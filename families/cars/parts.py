"""Car parts other than the body shell: wheels, lights, cutters, mirrors, extras.

Pure Python, no bpy. Every function returns or adds to a Mesh in car
coordinates (wheels: in wheel coordinates, origin at the hub, axle along X,
outer face towards +X). Parts that sit on the body are placed with the body's
own section queries (body.py) or by casting rays at the shell (decals).
"""
import math
from collections.abc import Sequence

from .mesh import (Mesh, MeshBuilder, RayMesh, Vec3, add, box, cross, dot, lathe, loft,
                   norm, scale, sub, tube)

TYRE_SEGMENTS = 40
RIM_SEGMENTS = 40
ARCH_SEGMENTS = 48
LIP_OUT = 0.006             # how far the lip round a wheel arch stands out of the body, m
SPOKES: dict[str, tuple[int, float, float]] = {     # count, width at the hub and at the rim
    "spoke5": (5, 0.085, 0.062), "spoke6": (6, 0.072, 0.052), "spoke7": (7, 0.06, 0.046),
    "spoke10": (10, 0.04, 0.03), "split5": (5, 0.036, 0.03)}


# ---------- mesh transforms ------------------------------------------------

def mirror_x(mesh: Mesh) -> Mesh:
    """Mirror across the YZ plane, keeping the faces outward."""
    return Mesh(tuple((-x, y, z) for x, y, z in mesh.verts),
                tuple(f[::-1] for f in mesh.faces), mesh.roles)


def with_mirror(mesh: Mesh) -> Mesh:
    """The mesh plus its mirror image across the YZ plane."""
    mb = MeshBuilder()
    mb.add(mesh)
    mb.add(mirror_x(mesh))
    return mb.mesh()


def x_to_y(mesh: Mesh) -> Mesh:
    """Turn a mesh built along +X to run along +Y (rotate 90 degrees about Z)."""
    return Mesh(tuple((-y, x, z) for x, y, z in mesh.verts), mesh.faces, mesh.roles)


def moved(mesh: Mesh, offset: Vec3) -> Mesh:
    return Mesh(tuple(add(p, offset) for p in mesh.verts), mesh.faces, mesh.roles)


# ---------- wheels ---------------------------------------------------------

def wheel_mesh(style: str, radius: float, width: float, rim_ratio: float) -> Mesh:
    """One wheel (roles "tyre", "rim" and "rim_recess", the dark back of a spoked rim or of
    a vent, which shares the rim's material slot), origin at the hub, outer face towards +X.

    Styles: steel (pressed steel, vented), hubcap (plastic wheel cover with slots),
    spokeN (N straight spokes), split5 (five pairs of thin spokes)."""
    mb = MeshBuilder()
    hw = width / 2
    rr = radius * rim_ratio                 # radius of the rim's flange
    sw = radius - rr                        # sidewall height
    # half a tyre, bead to tread: a hollow by the rim, the bulge, the shoulder, the tread
    half = [(rr - 0.004, hw - 0.031), (rr + 0.08 * sw, hw - 0.012), (rr + 0.2 * sw, hw - 0.003),
            (rr + 0.45 * sw, hw), (rr + 0.7 * sw, hw - 0.004), (rr + 0.86 * sw, hw - 0.014),
            (radius - 0.006, hw - 0.027), (radius - 0.001, hw - 0.04), (radius, hw - 0.06)]
    inner = [(r, -x) for r, x in (half[0], half[3], half[6], half[8])]      # rarely seen
    lathe(mb, inner + half[::-1], TYRE_SEGMENTS, "tyre")
    face = hw - 0.016                       # x of the rim's outer face
    m = 32 if style in ("steel", "hubcap") else RIM_SEGMENTS    # their vents take a segment
    flange = [(rr - 0.004, face - 0.014), (rr + 0.005, face - 0.006), (rr + 0.004, face + 0.002),
              (rr - 0.006, face + 0.003), (rr - 0.014, face - 0.008)]
    lathe(mb, [(rr - 0.004, -hw + 0.02), (rr - 0.004, face - 0.014)], m, "rim")     # barrel
    if style == "steel":
        lathe(mb, [*flange, (rr - 0.022, face - 0.05), (rr * 0.86, face - 0.052)], m, "rim")
        _vents(mb, (rr * 0.86, face - 0.052), (rr * 0.62, face - 0.034), m, 4, 0.02)
        lathe(mb, [(rr * 0.62, face - 0.034), (rr * 0.5, face - 0.03), (rr * 0.42, face - 0.05),
                   (rr * 0.24, face - 0.05), (rr * 0.22, face - 0.022), (rr * 0.17, face - 0.016),
                   (0.0, face - 0.016)], m, "rim")
        return mb.mesh()
    if style == "hubcap":
        lathe(mb, [*flange[:4], (rr * 0.92, face - 0.004), (rr * 0.88, face)], m, "rim")
        _vents(mb, (rr * 0.88, face), (rr * 0.7, face + 0.007), m, 4, 0.014)
        lathe(mb, [(rr * 0.7, face + 0.007), (rr * 0.5, face + 0.01), (rr * 0.27, face + 0.002),
                   (rr * 0.24, face + 0.008), (0.0, face + 0.011)], m, "rim")
        return mb.mesh()
    # spoked: a deep barrel, the dark back, the hub with its cap and the spokes
    back = face - 0.085
    lathe(mb, [*flange, (rr - 0.024, face - 0.03), (rr - 0.034, back), (0.0, back)], m,
          ["rim"] * (len(flange) + 1) + ["rim_recess"])
    hub_r = rr * 0.27
    hub = face - 0.026
    lathe(mb, [(hub_r, back), (hub_r, hub - 0.01), (hub_r - 0.01, hub), (rr * 0.17, hub),
               (rr * 0.16, hub - 0.006), (rr * 0.15, hub + 0.006), (rr * 0.12, hub + 0.011),
               (0.0, hub + 0.012)], m // 2, "rim")
    count, w_hub, w_rim = SPOKES[style]
    for k in range(count):
        for off in ((-0.15, 0.15) if style == "split5" else (0.0,)):
            a = 2 * math.pi * k / count + math.pi / 2
            _spoke(mb, a + off, a + 0.75 * off, (hub_r - 0.012, rr - 0.016), (w_hub, w_rim),
                   (hub - 0.002, face - 0.006), back)
    return mb.mesh()


def _vents(mb: MeshBuilder, outer: tuple[float, float], inner: tuple[float, float],
           segments: int, period: int, depth: float) -> None:
    """A band of a wheel's face, between two (radius, x) circles, with a pocket in it every
    `period` segments. Its edges meet the lathes on either side vertex for vertex, and
    build.py welds them."""
    def at(p: tuple[float, float], s: float, back: float = 0.0) -> int:
        a = -math.pi / 2 + 2 * math.pi * s / segments
        return mb.vert((p[1] - back, p[0] * math.cos(a), p[0] * math.sin(a)))

    def between(t: float) -> tuple[float, float]:
        return (outer[0] + (inner[0] - outer[0]) * t, outer[1] + (inner[1] - outer[1]) * t)

    for s in range(segments):
        ring = [at(outer, s), at(outer, s + 1), at(inner, s + 1), at(inner, s)]
        if s % period:
            mb.face(ring, "rim")
            continue
        hole = ((between(0.12), s + 0.02), (between(0.12), s + 0.98),
                (between(0.88), s + 0.9), (between(0.88), s + 0.1))
        edge = [at(p, q) for p, q in hole]
        floor = [at(p, q, depth) for p, q in hole]
        for i in range(4):
            j = (i + 1) % 4
            mb.face([ring[i], ring[j], edge[j], edge[i]], "rim")
            mb.face([edge[i], edge[j], floor[j], floor[i]], "rim_recess")
        mb.face(floor, "rim_recess")


def _spoke(mb: MeshBuilder, ang0: float, ang1: float, reach: tuple[float, float],
           widths: tuple[float, float], fronts: tuple[float, float], back: float) -> None:
    """A tapered spoke from the hub (angle ang0) to the rim (ang1), its front face bevelled
    and curving out from fronts[0] to fronts[1]. Its ends are hidden in the hub and the
    rim, so they are left open."""
    rings = []
    for t in (0.0, 0.35, 0.7, 1.0):
        ang = ang0 + (ang1 - ang0) * t
        c, s = math.cos(ang), math.sin(ang)
        r = reach[0] + (reach[1] - reach[0]) * t
        w = widths[0] + (widths[1] - widths[0]) * t
        x1 = fronts[0] + (fronts[1] - fronts[0]) * t ** 1.6
        x0 = max(back, x1 - 0.045)
        base = (0.0, r * c, r * s)
        rings.append([add(base, (x, -s * sw * w / 2, c * sw * w / 2)) for sw, x in (
            (-1, x0), (1, x0), (1, x1 - 0.009), (0.7, x1), (-0.7, x1), (-1, x1 - 0.009))])
    loft(mb, [ring[::-1] for ring in rings], "rim", cap_start=False, cap_end=False)


# ---------- decals: lights and trim laid on the body -----------------------

def _chaikin(pts: list[tuple[float, float]], rounds: int) -> list[tuple[float, float]]:
    """Round a closed polygon's corners by corner cutting."""
    for _ in range(rounds):
        out = []
        for (ax, ay), (bx, by) in zip(pts, pts[1:] + pts[:1]):
            out += [(0.75 * ax + 0.25 * bx, 0.75 * ay + 0.25 * by),
                    (0.25 * ax + 0.75 * bx, 0.25 * ay + 0.75 * by)]
        pts = out
    return pts


# corner polygons of the outline shapes, in a unit box; a points outward, b up
SHAPES: dict[str, tuple[tuple[float, float], ...]] = {
    "rect": ((-1, -1), (1, -1), (1, 1), (-1, 1)),
    "swept": ((-1, -0.6), (1, -1), (1, 1), (-1, 0.35)),       # taller at the outer end
    "trapezoid": ((-1, -1), (1, -1), (0.8, 1), (-0.8, 1)),    # wider at the bottom
    "wedge": ((-1, -1), (1, -0.3), (1, 1), (-1, 0.1)),        # tail lamp rising outward
}


LENS_RINGS = (1.0, 0.8, 0.55, 0.28)      # a decal's rings of points, as shares of its outline


def outline(shape: str, hw: float, hh: float, n: int = 16) -> list[tuple[float, float]]:
    """A closed outline (counter-clockwise, a outward, b up) about (0, 0)."""
    if shape in ("oval", "round"):
        return [(hw * math.cos(2 * math.pi * k / n), hh * math.sin(2 * math.pi * k / n))
                for k in range(n)]
    key = {"slim": "rect", "bar": "rect", "vertical": "rect", "split": "rect",
           "wrap": "wedge"}.get(shape, shape)
    corners = [(hw * a, hh * b) for a, b in SHAPES[key]]
    # points close enough along the edges that the decal follows the curved body
    pts = []
    for p, q in zip(corners, corners[1:] + corners[:1]):
        m = max(3, math.ceil(math.dist(p, q) / 0.06))
        pts += [(p[0] + (q[0] - p[0]) * i / m, p[1] + (q[1] - p[1]) * i / m) for i in range(m)]
    return _chaikin(pts, 1)


def decal(rm: RayMesh, centre: Vec3, direction: Vec3, pts2d: Sequence[tuple[float, float]],
          role: str, lift: float = 0.007, sink: float = 0.012,
          max_depth: float = 0.35) -> Mesh | None:
    """Lay a flat outline onto the body along `direction`: a raised lens patch with a
    skirt that sinks into the body, so no gap shows. Returns None if it misses.

    The outline's a axis is horizontal and square to `direction`, b is up (roughly)."""
    d = norm(direction)
    ua = norm(cross(d, (0.0, 0.0, 1.0)))
    ub = cross(ua, d)
    a0 = min(p[0] for p in pts2d) - 0.05
    a1 = max(p[0] for p in pts2d) + 0.05
    b0 = min(p[1] for p in pts2d) - 0.05
    b1 = max(p[1] for p in pts2d) + 0.05
    ca, cb = dot(centre, ua), dot(centre, ub)
    near = rm.near(ua, ub, (ca + a0, ca + a1, cb + b0, cb + b1))
    n = len(pts2d)
    ma = sum(p[0] for p in pts2d) / n
    mb_ = sum(p[1] for p in pts2d) / n

    def hit(a: float, b: float) -> tuple[Vec3, Vec3] | None:
        p = add(add(centre, scale(ua, ma + a)), scale(ub, mb_ + b))
        h = near.cast(sub(p, scale(d, 4.0)), d)
        # a ray that slides past the corner and lands far back is a miss
        return h if h is not None and abs(dot(sub(h[0], p), d)) < max_depth else None

    # Rings of points from the outline in to the centre. A point that misses is pulled in,
    # and every ring inside it with it, so that no two of them land on the same spot.
    hits: list[list[tuple[Vec3, Vec3]]] = [[] for _ in LENS_RINGS]
    for a, b in pts2d:
        reach = 1.0
        for ring, share in zip(hits, LENS_RINGS):
            for shrink in (1.0, 0.9, 0.8, 0.65, 0.5):
                k = reach * shrink * share
                h = hit((a - ma) * k, (b - mb_) * k)
                if h is not None:
                    break
            else:
                return None
            reach *= shrink
            ring.append(h)
    centre_hit = hit(0.0, 0.0)
    if centre_hit is None:
        return None
    # lift back along the ray (not the surface normal), so a decal centred on the
    # car stays exactly symmetric
    mb = MeshBuilder()
    c = mb.vert(sub(centre_hit[0], scale(d, lift)))
    rings = [[mb.vert(add(p, scale(d, sink))) for p, _ in hits[0]]]
    rings += [[mb.vert(sub(p, scale(d, lift))) for p, _ in ring] for ring in hits]
    faces = [[rings[-1][k], rings[-1][(k + 1) % n], c] for k in range(n)]
    for outer, inner in zip(rings, rings[1:]):
        faces += [[outer[k], outer[(k + 1) % n], inner[(k + 1) % n], inner[k]] for k in range(n)]
    # wind so the lens faces back along the ray (outward)
    p0, p1, p2 = (mb.verts[i] for i in faces[0])
    flip = dot(cross(sub(p1, p0), sub(p2, p0)), centre_hit[1]) < 0
    for f in faces:
        mb.face(f[::-1] if flip else f, role)
    return mb.mesh()


def pocket_cutter(rm: RayMesh, centre: Vec3, direction: Vec3,
                  pts2d: Sequence[tuple[float, float]], depth: float, role: str) -> Mesh | None:
    """A closed prism that, subtracted from the body, leaves a pocket `depth` deep
    (grilles, intakes). Its faces carry `role` into the pocket."""
    d = norm(direction)
    ua = norm(cross(d, (0.0, 0.0, 1.0)))
    ub = cross(ua, d)
    ca, cb = dot(centre, ua), dot(centre, ub)
    a0, a1 = min(p[0] for p in pts2d), max(p[0] for p in pts2d)
    b0, b1 = min(p[1] for p in pts2d), max(p[1] for p in pts2d)
    near = rm.near(ua, ub, (ca + a0 - 0.05, ca + a1 + 0.05, cb + b0 - 0.05, cb + b1 + 0.05))
    front, back = [], []
    for a, b in pts2d:
        p = add(add(centre, scale(ua, a)), scale(ub, b))
        h = near.cast(sub(p, scale(d, 4.0)), d)
        if h is None:
            return None
        front.append(sub(p, scale(d, 4.0)))
        back.append(add(h[0], scale(d, depth)))
    mb = MeshBuilder()
    loft(mb, [front[::-1], back[::-1]], role)
    return _outward(mb.mesh())


def _outward(mesh: Mesh) -> Mesh:
    """Flip a closed mesh whose faces point inward."""
    from .mesh import signed_volume
    if signed_volume(mesh) >= 0:
        return mesh
    return Mesh(mesh.verts, tuple(f[::-1] for f in mesh.faces), mesh.roles)


def arch_cutter(y: float, z: float, radius: float, half_span: float) -> Mesh:
    """A cylinder along X through the whole car: subtracted, it makes both wheel arches
    of one axle and the well between them (`well_core` closes its middle)."""
    mb = MeshBuilder()
    lathe(mb, [(0.0, half_span), (radius, half_span), (radius, -half_span), (0.0, -half_span)],
          ARCH_SEGMENTS, "under", centre=(0.0, y, z))
    return _outward(mb.mesh())


def well_core(y: float, z: float, radius: float, half: float, z_low: float) -> Mesh:
    """What stands between the two wheels of an axle, |x| <= half: without it a wheel well
    is a tunnel, and daylight shows beside the tyres. The arch's own round, a little larger
    so its rim hides in the body, flat at z_low."""
    a0 = math.asin((z_low - z) / radius)
    n = ARCH_SEGMENTS // 2
    angles = [a0 + (math.pi - 2 * a0) * i / n for i in range(n + 1)]
    ring = [(y + (radius + 0.004) * math.cos(a), z + (radius + 0.004) * math.sin(a))
            for a in angles]
    mb = MeshBuilder()
    loft(mb, [[(x, *p) for p in ring] for x in (-half, half)], "under")
    return _outward(mb.mesh())


def arch_lip(rm: RayMesh, y: float, z: float, radius: float, z_low: float) -> Mesh:
    """The rolled edge round one wheel arch, on the +X side: a body-coloured bead that
    follows the body's surface and turns into the arch, down to height z_low."""
    d = (-1.0, 0.0, 0.0)
    reach = radius + 0.05
    near = rm.near((0.0, 1.0, 0.0), (0.0, 0.0, 1.0), (y - reach, y + reach, z - reach, z + reach))
    a0 = math.asin((z_low - z) / radius)
    # radius beyond the arch, x out of the body's surface, and where between the two rays
    # below that surface is taken
    section = ((-0.004, -0.045, 0), (-0.004, 0.6 * LIP_OUT, 0), (0.004, LIP_OUT, 0),
               (0.016, 0.8 * LIP_OUT, 0.5), (0.03, -0.004, 1), (0.03, -0.045, 1))
    n = 30
    rings = []
    for i in range(n + 1):
        t = a0 + (math.pi - 2 * a0) * i / n
        c, s = math.cos(t), math.sin(t)
        hits = [near.cast((4.0, y + (radius + dr) * c, z + (radius + dr) * s), d)
                for dr in (0.0, 0.03)]
        if None in hits:        # the lip ends where the body does
            continue
        xs = [hit[0][0] for hit in hits]
        rings.append([(xs[0] + (xs[1] - xs[0]) * k + out, y + (radius + dr) * c,
                       z + (radius + dr) * s) for dr, out, k in section])
    mb = MeshBuilder()
    loft(mb, rings, "body")
    return _outward(mb.mesh())


def bed_cutter(x: float, y0: float, y1: float, z_floor: float, z_top: float) -> Mesh:
    """A box that hollows out a pickup bed: walls body colour, floor black (bed liner)."""
    mb = MeshBuilder()
    c = [mb.vert(p) for p in ((-x, y0, z_floor), (x, y0, z_floor), (x, y1, z_floor),
                              (-x, y1, z_floor), (-x, y0, z_top), (x, y0, z_top),
                              (x, y1, z_top), (-x, y1, z_top))]
    for f, role in (((0, 3, 2, 1), "trim"), ((4, 5, 6, 7), "body"), ((0, 1, 5, 4), "body"),
                    ((1, 2, 6, 5), "body"), ((2, 3, 7, 6), "body"), ((3, 0, 4, 7), "body")):
        mb.face([c[i] for i in f], role)
    return mb.mesh()


# ---------- mirrors and extras ---------------------------------------------

def mirror_housing(root: Vec3, reach: float, height: float, depth: float, role: str) -> Mesh:
    """A door mirror on the +X side: a rounded box reaching out from `root` (on the
    body side) to root + reach. Its flat glass face looks back (+Y)."""
    mb = MeshBuilder()
    rx, ry, rz = root
    rings = []
    for dx, k in ((0.0, 0.55), (0.06, 0.92), (0.3, 1.0), (0.8, 1.0), (0.96, 0.9), (1.0, 0.6)):
        ring = []
        for i in range(12):
            t = 2 * math.pi * i / 12
            c, s = math.cos(t), math.sin(t)
            yy = math.copysign(abs(c) ** 0.5, c) * depth / 2 * k
            yy = yy * (1.15 if yy < 0 else 0.6)        # rounder front, flatter back
            zz = math.copysign(abs(s) ** 0.5, s) * height / 2 * k
            ring.append((rx + dx * reach, ry + yy, rz + zz + 0.02 * dx))
        rings.append(ring[::-1])
    loft(mb, rings, role)
    return mb.mesh()


def rails(xs: float, path_y: Sequence[float], heights: Sequence[float], radius: float,
          role: str) -> Mesh:
    """A pair of roof rails at +-xs, following the given stations and heights."""
    mb = MeshBuilder()
    pts = [(xs, y, z) for y, z in zip(path_y, heights)]
    tube(mb, pts, radius, 6, role)
    return with_mirror(mb.mesh())


def bar(p0: Vec3, p1: Vec3, radius: float, role: str, sides: int = 6) -> Mesh:
    mb = MeshBuilder()
    tube(mb, [p0, p1], radius, sides, role)
    return mb.mesh()


def across(sections: Sequence[tuple[float, Sequence[tuple[float, float]]]], role: str) -> Mesh:
    """A solid lofted across the car, spoilers and the like: `sections` are closed (y, z)
    outlines, each at its x from the middle (0) outwards, mirrored to the other side."""
    mb = MeshBuilder()
    both = [(-x, ring) for x, ring in reversed(sections) if x > 0] + list(sections)
    loft(mb, [[(x, y, z) for y, z in ring] for x, ring in both], role)
    return _outward(mb.mesh())


def cylinder_y(centre: Vec3, radius: float, depth: float, role: str, segments: int = 16,
               dish: float = 0.0) -> Mesh:
    """A short cylinder along +Y starting at centre (spare-wheel cover, exhaust tip)."""
    mb = MeshBuilder()
    lathe(mb, [(0.0, 0.0), (radius, 0.0), (radius, depth), (radius * 0.6, depth + dish),
               (0.0, depth + dish)], segments, role)
    return moved(x_to_y(_outward(mb.mesh())), centre)


def box_mesh(lo: Vec3, hi: Vec3, role: str) -> Mesh:
    mb = MeshBuilder()
    box(mb, lo, hi, role)
    return mb.mesh()
