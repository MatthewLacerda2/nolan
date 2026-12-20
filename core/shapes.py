"""Mesh primitives built straight into a BMesh."""
from collections.abc import Sequence

import bmesh

# box corner indices and the face (outward winding) for each side
BOX_FACES: dict[str, tuple[int, int, int, int]] = {
    "-z": (0, 3, 2, 1), "+z": (4, 5, 6, 7), "-y": (0, 1, 5, 4),
    "+x": (1, 2, 6, 5), "+y": (2, 3, 7, 6), "-x": (3, 0, 4, 7),
}


def add_box(bm: bmesh.types.BMesh, lo: tuple[float, float, float],
            hi: tuple[float, float, float], faces: Sequence[str] | None = None) -> None:
    """Add an axis-aligned box with outward-facing winding. `faces` limits which
    sides are built ("-x" ... "+z"); None builds all six."""
    x0, y0, z0 = lo
    x1, y1, z1 = hi
    corners = ((x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
               (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1))
    wanted = [BOX_FACES[f] for f in (faces if faces is not None else BOX_FACES)]
    verts: dict[int, bmesh.types.BMVert] = {}
    for idx in wanted:
        for i in idx:
            if i not in verts:
                verts[i] = bm.verts.new(corners[i])
        bm.faces.new([verts[i] for i in idx])
