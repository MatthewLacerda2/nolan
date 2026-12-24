"""The line a cup's handle follows: (x, z) points at y = 0. Pure Python, no bpy."""
import math
from collections.abc import Sequence

from .profile import fillet

XZ = tuple[float, float]


def rounded_path(corners: Sequence[XZ], radii: Sequence[float],
                 step: float = math.radians(15)) -> list[XZ]:
    """The polyline through `corners` with each inner corner replaced by a circular arc
    of its radius (radii[i] for corners[i + 1]), shrunk to fit half of each segment."""
    out = [corners[0]]
    for i in range(1, len(corners) - 1):
        a, b, c = corners[i - 1], corners[i], corners[i + 1]
        out.extend(fillet(a, b, c, radii[i - 1], math.dist(a, b) / 2, math.dist(b, c) / 2, step))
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
