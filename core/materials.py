"""Shared role materials and per-asset colours.

Every family uses one material per role per scene (`<prefix><role>`), shared by
every asset built into it. The asset's own colours live in a corner colour
attribute (COLOR_ATTR) that the material reads and the GLB exports under the same name,
so a scene batches by material however many differently painted assets it holds.
"""
from collections.abc import Sequence

import bpy
import numpy as np

# The exporter names the colours COLOR_0 for a mesh's first material and by the attribute's
# own name for a later one, then writes white where the two differ: keep them the same.
COLOR_ATTR: str = "COLOR_0"
# the roles (a material's name after its prefix) a plain preview draws dark, as glass
GLASS_ROLES: tuple[str, ...] = ("glass", "curtain")


def hex_to_linear(hex_str: str) -> tuple[float, float, float]:
    """'#rrggbb' (sRGB) to linear RGB floats."""
    h = hex_str.lstrip("#")
    out: list[float] = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255.0
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return (out[0], out[1], out[2])


def role_material(name: str, roughness: float, metallic: float,
                  double_sided: bool = False) -> bpy.types.Material:
    """Get or create the shared material `name`. Its colour comes from COLOR_ATTR.

    The settings only apply when the material is first made; later calls with the
    same name return the existing material."""
    mat = bpy.data.materials.get(name)
    if mat is not None:
        return mat
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True  # still works in 5.2; deprecated only in 6.0
    if double_sided:
        mat.use_backface_culling = False   # exported as doubleSided
    nodes = mat.node_tree.nodes
    bsdf = nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    col = nodes.new("ShaderNodeVertexColor")
    col.layer_name = COLOR_ATTR
    col.location = (-300, 200)
    mat.node_tree.links.new(col.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


def paint(mesh: bpy.types.Mesh, colors: Sequence[tuple[float, float, float]]) -> None:
    """Write the colour of each face's material slot into the corner colour attribute."""
    attr = mesh.color_attributes.new(COLOR_ATTR, "FLOAT_COLOR", "CORNER")
    mesh.color_attributes.active_color = attr
    slots = np.empty(len(mesh.polygons), dtype=np.int32)
    mesh.polygons.foreach_get("material_index", slots)
    sizes = np.empty(len(mesh.polygons), dtype=np.int32)
    mesh.polygons.foreach_get("loop_total", sizes)
    rgba = np.array([(*c, 1.0) for c in colors], dtype=np.float32)
    attr.data.foreach_set("color", rgba[np.repeat(slots, sizes)].ravel())
