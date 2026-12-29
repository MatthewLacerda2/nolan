"""Turns a bed Plan into Blender objects. The only module of the family that needs bpy.

One object per role that the bed has (`ROLES` in plan.py), each the closed meshes of its parts, its origin under the middle
of the mattress on z = 0. A material is shared by role and surface (`Bed_frame_wood`, `Bed_cover_fabric`): the role says
what the part is, the surface what it is of. Colours are in `COLOR_0`.
"""
import bpy

from core.furniture.styles import SURFACES
from core.materials import COLOR_ATTR, hex_to_linear, role_material
from core.mesh import Mesh
from core.objects import stamp, weighed_object

from .plan import CLOTHS, Finish, Plan, plan_bed
from .spec import BedSpec

PREFIX: str = "Bed_"
TAG: str = "bed_gen"            # custom property set on every generated object


def _object(role: str, mesh: Mesh, finish: Finish, angle: float, collection) -> bpy.types.Object:
    """The object of a role."""
    obj = weighed_object(role.capitalize(), mesh, collection, angle)
    flat = obj.data
    s = SURFACES[finish.surface]
    flat.materials.append(role_material(f"{PREFIX}{role}_{finish.surface}", s.roughness, s.metallic))
    attr = flat.color_attributes.new(COLOR_ATTR, "FLOAT_COLOR", "CORNER")
    flat.color_attributes.active_color = attr
    one, two = ((*hex_to_linear(c), 1.0) for c in finish.colours)
    attr.data.foreach_set("color", [c for face, zone in zip(mesh.faces, mesh.roles) for c in (one if zone == role else two) * len(face)])
    return obj


def build_bed(spec: BedSpec, plan: Plan | None = None, collection: bpy.types.Collection | None = None, level: int = 0) -> list[bpy.types.Object]:
    """Build the bed at a level of detail into `collection` (the scene's by default). Returns its objects."""
    plan = plan or plan_bed(spec)
    collection = collection or bpy.context.scene.collection
    objects = [_object(role, mesh, plan.finishes[role], plan.hard(role), collection) for role, mesh in plan.meshes(level).items()]
    for obj in objects:
        stamp(obj, TAG, kind=spec.kind, style=plan.variants.style, seed=spec.seed)
    return objects
