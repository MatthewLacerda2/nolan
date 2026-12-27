"""Trees family: street and park trees by species (kinds.py). See README.md here.

This module is the family's CLI contract for tools/generate.py. It imports bpy only
inside `generate`, so `import families.trees.plan` works outside Blender.
"""
import argparse
import functools

DESCRIPTION = "Street and park trees by species: London plane, honey locust, pin oak, ginkgo, American elm"

OPEN = {"Bark": "each branch is a tube that starts under the bark of the one that carries it, and the "
                "trunk's foot is open on the ground",
        "Leaves": "a leaf is a single sheet"}


def add_arguments(parser: argparse.ArgumentParser) -> None:
    """Add the trees options to the family's subparser."""
    from core.vegetation.seasons import SEASONS

    from .kinds import FORMS, KINDS, SITES
    parser.add_argument("--kind", default="london_plane", choices=sorted(KINDS), help="the species")
    parser.add_argument("--form", default=None, choices=FORMS,
                        help="one stem to the top, a trunk that forks, several stems from one head, or stems that "
                             "arch out like a vase; each species has some of them (default: the seed's)")
    parser.add_argument("--trunk-diameter", type=float, default=None,
                        help="at breast height, in metres; every other size follows it (default: the seed's)")
    parser.add_argument("--site", default="street", choices=SITES,
                        help="pruned to clear a street, or open-grown in a park: lower and wider")
    parser.add_argument("--season", default="summer", choices=SEASONS,
                        help="green, turned with some of the leaves down, or without leaves")
    parser.add_argument("--color-seed", type=int, default=None,
                        help="picks the colours only (default: same as --seed)")


def triangle_targets(args: argparse.Namespace) -> tuple[int, int]:
    """The chosen kind's triangle suggestion and ceiling (see kinds.py)."""
    species = spec_from_args(args).species
    return species.triangle_suggestion, species.triangle_ceiling


def spec_from_args(args: argparse.Namespace):
    from .spec import TreeSpec
    return TreeSpec(kind=args.kind, seed=args.seed, color_seed=args.color_seed, form=args.form,
                    dbh=args.trunk_diameter, site=args.site, season=args.season)


@functools.lru_cache(maxsize=1)
def _plan(spec):
    """The plan of a spec, made once for `generate` and `validate`."""
    from .plan import plan_tree
    return plan_tree(spec)


def generate(args: argparse.Namespace) -> tuple[list, dict]:
    """Build one tree from the parsed args. Returns (objects, sidecar dict)."""
    from .build import build_tree
    from .plan import plan_to_dict

    plan = _plan(spec_from_args(args))
    return build_tree(plan.spec, plan=plan), plan_to_dict(plan)


def validate(args: argparse.Namespace):
    """What the plan of these args says of its asset (core/rules.py)."""
    from core.rules import Validation

    from .rules import size_ranges, tree_problem
    plan = _plan(spec_from_args(args))
    return Validation(plan.spec.kind, tree_problem(plan), size_ranges(plan), OPEN)
