"""Cars family: procedural traffic cars. See README.md in this folder.

This module is the family's CLI contract for tools/generate.py. It imports bpy only
inside `generate`, so `import families.cars.plan` works outside Blender.
"""
import argparse
import functools

DESCRIPTION = "Traffic cars of about 1985-2015: sedan, hatchback, coupe, SUV, pickup, van"
LEVEL_EASES = (0.5, 0.25)       # of its slack, what an object that fails at a coarser level is made again with


def add_arguments(parser: argparse.ArgumentParser) -> None:
    """Add the cars options to the family's subparser."""
    from .kinds import DEFAULT, KINDS
    from .spec import WHEEL_STYLES
    parser.add_argument("--kind", default=DEFAULT, choices=sorted(KINDS))
    parser.add_argument("--color-seed", type=int, default=None,
                        help="picks the paint only (default: same as --seed)")
    parser.add_argument("--design", default=None,
                        help="one of the kind's designs, where it has several (default: the seed's): "
                             + "; ".join(f"{name}: {', '.join(kind.designs)}" for name, kind in KINDS.items()
                                         if kind.designs))
    parser.add_argument("--roof", default=None,
                        help="roofline variant of the kind (default: the seed's), e.g. "
                             "notchback, fastback, crew_cab, van_panel")
    parser.add_argument("--wheels", default=None, choices=WHEEL_STYLES,
                        help="wheel style (default: the seed's)")
    parser.add_argument("--paint", default=None, help="body colour as #rrggbb")


def triangle_targets(args: argparse.Namespace) -> tuple[int, int]:
    """The chosen kind's triangle suggestion and ceiling (see kind.py)."""
    from .kinds import KINDS
    kind = KINDS[args.kind]
    return kind.triangle_suggestion, kind.triangle_ceiling


def level_triangles(args: argparse.Namespace) -> tuple[int, ...]:
    """The chosen kind's triangle suggestion at each level of detail."""
    from .kinds import KINDS
    kind = KINDS[args.kind]
    return kind.triangle_suggestion, *kind.coarser_suggestions


def spec_from_args(args: argparse.Namespace):
    from .spec import CarSpec
    return CarSpec(kind=args.kind, seed=args.seed, color_seed=args.color_seed,
                   roof=args.roof, wheels=args.wheels, paint=args.paint, design=args.design)


@functools.lru_cache(maxsize=1)
def _plan(spec):
    """The plan of a spec, made once for `generate` and `validate`."""
    from .plan import plan_car
    return plan_car(spec)


def generate(args: argparse.Namespace) -> tuple[list, dict]:
    """Build one car from the parsed args, at `args.level` where the tool asks for one. Returns (objects, sidecar dict)."""
    from .build import build_car
    from .plan import plan_to_dict

    plan = _plan(spec_from_args(args))
    return build_car(plan.spec, plan=plan, level=args.level, eased=args.eased), plan_to_dict(plan)


def validate(args: argparse.Namespace):
    """What the plan of these args says of its asset (core/rules.py)."""
    from core.rules import Validation

    from .rules import OPEN, car_problem, size_ranges
    plan = _plan(spec_from_args(args))
    return Validation(plan.spec.kind, car_problem(plan), size_ranges(plan), OPEN)
