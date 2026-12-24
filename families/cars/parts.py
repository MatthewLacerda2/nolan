"""Wheels, the cutters of the wheel arches and the pickup bed, and the optional parts.

Pure Python, no bpy. Every function returns a Mesh in car coordinates (wheels: in
wheel coordinates, origin at the hub, axle along X, outer face towards +X). What
every car wears on its body is in dress.py.
"""
import math
from collections.abc import Sequence

from core.mesh import (FULL, Detail, Mesh, MeshBuilder, Vec3, add, box, dot, ellipse, extrude, loft,
                       moved, norm, revolve, sub, sweep, turned)
from core.rays import RayMesh

DOWN = -math.pi / 2         # where a turned part's seam is, so that a tyre has a vertex on the ground
TYRE_SEGMENTS = 40
RIM_SEGMENTS = 40
VENT_EVERY = 4              # segments of a vented rim to one vent
ARCH_SEGMENTS = 48
ROD_SIDES = 6
WELD = 1e-6                 # build.py welds the rings two parts of a rim share, m: far below the
                            # gap of two spokes that all but touch, which must stay apart
LIP_OUT = 0.006             # how far the lip round a wheel arch stands out of the body, m
SPOKES: dict[str, tuple[int, float, float]] = {     # count, width at the hub and at the rim
    "spoke5": (5, 0.085, 0.062), "spoke6": (6, 0.072, 0.052), "spoke7": (7, 0.06, 0.046),
    "spoke10": (10, 0.04, 0.03), "split5": (5, 0.036, 0.03)}


# ---------- wheels ---------------------------------------------------------

def wheel_mesh(style: str, radius: float, width: float, rim_ratio: float,
               detail: Detail = FULL) -> Mesh:
    """One wheel (roles "tyre", "rim" and "rim_recess", the dark back of a spoked rim or of
    a vent, which shares the rim's material slot), origin at the hub, outer face towards +X.

    Styles: steel (pressed steel, vented), hubcap (plastic wheel cover with slots),
    spokeN (N straight spokes), split5 (five pairs of thin spokes).

    Its rings are open, each closed by the next or hidden behind it, and turn about Z until
    the wheel is laid on its axle."""
    mb = MeshBuilder()
    hw = width / 2
    rr = radius * rim_ratio                 # radius of the rim's flange
    sw = radius - rr                        # sidewall height
    # half a tyre, bead to tread: a hollow by the rim, the bulge, the shoulder, the tread
    half = [(rr - 0.004, hw - 0.031), (rr + 0.08 * sw, hw - 0.012), (rr + 0.2 * sw, hw - 0.003),
            (rr + 0.45 * sw, hw), (rr + 0.7 * sw, hw - 0.004), (rr + 0.86 * sw, hw - 0.014),
            (radius - 0.006, hw - 0.027), (radius - 0.001, hw - 0.04), (radius, hw - 0.06)]
    inner = [(r, -x) for r, x in (half[0], half[3], half[6], half[8])]      # rarely seen
    mb.spin(inner + half[::-1], detail.turn(TYRE_SEGMENTS), "tyre", DOWN)
    face = hw - 0.016                       # x of the rim's outer face
    m = detail.turn(32, VENT_EVERY) if style in ("steel", "hubcap") else detail.turn(RIM_SEGMENTS)
    flange = [(rr - 0.004, face - 0.014), (rr + 0.005, face - 0.006), (rr + 0.004, face + 0.002),
              (rr - 0.006, face + 0.003), (rr - 0.014, face - 0.008)]
    mb.spin([(rr - 0.004, -hw + 0.02), (rr - 0.004, face - 0.014)], m, "rim", DOWN)     # barrel
    if style == "steel":
        mb.spin([*flange, (rr - 0.022, face - 0.05), (rr * 0.86, face - 0.052)], m, "rim", DOWN)
        _vents(mb, (rr * 0.86, face - 0.052), (rr * 0.62, face - 0.034), m, 0.02)
        mb.spin([(rr * 0.62, face - 0.034), (rr * 0.5, face - 0.03), (rr * 0.42, face - 0.05),
                 (rr * 0.24, face - 0.05), (rr * 0.22, face - 0.022), (rr * 0.17, face - 0.016),
                 (0.0, face - 0.016)], m, "rim", DOWN)
        return turned(mb.mesh(), "x")
    if style == "hubcap":
        mb.spin([*flange[:4], (rr * 0.92, face - 0.004), (rr * 0.88, face)], m, "rim", DOWN)
        _vents(mb, (rr * 0.88, face), (rr * 0.7, face + 0.007), m, 0.014)
        mb.spin([(rr * 0.7, face + 0.007), (rr * 0.5, face + 0.01), (rr * 0.27, face + 0.002),
                 (rr * 0.24, face + 0.008), (0.0, face + 0.011)], m, "rim", DOWN)
        return turned(mb.mesh(), "x")
    # spoked: a deep barrel, the dark back, the hub with its cap and the spokes
    back = face - 0.085
    mb.spin([*flange, (rr - 0.024, face - 0.03), (rr - 0.034, back), (0.0, back)], m,
            ["rim"] * (len(flange) + 1) + ["rim_recess"], DOWN)
    hub_r = rr * 0.27
    hub = face - 0.026
    mb.spin([(hub_r, back), (hub_r, hub - 0.01), (hub_r - 0.01, hub), (rr * 0.17, hub),
             (rr * 0.16, hub - 0.006), (rr * 0.15, hub + 0.006), (rr * 0.12, hub + 0.011),
             (0.0, hub + 0.012)], detail.turn(RIM_SEGMENTS // 2), "rim", DOWN)
    count, w_hub, w_rim = SPOKES[style]
    for k in range(count):
        for off in ((-0.15, 0.15) if style == "split5" else (0.0,)):
            a = 2 * math.pi * k / count + math.pi / 2
            _spoke(mb, a + off, a + 0.75 * off, (hub_r - 0.012, rr - 0.016), (w_hub, w_rim),
                   (hub - 0.002, face - 0.006), back)
    return turned(mb.mesh(), "x")


def _vents(mb: MeshBuilder, outer: tuple[float, float], inner: tuple[float, float],
           segments: int, depth: float) -> None:
    """A band of a wheel's face, between two (radius, z) circles, with a pocket in it every
    VENT_EVERY segments. Its edges meet the rings on either side vertex for vertex, and
    build.py welds them."""
    def at(p: tuple[float, float], s: float, back: float = 0.0) -> int:
        a = DOWN + 2 * math.pi * s / segments
        return mb.vert((p[0] * math.cos(a), p[0] * math.sin(a), p[1] - back))

    def between(t: float) -> tuple[float, float]:
        return (outer[0] + (inner[0] - outer[0]) * t, outer[1] + (inner[1] - outer[1]) * t)

    for s in range(segments):
        ring = [at(outer, s), at(outer, s + 1), at(inner, s + 1), at(inner, s)]
        if s % VENT_EVERY:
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
        z1 = fronts[0] + (fronts[1] - fronts[0]) * t ** 1.6
        z0 = max(back, z1 - 0.045)
        base = (r * c, r * s, 0.0)
        rings.append(mb.ring([add(base, (-s * sw * w / 2, c * sw * w / 2, z)) for sw, z in (
            (-1, z0), (1, z0), (1, z1 - 0.009), (0.7, z1), (-0.7, z1), (-1, z1 - 0.009))]))
    for one, two in zip(rings, rings[1:]):
        mb.band(one, two, "rim")


# ---------- wheel arches and the bed ---------------------------------------

def arch_cutter(y: float, z: float, radius: float, half_span: float, detail: Detail = FULL
                ) -> Mesh:
    """A cylinder along X through the whole car: subtracted, it makes both wheel arches
    of one axle and the well between them (`well_core` closes its middle)."""
    cylinder = revolve(((0.0, half_span), (radius, half_span), (radius, -half_span),
                        (0.0, -half_span)), ARCH_SEGMENTS, "under", detail, DOWN)
    return moved(turned(cylinder, "x"), (0.0, y, z))


def well_core(y: float, z: float, radius: float, half: float, z_low: float,
              detail: Detail = FULL) -> Mesh:
    """What stands between the two wheels of an axle, |x| <= half: without it a wheel well
    is a tunnel, and daylight shows beside the tyres. The arch's own round, a little larger
    so its rim hides in the body, flat at z_low."""
    a0 = math.asin((z_low - z) / radius)
    n = detail.steps(ARCH_SEGMENTS // 2)
    angles = [a0 + (math.pi - 2 * a0) * i / n for i in range(n + 1)]
    return extrude([(-half, y + (radius + 0.004) * math.cos(a), z + (radius + 0.004) * math.sin(a))
                    for a in angles], (2 * half, 0.0, 0.0), "under")


def arch_lip(rm: RayMesh, y: float, z: float, radius: float, z_low: float,
             detail: Detail = FULL) -> Mesh:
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
    n = detail.steps(30)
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
    return loft(rings, "body", fan=True)


def bed_cutter(x: float, y0: float, y1: float, z_floor: float, z_top: float) -> Mesh:
    """A box that hollows out a pickup bed: walls body colour, floor black (bed liner)."""
    return box((-x, y0, z_floor), (x, y1, z_top),
               {"-z": "trim", **dict.fromkeys(("+z", "-y", "+x", "+y", "-x"), "body")})


# ---------- extras ---------------------------------------------------------

def rod(path: Sequence[Vec3], radius: float, role: str, detail: Detail = FULL) -> Mesh:
    """A round bar along a path, a roof rail or a tube of a bull bar."""
    along = norm(sub(path[-1], path[0]))
    up = (0.0, 0.0, 1.0) if abs(dot(along, (0.0, 0.0, 1.0))) < 0.9999 else (1.0, 0.0, 0.0)
    return sweep(path, ellipse(radius, radius, ROD_SIDES, detail), [up] * len(path), role, mitre=True)


def across(sections: Sequence[tuple[float, Sequence[tuple[float, float]]]], role: str) -> Mesh:
    """A solid lofted across the car, spoilers and the like: `sections` are closed (y, z)
    outlines, each at its x from the middle (0) outwards, mirrored to the other side."""
    both = [(-x, ring) for x, ring in reversed(sections) if x > 0] + list(sections)
    return loft([[(x, y, z) for y, z in ring] for x, ring in both], role, fan=True)


def cylinder_y(centre: Vec3, radius: float, depth: float, role: str, dish: float,
               detail: Detail = FULL) -> Mesh:
    """A short cylinder along +Y starting at centre, its far face dished: a spare wheel's cover."""
    cover = revolve(((0.0, 0.0), (radius, 0.0), (radius, depth), (radius * 0.6, depth + dish),
                     (0.0, depth + dish)), 32, role, detail, DOWN)
    return moved(turned(cover, "y"), centre)
