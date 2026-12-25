"""The proportions of real cups, and those of a planned one: `ratio_problem` gives the first that
lies outside what was measured. Pure Python; the products are in REFERENCES.md.
"""
from core.rules import Problem, Range

# form: {what is measured: (least, greatest)}. A beaker's is judged by eye: two were found.
# A coupe is widest at its rim, whose rounded edge takes a little off.
SPANS: dict[str, dict[str, Range]] = {
    "mug": {"height / rim": (0.93, 1.50), "foot / rim": (0.58, 0.95), "handle past the rim / rim": (0.22, 0.43)},
    "teacup": {"height / rim": (0.58, 0.92), "foot / rim": (0.50, 0.67),
               "handle past the rim / rim": (0.26, 0.36), "handle past the rim": (0.022, 0.032),
               "saucer / rim": (1.44, 2.06)},
    "espresso": {"height / rim": (0.65, 1.38), "foot / rim": (0.55, 0.75),
                 "handle past the rim / rim": (0.20, 0.50), "saucer / rim": (1.80, 2.38)},
    "tumbler": {"height / rim": (0.96, 2.13), "foot / rim": (0.64, 1.00)},
    "goblet": {"height / rim": (2.13, 4.38), "foot / rim": (0.92, 1.41), "widest / rim": (0.98, 1.46)},
    "beaker": {"height / rim": (1.00, 1.65), "foot / rim": (0.62, 0.97)},
}


def ratios(plan) -> dict[str, float]:
    """What a planned cup measures of what SPANS holds its form to; one handle's reach is in m."""
    d, rim = plan.dims, plan.dims.rim_diameter
    found = {"height / rim": d.height / rim, "foot / rim": 2 * d.resting_radius / rim,
             "widest / rim": d.max_diameter / rim}
    if plan.handle:
        past = plan.handle.reach - rim / 2
        found |= {"handle past the rim": past, "handle past the rim / rim": past / rim}
    if plan.saucer:
        found["saucer / rim"] = plan.saucer.diameter / rim
    return {name: found[name] for name in SPANS[plan.variants.form] if name in found}


def ratio_problem(plan) -> Problem | None:
    for name, value in ratios(plan).items():
        lo, hi = SPANS[plan.variants.form][name]
        if not lo - 1e-6 <= value <= hi + 1e-6:
            part = next((p for p in ("handle", "saucer") if name.startswith(p)), "body")
            return Problem(part, "out of proportion", f"{name} is {value:.3f}, real ones {lo} to {hi}")
    return None
