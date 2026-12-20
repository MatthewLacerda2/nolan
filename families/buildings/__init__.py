"""Buildings family: procedural NYC-style buildings. See README.md in this folder.

This module is the family's CLI contract for tools/generate.py. It imports bpy only
inside `generate`, so `import families.buildings.plan` works outside Blender.
"""
import argparse

DESCRIPTION = "NYC-style buildings: brownstone, tenement, storefront, deco tower, glass tower"

# materials drawn partly transparent in previews, so the fire escape reads as a frame
PREVIEW_SEE_THROUGH: tuple[str, ...] = ("CityGen_metal",)


def add_arguments(parser: argparse.ArgumentParser) -> None:
    """Add the buildings options to the family's subparser."""
    parser.add_argument("--archetype", default="brownstone",
                        help="brownstone | tenement | storefront | deco_setback | glass_tower")
    parser.add_argument("--width", type=float, default=6.5, help="frontage, metres")
    parser.add_argument("--depth", type=float, default=14.0, help="side to side, metres")
    parser.add_argument("--floors", type=int, default=4, help="storeys above the street")
    parser.add_argument("--seed", type=int, default=0,
                        help="picks massing, components, dimensions and (by default) colours")
    parser.add_argument("--color-seed", type=int, default=None,
                        help="picks the palette only (default: same as --seed)")
    for face in ("front", "back", "left", "right"):
        parser.add_argument(f"--{face}", choices=["full", "plain", "blank"], default=None,
                            help="face level (default: the archetype's)")


def triangle_targets(args: argparse.Namespace) -> tuple[int, int]:
    """The chosen archetype's triangle suggestion and ceiling (see styles.py)."""
    from .styles import STYLES
    style = STYLES[args.archetype]
    return style.triangle_suggestion, style.triangle_ceiling


def generate(args: argparse.Namespace) -> tuple[list, dict]:
    """Build one building from the parsed args. Returns (objects, sidecar dict)."""
    from .build import build_building
    from .plan import plan_building, plan_to_dict
    from .spec import BuildingSpec

    spec = BuildingSpec(archetype=args.archetype, width=args.width, depth=args.depth,
                        floors=args.floors, seed=args.seed, color_seed=args.color_seed,
                        front=args.front, back=args.back, left=args.left, right=args.right)
    plan = plan_building(spec)
    return build_building(spec, plan=plan), plan_to_dict(plan)
