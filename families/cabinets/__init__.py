"""Cabinets family: what stands against a wall and holds things, with doors, drawers and shelves. See README.md here.

This module is the family's CLI contract for tools/generate.py. It imports bpy only
inside `generate`, so `import families.cabinets.plan` works outside Blender.
"""
import argparse
import functools

DESCRIPTION = "Bookcases, chests of drawers, sideboards, wardrobes and bedside tables in six styles"
OPTIONS = ("style", "form", "base", "top", "front", "fit", "handle", "body")


def add_arguments(parser: argparse.ArgumentParser) -> None:
    """Add the cabinets options to the family's subparser."""
    from core.furniture.styles import STYLES

    from .kinds import BASES, BODIES, FITS, FRONTS, HANDLES, KINDS, TOPS
    parser.add_argument("--kind", default="dresser", choices=sorted(KINDS))
    parser.add_argument("--form", default=None, choices=sorted({f for k in KINDS.values() for f in k.forms}),
                        help="one of the kind's forms (default: the seed's)")
    for name, values, what in (("style", sorted(STYLES), "the style it matches"), ("base", BASES, "what it stands on"), ("top", TOPS, "what its top is like"),
                               ("front", FRONTS, "how its doors and drawers are made"), ("fit", FITS, "how they sit in the case"),
                               ("handle", HANDLES, "what they are opened by"), ("body", BODIES, "what the case is of")):
        parser.add_argument(f"--{name}", default=None, choices=values, help=f"{what} (default: the seed's)")
    parser.add_argument("--color-seed", type=int, default=None, help="picks the colours only (default: same as --seed)")


def triangle_targets(args: argparse.Namespace) -> tuple[int, int]:
    """The chosen kind's triangle suggestion and ceiling (see kinds.py)."""
    from .kinds import KINDS
    kind = KINDS[args.kind]
    return kind.triangle_suggestion, kind.triangle_ceiling


def spec_from_args(args: argparse.Namespace):
    from .spec import CabinetSpec
    return CabinetSpec(kind=args.kind, seed=args.seed, color_seed=args.color_seed, **{name: getattr(args, name) for name in OPTIONS})


@functools.lru_cache(maxsize=1)
def _plan(spec):
    """The plan of a spec, made once for `generate` and `validate`."""
    from .plan import plan_cabinet
    return plan_cabinet(spec)


def generate(args: argparse.Namespace) -> tuple[list, dict]:
    """Build one cabinet from the parsed args. Returns (objects, sidecar dict)."""
    from .build import build_cabinet
    from .plan import plan_to_dict

    plan = _plan(spec_from_args(args))
    return build_cabinet(plan.spec, plan=plan), plan_to_dict(plan)


def validate(args: argparse.Namespace):
    """What the plan of these args says of its asset (core/rules.py)."""
    from core.rules import Validation

    from .rules import cabinet_problem, size_ranges
    plan = _plan(spec_from_args(args))
    return Validation(plan.spec.kind, cabinet_problem(plan), size_ranges(plan))
