"""Turns a vessel Plan into Blender objects. The only module of the family that needs bpy.

The meshes are the plan's own: `Cup`, the turned body with its handle joined to it as one closed
mesh (`join.py`), its origin on the axis at its underside, and `Saucer`, an object of its own,
its origin at its centre on z = 0; the cup then stands on it at the plan's `rest_height`.

Materials are shared per role (`Vessel_<material>`): ceramic, glass, metal, plastic.
Glass is an opaque surface, as everywhere in Nolan. The vessel's own colours are in the
corner colour attribute `COLOR_0`, which the GLB exports.
"""
import bpy

from core.materials import COLOR_ATTR, hex_to_linear, role_material
from core.mesh import Mesh
from core.objects import mesh_object

from .kinds import MATERIALS
from .plan import Plan, plan_vessel
from .profile import solid
from .spec import VesselSpec

PREFIX: str = "Vessel_"
TAG: str = "vessel_gen"         # custom property set on every generated object


def material(name: str) -> bpy.types.Material:
    """The shared `Vessel_<name>` material."""
    m = MATERIALS[name]
    return role_material(f"{PREFIX}{name}", m.roughness, m.metallic)


def _painted(name: str, mesh: Mesh, colors: dict[str, str], collection) -> bpy.types.Object:
    """The object of a mesh whose roles are the zones that `colors` paints."""
    obj = mesh_object(name, mesh, collection, smooth=True)
    attr = obj.data.color_attributes.new(COLOR_ATTR, "FLOAT_COLOR", "CORNER")
    obj.data.color_attributes.active_color = attr
    linear = {zone: (*hex_to_linear(c), 1.0) for zone, c in colors.items()}
    attr.data.foreach_set("color", [c for face, zone in zip(mesh.faces, mesh.roles)
                                    for c in linear[zone] * len(face)])
    return obj


def build_vessel(spec: VesselSpec, plan: Plan | None = None,
                 collection: bpy.types.Collection | None = None) -> list[bpy.types.Object]:
    """Build the vessel into `collection` (the scene's by default). Returns its objects:
    `Cup`, then `Saucer` when it has one."""
    plan = plan or plan_vessel(spec)
    collection = collection or bpy.context.scene.collection
    v = plan.variants
    cup = _painted("Cup", plan.mesh(), plan.colors, collection)
    objects = [cup]
    if plan.saucer:
        s = plan.saucer
        saucer = _painted("Saucer", solid(s.profile, s.zones), plan.colors, collection)
        cup.location.z = plan.rest_height
        objects.append(saucer)
    for obj in objects:
        obj.data.materials.append(material(v.material))
        obj[TAG] = True
        obj[f"{TAG}_kind"] = spec.kind
        obj[f"{TAG}_form"] = v.form
        obj[f"{TAG}_seed"] = spec.seed
    return objects
