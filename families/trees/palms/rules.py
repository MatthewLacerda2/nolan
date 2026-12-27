"""The rules a palm's plan keeps: `palm_problem` gives the first one it breaks. Pure Python; those on the finished mesh are in
core/built.py.
"""
import math

from core.mesh import Vec3, dot, norm, sub
from core.rules import Problem, Range
from core.vegetation.frond import Rib

from .crown import COSTA
from .fruit import PLUMP
from .kinds import Feather
from .measured import ratios
from .plan import Plan
from .trunk import BARE

INSIDE = 1e-6           # a frond starts in the trunk, m
CLEAR_PAST = 2          # the points of its line from its foot that may still be in it
SHARPEST = math.cos(math.radians(60))   # the most a rib turns at one point
HUNG, TOUCHING = 0.8, 1.1       # the most from a stalk's end to the nearest nut, and from a nut to an earlier one, of a nut's length
PRESSED = 0.72          # two nuts are no nearer than this share of their widths
ON_RIB = 1e-3           # what `_off` allows: a centimetre or so to the side, m
SLACK = 0.35            # what the largest a palm measures allows over its lengths, m


def _off(rib: Rib, p: Vec3) -> float:
    """How much longer the way between two neighbouring points of a rib is by way of `p`, m: 0 on the rib."""
    away = [math.dist(p, q) for q in rib.points]
    return min(a + b - math.dist(q, r) for a, b, q, r in zip(away, away[1:], rib.points, rib.points[1:]))


def palm_problem(plan: Plan) -> Problem | None:
    return _stem_problem(plan) or _boot_problem(plan) or _frond_problem(plan) or _fruit_problem(plan) or _ratio_problem(plan)


def _stem_problem(plan: Plan) -> Problem | None:
    stem = plan.stem
    if stem.points[0] != (0.0, 0.0, 0.0):
        return Problem("trunk", "off the ground", f"its foot is at {stem.points[0]}")
    for a, b, r in zip(stem.points, stem.points[1:], stem.radii):
        if b[2] <= a[2] or r <= 0.0:
            return Problem("trunk", "no trunk could be", f"at z = {a[2]:.2f}")
    return None


def _boot_problem(plan: Plan) -> Problem | None:
    for k, boot in enumerate(plan.bark.boots):
        if boot.gone < BARE:
            return Problem(f"old leaf base {k}", "on the trunk's bare foot", f"{boot.gone:.2f} m along it, not {BARE} or more")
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
        if not (frond.blades or frond.fan):
            return Problem(name, "bare", "it has neither leaflets nor a fan")
        if any(_off(frond.rib, blade.foot) > ON_RIB for blade in frond.blades):
            return Problem(name, "floats", "a leaflet is off its rib")
        if frond.fan and math.dist(frond.fan.middle, frond.rib.at(frond.stalk)[0]) > ON_RIB:
            return Problem(name, "floats", "its fan is off the end of its stalk")
    if plan.dims.crown_base < 0.0:
        return Problem("crown", "below the ground", f"a leaf reaches z = {plan.dims.crown_base:.2f}")
    return None


def _fruit_problem(plan: Plan) -> Problem | None:
    for k, bunch in enumerate(plan.bunches):
        if plan.stem.outside(bunch.stalk.points[0]) > INSIDE:
            return Problem(f"bunch {k}", "floats", "its stalk is off the trunk")
        if any(_off(bunch.stalk, strand.foot) > ON_RIB for strand in bunch.strands):
            return Problem(f"bunch {k}", "floats", "a strand is off its stalk")
        if any(plan.stem.outside(strand.foot) <= 0.0 for strand in bunch.strands):
            return Problem(f"bunch {k}", "runs into the trunk", "a strand starts in it")
        if bunch.nuts and min(math.dist(nut.middle, bunch.stalk.points[-1]) / nut.length for nut in bunch.nuts) > HUNG:
            return Problem(f"bunch {k}", "floats", "its nuts are off its stalk")
        for j, nut in enumerate(bunch.nuts):
            if plan.stem.outside(nut.middle) < 0.3 * nut.length:
                return Problem(f"nut {k}.{j}", "runs into the trunk", f"its middle is {plan.stem.outside(nut.middle):.3f} m off it")
            if j and min(math.dist(nut.middle, other.middle) for other in bunch.nuts[:j]) > TOUCHING * nut.length:
                return Problem(f"nut {k}.{j}", "floats", "it touches no other of its bunch")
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
