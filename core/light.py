"""How a surface is lit, and whether a coarser level of an asset is lit as level 0 is. Pure Python.

An outline does not say it: a flat side that shares a normal with the step at its end is drawn as if it were hollow,
and a round leg whose edges shade hard as a prism. So points spread over a level look for level 0's surface near
them: somewhere within REACH it must face as the point is shaded. What a level may leave out, a groove or a broken
edge, has such a place beside it, and fewer sides that shade smooth turn as the round they stand for does.
A sheet that is open has a wrong side too: one that lies on level 0's surface has to face as it does.
"""
import math
from collections.abc import Collection, Mapping, Sequence
from dataclasses import replace
from typing import NamedTuple

from .levels import LEVELS
from .mesh import Mesh, Vec3, cross, cut, dot, face_area, face_normal, norm, sub
from .rules import Problem, box_of

TURNED: float = math.radians(10)    # a point shaded farther than this off what level 0 has near it is lit wrong, and ..
SHARE: float = 0.12                 # .. so much of a group's surface may be: a place beside what was left out
REACH: float = 2.0                  # how far round a point level 0 is looked at / the level's slack
POINTS: int = 300                   # looked at on an object, by area, but ..
LEAST: int = 24                     # .. no fewer on a group: a connected piece by itself, or all together those that are ..
SMALL: float = 0.05                 # .. smaller than this / the object's size, or not among its ..
ALONE: int = 40                     # .. largest, so that no object has over POINTS + (ALONE + 1) * LEAST points, and some for rounding
AWAY: float = math.pi               # the turn of a point of an open piece that lies on level 0's surface and faces the other way
AGAINST: float = -0.5               # two faces look opposite ways where their normals' product is under this
AGAIN: int = 8                      # what fails on few points is looked at once more on so many times as many, before it is refused
JITTER: float = 0.6180339887498949  # moves each point along its share of the area, so that no pattern of like pieces falls in step
SPREAD: tuple[float, float] = (0.7548776662466927, 0.5698402909980532)      # steps that fill a square evenly, without chance


# ---------- how a surface is shaded -------------------------------------------

def creased(mesh: Mesh, angle: float) -> Mesh:
    """The mesh with every edge that turns more than `angle` sharp beside its own sharp ones, but for its soft ones: what a family gets that shades by the angle
    (`core.objects.weighed_object`)."""
    flat, sides = [norm(face_normal(mesh, f)) for f in mesh.faces], {}
    for k, f in enumerate(mesh.faces):
        for a, b in zip(f, (*f[1:], f[0])):
            sides.setdefault((min(a, b), max(a, b)), []).append(k)
    soft, least = {(min(e), max(e)) for e in mesh.soft}, math.cos(angle)
    far = tuple(e for e, own in sides.items() if e not in soft and len(own) == 2 and dot(flat[own[0]], flat[own[1]]) < least)
    return replace(mesh, sharp=mesh.sharp + far)


def corner_normals(mesh: Mesh, smooth: bool = True, by_area: bool = False) -> list[tuple[Vec3, ...]]:
    """The normal that each corner of each face is shaded with, as Blender has it: the mean of the faces round its
    point, by their angle there or `by_area`, as far as a sharp edge; or without `smooth` its face's own."""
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
    total, areas = {}, [face_area(mesh, f) for f in mesh.faces] if by_area else ()
    for k, f in enumerate(mesh.faces):
        for before, i, after in zip((f[-1], *f), f, (*f[1:], f[0])):
            p = mesh.verts[i]
            one, two = norm(sub(mesh.verts[before], p)), norm(sub(mesh.verts[after], p))
            weight, at = areas[k] if by_area else math.acos(max(-1.0, min(1.0, dot(one, two)))), root((k, i))
            x, y, z = total.get(at, (0.0, 0.0, 0.0))
            n = flat[k]
            total[at] = x + n[0] * weight, y + n[1] * weight, z + n[2] * weight
    return [tuple(norm(total[root((k, i))]) for i in f) for k, f in enumerate(mesh.faces)]


class Shaded(NamedTuple):
    """An object at one level: its points, its triangles and the normal at each one's corners."""
    points: Sequence[Vec3]
    triangles: Sequence[tuple[int, int, int]]
    normals: Sequence[tuple[Vec3, Vec3, Vec3]]


def shaded(mesh: Mesh, smooth: bool = True, by_area: bool = False) -> Shaded:
    out = Shaded(mesh.verts, [], [])
    for f, own in zip(mesh.faces, corner_normals(mesh, smooth, by_area)):
        for corners in cut(mesh, f):
            out.triangles.append(tuple(f[k] for k in corners))
            out.normals.append(tuple(own[k] for k in corners))
    return out


# ---------- a level beside level 0 ---------------------------------------------

def light_problem(levels: Sequence[Mapping[str, Shaded]], excepted: Collection[str] = ()) -> Problem | None:
    """The first object, by the names each level has them under, with a piece, or small pieces together, that a coarser level
    lights another way than level 0, the first of them, or turns away. What lies farther from level 0 than the outline's
    tolerance is another surface, and passes; so do the objects `excepted` (`Validation.light`, core/rules.py)."""
    surfaces = {}
    for level, objects in enumerate(levels[1:], 1):
        for name, one in objects.items():
            if name in excepted:
                continue
            size = max(b - a for a, b in zip(*box_of(levels[0][name].points)))
            near, far = REACH * LEVELS[level].slack * size, LEVELS[level].outline * size
            surface = surfaces.get(name) or surfaces.setdefault(name, _Surface(levels[0][name], LEVELS[-1].outline * size))
            for n, spots in enumerate(_spots(one, size)):
                off = _off(surface, spots, near, far)
                if len(off) > SHARE * len(spots) and len(spots) < POINTS:
                    spots = _spots(one, size, AGAIN)[n]
                    off = _off(surface, spots, near, far)
                if len(off) > SHARE * len(spots):
                    turn, p = max(off)
                    share = f"{100 * len(off) // len(spots)}% of a piece, or of its small ones together, at level {level}"
                    at = ", ".join(f"{c:.3f}" for c in p)
                    if turn == AWAY:
                        return Problem(name, "faces away from level 0's surface", f"{share}, as at ({at}): wind the open mesh as at level 0")
                    return Problem(name, "lit another way at a coarser level", f"{share}, most by {math.degrees(turn):.0f} degrees at ({at}): "
                                   "shade an edge hard, or keep the row beside it")
    return None


def _off(surface: "_Surface", spots: Sequence[tuple], near: float, far: float) -> list[tuple[float, Vec3]]:
    """(how far it is turned, where it is) of the points that are lit another way than the surface."""
    return [(turn, p) for p, *how in spots if (turn := surface.turn(p, *how, near, far)) > TURNED]


def _spots(one: Shaded, size: float, times: int = 1) -> list[list[tuple[Vec3, Vec3, Vec3, bool]]]:
    """Points spread by area over each of an object's largest pieces, and over the rest of them together, so many `times` as many as is
    usual, each with the way it is shaded, the way its face looks and whether its piece is open."""
    corners = [tuple(one.points[i] for i in t) for t in one.triangles]
    ways = [cross(sub(b, a), sub(c, a)) for a, b, c in corners]
    areas = [math.sqrt(dot(n, n)) for n in ways]
    whole, out = sum(areas), []
    pieces = _pieces(one)
    opened = _opened(one, pieces)
    extents = [max(b - a for a, b in zip(*box_of(p for k in piece for p in corners[k]))) for piece in pieces]
    alone = {n for n in sorted(range(len(pieces)), key=lambda n: -extents[n])[:ALONE] if extents[n] > SMALL * size}
    rest = [k for n, piece in enumerate(pieces) if n not in alone for k in piece]
    for piece in [*(pieces[n] for n in sorted(alone)), *([rest] if rest else [])]:
        own = sum(areas[k] for k in piece)
        count = times * max(LEAST, round(POINTS * own / whole))
        spots, passed, at = [], areas[piece[0]], 0
        for i in range(count):
            while passed < (i + (i + 1) * JITTER % 1.0) / count * own and at < len(piece) - 1:
                at += 1
                passed += areas[piece[at]]
            u, v = ((i + 1) * step % 1.0 for step in SPREAD)
            u, v = (1 - u, 1 - v) if u + v > 1 else (u, v)
            k, shares = piece[at], (1 - u - v, u, v)
            spots.append((_mixed(shares, corners[k]), norm(_mixed(shares, one.normals[k])), norm(ways[k]), k in opened))
        out.append(spots)
    return out


def _opened(one: Shaded, pieces: Sequence[Sequence[int]]) -> set[int]:
    """The triangles of those of the pieces that are not closed."""
    sides = {}
    for t in one.triangles:
        for a, b in zip(t, (*t[1:], t[0])):
            sides[min(a, b), max(a, b)] = sides.get((min(a, b), max(a, b)), 0) + 1
    ends = {i for edge, uses in sides.items() if uses == 1 for i in edge}
    return {k for piece in pieces if any(i in ends for k in piece for i in one.triangles[k]) for k in piece}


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
        for k, (corners, way) in enumerate(zip(self.corners, self.ways)):
            lows, highs = (tuple(int(c // cell) for c in end) for end in box_of(corners))
            plane = dot(way, corners[0]) / cell - sum(way) / 2
            # a column of cells at a time, along the axis that the plane is most square to: it cuts few of each
            up = max(range(3), key=lambda axis: abs(way[axis]))
            a, b = (axis for axis in range(3) if axis != up)
            thick = 0.501 * sum(map(abs, way)) / abs(way[up])       # from a cell's middle to a plane that cuts it, in cells
            for i in range(lows[a], highs[a] + 1):
                for j in range(lows[b], highs[b] + 1):
                    middle = (plane - i * way[a] - j * way[b]) / way[up]
                    for h in range(max(lows[up], math.ceil(middle - thick)), min(highs[up], math.floor(middle + thick)) + 1):
                        at = [0, 0, 0]
                        at[a], at[b], at[up] = i, j, h
                        self.cells.setdefault(tuple(at), []).append(k)

    def turn(self, p: Vec3, shade: Vec3, way: Vec3, opened: bool, near: float, far: float) -> float:
        """How far `shade` is turned from the nearest way that the surface is shaded, or truly faces, round the place that is nearest to
        `p`, of what looks the same `way`; 0 where that place is farther than `far`. A true face counts, as
        level 0's own light may be bent by a small step that a coarser one does without. AWAY for a point of an `opened` piece on
        a surface that looks the other way, with none beside it that looks the same way."""
        lows, highs = ([int((c + d) // self.cell) for c in p] for d in (-near - far, near + far))
        found = {k for i in range(lows[0], highs[0] + 1) for j in range(lows[1], highs[1] + 1) for h in range(lows[2], highs[2] + 1)
                 for k in self.cells.get((i, j, h), ())}
        places, against = [], math.inf
        for k in found:
            same = dot(self.ways[k], way)
            if (same > 0 or opened and same < AGAINST) and abs(dot(sub(p, self.corners[k][0]), self.ways[k])) <= near + far:
                shares = _nearest(p, *self.corners[k])
                away = math.dist(p, _mixed(shares, self.corners[k]))
                if same > 0:
                    places.append((away, k, shares))
                else:
                    against = min(against, away)
        least = min(places, default=(math.inf,))[0]
        if against <= near and least > against + near:
            return AWAY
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
