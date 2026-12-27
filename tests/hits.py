"""What lines through a planned piece of furniture meet: `hits_of`, for tests that hold a sidecar against the meshes. Pure Python."""
from bisect import bisect_left, bisect_right
from collections.abc import Iterable
from typing import NamedTuple

from core.mesh import Vec2, dot, face_normal


class Hit(NamedTuple):
    at: float           # along the line
    out: float          # which way the surface looks along it, 1 to -1
    part: str
    role: str


def hits_of(plan, points: Iterable[Vec2], axis: int) -> dict[Vec2, list[Hit]]:
    """What a line along `axis` through each point meets, in order. A point is given in the two other axes."""
    one, two = (k for k in range(3) if k != axis)
    points = sorted(set(points))
    firsts, found = [p[0] for p in points], {p: [] for p in points}
    for part in plan.parts:
        for mesh in plan.solids[part.name]:
            for face in mesh.faces:
                corners = [mesh.verts[i] for i in face]
                us, vs = [c[one] for c in corners], [c[two] for c in corners]
                low, high = min(vs), max(vs)
                near = [p for p in points[bisect_left(firsts, min(us)):bisect_right(firsts, max(us))] if low <= p[1] <= high]
                if not near:
                    continue
                n = face_normal(mesh, face)
                long = dot(n, n) ** 0.5
                if abs(n[axis]) < 1e-6 * long:
                    continue
                for p in near:
                    inside = False
                    for u0, v0, u1, v1 in zip(us, vs, (*us[1:], us[0]), (*vs[1:], vs[0])):
                        if (v0 > p[1]) != (v1 > p[1]) and p[0] < u0 + (u1 - u0) * (p[1] - v0) / (v1 - v0):
                            inside = not inside
                    if inside:
                        at = corners[0][axis] - (n[one] * (p[0] - us[0]) + n[two] * (p[1] - vs[0])) / n[axis]
                        found[p].append(Hit(at, n[axis] / long, part.name, part.role))
    return {p: sorted(hits) for p, hits in found.items()}
