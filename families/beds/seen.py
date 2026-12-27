"""What meshes are from straight above or below: the finished bed, measured. Pure Python."""
import math
from collections.abc import Iterable
from itertools import pairwise

from core.mesh import Mesh, Vec2

STEP = 0.02             # between two places looked at, m
OFF: Vec2 = (0.37, 0.41)        # where in its cell each is, off the lines that meshes are laid out on

Seen = dict[tuple[int, int], tuple[float, bool]]


def seen(meshes: Iterable[Mesh], below: bool = False, step: float = STEP) -> Seen:
    """By the place, its height where a line from straight above (or `below`) first meets a mesh, and whether it meets the outside
    of a face there: it does not where the far side of a closed mesh comes through its near one."""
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
                for i in range(i0, i1 + 1):
                    for j in range(j0, j1 + 1):
                        u = ((i - ax) * (cy - ay) - (j - ay) * (cx - ax)) / turn
                        v = ((bx - ax) * (j - ay) - (by - ay) * (i - ax)) / turn
                        if u >= 0.0 and v >= 0.0 and u + v <= 1.0:
                            z, old = az + u * (bz - az) + v * (cz - az), get((i, j))
                            if old is None or z > old[0]:
                                out[i, j] = z, sign * turn > 0
    return {at: (sign * z, outside) for at, (z, outside) in out.items()}


def place(at: tuple[int, int], step: float = STEP) -> Vec2:
    return (at[0] + OFF[0]) * step, (at[1] + OFF[1]) * step
