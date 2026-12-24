"""Turns a vessel Plan into Blender objects. The only module of the family that needs bpy.

The body is the turned profile (`profile.solid`). A handle is a section swept along its
path, joined to the body by Blender's boolean union (the MANIFOLD solver, which keeps
two closed meshes one closed mesh), and the seam where they meet is bevelled into a
small fillet, so the join reads as moulded rather than intersected. The result is one
object, `Cup`, with its origin on the axis at its underside. A saucer is its own object,
`Saucer`, origin at its centre on z = 0; the cup then stands on it at the plan's
`rest_height`.

Materials are shared per role (`Vessel_<material>`): ceramic, glass, metal, plastic.
Glass is an opaque surface, as everywhere in Nolan. The vessel's own colours are in the
corner colour attribute `COLOR_0`, which the GLB exports.
"""
import math

import bmesh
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
PART: str = "nolan_part"        # face attribute telling body from handle through the boolean
SEAM_FILLET: float = 0.35       # the seam's bevel width, as a share of the handle's thickness
SEAM_SEGMENTS: int = 2
NEEDLE: float = 3e-5            # m: a face or an edge thinner than this is dissolved after the join
UV_MERGE: float = 1e-3          # metres: a vertex's corner UVs closer than this are one point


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


def _mark(mesh: bpy.types.Mesh, part: int) -> None:
    attr = mesh.attributes.new(PART, "INT", "FACE")
    attr.data.foreach_set("value", [part] * len(mesh.polygons))


def _bevel_seam(bm: bmesh.types.BMesh, seam: list[bmesh.types.BMEdge], fillet: float) -> None:
    """Bevel the `seam` edges by `fillet` metres, with UVs that repeat from run to run.

    Blender's bevel ends by averaging the UVs of the corners that meet at each vertex it
    made, adding them in the order of their memory addresses, so the last bit of the
    average changes between runs. A plain vector layer is interpolated the same way and
    left out of that averaging: the UVs ride through in one, and are averaged here by a sum
    that does not depend on the order."""
    carried = bm.loops.layers.float_vector.new("nolan_uv")
    uv = bm.loops.layers.uv.active
    for face in bm.faces:
        for loop in face.loops:
            loop[carried] = (*loop[uv].uv, 0.0)
    made = bmesh.ops.bevel(bm, geom=seam, offset=fillet, offset_type="OFFSET",
                           segments=SEAM_SEGMENTS, profile=0.5, affect="EDGES",
                           clamp_overlap=True, harden_normals=False)
    for vert in made["verts"]:
        groups = []         # corners at one place in UV space; a UV seam's sides stay apart
        for loop in vert.link_loops:
            at = loop[carried]
            for group in groups:
                if (group[0][carried] - at).length < UV_MERGE:
                    group.append(loop)
                    break
            else:
                groups.append([loop])
        for group in groups:
            mean = [math.fsum(loop[carried][i] for loop in group) / len(group) for i in (0, 1)]
            for loop in group:
                loop[uv].uv = mean
    bm.loops.layers.float_vector.remove(carried)


def join_handle(body: bpy.types.Object, handle: bpy.types.Object, fillet: float) -> None:
    """Union `handle` into `body` (one closed mesh), bevel the seam by `fillet` metres,
    and delete the handle object."""
    _mark(body.data, 0)
    _mark(handle.data, 1)
    mod = body.modifiers.new("Join", "BOOLEAN")
    mod.operation, mod.solver, mod.object = "UNION", "MANIFOLD", handle
    depsgraph = bpy.context.evaluated_depsgraph_get()
    joined = bpy.data.meshes.new_from_object(body.evaluated_get(depsgraph))
    body.modifiers.remove(mod)
    joined.materials.clear()            # the union leaves an empty slot per operand
    old = body.data
    body.data = joined
    name = old.name
    bpy.data.meshes.remove(old)
    joined.name = name
    handle_mesh = handle.data
    bpy.data.objects.remove(handle, do_unlink=True)
    bpy.data.meshes.remove(handle_mesh)

    bm = bmesh.new()
    bm.from_mesh(joined)
    layer = bm.faces.layers.int.get(PART)
    seam = [e for e in bm.edges if len(e.link_faces) == 2
            and e.link_faces[0][layer] != e.link_faces[1][layer]]
    if seam and fillet > 0:
        _bevel_seam(bm, seam, fillet)
        # the bevel frees faces in the order of their memory addresses, and the next step's new ones
        # take those places, so their order would change between runs: go on from a fresh copy
        bm.to_mesh(joined)
        bm.clear()
        bm.from_mesh(joined)
    # the union and the bevel leave needles where two edges all but meet
    bmesh.ops.dissolve_degenerate(bm, dist=NEEDLE, edges=bm.edges[:])
    bm.to_mesh(joined)
    bm.free()
    joined.attributes.remove(joined.attributes[PART])
    joined.update()


def build_vessel(spec: VesselSpec, plan: Plan | None = None,
                 collection: bpy.types.Collection | None = None) -> list[bpy.types.Object]:
    """Build the vessel into `collection` (the scene's by default). Returns its objects:
    `Cup`, then `Saucer` when it has one."""
    plan = plan or plan_vessel(spec)
    collection = collection or bpy.context.scene.collection
    v = plan.variants
    cup = _painted("Cup", solid(plan.profile, plan.zones, cut=plan.cut), plan.colors, collection)
    if plan.handle:
        join_handle(cup, _painted("Handle", plan.handle.mesh(), plan.colors, collection),
                    SEAM_FILLET * plan.handle.section[0])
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
