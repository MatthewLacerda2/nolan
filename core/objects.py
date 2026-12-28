"""Turns a `core.mesh.Mesh` into a Blender object, and marks an object as a family's."""
from collections.abc import Mapping

import bpy

from .mesh import Mesh

INT_LIMIT: int = 2 ** 31        # a Blender integer property holds -INT_LIMIT to INT_LIMIT - 1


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


def weighed_object(name: str, mesh: Mesh, collection: bpy.types.Collection, angle: float) -> bpy.types.Object:
    """The same, softly shaded but where an edge turns more than `angle` or the mesh says so, its soft edges aside; its wide faces are kept flat, by
    weighing each normal by its face's area. It has no material yet."""
    obj = mesh_object(name, mesh, collection, smooth=True)
    obj.data.set_sharp_from_angle(angle=angle)
    told = {tuple(sorted(e)): hard for some, hard in ((mesh.sharp, True), (mesh.soft, False)) for e in some}
    if told:
        for edge in obj.data.edges:
            if (hard := told.get(tuple(sorted(edge.vertices)))) is not None:
                edge.use_edge_sharp = hard
    weigh = obj.modifiers.new("weigh", "WEIGHTED_NORMAL")
    weigh.keep_sharp = True
    flat = bpy.data.meshes.new_from_object(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    old = obj.data
    obj.modifiers.clear()
    obj.data = flat
    bpy.data.meshes.remove(old)
    flat.name = obj.name
    flat.materials.clear()
    return obj


def stamp(obj: bpy.types.Object, tag: str, **properties: bool | int | str) -> None:
    """Marks `obj` with its family's custom properties: `tag` itself, True, and `<tag>_<name>` for
    each of `properties`. A whole number too large for Blender's integer property (a big seed) is
    kept as its decimal text; the sidecar has the number."""
    obj[tag] = True
    for name, value in properties.items():
        fits = not isinstance(value, int) or -INT_LIMIT <= value < INT_LIMIT
        obj[f"{tag}_{name}"] = value if fits else str(value)
