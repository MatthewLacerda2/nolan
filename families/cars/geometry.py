"""The meshes of a car from its plan, at a level of detail. Pure Python: build.py turns them into
Blender objects. Only here do a car's parts become geometry, and only here is there a `Detail`.

A car is one object for each role, and each goes coarse by its own size: the body by the car's length, the lamps by
the car's width, a wheel by its own. So a part is made for the smallest object that something of it goes in (`_sizes`).
"""
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any

from core.levels import detail_at
from core.mesh import FULL, Detail, Mesh, MeshBuilder, mirror_x, with_mirror

from . import parts as library
from .body import SHELL_ROLES, Layout, Surface, build_shell
from .structure import BOTH, RIGHT, Part


@dataclass(frozen=True)
class Piece:
    """One solid or surface of a part; several make up a lamp or a grille, under one name."""

    name: str
    mesh: Mesh
    mirrored: bool = False      # its second half is the mirror image of its first


@dataclass(frozen=True)
class Car:
    """All the meshes of one car."""

    shell: Mesh                             # the closed body, before the cutters
    cutters: tuple[tuple[str, Mesh], ...]   # taken from the shell in this order, by part
    parts: tuple[Piece, ...]                # everything else on the body
    wheel: Mesh                             # the left wheel about its hub; the right is its mirror
    slack: float = 0.0                      # what the shell may leave out, m; 0 at level 0

    @property
    def fittings(self) -> Mesh:
        """All the parts as one mesh."""
        mb = MeshBuilder()
        for piece in self.parts:
            mb.add(piece.mesh)
        return mb.mesh()


def _sided(mesh: Mesh, sides: tuple[int, ...]) -> Mesh:
    return with_mirror(mesh) if sides == BOTH else mirror_x(mesh) if sides == RIGHT else mesh


def make(on: Surface, parts: Sequence[Part], wheel: dict[str, Any], detail_of: Callable[[str], Detail] = lambda name: FULL,
         own: Surface | None = None) -> Car:
    """Every part made on the shell `on`, each at the detail its name has, and the wheel, which is made on its own. A coarser car
    has a shell of its `own` under them."""
    body = own or on
    cutters: list[tuple[str, Mesh]] = []
    pieces: list[Piece] = []
    for part in parts:
        ground = on if (detail := detail_of(part.name)) == on.detail else on.at(detail, own)
        cutter, meshes = part.make(ground.face(part.at) if part.at else ground, **part.size)
        if cutter:
            cutters.append((part.name, _sided(cutter, part.sides)))
        pieces += [Piece(part.name, _sided(m, part.sides), part.sides == BOTH) for m in meshes]
    return Car(body.shell, tuple(cutters), tuple(pieces), library.wheel_mesh(**wheel, detail=detail_of(WHEEL)), body.detail.slack)


WHEEL = "wheel"             # what `make` asks the detail of a wheel by
END_SLACK = (0.0, 0.003, 0.004)       # the two ends of the shell are this near to level 0's at each level, m: a lamp stands on them,
#                                         and may be at a coarser level than the body is


SHELL_SLACK = (0.0, 0.005, 0.009)       # and the rest of it this near: over so large and smooth a thing the light bends before the outline does


def at_level(on: Surface, lay: Layout, parts: Sequence[Part], wheel: dict[str, Any], full: Car, level: int, eased: Mapping[str, float] = MappingProxyType({})
             ) -> Car:
    """The car at a coarser level: the shell of that level, and the parts of the plan on it. What has something in a role
    `eased` leaves out only that share of what the level would."""
    sizes, own = _sizes(full), _role_sets(full)

    def of(roles: Iterable[str], size: float) -> Detail:
        detail, share = detail_at(level, size), min(eased.get(role, 1.0) for role in roles)
        return Detail(1.0 - share * (1.0 - detail.share), share * detail.slack)
    body = of(skins := {SHELL_ROLES.get(role, role) for role in full.shell.roles}, sizes["body"])
    less = min(eased.get(role, 1.0) for role in skins)
    shell = build_shell(lay, body.at_most(less * SHELL_SLACK[level]), body.at_most(less * END_SLACK[level]))
    details = {name: of(roles, min(sizes[role] for role in roles)) for name, roles in own.items()}
    details[WHEEL] = of((WHEEL,), 2 * wheel["radius"])
    return make(on, parts, wheel, lambda name: details.get(name, body), Surface(shell, body))


def _role_sets(full: Car) -> dict[str, set[str]]:
    """The roles of each part, by its name."""
    out: dict[str, set[str]] = {}
    for name, mesh in (*full.cutters, *((p.name, p.mesh) for p in full.parts)):
        out.setdefault(name, set()).update(mesh.roles)
    return out


def _sizes(full: Car) -> dict[str, float]:
    """The largest extent of the object of each role, m, as large as it is before anything is cut from it."""
    spans: dict[str, list[list[float]]] = {}
    for mesh in (full.shell, *(m for _, m in full.cutters), *(p.mesh for p in full.parts)):
        for role in set(mesh.roles):
            used = {i for f, r in zip(mesh.faces, mesh.roles) if r == role for i in f}
            spans.setdefault(SHELL_ROLES.get(role, role), []).append([c for i in used for c in mesh.verts[i]])
    return {role: _extent(flat) for role, flat in spans.items()}


def _extent(meshes: Iterable[Sequence[float]]) -> float:
    return max(max(max(flat[k::3]) for flat in meshes) - min(min(flat[k::3]) for flat in meshes) for k in range(3))
