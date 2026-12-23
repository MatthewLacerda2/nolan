"""UV helpers."""
import bpy
import numpy as np


def box_uvs(mesh: bpy.types.Mesh) -> None:
    """Box-project UVs in metres (1 UV unit = 1 m), for tiling textures.

    u runs left to right as seen from outside the face, v runs up.
    """
    layer = mesh.uv_layers.new(name="UVMap")
    co = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
    mesh.vertices.foreach_get("co", co)
    corners = np.empty(len(mesh.loops), dtype=np.int32)
    mesh.loops.foreach_get("vertex_index", corners)
    x, y, z = co.reshape(-1, 3)[corners].T
    normals = np.empty(len(mesh.polygons) * 3, dtype=np.float32)
    mesh.polygons.foreach_get("normal", normals)
    sizes = np.empty(len(mesh.polygons), dtype=np.int32)
    mesh.polygons.foreach_get("loop_total", sizes)
    nx, ny, nz = np.repeat(normals.reshape(-1, 3), sizes, axis=0).T     # a row per corner
    ax, ay, az = abs(nx), abs(ny), abs(nz)
    faces = [(az >= ax) & (az >= ay), ax >= ay]     # up or down, sideways; else front or back
    u = np.select(faces, [x, np.where(nx > 0, y, -y)], np.where(ny > 0, -x, x))
    v = np.select(faces, [np.where(nz > 0, y, -y), z], z)
    layer.data.foreach_set("uv", np.stack((u, v), axis=1).ravel())
