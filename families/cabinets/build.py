"""Turns a cabinet Plan into Blender objects. The only module of the family that needs bpy.

One object per role that the cabinet has (`ROLES` of plan.py: `Frame`, `Body`, `Front` and so on), each the closed meshes of
its parts, its origin on z = 0 under the middle of the case; of a kitchen, against the wall under the middle of its run. A material is shared by role and surface
(`Cabinet_top_wood`, `Cabinet_top_stone`): the role says what the part is, the surface what it is of. Colours are in `COLOR_0`.
"""
import bpy

from core.materials import hex_to_linear, paint, role_material
from core.mesh import Mesh
from core.objects import stamp, weighed_object

from .finishes import SURFACES
from .plan import Finish, Plan, plan_cabinet
from .spec import CabinetSpec

PREFIX: str = "Cabinet_"
TAG: str = "cabinet_gen"          # custom property set on every generated object


def _object(role: str, mesh: Mesh, finish: Finish, angle: float, collection) -> bpy.types.Object:
    """The object of a role."""
    obj = weighed_object(role.capitalize(), mesh, collection, angle)
    flat = obj.data
    s = SURFACES[finish.surface]
    flat.materials.append(role_material(f"{PREFIX}{role}_{finish.surface}", s.roughness, s.metallic))
    paint(flat, [hex_to_linear(finish.colour)])
    return obj


def build_cabinet(spec: CabinetSpec, plan: Plan | None = None, collection: bpy.types.Collection | None = None, level: int = 0) -> list[bpy.types.Object]:
    """Build the cabinet at a level of detail into `collection` (the scene's by default). Returns its objects."""
    plan = plan or plan_cabinet(spec)
    collection = collection or bpy.context.scene.collection
    objects = [_object(role, mesh, plan.finishes[role], plan.hard(role), collection) for role, mesh in plan.meshes(level).items()]
    for obj in objects:
        stamp(obj, TAG, kind=spec.kind, style=plan.variants.style, seed=spec.seed)
    return objects
