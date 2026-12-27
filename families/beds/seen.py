"""What meshes are from straight above or below: the finished bed, measured. Pure Python."""
import math
from collections.abc import Iterable
from dataclasses import replace
from itertools import pairwise

from core.mesh import Mesh, Vec2

STEP = 0.02             # between two places looked at, m
FINE = 0.01             # and where a thin bar counts
OFF: Vec2 = (0.37, 0.41)        # where in its cell each is, off the lines that meshes are laid out on

Seen = dict[tuple[int, int], tuple[float, float]]


def seen(meshes: Iterable[Mesh], below: bool = False, step: float = STEP) -> Seen:
    """By the place, its height where a line from straight above (or `below`) first meets a mesh, and how squarely it meets the face
    there: 1 on a level one, near 0 on one seen edge on, and less than 0 from the inside of a mesh."""
    sign, out = -1.0 if below else 1.0, {}
    (dx, dy), get = OFF, out.get
    for mesh in meshes:
        verts = [(x / step - dx, y / step - dy, sign * z) for x, y, z in mesh.verts]
        for face in mesh.faces:
            ax, ay, az = verts[face[0]]
            for b, c in pairwise(face[1:]):
                (bx, by, bz), (cx, cy, cz) = verts[b], verts[c]
                j0, j1 = math.ceil(min(ay, by, cy)), math.floor(max(ay, by, cy))
                i0, i1 = math.ceil(min(ax, bx, cx)), math.floor(max(ax, bx, cx))
                if i0 > i1 or j0 > j1:
                    continue
                turn = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
                if abs(turn) < 1e-12:
                    continue
                one, two = (by - ay) * (cz - az) - (bz - az) * (cy - ay), (bz - az) * (cx - ax) - (bx - ax) * (cz - az)
                square = sign * turn / math.sqrt(turn * turn + (one * one + two * two) / (step * step))
                for i in range(i0, i1 + 1):
                    for j in range(j0, j1 + 1):
                        u = ((i - ax) * (cy - ay) - (j - ay) * (cx - ax)) / turn
                        v = ((bx - ax) * (j - ay) - (by - ay) * (i - ax)) / turn
                        if u >= 0.0 and v >= 0.0 and u + v <= 1.0:
                            z, old = az + u * (bz - az) + v * (cz - az), get((i, j))
                            if old is None or z > old[0]:
                                out[i, j] = z, square
    return {at: (sign * z, square) for at, (z, square) in out.items()}


def place(at: tuple[int, int], step: float = STEP) -> Vec2:
    return (at[0] + OFF[0]) * step, (at[1] + OFF[1]) * step


def height(some: Seen, x: float, y: float) -> float:
    """Of the place that was looked at nearest to one."""
    return some[round(x / STEP - OFF[0]), round(y / STEP - OFF[1])][0]


def from_front(meshes: Iterable[Mesh]) -> Seen:
    """What a line from the foot of the bed meets first, by the place across and up: how far back that is."""
    turned = (replace(m, verts=tuple((x, z, -y) for x, y, z in m.verts)) for m in meshes)
    return {at: (-near, square) for at, (near, square) in seen(turned, step=FINE).items()}


def clear_of(mesh: Mesh, y: float) -> Mesh:
    """The faces of a mesh that are further to the head than `y`."""
    return replace(mesh, faces=tuple(f for f in mesh.faces if mesh.verts[f[0]][1] > y))


def through(over: Seen, under: Seen) -> float:
    """How far a thing comes up through another that should be over it, at most, square to the two: a face seen edge on is near all along it."""
    return max(((z - over[at][0]) * min(abs(square), abs(over[at][1])) for at, (z, square) in under.items() if at in over), default=0.0)
