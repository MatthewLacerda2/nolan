"""The rules a vessel's plan keeps: `vessel_problem` gives the first one it breaks. Pure Python;
the ones on the finished mesh are in core/built.py.
"""
import math

from core.rules import Problem, Range

from .handle import BEND, Handle, opening, tightest_bend
from .kinds import FORMS, MATERIALS
from .plan import SAUCER_CLEARANCE, Plan, clearance, surface_height
from .profile import from_segment, radius_at
from .ratios import ratio_problem

# Over a form's own ranges, which its rim and height are drawn from:
BELLY = (0.94, 1.5)            # the body's widest over its rim, one fitted to its capacity included
FITTED = 1.12                   # a height or a saucer fitted to the rest
HANDLE_REACH = 0.055            # of a handle past the body, m
STANDS = 5e-4                   # a cup stands at most this far off its saucer, m
ROOT = 8e-4                     # a handle's line ends at most this far off the wall, onto which its surface runs, m
BEHIND = 2e-4                   # and no point of that surface lies this far behind the wall, m
FOLDED = 0.1                    # a handle's surface faces at least this much out, 1 for straight out
NEAR = 0.012                    # the inside is as near as this, up or down, to the outside across it, m
THINNED = 0.97                  # of a material's thinnest rim: a turned wall is made of straight steps
RIM_OFF = (3e-4, 0.15)          # a made rim may be this much off the sidecar's: m, or a share of it
REST = 0.01                     # a cup stands at most this far over the foot of its saucer, m


def vessel_problem(plan: Plan) -> Problem | None:
    """What part of the plan meets another, or lies below the ground, or None."""
    form = FORMS[plan.variants.form]
    if not form.capacity[0] <= plan.capacity_ml <= form.capacity[1]:
        return Problem("body", "holds too much or too little",
                       f"{plan.capacity_ml:.0f} ml outside {form.capacity}")
    outline = plan.profile.outline
    if min(p.z for p in outline) < -1e-12:
        return Problem("body", "below the ground", f"at z = {min(p.z for p in outline):.5f}")
    top = plan.profile.top
    problem = ratio_problem(plan) or _wall_problem(plan)
    if problem:
        return problem
    if plan.saucer:
        if min(p.z for p in plan.saucer.profile.outline) < -1e-12:
            return Problem("saucer", "below the ground",
                           f"at z = {min(p.z for p in plan.saucer.profile.outline):.5f}")
        gap = min(plan.rest_height + p.z - surface_height(plan.saucer.profile, p.r) for p in outline)
        if gap > STANDS:
            return Problem("body", "floats over the saucer", f"{gap * 1000:.2f} mm")
        for p in outline[1:top]:
            if plan.rest_height + p.z < surface_height(plan.saucer.profile, p.r) - 1e-6:
                return Problem("body", "goes into the saucer", f"at r = {p.r:.4f}")
    h = plan.handle
    if h:
        if plan.saucer and clearance(h, plan.saucer) < SAUCER_CLEARANCE - 1e-9:
            return Problem("handle", "too near the saucer", f"{clearance(h, plan.saucer) * 1000:.2f} mm")
        return handle_problem(h, [(p.r, p.z) for p in outline[1:top + 1]], plan.rest_height, form.opening)
    return None


def handle_problem(h: Handle, outer: list[tuple[float, float]], rest: float, room: float) -> Problem | None:
    """What is wrong with a handle on the made wall `outer` of a vessel that rests at `rest`, `room` its
    least for the fingers, or None."""
    a = h.section[0] / 2
    lowest = rest + min(z for _, z in h.path) - a * 1.3
    if lowest < 0:
        return Problem("handle", "below the ground", f"at z = {lowest:.5f}")
    for x, z in (h.path[0], h.path[-1]):
        if not outer[0][1] <= z <= outer[-1][1] or abs(x - h.wall.at(z)) > ROOT:
            return Problem("handle", "floats off the body", f"its end at x = {x:.4f}, z = {z:.4f}")
    for x, z in h.path:
        if min(abs(z - h.top_z), abs(z - h.bottom_z)) < 3 * a:
            continue        # where it joins the wall
        if outer[0][1] <= z <= outer[-1][1] and x - a < radius_at(outer, z) - 1e-4:
            return Problem("handle", "goes into the body", f"at z = {z:.4f}")
    if opening(h) < room:
        return Problem("handle", "too small for the fingers", f"{opening(h) * 1e6:.0f} mm2")
    if tightest_bend(h.path) < BEND * a:
        return Problem("handle", "pinched in a bend",
                       f"it turns with a radius of {tightest_bend(h.path) * 1000:.1f} mm, half {a * 1000:.1f} mm thick")
    rings = h.rings()
    if h.deepest(rings) > BEHIND:
        return Problem("handle", "dips behind the wall it leaves", f"by {h.deepest(rings) * 1000:.2f} mm")
    if h.least_facing(rings) < FOLDED:
        return Problem("handle", "folds where it joins the body", f"its surface faces {h.least_facing(rings):.2f} out")
    return None


def _wall_problem(plan: Plan) -> Problem | None:
    """A wall that a groove or a cut has left thinner than the rim its material holds, or a rim
    that is not as thick as the sidecar says; both measured on the resolved outline, square to it."""
    top, outline = plan.profile.top, [(p.r, p.z) for p in plan.profile.outline]
    outer, inner = outline[1:top + 1], outline[top:-1]
    rim, holds = plan.dims.rim_thickness, MATERIALS[plan.variants.material].min_rim
    whole = plan.dims.height - 1.25 * rim       # the rim's round is over it
    for r, z in outer:
        if not plan.dims.floor_z + 0.002 < z <= whole + 1e-9:
            continue
        r *= 1.0 - (plan.cut.depth * plan.cut.reach(z) if plan.cut else 0.0)
        left = min(from_segment((r, z), p, q) for p, q in zip(inner, inner[1:])
                   if min(p[1], q[1]) - NEAR < z < max(p[1], q[1]) + NEAR)
        if left < THINNED * holds:
            return Problem("body", "cut too thin", f"{left * 1000:.2f} mm at z = {z:.4f}")
    lip = rim_measured(plan)
    off = max(RIM_OFF[0], RIM_OFF[1] * rim)
    if not -off < lip - rim < off + 0.2 * max(0.0, plan.dims.wall - rim):   # it thickens downward
        return Problem("body", "its rim is not as thick as it says", f"{lip * 1000:.2f} mm, not {rim * 1000:.2f}")
    return None


def rim_measured(plan: Plan) -> float:
    """How thick the made rim is where its round ends, square to the wall; a rolled one's bead across."""
    top, outline = plan.profile.top, [(p.r, p.z) for p in plan.profile.outline]
    outer, inner, rim = outline[1:top + 1], outline[top:-1][::-1], plan.dims.rim_thickness
    if plan.variants.rim == "rolled":
        low, lean = plan.dims.height - rim / 2, 0.0
    else:
        low = plan.dims.height - rim
        lean = (radius_at(outer, low) - radius_at(outer, low - 0.002)) / 0.002
    return (radius_at(outer, low) - radius_at(inner, low)) * math.cos(math.atan(lean))


def size_ranges(plan: Plan) -> tuple[Range, Range, Range]:
    """The least and the most a vessel of this form measures, its handle and saucer included."""
    form = FORMS[plan.variants.form]
    across, reach = (BELLY[0] * form.rim_diameter[0], BELLY[1] * form.rim_diameter[1]), 0.0
    if plan.handle:
        reach = HANDLE_REACH
    if plan.saucer:
        across = form.saucer_diameter[0] / FITTED, form.saucer_diameter[1] * FITTED
    return ((across[0], across[1] + reach), across,
            (form.height[0] / FITTED, form.height[1] * FITTED + (REST if plan.saucer else 0.0)))
