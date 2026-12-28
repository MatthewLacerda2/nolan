"""What the parts of a roof are made with: meshes round the origin, standing on z = 0. No bpy."""
import math
from collections.abc import Sequence
from dataclasses import replace

from core.mesh import Mesh, MeshBuilder, Vec3, box, bounds, revolve

from ..detail import WHOLE, Fine

Meshes = list[Mesh]


def block(w: float, d: float, z0: float, z1: float, role: str, x: float = 0.0, y: float = 0.0) -> Mesh:
    """A box `w` by `d` about (x, y)."""
    return box((x - w / 2, y - d / 2, z0), (x + w / 2, y + d / 2, z1), role)


def pipe(radius: float, z0: float, z1: float, role: str, sides: int = 8, fine: Fine = WHOLE) -> Mesh:
    return round_one(((0.0, z0), (radius, z0), (radius, z1), (0.0, z1)), sides, role, fine)


def round_one(outline: Sequence[tuple[float, float]], sides: int, roles: str | Sequence[str], fine: Fine) -> Mesh:
    """An outline of (radius, z) points turned about Z. Coarser it may have half the sides: each looks the way every second one
    did, as they shade flat, and it is as thick through."""
    if not fine.halved(roles if isinstance(roles, str) else roles[0], max(r for r, _ in outline), sides):
        return revolve(outline, sides, roles)
    half, step = sides // 2, 2 * math.pi / sides
    wider = math.sqrt(sides * math.sin(step) / (half * math.sin(2 * step)))
    return revolve([(r * wider, z) for r, z in outline], half, roles, start=math.pi / 2 - step / 2)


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


def centre(meshes: Meshes) -> tuple[float, float]:
    """The middle of their footprint."""
    (x0, y0, _), (x1, y1, _) = bounds(meshes)
    return (x0 + x1) / 2, (y0 + y1) / 2


def centred(meshes: Meshes, middle: tuple[float, float] | None = None) -> Meshes:
    """The meshes with the middle of their footprint, or the one given, on the origin."""
    dx, dy = (-c for c in middle or centre(meshes))
    return [replace(m, verts=tuple((x + dx, y + dy, z) for x, y, z in m.verts)) for m in meshes]
