"""Turns a cabinet Plan into Blender objects. The only module of the family that needs bpy.

One object per role that the cabinet has (`ROLES` of plan.py: `Frame`, `Body`, `Front` and so on), each the closed meshes of
its parts, its origin on z = 0 under the middle of the case; of a kitchen, against the wall under the middle of its run. A material is shared by role and surface
(`Cabinet_top_wood`, `Cabinet_top_stone`): the role says what the part is, the surface what it is of. Colours are in `COLOR_0`.
"""
import math

import bpy

from core.materials import hex_to_linear, paint, role_material
from core.mesh import Mesh
from core.objects import mesh_object, stamp

from .finishes import SURFACES
from .plan import Finish, Plan, plan_cabinet
from .spec import CabinetSpec

PREFIX: str = "Cabinet_"
TAG: str = "cabinet_gen"          # custom property set on every generated object
HARD: float = math.radians(50)  # an edge that turns more than this is shaded hard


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
    flat.materials.clear()
    flat.materials.append(role_material(f"{PREFIX}{role}_{finish.surface}", s.roughness, s.metallic))
    paint(flat, [hex_to_linear(finish.colour)])
    return obj


def build_cabinet(spec: CabinetSpec, plan: Plan | None = None, collection: bpy.types.Collection | None = None) -> list[bpy.types.Object]:
    """Build the cabinet into `collection` (the scene's by default). Returns its objects."""
    plan = plan or plan_cabinet(spec)
    collection = collection or bpy.context.scene.collection
    objects = [_object(role, mesh, plan.finishes[role], collection) for role, mesh in plan.meshes().items()]
    for obj in objects:
        stamp(obj, TAG, kind=spec.kind, style=plan.variants.style, seed=spec.seed)
    return objects
