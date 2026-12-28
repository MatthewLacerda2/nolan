"""Turns a vessel Plan into Blender objects. The only module of the family that needs bpy.

The meshes are the plan's own `parts`, an object each: the vessel, its origin on the axis at its
underside, and what it stands on (a saucer, a stand), its origin on z = 0.

Materials are shared per role (`Vessel_<material>`, `kinds.SURFACES`). Glass is an opaque surface, as
everywhere in Nolan. The vessel's own colours are in the corner colour attribute `COLOR_0`, which the
GLB exports.
"""
import bpy

from core.materials import COLOR_ATTR, hex_to_linear, role_material
from core.mesh import Mesh
from core.objects import mesh_object, stamp

from .kinds import SURFACES
from .recipes import recipe_of
from .spec import VesselSpec

PREFIX: str = "Vessel_"
TAG: str = "vessel_gen"         # custom property set on every generated object


def material(name: str) -> bpy.types.Material:
    """The shared `Vessel_<name>` material."""
    return role_material(f"{PREFIX}{name}", *SURFACES[name])


def _painted(name: str, mesh: Mesh, colors: dict[str, str], collection) -> bpy.types.Object:
    """The object of a mesh whose roles are the zones that `colors` paints."""
    obj = mesh_object(name, mesh, collection, smooth=True)
    attr = obj.data.color_attributes.new(COLOR_ATTR, "FLOAT_COLOR", "CORNER")
    obj.data.color_attributes.active_color = attr
    linear = {zone: (*hex_to_linear(c), 1.0) for zone, c in colors.items()}
    attr.data.foreach_set("color", [c for face, zone in zip(mesh.faces, mesh.roles)
                                    for c in linear[zone] * len(face)])
    return obj


def build_vessel(spec: VesselSpec, plan=None,
                 collection: bpy.types.Collection | None = None, level: int = 0) -> list[bpy.types.Object]:
    """Build the vessel at a level of detail into `collection` (the scene's by default). Returns an object for each of
    its plan's `parts`: the vessel itself, then what it stands on."""
    plan = plan or recipe_of(spec).plan(spec)
    collection = collection or bpy.context.scene.collection
    objects = []
    for part in plan.parts(level):
        obj = _painted(part.name, part.mesh, plan.colors, collection)
        obj.location.z = part.z
        obj.data.materials.append(material(part.material))
        stamp(obj, TAG, kind=spec.kind, form=plan.variants.form, seed=spec.seed)
        objects.append(obj)
    return objects
