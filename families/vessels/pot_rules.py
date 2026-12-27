"""The rules a pot's plan keeps: `pot_problem` gives the first one it breaks. Pure Python; the ones on
the finished mesh are in core/built.py.
"""
from core.rules import Problem, Range

from .pot import PotPlan
from .pot_structure import form_of
from .profile import from_segment
from .section import radius_at
from .trim import _corners

DEEP = 0.03             # the inside is made at least this far under the soil, m
WALL = 0.45             # of its thickness is left of a wall where something is cut into it
SAUCER_CLEAR = 0.002    # a pot is at least this far from its saucer's wall, m
STEADY = 0.52           # a pot's legs stand at least this far out / its rim


def ratios(plan: PotPlan) -> dict[str, float]:
    """What a planned pot measures of what its form's `spans` hold."""
    d = plan.dims
    found = {"height / rim": d.pot_height / d.rim_width, "foot / rim": d.base_width / d.rim_width,
             "widest / rim": d.max_width / d.rim_width,
             "length / rim": 1 + 2 * plan.section.longer / d.rim_width}
    if plan.saucer:
        found["saucer / rim"] = 2 * plan.saucer.radius / d.rim_width
    return {name: found[name] for name in form_of(plan.spec, plan.variants.form).spans if name in found}


def pot_problem(plan: PotPlan) -> Problem | None:
    """What part of the plan meets another, or is not as a pot is, or None."""
    s, v = plan.section, plan.variants
    form = form_of(plan.spec, v.form)
    for name, value in ratios(plan).items():
        lo, hi = form.spans[name]
        if not lo <= value <= hi:
            return Problem("body", "out of proportion", f"{name} is {value:.3f}, real ones {lo} to {hi}")
    outline, top = [(p.r, p.z) for p in s.profile.outline], s.profile.top
    if min(z for _, z in outline) < -1e-12:
        return Problem("body", "below the ground", f"at z = {min(z for _, z in outline):.5f}")
    if plan.opening.height - plan.opening.floor < DEEP or outline[-1][1] > s.soil_z - DEEP:
        return Problem("body", "closed too near the soil", f"{(s.soil_z - outline[-1][1]) * 1000:.0f} mm under it")
    outer, inner = outline[1:top + 1], outline[top + 1:-1]
    for r, z in outer:
        if not s.floor_z < z < s.height - s.wall_thickness:
            continue
        r -= plan.waves.depth * plan.waves.reach(z) if plan.waves else 0.0
        left = min(from_segment((r, z), p, q) for p, q in zip(inner, inner[1:]))
        if left < WALL * s.wall_thickness:
            return Problem("body", "cut too thin", f"{left * 1000:.2f} mm at z = {z:.4f}")
    return _saucer_problem(plan, outer) or _stand_problem(plan)


def _saucer_problem(plan: PotPlan, outer: list[tuple[float, float]]) -> Problem | None:
    if not plan.saucer:
        return None
    dish, rest = plan.saucer.profile, plan.rest_height
    wall = [(p.r, p.z) for p in dish.outline[dish.top:-1]][::-1]
    if abs(rest - dish.outline[-1].z) > 1e-6:
        return Problem("body", "does not stand on the saucer", f"it rests at {rest:.4f}, the floor is at {dish.outline[-1].z:.4f}")
    corners = _corners(plan.variants.footprint)
    gap = min(radius_at(wall, z + rest) - r * corners for r, z in outer if z + rest <= plan.saucer.height)
    if gap < SAUCER_CLEAR:
        return Problem("body", "goes into the saucer", f"{gap * 1000:.2f} mm from its wall")
    return None


def _stand_problem(plan: PotPlan) -> Problem | None:
    stand, s = plan.stand, plan.section
    if not stand:
        return None
    if abs(plan.rest_height - stand.height) > 1e-6:
        return Problem("body", "does not stand on its stand", f"it rests at {plan.rest_height:.4f}, not {stand.height:.4f}")
    if stand.reach < STEADY * s.rim_radius:
        return Problem("stand", "too narrow to stand", f"{stand.reach:.3f} m out under a rim of {s.rim_radius:.3f}")
    outer = [(p.r, p.z) for p in s.profile.outline[1:s.profile.top + 1]]
    for (x, y, z), _ in stand.legs:
        at = (x * x + y * y) ** 0.5
        if stand.bar:
            gap = at - stand.thick - max(r for r, h in outer if h <= z - stand.height)
            if gap < 0:
                return Problem("stand", "goes into the pot", f"by {-gap * 1000:.2f} mm")
        elif at + stand.thick > s.base_radius:
            return Problem("stand", "not under the pot", f"a leg's top reaches {at + stand.thick:.4f} m out")
    return None


def pot_size_ranges(plan: PotPlan) -> tuple[Range, Range, Range]:
    """The least and the most a pot of this form measures, with all it stands on."""
    form = form_of(plan.spec, plan.variants.form)
    lo, hi = form.opening
    deep = max(lo / form.slender[1], form.least_depth), min(hi / form.slender[0], hi)
    belly = form.spans.get("widest / rim", (1.0, 1.0))[1]
    out = 1.75 * belly          # a rim, a saucer or the posts of a stand past the opening
    return (lo, hi * out), (deep[0], deep[1] * out), (form.aspect[0] * deep[0], 1.35 * deep[1] * (form.aspect[1] + 0.8))
