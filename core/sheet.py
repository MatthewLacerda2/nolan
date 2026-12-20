"""Contact sheets: many assets on a grid in one scene, to judge variety in one image."""
import math
from collections.abc import Sequence

import bpy
from mathutils import Vector


def _bounds(objs: Sequence[bpy.types.Object]) -> tuple[Vector, Vector]:
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
    return (Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts))),
            Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts))))


def lay_out_grid(cells: Sequence[Sequence[Sequence[bpy.types.Object]]],
                 view: tuple[float, float, float], gap: float = 0.6) -> list[bpy.types.Object]:
    """Move assets onto a grid on the ground, as seen from direction `view`.

    `cells[row][col]` is the list of objects of one asset, built at the origin.
    Columns run across the picture; rows go back from the camera, spaced so that a
    row never hides the one behind it at the view's elevation. The grid is centred
    on the origin. Returns every object."""
    flat = [objs for row in cells for objs in row if objs]
    if not flat:
        return []
    d = Vector((view[0], view[1], 0.0))
    d = d.normalized() if d.length > 1e-6 else Vector((0.0, -1.0, 0.0))
    u = Vector((-d.y, d.x, 0.0))                 # across the picture
    elev = math.atan2(view[2], math.hypot(view[0], view[1]))
    ext_u = ext_d = height = 0.0
    for objs in flat:
        lo, hi = _bounds(objs)
        corners = [Vector((x, y, 0)) for x in (lo.x, hi.x) for y in (lo.y, hi.y)]
        ext_u = max(ext_u, max(c.dot(u) for c in corners) - min(c.dot(u) for c in corners))
        ext_d = max(ext_d, max(c.dot(d) for c in corners) - min(c.dot(d) for c in corners))
        height = max(height, hi.z)
    col_step = ext_u + gap
    # a row behind must clear the row in front of it in the picture
    row_step = ext_d + gap
    if elev > 0.02:
        row_step = max(row_step, ext_d + height / math.tan(elev) + gap)
    rows = len(cells)
    cols = max(len(r) for r in cells)
    out = []
    for i, row in enumerate(cells):
        for j, objs in enumerate(row):
            off = u * ((j - (cols - 1) / 2) * col_step) - d * ((i - (rows - 1) / 2) * row_step)
            for o in objs:
                o.location += off
                out.append(o)
    bpy.context.view_layer.update()
    return out


def render_sheet(path: str, assets: Sequence[Sequence[bpy.types.Object]], columns: int,
                 size: tuple[int, int] = (1280, 720), samples: int = 16,
                 view: tuple[float, float, float] = (0.7, -1.0, 0.4),
                 device: str | None = None, see_through: Sequence[str] = ()) -> str:
    """Lay `assets` (each a list of objects built at the origin) out in rows of
    `columns` and render them in one orthographic picture of `size` pixels. Returns
    the device used."""
    from .preview import render_preview
    cells = [assets[i:i + columns] for i in range(0, len(assets), columns)]
    objs = lay_out_grid(cells, view)
    lo, hi = _bounds(objs)
    # the grid is centred; the ground reaches past the picture's edges behind tall assets
    ground = 4 * max(abs(c) for c in (lo.x, lo.y, hi.x, hi.y)) + 4 * hi.z + 40.0
    return render_preview(path, objs, width=size[0], height=size[1], samples=samples,
                          device=device, view=view, see_through=see_through, ortho=True,
                          ground_size=ground)
