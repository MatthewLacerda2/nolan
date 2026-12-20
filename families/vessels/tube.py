"""A tube swept along a path in the XZ plane: a cup's handle. Pure Python, no bpy.

The family's own helper until a second family needs one (then it moves to `core/`).
The path is a list of (x, z) points at y = 0; the section is an ellipse (or, with
`squareness` above 2, a rounded rectangle) of half-sizes `a` in the path's plane and
`b` along Y, so a planar path never twists. Both ends are closed by a flat cap, which
the boolean union with the body swallows.
"""
import math
from collections.abc import Sequence
from dataclasses import dataclass

XZ = tuple[float, float]


@dataclass(frozen=True)
class Tube:
    """A closed tube as plain data, like `core.revolve.Solid`: outward faces, per-face
    corner UVs in metres (U around the section, V along the path)."""
    verts: tuple[tuple[float, float, float], ...]
    faces: tuple[tuple[int, ...], ...]
    uvs: tuple[tuple[XZ, ...], ...]

    @property
    def triangles(self) -> int:
        return sum(len(f) - 2 for f in self.faces)


def rounded_path(corners: Sequence[XZ], radii: Sequence[float],
                 step: float = math.radians(15)) -> list[XZ]:
    """The polyline through `corners` with each inner corner replaced by a circular arc
    of its radius (radii[i] for corners[i + 1]), shrunk to fit half of each segment."""
    out = [corners[0]]
    for i in range(1, len(corners) - 1):
        a, b, c = corners[i - 1], corners[i], corners[i + 1]
        u = _unit((a[0] - b[0], a[1] - b[1]))
        v = _unit((c[0] - b[0], c[1] - b[1]))
        half = math.acos(max(-1.0, min(1.0, u[0] * v[0] + u[1] * v[1]))) / 2
        turn = math.pi - 2 * half
        if turn < 1e-6:
            out.append(b)
            continue
        tangent = min(radii[i - 1] / math.tan(half), math.dist(a, b) / 2, math.dist(b, c) / 2)
        radius = tangent * math.tan(half)
        bis = _unit((u[0] + v[0], u[1] + v[1]))
        centre = (b[0] + bis[0] * radius / math.sin(half), b[1] + bis[1] * radius / math.sin(half))
        p0 = (b[0] + u[0] * tangent, b[1] + u[1] * tangent)
        p1 = (b[0] + v[0] * tangent, b[1] + v[1] * tangent)
        a0 = math.atan2(p0[1] - centre[1], p0[0] - centre[0])
        a1 = math.atan2(p1[1] - centre[1], p1[0] - centre[0])
        sweep = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
        n = max(1, math.ceil(turn / step))
        out.extend((centre[0] + radius * math.cos(a0 + sweep * k / n),
                    centre[1] + radius * math.sin(a0 + sweep * k / n)) for k in range(n + 1))
    out.append(corners[-1])
    return out


def bezier(p0: XZ, p1: XZ, p2: XZ, p3: XZ, steps: int = 16) -> list[XZ]:
    """Points of the cubic Bezier curve from p0 to p3 with controls p1 and p2, ends
    included: it leaves p0 toward p1 and arrives at p3 from p2."""
    out = []
    for k in range(steps + 1):
        t = k / steps
        w = ((1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t ** 3)
        out.append((sum(wi * p[0] for wi, p in zip(w, (p0, p1, p2, p3))),
                    sum(wi * p[1] for wi, p in zip(w, (p0, p1, p2, p3)))))
    return out


def resample(path: Sequence[XZ], spacing: float) -> list[XZ]:
    """`path` as points evenly spaced along its length, ends kept."""
    walk = [0.0]
    for p, q in zip(path, path[1:]):
        walk.append(walk[-1] + math.dist(p, q))
    n = max(2, round(walk[-1] / spacing) + 1)
    out, seg = [], 0
    for k in range(n):
        d = walk[-1] * k / (n - 1)
        while seg < len(path) - 2 and walk[seg + 1] < d:
            seg += 1
        span = walk[seg + 1] - walk[seg]
        t = 0.0 if span <= 0 else (d - walk[seg]) / span
        p, q = path[seg], path[seg + 1]
        out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
    return out


def length(path: Sequence[XZ]) -> float:
    return sum(math.dist(p, q) for p, q in zip(path, path[1:]))


def sweep(path: Sequence[XZ], a: float, b: float, sides: int = 12, squareness: float = 2.0,
          flare: float = 0.0, flare_length: float = 0.01) -> Tube:
    """The closed tube of half-sizes (a, b) along `path`. Within `flare_length` of
    either end the section grows, ever faster, to (1 + flare) times at the end: the
    handle spreads into the body like a trumpet's bell, as a moulded one does."""
    n = len(path)
    walk = [0.0]
    for p, q in zip(path, path[1:]):
        walk.append(walk[-1] + math.dist(p, q))
    total = walk[-1]
    ring = []
    for k in range(sides):
        phi = 2 * math.pi * k / sides
        c, s = math.cos(phi), math.sin(phi)
        e = 2.0 / squareness
        ring.append((math.copysign(abs(c) ** e, c), math.copysign(abs(s) ** e, s)))
    verts: list[tuple[float, float, float]] = []
    for i, p in enumerate(path):
        prev, nxt = path[max(0, i - 1)], path[min(n - 1, i + 1)]
        tx, tz = _unit((nxt[0] - prev[0], nxt[1] - prev[1]))
        nx, nz = -tz, tx                      # in the path's plane; Y is the other axis
        end = min(walk[i], total - walk[i])
        t = max(0.0, 1.0 - end / flare_length) if flare_length > 0 else 0.0
        grow = 1.0 + flare * t * t       # a trumpet: steepest where it meets the body
        for c, s in ring:
            verts.append((p[0] + a * grow * c * nx, b * grow * s, p[1] + a * grow * c * nz))

    def v(i: int, k: int) -> int:
        return i * sides + k % sides

    perimeter = math.pi * (a + b)
    faces: list[tuple[int, ...]] = []
    uvs: list[tuple[XZ, ...]] = []
    for i in range(n - 1):
        for k in range(sides):
            faces.append((v(i, k), v(i + 1, k), v(i + 1, k + 1), v(i, k + 1)))
            u0, u1 = perimeter * k / sides, perimeter * (k + 1) / sides
            uvs.append(((u0, walk[i]), (u0, walk[i + 1]), (u1, walk[i + 1]), (u1, walk[i])))
    for cap in (tuple(v(0, k) for k in range(sides)),
                tuple(v(n - 1, k) for k in reversed(range(sides)))):
        faces.append(cap)
        uvs.append(tuple((verts[j][0], verts[j][2]) for j in cap))
    return Tube(tuple(verts), tuple(faces), tuple(uvs))


def _unit(d: XZ) -> XZ:
    n = math.hypot(d[0], d[1])
    if n < 1e-12:
        raise ValueError("tube: two path points coincide")
    return (d[0] / n, d[1] / n)
