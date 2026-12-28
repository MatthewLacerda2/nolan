"""Turns a car Plan into Blender objects. The only module that needs bpy for geometry.

geometry.py makes the meshes. Here the body shell, one closed mesh, has the cutters (wheel
arches, shut lines, lamps, grille, intakes, pickup bed) subtracted one by one, and the result
plus the parts is split into one object per material role: Body, Glass, Trim, Chrome, HeadLights,
TailLights, Indicators, ReverseLights, Plates, Underside (only the roles the car uses).
The four wheels are their own objects, named Wheel_FL, Wheel_FR, Wheel_RL, Wheel_RR
(front/rear, the driver's left/right; left is +X), with the origin at the hub centre and
two material slots, tyre and rim.

Materials are shared: one `CarGen_<role>` material per scene, reused by every
car. The car's own colours live in the corner colour attribute COLOR_0 that the
material reads and the GLB exports.
"""
import itertools
import math
from collections.abc import Collection, Mapping, Sequence
from dataclasses import replace
from types import MappingProxyType

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import closest_point_on_tri
from mathutils.interpolate import poly_3d_calc

from core.built import LOOSE, SKIPPED
from core.materials import COLOR_ATTR, hex_to_linear, paint, role_material
from core.mesh import Mesh, mirror_x
from core.objects import mesh_object, stamp
from core.uv import box_uvs

from .body import SHELL_ROLES
from .geometry import WHEEL, Car
from .laid import Skin
from .parts import WELD
from .plan import ROLES, Plan, plan_car
from .rules import floating_problem
from .spec import CarSpec

PREFIX: str = "CarGen_"
TAG: str = "car_gen"   # custom property set on every generated object
ROLE_NAMES: dict[str, str] = {"body": "Body", "glass": "Glass", "trim": "Trim",
                              "chrome": "Chrome", "headlight": "HeadLights",
                              "taillight": "TailLights", "indicator": "Indicators",
                              "reverse": "ReverseLights", "plate": "Plates",
                              "under": "Underside"}
ROLE_MATERIAL: dict[str, tuple[float, float]] = {
    # role: (roughness, metallic)
    "body": (0.3, 0.0),
    "glass": (0.05, 0.0),
    "trim": (0.65, 0.0),
    "chrome": (0.15, 1.0),
    "headlight": (0.1, 0.0),
    # a coloured lens in front of its reflector: mostly metal, so that the sky comes back in the lens's own
    # colour, where a clear gloss over it would turn it pale
    "taillight": (0.3, 0.75),
    "indicator": (0.3, 0.6),
    "reverse": (0.12, 0.0),
    "plate": (0.45, 0.0),
    "under": (0.9, 0.0),
    "opening": (0.65, 0.0),     # never seen: what has it becomes trim
    "tyre": (0.85, 0.0),
    "rim": (0.3, 0.8),
}
SLOTS: tuple[str, ...] = (*ROLES, "opening")        # what a face of a coarser car may be before the split: the floor of an opening that has lost its bars ..
OPENING: tuple[str, str] = ("trim", "#000000")      # .. goes in this one, in a colour that stands for the shade behind bars
WHEEL_ROLES: tuple[str, ...] = ("tyre", "rim")
SMOOTH_ANGLE: float = math.radians(42)   # edges sharper than this stay hard
FRAME: float = 0.013        # width of the strip round a window, m
SEAL: tuple[float, float] = (0.005, 0.007)   # the step down to the glass: width and depth, m
UNDER: float = 0.008        # how far a coarser pane reaches under what is round it, m: a step it has no more
CUT_NUDGES: tuple[float, ...] = (0.0, 0.001, -0.001, 0.0023)    # m
VOLUME_NOISE: float = 2e-4    # m3: a cut moves the body's volume elsewhere by up to this, as bent faces are split anew
COARSE_NOISE: float = 6e-4    # the same of a coarser body, whose faces are wider and more bent: so much is let pass
SLIVERS: tuple[float, ...] = (8e-4, 1e-4, 1e-5)   # m: what is thinner after the cuts is dissolved
WALLS_SHARE: float = 0.1     # of the area of a cutter's lining, what a cut leaves in the body at least
NEEDLE: float = 1e-5            # m: a face as narrow as this that is left after it is closed (core/built.py's is less)
SHORT: float = 1e-4             # m: a side of such a face as short as this has its ends welded
WHEEL_ANGLE: float = math.radians(32)    # the same of a coarser wheel, whose few rows turn sharply and whose sides do not
STORED_NORMALS: str = "custom_normal"   # Blender's name for the corner normals a mesh was given, which a cut hands on
SHELL_NORMAL: str = "shell_normal"      # corner attribute: the shell's normals before the cuts


def _material(role: str) -> bpy.types.Material:
    """The shared `CarGen_<role>` material."""
    roughness, metallic = ROLE_MATERIAL[role]
    return role_material(f"{PREFIX}{role}", roughness, metallic)


def _mesh_object(name: str, mesh: Mesh, roles: Sequence[str],
                 collection: bpy.types.Collection,
                 slot_of: dict[str, str] | None = None) -> bpy.types.Object:
    """A Blender object from a plan Mesh, one material slot per entry of `roles`.
    `slot_of` sends other face roles to one of those slots. A part's own UVs stay behind: a
    boolean would hand a cutter's to the body, and `_finish` projects one set over the whole."""
    index = {r: i for i, r in enumerate(roles)}
    for extra, slot in (slot_of or {}).items():
        index[extra] = index[slot]
    obj = mesh_object(name, replace(mesh, uvs=()), collection, index)
    for role in roles:
        obj.data.materials.append(_material(role))
    return obj


def _closed_volume(mesh: bpy.types.Mesh) -> float | None:
    """Volume of a closed mesh, or None if it is not closed."""
    edges = np.empty(len(mesh.loops), dtype=np.int32)
    mesh.loops.foreach_get("edge_index", edges)
    if not len(edges) or np.any(np.bincount(edges, minlength=len(mesh.edges)) != 2):
        return None
    points = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
    mesh.vertices.foreach_get("co", points)
    points = points.reshape(-1, 3).astype(np.float64)
    points -= points.mean(axis=0)
    mesh.calc_loop_triangles()
    corners = np.empty(len(mesh.loop_triangles) * 3, dtype=np.int32)
    mesh.loop_triangles.foreach_get("vertices", corners)
    a, b, c = points[corners.reshape(-1, 3)].transpose(1, 0, 2)
    return float(np.einsum("ij,ij->", a, np.cross(b, c)) / 6.0)


def _subtract(body: bpy.types.Object, tool: bpy.types.Object) -> bpy.types.Mesh:
    """The body's mesh with `tool` cut out of it."""
    mod = body.modifiers.new("cut", "BOOLEAN")
    mod.operation = "DIFFERENCE"
    mod.solver = "MANIFOLD"
    mod.object = tool
    mod.material_mode = "TRANSFER"
    depsgraph = bpy.context.evaluated_depsgraph_get()
    result = bpy.data.meshes.new_from_object(body.evaluated_get(depsgraph))
    body.modifiers.clear()
    return result


def _walls(mesh: bpy.types.Mesh, roles: Collection[str]) -> float:
    """The area of the faces of these roles, m2: a cut's volume can drown in rounding, its walls do not."""
    slots, areas = np.empty(len(mesh.polygons), dtype=np.int32), np.empty(len(mesh.polygons), dtype=np.float32)
    mesh.polygons.foreach_get("material_index", slots)
    mesh.polygons.foreach_get("area", areas)
    found = [i for i, m in enumerate(mesh.materials) if m.name.removeprefix(PREFIX) in roles]
    return float(areas[np.isin(slots, found)].sum(dtype=np.float64))


def _cut(body: bpy.types.Object, cutters: Sequence[tuple[str, Mesh]],
         collection: bpy.types.Collection, coarse: bool) -> list[str]:
    """Subtract the cutters from the body one by one; cut faces keep the cutter's material.
    The MANIFOLD solver holds for the thin grooves, where EXACT left one cut in ten open.
    Each step is checked all the same: the body must stay closed, get more of what lines the cutter's
    inside, WALLS_SHARE of that lining at least (a cutter all in the body's paint, a plate's recess, must take out
    more than VOLUME_NOISE; at a `coarse` level that is enough for any, as a shallow opening in a black bumper adds little
    black), and, but for VOLUME_NOISE (COARSE_NOISE), lose no more volume than the cutter's own and gain none.
    A cut that fails, on two faces all but touching, is tried again CUT_NUDGES higher or lower, then skipped and
    reported. Returns the names of the skipped cutters. Slivers are dissolved last, only the thinner ones where
    that would open the body. An open body is raised, never returned."""
    volume = _closed_volume(body.data)
    if volume is None:
        raise ValueError(f"cars: the shell of {collection.name} is open before any cut")
    skipped, noise = [], COARSE_NOISE if coarse else VOLUME_NOISE
    for name, m in cutters:
        tool = _mesh_object(f"cut_{name}", m, SLOTS if coarse else ROLES, collection)
        most = _closed_volume(tool.data) or 0.0
        inner = {role for role in m.roles if role != "body"}
        walls = _walls(body.data, inner) + WALLS_SHARE * _walls(tool.data, inner)
        for dz in CUT_NUDGES:
            tool.location.z = dz
            result = _subtract(body, tool)
            new_volume = _closed_volume(result)
            if (new_volume is not None and -noise < volume - new_volume <= most + noise
                    and (inner and _walls(result, inner) > walls
                         or (coarse or not inner) and volume - new_volume > VOLUME_NOISE)):
                old, body.data, volume = body.data, result, new_volume
                bpy.data.meshes.remove(old)
                break
            bpy.data.meshes.remove(result)
        else:
            print(f"[nolan] cars: the cut {name} is skipped, it left the body broken")
            skipped.append(name)
        tool_mesh = tool.data
        bpy.data.objects.remove(tool, do_unlink=True)
        bpy.data.meshes.remove(tool_mesh)
    for thin in SLIVERS:
        if _dissolve_slivers(body, thin):
            _dissolve_slivers(body, thin)       # what the first pass merges can leave a needle
            break
    _close_needles(body)
    return skipped


def _needles(bm: bmesh.types.BMesh) -> list[bmesh.types.BMFace]:
    return [f for f in bm.faces if 2.0 * f.calc_area() <= NEEDLE * max(e.calc_length() for e in f.edges)]


def _close_needles(body: bpy.types.Object) -> None:
    """Close the faces narrower than NEEDLE that `_dissolve_slivers` leaves, one at a time in their order: a
    side as short as SHORT is drawn to a point, a long face sewn shut, or the one and then the other. A step is kept only where it leaves the
    body closed and fewer needles; one that no step closes stays, and the car is refused."""
    kept = 0
    while True:
        bm = bmesh.new()
        bm.from_mesh(body.data)
        found = len(_needles(bm))
        bm.free()
        if kept >= found:
            return
        for steps in ((_draw_to_a_point,), (_close_needle,), (_draw_to_a_point, _close_needle)):
            bm = bmesh.new()
            bm.from_mesh(body.data)
            for step in steps:
                if needles := _needles(bm)[kept:kept + 1]:
                    step(bm, needles[0])
            tidy = body.data.copy()
            bm.to_mesh(tidy)
            left = len(_needles(bm))
            bm.free()
            if left < found and _closed_volume(tidy) is not None:
                old, body.data = body.data, tidy
                bpy.data.meshes.remove(old)
                break
            bpy.data.meshes.remove(tidy)
        else:
            kept += 1


def _draw_to_a_point(bm: bmesh.types.BMesh, face: bmesh.types.BMFace) -> None:
    """Weld the ends of the face's sides that are no longer than SHORT."""
    ends = {}
    for edge in face.edges:
        if edge.calc_length() <= SHORT:
            one, two = (ends.get(v, v) for v in edge.verts)
            if one is not two:
                ends = {v: one if to is two else to for v, to in ends.items()} | {two: one}
    _weld(bm, ends)


def _close_needle(bm: bmesh.types.BMesh, face: bmesh.types.BMFace) -> None:
    """Take the face out and sew its two long sides together: each is split where the other has a corner,
    then the corners of one are pulled onto the other's. Of a face that is no such needle a hole is left."""
    verts = face.verts[:]
    first, last = max(itertools.combinations(range(len(verts)), 2),
                      key=lambda pair: (verts[pair[0]].co - verts[pair[1]].co).length)
    along = verts[last].co - verts[first].co
    length = along.length

    def side(corners: list) -> list[tuple[float, bmesh.types.BMVert]]:
        return [((v.co - verts[first].co).dot(along) / length, v) for v in corners]
    one, other = side(verts[first:last + 1]), side([verts[first], *reversed(verts[last:] + verts[:first])])
    bmesh.ops.delete(bm, geom=[face], context="FACES_ONLY")
    for here, there in ((one, other), (other, one)):
        for at, _ in here:
            if min(abs(at - place) for place, _ in there) <= NEEDLE:
                continue
            k = next(i for i, (place, _) in enumerate(there) if place > at)
            (low, start), (high, end) = there[k - 1:k + 1]
            edge = bm.edges.get((start, end))
            if edge:
                there.insert(k, (at, bmesh.utils.edge_split(edge, start, (at - low) / (high - low))[1]))
    if len(one) == len(other):
        _weld(bm, {b: a for (_, a), (_, b) in zip(one, other) if a is not b})


def _weld(bm: bmesh.types.BMesh, onto: dict[bmesh.types.BMVert, bmesh.types.BMVert]) -> None:
    """Weld corners onto others where the plain weld would lose a face: one with two such corners apart in its
    outline is first cut in two between them, and two that come to lie back to back, a fold with nothing in it,
    both go."""
    faces, whole = sorted({f for v in (*onto, *onto.values()) for f in v.link_faces}, key=lambda f: f.index), []
    while faces:
        face = faces.pop()
        corners = face.verts[:]
        for i, j in itertools.combinations(range(len(corners)), 2):
            one, two = corners[i], corners[j]
            if onto.get(one, one) is onto.get(two, two) and 1 < j - i < len(corners) - 1:
                rest = bmesh.utils.face_split(face, one, two)[0]
                if rest:
                    faces += [face, rest]
                    break
        else:
            whole.append(face)
    lying: dict[frozenset, list] = {}
    for face in whole:
        lying.setdefault(frozenset(onto.get(v, v) for v in face.verts), []).append(face)
    folds = [face for corners, pair in lying.items() if len(corners) > 2 and len(pair) == 2 for face in pair]
    bmesh.ops.delete(bm, geom=folds, context="FACES_ONLY")
    bmesh.ops.weld_verts(bm, targetmap=onto)
    bmesh.ops.delete(bm, geom=[e for e in bm.edges if not e.link_faces], context="EDGES")


def _dissolve_slivers(body: bpy.types.Object, thin: float) -> bool:
    """Drop the slivers under `thin` that a cut can leave where surfaces nearly touch, if the body stays closed."""
    bm, tidy = bmesh.new(), body.data.copy()
    bm.from_mesh(tidy)
    bmesh.ops.dissolve_degenerate(bm, dist=thin, edges=bm.edges[:])
    bmesh.ops.delete(bm, geom=[e for e in bm.edges if not e.link_faces], context="EDGES")
    bm.to_mesh(tidy)
    bm.free()
    closed = _closed_volume(tidy) is not None
    old = body.data if closed else tidy
    if closed:
        body.data = tidy
    bpy.data.meshes.remove(old)
    return closed


def _inset(bm: bmesh.types.BMesh, faces: list[bmesh.types.BMFace], slot: int, width: float,
           depth: float = 0.0) -> None:
    """Shrink a region of faces by `width` and sink it by `depth`; the strip left round it
    takes material `slot`."""
    if faces:
        for f in bmesh.ops.inset_region(bm, faces=faces, thickness=width, depth=-depth,
                                        use_boundary=True, use_even_offset=True)["faces"]:
            f.material_index = slot


def _glaze(body: bpy.types.Object, shell_roles: Sequence[str], bright: bool, slack: float) -> int:
    """Frame the glass and set it in from the body: one strip round all the side windows
    (or each, where the pillars between them are painted), of chrome where `bright`, a black
    one round the screens. `shell_roles` are those of the shell's faces. A coarser level keeps the strip, which is what
    parts pale glass from pale paint, and leaves out the step down to the glass: `_set_in` sinks that. Returns how many faces the
    body has before that step's."""
    bm = bmesh.new()
    bm.from_mesh(body.data)
    bm.faces.ensure_lookup_table()

    def having(*roles: str) -> list[bmesh.types.BMFace]:
        return [f for f, role in zip(shell_faces, shell_roles) if role in roles]

    shell_faces = bm.faces[:]
    trim = ROLES.index("trim")
    _inset(bm, having("window", "window_pillar"), ROLES.index("chrome") if bright else trim, FRAME)
    _inset(bm, having("glass"), trim, FRAME)
    count = len(bm.faces)
    if not slack:
        _inset(bm, having("window", "glass"), trim, *SEAL)
    bm.to_mesh(body.data)
    bm.free()
    return count


def _set_in(bm: bmesh.types.BMesh) -> None:
    """Sink a coarser level's panes as deep as the glass of level 0 lies, and let each reach UNDER what is round it. So
    no gap shows at its edge, whichever levels the glass and the body are at. Closed panes, a bed cap's, stay."""
    bm.normal_update()
    moves = {}
    for v in bm.verts:
        rim = [e for e in v.link_edges if e.is_boundary]
        if rim or not all(e.is_manifold for e in v.link_edges):
            outs = []
            for e in rim:
                face = e.link_faces[0]
                out = (e.verts[1].co - e.verts[0].co).cross(face.normal).normalized()
                outs.append(out if out.dot(e.verts[0].co - face.calc_center_median()) > 0 else -out)
            total = sum(outs, Vector())
            moves[v] = total * (UNDER * len(outs) / max(total.length_squared, 1.0))
    open_ = set(moves)
    front = list(open_)
    while front:
        for e in front.pop().link_edges:
            for v in e.verts:
                if v not in open_:
                    open_.add(v)
                    front.append(v)
    for v in bm.verts:
        if v in open_:
            moves[v] = moves.get(v, Vector()) - v.normal * SEAL[1]
    for v in bm.verts:
        if v in moves:
            v.co += moves[v]


def _corner_vectors(data: bpy.types.bpy_prop_collection) -> np.ndarray:
    """The vector of every corner, a row each."""
    values = np.empty(len(data) * 3, dtype=np.float32)
    data.foreach_get("vector", values)
    return values.reshape(-1, 3)


def _weigh_normals(obj: bpy.types.Object, angle: float = SMOOTH_ANGLE) -> None:
    """Shade smooth with normals that follow the widest faces, hard past `angle`: flat
    faces stay flat, and the narrow strip along a crease takes the whole turn."""
    me = obj.data
    if stored := me.attributes.get(STORED_NORMALS):     # `set_sharp_from_angle` would go by these, not by how the faces lie
        me.attributes.remove(stored)
    me.shade_smooth()
    me.set_sharp_from_angle(angle=angle)
    mod = obj.modifiers.new("normals", "WEIGHTED_NORMAL")
    mod.mode = "FACE_AREA_WITH_ANGLE"
    mod.keep_sharp = True
    shaded = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    normals = _corner_vectors(shaded.data.corner_normals)
    obj.modifiers.clear()
    me.normals_split_custom_set(normals)


def _keep_normals(body: bpy.types.Object) -> None:
    """Store the whole shell's normals on its corners. A cut leaves long thin faces whose own
    normals would dent the paint; the boolean carries these through to every face it splits."""
    _weigh_normals(body)
    me = body.data
    normals = _corner_vectors(me.corner_normals)
    kept = me.attributes.new(SHELL_NORMAL, "FLOAT_VECTOR", "CORNER")
    kept.data.foreach_set("vector", normals.ravel())


REACH: float = 0.012        # and how far round that place level 0's faces are looked at, m: past the coarser shell's slack, short of the next row
NUDGE: float = 0.03         # how far into a face its corner is looked at, past a crease's narrow strip, m


def _lit_as(body: bpy.types.Object, full: Mesh, bright: bool, collection: bpy.types.Collection) -> None:
    """Light a coarser shell as level 0's is: each corner of a face takes the normal that the shell `full` has there once it is
    glazed, on the side of a crease that the face is on. `_keep_normals` has stored the coarser shell's own."""
    glass = ROLES.index("glass")

    whole = _mesh_object("FullShell", full, ROLES, collection, SHELL_ROLES)
    outside = _glaze(whole, full.roles, bright, 0.0)        # the step down to the glass faces another way than either
    _weigh_normals(whole)
    source = whole.data
    source.calc_loop_triangles()
    points, ways = [v.co.copy() for v in source.vertices], _corner_vectors(source.corner_normals)

    def lit(of_panes: bool) -> tuple:
        """The shell's paint, or its panes: a tree of its triangles, their corners and the normals there."""
        found = [t for t in source.loop_triangles if (t.material_index == glass) == of_panes and t.polygon_index < outside]
        return (BVHTree.FromPolygons(points, [tuple(t.vertices) for t in found]),
                [tuple(points[i] for i in t.vertices) for t in found], [tuple(Vector(ways[i]) for i in t.loops) for t in found])
    panes, paint_ = lit(True), lit(False)
    me = body.data
    kept = me.attributes[SHELL_NORMAL].data
    for face in me.polygons:
        middle = face.center
        tree, corners, normals = panes if face.material_index == glass else paint_
        for i in face.loop_indices:
            at = me.vertices[me.loops[i].vertex_index].co
            inside = at + (middle - at) * min(1.0, NUDGE / max((middle - at).length, 1e-9))
            near = tree.find_nearest_range(inside, REACH) or [tree.find_nearest(inside)]
            k = max(near, key=lambda hit: (round(hit[1].dot(face.normal), 3), -hit[3]))[2]      # the one that lies most as the face does
            shares = poly_3d_calc(corners[k], closest_point_on_tri(at, *corners[k]))
            kept[i].vector = sum((n * share for n, share in zip(normals[k], shares)), Vector()).normalized()
    bpy.data.objects.remove(whole, do_unlink=True)
    bpy.data.meshes.remove(source)


def _split(src: bpy.types.Object, plan: Plan, collection: bpy.types.Collection, level: int
           ) -> list[bpy.types.Object]:
    """One object per role used, each with its single shared material."""
    mats = [m.name.removeprefix(PREFIX) for m in src.data.materials]
    out = []
    for role in ROLES:
        if role not in mats:
            continue
        bm = bmesh.new()
        bm.from_mesh(src.data)
        of = (role, "opening") if role == OPENING[0] else (role,)
        drop = [f for f in bm.faces if mats[f.material_index] not in of]
        bmesh.ops.delete(bm, geom=drop, context="FACES")
        if not bm.faces:
            bm.free()
            continue
        if level and role == "glass":
            _set_in(bm)
        dark = [k for k, f in enumerate(bm.faces) if mats[f.material_index] != role]
        for f in bm.faces:
            f.material_index = 0
        name = ROLE_NAMES[role]
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        me.materials.append(_material(role))
        obj = bpy.data.objects.new(name, me)
        collection.objects.link(obj)
        _finish(obj, [plan.colors[role]], plan)
        _repaint(me, dark, OPENING[1])
        out.append(obj)
    return out


def _finish(obj: bpy.types.Object, colors: Sequence[str], plan: Plan, angle: float = SMOOTH_ANGLE) -> None:
    kept = obj.data.attributes.get(SHELL_NORMAL)
    normals = _corner_vectors(kept.data) if kept else None
    _weigh_normals(obj, angle)
    me = obj.data
    if normals is not None:     # a face no shell normal reached (a cut, a part) has zeros there
        bare = ~normals.any(axis=1)
        normals[bare] = _corner_vectors(me.corner_normals)[bare]
        me.normals_split_custom_set(normals)
        me.attributes.remove(me.attributes[SHELL_NORMAL])
    paint(me, [hex_to_linear(c) for c in colors])
    box_uvs(me)
    stamp(obj, TAG, kind=plan.spec.kind, seed=plan.spec.seed)


def _repaint(me: bpy.types.Mesh, faces: Collection[int], colour: str) -> None:
    """Give some faces a colour of their own."""
    colours, own = me.color_attributes[COLOR_ATTR].data, (*hex_to_linear(colour), 1.0)
    for k in faces:
        for i in me.polygons[k].loop_indices:
            colours[i].color = own


def build_shell(plan: Plan, car: Car, collection: bpy.types.Collection) -> bpy.types.Object:
    """The closed body shell with the cutters subtracted, before it is split by role."""
    body = _mesh_object("CarShell", car.shell, SLOTS if car.slack else ROLES, collection, SHELL_ROLES)
    bright = "window_chrome" in plan.variants.options
    _glaze(body, car.shell.roles, bright, car.slack)
    _keep_normals(body)
    if car.slack:
        _lit_as(body, plan.surface.shell, bright, collection)
    body[SKIPPED] = " ".join(_cut(body, car.cutters, collection, car.slack > 0))
    return body


def build_car(spec: CarSpec, collection: bpy.types.Collection | None = None,
              plan: Plan | None = None, level: int = 0, eased: Mapping[str, float] = MappingProxyType({})) -> list[bpy.types.Object]:
    """Build one car into `collection` (created if omitted), at a level of detail; of the objects `eased` that leaves
    out only a share of what it would.

    Returns the body objects in ROLES order, then the four wheels."""
    plan = plan or plan_car(spec)
    role_of = {name: role for role, name in ROLE_NAMES.items()} | {w.name: WHEEL for w in plan.wheels}
    car = plan.meshes(level, {role_of[name]: share for name, share in eased.items()})
    if collection is None:
        collection = bpy.data.collections.new(f"CarGen_{spec.kind}_{spec.seed}")
        bpy.context.scene.collection.children.link(collection)

    body = build_shell(plan, car, collection)
    parts = _mesh_object("CarParts", car.fittings, SLOTS if level else ROLES, collection)
    bpy.ops.object.select_all(action="DESELECT")
    body.select_set(True)
    parts.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.join()
    result = _split(body, plan, collection, level)
    if body[SKIPPED]:       # core/built.py refuses the car for it
        result[0][SKIPPED] = body[SKIPPED]
    if level and (found := floating_problem(car, Skin(car.shell), plan.surface.skin)):       # and for a part that this level leaves without hold
        role = next(piece.mesh.roles[0] for piece in car.parts if piece.name == found.part)
        next(obj for obj in result if obj.name.split(".")[0] == ROLE_NAMES[role])[LOOSE] = str(found)
    me = body.data
    bpy.data.objects.remove(body, do_unlink=True)
    bpy.data.meshes.remove(me)

    recess = {"rim_recess": "rim"}
    left = _mesh_object("WheelLeft", car.wheel, WHEEL_ROLES, collection, recess)
    right = _mesh_object("WheelRight", mirror_x(car.wheel), WHEEL_ROLES, collection, recess)
    meshes = {"left": left.data, "right": right.data}
    for me in meshes.values():      # weld the parts of the rim, so it shades as one piece
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=WELD)
        bm.to_mesh(me)
        bm.free()
    for side, src in (("left", left), ("right", right)):
        meshes[side].name = f"Wheel{side.title()}"
        _finish(src, [plan.colors["tyre"], plan.colors["rim"]], plan, WHEEL_ANGLE if level else SMOOTH_ANGLE)
        _repaint(src.data, [k for k, role in enumerate(car.wheel.roles) if role == "rim_recess"], plan.colors["rim_recess"])
        bpy.data.objects.remove(src, do_unlink=True)
    for w in plan.wheels:
        obj = bpy.data.objects.new(w.name, meshes[w.side])
        obj.location = w.hub
        collection.objects.link(obj)
        stamp(obj, TAG, kind=spec.kind, seed=spec.seed, steers=w.steers)
        result.append(obj)
    bpy.context.view_layer.update()     # so callers see the wheels' world matrices
    return result
