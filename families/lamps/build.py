"""Turns a lamp Plan into Blender objects. The only module of the family that needs bpy.

One object per role that the lamp has, `Frame`, `Body`, `Shade`, `Sleeve`, `Cord` and `Bulb`, each the closed meshes of its parts, all with
the lamp's own origin. A material is shared by role and surface (`Lamp_shade_linen`): what glows, `Bulb` and a lit `Shade`, is so an object
and a material of its own. Colours are in `COLOR_0`.
"""
import bpy

from core.materials import COLOR_ATTR, hex_to_linear, role_material
from core.mesh import Mesh
from core.objects import stamp, weighed_object

from .finishes import CLEAR, SURFACES
from .plan import Finish, Plan, plan_lamp
from .spec import LampSpec

PREFIX: str = "Lamp_"
TAG: str = "lamp_gen"           # custom property set on every generated object


def _object(role: str, mesh: Mesh, finish: Finish, angle: float, collection) -> bpy.types.Object:
    """The object of a role."""
    obj = weighed_object(role.capitalize(), mesh, collection, angle)
    flat = obj.data
    s = SURFACES[finish.surface]
    material = role_material(f"{PREFIX}{role}_{finish.surface}", s.roughness, s.metallic)
    if finish.surface == "clear":       # exported as alpha that blends
        material.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = CLEAR
    flat.materials.append(material)
    attr = flat.color_attributes.new(COLOR_ATTR, "FLOAT_COLOR", "CORNER")
    flat.color_attributes.active_color = attr
    one, two = ((*hex_to_linear(c), 1.0) for c in finish.colours)
    attr.data.foreach_set("color", [c for face, zone in zip(mesh.faces, mesh.roles) for c in (one if zone == role else two) * len(face)])
    return obj


def build_lamp(spec: LampSpec, plan: Plan | None = None, collection: bpy.types.Collection | None = None, level: int = 0) -> list[bpy.types.Object]:
    """Build the lamp at a level of detail into `collection` (the scene's by default). Returns its objects."""
    plan = plan or plan_lamp(spec)
    collection = collection or bpy.context.scene.collection
    objects = [_object(role, mesh, plan.finishes[role], plan.hard(role), collection) for role, mesh in plan.meshes(level).items()]
    for obj in objects:
        stamp(obj, TAG, kind=spec.kind, style=plan.variants.style, seed=spec.seed)
    return objects
