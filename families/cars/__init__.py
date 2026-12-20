"""Cars family: procedural traffic cars. See README.md in this folder.

This module is the family's CLI contract for tools/generate.py. It imports bpy only
inside `generate`, so `import families.cars.plan` works outside Blender.
"""
import argparse

DESCRIPTION = "Traffic cars of about 1995-2015: sedan, hatchback, coupe, SUV, pickup, van"


def add_arguments(parser: argparse.ArgumentParser) -> None:
    """Add the cars options to the family's subparser."""
    from .kinds import KINDS
    from .spec import WHEEL_STYLES
    parser.add_argument("--kind", default="sedan", choices=sorted(KINDS))
    parser.add_argument("--seed", type=int, default=0,
                        help="picks proportions, roofline, lights, grille, wheels, options "
                             "and (by default) the paint")
    parser.add_argument("--color-seed", type=int, default=None,
                        help="picks the paint only (default: same as --seed)")
    parser.add_argument("--roof", default=None,
                        help="roofline variant of the kind (default: the seed's), e.g. "
                             "notchback, fastback, crew_cab, van_panel")
    parser.add_argument("--wheels", default=None, choices=WHEEL_STYLES,
                        help="wheel style (default: the seed's)")
    parser.add_argument("--paint", default=None, help="body colour as #rrggbb")


def triangle_targets(args: argparse.Namespace) -> tuple[int, int]:
    """The chosen kind's triangle suggestion and ceiling (see kinds.py)."""
    from .kinds import KINDS
    kind = KINDS[args.kind]
    return kind.triangle_suggestion, kind.triangle_ceiling


def generate(args: argparse.Namespace) -> tuple[list, dict]:
    """Build one car from the parsed args. Returns (objects, sidecar dict)."""
    from .build import build_car
    from .plan import plan_car, plan_to_dict
    from .spec import CarSpec

    spec = CarSpec(kind=args.kind, seed=args.seed, color_seed=args.color_seed,
                   roof=args.roof, wheels=args.wheels, paint=args.paint)
    plan = plan_car(spec)
    return build_car(spec, plan=plan), plan_to_dict(plan)
