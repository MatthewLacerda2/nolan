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

TYRE_SEGMENTS = 18
RIM_SEGMENTS = 16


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
    """One wheel (roles "tyre", "rim" and "rim_recess", the dark back of a spoked rim,
    which shares the rim's material slot), origin at the hub, outer face towards +X.

    Styles: steel (plain dished steel wheel), hubcap (plastic wheel cover),
    spokeN (N straight spokes), split5 (five pairs of thin spokes)."""
    mb = MeshBuilder()
    n = TYRE_SEGMENTS
    hw = width / 2
    rr = radius * rim_ratio                 # rim (bead seat) radius
    sw = radius - rr                        # sidewall height
    # tyre: bead (outer) -> sidewall -> shoulder -> tread -> inner side -> bead
    tyre = [(rr + 0.01, hw - 0.012), (rr + 0.5 * sw, hw), (radius - 0.12 * sw, hw - 0.012),
            (radius, hw - 0.05), (radius, -hw + 0.05), (radius - 0.12 * sw, -hw + 0.012),
            (rr + 0.5 * sw, -hw), (rr + 0.01, -hw + 0.012)]
    lathe(mb, tyre[::-1], n, "tyre")
    face = hw - 0.018                       # x of the rim's outer face
    m = RIM_SEGMENTS
    lip = [(rr + 0.012, face - 0.01), (rr + 0.004, face + 0.005), (rr - 0.028, face - 0.01)]
    lathe(mb, [(rr, -hw + 0.02), (rr + 0.012, face - 0.01)], m, "rim")   # barrel, seen inside
    if style in ("steel", "hubcap"):
        if style == "steel":
            disc = [(rr * 0.8, face - 0.045), (rr * 0.55, face - 0.05), (rr * 0.42, face - 0.025),
                    (rr * 0.2, face - 0.02), (0.0, face - 0.008)]
        else:
            disc = [(rr * 0.9, face + 0.006), (rr * 0.55, face + 0.016), (rr * 0.2, face + 0.02),
                    (0.0, face + 0.02)]
        lathe(mb, [*lip, *disc], m, "rim")
        return mb.mesh()
    # spoked: lip, a recessed back disc, a hub and the spokes
    back = face - 0.075
    lathe(mb, [*lip, (rr - 0.032, back), (0.0, back)], m,
          ["rim", "rim", "rim_recess", "rim_recess"])
    hub_r = rr * 0.24
    lathe(mb, [(hub_r + 0.012, back), (hub_r + 0.012, face - 0.018), (hub_r * 0.5, face - 0.004),
               (0.0, face - 0.004)], m, "rim")
    count = {"spoke5": 5, "spoke6": 6, "spoke7": 7, "spoke10": 10, "split5": 5}[style]
    pairs = (-0.11, 0.11) if style == "split5" else (0.0,)
    thin = 0.55 if style in ("spoke10", "split5") else 1.0
    for k in range(count):
        for off in pairs:
            a = 2 * math.pi * k / count + off + math.pi / 2
            _spoke(mb, a, hub_r + 0.004, rr - 0.024, 0.055 * thin, 0.036 * thin, face, back)
    return mb.mesh()


def _spoke(mb: MeshBuilder, ang: float, r0: float, r1: float, w0: float, w1: float,
           face: float, back: float) -> None:
    """A tapered spoke from hub radius r0 to rim radius r1, front face near `face`.
    Its ends are hidden in the hub and the rim, so they are left open."""
    c, s = math.cos(ang), math.sin(ang)
    rad, tan = (0.0, c, s), (0.0, -s, c)
    rings = []
    for r, w, x0, x1 in ((r0, w0, back, face - 0.012), (r1, w1, back + 0.02, face - 0.006)):
        base = scale(rad, r)
        rings.append([add(add(base, scale(tan, sw * w / 2)), (x, 0.0, 0.0))
                      for sw, x in ((-1, x0), (1, x0), (1, x1), (-1, x1))])
    loft(mb, [rings[0][::-1], rings[1][::-1]], "rim", cap_start=False, cap_end=False)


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


def outline(shape: str, hw: float, hh: float, n: int = 16) -> list[tuple[float, float]]:
    """A closed outline (counter-clockwise, a outward, b up) about (0, 0)."""
    if shape in ("oval", "round"):
        return [(hw * math.cos(2 * math.pi * k / n), hh * math.sin(2 * math.pi * k / n))
                for k in range(n)]
    key = {"slim": "rect", "bar": "rect", "vertical": "rect", "split": "rect",
           "wrap": "wedge"}.get(shape, shape)
    corners = [(hw * a, hh * b) for a, b in SHAPES[key]]
    # densify the long edges a little so the decal follows the curved body
    pts = []
    for p, q in zip(corners, corners[1:] + corners[:1]):
        pts += [p, ((2 * p[0] + q[0]) / 3, (2 * p[1] + q[1]) / 3),
                ((p[0] + 2 * q[0]) / 3, (p[1] + 2 * q[1]) / 3)]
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
        for shrink in (1.0, 0.9, 0.8, 0.65, 0.5):
            aa, bb = ma + (a - ma) * shrink, mb_ + (b - mb_) * shrink
            p = add(add(centre, scale(ua, aa)), scale(ub, bb))
            h = near.cast(sub(p, scale(d, 4.0)), d)
            # a ray that slides past the corner and lands far back is a miss
            if h is not None and abs(dot(sub(h[0], p), d)) < max_depth:
                return h
        return None

    rings2d = [list(pts2d), [(ma + (a - ma) * 0.55, mb_ + (b - mb_) * 0.55) for a, b in pts2d]]
    hits = [[hit(a, b) for a, b in ring] for ring in rings2d]
    centre_hit = hit(ma, mb_)
    if centre_hit is None or any(h is None for ring in hits for h in ring):
        return None
    # lift back along the ray (not the surface normal), so a decal centred on the
    # car stays exactly symmetric
    mb = MeshBuilder()
    outer = [mb.vert(sub(p, scale(d, lift))) for p, _ in hits[0]]
    inner = [mb.vert(sub(p, scale(d, lift))) for p, _ in hits[1]]
    skirt = [mb.vert(add(p, scale(d, sink))) for p, _ in hits[0]]
    c = mb.vert(sub(centre_hit[0], scale(d, lift)))
    faces = []
    for k in range(n):
        k1 = (k + 1) % n
        faces.append([outer[k], outer[k1], inner[k1], inner[k]])
        faces.append([inner[k], inner[k1], c])
        faces.append([skirt[k], skirt[k1], outer[k1], outer[k]])
    # wind so the lens faces back along the ray (outward)
    p0, p1, p2 = (mb.verts[i] for i in faces[1])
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
    of one axle and the well between them."""
    mb = MeshBuilder()
    lathe(mb, [(0.0, half_span), (radius, half_span), (radius, -half_span), (0.0, -half_span)],
          32, "under", centre=(0.0, y, z))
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


def wedge(x: float, y0: float, y1: float, z0: float, z_front: float, z_back: float,
          role: str) -> Mesh:
    """A wedge across the car, |x| <= x: lip spoilers and the like. Section in YZ:
    (y0, z0) - (y1, z0) - (y1, z_back) - (y0, z_front)."""
    sec = [(y0, z0), (y1, z0), (y1, z_back), (y0, z_front)]
    mb = MeshBuilder()
    # rings run counter-clockwise seen from +X, along which the loft advances
    rings = [[(xx, y, z) for y, z in sec[::-1]] for xx in (-x, x)]
    loft(mb, rings, role)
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
