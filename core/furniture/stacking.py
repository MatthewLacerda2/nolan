"""Whether a piece stacks on another of itself: tried, not declared. Pure Python.

A second one, straight over the first and a little forward or back, is let down until a part of it meets one of
the first (`surface_problem`, as the rules look for a crossing). It stacks where it comes down to `PITCH`, and comes
off again, straight up or up and forward.
"""
from collections.abc import Sequence
from dataclasses import replace

from core.mesh import add

from .parts import Shape, Slab, meet, surface_problem

PITCH = 0.21                                        # the most one adds to a stack's height, m
STEP = 0.015                                        # from one height it is tried at to the next, m
CONTACT = 5e-4                                      # and how near to where they meet it is then let down
ALONG = tuple(0.02 * k for k in range(-5, 3))       # and how far behind
LIFTS = (0.03, 0.07, 0.12, 0.2, 0.3, 0.45)          # how high it is lifted, to see that it comes off, m
SLOPES = (0.0, 0.25, 0.5, 0.8)                       # and how far forward meanwhile, a share of that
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


def way_off(parts: Sequence[Shape], step: tuple[float, float]) -> float | None:
    """How far forward one moves for each metre it is lifted, to come off the one below without meeting it; None
    where there is no such way."""
    for slope in SLOPES:
        if all(_clear(parts, (0.0, step[1] - slope * up, step[0] + up)) for up in LIFTS):
            return slope
    return None


def stack_step(parts: Sequence[Shape]) -> tuple[float, float] | None:
    """(how much higher each stands on the one below, how far behind it), the lowest there is, or None."""
    found = []
    for y in ALONG:
        low = PITCH
        if not _clear(parts, (0.0, y, low)):
            continue
        while low > STEP and _clear(parts, (0.0, y, low - STEP)):
            low -= STEP
        meets = max(0.0, low - STEP)
        while low - meets > CONTACT:
            middle = (low + meets) / 2
            low, meets = (middle, meets) if _clear(parts, (0.0, y, middle)) else (low, middle)
        found.append((round(low, 6), abs(y), y))
    for low, _, y in sorted(found):
        if way_off(parts, (low, y)) is not None:
            return low, y
    return None
