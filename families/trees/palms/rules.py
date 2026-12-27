"""The rules a palm's plan keeps: `palm_problem` gives the first one it breaks. Pure Python; those on the finished mesh are in
core/built.py.
"""
import math

from core.mesh import dot, norm, sub
from core.rules import Problem, Range

from .crown import COSTA
from .fruit import PLUMP
from .kinds import Feather
from .measured import ratios
from .plan import Plan

INSIDE = 1e-6           # a frond starts in the trunk, m
CLEAR_PAST = 2          # the points of its line from its foot that may still be in it
SHARPEST = math.cos(math.radians(60))   # the most a rib turns at one point
PRESSED = 0.72          # two nuts are no nearer than this share of their widths
SLACK = 0.35            # what the largest a palm measures allows over its lengths, m


def palm_problem(plan: Plan) -> Problem | None:
    return _stem_problem(plan) or _frond_problem(plan) or _fruit_problem(plan) or _ratio_problem(plan)


def _stem_problem(plan: Plan) -> Problem | None:
    stem = plan.stem
    if stem.points[0] != (0.0, 0.0, 0.0):
        return Problem("trunk", "off the ground", f"its foot is at {stem.points[0]}")
    for a, b, r in zip(stem.points, stem.points[1:], stem.radii):
        if b[2] <= a[2] or r <= 0.0:
            return Problem("trunk", "no trunk could be", f"at z = {a[2]:.2f}")
    return None


def _frond_problem(plan: Plan) -> Problem | None:
    stem, least = plan.stem, plan.stem.length - plan.spec.species.clasp - 1e-6
    for frond in plan.fronds:
        name, points = f"{'dead ' if frond.dead else ''}frond {frond.place}", frond.rib.points
        if stem.outside(points[0]) > INSIDE or (frond.foot < least and not frond.dead):
            return Problem(name, "floats", f"it starts {stem.outside(points[0]):.3f} m off the trunk's top")
        if min(p[2] for p in points) < 0.0:
            return Problem(name, "below the ground", f"at z = {min(p[2] for p in points):.2f}")
        near = min(stem.outside(p) for p in points[CLEAR_PAST:])
        if near <= 0.0 and frond.age > 0.2:
            return Problem(name, "runs through the trunk", f"{-near:.3f} m into it")
        for a, b, c in zip(points, points[1:], points[2:]):
            if dot(norm(sub(b, a)), norm(sub(c, b))) < SHARPEST:
                return Problem(name, "folds back", f"at {tuple(round(x, 2) for x in b)}")
        step = max(map(math.dist, points, points[1:]))
        for blade in frond.blades:
            if min(math.dist(blade.foot, p) for p in points) > step:
                return Problem(name, "floats", "a leaflet is off its rib")
    if plan.dims.crown_base < 0.0:
        return Problem("crown", "below the ground", f"a leaf reaches z = {plan.dims.crown_base:.2f}")
    return None


def _fruit_problem(plan: Plan) -> Problem | None:
    for k, bunch in enumerate(plan.bunches):
        if plan.stem.outside(bunch.stalk.points[0]) > INSIDE:
            return Problem(f"bunch {k}", "floats", "its stalk is off the trunk")
        for j, nut in enumerate(bunch.nuts):
            if plan.stem.outside(nut.middle) < 0.3 * nut.length:
                return Problem(f"nut {k}.{j}", "runs into the trunk", f"its middle is {plan.stem.outside(nut.middle):.3f} m off it")
            for other in bunch.nuts[:j]:
                if math.dist(nut.middle, other.middle) < PRESSED * PLUMP * (nut.length + other.length) / 2:
                    return Problem(f"nut {k}.{j}", "runs into another", f"{math.dist(nut.middle, other.middle):.3f} m apart")
    return None


def _ratio_problem(plan: Plan) -> Problem | None:
    found = ratios(plan)
    for name, (lo, hi) in plan.spec.species.spans.items():
        if not lo <= found[name] <= hi:
            return Problem("palm", "unlike a measured one", f"its {name} is {found[name]:.2f}, not {lo} to {hi}")
    return None


def size_ranges(plan: Plan) -> tuple[Range, Range, Range]:
    """The least and the most a palm with this trunk and these fronds measures."""
    leaf, stem = plan.spec.species.leaf, plan.stem
    side = leaf.leaflet[1] if isinstance(leaf, Feather) else (1.0 - COSTA) * leaf.blade[1]
    reach = max(sum(map(math.dist, f.rib.points, f.rib.points[1:])) for f in plan.fronds) + side + SLACK
    across = (0.6 * reach, 2 * reach + math.hypot(*stem.top[:2]))
    return across, across, (stem.top[2], stem.top[2] + reach)
