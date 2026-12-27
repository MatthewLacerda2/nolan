"""The recipes of the family: what makes, checks and describes the vessels of a kind, which names its
own (`Kind.recipe`). A plan of any of them has `spec`, `variants` (with a `form`), `colors` and
`parts()`, which is all that build.py reads. Pure Python, no bpy.
"""
from collections.abc import Callable
from dataclasses import dataclass

from .kinds import KINDS
from .plan import plan_to_dict, plan_vessel
from .pot import plan_pot, pot_to_dict
from .pot_rules import pot_problem, pot_size_ranges
from .rules import size_ranges, vessel_problem
from .spec import VesselSpec


@dataclass(frozen=True)
class Recipe:
    plan: Callable          # spec -> plan
    sidecar: Callable       # plan -> dict
    problem: Callable       # plan -> Problem | None
    size_ranges: Callable   # plan -> the least and the most it measures along X, Y and Z


RECIPES: dict[str, Recipe] = {
    "cup": Recipe(plan_vessel, plan_to_dict, vessel_problem, size_ranges),
    "pot": Recipe(plan_pot, pot_to_dict, pot_problem, pot_size_ranges),
}


def recipe_of(spec: VesselSpec) -> Recipe:
    return RECIPES[KINDS[spec.kind].recipe]
