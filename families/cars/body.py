"""The car body as one closed shell, lofted from cross-sections. Pure Python, no bpy.

The body is described by a few side-view curves (top centreline, beltline,
floor), a plan-view half-width curve, its crease lines (Creases) and some constants
(Layout). Every station along the length gets the same half cross-section of ROWS
points, from the bottom centre round the side to the top centre; mirrored, it is a
ring of RING points. Rings are joined with quads; the two ends are closed with a Coons
patch (the front face and the tail). Near the ends the sections shrink towards a
reference height, which rounds the nose and tail in plan and side view.

A crease is a pair of rows that straddles the corner of two planes: the closer the
pair, the sharper the line reads, and its distance varies along the car. build.py shades
the shell with area-weighted normals, so the wide faces stay flat up to the pair and the
narrow strip between carries the whole turn.

Two things bend the grid off flat stations. The rows above the beltline slide forward
along the surface (`Layout.rake`), so window ends and pillars lean without changing the
shape; and the middle of the screens, nose and tail bows out (`Layout.screen_bow`,
`End.bow`), so none of them is a straight line across the car.

Because every row is a line along the whole car, the material regions follow
rows and stations: side glass is the band between the belt and glass-top rows,
the windscreen and rear glass are the top rows between two stations, a
bumper is a band of rows near an end. Wheel arches, the grille and a pickup bed
are cut later in Blender (build.py) with a boolean.
"""
import bisect
import copy
import math
from collections.abc import Sequence
from dataclasses import dataclass, field

from core.mesh import FULL, Detail, Mesh, MeshBuilder, Vec3, dot, norm, sub

from .laid import Face, Place, Skin

# half-section rows, bottom centre to top centre
ROWS = 31
J_FLOOR_OUT = 6     # rows 0..6 are the underside
J_ROCKER = 7
J_SILL = 9          # rows 9..10: the low door crease
J_BUMPER_LO = 11    # rows 11..12: the upper face of a bumper
J_BUMPER_TOP = 12   # rows 12..13: the ledge of a bumper, and flat along the doors
J_CREASE = 16       # rows 16..17: the shoulder crease
J_BELT = 20         # rows 20..22: side glass
J_GLASS_TOP = 22
J_EDGE = 23         # roof edge (top of the side, start of the top surface)
J_PILLAR = 26       # rows 26..30: windscreen, roof, rear glass; 25..26: the bonnet edge
SIDE = (J_ROCKER, J_EDGE)   # rows that make the sides of the end caps
RING = 2 * (ROWS - 1)       # points per full ring

SHOULDER = 0.035    # height of the roof edge above the beltline where there is no cabin, m
END_STATIONS = 6    # stations in each rounded end zone
BUMPER_ROWS = {J_ROCKER + 1: 0.35, J_SILL: 0.65, J_SILL + 1: 0.9, J_BUMPER_LO: 1.0,
               J_BUMPER_TOP: 1.0}      # a bumper's rows stand out by this share of `End.proud`
BUMPER_ASIDE = 0.022    # the most a bumper stands out to the side, m
BUMPER_FADE = 0.25  # behind the rounded corner it closes in to the body over this length, m
LEDGE = 0.012       # height of the ledge on top of a bumper, m
LEAN_ROOM = 0.25    # a column of faces beside a window edge is this much wider per m the edge leans: the frame reaches
                    # further into a sharp corner
BOW_LENGTH = 0.75   # the bow of an end fades out over this length, m
BONNET_RAMP = 0.1   # the bonnet rises off the wings over this width, m
CREASE_HALF = (0.045, 0.006)    # half the width of a crease's row pair: soft, sharp, m
UNDERCUT = 0.07     # the hollow under the shoulder crease is deepest this far below it, m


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
    bow: float          # how far the sides stand back from the middle in plan view
    proud: float = 0.022    # how far a bumper stands out of the body above it


@dataclass(frozen=True)
class Creases:
    """The lines pressed into the body, each along the whole car (y)."""

    shoulder: Curve     # height of the shoulder crease
    sharp: Curve        # its sharpness: 0 a round shoulder, 1 a crisp edge
    turn: float         # how far the body leans in above it, m per m of height
    undercut: float     # depth of the hollow below it, m
    sill: Curve         # height of the low door crease
    sill_sharp: Curve   # its sharpness; 0 leaves the lower door plain
    bonnet_lift: Curve  # height of the bonnet above the wings, m
    ridge: Curve        # height of the ridge along the bonnet's middle, m


@dataclass(frozen=True)
class Zones:
    """Stations bounding the material regions of the shell."""

    windscreen: tuple[float, float]
    rear_glass: tuple[float, float] | None
    cowl: tuple[float, float]                       # black cowl panel below the windscreen
    side_windows: tuple[tuple[float, float], ...]
    fixed_ahead: int                                # of them ahead of the front door
    doors: tuple[tuple[str, float], ...]            # each side door, front first: where it ends
    black_pillars: tuple[tuple[float, float], ...]  # pillars clad in black trim
    sunroof: tuple[float, float] | None
    bumper_front: float                             # front bumper ends at this station
    bumper_rear: float                              # rear bumper starts here
    bumper: str                                     # painted | strip | strip_side | black | chrome
    clad: bool = False                              # black plastic along the foot of the sides and the bumpers
    door_from: float | None = None                  # where the front door starts, if not at the wheel arch

    @property
    def carried(self) -> tuple[str | None, ...]:
        """Of each side window, the door it is in, or None where it is fixed to the body."""
        doors = [name for name, _ in self.doors]
        behind = len(self.side_windows) - self.fixed_ahead
        return (*[None] * self.fixed_ahead, *doors[:behind], *[None] * (behind - len(doors)))

    @property
    def quarter(self) -> bool:
        """A small window stands behind the last door, on the pillar."""
        return self.doors[-1][0] != "sliding" and self.carried[-1] is None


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
    shelf: Curve        # side glass base inboard of the widest body line vs y
    rake: Curve         # how far the rows above the glass slide forward vs y
    screen_bow: Curve   # how far the middle of the top surface stands ahead of its edge vs y
    creases: Creases
    cabin: Curve        # 1 where the glasshouse stands on the shoulder, 0 where there is none
    rail: Curve         # body strip between side glass and roof edge, m (height) vs y
    edge: float         # width of the turn from the roof to the side, m
    wing: float         # the turn from the bonnet or the boot to the side: 1 round, 4 crisp
    barrel: float       # how far the side curves in towards the sill and the beltline, m
    line: Curve         # A-pillar width on the top surface; on the bonnet, wing width vs y
    front: End
    rear: End
    zones: Zones
    stations: tuple[float, ...]     # stations that must exist (zone bounds)
    soft_stations: tuple[float, ...] = ()   # wanted where the shape turns, room allowing
    spacing: float = 0.1            # target station spacing between the ends


# ---------- cross-section --------------------------------------------------

def _crease_pair(corner: tuple[float, float], below: tuple[float, float],
                 above: tuple[float, float], sharp: float) -> list[tuple[float, float]]:
    """The two points that straddle a crease's corner, on the lines to its neighbours."""
    half = CREASE_HALF[0] + (CREASE_HALF[1] - CREASE_HALF[0]) * sharp
    out = []
    for q in (below, above):
        t = min(0.45, half / math.dist(corner, q))
        out.append((corner[0] + (q[0] - corner[0]) * t, corner[1] + (q[1] - corner[1]) * t))
    return out


def half_section(lay: Layout, y: float) -> list[tuple[float, float]]:
    """The ROWS (x, z) points of the half cross-section at y, before end rounding."""
    cs = lay.creases
    zf = lay.floor.at(y)
    w = lay.half_width.at(y)
    zt = lay.top.at(y)
    zb = min(lay.belt.at(y), zt - SHOULDER - 0.02)

    # the side, floor to beltline
    zs = zb - 0.03
    zc = min(cs.shoulder.at(y), zs - 0.05)
    zw = min(max(lay.z_wide, zf + 0.24), zc - UNDERCUT - 0.03)
    zbt = min(max(lay.z_bumper[1], zf + 0.2), zw - 0.03)
    zbb = min(max(lay.z_bumper[0], zf + 0.15), zbt - 0.05)
    zl = min(max(cs.sill.at(y), zf + 0.09), zbb - 0.03)
    sharp, low = cs.sharp.at(y), cs.sill_sharp.at(y)
    hollow = cs.undercut * sharp

    def curved(z: float) -> float:
        """How far the side stands in at height z."""
        return lay.barrel * ((z - zw) / (zs - zw if z > zw else zw - zf)) ** 2
    short = 0.004 + 0.5 * hollow
    w += min(short, curved(zc))         # so that one row or the other is as wide as the car
    x_wide = w - short
    x_shoulder = w - 0.008 - cs.turn * sharp * (zs - zc) - curved(zs)
    under = (w - 0.001 - hollow - curved(zc - UNDERCUT), zc - UNDERCUT)
    side = (x_shoulder, zs)
    crease = _crease_pair((w - curved(zc), zc), under, side, sharp)
    sill = (w - 0.035 - 0.015 * low - curved(zf + 0.05), zf + 0.05)
    moulding = (w - 0.014 - 0.004 * low - curved(zbb), zbb)
    door = _crease_pair((w - 0.022 + 0.018 * low - curved(zl), zl), sill, moulding, low)

    # the glasshouse; where there is none its rows close up into the shoulder
    x_belt = min(w - lay.shelf.at(y), x_shoulder - 0.03)
    ze = smoothmax(zb + SHOULDER, zt - lay.crown.at(y), 0.03)
    xc = x_belt - (ze - zb) * lay.tumble       # where the glass meets the top surface
    # half the side stays glass, or under a high roof as much as a low one leaves
    rail = softmin(lay.rail.at(y), max(0.5 * (ze - zb), ze - zb - 0.55), 0.02)
    z_glass = ze - rail
    x_glass = x_belt - (z_glass - zb) * lay.tumble
    curve = 0.03 * (z_glass - zb)              # side glass is slightly round

    # the top surface: a flat arc; the bonnet rises off the wings, with an optional ridge
    lift, ridge = cs.bonnet_lift.at(y), cs.ridge.at(y)
    x_line = xc - min(lay.line.at(y), 0.4 * xc)
    x_in = x_line - 0.022
    x_up = x_in - BONNET_RAMP

    def top_z(x: float) -> float:
        return ze + (zt - ze) * (1 - (x / xc) ** 2) + \
            lift * min(1.0, max(0.0, (x_line - x) / (x_line - x_up)))

    x_in_edge = xc - lay.edge
    p_in = (x_in_edge, top_z(x_in_edge))
    p_edge = (0.25 * x_glass + 0.5 * xc + 0.25 * x_in_edge,
              0.25 * z_glass + 0.5 * ze + 0.25 * p_in[1])
    upper = [side, (x_belt + 0.012, zb - 0.004), (x_belt, zb),
             (0.5 * (x_belt + x_glass) + curve, 0.5 * (zb + z_glass)), (x_glass, z_glass), p_edge]
    # along the bonnet and the boot there is no cabin: the same rows round the shoulder off
    cabin = smoothstep(0.0, 1.0, lay.cabin.at(y))
    if cabin < 1.0:
        for i, (x, z) in enumerate(upper):
            t = (i + 1) / (len(upper) + 1)
            a, b, c = (1 - t) ** 2, 2 * t * (1 - t) * lay.wing, t * t
            a, b, c = (share / (a + b + c) for share in (a, b, c))
            rx = a * crease[1][0] + b * x_shoulder + c * p_in[0]
            rz = a * crease[1][1] + b * ze + c * p_in[1]
            upper[i] = (rx + (x - rx) * cabin, rz + (z - rz) * cabin)
    xf = w - 0.11 - lay.barrel
    return [
        *((xf * i / J_FLOOR_OUT, zf) for i in range(J_FLOOR_OUT + 1)),     # 0-6 underside
        (w - 0.075 - curved(zf + 0.012), zf + 0.012), sill, *door,                              # 7-10 rocker, sill
        moulding, (w - 0.008 - curved(zbt), zbt), (w - 0.0075 - curved(zbt), zbt + LEDGE), (x_wide, zw),   # 11-14 lower side
        under, *crease, *upper, p_in,      # 15-17 crease; 18-23 belt, side glass, roof edge; 24
        (x_line, top_z(x_line)), (x_in, top_z(x_in)),                      # 25-26 bonnet edge
        (x_up, top_z(x_up)), (0.45 * x_up + 0.04, top_z(0.45 * x_up + 0.04)),  # 27-28 top
        (0.08, top_z(0.08)), (0.0, zt + lift + ridge),                     # 29-30 ridge
    ]


def _end_factor(u: float, radius: float) -> float:
    """1 at the tip (u = 0), 0 at the end of the zone, quarter-circle in between."""
    if u >= radius:
        return 0.0
    s = 1.0 - u / radius
    return 1.0 - math.sqrt(max(0.0, 1.0 - s * s))


def _slide(lay: Layout, s: float, share: float) -> float:
    """Where on the car station `s` lies, for a row that takes `share` of the rake."""
    return s - share * lay.rake.at(s)


def roof_y(lay: Layout, s: float) -> float:
    """Where on the car station `s` lies on the roof and the screens."""
    return _slide(lay, s, 1.0)


def roof_station(rake: Curve, y: float) -> float:
    """The station that lies at `y` on the roof (`roof_y` turned round)."""
    lo, hi = y, y + max(v for _, v in rake.points)
    for _ in range(40):
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if mid - rake.at(mid) < y else (lo, mid)
    return 0.5 * (lo + hi)


def _end_sizes(lay: Layout) -> list[tuple[float, float, float]]:
    """Half-width, floor and top of the section at each end, which the rounding starts from."""
    out = []
    for end in (lay.front, lay.rear):
        sec = half_section(lay, end.y)
        out.append((max(x for x, _ in sec), sec[0][1], sec[-1][1]))
    return out


def _rounded_section(lay: Layout, y: float, sizes: Sequence[tuple[float, float, float]]
                     ) -> list[tuple[float, float, float]]:
    """The half section at y in 3D, with the end rounding, lean and bow applied."""
    pts = half_section(lay, y)
    ends = []
    for end, sign, (w0, zf0, zt0) in ((lay.front, 1.0, sizes[0]), (lay.rear, -1.0, sizes[1])):
        u = (y - end.y) * sign
        f = _end_factor(u, end.radius)
        lean = 1.0 - smoothstep(end.radius, end.radius + 0.6, u)
        bow = 1.0 - smoothstep(0.0, BOW_LENGTH, u)
        if f == 0.0 and lean == 0.0 and bow == 0.0:
            continue
        ax = end.radius / w0
        at = end.drop / max(0.05, zt0 - end.z_ref)
        ab = end.lift / max(0.05, end.z_ref - zf0)
        new = []
        # a bumper stands out square to the rounded corner it wraps, seen from above
        ahead = 1.0 - min(1.0, max(0.0, u) / end.radius)
        proud = end.proud * (1.0 - smoothstep(end.radius, end.radius + BUMPER_FADE, u))
        aside = min(proud, BUMPER_ASIDE)
        for j, (x, z) in enumerate(pts):
            x = x * (1 - f * ax) + aside * BUMPER_ROWS.get(j, 0.0) * math.sqrt(1 - ahead ** 2)
            if z > end.z_ref:
                z = end.z_ref + (z - end.z_ref) * (1 - f * at)
            else:
                z = end.z_ref - (end.z_ref - z) * (1 - f * ab)
            new.append((x, z))
        pts = new
        ends.append((sign, end, lean, end.bow * bow / w0 ** 2, proud * ahead))
    x_edge, screen = pts[J_EDGE][0], lay.screen_bow.at(y)
    res = []
    for j, (x, z) in enumerate(pts):
        yy = y
        if j > J_EDGE:
            yy -= screen * (1 - (x / x_edge) ** 2)
        for sign, end, lean, bow, proud in ends:
            yy += sign * (end.lean * max(0.0, z - end.z_ref) * lean + bow * x * x
                          - proud * BUMPER_ROWS.get(j, 0.0))
        res.append((x, yy, z))
    return res


def station_points(lay: Layout, s: float, sizes: Sequence[tuple[float, float, float]]
                   ) -> list[tuple[float, float, float]]:
    """The half section of station `s` in 3D: at `s` up to the belt, further forward
    above it (`Layout.rake`)."""
    low = _rounded_section(lay, s, sizes)
    if lay.rake.at(s) == 0.0:
        return low
    mid = _rounded_section(lay, _slide(lay, s, 0.5), sizes)
    high = _rounded_section(lay, _slide(lay, s, 1.0), sizes)
    return [*low[:J_BELT + 1], *mid[J_BELT + 1:J_GLASS_TOP], *high[J_GLASS_TOP:]]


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
    for s in (*lay.soft_stations, *regular):    # none so close that a window frame folds over
        if a < s < b and all(abs(s - f) > 0.45 * lay.spacing + LEAN_ROOM * lay.rake.at(f) for f in forced):
            forced.append(s)
    merged = sorted(set(ends) | set(forced))
    out = [merged[0]]
    for s in merged[1:]:
        if s - out[-1] > 0.012:
            out.append(s)
    return out


# ---------- roles ----------------------------------------------------------

def _inside(y: float, span: tuple[float, float] | None) -> bool:
    return span is not None and span[0] < y < span[1]


SHELL_ROLES: dict[str, str] = {"window": "glass", "window_pillar": "trim"}     # what the shell alone has, and what it becomes


def _bumper_role(zones: Zones, j: int) -> str | None:
    """Role of a bumper's faces above row j; None where it is painted."""
    if zones.bumper == "black" and J_FLOOR_OUT <= j <= J_BUMPER_TOP:
        return "trim"
    if zones.bumper == "chrome" and J_FLOOR_OUT <= j <= J_BUMPER_TOP:
        return "chrome" if j > J_SILL else "trim"
    if zones.clad and J_FLOOR_OUT <= j <= J_SILL:
        return "trim"
    return None


def face_role(zones: Zones, j: int, y: float) -> str:
    """Role of the shell face between rows j, j+1 around station y: a material role, or
    "window" (side glass) and "window_pillar" (a black pillar between two), which
    build.py frames together before they become glass and trim."""
    if j < J_FLOOR_OUT:
        return "under"
    if y < zones.bumper_front or y > zones.bumper_rear:
        if bumper := _bumper_role(zones, j):
            return bumper
    elif zones.clad and j <= J_SILL:
        return "trim"
    if J_BELT <= j < J_GLASS_TOP and any(_inside(y, s) for s in zones.side_windows):
        return "window"
    if J_BELT <= j < J_GLASS_TOP and any(_inside(y, s) for s in zones.black_pillars):
        return "window_pillar"
    if j >= J_PILLAR and (_inside(y, zones.windscreen) or _inside(y, zones.rear_glass)):
        return "glass"
    if j > J_PILLAR and _inside(y, zones.sunroof):
        return "glass"
    if j >= J_PILLAR - 1 and _inside(y, zones.cowl):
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


def _cap_grid(ring: Sequence[Vec3], end: End, sign: float) -> list[list[Vec3]]:
    """The points [column][row] that close one end: a Coons patch over the ring, bowed out by
    end.bulge. Its sides are the side rows (ROCKER..EDGE), its bottom and top the underside
    and top rows of both halves. sign: -1 front (faces -Y), +1 rear."""
    lo, hi = SIDE
    m = J_ROCKER                     # bottom and top boundaries have 2m segments
    assert ROWS - 1 - J_EDGE == m      # as many segments above as below
    nu, nv = 2 * m, hi - lo
    sides = [-1] * m + [1] * (m + 1)
    bottom = [ring[_ring_index(abs(m - a), sides[a])] for a in range(nu + 1)]
    top = [ring[_ring_index(ROWS - 1 - abs(m - a), sides[a])] for a in range(nu + 1)]
    left = [ring[_ring_index(lo + b, -1)] for b in range(nv + 1)]
    right = [ring[_ring_index(lo + b, 1)] for b in range(nv + 1)]
    sb, st, tv = _arc_params(bottom), _arc_params(top), _arc_params(right)
    c00, c10, c01, c11 = left[0], right[0], left[-1], right[-1]
    grid = [left]
    for a in range(1, nu):
        B, T = bottom[a], top[a]
        column = [B]
        for b in range(1, nv):
            t = tv[b]
            s = (1 - t) * sb[a] + t * st[a]
            L, R = left[b], right[b]
            p = [(1 - t) * B[i] + t * T[i] + (1 - s) * L[i] + s * R[i]
                 - ((1 - s) * (1 - t) * c00[i] + s * (1 - t) * c10[i]
                    + (1 - s) * t * c01[i] + s * t * c11[i]) for i in range(3)]
            p[1] += sign * end.bulge * math.sin(math.pi * s) * math.sin(math.pi * t) ** 0.5
            column.append(tuple(p))
        grid.append([*column, T])
    return [*grid, right]


def _cap(mb: MeshBuilder, ring: list[int], end: End, sign: float, zones: Zones) -> None:
    """Close one end of the shell with the faces of `_cap_grid`."""
    lo, m = J_ROCKER, J_ROCKER
    points = _cap_grid([mb.verts[i] for i in ring], end, sign)
    nu, nv = len(points) - 1, len(points[0]) - 1
    grid = []
    for a, column in enumerate(points):
        side = -1 if a < m else 1
        if a in (0, nu):
            grid.append([ring[_ring_index(lo + b, side)] for b in range(nv + 1)])
        else:
            grid.append([ring[_ring_index(abs(m - a), side)], *map(mb.vert, column[1:-1]),
                         ring[_ring_index(ROWS - 1 - abs(m - a), side)]])
    for a in range(nu):
        for b in range(nv):
            q = [grid[a][b], grid[a + 1][b], grid[a + 1][b + 1], grid[a][b + 1]]
            mb.face(q if sign < 0 else q[::-1], _bumper_role(zones, lo + b) or "body")


def build_shell(lay: Layout, detail: Detail = FULL, ends: Detail = FULL) -> Mesh:
    """The closed, outward-facing body shell with a material role per face. At a coarser level it is made of points of
    this one (`_coarse_shell`): within `detail`, and the two ends, where the lamps lie, within `ends`."""
    if detail.slack:
        return _coarse_shell(lay, detail, ends)
    ys = stations(lay)
    mb = MeshBuilder()
    rings: list[list[int]] = []
    sizes = _end_sizes(lay)
    for y in ys:
        half = station_points(lay, y, sizes)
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


TOP_ROWS = (J_EDGE + 1, J_PILLAR + 1, ROWS - 1)        # where the roof and the bonnet are looked at for a turn past this:
TURN = math.radians(9)
TURNS = {J_CREASE, J_CREASE + 1}        # the shoulder turns between two rows, and an end over a bumper's ledge: without the
LEDGE_ROWS = {J_BUMPER_TOP, J_BUMPER_TOP + 1, J_BUMPER_TOP + 2}         # row past it, that would bend the light of all the panel over it


def _coarse_shell(lay: Layout, detail: Detail, ends: Detail) -> Mesh:
    """The shell without the stations and the rows that make no difference. The front, the middle and the tail have
    rows of their own, sewn together where they meet; a row or a station where a role changes stays, and
    the stations on either side of a turn of the roof or the bonnet, or its light would bend that of all the face beside it."""
    ys, sizes = stations(lay), _end_sizes(lay)
    sections = [station_points(lay, y, sizes) for y in ys]
    roles = [[face_role(lay.zones, j, 0.5 * (a + b)) for j in range(ROWS - 1)] for a, b in zip(ys, ys[1:])]
    turns = [i for i in range(1, len(roles)) if roles[i] != roles[i - 1]]
    front = next(i for i, y in enumerate(ys) if y >= lay.front.y + lay.front.radius)
    back = max(i for i, y in enumerate(ys) if y <= lay.rear.y - lay.rear.radius)
    last = len(ys) - 1

    def turn(i: int, j: int) -> float:
        p, q, r = (sections[k][j] for k in (i - 1, i, i + 1))
        return math.acos(max(-1.0, min(1.0, dot(norm(sub(q, p)), norm(sub(r, q))))))
    beside = {k for i in range(1, last) if max(turn(i, j) for j in TOP_ROWS) > TURN for k in (i - 1, i, i + 1)}
    blocks = [(0, front, ends), (front, back, detail), (back, last, ends)]
    of: dict[int, set[int]] = {}        # a station that is kept -> its rows
    for low, high, own in blocks:
        ks = [low + k for k in own.kept(sections[low:high + 1], [k - low for k in (*turns, *beside) if low < k < high])]
        parted = {j for i in range(low, high) for j in range(1, ROWS - 1) if roles[i][j] != roles[i][j - 1]}
        rows = own.kept([[sections[k][j] for k in ks] for j in range(ROWS)], parted | set(SIDE) | TURNS | (LEDGE_ROWS if own is ends else set()))
        for k in ks:
            of.setdefault(k, set()).update(rows)
    mb = MeshBuilder()
    rings: dict[int, dict[int, int]] = {}       # station -> place in the full ring -> vertex
    for i in sorted(of):
        rings[i] = {}
        for j in sorted(of[i]):
            x, y, z = sections[i][j]
            rings[i][j] = mb.vert((x, y, z))
            if 0 < j < ROWS - 1:
                rings[i][RING - j] = mb.vert((-x, y, z))
    ks = sorted(of)
    for one, two in zip(ks, ks[1:]):
        for side in (1, -1):
            def line(i: int) -> list[tuple[int, int]]:
                return [(j, rings[i][_ring_index(j, side)]) for j in sorted(of[i])]
            for j, face in _sewn(line(one), line(two)):
                mb.face(face if side > 0 else face[::-1], roles[one][j])
    for i, end, sign in ((0, lay.front, -1.0), (last, lay.rear, 1.0)):
        whole = [sections[i][k] if k < ROWS else (-sections[i][RING - k][0], *sections[i][RING - k][1:]) for k in range(RING)]
        _coarse_cap(mb, _cap_grid(whole, end, sign), rings[i], of[i], sign, lay.zones, ends)
    return mb.mesh()


def _sewn(one: Sequence[tuple[int, int]], two: Sequence[tuple[int, int]]) -> list[tuple[int, list[int]]]:
    """The faces between two lines of (place, vertex) with the same first and last place, each with the place it starts
    at: a quad where both have the same two next to each other, or triangles. Wound from `one` to `two` along the line."""
    out, (i, j) = [], (0, 0)
    while i < len(one) - 1 or j < len(two) - 1:
        at = min(one[i][0], two[j][0])
        a = one[i + 1][0] if i < len(one) - 1 else math.inf
        b = two[j + 1][0] if j < len(two) - 1 else math.inf
        if a == b and one[i][0] == two[j][0]:
            out.append((at, [one[i][1], two[j][1], two[j + 1][1], one[i + 1][1]]))
            i, j = i + 1, j + 1
        elif a < b or a == b and one[i][0] < two[j][0]:
            out.append((one[i][0], [one[i][1], two[j][1], one[i + 1][1]]))
            i += 1
        else:
            out.append((two[j][0], [one[i][1], two[j][1], two[j + 1][1]]))
            j += 1
    return out


def _coarse_cap(mb: MeshBuilder, points: Sequence[Sequence[Vec3]], ring: dict[int, int], rows: set[int], sign: float,
                zones: Zones, detail: Detail) -> None:
    """Close one end of a coarser shell: the columns of `_cap_grid` that make a difference, sewn to the ring."""
    lo, m = J_ROCKER, J_ROCKER
    nu, nv = len(points) - 1, len(points[0]) - 1
    levels = [j - lo for j in sorted(rows) if lo < j < lo + nv]
    columns = detail.kept([[column[b] for b in (0, *levels, nv)] for column in points], (m,))
    inner = {(a, b): mb.vert(points[a][b]) for a in columns[1:-1] for b in levels}

    def side_of(a: int) -> int:
        return -1 if a < m else 1

    def at(a: int, b: int) -> int:
        return ring[_ring_index(lo + b, side_of(a))] if a in (0, nu) else inner[a, b]
    foot = [(a, ring[_ring_index(abs(m - a), side_of(a))]) for a in range(nu + 1) if abs(m - a) in rows]
    head = [(a, ring[_ring_index(ROWS - 1 - abs(m - a), side_of(a))]) for a in range(nu + 1) if ROWS - 1 - abs(m - a) in rows]
    lines = [(0, foot), *((b, [(a, at(a, b)) for a in columns]) for b in levels), (nv, head)]
    for (b, low), (_, high) in zip(lines, lines[1:]):
        for _, face in _sewn(high, low):        # along `a`, seen from ahead
            mb.face(face if sign < 0 else face[::-1], _bumper_role(zones, lo + b) or "body")


# ---------- queries for parts placed on the body ---------------------------

def row_line(lay: Layout, j: int, ys: Sequence[float]) -> list[tuple[float, float, float]]:
    """The points of row `j` at stations `ys`, where the shell has them."""
    sizes = _end_sizes(lay)
    return [station_points(lay, y, sizes)[j] for y in ys]


def station_line(lay: Layout, y: float) -> list[Vec3]:
    """The points of the top surface at station `y`, from the roof's or bonnet's edge to the
    middle, on the left half."""
    return station_points(lay, y, _end_sizes(lay))[J_EDGE:]


def wrap_lines(lay: Layout, front: bool) -> dict[int, list[Vec3]]:
    """The points of each side row round one end of the shell, from the right side's middle
    to the left's: along the body, across the end face and back."""
    sizes, ys = _end_sizes(lay), stations(lay)
    ys = [y for y in ys if y < 0][::-1] if front else [y for y in ys if y > 0]
    sections = [station_points(lay, y, sizes) for y in ys]      # +X, towards the end
    tip = sections[-1]
    ring = [tip[k] if k < ROWS else (-tip[RING - k][0], *tip[RING - k][1:]) for k in range(RING)]
    cap = _cap_grid(ring, lay.front if front else lay.rear, -1.0 if front else 1.0)
    lines = {}
    for j in range(J_ROCKER, J_EDGE + 1):
        left = [section[j] for section in sections]
        across = [column[j - J_ROCKER] for column in cap[1:-1]]
        lines[j] = [*((-x, y, z) for x, y, z in left), *across, *left[::-1]]
    return lines


def glass_columns(lay: Layout, span: tuple[float, float]) -> list[tuple[float, float]]:
    """The columns of faces, each from station to station, that are glass for `span`."""
    ys = stations(lay)
    return [(a, b) for a, b in zip(ys, ys[1:]) if _inside(0.5 * (a + b), span)]


def glass_ends(lay: Layout, span: tuple[float, float]) -> tuple[float, float]:
    """The stations where the shell's glass for `span` starts and ends: those of its faces,
    which in the rounded tail may miss the span's own end by a little."""
    columns = glass_columns(lay, span)
    if not columns:
        raise ValueError(f"the shell has no glass between stations {span}")
    return columns[0][0], columns[-1][1]


_X, _Y, _Z = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)
OTHER_AXES = ((_Y, _Z), (_X, _Z), (_X, _Y))     # the two axes across each


class Surface:
    """The built shell as parts are placed on it: each query casts a ray at the shell, so
    a part follows whatever shape the body takes. A ray that misses raises. Parts stand on level 0's shell at every level, so
    that two that meet do at any mix of levels; the coarser shell under them, near to it (`geometry.SHELL_SLACK`), is `own`."""

    def __init__(self, shell: Mesh, detail: Detail = FULL) -> None:
        self.shell, self.detail, self.skin, self.own = shell, detail, Skin(shell, detail), self

    def at(self, detail: Detail, own: "Surface | None" = None) -> "Surface":
        """The same shell for a part of another `detail`, on a car whose shell is `own`."""
        out = copy.copy(self)
        out.detail, out.own = detail, own or out
        out.skin = self.skin.at(detail, own and own.skin)
        return out

    def face(self, at: Place) -> Face:
        return self.skin.face(at)

    def cast(self, axis: int, a: float, b: float) -> Vec3 | None:
        """Where the ray along `axis`, coming from its positive end, meets the shell; a and b
        are its place on the other two axes, in order."""
        ua, ub = OTHER_AXES[axis]
        origin, direction = [a, b], [0.0, 0.0]
        origin.insert(axis, 9.0)
        direction.insert(axis, -1.0)
        hit = self.skin.near(ua, ub, (a, a, b, b)).cast(tuple(origin), tuple(direction))
        return hit and hit[0]

    def _hit(self, axis: int, a: float, b: float) -> float:
        point = self.cast(axis, a, b)
        if point is None:
            raise ValueError(f"no body at {(a, b)}, looking along axis {axis}")
        return point[axis]

    def top(self, x: float, y: float) -> float:
        """Height of the body at (x, y), seen from above."""
        return self._hit(2, x, y)

    def side(self, y: float, z: float) -> float:
        """Half-width of the body at (y, z), seen from the side."""
        return self._hit(0, y, z)

    def nose(self, x: float, z: float) -> float:
        """The y of the body's front face at (x, z), seen from ahead."""
        hit = self.skin.near((1.0, 0.0, 0.0), (0.0, 0.0, 1.0), (x, x, z, z)).cast(
            (x, -9.0, z), (0.0, 1.0, 0.0))
        if hit is None:
            raise ValueError(f"no body at ({x}, {z}), looking from ahead")
        return hit[0][1]

    def tail(self, x: float, z: float) -> float:
        """The y of the body's rear face at (x, z), seen from behind."""
        return self._hit(1, x, z)
