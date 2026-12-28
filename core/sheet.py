"""Contact sheets: many assets in one picture, to judge variety and find what is broken."""
import math
import os
import tempfile
from collections.abc import Sequence

import bpy
import numpy as np
from mathutils import Vector

from .preview import Frame, Renderer, choose_renderer, render_preview, shared_frame
from .rules import FLOOR, Side
from .views import DEFAULT_VIEW, DIRECTIONS

COLUMNS, ROWS = 8, 6        # of a full sheet
CELL_MAX = (300, 400)       # pixels, one asset's part of a sheet: a full one is 2400 wide
CELL_MIN = 80               # pixels, room for the label of a slender asset
LABEL_SIZE = 24             # pixels
BLANK = 0.75                # the lines between cells, and the cells past the last asset
STAMPS = ("camera", "date", "filename", "frame", "frame_range", "hostname", "lens", "marker",
          "memory", "note", "render_time", "scene", "sequencer_strip", "time")

GAP_SHARE: float = 0.15     # the default gap between cells, as a share of the largest asset


def _bounds(objs: Sequence[bpy.types.Object]) -> tuple[Vector, Vector]:
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
    return (Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts))),
            Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts))))


def lay_out_grid(cells: Sequence[Sequence[Sequence[bpy.types.Object]]],
                 view: tuple[float, float, float], gap: float | None = None) -> list[bpy.types.Object]:
    """Move assets onto a grid on the ground, as seen from direction `view`.

    `cells[row][col]` is the list of objects of one asset, built at the origin.
    Columns run across the picture; rows go back from the camera, spaced so that a
    row never hides the one behind it at the view's elevation. The grid is centred
    on the origin. `gap` is the space between cells, by default GAP_SHARE of the largest
    asset's footprint, so a sheet of cups is spaced like a sheet of buildings. Returns
    every object."""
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
    if gap is None:
        gap = GAP_SHARE * max(ext_u, ext_d)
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


def _cell_size(frame: Frame, view: str) -> tuple[int, int]:
    """(width, height) in pixels of one cell: the shape of what `frame` holds as `view`
    sees it, within CELL_MAX."""
    if view not in DIRECTIONS:                  # the camera stands among the assets
        return CELL_MAX[0], CELL_MAX[0] * 3 // 4
    d = Vector(DIRECTIONS[view]).normalized()
    right = Vector((0.0, 0.0, 1.0)).cross(d).normalized()
    up = d.cross(right)
    across, high = (max(c.dot(axis) for c in frame.corners)
                    - min(c.dot(axis) for c in frame.corners) for axis in (right, up))
    scale = min(CELL_MAX[0] / across, CELL_MAX[1] / high)
    return max(CELL_MIN, round(across * scale)), max(CELL_MIN, round(high * scale))


def _read_pixels(path: str) -> np.ndarray:
    """A picture's rows from the top, RGBA."""
    image = bpy.data.images.load(path)
    width, height = image.size
    flat = np.empty(width * height * 4, dtype=np.float32)
    image.pixels.foreach_get(flat)
    bpy.data.images.remove(image)
    return flat.reshape(height, width, 4)[::-1]


def _write_pixels(path: str, pixels: np.ndarray) -> None:
    height, width = pixels.shape[:2]
    image = bpy.data.images.new("Sheet", width, height)
    image.pixels.foreach_set(pixels[::-1].ravel())
    image.file_format = "PNG"
    image.save(filepath=path)
    bpy.data.images.remove(image)


def save_asset(path: str, objs: Sequence[bpy.types.Object]) -> None:
    """Keep one asset's objects in a small .blend, for `load_asset` in another scene or
    process."""
    bpy.data.libraries.write(path, set(objs))


def load_asset(path: str) -> list[bpy.types.Object]:
    """Put the objects `save_asset` kept into this scene. A material that is already here
    under its name (`core.materials.role_material`) is shared, not copied as `<name>.001`: a
    preview tells glass and `see_through` by the name."""
    with bpy.data.libraries.load(path, link=False) as (kept, here):
        names = list(kept.materials)
        # Blender puts the materials in place of the names in the list it is given
        here.materials, here.objects = list(names), list(kept.objects)
    for name, material in zip(names, here.materials):
        shared = bpy.data.materials[name]
        if material != shared:
            material.user_remap(shared)
            bpy.data.materials.remove(material)
    for obj in here.objects:
        bpy.context.scene.collection.objects.link(obj)
    return list(here.objects)


def render_sheet(path: str, assets: Sequence[Sequence[bpy.types.Object]],
                 labels: Sequence[str], view: str = DEFAULT_VIEW, samples: int = 16,
                 engine: str | None = None, device: str | None = None,
                 see_through: Sequence[str] = (), plain: bool = False, sides: Sequence[Side] | None = None,
                 columns: int = COLUMNS, cell_size: tuple[int, int] | None = None) -> Renderer:
    """One picture of `assets` (each a list of objects built at the origin, all in this
    scene), `columns` to a row, each with its label (its seed) in the corner. A cell is
    `cell_size` pixels (width, height), by default the shape of the largest asset within CELL_MAX.

    Every asset is rendered on its own, from the same angle at the same scale, so sizes
    compare, any view of core/views.py works and the graphics card holds one asset at a
    time. `engine`, `device`, `plain` and `see_through` are `render_preview`'s, and `sides`
    its `side` for each asset, the floor for all by default. Returns what drew the last of them."""
    if not assets or len(assets) != len(labels):
        raise ValueError(f"a sheet needs assets and one label each, "
                         f"not {len(assets)} and {len(labels)}")
    sides = sides or [FLOOR] * len(assets)
    frame = shared_frame(assets, view)
    width, height = cell_size or _cell_size(frame, view)
    columns = min(columns, len(assets))
    rows = math.ceil(len(assets) / columns)
    sheet = np.full((rows * height, columns * width, 4), BLANK, dtype=np.float32)
    sheet[..., 3] = 1.0

    used = choose_renderer(engine, device)
    # an object with no coarser level is in the cells of several
    homes = [(o, o.hide_render, o.users_collection) for o in dict.fromkeys(o for objs in assets for o in objs)]
    stage = bpy.context.scene.collection
    render = bpy.context.scene.render
    for name in STAMPS:         # Blender's own burned-in text, showing the label alone
        setattr(render, f"use_stamp_{name}", name == "note")
    render.use_stamp, render.use_stamp_labels = True, False
    render.stamp_font_size = LABEL_SIZE
    # the best denoising takes two thirds of a cell's time and shows no more at this size
    cycles = bpy.context.scene.cycles
    cycles.denoising_quality, cycles.denoising_prefilter = "FAST", "NONE"
    render.stamp_foreground, render.stamp_background = (1, 1, 1, 1), (0, 0, 0, 0.6)
    try:
        for o, _was, collections in homes:      # out of the scene: hidden ones still slow a render
            o.hide_render = False
            for c in collections:
                c.objects.unlink(o)
        with tempfile.TemporaryDirectory(prefix="nolan_sheet_") as tmp:
            cell = os.path.join(tmp, "cell.png")
            for i, (objs, label, side) in enumerate(zip(assets, labels, sides, strict=True)):
                for o in objs:
                    stage.objects.link(o)
                render.stamp_note_text = label
                used = render_preview(cell, objs, width=width, height=height,
                                      samples=samples, engine=used.engine, device=used.device,
                                      view=view, see_through=see_through,
                                      ortho=view in DIRECTIONS, plain=plain, frame=frame, side=side)
                for o in objs:
                    stage.objects.unlink(o)
                top, left = i // columns * height, i % columns * width
                # a line of BLANK stays between cells
                sheet[top:top + height - 1, left:left + width - 1] = (
                    _read_pixels(cell)[:-1, :-1])
    finally:
        render.use_stamp = False
        for o, was, collections in homes:
            o.hide_render = was
            if stage.objects.get(o.name) == o:      # of a cell that failed
                stage.objects.unlink(o)
            for c in collections:
                c.objects.link(o)
    _write_pixels(path, sheet)
    return used
