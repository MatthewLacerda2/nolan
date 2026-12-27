"""What a car is made of, as data: its parts, where each goes and how large it is, with no mesh.
Pure Python. A kind's recipe fills a `Draft`, plan.py freezes it, geometry.py makes the meshes.

A part says where it goes in one of two ways. Most name a `Place` on the body, found again on
the shell when the part is made. The rest take points the plan measured: a line along the body
(a shut line, a strip, a wiper's blade), or a foot on it.
"""
import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field, replace
from typing import Any

from core.mesh import Mesh, Vec3, add, norm, scale
from core.streams import Streams

from . import fittings
from .body import J_ROCKER, Layout, Surface, build_shell, wrap_lines
from .kind import Kind, Variants
from .laid import Face, Path, Place, Point2, spread
from .lines import Line, shut_line
from .shape import Keys

LEFT, RIGHT, BOTH = (1,), (-1,), (1, -1)        # `Part.sides`: as drawn, its mirror image, both


@dataclass(frozen=True)
class Part:
    """One part: `make(ground, **size)` gives its cutter, or None, and its meshes, drawn in the
    middle of the car or on its left (+X). `ground` is the body seen from `at`, a `Face`, or the
    whole `Surface` for a part that names no place."""

    name: str
    make: Callable[..., tuple[Mesh | None, Sequence[Mesh]]]
    at: Place | None = None
    sides: tuple[int, ...] = LEFT
    size: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class Light:
    role: str                   # headlight | taillight | indicator
    kind: str                   # main | fog | repeater
    side: str                   # left | right | centre
    centre: Vec3                # on the lens
    size: tuple[float, float]   # width and height of the outline, m
    shape: str


@dataclass(frozen=True)
class Footprint:
    """What a part covers of the body: a convex outline on the shell, seen along `toward`."""

    name: str
    outline: tuple[Vec3, ...]
    toward: Vec3


@dataclass(frozen=True)
class Door:
    name: str
    side: str
    kind: str                   # hinged | sliding | tailgate | boot | twin_rear
    x: float                    # body side plane (sides) or y of the face (rear)
    outline: tuple[tuple[float, float], ...]   # (y, z) on the side; (x, z) at the rear


@dataclass(frozen=True)
class Wheel:
    name: str
    hub: Vec3
    radius: float
    width: float
    steers: bool
    side: str                   # left (+X) | right (-X)


def rounded_off(p: Sequence[float]) -> Vec3:
    return tuple(round(c, 4) for c in p)


@dataclass
class Draft:
    """A car being put together on its body: what dress.py's functions read and add to."""

    kind: Kind
    v: Variants                 # what the body has no room for is taken out of it, what it needs put in
    k: Keys
    lay: Layout
    seeded: Streams
    on: Surface = field(init=False)         # the shell at full detail, to measure places and sizes on
    upright: float = field(init=False)      # how far an upright tail lamp reaches in from the corner, m
    ends: dict[bool, dict[int, list[Vec3]]] = field(init=False)     # body.wrap_lines, front and rear
    arches: list[Part] = field(default_factory=list)    # the large cuts, made before all others
    parts: list[Part] = field(default_factory=list)
    lines: list[Line] = field(default_factory=list)
    lights: list[Light] = field(default_factory=list)
    footprints: list[Footprint] = field(default_factory=list)
    doors: list[Door] = field(default_factory=list)
    wheels: list[Wheel] = field(default_factory=list)
    wheel: dict[str, Any] = field(default_factory=dict)     # parts.wheel_mesh's own measures
    points: dict[str, Vec3] = field(default_factory=dict)
    cab_end: float = math.inf               # the y at which a cab ends, where a bed is parted from it

    def __post_init__(self) -> None:
        self.v = replace(self.v, quarter_window=self.lay.zones.quarter)
        self.on = Surface(build_shell(self.lay))
        self.upright = self.seeded("upright lamp").draw(self.kind.upright_wide)
        self.ends = {front: wrap_lines(self.lay, front) for front in (True, False)}

    @property
    def door_end(self) -> float:
        """The y at which the last side door ends."""
        return max(y for d in self.doors if d.side != "rear"
                   for y, z in d.outline if z < self.lay.belt.at(y))

    def lip(self, front: bool) -> float:
        """Height of a bumper's lower edge in the middle of the car."""
        row = self.ends[front][J_ROCKER + 1]
        return row[len(row) // 2][2]

    def all_parts(self) -> tuple[Part, ...]:
        """In the order they are cut and joined."""
        lines = [Part(f"line_{n.name}", shut_line, None, n.sides, {"path": n.drawn, "closed": n.closed})
                 for n in self.lines]
        return (*self.arches, *lines, *self.parts)

    def wear(self, name: str, make: Callable, at: Place | None = None,
             sides: tuple[int, ...] = LEFT, **size: Any) -> None:
        self.parts.append(Part(name, make, at, sides, size))

    def footprint(self, name: str, face: Face, points: Sequence[Point2],
                  sides: tuple[int, ...] = LEFT) -> None:
        self.cover(name, [face.at(a, b) for a, b in points], face.d, sides)

    def cover(self, name: str, outline: Sequence[Vec3], toward: Vec3,
              sides: tuple[int, ...] = LEFT) -> None:
        for side in sides:
            self.footprints.append(
                Footprint(name, tuple(outline), toward) if side > 0 else
                Footprint(name, tuple((-x, y, z) for x, y, z in outline[::-1]),
                          (-toward[0], *toward[1:])))

    def lamp(self, role: str, kind: str, label: str, make: Callable, at: Place, points: Sequence[Point2],
             sides: tuple[int, ...] = BOTH, **size: Any) -> None:
        """A lamp that covers `points` of the body, and its light in the sidecar, whose shape is
        called `label`."""
        self.wear(role if kind == "main" else kind, make, at, sides, **size)
        face = self.on.face(at)
        self.footprint(f"{role}_{kind}", face, points, sides)
        a0, a1, b0, b1 = spread(points)
        x, y, z = rounded_off(face.at((a0 + a1) / 2, (b0 + b1) / 2))
        for side, sx in (("left", x), ("right", -x)) if sides == BOTH else (("centre", x),):
            self.lights.append(Light(role, kind, side, (sx, y, z),
                                     (round(a1 - a0, 3), round(b1 - b0, 3)), label))

    def strip(self, path: Path, height: float, thick: float) -> None:
        """A rub strip along a path on the left side, and its mirror image."""
        self.wear("strip", fittings.moulding, None, BOTH, path=path, height=height, out=thick, role="trim")
        h = height / 2
        for (p, n), (q, m) in zip(path, path[1:]):
            self.cover("strip", [(*p[:2], p[2] - h), (*q[:2], q[2] - h), (*q[:2], q[2] + h),
                                 (*p[:2], p[2] + h)], norm(scale(add(n, m), -1.0)), BOTH)

    def badge(self, at: Place, b: float) -> None:
        face = self.on.face(at)
        self.wear("badge", fittings.badge, at, b=b)
        self.footprint("badge", face, fittings.badge_outline(face, b))
