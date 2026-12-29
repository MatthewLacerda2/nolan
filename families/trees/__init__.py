"""Trees family: street and park trees, and palms, by species (kinds.py). See README.md here.

This module is the family's CLI contract for tools/generate.py. It imports bpy only
inside `generate`, so `import families.trees.plan` works outside Blender.
"""
import argparse
import functools

DESCRIPTION = ("Street and park trees by species: London plane, honey locust, pin oak, ginkgo, American elm; "
               "coconut, date and fan palms")

OPEN = {"Bark": "each branch is a tube that starts under the bark of the one that carries it, and the "
                "trunk's foot is open on the ground",
        "Leaves": "a leaf is a single sheet, and a frond's rib is open where it leaves the trunk"}


# what the shared check of light (core/light.py) does not look at, by recipe; core/vegetation/cover.py judges a crown as a whole, and
# tests/pure_trees_levels.py holds the light of the wood that is thick enough to show it
_LEAVES = "a coarser level has fewer and larger leaves, none of which lies along one of level 0"
LIGHT = {"palm": {"Leaves": _LEAVES},
         "branching": {"Leaves": _LEAVES, "Bark": "a branch a few points of the picture wide runs straighter than at level 0, and beside it"}}


def add_arguments(parser: argparse.ArgumentParser) -> None:
    """Add the trees options to the family's subparser."""
    from core.vegetation.seasons import SEASONS

    from .kinds import FORMS, RECIPES, SITES
    from .palms.spec import DEAD
    parser.add_argument("--kind", default="london_plane", choices=sorted(RECIPES), help="the species")
    parser.add_argument("--form", default=None, choices=FORMS,
                        help="one stem to the top, a trunk that forks, several stems from one head, or stems that "
                             "arch out like a vase; each species has some of them (default: the seed's)")
    parser.add_argument("--trunk-diameter", type=float, default=None,
                        help="at breast height, in metres; every other size follows it (default: the seed's; not of a palm)")
    parser.add_argument("--site", default="street", choices=SITES,
                        help="pruned to clear a street, or open-grown in a park: lower and wider (a palm: street only, the same in both)")
    parser.add_argument("--season", default="summer", choices=SEASONS,
                        help="green, turned with some of the leaves down, or without leaves (a palm: summer only, it is evergreen)")
    parser.add_argument("--trunk-height", type=float, default=None,
                        help="of a palm, in metres to where its fronds leave (default: the seed's)")
    parser.add_argument("--dead-fronds", default=None, choices=DEAD,
                        help="of a palm, hanging under its crown; a skirt is a fan palm's (default: the seed's)")
    parser.add_argument("--fruit", default=None, choices=("yes", "no"),
                        help="of a palm: coconuts, or strands of dates (default: the seed's)")
    parser.add_argument("--color-seed", type=int, default=None,
                        help="picks the colours only (default: same as --seed)")


def triangle_targets(args: argparse.Namespace) -> tuple[int, int]:
    """The chosen kind's triangle suggestion and ceiling (see kinds.py)."""
    species = spec_from_args(args).species
    return species.triangle_suggestion, species.triangle_ceiling


def level_triangles(args: argparse.Namespace) -> tuple[int, ...]:
    """The chosen kind's triangle suggestion at each level of detail."""
    species = spec_from_args(args).species
    return species.triangle_suggestion, *species.coarser_suggestions


def spec_from_args(args: argparse.Namespace):
    from .recipes import spec_of
    return spec_of(args.kind, args.seed, color_seed=args.color_seed, form=args.form, dbh=args.trunk_diameter,
                   site=args.site, season=args.season, height=args.trunk_height, dead=args.dead_fronds,
                   fruit=None if args.fruit is None else args.fruit == "yes")


@functools.lru_cache(maxsize=1)
def _plan(spec):
    """The plan of a spec, made once for `generate` and `validate`."""
    from .recipes import recipe_of
    return recipe_of(spec.kind).plan(spec)


def generate(args: argparse.Namespace) -> tuple[list, dict]:
    """Build one tree from the parsed args. Returns (objects, sidecar dict). `args.level` is seen by the geometry alone."""
    from .build import build_tree
    from .recipes import recipe_of

    plan = _plan(spec_from_args(args))
    return build_tree(plan.spec, plan=plan, level=args.level), recipe_of(plan.spec.kind).sidecar(plan)


def validate(args: argparse.Namespace):
    """What the plan of these args says of its asset (core/rules.py)."""
    from core.rules import Validation

    from .kinds import RECIPES
    from .recipes import recipe_of
    plan = _plan(spec_from_args(args))
    recipe = recipe_of(plan.spec.kind)
    return Validation(plan.spec.kind, recipe.problem(plan), recipe.size_ranges(plan), OPEN, light=LIGHT[RECIPES[plan.spec.kind]], loose=True)
