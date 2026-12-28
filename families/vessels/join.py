"""A vessel and its handle as one closed mesh. Pure Python, no bpy.

The turned body is a grid of rows and columns. Where the handle meets it, a patch of that grid
is left out and the gap is stitched to the handle's end, which lies on the wall and leaves it
along a fillet. So the join has no seam to clean, and no face thinner than those round it.
"""
import math
from dataclasses import replace

from core.mesh import FULL, Detail, Mesh, Vec3

from .coarser import Rows, coarser, rows_at, rows_of
from .handle import Handle
from .profile import Profile, solid
from .relief import Cut, smooth

THICK: float = 0.35         # of a handle's thickness: a coarser one's surface moves by less, m
CLEAR: float = 0.001        # the least gap between a patch's edge and the handle's end, m
RUN_OUT: float = 0.026      # a groove or a band beside a patch comes to nothing over this much wall, m
RUN_BY: float = 0.0006      # and one this far over or under it is whole, m


def cup_mesh(profile: Profile, zones, cut: Cut | None, handle: Handle | None, wall: float, detail: Detail = FULL) -> Mesh:
    """The body, `wall` thick where it is thinnest, with its handle joined to it."""
    body, rows = solid(profile, zones, detail, cut), rows_of(profile)
    fixed = joint_rows(body, rows, handle, detail) if handle else []
    if cut:
        fixed += rows_at(rows, (cut.hi - cut.fade, cut.hi, cut.hi + cut.arch))       # a cut ends where it did
    body, rows = coarser(body, rows, detail, wall, fixed)
    return body if handle is None else joined_to(body, rows, handle, detail)


def joint_rows(body: Mesh, rows: Rows, handle: Handle, detail: Detail) -> list[int]:
    """The rows of `body` that the patches of its handle's two ends lie between, which every level keeps."""
    rings, heights = handle.rings(detail), [p.z for p in rows.outline[:rows.top + 1]]
    n = (len(body.verts) - 2) // (len(rows.outline) - 2)
    return [k for ring in (rings[0], rings[-1]) for k in _patch(ring, heights, n)[:2]]


def joined_to(body: Mesh, rows: Rows, handle: Handle, detail: Detail) -> Mesh:
    """`body`, the round solid of `rows`, with `handle` joined to it."""
    outline = rows.outline
    n = (len(body.verts) - 2) // (len(outline) - 2)
    rings = handle.rings(detail)
    kept = detail.at_most(THICK * handle.section[0]).kept(rings)
    rings = [rings[i] for i in kept]
    heights = [p.z for p in outline[:rows.top + 1]]
    front = round(0.75 * n)         # the column at +X, as the seam is at +Y

    verts, faces, roles, uvs = list(body.verts), [], [], []
    left_out: set[int] = set()
    around = max(u for f in body.uvs[n:2 * n] for u, _ in f)
    run = [0.0]                     # the UVs' V of each row
    for p, q in zip(outline, outline[1:]):
        run.append(run[-1] + math.dist((p.r, p.z), (q.r, q.z)))

    def wall_uv(p: Vec3) -> tuple[float, float]:
        turn = (math.atan2(p[1], p[0]) / (2 * math.pi) - 0.25) % 1.0
        k = next(k for k in range(first, len(heights) - 1) if heights[k + 1] >= p[2])
        return around * turn, run[k] + (run[k + 1] - run[k]) * (p[2] - heights[k]) / (heights[k + 1] - heights[k])

    patches = [_patch(ring, heights, n) for ring in (rings[0], rings[-1])]
    first = _first_row(heights, handle)
    _run_out(verts, heights, first, n, patches, handle)
    ids = []
    for ring in rings:
        ids.append(list(range(len(verts), len(verts) + len(ring))))
        verts += ring
    for (below, above, half), loop in zip(patches, (ids[0], ids[-1][::-1])):
        s0, s1 = front - half, front + half
        left_out |= {k * n + s % n for k in range(below, above) for s in range(s0, s1)}
        # the patch's edge, anticlockwise seen from outside: below, up the +Y side, above, down
        edge = ([(below, s) for s in range(s0, s1)] + [(k, s1) for k in range(below, above)]
                + [(above, s) for s in range(s1, s0, -1)] + [(k, s0) for k in range(above, below, -1)])
        outer = [1 + (k - 1) * n + s % n for k, s in edge]
        made = _stitched(outer, loop, verts)
        faces += made
        uvs += [tuple(wall_uv(verts[i]) for i in f) for f in made]

    walk = [0.0]
    for p, q in zip(handle.path, handle.path[1:]):
        walk.append(walk[-1] + math.dist(p, q))
    walk = [walk[0] - 0.001, *walk, walk[-1] + 0.001]
    walk = [walk[i] for i in kept]
    middle = rings[len(rings) // 2]
    girth = [0.0]
    for p, q in zip(middle, (*middle[1:], middle[0])):
        girth.append(girth[-1] + math.dist(p, q))
    for i, (one, two) in enumerate(zip(ids, ids[1:])):
        for k in range(len(one)):
            j = (k + 1) % len(one)
            faces.append((one[k], one[j], two[j], two[k]))
            uvs.append(((girth[k], walk[i]), (girth[k + 1], walk[i]), (girth[k + 1], walk[i + 1]), (girth[k], walk[i + 1])))
    kept = [i for i in range(len(body.faces)) if i not in left_out]
    roles = [body.roles[i] for i in kept] + ["outer"] * len(faces)
    return _without_loose(replace(body, verts=tuple(verts), faces=(*(body.faces[i] for i in kept), *faces),
                                  roles=tuple(roles), uvs=(*(body.uvs[i] for i in kept), *uvs)))


def _patch(ring: list[Vec3], heights: list[float], n: int) -> tuple[int, int, int]:
    """The rows under and over the handle's end `ring`, and how many columns on each side of +X."""
    low, high = min(p[2] for p in ring) - CLEAR, max(p[2] for p in ring) + CLEAR
    below = max(k for k in range(1, len(heights)) if heights[k] <= low + 1e-6)
    above = min(k for k in range(below, len(heights)) if heights[k] >= high - 1e-6)
    wide = max(math.atan2(abs(p[1]) + CLEAR, p[0]) for p in ring)
    return below, above, math.ceil(wide / (2 * math.pi / n) + (0.75 * n) % 1.0)


def _first_row(heights: list[float], handle: Handle) -> int:
    """The row where the wall starts, over the foot and the round of its corner. The underside may be
    recessed higher than that, so the row is looked for from the rim down."""
    return next(k for k in range(len(heights) - 1, 0, -1) if heights[k - 1] < handle.wall.points[1][1] - 1e-9)


def _run_out(verts: list[Vec3], heights: list[float], first: int, n: int, patches, handle: Handle) -> None:
    """Bands and grooves that meet a patch ease into the plain wall beside it, over RUN_OUT;
    those that pass over, under or between the patches go round unbroken."""
    front, wall = round(0.75 * n), handle.wall
    for k, z in enumerate(heights):
        if k < first or z > wall.points[-2][1]:
            continue            # the foot, and the rim's round
        plain = wall.at(z)
        for s in range(n):
            i = 1 + (k - 1) * n + s
            x, y, _ = verts[i]
            away = min(math.hypot(max(0, abs(s - front) - half) * 2 * math.pi / n * plain / RUN_OUT,
                                  max(0.0, heights[below] - z, z - heights[above]) / RUN_BY)
                       for below, above, half in patches)
            to = 1 + (plain / math.hypot(x, y) - 1) * (1 - smooth(away))
            verts[i] = (x * to, y * to, z)


def _stitched(outer: list[int], inner: list[int], verts: list[Vec3]) -> list[tuple[int, int, int]]:
    """Triangles between two rings of points on the wall, one inside the other, both anticlockwise
    seen from outside: each step goes on along the ring whose next point is less far round."""
    ys, zs = zip(*(verts[i][1:] for i in inner))
    y, z = (min(ys) + max(ys)) / 2, (min(zs) + max(zs)) / 2
    a, b = max(ys) - min(ys), max(zs) - min(zs)     # round is round for the inner one

    def turned(ring: list[int]) -> tuple[list[int], list[float]]:
        turns = [math.atan2((verts[i][2] - z) / b, (verts[i][1] - y) / a) % (2 * math.pi) for i in ring]
        first = turns.index(min(turns))
        return ring[first:] + ring[:first], turns[first:] + turns[:first] + [turns[first] + 2 * math.pi]
    (outer, far), (inner, near) = turned(outer), turned(inner)
    faces, i, j = [], 0, 0
    while i < len(outer) or j < len(inner):
        o, r = outer[i % len(outer)], inner[j % len(inner)]
        if j == len(inner) or (i < len(outer) and far[i] + far[i + 1] <= near[j] + near[j + 1]):
            i += 1
            faces.append((o, outer[i % len(outer)], r))
        else:
            j += 1
            faces.append((o, inner[j % len(inner)], r))
    return faces


def _without_loose(mesh: Mesh) -> Mesh:
    """The mesh less the points no face uses, and the hard edges that went with them."""
    used = sorted({i for f in mesh.faces for i in f})
    place = {old: new for new, old in enumerate(used)}
    return replace(mesh, verts=tuple(mesh.verts[i] for i in used),
                   faces=tuple(tuple(place[i] for i in f) for f in mesh.faces),
                   sharp=tuple((place[a], place[b]) for a, b in mesh.sharp if a in place and b in place))
