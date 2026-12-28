"""Lamps family: table, floor, pendant, wall and desk lamps. See README.md here.

This module is the family's CLI contract for tools/generate.py. It imports bpy only
inside `generate`, so `import families.lamps.plan` works outside Blender.
"""
import argparse
import functools

DESCRIPTION = "Table, floor, pendant, wall and desk lamps in six styles, and where their lights are"
PREVIEW_SEE_THROUGH = ("Lamp_shade_clear",)


def add_arguments(parser: argparse.ArgumentParser) -> None:
    """Add the lamps options to the family's subparser."""
    from core.furniture.styles import STYLES

    from .kinds import BASES, DROP, KINDS, SHADES
    parser.add_argument("--kind", default="table", choices=sorted(KINDS))
    parser.add_argument("--style", default=None, choices=sorted(STYLES), help="default: the seed's")
    parser.add_argument("--base", default=None, choices=sorted(BASES), help="what it stands, hangs or is fixed by (default: the seed's, among the design's)")
    parser.add_argument("--shade", default=None, choices=sorted(SHADES), help="default: the seed's, among the design's")
    parser.add_argument("--lights", type=int, default=None, help="how many (default: the seed's, among those its base has)")
    parser.add_argument("--drop", type=float, default=None,
                        help=f"how long a pendant's cord, rod or chain is, {DROP[0]} to {DROP[1]} m (default: the seed's)")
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
    from .spec import LampSpec
    return LampSpec(kind=args.kind, seed=args.seed, color_seed=args.color_seed, style=args.style, base=args.base, shade=args.shade,
                    lights=args.lights, drop=args.drop)


@functools.lru_cache(maxsize=1)
def _plan(spec):
    """The plan of a spec, made once for `generate` and `validate`."""
    from .plan import plan_lamp
    return plan_lamp(spec)


def generate(args: argparse.Namespace) -> tuple[list, dict]:
    """Build one lamp from the parsed args. Returns (objects, sidecar dict).
    `args.level` is seen by the geometry alone."""
    from .build import build_lamp
    from .plan import plan_to_dict

    plan = _plan(spec_from_args(args))
    return build_lamp(plan.spec, plan=plan, level=args.level), plan_to_dict(plan)


def validate(args: argparse.Namespace):
    """What the plan of these args says of its asset (core/rules.py)."""
    from core.rules import Validation

    from .rules import lamp_problem, size_ranges
    plan = _plan(spec_from_args(args))
    return Validation(plan.spec.kind, lamp_problem(plan), size_ranges(plan), side=plan.side)
