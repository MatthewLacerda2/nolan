"""Buildings family: procedural NYC-style buildings. See README.md in this folder.

This module is the family's CLI contract for tools/generate.py. It imports bpy only
inside `generate`, so `import families.buildings.plan` works outside Blender.
"""
import argparse
import functools

DESCRIPTION = "NYC-style buildings: brownstone, tenement, storefront, deco tower, glass tower"


def add_arguments(parser: argparse.ArgumentParser) -> None:
    """Add the buildings options to the family's subparser."""
    from .styles import STYLES
    parser.add_argument("--archetype", dest="kind", default="brownstone", choices=sorted(STYLES))
    parser.add_argument("--width", type=float, default=None, help="frontage, metres (default: the archetype's typical)")
    parser.add_argument("--depth", type=float, default=None, help="front to rear, metres (default: the archetype's typical)")
    parser.add_argument("--floors", type=int, default=None, help="storeys above the street (default: the archetype's typical)")
    parser.add_argument("--color-seed", type=int, default=None,
                        help="picks the palette only (default: same as --seed)")
    for face in ("front", "back", "left", "right"):
        parser.add_argument(f"--{face}", choices=["full", "plain", "blank"], default=None,
                            help="face level (default: the archetype's)")


def triangle_targets(args: argparse.Namespace) -> tuple[int, int]:
    """The chosen archetype's triangle suggestion and ceiling (see styles.py)."""
    from .styles import STYLES
    style = STYLES[args.kind]
    return style.triangle_suggestion, style.triangle_ceiling


def level_triangles(args: argparse.Namespace) -> tuple[int, ...]:
    """The chosen archetype's triangle suggestion at each level of detail."""
    from .styles import STYLES
    style = STYLES[args.kind]
    return style.triangle_suggestion, *style.coarser_suggestions


def spec_from_args(args: argparse.Namespace):
    from .spec import BuildingSpec
    return BuildingSpec(archetype=args.kind, width=args.width, depth=args.depth,
                        floors=args.floors, seed=args.seed, color_seed=args.color_seed,
                        front=args.front, back=args.back, left=args.left, right=args.right)


@functools.lru_cache(maxsize=1)
def _plan(spec):
    """The plan of a spec, made once for `generate` and `validate`."""
    from .plan import plan_building
    return plan_building(spec)


def generate(args: argparse.Namespace) -> tuple[list, dict]:
    """Build one building from the parsed args. Returns (objects, sidecar dict)."""
    from .build import build_building
    from .plan import plan_to_dict

    plan = _plan(spec_from_args(args))
    return build_building(plan.spec, plan=plan, level=getattr(args, "level", 0)), plan_to_dict(plan)


def validate(args: argparse.Namespace):
    """What the plan of these args says of its asset (core/rules.py)."""
    from core.rules import Validation

    from .rules import building_problem, open_objects, size_ranges
    plan = _plan(spec_from_args(args))
    return Validation(plan.spec.archetype, building_problem(plan), size_ranges(plan), open_objects(plan))
