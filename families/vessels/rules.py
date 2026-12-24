"""The rules a vessel's plan keeps: `vessel_problem` gives the first one it breaks. Pure Python;
the ones on the finished mesh are in core/built.py.
"""
from core.rules import Problem, Range

from .kinds import FORMS
from .plan import SAUCER_CLEARANCE, Plan, clearance, radius_at, surface_height

# Over a form's own ranges, which its rim and height are drawn from:
BELLY = (0.97, 1.25)            # the body's widest over its rim, one fitted to its capacity included
FITTED = 1.03                   # a height or a saucer fitted to the rest
HANDLE_REACH = 0.055            # of a handle past the body, m
STANDS = 5e-4                   # a cup stands at most this far off its saucer, m
ROOT = 2e-4                     # a handle's ends start at least this far inside the wall's outer face, m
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
    top = max(range(len(outline)), key=lambda i: (outline[i].z, -i))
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
        a = h.section[0] / 2
        lowest = plan.rest_height + min(z for _, z in h.path) - a * 1.3
        if lowest < 0:
            return Problem("handle", "below the ground", f"at z = {lowest:.5f}")
        outer = [(p.r, p.z) for p in outline[1:top + 1]]
        for x, z in (h.path[0], h.path[-1]):
            if not outer[0][1] <= z <= outer[-1][1] or x > radius_at(outer, z) - ROOT:
                return Problem("handle", "floats off the body", f"its end at x = {x:.4f}, z = {z:.4f}")
        for x, z in h.path:
            if min(abs(z - h.top_z), abs(z - h.bottom_z)) < 3 * a:
                continue        # where it joins the wall
            if outer[0][1] <= z <= outer[-1][1] and x - a < radius_at(outer, z) - 1e-4:
                return Problem("handle", "goes into the body", f"at z = {z:.4f}")
    return None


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
