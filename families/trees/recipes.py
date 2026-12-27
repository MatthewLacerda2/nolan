"""The recipes of the family: what specifies, plans, checks and describes the trees of a kind (`kinds.RECIPES` says which has
which). A plan of any of them has `spec`, `leaves`, `wood()` and `foliage()`, which is all that build.py reads. Pure Python.
"""
from collections.abc import Callable
from dataclasses import dataclass

from .kinds import RECIPES as OF_KIND
from .palms.plan import plan_palm
from .palms.plan import plan_to_dict as palm_to_dict
from .palms.rules import palm_problem
from .palms.rules import size_ranges as palm_size_ranges
from .palms.spec import PalmSpec
from .plan import plan_to_dict, plan_tree
from .rules import size_ranges, tree_problem
from .spec import TreeSpec

EVERGREEN = {"site": "street", "season": "summer"}      # what every caller may pass for a palm: it changes nothing


@dataclass(frozen=True)
class Recipe:
    spec: Callable          # (kind, seed, **options) -> spec
    plan: Callable          # spec -> plan
    sidecar: Callable       # plan -> dict
    problem: Callable       # plan -> Problem | None
    size_ranges: Callable   # plan -> the least and the most it measures along X, Y and Z


def _palm(kind: str, seed: int, **options) -> PalmSpec:
    """A palm is evergreen, unbranched and the same in a street and a park, and its trunk's height leads."""
    for name in ("form", "dbh", *EVERGREEN):
        given = options.pop(name, None)
        if given not in (None, EVERGREEN.get(name)):
            raise ValueError(f"a palm has no {name} {given!r}: that is for the branching trees; its own options are the "
                             f"trunk's height, dead fronds and fruit")
    return PalmSpec(kind, seed, **options)


def _branching(kind: str, seed: int, **options) -> TreeSpec:
    for name in ("height", "dead", "fruit"):
        if options.pop(name, None) is not None:
            raise ValueError(f"{name} is a palm's option, not a {kind}'s")
    return TreeSpec(kind, seed, **options)


RECIPES: dict[str, Recipe] = {
    "branching": Recipe(_branching, plan_tree, plan_to_dict, tree_problem, size_ranges),
    "palm": Recipe(_palm, plan_palm, palm_to_dict, palm_problem, palm_size_ranges),
}


def recipe_of(kind: str) -> Recipe:
    return RECIPES[OF_KIND[kind]]


def spec_of(kind: str, seed: int = 0, **options) -> TreeSpec | PalmSpec:
    """The spec of any kind; an option that its recipe does not have raises ValueError unless it is None."""
    return recipe_of(kind).spec(kind, seed, **options)
