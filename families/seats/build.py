"""Turns a seat Plan into Blender objects. The only module of the family that needs bpy.

One object per role that the seat has, `Frame`, `Seat`, `Back`, `Pad`, `Feet`, `Swivel`, `Body`, `Cushion`, `Pillow`, `Column`, `Ring`, `Rod`, `Works` and `Shell`, each the closed meshes of its parts,
its origin under the seat's middle on z = 0. A material is shared by role and surface (`Seat_frame_wood`,
`Seat_frame_steel`): the role says what the part is, the surface what it is of. Colours are in `COLOR_0`.
"""
import bpy

from core.furniture.styles import SURFACES
from core.materials import COLOR_ATTR, hex_to_linear, role_material
from core.mesh import Mesh
from core.objects import stamp, weighed_object

from .makers import plan_of
from .piece import Finish, Piece

PREFIX: str = "Seat_"
TAG: str = "seat_gen"           # custom property set on every generated object


def _object(role: str, mesh: Mesh, finish: Finish, angle: float, collection) -> bpy.types.Object:
    """The object of a role."""
    obj = weighed_object(role.capitalize(), mesh, collection, angle)
    flat = obj.data
    s = SURFACES[finish.surface]
    flat.materials.append(role_material(f"{PREFIX}{role}_{finish.surface}", s.roughness, s.metallic))
    attr = flat.color_attributes.new(COLOR_ATTR, "FLOAT_COLOR", "CORNER")
    flat.color_attributes.active_color = attr
    one, two = ((*hex_to_linear(c), 1.0) for c in finish.colours)
    attr.data.foreach_set("color", [c for face, zone in zip(mesh.faces, mesh.roles)
                                    for c in (one if zone == role else two) * len(face)])
    return obj


def build_seat(spec, plan: Piece | None = None,
               collection: bpy.types.Collection | None = None, level: int = 0) -> list[bpy.types.Object]:
    """Build the seat at a level of detail into `collection` (the scene's by default). Returns its objects."""
    plan = plan or plan_of(spec)
    collection = collection or bpy.context.scene.collection
    objects = [_object(role, mesh, plan.finishes[role], plan.hard(role), collection) for role, mesh in plan.meshes(level).items()]
    for obj in objects:
        stamp(obj, TAG, kind=spec.kind, style=plan.variants.style, seed=spec.seed)
    return objects
