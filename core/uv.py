"""UV helpers."""
import bpy


def box_uvs(mesh: bpy.types.Mesh) -> None:
    """Box-project UVs in metres (1 UV unit = 1 m), for tiling textures.

    u runs left to right as seen from outside the face, v runs up.
    """
    layer = mesh.uv_layers.new(name="UVMap")
    for poly in mesh.polygons:
        n = poly.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for li in poly.loop_indices:
            co = mesh.vertices[mesh.loops[li].vertex_index].co
            if az >= ax and az >= ay:
                uv = (co.x, co.y if n.z > 0 else -co.y)
            elif ax >= ay:
                uv = (co.y if n.x > 0 else -co.y, co.z)
            else:
                uv = (-co.x if n.y > 0 else co.x, co.z)
            layer.data[li].uv = uv
