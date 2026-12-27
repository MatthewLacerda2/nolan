"""A handle of a cup or a jug: the line it follows, on +X, and the rings of its surface. Pure Python, no bpy.

Its section is square to the line and the same size all along it, so it neither pinches nor
flattens in a bend. Near the wall it spreads, ever faster, as a moulded handle runs into its
vessel, more at the top, which carries the weight; the last of it is a fillet, level with the wall
where it ends on it. `join.py` stitches those ends into the body.
"""
import math
from dataclasses import dataclass

from core.mesh import FULL, Detail, Vec3, ellipse

from .path import bezier, rounded_path, spaced
from .profile import Line
from .relief import smooth
from .spec import VesselSpec
from .structure import seeded_by

SIDES: int = 16                     # around the section
RING: float = 0.0045                # the most between two rings on a straight, m
RING_TURN: float = math.radians(10)     # and the most the line turns between two
FLARE: float = 3.2                  # how far from the wall the section spreads, in half thicknesses
SPREAD: tuple[tuple[float, float], tuple[float, float]] = ((0.75, 0.4), (0.4, 0.25))
#                                     by how much at the wall, in height and width: top, bottom
FILLET: float = 0.7                 # its radius, in half thicknesses
FILLET_STEPS: int = 4
APRON: float = 0.0009               # a last ring lies on the wall this far round the fillet, m
JOIN_GAP: float = 0.0015            # and the body's rows leave this much round that, m
LEAN: float = math.radians(12)
BEND: float = 1.6                   # the line bends no tighter than this many half thicknesses
SLENDER: float = 1.1                # how much wider than high half of a round handle curves; its tip pinches else
ROOM: float = 1.01                  # the least opening is passed by this, as the wall's points still move a little
ROOMIER: int = 16                   # steps in which a handle grows wider and thinner, for the fingers
SHRINK: tuple[float, ...] = (1.0, 0.9, 0.8, 0.7, 0.6, 0.5, 0.4, 0.3, 0.2, 0.1, 0.0)     # sizes tried over a saucer, largest first

RZ = tuple[float, float]
Range = tuple[float, float]


@dataclass(frozen=True)
class Handle:
    path: tuple[RZ, ...]    # (x, z) at y = 0, the centre line, from wall to wall
    top_z: float            # where the handle meets the wall
    bottom_z: float
    reach: float            # its outermost x
    section: tuple[float, float]    # thickness in the path's plane, width along Y
    squareness: float       # of the section: 2 an ellipse, more a rounded rectangle
    wall: Line              # the wall it stands on, foot to rim

    def ends(self) -> list[tuple[int, float]]:
        """Of each point of the line, which end is nearer (0 the top one, 1 the bottom one) and how
        far off it is along the line."""
        walk = [0.0]
        for p, q in zip(self.path, self.path[1:]):
            walk.append(walk[-1] + math.dist(p, q))
        return [(0, w) if w < walk[-1] / 2 else (1, walk[-1] - w) for w in walk]

    def rings(self, detail: Detail = FULL) -> list[list[Vec3]]:
        """The rings of its surface, from the wall at the top to the wall at the bottom, each
        anticlockwise seen from the next. The first and the last lie on the wall."""
        path, a = self.path, self.section[0] / 2
        section = ellipse(a, self.section[1] / 2, SIDES, detail, self.squareness)
        fillet, rings, near = FILLET * a, [], self.ends()
        for i, ((x, z), (end, off)) in enumerate(zip(path, near)):
            before, after = path[max(0, i - 1)], path[min(len(path) - 1, i + 1)]
            tx, tz = after[0] - before[0], after[1] - before[1]
            n = math.hypot(tx, tz)
            nx, nz = tz / n, -tx / n        # square to the line, toward the hole
            t = max(0.0, 1.0 - off / (FLARE * a))
            more = fillet - math.sqrt(fillet ** 2 - max(0.0, fillet - off) ** 2)
            ring = []
            for u, v in section:
                u, v = u * (1 + SPREAD[end][0] * t ** 3), v * (1 + SPREAD[end][1] * t ** 3)
                far = math.hypot(u, v)
                u, v = u * (1 + more / far), v * (1 + more / far)
                ring.append((x + nx * u, v, z + nz * u))
            rings.append(ring)
        # each point near an end moves along X by what the wall leans at its own height, all of it in
        # the fillet and less and less after, to nothing where the section no longer spreads
        ends = ([p[0] for p in rings[0]], [p[0] for p in rings[-1]])
        for i, (end, off) in enumerate(near):
            if off < FLARE * a:
                share = 1 - smooth((off - fillet) / ((FLARE - FILLET) * a))
                rings[i] = [(x + share * (w[0] - x0), y, z)
                            for (x, y, z), w, x0 in zip(rings[i], self._on_wall(rings[i]), ends[end])]
        aprons = []
        for ring in (rings[0], rings[-1]):
            z0 = (min(p[2] for p in ring) + max(p[2] for p in ring)) / 2
            aprons.append(self._on_wall([(x, y * (1 + APRON / math.hypot(y, z - z0)),
                                          z0 + (z - z0) * (1 + APRON / math.hypot(y, z - z0))) for x, y, z in ring]))
        return [aprons[0], *rings, aprons[1]]

    def _on_wall(self, ring: list[Vec3]) -> list[Vec3]:
        """The points moved along X onto the wall."""
        return [(math.sqrt(self.wall.at(z) ** 2 - y * y), y, z) for _, y, z in ring]

    def deepest(self, rings: list[list[Vec3]]) -> float:
        """How far behind the wall's face the deepest point lies where `rings` spread into it, m."""
        spread = FLARE * self.section[0] / 2
        return max(self.wall.at(z) - math.hypot(x, y)
                   for ring, (_, off) in zip(rings[1:-1], self.ends()) if off < spread for x, y, z in ring)

    def least_facing(self, rings: list[list[Vec3]]) -> float:
        """How far the surface faces out where it does so least of where `rings` spread into the wall, 1
        for straight out and under 0 where it folds: out from the handle's own line, or from the wall, whose face its fillet starts on."""
        least, rings, near, spread = 1.0, rings[1:-1], self.ends(), FLARE * self.section[0] / 2
        for i, (one, two) in enumerate(zip(rings, rings[1:])):
            if min(near[i][1], near[i + 1][1]) >= spread:
                continue
            (x0, z0), (x1, z1) = self.path[i], self.path[i + 1]
            x, z = (x0 + x1) / 2, (z0 + z1) / 2
            for k in range(len(one)):
                p, q, r, s = one[k - 1], one[k], two[k], two[k - 1]
                ax, ay, az, bx, by, bz = r[0] - p[0], r[1] - p[1], r[2] - p[2], s[0] - q[0], s[1] - q[1], s[2] - q[2]
                nx, ny, nz = ay * bz - az * by, az * bx - ax * bz, ax * by - ay * bx
                n = math.sqrt(nx * nx + ny * ny + nz * nz)
                ux, uy, uz = (p[0] + r[0]) / 2 - x, (p[1] + r[1]) / 2, (p[2] + r[2]) / 2 - z
                along = (ux * (x1 - x0) + uz * (z1 - z0)) / ((x1 - x0) ** 2 + (z1 - z0) ** 2)
                ux, uz = ux - along * (x1 - x0), uz - along * (z1 - z0)
                facing = (nx * ux + ny * uy + nz * uz) / n / math.sqrt(ux * ux + uy * uy + uz * uz)
                if facing < least:
                    lean = _slope(self.wall, p[2])
                    wx, wy = p[0] / math.hypot(p[0], p[1]), p[1] / math.hypot(p[0], p[1])
                    least = min(least, max(facing, (nx * wx + ny * wy - nz * lean) / n / math.sqrt(1 + lean * lean)))
        return least

    def joints(self) -> tuple[tuple[float, float], tuple[float, float]]:
        """The heights between which each end takes the wall: the top one's, the bottom one's."""
        half_t, half_b = (_joint_half(self.section[0] / 2, end) for end in (0, 1))
        return ((self.top_z - half_t, self.top_z + half_t), (self.bottom_z - half_b, self.bottom_z + half_b))


def _joint_half(a: float, end: int) -> float:
    return a * (1 + SPREAD[end][0] + FILLET) + APRON + JOIN_GAP


def _slope(wall: Line, z: float) -> float:
    """How fast the wall widens with height at z."""
    return (wall.at(z + 1e-3) - wall.at(z - 1e-3)) / 2e-3


@dataclass(frozen=True)
class Held:
    """What a handle is planned for: the wall it stands on, and what its vessel asks of it."""
    wall: Line
    height: float           # the vessel's
    clear: Range            # the heights its ends may take the wall between
    radius: float           # what it stands out past: a cup's rim, a jug's belly
    half: Range             # half its thickness, m
    past: Range             # how far it stands out past `radius`, m
    span: Range             # the least and the most of that / twice `radius`, on real ones
    room: float             # the least room for fingers, m2
    section: float = 1.0    # its material's share of that thickness
    under: float = 0.17     # its top joint is this far under the wall's end / the wall's height
    low: Range = (0.2, 0.3)     # and its bottom one this high / the vessel's height


def plan_handle(style: str, held: Held, spec: VesselSpec, lowest: float = 0.0,
                shrink: float = 1.0, roomier: int = 0) -> Handle | None:
    """The handle's path on +X, its bottom attachment at or above `lowest`, its section and
    height times `shrink` (`fit_above` shrinks it to stand clear of a saucer). It is planned
    again, a step `roomier` each time, until the fingers fit and no bend pinches it."""
    if style == "none":
        return None
    grip, wall, across = seeded_by(spec)("handle"), held.wall, 2 * held.radius
    foot_z, end_z = wall.points[0][1], wall.points[-1][1]
    a = grip.draw(held.half) * held.section * (0.5 + 0.5 * shrink) * (1 - 0.035 * roomier)
    a = min(a, (held.clear[1] - held.clear[0] - 0.0048) / 10.4)     # a low cup has room for a thin one
    b = a * grip.draw((1.25, 1.6))
    past = grip.draw(held.past)
    least, most = held.span
    past = min(max(past * (1 + 0.03 * roomier), 1.02 * least * across), 0.98 * most * across)
    far = held.radius + past - a        # the line's outermost x
    half_t, half_b = _joint_half(a, 0), _joint_half(a, 1)
    least_tall = max(5.7 * a, half_t + half_b)
    top = min(max(end_z - held.under * (end_z - foot_z), held.clear[0] + half_b + least_tall),
              held.clear[1] - half_t)
    arm = far - a - wall.at(top)    # the room for a finger, across
    if style == "loop":                  # a ring for one finger, or two
        tall = shrink * grip.draw((1.05, 1.3)) * (arm + a)
    else:
        tall = top - held.height * grip.draw(held.low)
    fill = 0.58 if style in ("loop", "ear") else 0.74        # of the hole, of the box round it
    tall = max(tall, 1.08 * held.room / (fill * arm) + 2 * a, least_tall)
    bottom = min(max(top - tall, lowest, held.clear[0] + half_b), top - least_tall)
    (pt, nt), (pb, nb) = (_surface(wall, z, (top - bottom) / (16 * arm)) for z in (top, bottom))
    if style in ("d", "angular"):
        kt, kb = (far, top), (far, bottom)      # level arms, and a bar between them
        if style == "angular":
            kb = (far - past * grip.draw((0.12, 0.28)), kb[1])
            radius = max(2.1 * a, 0.17 * past)
        else:
            radius = max(2.3 * a, min(0.45 * past, 0.3 * (kt[1] - kb[1])))
        path = rounded_path([(pt[0], top), kt, kb, (pb[0], bottom)], [radius, radius], math.radians(4))
    else:
        # two cubic Beziers meeting at the outermost point, where the handle runs
        # straight down; each leaves the wall between square to it and level
        tall = top - bottom
        if style == "loop":
            mid_z, k_top, k_bottom = (top + bottom) / 2, 0.72, 0.72
        else:                       # ear: widest high up, narrowing to the bottom
            mid_z, k_top, k_bottom = top - max(tall * grip.draw((0.34, 0.45)), min(2.6 * a, tall / 2)), 0.68, 0.5
        mid = (far, mid_z)
        halves = []
        for (p, n), k in (((pt, nt), k_top), ((pb, nb), k_bottom)):
            wide = far - p[0]
            rise, closer = abs(p[1] - mid_z), -n[1] if p[1] > mid_z else n[1]
            run = max(0.0, (wide - SLENDER * rise) / (1 - SLENDER * closer))     # a longer arm starts straight
            q, k, up = _along(p, n, run), 0.5523 if run else k, 0.5523 if run else 0.6
            halves.append([p] * (run > 0) + bezier(q, _along(q, n, k * (wide - run)), (far, mid_z + up * (q[1] - mid_z)), mid, 40))
        path = [*halves[0], *halves[1][-2::-1]]
    close = FILLET * a / FILLET_STEPS
    path = spaced(path, RING_TURN, ((FILLET * a, close), (FLARE * a, 2.5 * close), (math.inf, RING)))
    handle = Handle(tuple(path), round(top, 6), round(bottom, 6), max(p[0] for p in path) + a, (2 * a, 2 * b),
                    3.2 if style == "angular" else 2.3 if style == "d" else 2.0, wall)
    if roomier < ROOMIER and (opening(handle) < ROOM * held.room or tightest_bend(path) < BEND * a):
        return plan_handle(style, held, spec, lowest, shrink, roomier + 1)
    return handle


def _along(p: RZ, n: RZ, d: float) -> RZ:
    return p[0] + n[0] * d, p[1] + n[1] * d


def _surface(wall: Line, z: float, most: float) -> tuple[RZ, RZ]:
    """The outer wall's point at height z, and which way a round handle leaves it: half as steeply
    as the wall leans, and never steeper than LEAN or `most` radians."""
    most = min(LEAN, most)
    lean = min(most, max(-most, -math.atan(_slope(wall, z)) / 2))
    return (wall.at(z), z), (math.cos(lean), math.sin(lean))


def tightest_bend(path) -> float:
    """The smallest radius the line turns with, in metres."""
    best = math.inf
    for p, q, r in zip(path, path[1:], path[2:]):
        ux, uz, wx, wz = q[0] - p[0], q[1] - p[1], r[0] - q[0], r[1] - q[1]
        turn = abs(math.atan2(ux * wz - uz * wx, ux * wx + uz * wz))
        if turn > 1e-6:
            best = min(best, (math.hypot(ux, uz) + math.hypot(wx, wz)) / 2 / turn)
    return best


def opening(handle: Handle) -> float:
    """The room for fingers between the handle and the wall, in m2."""
    a, path = handle.section[0] / 2, handle.path
    inner = []
    for p, q in zip(path, path[1:]):
        n = math.dist(p, q)
        inner.append(((p[0] + q[0]) / 2 + (q[1] - p[1]) / n * a, (p[1] + q[1]) / 2 - (q[0] - p[0]) / n * a))
    inner = [p for p in inner if p[0] > handle.wall.at(p[1])]
    lo, hi = inner[-1][1], inner[0][1]
    wall = [(handle.wall.at(z), z) for z in (lo + (hi - lo) * i / 20 for i in range(21))]
    ring = [*inner, *wall]
    return abs(sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(ring, (*ring[1:], ring[0])))) / 2
