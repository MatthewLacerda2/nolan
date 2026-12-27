"""The Blender object of a plant's wood or leaves, painted by the vertex. The only module of core/vegetation that needs bpy."""
import bpy
import numpy as np

from core.materials import COLOR_ATTR
from core.mesh import Mesh, Vec3
from core.objects import mesh_object


def painted(name: str, mesh: Mesh, colors: list[Vec3], material: bpy.types.Material,
            collection: bpy.types.Collection | None = None, normals: dict[int, Vec3] | None = None) -> bpy.types.Object:
    """The object of a mesh with a colour per vertex, or per run of as many vertices each. `normals` has those of some
    vertices, as `wood.wood_mesh` gives them for its blends; the rest are Blender's own."""
    obj = mesh_object(name, mesh, collection, smooth=True)
    obj.data.materials.append(material)
    attr = obj.data.color_attributes.new(COLOR_ATTR, "FLOAT_COLOR", "CORNER")
    obj.data.color_attributes.active_color = attr
    corners = np.empty(len(obj.data.loops), dtype=np.int32)
    obj.data.loops.foreach_get("vertex_index", corners)
    rgba = np.ones((len(colors), 4), dtype=np.float32)
    rgba[:, :3] = colors
    attr.data.foreach_set("color", rgba[corners // (len(mesh.verts) // len(colors))].ravel())
    if normals is not None:
        custom = np.zeros((len(mesh.verts), 3), dtype=np.float32)       # zero keeps Blender's own
        if normals:
            custom[list(normals)] = list(normals.values())
        obj.data.normals_split_custom_set_from_vertices(custom)
    return obj
