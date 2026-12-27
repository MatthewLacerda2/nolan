"""What a recipe gives, and the hollow blocks and the grips that several of them use. Pure Python."""
import math
from collections.abc import Sequence
from dataclasses import dataclass, field

from core.furniture.boards import Shelf
from core.furniture.fronts import Front
from core.furniture.handles import KNOBS
from core.furniture.parts import Shape, Slab
from core.furniture.weight import DENSITY
from core.mesh import Vec2
from core.streams import Streams

WALLS = {"wood": 0.018, "paint": 0.018, "stone": 0.020, "concrete": 0.018}      # of a hollow block, m; one of metal is sheet
X, Y = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)


@dataclass(frozen=True)
class Made:
    """A base: its parts, those of them that the top lies on, and what the sidecar tells of it."""

    parts: Sequence[Shape]
    on: Sequence[Shape]
    fronts: Sequence[Front] = ()
    shelves: Sequence[Shelf] = ()


@dataclass(frozen=True)
class Hollow(Slab):
    """A block with an outline that is boards round nothing, or a shell: `filled` is what it weighs for all it holds, kg/m3."""

    filled: float | None = field(default=None, kw_only=True)


def block(name: str, role: str, outline: Sequence[Vec2], z0: float, z1: float, surface: str, joins: tuple = (), edge: float = 0.003,
          at: Vec2 = (0.0, 0.0), grid: float = 0.045) -> Hollow:
    """One that stands upright, its grain up it."""
    ring = list(zip(outline, (*outline[1:], outline[0])))
    area = abs(sum(p[0] * q[1] - q[0] * p[1] for p, q in ring)) / 2
    wall = WALLS.get(surface)
    filled = DENSITY[surface] * min(1.0, wall * (sum(math.dist(p, q) for p, q in ring) / area + 1.0 / (z1 - z0))) if wall else None
    return Hollow(name, role, (*at, z0), X, Y, tuple(outline), z1 - z0, joins, edge, grain="z", grid=grid, rim=2, filled=filled)


def grip(seeded: Streams, handle_of: str) -> tuple[tuple[float, ...], str]:
    """(three shares that the sizes of the handles are, the shape of the knobs): one for all the drawers of a table."""
    draws = seeded("handle size")
    knob = seeded("knob").pick({"disc": 2, "ball": 1, "cone": 1} if handle_of == "steel" else dict.fromkeys(KNOBS, 1))
    return (draws.share(), draws.share(), draws.share()), knob
