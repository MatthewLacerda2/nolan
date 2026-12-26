"""Whether a chair stacks on another of itself: tried, not declared. Pure Python.

A second one, straight over the first and a little forward or back, is let down until a part of it meets one of
the first (`surface_problem`, as the rules look for a crossing). It stacks where it comes down to `PITCH`.
"""
from collections.abc import Sequence
from dataclasses import replace

from core.mesh import add

from .parts import Bar, Shape, Slab, meet, surface_problem

PITCH = 0.21                                        # the most one adds to a stack's height, m
DOWN = tuple(0.21 - 0.015 * k for k in range(13))   # the heights it is tried at
ALONG = tuple(0.02 * k for k in range(-4, 5))       # and how far behind
FIT = 1.5e-3                                        # they may press this far into each other, m: a pad, a rubber stop


def shifted(part: Shape, by: tuple[float, float, float]) -> Shape:
    if isinstance(part, Slab):
        return replace(part, origin=add(part.origin, by))
    return replace(part, path=tuple(add(p, by) for p in part.path))


def _clear(parts: Sequence[Shape], by: tuple[float, float, float]) -> bool:
    for a in parts:
        moved = shifted(a, by)
        for b in parts:
            if meet(moved.box, b.box) and (surface_problem(moved, b)[0] > FIT or surface_problem(b, moved)[0] > FIT):
                return False
    return True


def stack_step(parts: Sequence[Shape]) -> tuple[float, float] | None:
    """(how much higher each stands on the one below, how far behind it), the lowest there is, or None."""
    best = None
    for y in sorted(ALONG, key=abs):
        low = None
        for z in DOWN:                              # it has to come down free all the way
            if not _clear(parts, (0.0, y, z)):
                break
            low = z
        if low is not None and (best is None or low < best[0] - 1e-9):
            best = (low, y)
    return best


BARS = Bar
