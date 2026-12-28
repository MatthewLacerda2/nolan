"""The solid of a profile at a coarser level: made whole, then without the rows and the columns that make
no difference there. Pure Python, no bpy.

What is left are points of the full surface, so nothing bulges out of it, and what a cut, a flute or a
handle does to a row is as it is at level 0. A corner whose round is gone shades hard.
"""
import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from core.mesh import Detail, Mesh, Vec3

from .profile import Line, OutlinePoint, Profile

HARD: float = math.radians(30)      # the least turn between two faces that shades as an edge
BESIDE: tuple[float, float] = (math.radians(10), 4.0)   # and the least beside one this many times as long: a smooth
#                                     edge would bend the light over all of a flat side to meet a short step
APART: float = 0.3                  # of a wall's thickness is left of it at any level: thinner, and one face would show in the other
EASED: float = 0.7                  # a wall that has less is tried again with this share of the slack
ACROSS: int = 12                    # columns looked at: more than one cut, flute or side of a pot has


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
    rows it then has. Its wall is `wall` thick. Rows that stay whatever their size: the top, what
    stands on the ground, the edge of the inner floor, where a colour ends, and `fixed`. With `corners`, the first
    columns of a footprint's corners, the columns between them that a flat side does without go too."""
    if not detail.slack:
        return mesh, rows
    outline = rows.outline
    last = len(outline) - 1
    n = (len(mesh.verts) - 2) // (last - 1)
    zones = [mesh.roles[k * n] for k in range(last)]
    ground = [k for k in range(1, last) if outline[k].z < 1e-6]
    rings = [mesh.verts[1 + (k - 1) * n:1 + k * n] for k in range(1, last)]
    stay = {rows.top, last - 1, *ground[:1], *ground[-1:], *fixed, *(k for k in range(1, last) if zones[k] != zones[k - 1])}
    slack = detail.slack
    while True:
        ks = [1 + i for i in detail.at_most(slack).kept(rings, [k - 1 for k in stay])]
        if slack < 0.05 * wall or _apart([rings[k - 1] for k in ks], ks.index(rows.top), wall):
            break
        slack *= EASED
    if corners is None:
        columns = list(range(n))
    else:
        lines = [[rings[k - 1][s % n] for k in ks] for s in range(n + 1)]
        columns = detail.kept(lines, corners)[:-1]      # both faces of a wall lose the same ones
    return _rebuilt(mesh, outline, n, ks, columns, zones), Rows(
        tuple(outline[k] for k in (0, *ks, last)), 1 + ks.index(rows.top))


def _apart(rings: Sequence[Sequence[Vec3]], top: int, wall: float) -> bool:
    """Whether the outside, the rings up to the place `top`, and the inside after it keep APART of the wall between
    them, across it, from the inner floor up to where the rim closes."""
    for s in range(min(ACROSS, len(rings[0]))):
        line = [(math.hypot(x, y), z) for x, y, z in (ring[s] for ring in rings)]
        outer, inner = Line(tuple(line[:top + 1])), Line(tuple(line[top:]))
        for z in (z for _, z in line if line[-1][1] <= z < line[top][1] - 1.5 * wall):
            if outer.narrowest(z) - inner.widest(z) < APART * wall:
                return False
    return True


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
    are an edge now (`_is_edge`)."""
    out = []
    for i, (a, b, c) in enumerate(zip(whole, whole[1:], whole[2:])):
        p, q, r = ((outline[k].r, 0.0, outline[k].z) for k in (a, b, c))
        if outline[b].sharp or _is_edge(p, q, r):
            out.append(i)
    return out


def _hard_columns(mesh: Mesh, n: int, columns: list[int], ks: list[int], outline: Sequence[OutlinePoint]) -> set[int]:
    """The columns where two flat sides of a pot meet. A round one has none: its sides are chords of one curve."""
    if len(columns) == n:
        return set()
    k = max(ks, key=lambda k: outline[k].r)
    ring = [mesh.verts[1 + (k - 1) * n + s] for s in columns]
    return {s for c, s in enumerate(columns) if _is_edge(ring[c - 1], ring[c], ring[(c + 1) % len(ring)])}


def _is_edge(p: Vec3, q: Vec3, r: Vec3) -> bool:
    """Whether a line through three points turns so at the middle one that it shades as an edge."""
    one, two = ([b - a for a, b in zip(*ends)] for ends in ((p, q), (q, r)))
    short, long = sorted((math.hypot(*one), math.hypot(*two)))
    turn = math.acos(max(-1.0, min(1.0, sum(a * b for a, b in zip(one, two)) / (short * long))))
    return turn > HARD or (turn > BESIDE[0] and long > BESIDE[1] * short)
