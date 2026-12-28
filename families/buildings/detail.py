"""How a building is drawn at each level of detail. No bpy.

The plan draws every part once, at full detail: for its rules, for the sidecar and for level 0. It keeps
how it drew them (`Sketch`), so that `drawn` can have the same parts drawn again coarser, from the same numbers. A function that
draws takes a `Fine`, by default the full one, and says in its own module what its part becomes with less. What it is told of
sizes, places and choices never depends on it.

An object of a building is all that has one role, and rusty shows each by its own size, so each role has a `Detail` of its
own: the bars of a window go by the size of all the frames, those of a lone awning by that of the awning. Hence what two roles
make together (a pane before its frame, a window in its hole) has to hold with each of them at any level.
"""
import math
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import TypeVar

from core.levels import detail_at
from core.mesh import FULL, Detail, bounds

from .face import Box, Quad, Solid

FEWER: float = 4.0          # like things in a row stand no closer than this many slacks, about as many pixels where the level starts
THIN: float = 0.4           # what stands out from a wall in a grid loses its sides under so many slacks ..
SPREAD: float = 0.7         # .. and its front is broader by this share of its depth: the tangent of a middling angle to look from
TURNED: float = math.radians(8.0)        # a plainer moulding looks this near to the way it did ..
NEAR: float = 1.5           # .. no more than so many slacks away
LEVEL: float = 0.4          # how much of a level face is seen from where a level starts: under 25 degrees up or down to most of a building
SPOT: float = 2.5           # a face no larger than so many slacks either way is a spot
DEEP: dict[str, float] = {"frame": 3.0}      # the sides of a frame, slivers beside its glass, go from so many slacks on
Line = tuple[tuple[float, float], ...]      # (off, z) points


@dataclass(frozen=True)
class Fine:
    """The `Detail` of each role's object; full for one that is not named."""
    details: Mapping[str, Detail] = field(default_factory=dict)

    def __call__(self, role: str) -> Detail:
        return self.details.get(role, FULL)

    def slack(self, role: str) -> float:
        return self(role).slack

    def under(self, role: str, size: float, times: float = 1.0) -> bool:
        """Whether something of this size is left out of the object of a role: it is no more than its slack, or so many `times` it."""
        return 0.0 < size <= times * self.slack(role)

    def together(self, role: str, pitch: float) -> int:
        """How many neighbours of a row of like things, `pitch` apart, are drawn as one, as wide as they are together: the
        row stays as dense, and what is behind it shows as much."""
        return max(1, math.ceil(FEWER * self.slack(role) / pitch))

    def sides(self, role: str, keep: Iterable[str], wide: float, high: float, deep: float) -> tuple[str, ...]:
        """The faces of a block on a wall that are drawn: those that show how far it stands out go where that, or their other side,
        is under the slack, or where both are within a few of it. Its front never does, and a block without one keeps a face. The wall closes what is
        left; a block that shows its inner side too stands before none, as a newel or a finial does, and keeps them all."""
        slack = self.slack(role) * DEEP.get(role, 1.0)
        size = {"u": (high, deep), "z": (wide, LEVEL * deep)}
        keep = tuple(keep)
        if not slack or "in" in keep:
            return keep
        return tuple(k for k in keep if k[0] not in size or min(size[k[0]]) > slack and max(size[k[0]]) > SPOT * slack) or keep[:1]

    def strip(self, role: str, profile: Line) -> Line:
        """The profile of a strip along a wall, from its foot out and back: where it stands out by far less than the slack, a band is its
        front alone, taller by what its sides hid of the wall (`spread`), and a blade its slope. A blade's lip goes before that."""
        if len(profile) != 4:
            return profile
        (_, _), (out, z0), (_, z1), (_, z2) = profile
        if not (more := self.spread(role, out - profile[0][0])):
            return (*profile[:2], profile[3]) if z1 != z2 and self.under(role, z1 - z0) else profile
        return ((out, max(min(z0, 0.0), z0 - more / 2)), (out, z1 + more / 2)) if z1 == z2 else profile[2:]

    def spread(self, role: str, depth: float) -> float:
        """How much broader a thin thing that stands `depth` out is as its front alone, or 0 where it keeps its sides. A wall with hundreds
        of them, each finer than a pixel, is as light or dark as what they cover of it, and from most places that is mostly by their sides."""
        return SPREAD * depth if self.under(role, depth, THIN * DEEP.get(role, 1.0)) else 0.0

    def line(self, role: str, line: Line, back: float) -> Line:
        """A moulding's profile without the points that make no difference, to its shape or to its light: what goes straight past some
        points looks everywhere the way a piece close by did. One that stands out by no more than the slack is a flat strip, as far out as it was."""
        slack = self.slack(role)
        if not slack:
            return line
        out = max(off for off, _ in line)
        if out - back <= slack:
            return (out, line[0][1]), (out, line[-1][1])
        kept, k = [0], 0
        while k < len(line) - 1:
            k = next(j for j in range(len(line) - 1, k, -1) if j == k + 1 or _straight(line[k:j + 1], slack))
            kept.append(k)
        return tuple(line[k] for k in kept)

    def halved(self, role: str, radius: float, sides: int) -> bool:
        """Whether something round is as good with half its sides: they are no further from the round than the slack."""
        return self.slack(role) >= radius * (1 - math.cos(2 * math.pi / sides))


def _straight(line: Line, slack: float) -> bool:
    """Whether the straight way from a line's first point to its last is as good as the line."""
    (a, b), (c, d) = line[0], line[-1]
    way, length = math.atan2(d - b, c - a), math.hypot(c - a, d - b)
    if length <= 1e-9 or any(abs((x - a) * (d - b) - (z - b) * (c - a)) > slack * length for x, z in line):
        return False
    alike = [(p, q) for p, q in zip(line, line[1:])
             if abs(math.remainder(math.atan2(q[1] - p[1], q[0] - p[0]) - way, 2 * math.pi)) <= TURNED]
    places = ((a + (c - a) * k / 8, b + (d - b) * k / 8) for k in range(9))
    return all(any(_away(at, p, q) <= NEAR * slack for p, q in alike) for at in places)


def _away(at: tuple[float, float], p: tuple[float, float], q: tuple[float, float]) -> float:
    """How far a point is from the way between two others."""
    (x, z), (dx, dz) = (at[0] - p[0], at[1] - p[1]), (q[0] - p[0], q[1] - p[1])
    share = min(1.0, max(0.0, (x * dx + z * dz) / (dx * dx + dz * dz))) if dx or dz else 0.0
    return math.hypot(x - share * dx, z - share * dz)


WHOLE = Fine()          # level 0
Item = Box | Quad | Solid
T = TypeVar("T")


def once(make: Callable[..., T]) -> Callable[..., T]:
    """`make`, which at full detail makes its part one time only, however often a plan asks for it."""
    kept: list[T] = []

    def again(fine: Fine = WHOLE) -> T:
        if fine.details:
            return make(fine=fine)
        if not kept:
            kept.append(make())
        return kept[0]
    return again


class Sketch:
    """What a plan has drawn, and how."""

    def __init__(self) -> None:
        self.boxes: list[Box] = []
        self.quads: list[Quad] = []
        self.solids: list[Solid] = []
        self.drawings: list[Callable[..., object]] = []

    def draw(self, make: Callable[..., object], *args):
        """What `make(*args)` returns: a list of what it drew, or a tuple with such lists in it and whatever else it tells. It is called again
        with a coarser `fine`, and must then draw the same part."""
        def again(fine: Fine):
            return make(*args, fine=fine)
        self.drawings.append(again)
        made = make(*args)
        _sort(made, self.boxes, self.quads, self.solids)
        return made


def _sort(made, boxes: list[Box], quads: list[Quad], solids: list[Solid]) -> None:
    kinds = {Box: boxes, Quad: quads, Solid: solids}
    for part in made if isinstance(made, tuple) else (made,):
        for item in part if isinstance(part, list) else ():
            if type(item) in kinds:
                kinds[type(item)].append(item)


def extents(plan) -> dict[str, float]:
    """The largest extent of the object of each role, at full detail."""
    ends: dict[str, list[Sequence[float]]] = {}
    for part in (*plan.tiers, *plan.parts):
        ends.setdefault(part.role, []).extend((part.lo, part.hi))
    for quad in plan.quads:
        ends.setdefault(quad.role, []).extend(quad.pts)
    for solid in plan.solids:
        lo, hi = bounds([solid.mesh])
        for role in set(solid.mesh.roles):          # one of several roles is as good as its whole
            ends.setdefault(role, []).extend((lo, hi))
    return {role: max(max(line) - min(line) for line in zip(*points)) for role, points in ends.items()}


def drawn(plan, level: int) -> tuple[tuple[Box, ...], tuple[Quad, ...], tuple[Solid, ...]]:
    """The boxes, quads and solids of a plan at a level of detail."""
    if not level:
        return plan.parts, plan.quads, plan.solids
    fine = Fine({role: detail_at(level, size) for role, size in extents(plan).items()})
    boxes, quads, solids = [], [], []
    for again in plan.drawings:
        _sort(again(fine), boxes, quads, solids)
    return tuple(boxes), tuple(quads), tuple(solids)
