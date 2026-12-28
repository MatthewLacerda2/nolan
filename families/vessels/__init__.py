"""Vessels family: cups, spun around an axis, and planters and vases, round or square. See README.md here.

This module is the family's CLI contract for tools/generate.py. It imports bpy only
inside `generate`, so `import families.vessels.plan` works outside Blender.
"""
import argparse
import functools

DESCRIPTION = ("Vessels: cups (mug, teacup, espresso, tumbler, goblet, beaker), planters "
               "(flowerpot, cylinder, bowl, jar, urn, tub, trough) and vases (bottle, cylinder, trumpet, "
               "bellied, jug, bud vase, footed)")

# a cup's rim close by shows its own inside in the glaze, and EEVEE breaks that off in steps
PREVIEW_CYCLES = ("close-up",)

def add_arguments(parser: argparse.ArgumentParser) -> None:
    """Add the vessels options to the family's subparser."""
    from . import pots
    from .kinds import FEATURES, HANDLES, KINDS, SURFACES
    forms = [form for kind in KINDS.values() for form in kind.rows]
    parser.add_argument("--kind", default="cup", choices=sorted(KINDS))
    parser.add_argument("--form", default=None, choices=sorted(set(forms)),
                        help="the form of the kind (default: the seed's)")
    parser.add_argument("--material", default=None, choices=sorted(SURFACES),
                        help="default: the seed's, among those the form comes in")
    parser.add_argument("--handle", default=None, choices=HANDLES,
                        help="handle shape (default: the seed's, among the form's)")
    parser.add_argument("--saucer", default=None, choices=("yes", "no"),
                        help="with or without a saucer (default: the seed's, for forms "
                             "that have one)")
    parser.add_argument("--feature", default=None, choices=tuple(dict.fromkeys((*FEATURES, *pots.FEATURES))),
                        help="what the wall carries (default: the seed's, among the form's)")
    parser.add_argument("--color-seed", type=int, default=None,
                        help="picks the colours only (default: same as --seed)")


def triangle_targets(args: argparse.Namespace) -> tuple[int, int]:
    """The chosen kind's triangle suggestion and ceiling (see kinds.py)."""
    from .kinds import KINDS
    kind = KINDS[args.kind]
    return kind.triangle_suggestion, kind.triangle_ceiling


def level_triangles(args: argparse.Namespace) -> tuple[int, ...]:
    """The chosen kind's triangle suggestion at each level of detail."""
    from .kinds import KINDS
    kind = KINDS[args.kind]
    return kind.triangle_suggestion, *kind.coarser_suggestions


def spec_from_args(args: argparse.Namespace):
    from .spec import VesselSpec
    saucer = None if args.saucer is None else args.saucer == "yes"
    return VesselSpec(kind=args.kind, seed=args.seed, color_seed=args.color_seed,
                      form=args.form, material=args.material, handle=args.handle,
                      saucer=saucer, feature=args.feature)


@functools.lru_cache(maxsize=1)
def _plan(spec):
    """The plan of a spec, made once for `generate` and `validate`."""
    from .recipes import recipe_of
    return recipe_of(spec).plan(spec)


def generate(args: argparse.Namespace) -> tuple[list, dict]:
    """Build one vessel from the parsed args. Returns (objects, sidecar dict).
    `args.level` is seen by the geometry alone."""
    from .build import build_vessel
    from .recipes import recipe_of

    plan = _plan(spec_from_args(args))
    return build_vessel(plan.spec, plan=plan, level=args.level), recipe_of(plan.spec).sidecar(plan)


def validate(args: argparse.Namespace):
    """What the plan of these args says of its asset (core/rules.py). Every mesh is closed."""
    from core.rules import Validation

    from .recipes import recipe_of
    plan = _plan(spec_from_args(args))
    recipe = recipe_of(plan.spec)
    return Validation(plan.spec.kind, recipe.problem(plan), recipe.size_ranges(plan))
