"""The solid of a profile at a coarser level: made whole, then without the rows and the columns that make
no difference there. Pure Python, no bpy.

What is left are points of the full surface, so nothing bulges out of it, and what a cut, a flute or a
handle does to a row is as it is at level 0. A corner whose round is gone shades hard.
"""
import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from core.mesh import Detail, Mesh, Vec3

from .profile import OutlinePoint, Profile

HARD: float = math.radians(30)      # the least turn between two faces that shades as an edge
KEEP: float = 0.35                  # of a wall's least thickness: each of its faces moves by less, so they stay apart


@dataclass(frozen=True)
class Rows:
    """A profile's outline with the rows that a solid was made with."""
    outline: tuple[OutlinePoint, ...]
    top: int


def rows_of(profile: Profile) -> Rows:
    return Rows(profile.outline, profile.top)


def coarser(mesh: Mesh, rows: Rows, detail: Detail, wall: float, fixed: Iterable[int] = (),
            corners: Iterable[int] | None = None) -> tuple[Mesh, Rows]:
    """`mesh`, the solid of `rows` (laid out as `core.mesh.revolve` does), as `detail` leaves it, and the
    rows it then has. Its walls are at least `wall` thick. Rows that stay whatever their size: the top, what
    stands on the ground, the edge of the inner floor, where a colour ends, and `fixed`. With `corners`, the first
    columns of a footprint's corners, the columns between them that a flat side does without go too."""
    if not detail.slack:
        return mesh, rows
    detail, outline = detail.at_most(KEEP * wall), rows.outline
    last = len(outline) - 1
    n = (len(mesh.verts) - 2) // (last - 1)
    zones = [mesh.roles[k * n] for k in range(last)]
    ground = [k for k in range(1, last) if outline[k].z < 1e-6]
    rings = [mesh.verts[1 + (k - 1) * n:1 + k * n] for k in range(1, last)]
    stay = {rows.top, last - 1, *ground[:1], *ground[-1:], *fixed, *(k for k in range(1, last) if zones[k] != zones[k - 1])}
    ks = [1 + i for i in detail.kept(rings, [k - 1 for k in stay])]
    if corners is None:
        columns = list(range(n))
    else:
        lines = [[rings[k - 1][s % n] for k in ks] for s in range(n + 1)]
        columns = detail.kept(lines, corners)[:-1]
    return _rebuilt(mesh, outline, n, ks, columns, zones), Rows(
        tuple(outline[k] for k in (0, *ks, last)), 1 + ks.index(rows.top))


def _rebuilt(mesh: Mesh, outline: Sequence[OutlinePoint], n: int, ks: list[int], columns: list[int], zones: list[str]) -> Mesh:
    """The rows `ks` and the `columns` of a solid, with their own UVs, as a solid laid out the same way."""
    last, m = len(outline) - 1, len(columns)
    whole = [0, *ks, last]
    verts = [mesh.verts[0], *(mesh.verts[1 + (k - 1) * n + s] for k in ks for s in columns), mesh.verts[-1]]

    def place(i: int, c: int) -> int:       # of the i-th row, the ends' being one point
        return 0 if i == 0 else len(verts) - 1 if i == len(whole) - 1 else 1 + (i - 1) * m + c % m
    faces, roles, uvs = [], [], []
    for i, (low, high) in enumerate(zip(whole, whole[1:])):
        for c in range(m):
            left, right = columns[c], (columns[c + 1] if c + 1 < m else n) - 1
            corners = [place(i, c), place(i, c + 1), place(i + 1, c + 1), place(i + 1, c)]
            face = [v for j, v in enumerate(corners) if v != corners[j - 1]]
            faces.append(tuple(face))
            roles.append(zones[low])
            if len(face) == 4:
                one, two = (mesh.uvs[low * n + s] for s in (left, right))
                over, past = (mesh.uvs[(high - 1) * n + s] for s in (right, left))
                uvs.append((one[0], two[1], over[2], past[3]))
            else:       # the two ends are seen from above
                uvs.append(tuple(verts[v][:2] for v in face))
    hard = [(place(1 + i, c), place(1 + i, c + 1)) for i in _hard_rows(outline, whole) for c in range(m)]
    was = set(mesh.sharp)
    upright = _hard_columns(mesh, n, columns, ks, outline)
    for i, (low, high) in enumerate(zip(ks, ks[1:])):
        for c, s in enumerate(columns):
            if s in upright or any((1 + (k - 1) * n + s, 1 + k * n + s) in was for k in range(low, high)):
                hard.append((place(1 + i, c), place(2 + i, c)))
    return Mesh(tuple(verts), tuple(faces), tuple(roles), tuple(uvs), tuple(hard))


def _hard_rows(outline: Sequence[OutlinePoint], whole: list[int]) -> list[int]:
    """Which of the rows between the two ends shade hard, counted from the first: those that did, and those that
    turn by more than HARD now."""
    out = []
    for i, (a, b, c) in enumerate(zip(whole, whole[1:], whole[2:])):
        p, q, r = ((outline[k].r, 0.0, outline[k].z) for k in (a, b, c))
        if outline[b].sharp or _turn(p, q, r) > HARD:
            out.append(i)
    return out


def _hard_columns(mesh: Mesh, n: int, columns: list[int], ks: list[int], outline: Sequence[OutlinePoint]) -> set[int]:
    """The columns where two flat sides of a pot meet. A round one has none: its sides are chords of one curve."""
    if len(columns) == n:
        return set()
    k = max(ks, key=lambda k: outline[k].r)
    ring = [mesh.verts[1 + (k - 1) * n + s] for s in columns]
    return {s for c, s in enumerate(columns) if _turn(ring[c - 1], ring[c], ring[(c + 1) % len(ring)]) > HARD}


def _turn(p: Vec3, q: Vec3, r: Vec3) -> float:
    """How far a line through three points turns at the middle one, radians."""
    one, two = ([b - a for a, b in zip(*ends)] for ends in ((p, q), (q, r)))
    size = math.hypot(*one) * math.hypot(*two)
    return math.acos(max(-1.0, min(1.0, sum(a * b for a, b in zip(one, two)) / size))) if size else 0.0
