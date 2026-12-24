"""What the parts of a roof are made with: meshes round the origin, standing on z = 0. No bpy."""
from dataclasses import replace

from core.mesh import Mesh, MeshBuilder, Vec3, box, bounds, revolve

Meshes = list[Mesh]


def block(w: float, d: float, z0: float, z1: float, role: str, x: float = 0.0, y: float = 0.0) -> Mesh:
    """A box `w` by `d` about (x, y)."""
    return box((x - w / 2, y - d / 2, z0), (x + w / 2, y + d / 2, z1), role)


def pipe(radius: float, z0: float, z1: float, role: str, sides: int = 8) -> Mesh:
    return revolve(((0.0, z0), (radius, z0), (radius, z1), (0.0, z1)), sides, role)


def strip(role: str, *pts: Vec3) -> Mesh:
    """One flat face, for a role that is seen from both sides."""
    mb = MeshBuilder()
    mb.face(mb.ring(pts), role)
    return mb.mesh()


def quarter(meshes: Meshes, turns: int) -> Meshes:
    """The meshes turned by quarters, counter-clockwise from above: what faced -Y faces +X after one."""
    for _ in range(turns % 4):
        meshes = [replace(m, verts=tuple((-y, x, z) for x, y, z in m.verts)) for m in meshes]
    return meshes


def centred(meshes: Meshes) -> Meshes:
    """The meshes with the middle of their footprint on the origin."""
    (x0, y0, _), (x1, y1, _) = bounds(meshes)
    dx, dy = -(x0 + x1) / 2, -(y0 + y1) / 2
    return [replace(m, verts=tuple((x + dx, y + dy, z) for x, y, z in m.verts)) for m in meshes]
