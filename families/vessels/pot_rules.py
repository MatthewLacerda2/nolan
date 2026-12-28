"""The rules a pot's plan keeps: `pot_problem` gives the first one it breaks. Pure Python; the ones on
the finished mesh are in core/built.py.
"""
import math

from core.rules import Problem, Range, depth_inside

from .pot import NECK, PotPlan
from .pot_structure import form_of
from .profile import from_segment
from .rules import handle_problem
from .trim import foot_radius

DEEP = 0.03             # the inside is made at least this far under the soil, m
WALL = 0.45             # of its thickness is left of a wall where something is cut into it
BASE = 0.030            # a vase is solid for at most this much over its foot, m
TIPS = 8.0              # an empty pot that stands on its own foot leans at least this far before it falls, degrees
SAUCER_CLEAR = 0.002    # a pot is at least this far from its saucer's wall, m
PLINTH_PAST = 0.002     # a plinth stands out at least this far past the foot on it, m
TOLD = 0.0006           # the opening is told this near to what is made, m: a round is made of chords
STEADY = 0.52           # a pot's legs stand at least this far out / its rim


def ratios(plan: PotPlan) -> dict[str, float]:
    """What a pot measures, as it is made, of what its form's `spans` hold."""
    d, section = plan.dims, plan.section.profile
    widest, mouth = 2 * max(p.r for p in section.outline), 2 * section.inside.narrowest(plan.section.soil_z)
    found = {"height / rim": d.pot_height / d.rim_width, "foot / rim": d.base_width / d.rim_width,
             "height / widest": d.pot_height / widest, "mouth / widest": mouth / widest,
             "foot / widest": d.base_width / widest, "widest / rim": d.max_width / d.rim_width,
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
    if not form.soil:
        if outline[-1][1] > s.base_z + BASE:
            return Problem("body", "not hollow down to its base", f"it is solid for {(outline[-1][1] - s.base_z) * 1000:.0f} mm")
    elif plan.opening.height - plan.opening.floor < DEEP or outline[-1][1] > s.soil_z - DEEP:
        return Problem("body", "closed too near the soil", f"{(s.soil_z - outline[-1][1]) * 1000:.0f} mm under it")
    outer, inner = outline[1:top + 1], outline[top + 1:-1]
    for r, z in outer:
        if not s.floor_z < z < s.height - s.wall_thickness:
            continue
        r -= plan.waves.depth * plan.waves.reach(z) if plan.waves else 0.0
        left = min(from_segment((r, z), p, q) for p, q in zip(inner, inner[1:]))
        if left < WALL * s.wall_thickness:
            return Problem("body", "cut too thin", f"{left * 1000:.2f} mm at z = {z:.4f}")
    if plan.handle:
        problem = handle_problem(plan.handle, outer, plan.rest_height, form.grip.room)
        if problem:
            return problem
    return _tip_problem(plan) or _saucer_problem(plan) or _stand_problem(plan) or _plinth_problem(plan) or _opening_problem(plan)


def tips_at(plan: PotPlan, water: float = 0.0) -> float:
    """How far a pot on its own foot leans before it falls, in degrees, towards where it falls first: empty,
    or with its inside filled to the share `water` of its depth. Water weighs 0.4 of what the pot is made of."""
    pts = [(p.r, p.z) for p in plan.section.profile.outline]
    mass, high = _turned_mass(pts)
    aside = 0.0
    if plan.handle:
        path, (a, b) = plan.handle.path, plan.handle.section
        part = math.pi / 4 * a * b * sum(math.dist(p, q) for p, q in zip(path, path[1:]))
        x, z = (sum(c) / len(path) for c in zip(*path))
        mass, high, aside = mass + part, high + part * z, part * x
    if water:
        top = plan.section.profile.top
        level = plan.section.floor_z + water * (pts[top][1] - plan.section.floor_z)
        inside = [(r, z) for r, z in plan.section.profile.inside.within(plan.section.floor_z, level)][::-1]
        full, up = _turned_mass([(0.0, plan.section.floor_z), *inside, (0.0, level)])
        mass, high = mass + 0.4 * full, high + 0.4 * up
    return math.degrees(math.atan2(plan.section.base_radius - aside / mass, high / mass + plan.lift))


def _turned_mass(pts: list[tuple[float, float]]) -> tuple[float, float]:
    """The volume of a closed outline turned about the axis, and its moment over z = 0. Round or square,
    the two stand in the same ratio."""
    volume = moment = 0.0
    for (r0, z0), (r1, z1) in zip(pts, (*pts[1:], pts[0])):
        # pi * r2 dz up the outside less the same up the inside, r and z linear between two points
        volume += (z1 - z0) * (r0 * r0 + r0 * r1 + r1 * r1) / 3
        moment += (z1 - z0) * (z0 * (3 * r0 * r0 + 2 * r0 * r1 + r1 * r1) + z1 * (r0 * r0 + 2 * r0 * r1 + 3 * r1 * r1)) / 12
    return math.pi * volume, math.pi * moment


def _tip_problem(plan: PotPlan) -> Problem | None:
    if plan.stand or plan.joinery or plan.under:
        return None
    if tips_at(plan) < TIPS:
        return Problem("body", "tips over", f"it falls when it leans {tips_at(plan):.1f} degrees")
    return None


def _saucer_problem(plan: PotPlan) -> Problem | None:
    if not plan.saucer:
        return None
    dish, rest = plan.saucer.profile, plan.rest_height
    if abs(rest - dish.outline[-1].z) > 1e-6:
        return Problem("body", "does not stand on the saucer", f"it rests at {rest:.4f}, the floor is at {dish.outline[-1].z:.4f}")
    pot, wall, high = plan.section.profile.outside, dish.inside, plan.saucer.height - rest
    heights = {z for _, z in pot.within(0.0, high)} | {z - rest for _, z in wall.within(rest, rest + high)}
    near = max(sorted(heights), key=lambda z: pot.widest(z) - wall.narrowest(z + rest))
    ring = plan.saucer.footprint.ring(wall.narrowest(near + rest), plan.saucer.radius)
    gap = min(depth_inside(spot, ring) for spot in _ring(plan, pot.widest(near)))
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
    for (x, y, z), _ in stand.legs:
        at = math.hypot(x, y)
        if stand.bar:
            gap = -depth_inside((x, y), _ring(plan, s.profile.outside.widest(0.0, z - stand.height))) - stand.thick
            if gap < 0:
                return Problem("stand", "goes into the pot", f"by {-gap * 1000:.2f} mm")
        elif at + stand.thick > s.base_radius:
            return Problem("stand", "not under the pot", f"a leg's top reaches {at + stand.thick:.4f} m out")
    return None


def _plinth_problem(plan: PotPlan) -> Problem | None:
    if not form_of(plan.spec, plan.variants.form).plinth:
        return None
    past = max(x for block in plan.under for x, _, _ in block.mesh().verts) - foot_radius(plan.section)
    if past < PLINTH_PAST:
        return Problem("body", "stands out over its plinth", f"the plinth is {past * 1000:.2f} mm past its foot")
    return None


def _opening_problem(plan: PotPlan) -> Problem | None:
    """Whether the opening is what the inside measures at the soil's height."""
    told, up, inside = plan.opening, plan.rest_height + plan.lift, plan.section.profile.inside
    ring = _ring(plan, inside.narrowest(told.height - up))
    if told.shape == "round":
        size = (2 * depth_inside((0.0, 0.0), ring),) * 2
    else:
        size = tuple(2 * max(c) for c in zip(*ring))
    floor = up + plan.section.profile.outline[-1].z
    checks = [("width", size[0], told.width), ("depth", size[1], told.depth), ("floor", floor, told.floor)]
    if not form_of(plan.spec, plan.variants.form).soil:
        if told.neck:
            checks.append(("neck", 2 * plan.footprint.fits(inside.narrowest(told.neck_height - up))[0], told.neck))
    for name, made, says in checks:
        if abs(made - says) > TOLD:
            return Problem("opening", "not what is made", f"its {name} is {made:.4f} m, not {says:.4f}")
    return None if form_of(plan.spec, plan.variants.form).soil else _neck_problem(plan)


def _neck_problem(plan: PotPlan) -> Problem | None:
    """Whether a neck widens again under it, and nothing else that does is narrower. Read at even heights, so
    half a neck's least is left to what lies between two."""
    told, s = plan.opening, plan.section
    widths = [2 * plan.footprint.fits(s.profile.inside.narrowest(s.floor_z + (s.soil_z - s.floor_z) * k / 400))[0] for k in range(401)]
    below, least = 0.0, told.width
    for width in widths:
        if below - width > 1.5 * NECK:
            least = min(least, width)
        below = max(below, width)
    if least < (told.neck or told.width) - 1.5 * NECK:
        return Problem("opening", "not what is made", f"its neck is {least:.4f} m, not {told.neck or told.width:.4f}")
    if told.neck:
        at = (told.neck_height - plan.rest_height - plan.lift - s.floor_z) / (s.soil_z - s.floor_z)
        if max((w for k, w in enumerate(widths) if k <= 400 * at), default=0.0) < told.neck + 0.5 * NECK:
            return Problem("opening", "not what is made", f"its neck of {told.neck:.4f} m does not widen under it")
    return None


def _ring(plan: PotPlan, r: float) -> list[tuple[float, float]]:
    """The pot's own ring at `r`, as it is made."""
    return plan.footprint.ring(r, max(p.r for p in plan.section.profile.outline))


def pot_size_ranges(plan: PotPlan) -> tuple[Range, Range, Range]:
    """The least and the most a pot of this form measures, with all it stands on."""
    form = form_of(plan.spec, plan.variants.form)
    if form.height:
        (lo, hi), out = form.height, 1.35       # a rim past the widest
        wide = lo / form.aspect[1] * 0.8, hi / form.aspect[0] * out
        return (wide[0], wide[1] * (1 + form.grip.span[1] if form.grip else 1.0)), wide, (0.95 * lo, 1.05 * hi)
    lo, hi = form.opening
    deep = max(lo / form.slender[1], form.least_depth), min(hi / form.slender[0], hi)
    belly = form.spans.get("widest / rim", (1.0, 1.0))[1]
    out = 1.75 * belly          # a rim, a saucer or the posts of a stand past the opening
    return (lo, hi * out), (deep[0], deep[1] * out), (form.aspect[0] * deep[0], 1.35 * deep[1] * (form.aspect[1] + 0.8))
