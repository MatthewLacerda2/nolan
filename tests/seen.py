"""What is seen of an asset at its coarser levels, by rays: `hole_problem` finds a closed thing that is open there, as a step without its
tread or a wall's cap without its inner side. The outline is the same without them, and so is the light on what is left.

A sort of part is looked at from above and from below, all round, at points spread over what faces one way of it at full detail. A ray
goes through the back of a face, as rusty draws no back, but for the roles that are drawn from both sides.
"""
import math
from collections import defaultdict
from collections.abc import Callable, Collection, Mapping, Sequence
from typing import NamedTuple

from core.mesh import BOX_FACES, Mesh, Vec3, box_corners, cross, dot, norm

LOOKS: tuple[Vec3, ...] = tuple((math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), -math.sin(e))
                                for e in (0.6, -0.45) for a in (0.5, 2.2, 3.6, 5.3))      # askew to every wall
POINTS: int = 48        # on each side of a sort of part
ENOUGH: int = 8         # of them seen, or nothing is said of it
STEEP: float = 0.25     # a face is looked at from no nearer its own plane: the cosine from its normal
EYE: float = 1.4        # what is lower than this is not looked at from below, m
BEHIND: float = 0.5     # what is seen so far behind a face that is gone, m, is seen through a hole
HOLE: float = 0.33      # of the points on a side
SPOT: float = 3.0       # a triangle no broader than the slack may go, and one no longer than so many slacks is a spot ..
SLIM: float = 0.3       # .. and one no longer than this, m, is on something slim that may move by its own width ..
WIDE: float = 4.0       # a longer one that is broader than so many keeps its colour ..
CHANGED: float = 0.8    # .. but for this share of its side, where the edges of a part move
TOUCH: float = 1e-3     # m
CELLS: int = 64
FAR = math.inf
BACK = "the back of a hole"        # as a role

Parts = Mapping[tuple[str, str], Mesh]      # a sort of part and a role -> what it has of it
Corners = tuple[Vec3, Vec3, Vec3]


class Hole(NamedTuple):
    """A box cut in a wall, as far as the wall's own face, and which of its faces ("+y") is its back."""
    lo: Vec3
    hi: Vec3
    back: str


class _Point(NamedTuple):
    side: tuple[str, str, str]      # a sort of part, a role, which way
    at: Vec3
    long: float         # of the triangle it is on
    broad: float


def hole_problem(levels: Sequence[Parts], slacks: Sequence[Mapping[str, float]], both_sides: Collection[str] = (),
                 holes: Sequence[Hole] = (), hollowed: str = "",
                 skip: Callable[[str, str], bool] = lambda part, role: False) -> str | None:
    """What is seen through the place of a face that a coarser level left out, with each role at any level up to that one; or which side
    of a part has another colour there, with all at that level. `slacks` has each role's at each level, and `skip` says of a sort of part and
    a role whether it is left to a rule of its own. `holes` are cut from the sort of part `hollowed`, whose mesh is without them.
    Who sees the back of one sees past what fills it."""
    soups = [[(role, tag == hollowed, t) for (tag, role), mesh in parts.items() for t in _triangles(mesh)]
             + [(BACK if name == hole.back else "", False, t) for hole in holes for name, t in _inside(hole)] for parts in levels]
    found: dict[tuple, list[tuple[_Point, list[dict[str, float]]]]] = defaultdict(list)
    for look, points in zip(LOOKS, _points(levels[0], both_sides, skip)):
        for point, seen in zip(points, _behind(look, points, soups, both_sides, holes) if points else ()):
            if min(seen[0].values(), default=FAR) > -TOUCH:         # nothing is before it at full detail
                found[point.side].append((point, seen))
    for level in range(1, len(levels)):
        for side, looked in found.items():
            slack = slacks[level][side[1]]
            opened = [min((max(seen[k].get(role, FAR) for k in range(level + 1)) for role in seen[0] if role != BACK), default=FAR)
                      > min(BEHIND, seen[0].get(BACK, FAR)) for point, seen in looked if point.long > max(SLIM, SPOT * slack) and point.broad > slack]
            if len(opened) >= ENOUGH and sum(opened) > HOLE * len(opened):
                return f"level {level}: {' '.join(side)} is open, {sum(opened)} of {len(opened)} looks go through it"
            colours = [min(seen[level], key=seen[level].get, default=None) for point, seen in looked if point.long > SLIM and point.broad > WIDE * slack]
            other = [role for role in colours if role != side[1]]
            if len(colours) >= ENOUGH and len(other) > CHANGED * len(colours):
                return f"level {level}: {' '.join(side)} has the colour of {sorted(set(map(str, other)))} in {len(other)} of {len(colours)} looks"
    return None


def _inside(hole: Hole) -> list[tuple[str, Corners]]:
    """The faces of a hole, seen from within it: which each is, and its triangles."""
    corners = box_corners(hole.lo, hole.hi)
    return [(name, (corners[f[0]], corners[b], corners[a])) for name, f in BOX_FACES.items() for a, b in zip(f[1:], f[2:])]


def _triangles(mesh: Mesh) -> list[Corners]:
    return [(mesh.verts[f[0]], mesh.verts[a], mesh.verts[b]) for f in mesh.faces for a, b in zip(f[1:], f[2:])]


def _points(parts: Parts, both_sides: Collection[str], skip: Callable[[str, str], bool]) -> list[list[_Point]]:
    """For each of LOOKS, the points it looks at: as many on each side of each part, evenly over its area."""
    ends = [[f(p[k] for mesh in parts.values() for p in mesh.verts) for f in (min, max)] for k in (0, 1)]
    middle = [sum(e) / 2 for e in ends]
    sides: dict[tuple[str, str, str], list[tuple[float, Vec3, Corners]]] = defaultdict(list)
    for (tag, role), mesh in parts.items():
        for t in _triangles(mesh) if not skip(tag, role) else ():
            n = cross(*(tuple(b - a for a, b in zip(t[0], p)) for p in t[1:]))
            double = math.hypot(*n)
            if double < 1e-9:
                continue
            axis = max(range(3), key=lambda k: abs(n[k]))
            way = "-+"[n[axis] > 0] + "xyz"[axis]
            if axis < 2:        # the inner side of a parapet by itself
                way += " outward" if sum((p[k] - middle[k]) * n[k] for p in t for k in (0, 1)) > 0 else " inward"
            sides[tag, role, way].append((double / 2, norm(n), t))
    out: list[list[_Point]] = [[] for _ in LOOKS]
    for side, faces in sides.items():
        share, at, passed = sum(area for area, _, _ in faces) / POINTS, 0, 0.0
        for j in range(POINTS):
            while at < len(faces) - 1 and passed + faces[at][0] < (j + 0.5) * share:
                passed, at = passed + faces[at][0], at + 1
            area, n, t = faces[at]
            u, v = (0.02 + 0.96 * ((j * step + 0.5) % 1.0) for step in (0.7548776662, 0.5698402910))      # spread evenly over a square
            u, v = (u, v) if u + v < 1.0 else (1.0 - u, 1.0 - v)
            p = tuple(a + u * (b - a) + v * (c - a) for a, b, c in zip(*t))
            towards = [k for k, look in enumerate(LOOKS) if (abs(dot(look, n)) if side[1] in both_sides else -dot(look, n)) > STEEP
                       and (look[2] < 0 or p[2] > EYE)]
            if towards:
                long = max(math.dist(a, b) for a, b in zip(t, (*t[1:], t[0])))
                out[towards[j % len(towards)]].append(_Point(side, p, long, 2 * area / long))
    return out


def _behind(look: Vec3, points: list[_Point], soups: list[list[tuple[str, bool, Corners]]], both_sides: Collection[str],
            holes: Sequence[Hole]) -> list[list[dict[str, float]]]:
    """For each point and level, how far behind the point its look first meets each role, less than 0 being before it."""
    right = norm(cross(look, (0.0, 0.0, 1.0)))
    up = cross(right, look)
    flat = [(dot(p.at, right), dot(p.at, up), dot(p.at, look)) for p in points]
    cell = max(max(line) - min(line) for line in list(zip(*flat))[:2]) / CELLS + 1e-9
    cells: dict[tuple[int, int], list[int]] = defaultdict(list)
    for j, (x, y, _) in enumerate(flat):
        cells[int(x // cell), int(y // cell)].append(j)
    seen: list[list[dict[str, float]]] = [[{} for _ in soups] for _ in points]
    for level, soup in enumerate(soups):
        for role, hollow, t in soup:
            (ax, ay), (bx, by), (cx, cy) = ((dot(p, right), dot(p, up)) for p in t)
            det = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
            if abs(det) < 1e-12 or det < 0 and role not in both_sides:
                continue
            x0, x1, y0, y1 = min(ax, bx, cx), max(ax, bx, cx), min(ay, by, cy), max(ay, by, cy)
            i0, i1, k0, k1 = (int(c // cell) for c in (x0, x1, y0, y1))
            near = (cells.values() if (i1 - i0 + 1) * (k1 - k0 + 1) > len(cells)
                    else [cells[i, k] for i in range(i0, i1 + 1) for k in range(k0, k1 + 1) if (i, k) in cells])
            for j in (j for some in near for j in some):
                x, y, z = flat[j]
                u, v = ((x - ax) * (cy - ay) - (y - ay) * (cx - ax)) / det, ((bx - ax) * (y - ay) - (by - ay) * (x - ax)) / det
                if u > -1e-9 and v > -1e-9 and u + v < 1 + 1e-9:
                    a, b, c = (dot(p, look) for p in t)
                    behind = a + u * (b - a) + v * (c - a) - z
                    if hollow and holes:
                        at = tuple(p + behind * d for p, d in zip(points[j].at, look))
                        if any(all(low - 1e-6 < p < high + 1e-6 for low, p, high in zip(h.lo, at, h.hi)) for h in holes):
                            continue
                    seen[j][level][role] = min(seen[j][level].get(role, FAR), behind)
    return seen
