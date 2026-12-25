"""Turns a tree Plan into Blender objects. The only module of the family that needs bpy.

Two objects, one per material role: `Bark` (`Tree_bark`), and `Leaves` (`Tree_leaves`) on a tree
that has them. Both have their origin at the trunk's foot. A leaf is a single sheet seen from both
sides, so its material is double-sided.
"""
import bpy
import numpy as np

from core.materials import COLOR_ATTR, role_material
from core.mesh import Mesh
from core.objects import mesh_object

from .plan import Plan, plan_tree
from .spec import TreeSpec

PREFIX: str = "Tree_"
TAG: str = "tree_gen"           # custom property set on every generated object


def _painted(name: str, mesh: Mesh, colors: list, material: bpy.types.Material, collection) -> bpy.types.Object:
    """The object of a mesh with a colour per vertex, or per run of as many vertices each."""
    obj = mesh_object(name, mesh, collection, smooth=True)
    obj.data.materials.append(material)
    attr = obj.data.color_attributes.new(COLOR_ATTR, "FLOAT_COLOR", "CORNER")
    obj.data.color_attributes.active_color = attr
    corners = np.empty(len(obj.data.loops), dtype=np.int32)
    obj.data.loops.foreach_get("vertex_index", corners)
    rgba = np.ones((len(colors), 4), dtype=np.float32)
    rgba[:, :3] = colors
    attr.data.foreach_set("color", rgba[corners // (len(mesh.verts) // len(colors))].ravel())
    return obj


def build_tree(spec: TreeSpec, plan: Plan | None = None,
               collection: bpy.types.Collection | None = None) -> list[bpy.types.Object]:
    """Build the tree into `collection` (the scene's by default). Returns its objects."""
    plan = plan or plan_tree(spec)
    collection = collection or bpy.context.scene.collection
    mesh, colors, blended = plan.wood()
    bark = _painted("Bark", mesh, colors, role_material(f"{PREFIX}bark", 0.85, 0.0), collection)
    normals = np.zeros((len(mesh.verts), 3), dtype=np.float32)      # zero keeps Blender's own
    normals[list(blended)] = list(blended.values())
    bark.data.normals_split_custom_set_from_vertices(normals)
    objects = [bark]
    if plan.leaves:
        leaves = role_material(f"{PREFIX}leaves", 0.55, 0.0, double_sided=True)
        objects.append(_painted("Leaves", *plan.foliage(), leaves, collection))
    for obj in objects:
        obj[TAG] = True
        obj[f"{TAG}_kind"] = spec.kind
        obj[f"{TAG}_seed"] = spec.seed
    return objects
