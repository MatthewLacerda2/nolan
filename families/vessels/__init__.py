"""Vessels family: things spun around an axis, piloted on cups. See README.md here.

This module is the family's CLI contract for tools/generate.py. It imports bpy only
inside `generate`, so `import families.vessels.plan` works outside Blender.
"""
import argparse
import functools

DESCRIPTION = "Vessels spun from a profile: cups (mug, teacup, espresso, tumbler, goblet, beaker)"

# a cup's rim close by shows its own inside in the glaze, and EEVEE breaks that off in steps
PREVIEW_CYCLES = ("close-up",)

def add_arguments(parser: argparse.ArgumentParser) -> None:
    """Add the vessels options to the family's subparser."""
    from .kinds import FEATURES, FORMS, HANDLES, KINDS, MATERIALS
    parser.add_argument("--kind", default="cup", choices=sorted(KINDS))
    parser.add_argument("--form", default=None, choices=sorted(FORMS),
                        help="the form of the kind (default: the seed's)")
    parser.add_argument("--material", default=None, choices=sorted(MATERIALS),
                        help="default: the seed's, among those the form comes in")
    parser.add_argument("--handle", default=None, choices=HANDLES,
                        help="handle shape (default: the seed's, among the form's)")
    parser.add_argument("--saucer", default=None, choices=("yes", "no"),
                        help="with or without a saucer (default: the seed's, for forms "
                             "that have one)")
    parser.add_argument("--feature", default=None, choices=FEATURES,
                        help="what the wall carries (default: the seed's, among the form's)")
    parser.add_argument("--color-seed", type=int, default=None,
                        help="picks the colours only (default: same as --seed)")


def triangle_targets(args: argparse.Namespace) -> tuple[int, int]:
    """The chosen kind's triangle suggestion and ceiling (see kinds.py)."""
    from .kinds import KINDS
    kind = KINDS[args.kind]
    return kind.triangle_suggestion, kind.triangle_ceiling


def spec_from_args(args: argparse.Namespace):
    from .spec import VesselSpec
    saucer = None if args.saucer is None else args.saucer == "yes"
    return VesselSpec(kind=args.kind, seed=args.seed, color_seed=args.color_seed,
                      form=args.form, material=args.material, handle=args.handle,
                      saucer=saucer, feature=args.feature)


@functools.lru_cache(maxsize=1)
def _plan(spec):
    """The plan of a spec, made once for `generate` and `validate`."""
    from .plan import plan_vessel
    return plan_vessel(spec)


def generate(args: argparse.Namespace) -> tuple[list, dict]:
    """Build one vessel from the parsed args. Returns (objects, sidecar dict)."""
    from .build import build_vessel
    from .plan import plan_to_dict

    plan = _plan(spec_from_args(args))
    return build_vessel(plan.spec, plan=plan), plan_to_dict(plan)


def validate(args: argparse.Namespace):
    """What the plan of these args says of its asset (core/rules.py). Every mesh is closed."""
    from core.rules import Validation

    from .rules import size_ranges, vessel_problem
    plan = _plan(spec_from_args(args))
    return Validation(plan.spec.kind, vessel_problem(plan), size_ranges(plan))
