"""The car body as one closed shell, lofted from cross-sections. Pure Python, no bpy.

The body is described by a few side-view curves (top centreline, beltline,
floor), a plan-view half-width curve and some constants (Layout). Every station
along the length gets the same 17-point half cross-section (ROWS), from the
bottom centre round the side to the top centre; mirrored, it is a ring of 32
points. Rings are joined with quads; the two ends are closed with a Coons patch
(the front face and the tail). Near the ends the sections shrink towards a
reference height, which rounds the nose and tail in plan and side view.

Because every row is a line along the whole car, the material regions follow
rows and stations: side glass is the band between the belt and glass-top rows,
the windscreen and rear glass are the top rows between two stations, a
bumper is a band of rows near an end. Wheel arches, the grille and a pickup bed
are cut later in Blender (build.py) with the EXACT boolean solver.
"""
import bisect
import math
from collections.abc import Sequence
from dataclasses import dataclass, field

from .mesh import Mesh, MeshBuilder

# half-section rows, bottom centre to top centre
ROWS = 17
J_FLOOR_OUT = 3     # rows 0..3 are the underside
J_ROCKER = 4
J_BUMPER_LO = 6     # rows 6..7: bumper strip / side moulding band
J_BELT = 10         # rows 10..11: side glass
J_GLASS_TOP = 11
J_EDGE = 12         # roof edge (top of the side, start of the top surface)
J_PILLAR = 14       # rows 14..16: windscreen, roof, rear glass
SIDE = (J_ROCKER, J_EDGE)   # rows that make the sides of the end caps
RING = 2 * (ROWS - 1)       # points per full ring

SHOULDER = 0.035    # height of the rounded shoulder above the beltline, m
GLASS_IN = 0.06     # side glass base inboard of the widest body line (the shoulder), m
END_STATIONS = 6    # stations in each rounded end zone
BUMPER_OUT = 0.022  # bumper rows (5..7) stand this far proud at the ends, m
BUMPER_ROWS = (5, 6, 7)


def smoothmax(a: float, b: float, k: float) -> float:
    return 0.5 * (a + b + math.sqrt((a - b) ** 2 + k * k))


def softmin(a: float, b: float, k: float) -> float:
    return 0.5 * (a + b - math.sqrt((a - b) ** 2 + k * k))


def smoothstep(e0: float, e1: float, x: float) -> float:
    t = min(1.0, max(0.0, (x - e0) / (e1 - e0)))
    return t * t * (3 - 2 * t)


@dataclass(frozen=True)
class Curve:
    """A function v(t) through control points, corners rounded with a quadratic Bezier.

    `round` is how far each rounding reaches along the two segments of its corner
    (one value per interior point, or one for all). t must increase along the points."""

    points: tuple[tuple[float, float], ...]
    round: tuple[float, ...] | float = 0.0
    _samples: tuple[tuple[float, ...], tuple[float, ...]] = field(
        default=((), ()), compare=False, repr=False)

    def __post_init__(self) -> None:
        pts = self.points
        rounds = (self.round,) * len(pts) if isinstance(self.round, float) else \
            (0.0, *self.round, 0.0)
        out = [pts[0]]
        for i in range(1, len(pts) - 1):
            p0, p, p1 = pts[i - 1], pts[i], pts[i + 1]
            l0 = math.dist(p0, p)
            l1 = math.dist(p, p1)
            d = min(rounds[i], 0.45 * l0, 0.45 * l1)
            if d <= 1e-6:
                out.append(p)
                continue
            a = (p[0] + (p0[0] - p[0]) * d / l0, p[1] + (p0[1] - p[1]) * d / l0)
            b = (p[0] + (p1[0] - p[0]) * d / l1, p[1] + (p1[1] - p[1]) * d / l1)
            for s in range(9):
                u = s / 8
                out.append(((1 - u) ** 2 * a[0] + 2 * u * (1 - u) * p[0] + u * u * b[0],
                            (1 - u) ** 2 * a[1] + 2 * u * (1 - u) * p[1] + u * u * b[1]))
        out.append(pts[-1])
        ts, vs = [out[0][0]], [out[0][1]]
        for t, v in out[1:]:
            if t > ts[-1] + 1e-9:
                ts.append(t)
                vs.append(v)
        object.__setattr__(self, "_samples", (tuple(ts), tuple(vs)))

    def at(self, t: float) -> float:
        ts, vs = self._samples
        if t <= ts[0]:
            return vs[0]
        if t >= ts[-1]:
            return vs[-1]
        i = bisect.bisect_right(ts, t)
        f = (t - ts[i - 1]) / (ts[i] - ts[i - 1])
        return vs[i - 1] + (vs[i] - vs[i - 1]) * f

    def corners(self) -> list[float]:
        """t of the interior control points (stations worth placing there)."""
        return [p[0] for p in self.points[1:-1]]


@dataclass(frozen=True)
class End:
    """Rounding of one end of the body."""

    y: float            # the extreme station (front or rear tip)
    radius: float       # plan-view corner radius = length of the end zone
    drop: float         # how far the top edge rounds down at the tip
    lift: float         # how far the bottom edge rounds up at the tip
    lean: float         # m back (front) or forward (rear) per m above z_ref
    z_ref: float        # height the rounding shrinks towards
    bulge: float        # how far the middle of the end face bows out


@dataclass(frozen=True)
class Zones:
    """Stations bounding the material regions of the shell."""

    windscreen: tuple[float, float]
    rear_glass: tuple[float, float] | None
    cowl: tuple[float, float]                       # black cowl panel below the windscreen
    side_windows: tuple[tuple[float, float], ...]
    black_pillars: tuple[tuple[float, float], ...]  # pillars clad in black trim
    sunroof: tuple[float, float] | None
    bumper_front: float                             # front bumper ends at this station
    bumper_rear: float                              # rear bumper starts here
    bumper: str                                     # painted | strip | strip_side | black | chrome


@dataclass(frozen=True)
class Layout:
    """Everything the shell needs: side- and plan-view curves, ends and zones."""

    top: Curve          # top centreline height vs y
    belt: Curve         # beltline height vs y
    floor: Curve        # underside height vs y
    half_width: Curve   # widest half-width vs y
    crown: Curve        # how much the top surface drops from centre to edge vs y
    z_wide: float       # height of the widest line
    z_bumper: tuple[float, float]   # bottom and top of the bumper strip band
    tumble: float       # tan of the side-glass lean
    rail: float         # body strip between side glass and roof edge, m (height)
    pillar: float       # A-pillar width on the top surface, m
    front: End
    rear: End
    zones: Zones
    stations: tuple[float, ...]     # stations that must exist (zone bounds, corners)
    spacing: float = 0.14           # target station spacing between the ends


# ---------- cross-section --------------------------------------------------

def half_section(lay: Layout, y: float) -> list[tuple[float, float]]:
    """The 17 (x, z) points of the half cross-section at station y, before end rounding."""
    zf = lay.floor.at(y)
    w = lay.half_width.at(y)
    zt = lay.top.at(y)
    zb = min(lay.belt.at(y), zt - SHOULDER - 0.02)
    cr = lay.crown.at(y)
    x10 = w - GLASS_IN
    ze = smoothmax(zb + SHOULDER, zt - cr, 0.03)
    xc = x10 - (ze - zb) * lay.tumble          # where the glass meets the top surface
    rail = softmin(lay.rail, 0.5 * (ze - zb), 0.02)
    z11 = ze - rail
    x11 = x10 - (z11 - zb) * lay.tumble

    def top_z(x: float) -> float:
        return ze + (zt - ze) * (1 - (x / xc) ** 2)

    x13 = xc - 0.05
    p13 = (x13, top_z(x13))
    p12 = (0.25 * x11 + 0.5 * xc + 0.25 * x13, 0.25 * z11 + 0.5 * ze + 0.25 * p13[1])
    x14 = xc - min(lay.pillar, 0.3 * xc)
    x15 = 0.45 * xc
    zw = min(max(lay.z_wide, zf + 0.2), zb - 0.12)
    zbt = min(max(lay.z_bumper[1], zf + 0.16), zw - 0.03)
    zbb = min(max(lay.z_bumper[0], zf + 0.11), zbt - 0.05)
    xf = w - 0.11
    return [
        (0.0, zf), (xf / 3, zf), (2 * xf / 3, zf), (xf, zf),          # 0-3 underside
        (w - 0.07, zf + 0.015), (w - 0.035, zf + 0.07),                # 4-5 rocker
        (w - 0.014, zbb), (w - 0.006, zbt), (w, zw),                   # 6-8 lower side
        (w - 0.006, zb - 0.035), (x10, zb),                            # 9-10 shoulder, belt
        (x11, z11), p12, p13,                                          # 11-13 glass top, edge
        (x14, top_z(x14)), (x15, top_z(x15)), (0.0, zt),               # 14-16 top surface
    ]


def _end_factor(u: float, radius: float) -> float:
    """1 at the tip (u = 0), 0 at the end of the zone, quarter-circle in between."""
    if u >= radius:
        return 0.0
    s = 1.0 - u / radius
    return 1.0 - math.sqrt(max(0.0, 1.0 - s * s))


def station_points(lay: Layout, y: float) -> list[tuple[float, float, float]]:
    """The half section at y in 3D, with the end rounding and lean applied."""
    pts = half_section(lay, y)
    out = []
    for end, sign in ((lay.front, 1.0), (lay.rear, -1.0)):
        u = (y - end.y) * sign
        f = _end_factor(u, end.radius)
        lean = 1.0 - smoothstep(end.radius, end.radius + 0.6, u)
        if f == 0.0 and lean == 0.0:
            continue
        sec = half_section(lay, end.y)
        w0 = max(x for x, _ in sec)
        zt0, zf0 = sec[-1][1], sec[0][1]
        ax = end.radius / w0
        at = end.drop / max(0.05, zt0 - end.z_ref)
        ab = end.lift / max(0.05, end.z_ref - zf0)
        new = []
        proud = BUMPER_OUT * min(1.0, 3.0 * f)      # bumpers wrap round the corners
        for j, (x, z) in enumerate(pts):
            x = x * (1 - f * ax) + (proud if j in BUMPER_ROWS else 0.0)
            if z > end.z_ref:
                z = end.z_ref + (z - end.z_ref) * (1 - f * at)
            else:
                z = end.z_ref - (end.z_ref - z) * (1 - f * ab)
            new.append((x, z))
        pts = new
        out.append((sign, end, lean))
    res = []
    for x, z in pts:
        yy = y
        for sign, end, lean in out:
            yy += sign * end.lean * max(0.0, z - end.z_ref) * lean
        res.append((x, yy, z))
    return res


def stations(lay: Layout) -> list[float]:
    """Station positions: dense in the rounded ends, `spacing` apart between, plus
    every station the zones need."""
    y0, y1 = lay.front.y, lay.rear.y
    a, b = y0 + lay.front.radius, y1 - lay.rear.radius
    ends = [y0 + lay.front.radius * (1 - math.cos(0.5 * math.pi * k / END_STATIONS))
            for k in range(END_STATIONS + 1)]
    ends += [y1 - lay.rear.radius * (1 - math.cos(0.5 * math.pi * k / END_STATIONS))
             for k in range(END_STATIONS + 1)]
    forced = sorted(s for s in lay.stations if a + 0.02 < s < b - 0.02)
    n = max(1, round((b - a) / lay.spacing))
    regular = [a + (b - a) * k / n for k in range(1, n)]
    regular = [s for s in regular if all(abs(s - f) > 0.45 * lay.spacing for f in forced)]
    merged = sorted(set(ends) | set(forced) | set(regular))
    out = [merged[0]]
    for s in merged[1:]:
        if s - out[-1] > 0.012:
            out.append(s)
    return out


# ---------- roles ----------------------------------------------------------

def _inside(y: float, span: tuple[float, float] | None) -> bool:
    return span is not None and span[0] < y < span[1]


def _bumper_role(zones: Zones, j: int, at_end: bool) -> str | None:
    style = zones.bumper
    if style == "strip_side" and j == J_BUMPER_LO:
        return "trim"
    if not at_end:
        return None
    if style in ("strip", "strip_side") and j == J_BUMPER_LO:
        return "trim"
    if style == "black" and J_ROCKER <= j <= J_BUMPER_LO:
        return "trim"
    if style == "chrome":
        return "chrome" if j == J_BUMPER_LO else ("trim" if j >= J_ROCKER and
                                                    j < J_BUMPER_LO else None)
    return None


def face_role(zones: Zones, j: int, y: float) -> str:
    """Material role of the shell face between rows j, j+1 around station y."""
    if j < J_FLOOR_OUT:
        return "under"
    at_end = y < zones.bumper_front or y > zones.bumper_rear
    bumper = _bumper_role(zones, j, at_end)
    if bumper:
        return bumper
    if j == J_BELT and any(_inside(y, s) for s in zones.side_windows):
        return "glass"
    if j in (J_BELT, J_GLASS_TOP) and any(_inside(y, s) for s in zones.black_pillars):
        return "trim"
    if j >= J_PILLAR and (_inside(y, zones.windscreen) or _inside(y, zones.rear_glass)):
        return "glass"
    if j == J_PILLAR + 1 and _inside(y, zones.sunroof):
        return "glass"
    if j >= J_EDGE + 1 and _inside(y, zones.cowl):
        return "trim"
    return "body"


# ---------- shell ----------------------------------------------------------

def _ring_index(j: int, side: int) -> int:
    return j if side >= 0 else (RING - j) % RING


def _arc_params(pts: Sequence[tuple[float, float, float]]) -> list[float]:
    acc = [0.0]
    for p, q in zip(pts, pts[1:]):
        acc.append(acc[-1] + math.dist(p, q))
    return [a / acc[-1] if acc[-1] > 0 else 0.0 for a in acc]


def _cap(mb: MeshBuilder, ring: list[int], end: End, sign: float, zones: Zones) -> None:
    """Close one end: a Coons patch over the ring, bowed out by end.bulge.

    The patch's sides are the side rows (ROCKER..EDGE), its bottom and top the
    underside and top rows of both halves. sign: -1 front (faces -Y), +1 rear."""
    lo, hi = SIDE
    m = J_ROCKER                     # bottom and top boundaries have 2m segments
    assert ROWS - 1 - J_EDGE == m
    nu, nv = 2 * m, hi - lo

    def bottom(a: int) -> int:
        j, side = (m - a, -1) if a < m else (a - m, 1)
        return ring[_ring_index(j, side)]

    def top(a: int) -> int:
        j, side = (hi + a, -1) if a < m else (ROWS - 1 - (a - m), 1)
        return ring[_ring_index(j, side)]

    grid = [[0] * (nv + 1) for _ in range(nu + 1)]
    for a in range(nu + 1):
        grid[a][0], grid[a][nv] = bottom(a), top(a)
    for b in range(nv + 1):
        grid[0][b] = ring[_ring_index(lo + b, -1)]
        grid[nu][b] = ring[_ring_index(lo + b, 1)]
    V = mb.verts
    sb = _arc_params([V[grid[a][0]] for a in range(nu + 1)])
    st = _arc_params([V[grid[a][nv]] for a in range(nu + 1)])
    tv = _arc_params([V[grid[nu][b]] for b in range(nv + 1)])
    c00, c10, c01, c11 = V[grid[0][0]], V[grid[nu][0]], V[grid[0][nv]], V[grid[nu][nv]]
    for a in range(1, nu):
        for b in range(1, nv):
            t = tv[b]
            s = (1 - t) * sb[a] + t * st[a]
            B, T = V[grid[a][0]], V[grid[a][nv]]
            L, R = V[grid[0][b]], V[grid[nu][b]]
            p = [(1 - t) * B[i] + t * T[i] + (1 - s) * L[i] + s * R[i]
                 - ((1 - s) * (1 - t) * c00[i] + s * (1 - t) * c10[i]
                    + (1 - s) * t * c01[i] + s * t * c11[i]) for i in range(3)]
            p[1] += sign * end.bulge * math.sin(math.pi * s) * math.sin(math.pi * t) ** 0.5
            if lo + b in BUMPER_ROWS:
                p[1] += sign * BUMPER_OUT
            grid[a][b] = mb.vert(p)
    for a in range(nu):
        for b in range(nv):
            q = [grid[a][b], grid[a + 1][b], grid[a + 1][b + 1], grid[a][b + 1]]
            role = _bumper_role(zones, lo + b, True) or "body"
            mb.face(q if sign < 0 else q[::-1], role)


def build_shell(lay: Layout) -> Mesh:
    """The closed, outward-facing body shell with a material role per face."""
    ys = stations(lay)
    mb = MeshBuilder()
    rings: list[list[int]] = []
    for y in ys:
        half = station_points(lay, y)
        ring = [0] * RING
        for j, (x, yy, z) in enumerate(half):
            ring[_ring_index(j, 1)] = mb.vert((x, yy, z))
            if 0 < j < ROWS - 1:
                ring[_ring_index(j, -1)] = mb.vert((-x, yy, z))
        rings.append(ring)
    for i in range(len(ys) - 1):
        ym = 0.5 * (ys[i] + ys[i + 1])
        r0, r1 = rings[i], rings[i + 1]
        for k in range(RING):
            k1 = (k + 1) % RING
            j = k if k < ROWS - 1 else RING - k - 1   # lower row of the face
            mb.face([r0[k], r1[k], r1[k1], r0[k1]], face_role(lay.zones, j, ym))
    _cap(mb, rings[0], lay.front, -1.0, lay.zones)
    _cap(mb, rings[-1], lay.rear, 1.0, lay.zones)
    return mb.mesh()


# ---------- queries for parts placed on the body ---------------------------

def top_height(lay: Layout, y: float, x: float) -> float:
    """Height of the top surface at (x, y), away from the rounded ends."""
    sec = half_section(lay, y)
    top = sec[J_EDGE:][::-1]      # centre outwards, x increasing
    x = abs(x)
    for (xa, za), (xb, zb) in zip(top, top[1:]):
        if xa <= x <= xb:
            return za + (zb - za) * (x - xa) / (xb - xa)
    return top[-1][1]


def side_x(lay: Layout, y: float, z: float) -> float:
    """Half-width of the body side at height z and station y (rows ROCKER..EDGE)."""
    sec = half_section(lay, y)[J_ROCKER:J_EDGE + 1]
    for (xa, za), (xb, zb) in zip(sec, sec[1:]):
        if za <= z <= zb:
            return xa + (xb - xa) * (z - za) / max(1e-9, zb - za)
    return sec[0][0] if z < sec[0][1] else sec[-1][0]
