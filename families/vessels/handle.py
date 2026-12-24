"""A cup's handle: the line it follows, on +X, and its solid. Pure Python, no bpy.

Its section is square to the line and the same size all along it, so it neither pinches nor
flattens in a bend; within `flare` of the wall it spreads, ever faster, as a moulded handle runs
into its cup, more at the top, which carries the weight. Its two ends lie inside the wall and
follow its curve, so a thin wall hides them too.
"""
import math
from dataclasses import dataclass, replace

from core.mesh import FULL, Detail, Mesh, Vec3, ellipse, loft

from .body import Body, radius_at
from .kinds import FORMS, MATERIALS
from .path import bezier, rounded_path, spaced
from .ratios import SPANS
from .spec import VesselSpec
from .structure import Variants, seeded_by

SIDES: int = 16                     # around the section
RING: float = 0.0045                # the most between two rings on a straight, m
RING_TURN: float = math.radians(10)     # and the most the line turns between two
FLARE: float = 3.2                  # how far from the wall the section spreads, in half thicknesses
SPREAD: tuple[tuple[float, float], tuple[float, float]] = ((1.1, 0.55), (0.6, 0.35))
#                                     by how much at the wall, in height and width: top, bottom
LEAN: float = math.radians(12)
BEND: float = 1.6                   # the line bends no tighter than this many half thicknesses
SHRINK: tuple[float, ...] = (1.0, 0.9, 0.8, 0.7, 0.6, 0.5)   # sizes tried over a saucer, largest first

RZ = tuple[float, float]


@dataclass(frozen=True)
class Handle:
    path: tuple[RZ, ...]    # (x, z) at y = 0, the centre line, both ends inside the wall
    top_z: float            # where the handle meets the wall
    bottom_z: float
    reach: float            # its outermost x
    section: tuple[float, float]    # thickness in the path's plane, width along Y
    squareness: float       # of the section: 2 an ellipse, more a rounded rectangle
    depth: float            # how far inside the wall's outer face its ends lie
    wall: tuple[RZ, ...]    # the wall it stands on, foot to rim

    def mesh(self, detail: Detail = FULL) -> Mesh:
        """The handle's solid, made on demand (planning needs only the path)."""
        path, a = self.path, self.section[0] / 2
        section = ellipse(a, self.section[1] / 2, SIDES, detail, self.squareness)
        walk = [0.0]
        for p, q in zip(path, path[1:]):
            walk.append(walk[-1] + math.dist(p, q))
        rings: list[list[Vec3]] = []
        spread = []
        for i, (x, z) in enumerate(path):
            before, after = path[max(0, i - 1)], path[min(len(path) - 1, i + 1)]
            tx, tz = after[0] - before[0], after[1] - before[1]
            n = math.hypot(tx, tz)
            nx, nz = tz / n, -tx / n        # square to the line, toward the hole
            end = 0 if walk[i] < walk[-1] / 2 else 1
            near = min(1.0, max(0.0, 1.0 - (min(walk[i], walk[-1] - walk[i]) - self.depth) / (FLARE * a)))
            high, wide = (1.0 + by * near ** 3 for by in SPREAD[end])
            ring = [(x + nx * u * high, v * wide, z + nz * u * high) for u, v in section]
            rings.append(ring)
            spread.append((near, end))
        # each point of an end moves along X onto the wall, and those near it a part of the way
        moves = [self._onto_wall(rings[0]), self._onto_wall(rings[-1])]
        rings = [[(x + near ** 2 * dx, y, z) for (x, y, z), dx in zip(ring, moves[end])]
                 for ring, (near, end) in zip(rings, spread)]
        rings = [self._cap(rings[0]), *rings, self._cap(rings[-1])]
        solid = loft(rings, "outer", fan=True)
        return replace(solid, uvs=self._uvs(solid, rings, section, walk))

    def _onto_wall(self, ring: list[Vec3]) -> list[float]:
        """How far each point lies along X from the wall's face, `depth` inside it."""
        return [math.sqrt((radius_at(self.wall, z) - self.depth) ** 2 - y * y) - x for x, y, z in ring]

    def _cap(self, ring: list[Vec3]) -> list[Vec3]:
        """A ring half as large on the same curved face, so that the end keeps to the wall."""
        x, _, z = (sum(c) / len(ring) for c in zip(*ring))
        r = max(px for px, _, _ in ring)
        bow = lambda y: r - math.sqrt(r * r - y * y)        # noqa: E731
        return [(x + (px - x + bow(py)) / 2 - bow(py / 2), py / 2, z + (pz - z) / 2) for px, py, pz in ring]

    @staticmethod
    def _uvs(solid: Mesh, rings, section, walk) -> tuple:
        """U round the section, V along the line, in metres; the ends, out of sight, seen square."""
        n = len(section)
        around = [0.0]
        for p, q in zip(section, (*section[1:], section[0])):
            around.append(around[-1] + math.dist(p, q))
        along = [walk[0] - 0.002, *walk, walk[-1] + 0.002]
        uvs = [((around[k], v0), (around[k], v1), (around[k + 1], v1), (around[k + 1], v0))
               for v0, v1 in zip(along, along[1:]) for k in range(n)]
        flipped = solid.faces[0][0] != 0        # `loft` turns a solid whose faces point inward
        uvs = [c[::-1] for c in uvs] if flipped else uvs
        return (*uvs, *(tuple((solid.verts[i][1], solid.verts[i][2]) for i in f) for f in solid.faces[len(uvs):]))


def _slope(wall, z: float) -> float:
    """How fast the wall widens with height at z."""
    return (radius_at(wall, z + 1e-3) - radius_at(wall, z - 1e-3)) / 2e-3


def plan_handle(v: Variants, body: Body, spec: VesselSpec, lowest: float = 0.0,
                shrink: float = 1.0, roomier: int = 0) -> Handle | None:
    """The handle's path on +X, its bottom attachment at or above `lowest`, its section and
    height times `shrink` (`fit_above` shrinks it to stand clear of a saucer). It is planned
    again, a step `roomier` each time, until the fingers fit."""
    if v.handle == "none":
        return None
    form, mat = FORMS[v.form], MATERIALS[v.material]
    grip, wall, rim_d = seeded_by(spec)("handle"), body.wall, 2 * body.rim_radius
    a = grip.draw(form.handle_half) * mat.handle_section * (0.5 + 0.5 * shrink)
    b = a * grip.draw((1.25, 1.6))
    past = grip.draw(form.handle_past)
    least, most = SPANS[v.form]["handle past the rim / rim"]
    past = min(max(past * (1 + 0.03 * roomier), 1.02 * least * rim_d), 0.98 * most * rim_d)
    far = body.rim_radius + past - a        # the line's outermost x
    top = wall[-1][1] - max(0.17 * (wall[-1][1] - wall[0][1]), 2.2 * a + 0.003)
    arm = far - a - radius_at(wall, top)    # the room for a finger, across
    if v.handle == "loop":                  # a ring for one finger, or two
        tall = shrink * grip.draw((1.05, 1.3)) * (arm + a)
    else:
        tall = top - body.height * grip.draw((0.2, 0.3))
    fill = 0.58 if v.handle in ("loop", "ear") else 0.74        # of the hole, of the box round it
    tall = max(tall, 1.04 * form.opening / (fill * arm) + 2 * a, 5.2 * a + 0.004)
    bottom = max(top - tall, lowest, wall[0][1] + 2.2 * a + 0.004, body.floor_z * 0.5)
    bottom = min(bottom, top - 5.2 * a)
    depth = min(body.wall_thickness * 0.5, 0.002)
    (pt, nt), (pb, nb) = (_surface(wall, z) for z in (top, bottom))
    if v.handle in ("d", "angular"):
        kt, kb = (far, top), (far, bottom)      # level arms, and a bar between them
        if v.handle == "angular":
            kb = (far - past * grip.draw((0.12, 0.28)), kb[1])
            radius = max(2.1 * a, 0.17 * past)
        else:
            radius = max(2.3 * a, min(0.45 * past, 0.3 * (kt[1] - kb[1])))
        path = rounded_path([(pt[0] - depth, top), kt, kb, (pb[0] - depth, bottom)], [radius, radius], math.radians(4))
    else:
        # two cubic Beziers meeting at the outermost point, where the handle runs
        # straight down; each leaves the wall between square to it and level
        tall = top - bottom
        if v.handle == "loop":
            mid_z, k_top, k_bottom = (top + bottom) / 2, 0.72, 0.72
        else:                       # ear: widest high up, narrowing to the bottom
            mid_z, k_top, k_bottom = top - max(tall * grip.draw((0.34, 0.45)), min(2.4 * a, tall / 2)), 0.68, 0.5
        mid = (far, mid_z)
        first = bezier(pt, _along(pt, nt, k_top * (far - pt[0])),
                       (far, mid_z + 0.6 * (top - mid_z)), mid, 40)
        second = bezier(mid, (far, mid_z - 0.6 * (mid_z - bottom)),
                        _along(pb, nb, k_bottom * (far - pb[0])), pb, 40)
        path = [_along(pt, nt, -depth), *first, *second[1:], _along(pb, nb, -depth)]
    path = spaced(path, RING, RING_TURN, FLARE * a + depth, 0.13 * FLARE * a)
    handle = Handle(tuple(path), round(top, 6), round(bottom, 6), max(p[0] for p in path) + a, (2 * a, 2 * b),
                    3.2 if v.handle == "angular" else 2.3 if v.handle == "d" else 2.0, depth, wall)
    if roomier < 8 and opening(handle) < form.opening:
        return plan_handle(v, body, spec, lowest, shrink, roomier + 1)
    return handle


def _along(p: RZ, n: RZ, d: float) -> RZ:
    return p[0] + n[0] * d, p[1] + n[1] * d


def _surface(wall: tuple[RZ, ...], z: float) -> tuple[RZ, RZ]:
    """The outer wall's point at height z, and which way a round handle leaves it: half as steeply
    as the wall leans, and never steeper than LEAN."""
    lean = min(LEAN, max(-LEAN, -math.atan(_slope(wall, z)) / 2))
    return (radius_at(wall, z), z), (math.cos(lean), math.sin(lean))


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
    inner = [p for p in inner if p[0] > radius_at(handle.wall, p[1])]
    lo, hi = inner[-1][1], inner[0][1]
    wall = [(radius_at(handle.wall, z), z) for z in (lo + (hi - lo) * i / 20 for i in range(21))]
    ring = [*inner, *wall]
    return abs(sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(ring, (*ring[1:], ring[0])))) / 2
