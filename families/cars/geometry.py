"""The meshes of a car from its plan, at a level of detail. Pure Python: build.py turns them into
Blender objects. Only here do a car's parts become geometry, and only here is there a `Detail`.
"""
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from core.mesh import FULL, Detail, Mesh, MeshBuilder, mirror_x, with_mirror

from . import parts as library
from .body import Surface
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

    @property
    def fittings(self) -> Mesh:
        """All the parts as one mesh."""
        mb = MeshBuilder()
        for piece in self.parts:
            mb.add(piece.mesh)
        return mb.mesh()


def _sided(mesh: Mesh, sides: tuple[int, ...]) -> Mesh:
    return with_mirror(mesh) if sides == BOTH else mirror_x(mesh) if sides == RIGHT else mesh


def make(on: Surface, parts: Sequence[Part], wheel: dict[str, Any], detail: Detail = FULL) -> Car:
    """Every part made on the shell `on`, and the wheel, which is made on its own. The shell has
    one level: only the parts on it and the wheels get coarser."""
    if detail != on.detail:
        on = Surface(on.shell, detail)
    cutters: list[tuple[str, Mesh]] = []
    pieces: list[Piece] = []
    for part in parts:
        cutter, meshes = part.make(on.face(part.at) if part.at else on, **part.size)
        if cutter:
            cutters.append((part.name, _sided(cutter, part.sides)))
        pieces += [Piece(part.name, _sided(m, part.sides), part.sides == BOTH) for m in meshes]
    return Car(on.shell, tuple(cutters), tuple(pieces), library.wheel_mesh(**wheel, detail=detail))
