"""Beds family: single and double beds with their bedding. See README.md here.

This module is the family's CLI contract for tools/generate.py. It imports bpy only
inside `generate`, so `import families.beds.plan` works outside Blender.
"""
import argparse
import functools

DESCRIPTION = "Single and double beds in six styles, made with their bedding or bare"
OPTIONS = ("style", "size", "frame", "headboard", "footboard", "bedding", "cover")


def add_arguments(parser: argparse.ArgumentParser) -> None:
    """Add the beds options to the family's subparser."""
    from core.furniture.styles import STYLES

    from .kinds import BEDDINGS, COVERS, FOOTBOARDS, FRAMES, HEADBOARDS, KINDS, SIZES
    parser.add_argument("--kind", default="double", choices=sorted(KINDS))
    parser.add_argument("--style", default=None, choices=sorted(STYLES), help="default: the seed's")
    parser.add_argument("--size", default=None, choices=SIZES, help="of the mattress: twin or twin_xl for one, full, queen or king for two (default: the seed's)")
    parser.add_argument("--frame", default=None, choices=FRAMES, help="default: the seed's, among the style's")
    parser.add_argument("--headboard", default=None, choices=HEADBOARDS, help="default: the seed's, among the frame's")
    parser.add_argument("--footboard", default=None, choices=FOOTBOARDS, help="default: the seed's, among the frame's")
    parser.add_argument("--bedding", default="made", choices=BEDDINGS, help="made: with pillows and covers; bare: the mattress alone")
    parser.add_argument("--cover", default=None, choices=COVERS, help="of a made bed: a duvet, one folded back, a tucked blanket, or a coverlet over the pillows (default: the seed's)")
    parser.add_argument("--color-seed", type=int, default=None, help="picks the colours only (default: same as --seed)")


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
    from .spec import BedSpec
    return BedSpec(args.kind, args.seed, args.color_seed, **{name: getattr(args, name) for name in OPTIONS})


@functools.lru_cache(maxsize=1)
def _plan(spec):
    """The plan of a spec, made once for `generate` and `validate`."""
    from .plan import plan_bed
    return plan_bed(spec)


def generate(args: argparse.Namespace) -> tuple[list, dict]:
    """Build one bed from the parsed args. Returns (objects, sidecar dict).
    `args.level` is seen by the geometry alone."""
    from .build import build_bed
    from .plan import plan_to_dict

    plan = _plan(spec_from_args(args))
    return build_bed(plan.spec, plan=plan, level=args.level), plan_to_dict(plan)


def validate(args: argparse.Namespace):
    """What the plan of these args says of its asset (core/rules.py)."""
    from core.rules import Validation

    from .rules import bed_problem, size_ranges
    plan = _plan(spec_from_args(args))
    return Validation(plan.spec.kind, bed_problem(plan), size_ranges(plan))
