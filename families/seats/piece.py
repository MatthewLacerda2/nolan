"""What every kind of seat's plan holds, whatever it is made of: its parts, their meshes, weight and colours. Pure Python."""
import math
from dataclasses import dataclass
from functools import cached_property
from typing import Any

from core.furniture.parts import Shape
from core.furniture.solids import part_mesh, role_meshes
from core.furniture.weight import weight
from core.mesh import Mesh

HARD: float = math.radians(50)  # an edge that turns more than this is shaded hard
SOFT: float = math.radians(80)  # and of cloth: little but its seams


@dataclass(frozen=True)
class Finish:
    """What an object is of, and its colours: the second is of a two-coloured weave, or of a cushion's cord."""

    surface: str
    colours: tuple[str, str]


@dataclass(frozen=True)
class Piece:
    spec: Any                           # the kind's own: `kind`, `seed` and `color_seed`, and its options
    variants: Any                       # what tells two apart; it has a `style` and a `place`
    parts: tuple[Shape, ...]
    finishes: dict[str, Finish]         # role -> finish

    @cached_property
    def solids(self) -> dict[str, list[Mesh]]:
        """Each part's closed meshes at full detail, by its name."""
        return {p.name: part_mesh(p) for p in self.parts}

    def hard(self, role: str) -> float:
        """An edge of a role's mesh that turns more than this is shaded hard."""
        return SOFT if role in ("body", "cushion", "pillow") and self.finishes[role].surface != "wicker" else HARD

    def meshes(self, level: int = 0) -> dict[str, Mesh]:
        """One mesh per role at a level of detail, its faces' roles the zones that `finishes` paints."""
        return role_meshes(self.parts, self.solids, self.finishes, level, self.hard)

    @cached_property
    def weight(self) -> tuple[float, float, float]:
        """(kg, x, y) of its centre of mass."""
        return weight(self.parts, self.solids, {role: f.surface for role, f in self.finishes.items()})

    @property
    def materials(self) -> dict[str, dict[str, str]]:
        """The sidecar's: what each object is of, and its colour, with a second one where some of it has that."""
        two = {role for role in self.finishes if any(p.role == role and getattr(p, "checks", 0) for p in self.parts)}
        two |= {p.role for p in self.parts for m in self.solids[p.name] if m.roles[0] == f"{p.role} 2"}
        return {role: {"surface": f.surface, "color": f.colours[0], **({"second_color": f.colours[1]} if role in two else {})}
                for role, f in self.finishes.items()}
