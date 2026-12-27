"""The lines and outlines that parts follow. Pure Python."""
import math
from collections.abc import Sequence

from core.mesh import Vec2, Vec3, add, dot, lerp, norm, scale, sub

Profile = tuple[tuple[float, float], ...]


def bent(points: Sequence[Vec3], radius: float, steps: int = 6) -> tuple[Vec3, ...]:
    """A line with its corners rounded to `radius`, as a tube or a steamed rod is bent; less where a side
    is too short for it."""
    out = [points[0]]
    for k in range(1, len(points) - 1):
        a, b, c = points[k - 1], points[k], points[k + 1]
        to_a, to_c = norm(sub(a, b)), norm(sub(c, b))
        half = math.acos(max(-1.0, min(1.0, dot(to_a, to_c)))) / 2      # between the two sides
        if half > math.pi / 2 - 0.01:
            out.append(b)
            continue
        cut = min(radius / math.tan(half), 0.48 * math.dist(a, b), 0.48 * math.dist(b, c))
        centre = add(b, scale(norm(add(to_a, to_c)), cut / math.cos(half)))
        start, end = add(b, scale(to_a, cut)), add(b, scale(to_c, cut))
        turn = math.pi - 2 * half
        n = max(2, math.ceil(steps * turn / (math.pi / 2)))
        one, two = sub(start, centre), sub(end, centre)
        for i in range(n + 1):
            t = i / n
            out.append(add(centre, scale(add(scale(one, math.sin((1 - t) * turn)), scale(two, math.sin(t * turn))),
                                         1.0 / math.sin(turn))))
    return (*out, points[-1])


def curved(points: Sequence[Vec3], steps: int = 6) -> tuple[Vec3, ...]:
    """A smooth line through some points (Catmull-Rom)."""
    padded = [add(points[0], sub(points[0], points[1])), *points, add(points[-1], sub(points[-1], points[-2]))]
    out = []
    for a, b, c, d in zip(padded, padded[1:], padded[2:], padded[3:]):
        for i in range(steps):
            t = i / steps
            out.append(tuple(0.5 * (2 * q + (r - p) * t + (2 * p - 5 * q + 4 * r - s) * t * t
                                    + (3 * q - p - 3 * r + s) * t ** 3) for p, q, r, s in zip(a, b, c, d)))
    return (*out, points[-1])


def along(start: Vec3, end: Vec3, profile: Profile) -> tuple[tuple[Vec3, ...], tuple[float, ...]]:
    """A straight line and its sizes, from a profile of (share of the way, size); softly between two that
    are far apart."""
    shares, sizes = [], []
    for (t0, s0), (t1, s1) in zip(profile, profile[1:]):
        soft = 4 if t1 - t0 > 0.05 and abs(s1 - s0) > 0.04 else 1
        for k in range(soft):
            t = k / soft
            shares.append(t0 + (t1 - t0) * t)
            sizes.append(s0 + (s1 - s0) * t * t * (3 - 2 * t))
    shares.append(profile[-1][0])
    sizes.append(profile[-1][1])
    return tuple(lerp(start, end, t) for t in shares), tuple(sizes)


def at_height(path: Sequence[Vec3], z: float) -> Vec3:
    """Where a line that rises passes a height."""
    for p, q in zip(path, path[1:]):
        if min(p[2], q[2]) <= z <= max(p[2], q[2]) and abs(p[2] - q[2]) > 1e-9:
            return lerp(p, q, (z - p[2]) / (q[2] - p[2]))
    raise ValueError(f"the line from {path[0]} to {path[-1]} does not pass z = {z}")


def toward(a: Vec3, b: Vec3, distance: float) -> Vec3:
    """The point `distance` from a on the way to b."""
    return add(a, scale(norm(sub(b, a)), distance))


def oval(width: float, depth: float, squareness: float, narrower: float = 0.0, count: int = 48) -> tuple[Vec2, ...]:
    """A seat's outline between round (2) and square; its back `narrower` than its front by that share."""
    out, e = [], 2.0 / squareness
    for k in range(count):
        a = 2 * math.pi * k / count
        u = math.copysign(abs(math.cos(a)) ** e, math.cos(a))
        v = math.copysign(abs(math.sin(a)) ** e, math.sin(a))
        out.append((width / 2 * u * (1.0 - narrower * (v + 1) / 2), depth / 2 * v))
    return tuple(out)


def rounded(corners: Sequence[Vec2], radii: Sequence[float], longest: float = 0.06) -> tuple[Vec2, ...]:
    """An outline with its corners rounded, and its long sides cut so that they can follow a curve."""
    n, out = len(corners), []
    for k, b in enumerate(corners):
        a, c = corners[k - 1], corners[(k + 1) % n]
        if radii[k] <= 0:
            out.append(b)
            continue
        arc = bent([(*a, 0.0), (*b, 0.0), (*c, 0.0)], radii[k], 4)[1:-1]
        out += [(x, y) for x, y, _ in arc]
    fine = []
    for p, q in zip(out, (*out[1:], out[0])):
        steps = max(1, math.ceil(math.dist(p, q) / longest))
        fine += [(p[0] + (q[0] - p[0]) * i / steps, p[1] + (q[1] - p[1]) * i / steps) for i in range(steps)]
    return tuple(fine)


def banded(outline: Sequence[Vec2], low: float, high: float) -> tuple[Vec2, ...]:
    """What of an outline without hollows lies between two values of its second coordinate."""
    for keep, at in ((1, low), (-1, high)):
        out = []
        for p, q in zip(outline, (*outline[1:], outline[0])):
            one, two = keep * (p[1] - at), keep * (q[1] - at)
            if one >= 0:
                out.append(p)
            if one * two < 0:
                out.append((p[0] + (q[0] - p[0]) * one / (one - two), at))
        outline = out
    return tuple(outline)


def spaced(outline: Sequence[Vec2], least: float) -> tuple[Vec2, ...]:
    """An outline without the points that stand too close to the one before for an edge to be rounded there."""
    out = [outline[0]]
    for p in outline[1:]:
        if min(math.dist(p, out[-1]), math.dist(p, out[0])) > least:
            out.append(p)
    return tuple(out)


def reach_at(outline: Sequence[Vec2], y: float) -> float:
    """How far out along +x an outline goes at some y."""
    xs = [p[0] + (q[0] - p[0]) * (y - p[1]) / (q[1] - p[1])
          for p, q in zip(outline, (*outline[1:], outline[0])) if (p[1] > y) != (q[1] > y)]
    return max(xs, default=0.0)
