"""The rules every built asset keeps, whatever its family: looked for in the Blender objects that
`generate` returned, before a file is written. What a family's plan can tell is held by its own
`rules` module; here is what only the finished mesh shows.
"""
from collections.abc import Sequence

import bpy
import numpy as np

from .levels import Solid
from .light import Shaded
from .materials import COLOR_ATTR
from .rules import Problem, Range, Validation

SKIPPED: str = "skipped_cuts"       # custom property: the cuts that a build had to leave out, by name
LOOSE: str = "loose_part"           # and what of it a coarser level leaves without hold, in words
GROUND: float = 1e-4                # how far past the plane it is placed against (z = 0) rounding may put a point, m
NEEDLE: float = 1e-6                # a face is wider than this, m
SIZE_SLACK: float = 1e-3            # m


def built_problem(objects: Sequence[bpy.types.Object], told: Validation, ceiling: int) -> Problem | None:
    """The first rule the objects of an asset break, or None. `told` is what its family says of
    it and `ceiling` its kind's largest number of triangles."""
    if not objects:
        return Problem("asset", "nothing was built", "the family returned no object")
    lows, highs, count = [], [], 0
    seen = {}       # a mesh that several objects share is looked at once
    for obj in objects:
        if obj.data.name not in seen:
            mesh = _Arrays(obj.data)
            seen[obj.data.name] = mesh
            problem = (_told_problem(obj) or _surface_problem(obj) or _face_problem(obj, mesh)
                       or _winding_problem(obj, mesh, obj.name in told.open))
            if problem:
                return problem
        mesh = seen[obj.data.name]
        count += len(mesh.corners)
        turn = np.array(obj.matrix_basis)       # live, where matrix_world waits for an update
        points = mesh.points @ turn[:3, :3].T + turn[:3, 3]
        lows.append(points.min(axis=0))
        highs.append(points.max(axis=0))
        for side in (told.side, *told.besides):
            furthest = (lows if side.way > 0 else highs)[-1]
            if side.beyond(furthest) > GROUND:
                return Problem(obj.name, side.rule, f"it reaches {'xyz'[side.axis]} = {furthest[side.axis]:.4f} m")
    if count > ceiling:
        return Problem("asset", "over the triangle ceiling", f"{count} triangles, the ceiling is {ceiling}")
    return _size_problem(np.max(highs, axis=0) - np.min(lows, axis=0), told.size)


class _Arrays:
    """A mesh as arrays."""

    def __init__(self, mesh: bpy.types.Mesh) -> None:
        def read(data, name: str, width: int, kind: type) -> np.ndarray:
            out = np.empty(len(data) * width, dtype=kind)
            data.foreach_get(name, out)
            return out.reshape(-1, width) if width > 1 else out
        mesh.calc_loop_triangles()
        self.points = read(mesh.vertices, "co", 3, np.float32).astype(np.float64)
        self.corners = read(mesh.loop_triangles, "vertices", 3, np.int32)
        self.areas = read(mesh.polygons, "area", 1, np.float32)
        self.starts = read(mesh.polygons, "loop_start", 1, np.int32)
        self.edges = len(mesh.edges)
        self.loop_vertex = read(mesh.loops, "vertex_index", 1, np.int32)
        self.loop_edge = read(mesh.loops, "edge_index", 1, np.int32)
        self.edge_ends = read(mesh.edges, "vertices", 2, np.int32)


def solid_of_objects(objects: Sequence[bpy.types.Object]) -> Solid:
    """The points and the triangles of several objects, each where it stands."""
    out, seen = Solid([], []), {}
    for obj in objects:
        mesh = seen.setdefault(obj.data.name, None) or _Arrays(obj.data)
        seen[obj.data.name] = mesh
        turn, base = np.array(obj.matrix_basis), len(out.points)
        out.points.extend(map(tuple, (mesh.points @ turn[:3, :3].T + turn[:3, 3]).tolist()))
        out.triangles.extend(map(tuple, (mesh.corners + base).tolist()))
    return out


def shaded_of(obj: bpy.types.Object) -> Shaded:
    """An object as Blender shades it, about its own origin."""
    mesh = _Arrays(obj.data)
    loops, normals = np.empty(3 * len(mesh.corners), dtype=np.int32), np.empty(3 * len(mesh.loop_vertex), dtype=np.float32)
    obj.data.loop_triangles.foreach_get("loops", loops)
    obj.data.corner_normals.foreach_get("vector", normals)
    of = normals.reshape(-1, 3).astype(np.float64)[loops].reshape(-1, 3, 3).tolist()
    return Shaded(list(map(tuple, mesh.points.tolist())), list(map(tuple, mesh.corners.tolist())), [tuple(map(tuple, n)) for n in of])


def _told_problem(obj: bpy.types.Object) -> Problem | None:
    """What the build itself found wrong and wrote on the object."""
    if skipped := obj.get(SKIPPED):
        return Problem(skipped, "a cut was skipped", "it left the body broken")
    return Problem(obj.name, "a part has lost its hold", loose) if (loose := obj.get(LOOSE)) else None


def _surface_problem(obj: bpy.types.Object) -> Problem | None:
    """A mesh that the engine would draw without its material, its colours or its UVs."""
    mesh = obj.data
    if not len(mesh.polygons):
        return Problem(obj.name, "no faces", "the object is empty")
    if not mesh.materials or None in mesh.materials[:]:
        return Problem(obj.name, "no material", f"its slots are {mesh.materials[:]}")
    slots = np.empty(len(mesh.polygons), dtype=np.int32)
    mesh.polygons.foreach_get("material_index", slots)
    if slots.max() >= len(mesh.materials):
        return Problem(obj.name, "no material", f"a face asks for slot {slots.max()} of {len(mesh.materials)}")
    colours = mesh.color_attributes.get(COLOR_ATTR)
    if colours is None:
        return Problem(obj.name, "no colours", f"it has no {COLOR_ATTR}")
    if len(mesh.uv_layers) != 1:
        return Problem(obj.name, "not one UV map", f"it has {len(mesh.uv_layers)}")
    return None


def _face_problem(obj: bpy.types.Object, mesh: _Arrays) -> Problem | None:
    """A face without area, or a needle."""
    a, b = mesh.points[mesh.edge_ends].transpose(1, 0, 2)
    longest = np.maximum.reduceat(np.linalg.norm(b - a, axis=1)[mesh.loop_edge], mesh.starts)
    width = 2.0 * mesh.areas / np.maximum(longest, 1e-12)
    k = int(np.argmin(width))
    if width[k] > NEEDLE:
        return None
    at = mesh.points[mesh.loop_vertex[mesh.starts[k]]]
    return Problem(obj.name, "a face without area", f"{width[k]:.1e} m wide at {_spot(at)}")


def _winding_problem(obj: bpy.types.Object, mesh: _Arrays, may_open: bool) -> Problem | None:
    """Neighbours wound against each other; and, of a mesh that is to be closed, an open edge or a
    piece that is inside out."""
    uses = np.bincount(mesh.loop_edge, minlength=mesh.edges)
    forward = mesh.loop_vertex == mesh.edge_ends[mesh.loop_edge, 0]     # which way a face runs along it
    turns = np.bincount(mesh.loop_edge, weights=np.where(forward, 1, -1), minlength=mesh.edges)

    def at(wrong: np.ndarray) -> str:
        return f"at {_spot(mesh.points[mesh.edge_ends[int(np.argmax(wrong)), 0]])}"
    against = (uses == 2) & (turns != 0)
    if against.any():
        return Problem(obj.name, "faces wound against each other", at(against))
    if may_open:
        return None
    if (uses != 2).any():
        return Problem(obj.name, "not closed", f"{int((uses != 2).sum())} edges, the first {at(uses != 2)}")
    piece = _pieces(len(mesh.points), mesh.edge_ends)[mesh.corners[:, 0]]
    # about a point of its own, so that where a piece stands does not round its volume
    a, b, c = (mesh.points[mesh.corners] - mesh.points[piece][:, None]).transpose(1, 0, 2)
    volumes = np.bincount(piece, weights=np.einsum("ij,ij->i", a, np.cross(b, c)) / 6.0)
    wrong = volumes[np.unique(piece)] <= 0.0
    if wrong.any():
        k = np.unique(piece)[wrong][0]
        return Problem(obj.name, "inside out", f"the piece at {_spot(mesh.points[k])}")
    return None


def _pieces(count: int, edges: np.ndarray) -> np.ndarray:
    """For each vertex, the lowest vertex of the connected piece it is in."""
    label = np.arange(count)
    while True:
        low = np.minimum(label[edges[:, 0]], label[edges[:, 1]])
        new = label.copy()
        for side in (0, 1):
            np.minimum.at(new, label[edges[:, side]], low)
            np.minimum.at(new, edges[:, side], low)
        new = new[new]
        if (new == label).all():
            return label
        label = new


def _size_problem(size: np.ndarray, ranges: Sequence[Range]) -> Problem | None:
    for axis, value, (lo, hi) in zip("XYZ", size, ranges):
        if not lo - SIZE_SLACK <= value <= hi + SIZE_SLACK:
            return Problem("asset", "size out of range", f"{value:.3f} m along {axis}, not {lo:.3f} to {hi:.3f}")
    return None


def _spot(p: Sequence[float]) -> str:
    return "(" + ", ".join(f"{c:.3f}" for c in p) + ")"
