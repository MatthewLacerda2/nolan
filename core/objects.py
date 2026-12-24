"""Turns a `core.mesh.Mesh` into a Blender object."""
from collections.abc import Mapping

import bpy

from .mesh import Mesh


def mesh_object(name: str, mesh: Mesh, collection: bpy.types.Collection | None = None,
                slots: Mapping[str, int] | None = None, smooth: bool = False) -> bpy.types.Object:
    """An object named `name`, linked into `collection` (the scene's by default), with the
    mesh's UVs in `UVMap` where it has any. `slots` gives each role its material slot; `smooth`
    shades it smooth but for the mesh's sharp edges."""
    me = bpy.data.meshes.new(name)
    me.from_pydata(list(mesh.verts), [], [list(f) for f in mesh.faces])
    if smooth:
        me.shade_smooth()
    if mesh.sharp:
        wanted = {tuple(sorted(e)) for e in mesh.sharp}
        attr = me.attributes.new("sharp_edge", "BOOLEAN", "EDGE")
        attr.data.foreach_set("value", [tuple(sorted(e.vertices)) in wanted for e in me.edges])
    if mesh.uvs:
        layer = me.uv_layers.new(name="UVMap")
        layer.data.foreach_set("uv", [c for corners in mesh.uvs for uv in corners for c in uv])
    if slots:
        me.polygons.foreach_set("material_index", [slots[role] for role in mesh.roles])
    me.update()
    obj = bpy.data.objects.new(name, me)
    (collection or bpy.context.scene.collection).objects.link(obj)
    return obj
