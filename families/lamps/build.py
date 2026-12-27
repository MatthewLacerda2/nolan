"""Turns a lamp Plan into Blender objects. The only module of the family that needs bpy.

One object per role that the lamp has, `Frame`, `Body`, `Shade`, `Sleeve`, `Cord` and `Bulb`, each the closed meshes of its parts, all with
the lamp's own origin. A material is shared by role and surface (`Lamp_shade_linen`): what glows, `Bulb` and a lit `Shade`, is so an object
and a material of its own. Colours are in `COLOR_0`.
"""
import math

import bpy

from core.materials import COLOR_ATTR, hex_to_linear, role_material
from core.mesh import Mesh
from core.objects import mesh_object, stamp

from .finishes import CLEAR, SURFACES
from .plan import Finish, Plan, plan_lamp
from .spec import LampSpec

PREFIX: str = "Lamp_"
TAG: str = "lamp_gen"           # custom property set on every generated object
HARD: float = math.radians(42)  # an edge that turns more than this is shaded hard


def _object(role: str, mesh: Mesh, finish: Finish, collection) -> bpy.types.Object:
    """The object of a role: softly shaded, its wide faces kept flat by weighing each normal by its face's area."""
    obj = mesh_object(role.capitalize(), mesh, collection, smooth=True)
    obj.data.set_sharp_from_angle(angle=HARD)
    weigh = obj.modifiers.new("weigh", "WEIGHTED_NORMAL")
    weigh.keep_sharp = True
    flat = bpy.data.meshes.new_from_object(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    old = obj.data
    obj.modifiers.clear()
    obj.data = flat
    bpy.data.meshes.remove(old)
    flat.name = obj.name
    s = SURFACES[finish.surface]
    material = role_material(f"{PREFIX}{role}_{finish.surface}", s.roughness, s.metallic)
    if finish.surface == "clear":       # exported as alpha that blends
        material.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = CLEAR
    flat.materials.clear()
    flat.materials.append(material)
    attr = flat.color_attributes.new(COLOR_ATTR, "FLOAT_COLOR", "CORNER")
    flat.color_attributes.active_color = attr
    one, two = ((*hex_to_linear(c), 1.0) for c in finish.colours)
    attr.data.foreach_set("color", [c for face, zone in zip(mesh.faces, mesh.roles) for c in (one if zone == role else two) * len(face)])
    return obj


def build_lamp(spec: LampSpec, plan: Plan | None = None, collection: bpy.types.Collection | None = None) -> list[bpy.types.Object]:
    """Build the lamp into `collection` (the scene's by default). Returns its objects."""
    plan = plan or plan_lamp(spec)
    collection = collection or bpy.context.scene.collection
    objects = [_object(role, mesh, plan.finishes[role], collection) for role, mesh in plan.meshes().items()]
    for obj in objects:
        stamp(obj, TAG, kind=spec.kind, style=plan.variants.style, seed=spec.seed)
    return objects
