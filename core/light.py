"""How a surface is lit, and whether a coarser level of an asset is lit as level 0 is. Pure Python.

An outline does not say it: a flat side that shares a normal with the step at its end is drawn as if it were hollow,
and a round leg whose edges shade hard as a prism. So points spread over a level look for level 0's surface near
them: somewhere within REACH it must face as the point is shaded. What a level may leave out, a groove or a broken
edge, has such a place beside it, and fewer sides that shade smooth turn as the round they stand for does.
"""
import math
from collections.abc import Mapping, Sequence
from typing import NamedTuple

from .levels import LEVELS
from .mesh import Mesh, Vec3, cross, dot, face_normal, norm, sub
from .rules import Problem, box_of

TURNED: float = math.radians(10)    # a point shaded farther than this off what level 0 has near it is lit wrong, and ..
SHARE: float = 0.12                 # .. so much of a piece's surface may be: a place beside what was left out
REACH: float = 2.0                  # how far round a point level 0 is looked at / the level's slack
POINTS: int = 300                   # looked at on an object, by area, but ..
LEAST: int = 24                     # .. no fewer on a closed piece of it, unless that is ..
SMALL: float = 0.05                 # .. smaller than this / the object's size: then only as many as its area has
SPREAD: tuple[float, float] = (0.7548776662466927, 0.5698402909980532)      # steps that fill a square evenly, without chance


# ---------- how a surface is shaded -------------------------------------------

def corner_normals(mesh: Mesh, smooth: bool = True) -> list[tuple[Vec3, ...]]:
    """The normal that each corner of each face is shaded with, as Blender has it: the mean of the faces round its
    point, by their angle there, as far as a sharp edge; or without `smooth` its face's own."""
    flat = [norm(face_normal(mesh, f)) for f in mesh.faces]
    if not smooth:
        return [(n,) * len(f) for n, f in zip(flat, mesh.faces)]
    hard = {(min(e), max(e)) for e in mesh.sharp}
    fan, sides = {}, {}         # (face, point) -> another corner of its fan; edge -> the faces on it
    for k, f in enumerate(mesh.faces):
        for a, b in zip(f, (*f[1:], f[0])):
            sides.setdefault((min(a, b), max(a, b)), []).append(k)
        fan.update(((k, i), (k, i)) for i in f)

    def root(at: tuple[int, int]) -> tuple[int, int]:
        while fan[at] != at:
            fan[at] = at = fan[fan[at]]
        return at
    for edge, own in sides.items():
        if len(own) == 2 and edge not in hard:
            for i in edge:
                fan[root((own[0], i))] = root((own[1], i))
    total = {}
    for k, f in enumerate(mesh.faces):
        for before, i, after in zip((f[-1], *f), f, (*f[1:], f[0])):
            p = mesh.verts[i]
            one, two = norm(sub(mesh.verts[before], p)), norm(sub(mesh.verts[after], p))
            angle, at = math.acos(max(-1.0, min(1.0, dot(one, two)))), root((k, i))
            x, y, z = total.get(at, (0.0, 0.0, 0.0))
            n = flat[k]
            total[at] = x + n[0] * angle, y + n[1] * angle, z + n[2] * angle
    return [tuple(norm(total[root((k, i))]) for i in f) for k, f in enumerate(mesh.faces)]


class Shaded(NamedTuple):
    """An object at one level: its points, its triangles and the normal at each one's corners."""
    points: Sequence[Vec3]
    triangles: Sequence[tuple[int, int, int]]
    normals: Sequence[tuple[Vec3, Vec3, Vec3]]


def shaded(mesh: Mesh, smooth: bool = True) -> Shaded:
    out = Shaded(mesh.verts, [], [])
    for f, own in zip(mesh.faces, corner_normals(mesh, smooth)):
        for k in range(1, len(f) - 1):
            out.triangles.append((f[0], f[k], f[k + 1]))
            out.normals.append((own[0], own[k], own[k + 1]))
    return out


# ---------- a level beside level 0 ---------------------------------------------

def light_problem(levels: Sequence[Mapping[str, Shaded]]) -> Problem | None:
    """The first piece of an object, by the names each level has them under, that a coarser level lights another way than
    level 0, the first of them. What lies farther from level 0 than the outline's tolerance is another surface, and passes."""
    surfaces = {}
    for level, objects in enumerate(levels[1:], 1):
        for name, one in objects.items():
            size = max(b - a for a, b in zip(*box_of(levels[0][name].points)))
            near, far = REACH * LEVELS[level].slack * size, LEVELS[level].outline * size
            surface = surfaces.get(name) or surfaces.setdefault(name, _Surface(levels[0][name], LEVELS[-1].outline * size))
            for spots in _spots(one, size):
                off = [(turn, p) for p, *ways in spots if (turn := surface.turn(p, *ways, near, far)) > TURNED]
                if len(off) > SHARE * len(spots):
                    turn, p = max(off)
                    return Problem(name, "lit another way at a coarser level",
                                   f"{100 * len(off) // len(spots)}% of a piece at level {level}, most by {math.degrees(turn):.0f} degrees at "
                                   f"({', '.join(f'{c:.3f}' for c in p)}): shade an edge hard, or keep the row beside it")
    return None


def _spots(one: Shaded, size: float) -> list[list[tuple[Vec3, Vec3, Vec3]]]:
    """Points spread over each connected piece of an object by area, each with the way it is shaded and the way its face looks."""
    corners = [tuple(one.points[i] for i in t) for t in one.triangles]
    ways = [cross(sub(b, a), sub(c, a)) for a, b, c in corners]
    areas = [math.sqrt(dot(n, n)) for n in ways]
    whole, out = sum(areas), []
    for piece in _pieces(one):
        own = sum(areas[k] for k in piece)
        extent = max(b - a for a, b in zip(*box_of(p for k in piece for p in corners[k])))
        count = max(LEAST if extent > SMALL * size else 0, round(POINTS * own / whole))
        spots, passed, at = [], areas[piece[0]], 0
        for i in range(count):
            while passed < (i + 0.5) / count * own and at < len(piece) - 1:
                at += 1
                passed += areas[piece[at]]
            u, v = ((i + 1) * step % 1.0 for step in SPREAD)
            u, v = (1 - u, 1 - v) if u + v > 1 else (u, v)
            k, shares = piece[at], (1 - u - v, u, v)
            spots.append((_mixed(shares, corners[k]), norm(_mixed(shares, one.normals[k])), norm(ways[k])))
        if spots:
            out.append(spots)
    return out


def _pieces(one: Shaded) -> list[list[int]]:
    """The triangles of each connected piece."""
    of = list(range(len(one.points)))

    def root(i: int) -> int:
        while of[i] != i:
            of[i] = i = of[of[i]]
        return i
    for a, b, c in one.triangles:
        of[root(a)] = root(b)
        of[root(b)] = root(c)
    out = {}
    for k, t in enumerate(one.triangles):
        out.setdefault(root(t[0]), []).append(k)
    return list(out.values())


class _Surface:
    """An object's triangles, by the cells of a grid that they go through."""

    def __init__(self, one: Shaded, cell: float) -> None:
        self.one, self.cell, self.cells = one, cell, {}
        self.corners = [tuple(one.points[i] for i in t) for t in one.triangles]
        self.ways = [norm(cross(sub(b, a), sub(c, a))) for a, b, c in self.corners]
        for k, (corners, (x, y, z)) in enumerate(zip(self.corners, self.ways)):
            (i0, j0, k0), (i1, j1, k1) = (tuple(int(c // cell) for c in end) for end in box_of(corners))
            most = 0.501 * (abs(x) + abs(y) + abs(z))       # from a cell's middle to a plane that cuts it, in cells
            plane = dot((x, y, z), corners[0]) / cell - (x + y + z) / 2
            for i in range(i0, i1 + 1):
                for j in range(j0, j1 + 1):
                    for h in range(k0, k1 + 1):
                        if abs(i * x + j * y + h * z - plane) <= most:
                            self.cells.setdefault((i, j, h), []).append(k)

    def turn(self, p: Vec3, shade: Vec3, way: Vec3, near: float, far: float) -> float:
        """How far `shade` is turned from the nearest way that the surface is shaded, or truly faces, round the place that is nearest to
        `p`, of what looks the same `way`; 0 where that place is farther than `far`. A true face counts, as
        level 0's own light may be bent by a small step that a coarser one does without."""
        lows, highs = ([int((c + d) // self.cell) for c in p] for d in (-near - far, near + far))
        found = {k for i in range(lows[0], highs[0] + 1) for j in range(lows[1], highs[1] + 1) for h in range(lows[2], highs[2] + 1)
                 for k in self.cells.get((i, j, h), ())}
        places = []
        for k in found:
            if dot(self.ways[k], way) > 0:
                shares = _nearest(p, *self.corners[k])
                places.append((math.dist(p, _mixed(shares, self.corners[k])), k, shares))
        least = min(places, default=(math.inf,))[0]
        if least > far:
            return 0.0
        best = max(max(dot(norm(_mixed(shares, self.one.normals[k])), shade), dot(self.ways[k], shade))
                   for away, k, shares in places if away <= least + near)
        return math.acos(max(-1.0, min(1.0, best)))


def _mixed(shares: Vec3, of: Sequence[Vec3]) -> Vec3:
    (u, v, w), (a, b, c) = shares, of
    return (u * a[0] + v * b[0] + w * c[0], u * a[1] + v * b[1] + w * c[1], u * a[2] + v * b[2] + w * c[2])


def _nearest(p: Vec3, a: Vec3, b: Vec3, c: Vec3) -> Vec3:
    """The place in a triangle nearest to `p`, as the share of each corner."""
    ab, ac, ap, bp, cp = sub(b, a), sub(c, a), sub(p, a), sub(p, b), sub(p, c)
    a1, a2, b1, b2, c1, c2 = dot(ab, ap), dot(ac, ap), dot(ab, bp), dot(ac, bp), dot(ab, cp), dot(ac, cp)
    if a1 <= 0 and a2 <= 0:
        return 1.0, 0.0, 0.0
    if b1 >= 0 and b2 <= b1:
        return 0.0, 1.0, 0.0
    if c2 >= 0 and c1 <= c2:
        return 0.0, 0.0, 1.0
    in_a, in_b, in_c = b1 * c2 - c1 * b2, c1 * a2 - a1 * c2, a1 * b2 - b1 * a2
    if in_c <= 0 and a1 >= 0 and b1 <= 0:       # on the side a-b, and so on round
        return 1 - a1 / (a1 - b1), a1 / (a1 - b1), 0.0
    if in_b <= 0 and a2 >= 0 and c2 <= 0:
        return 1 - a2 / (a2 - c2), 0.0, a2 / (a2 - c2)
    if in_a <= 0 and b2 >= b1 and c1 >= c2:
        f = (b2 - b1) / (b2 - b1 + c1 - c2)
        return 0.0, 1 - f, f
    whole = in_a + in_b + in_c
    return in_a / whole, in_b / whole, in_c / whole
