"""The line a cup's handle follows: (x, z) points at y = 0. Pure Python, no bpy."""
import math
from collections.abc import Sequence

from .profile import fillet

XZ = tuple[float, float]


def rounded_path(corners: Sequence[XZ], radii: Sequence[float],
                 step: float = math.radians(15)) -> list[XZ]:
    """The polyline through `corners` with each inner corner replaced by a circular arc
    of its radius (radii[i] for corners[i + 1]), shrunk to fit half of each segment, or most of
    one that ends the line."""
    out = [corners[0]]
    for i in range(1, len(corners) - 1):
        a, b, c = corners[i - 1], corners[i], corners[i + 1]
        room_in, room_out = (0.8 if at_end else 0.5 for at_end in (i == 1, i == len(corners) - 2))
        out.extend(fillet(a, b, c, radii[i - 1], room_in * math.dist(a, b), room_out * math.dist(b, c), step))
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


def spaced(path: Sequence[XZ], turn: float, zones: Sequence[tuple[float, float]]) -> list[XZ]:
    """`path`, finely drawn, as points no further apart than their zone says, nor than `turn`
    radians where it bends. A zone is how near an end it reaches and that distance, nearest first."""
    fine = _resample(path, zones[0][1] / 3)
    walk = [0.0]
    for p, q in zip(fine, fine[1:]):
        walk.append(walk[-1] + math.dist(p, q))
    out, last, bent = [fine[0]], 0.0, 0.0
    for i in range(1, len(fine) - 1):
        (px, pz), (qx, qz), (rx, rz) = fine[i - 1:i + 2]
        bent += abs(math.atan2((qx - px) * (rz - qz) - (qz - pz) * (rx - qx),
                               (qx - px) * (rx - qx) + (qz - pz) * (rz - qz)))
        left = walk[-1] - walk[i]
        off = min(walk[i], left)
        apart = next(d for near, d in zones if off <= near * 1.001)
        if left < zones[0][1] / 2:
            break
        if walk[i] - last >= apart * 0.999 or bent >= turn:
            out.append(fine[i])
            last, bent = walk[i], 0.0
    return [*out, fine[-1]]


def _resample(path: Sequence[XZ], spacing: float) -> list[XZ]:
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
