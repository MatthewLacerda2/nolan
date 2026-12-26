"""Turns a seat Plan into Blender objects. The only module of the family that needs bpy.

One object per role that the seat has, `Frame`, `Seat`, `Back`, `Pad` and `Feet`, each the closed meshes of its parts,
its origin under the seat's middle on z = 0. A material is shared by role and surface (`Seat_frame_wood`,
`Seat_frame_steel`): the role says what the part is, the surface what it is of. Colours are in `COLOR_0`.
"""
import math

import bpy

from core.materials import COLOR_ATTR, hex_to_linear, role_material
from core.mesh import Mesh
from core.objects import mesh_object

from .plan import Finish, Plan, plan_seat
from .spec import SeatSpec
from .styles import SURFACES

PREFIX: str = "Seat_"
TAG: str = "seat_gen"           # custom property set on every generated object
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
    attr = flat.color_attributes.new(COLOR_ATTR, "FLOAT_COLOR", "CORNER")
    flat.color_attributes.active_color = attr
    one, two = ((*hex_to_linear(c), 1.0) for c in finish.colours)
    attr.data.foreach_set("color", [c for face, zone in zip(mesh.faces, mesh.roles)
                                    for c in (one if zone == role else two) * len(face)])
    return obj


def build_seat(spec: SeatSpec, plan: Plan | None = None,
               collection: bpy.types.Collection | None = None) -> list[bpy.types.Object]:
    """Build the seat into `collection` (the scene's by default). Returns its objects."""
    plan = plan or plan_seat(spec)
    collection = collection or bpy.context.scene.collection
    objects = [_object(role, mesh, plan.finishes[role], collection) for role, mesh in plan.meshes().items()]
    for obj in objects:
        obj[TAG] = True
        obj[f"{TAG}_kind"] = spec.kind
        obj[f"{TAG}_style"] = plan.variants.style
        obj[f"{TAG}_seed"] = spec.seed
    return objects
