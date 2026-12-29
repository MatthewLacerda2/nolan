"""Tables family: café, dining and bar tables, desks and coffee tables, indoor and outdoor. See README.md here.

This module is the family's CLI contract for tools/generate.py. It imports bpy only
inside `generate`, so `import families.tables.plan` works outside Blender.
"""
import argparse
import functools

DESCRIPTION = "Café, dining, bar and coffee tables and desks in six styles, indoor and outdoor, and where the seats at them stand"


def add_arguments(parser: argparse.ArgumentParser) -> None:
    """Add the tables options to the family's subparser."""
    from core.furniture.styles import PLACES, STYLES

    from .bases import BASES, FITTINGS, MAKES, SHAPES, TOPS
    from .kinds import KINDS
    parser.add_argument("--kind", default="cafe", choices=sorted(KINDS))
    parser.add_argument("--style", default=None, choices=sorted(STYLES), help="default: the seed's")
    parser.add_argument("--place", default=None, choices=PLACES,
                        help="where it stands, which limits what it is made of (default: the seed's)")
    parser.add_argument("--base", default=None, choices=sorted(BASES), help="default: the seed's, among the design's")
    parser.add_argument("--shape", default=None, choices=SHAPES, help="the top's (default: the seed's, among the design's)")
    parser.add_argument("--top", default=None, choices=MAKES, help="how it is made (default: the seed's, among the design's)")
    parser.add_argument("--surface", default=None, choices=TOPS, help="what the top is of (default: the seed's, among the design's)")
    parser.add_argument("--fitting", default=None, choices=sorted(FITTINGS), help="something a desk or a coffee table must have (default: the seed's)")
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
    from .spec import TableSpec
    return TableSpec(kind=args.kind, seed=args.seed, color_seed=args.color_seed, style=args.style, place=args.place,
                     base=args.base, shape=args.shape, top=args.top, surface=args.surface, fitting=args.fitting)


@functools.lru_cache(maxsize=1)
def _plan(spec):
    """The plan of a spec, made once for `generate` and `validate`."""
    from .plan import plan_table
    return plan_table(spec)


def generate(args: argparse.Namespace) -> tuple[list, dict]:
    """Build one table from the parsed args. Returns (objects, sidecar dict).
    `args.level` is seen by the geometry alone."""
    from .build import build_table
    from .plan import plan_to_dict

    plan = _plan(spec_from_args(args))
    return build_table(plan.spec, plan=plan, level=args.level), plan_to_dict(plan)


def validate(args: argparse.Namespace):
    """What the plan of these args says of its asset (core/rules.py)."""
    from core.rules import Validation

    from .rules import size_ranges, table_problem
    plan = _plan(spec_from_args(args))
    return Validation(plan.spec.kind, table_problem(plan), size_ranges(plan))
