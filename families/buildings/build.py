"""Turns a Plan into Blender objects. The only module that needs bpy for geometry.

Output is one object per material role: Facade, Base (if the style has one),
Curtain (glass towers), Trim, Frame, Glass, Door, Ironwork, Awning, Shutter, Blind, AirConditioner,
Brick, Wood, OldWall. Solids (Facade, Base,
Curtain) are made per tier and boolean-cut with their cutters (EXACT solver), then
joined per role. Detail meshes only build the faces that can be seen.

Materials are shared: one `CityGen_<role>` material per scene, reused by every
building. The building's own colours live in a corner colour attribute
(COLOR_0) that the material reads and the GLB exports.
"""
from collections.abc import Sequence

import bmesh
import bpy

from core.materials import hex_to_linear, paint, role_material
from core.mesh import Mesh, loft
from core.objects import mesh_object, stamp
from core.shapes import add_box
from core.uv import box_uvs

from .detail import drawn
from .plan import Box, Plan, Quad, Solid, Tier, plan_building
from .spec import BuildingSpec

# one object per role; the Facade object also carries the Roof material
ROLE_NAMES: dict[str, str] = {"facade": "Facade", "base": "Base", "curtain": "Curtain",
                              "trim": "Trim", "frame": "Frame", "glass": "Glass",
                              "door": "Door", "metal": "Ironwork", "awning": "Awning", "shutter": "Shutter",
                              "blind": "Blind", "ac": "AirConditioner", "brick": "Brick", "wood": "Wood",
                              "old_wall": "OldWall"}
SOLID_ROLES = ("facade", "curtain")   # objects that carry the roof material
ROLE_MATERIAL: dict[str, tuple[float, float]] = {
    # role: (roughness, metallic)
    "facade": (0.85, 0.0),
    "roof": (0.9, 0.0),
    "base": (0.8, 0.0),
    "trim": (0.7, 0.0),
    "frame": (0.5, 0.0),
    "glass": (0.15, 0.2),
    "door": (0.6, 0.0),
    "curtain": (0.1, 0.3),
    "metal": (0.5, 0.6),
    "awning": (0.9, 0.0),
    "shutter": (0.55, 0.3),
    "blind": (0.2, 0.0),   # cloth seen through the pane: pale, with the glass's shine
    "ac": (0.5, 0.0),
    "brick": (0.9, 0.0),
    "wood": (0.85, 0.0),
    "old_wall": (0.85, 0.0),
}
DOUBLE_SIDED = ("metal", "awning")   # bars, slats and cloth are single quads, seen from both sides
TAG: str = "city_gen"   # custom property set on every generated object


def _material(role: str) -> bpy.types.Material:
    """The shared `CityGen_<role>` material."""
    roughness, metallic = ROLE_MATERIAL[role]
    return role_material(f"CityGen_{role}", roughness, metallic, role in DOUBLE_SIDED)


def _make_object(name: str, boxes: Sequence[Box], collection: bpy.types.Collection,
                 quads: Sequence[Quad] = (), meshes: Sequence[Mesh] = ()) -> bpy.types.Object:
    bm = bmesh.new()
    for b in boxes:
        add_box(bm, b.lo, b.hi, b.faces)
    for q in quads:
        bm.faces.new([bm.verts.new(p) for p in q.pts])
    for mesh in meshes:
        verts = [bm.verts.new(p) for p in mesh.verts]
        for face in mesh.faces:
            bm.faces.new([verts[i] for i in face])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    collection.objects.link(obj)
    return obj


def _prism(tier: Tier, name: str, collection: bpy.types.Collection) -> bpy.types.Object:
    """A tier given by its outline: closed, with a flat or sloping top."""
    a, b, c = tier.slope or (0.0, 0.0, tier.hi[2])
    rings = [[(x, y, tier.lo[2]) for x, y in tier.outline],
             [(x, y, a * x + b * y + c) for x, y in tier.outline]]
    return mesh_object(name, loft(rings, tier.role), collection)


def _by_role(solids: Sequence[Solid]) -> dict[str, list[Mesh]]:
    """The solids of a plan, each split into the faces of one role and the points they use."""
    out: dict[str, list[Mesh]] = {}
    for solid in solids:
        mesh = solid.mesh
        for role in dict.fromkeys(mesh.roles):
            faces = [f for f, r in zip(mesh.faces, mesh.roles) if r == role]
            at = {i: k for k, i in enumerate(dict.fromkeys(i for f in faces for i in f))}
            out.setdefault(role, []).append(Mesh(tuple(mesh.verts[i] for i in at),
                                                 tuple(tuple(at[i] for i in f) for f in faces), (role,) * len(faces)))
    return out


def _cut_solid(tier: Tier, name: str, collection: bpy.types.Collection) -> bpy.types.Object:
    """Make a tier solid: a prism, or a box with its window cutters subtracted by a Boolean."""
    if tier.outline:
        return _prism(tier, name, collection)
    body = _make_object(name, [Box(tier.role, tier.lo, tier.hi)], collection)
    if not tier.cutters:
        return body
    cutter = _make_object(f"{name}_cut", tier.cutters, collection)
    mod = body.modifiers.new("cut", "BOOLEAN")
    mod.operation = "DIFFERENCE"
    mod.solver = "EXACT"
    mod.object = cutter
    depsgraph = bpy.context.evaluated_depsgraph_get()
    result = bpy.data.meshes.new_from_object(body.evaluated_get(depsgraph))
    body.modifiers.clear()
    old_mesh = body.data
    body.data = result
    cutter_mesh = cutter.data
    bpy.data.objects.remove(cutter, do_unlink=True)
    bpy.data.meshes.remove(cutter_mesh)
    bpy.data.meshes.remove(old_mesh)
    return body


def _join(objs: list[bpy.types.Object], name: str) -> bpy.types.Object:
    if len(objs) == 1:
        obj = objs[0]
    else:
        bpy.ops.object.select_all(action="DESELECT")
        for o in objs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = objs[0]
        bpy.ops.object.join()
        obj = bpy.context.view_layer.objects.active
    obj.name = name
    obj.data.name = name
    return obj


def _assign_roof(obj: bpy.types.Object, roof: bpy.types.Material,
                 levels: Sequence[float]) -> None:
    """Give the upward faces at the roof levels their own material slot."""
    obj.data.materials.append(roof)
    for poly in obj.data.polygons:
        if poly.normal.z > 0.9 and any(abs(poly.center.z - z) < 1e-3 for z in levels):
            poly.material_index = 1


def build_building(spec: BuildingSpec, collection: bpy.types.Collection | None = None,
                   plan: Plan | None = None, level: int = 0) -> list[bpy.types.Object]:
    """Build one building into `collection` (created if omitted), at a level of detail. Its tiers are the same at
    every one, holes included: what fills a hole may be shown at another level than the wall.

    Returns the list of final objects, in ROLE_NAMES order.
    """
    plan = plan or plan_building(spec)
    if collection is None:
        collection = bpy.data.collections.new(
            f"CityGen_{plan.spec.archetype}_{plan.spec.seed}")
        bpy.context.scene.collection.children.link(collection)

    groups: dict[str, list[bpy.types.Object]] = {role: [] for role in ROLE_NAMES}
    for k, tier in enumerate(plan.tiers):
        groups[tier.role].append(_cut_solid(tier, f"Tier{k:02d}", collection))

    boxes, quads, solids = drawn(plan, level)
    extra_boxes: dict[str, list[Box]] = {}
    extra_quads: dict[str, list[Quad]] = {}
    for part in boxes:
        extra_boxes.setdefault(part.role, []).append(part)
    for quad in quads:
        extra_quads.setdefault(quad.role, []).append(quad)
    extra_meshes = _by_role(solids)
    for role in dict.fromkeys((*extra_boxes, *extra_quads, *extra_meshes)):
        groups[role].append(_make_object(f"{ROLE_NAMES[role]}_extra", extra_boxes.get(role, []),
                                         collection, extra_quads.get(role, ()), extra_meshes.get(role, ())))

    result: list[bpy.types.Object] = []
    for role in ROLE_NAMES:
        objs = groups[role]
        if not objs:
            continue
        for o in objs:
            o.data.materials.clear()
            o.data.materials.append(_material(role))
        obj = _join(objs, ROLE_NAMES[role])
        slot_colors = [hex_to_linear(plan.colors[role])]
        if role in SOLID_ROLES:
            _assign_roof(obj, _material("roof"), plan.roof_levels)
            slot_colors.append(hex_to_linear(plan.colors["roof"]))
        paint(obj.data, slot_colors)
        box_uvs(obj.data)
        stamp(obj, TAG, archetype=spec.archetype, seed=spec.seed)
        result.append(obj)
    return result
