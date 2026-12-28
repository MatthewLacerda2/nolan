"""The solid of a profile at a coarser level: made whole, then without the rows and the columns that make
no difference there. Pure Python, no bpy.

What is left are points of the full surface, so nothing bulges out of it, and what a cut, a flute or a
handle does to a row is as it is at level 0. A corner whose round is gone shades hard.
"""
import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from core.mesh import Detail, Mesh, Vec3

from .profile import Line, OutlinePoint, Profile, from_segment

HARD: float = math.radians(30)      # the least turn between two faces that shades as an edge
BESIDE: tuple[float, float] = (math.radians(10), 4.0)   # and the least beside one this many times as long: a smooth
#                                     edge would bend the light over all of a flat side to meet a short step
APART: float = 0.3                  # of a wall's thickness is left of it at any level: thinner, and one face would show in the other
EASED: float = 0.7                  # a wall that has less is tried again with this share of the slack
RAISED: float = 0.05                # what stands out of the run between two creases by this share of it is a band or a groove
RUN: float = 10.0                   # a flat run is this many times as long as the slack, and BESIDE's times as what it ends at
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
    turned, gone = _turned(rows, detail.slack)
    stay = {rows.top, last - 1, *ground[:1], *ground[-1:], *turned, *_run_ends(outline, detail), *fixed, *(k for k in range(1, last) if zones[k] != zones[k - 1])}
    left = [k for k in range(1, last) if k in stay or k not in gone]
    slack = detail.slack
    while True:
        ks = [left[i] for i in detail.at_most(slack).kept([rings[k - 1] for k in left], [left.index(k) for k in stay])]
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


def rows_at(rows: Rows, heights: Iterable[float]) -> list[int]:
    """The rows of the outside nearest to some heights."""
    return [min(range(1, rows.top + 1), key=lambda k: abs(rows.outline[k].z - z)) for z in heights]


def _run_ends(outline: Sequence[OutlinePoint], detail: Detail) -> set[int]:
    """The rows where a flat run ends and a round begins. Without them the run would lean into the round: by less than
    the slack, but all of it would catch the light another way."""
    line = [[(p.r, 0.0, p.z)] for p in outline]
    ks = detail.at_most(detail.slack / RUN).kept(line)
    long = [math.dist(line[a][0], line[b][0]) for a, b in zip(ks, ks[1:])]
    return {k for one, k, two in zip(long, ks[1:], long[1:])
            if max(one, two) > max(RUN * detail.slack, BESIDE[1] * min(one, two))}


def _turned(rows: Rows, slack: float) -> tuple[set[int], set[int]]:
    """The rows of the outside's bands and grooves, which are alike and stay or go together: each one's two edges and
    its middle where they stand out by more than `slack`, and otherwise nothing, and all that is between their edges."""
    creases, found = [k for k in range(1, rows.top) if rows.outline[k].sharp], []
    for a, b in zip(creases, creases[1:]):
        p, q = ((rows.outline[k].r, rows.outline[k].z) for k in (a, b))
        far, k = max(((from_segment((rows.outline[k].r, rows.outline[k].z), p, q), k) for k in range(a + 1, b)), default=(0.0, a))
        if far > RAISED * math.dist(p, q):
            found.append((far, a, k, b))
    if max((far for far, *_ in found), default=0.0) > slack:
        return {k for _, *own in found for k in own}, set()
    return set(), {k for _, a, _, b in found for k in range(a + 1, b)}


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
    upright = [_hard_columns([mesh.verts[1 + (k - 1) * n + s] for s in columns], n) for k in ks]
    for i, (low, high) in enumerate(zip(ks, ks[1:])):
        for c, s in enumerate(columns):
            if (c in upright[i] and c in upright[i + 1]) or any((1 + (k - 1) * n + s, 1 + k * n + s) in was for k in range(low, high)):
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


def _hard_columns(ring: Sequence[Vec3], n: int) -> set[int]:
    """The places in a ring where two flat sides of a pot meet, or two of a rib or a flute that has lost its round. A plain
    round, whose `n` sides are chords of one curve and turn alike, has none."""
    hard = max(HARD, 1.5 * 2 * math.pi / n) if len(ring) == n else HARD
    return {c for c, p in enumerate(ring) if _is_edge(ring[c - 1], p, ring[(c + 1) % len(ring)], hard)}


def _is_edge(p: Vec3, q: Vec3, r: Vec3, hard: float = HARD) -> bool:
    """Whether a line through three points turns so at the middle one that it shades as an edge, as it does past `hard`."""
    one, two = ([b - a for a, b in zip(*ends)] for ends in ((p, q), (q, r)))
    short, long = sorted((math.hypot(*one), math.hypot(*two)))
    turn = math.acos(max(-1.0, min(1.0, sum(a * b for a, b in zip(one, two)) / (short * long))))
    return turn > hard or (turn > BESIDE[0] and long > BESIDE[1] * short)
