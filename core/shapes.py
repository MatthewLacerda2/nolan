"""Mesh primitives built straight into a BMesh."""
from collections.abc import Sequence

import bmesh

from .mesh import BOX_FACES, box_corners


def add_box(bm: bmesh.types.BMesh, lo: tuple[float, float, float],
            hi: tuple[float, float, float], faces: Sequence[str] | None = None) -> None:
    """Add an axis-aligned box with outward-facing winding. `faces` limits which
    sides are built ("-x" ... "+z"); None builds all six."""
    corners = box_corners(lo, hi)
    wanted = [BOX_FACES[f] for f in (faces if faces is not None else BOX_FACES)]
    verts: dict[int, bmesh.types.BMVert] = {}
    for idx in wanted:
        for i in idx:
            if i not in verts:
                verts[i] = bm.verts.new(corners[i])
        bm.faces.new([verts[i] for i in idx])
