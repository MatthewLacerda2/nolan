"""Seats family: chairs, stools and benches, indoor and outdoor. See README.md here.

This module is the family's CLI contract for tools/generate.py. It imports bpy only
inside `generate`, so `import families.seats.plan` works outside Blender.
"""
import argparse
import functools

DESCRIPTION = "Chairs, stools and benches in six styles, indoor and outdoor"


def add_arguments(parser: argparse.ArgumentParser) -> None:
    """Add the seats options to the family's subparser."""
    from .kinds import BACKS, KINDS, LEGS, SEATS
    from core.furniture.styles import PLACES, STYLES
    parser.add_argument("--kind", default="chair", choices=sorted(KINDS))
    parser.add_argument("--style", default=None, choices=sorted(STYLES), help="default: the seed's")
    parser.add_argument("--place", default=None, choices=PLACES,
                        help="where it stands, which limits what it is made of (default: the seed's)")
    parser.add_argument("--legs", default=None, choices=LEGS, help="default: the seed's, among the design's")
    parser.add_argument("--back", default=None, choices=BACKS, help="default: the seed's, among the design's")
    parser.add_argument("--seat", default=None, choices=SEATS, help="default: the seed's, among the design's")
    parser.add_argument("--arms", default=None, choices=("yes", "no"), help="default: the seed's, where a design has them")
    parser.add_argument("--height", default=None, choices=sorted({h for kind in KINDS.values() for h in kind.heights}),
                        help="a stool's (default: the seed's)")
    parser.add_argument("--color-seed", type=int, default=None,
                        help="picks the colours only (default: same as --seed)")


def triangle_targets(args: argparse.Namespace) -> tuple[int, int]:
    """The chosen kind's triangle suggestion and ceiling (see kinds.py)."""
    from .kinds import KINDS
    kind = KINDS[args.kind]
    return kind.triangle_suggestion, kind.triangle_ceiling


def spec_from_args(args: argparse.Namespace):
    from .spec import SeatSpec
    return SeatSpec(kind=args.kind, seed=args.seed, color_seed=args.color_seed, style=args.style, place=args.place,
                    legs=args.legs, back=args.back, seat=args.seat, arms=None if args.arms is None else args.arms == "yes",
                    height=args.height)


@functools.lru_cache(maxsize=1)
def _plan(spec):
    """The plan of a spec, made once for `generate` and `validate`."""
    from .plan import plan_seat
    return plan_seat(spec)


def generate(args: argparse.Namespace) -> tuple[list, dict]:
    """Build one seat from the parsed args. Returns (objects, sidecar dict)."""
    from .build import build_seat
    from .plan import plan_to_dict

    plan = _plan(spec_from_args(args))
    return build_seat(plan.spec, plan=plan), plan_to_dict(plan)


def validate(args: argparse.Namespace):
    """What the plan of these args says of its asset (core/rules.py)."""
    from core.rules import Validation

    from .rules import seat_problem, size_ranges
    plan = _plan(spec_from_args(args))
    return Validation(plan.spec.kind, seat_problem(plan), size_ranges(plan))
