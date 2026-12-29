"""Seats family: chairs, stools, benches, sofas, armchairs, office chairs and throw pillows, indoor and outdoor. See README.md here.

This module is the family's CLI contract for tools/generate.py. It imports bpy only
inside `generate`, so `import families.seats.plan` works outside Blender.
"""
import argparse
import functools

DESCRIPTION = "Chairs, stools, benches, sofas, armchairs, office chairs and throw pillows in six styles, indoor and outdoor"
OPTIONS = ("style", "place", "legs", "back", "seat", "arms", "height", "base", "persons", "corner", "cover", "shape", "edge", "pose", "lean", "type", "headrest")


def add_arguments(parser: argparse.ArgumentParser) -> None:
    """Add the seats options to the family's subparser."""
    from .kinds import BACKS, KINDS, LEGS, SEATS
    from .makers import MAKERS
    from .office import kinds as desk
    from .upholstered import kinds as soft
    from .upholstered.pillow import COVERS, EDGES, POSES, SHAPES
    from core.furniture.styles import PLACES, STYLES
    parser.add_argument("--kind", default="chair", choices=sorted(MAKERS))
    parser.add_argument("--style", default=None, choices=sorted(STYLES), help="default: the seed's")
    parser.add_argument("--place", default=None, choices=PLACES,
                        help="where it stands, which limits what it is made of (default: the seed's)")
    parser.add_argument("--legs", default=None, choices=LEGS, help="of a chair, stool or bench (default: the seed's, among the design's)")
    parser.add_argument("--back", default=None, choices=tuple(dict.fromkeys((*BACKS, *soft.BACKS, *desk.BACKS))), help="default: the seed's, among the design's")
    parser.add_argument("--seat", default=None, choices=(*SEATS, *soft.SEATS),
                        help="what one sits on, or how many cushions a sofa has for its places (default: the seed's, among the design's)")
    parser.add_argument("--arms", default=None, choices=("yes", "no", *(a for a in (*soft.ARMS, *desk.ARMS) if a != "none")),
                        help="with or without; of a sofa, an armchair or an office chair, also which (default: the seed's, where a design has them)")
    parser.add_argument("--height", default=None, choices=sorted({h for kind in KINDS.values() for h in kind.heights}),
                        help="a stool's (default: the seed's)")
    parser.add_argument("--base", default=None, choices=(*soft.BASES, *desk.BASES), help="what a sofa, an armchair or an office chair stands on (default: the seed's)")
    parser.add_argument("--persons", type=int, default=None, help="how many a sofa seats: 2 to 4, or 4 or 5 round a corner (default: the seed's)")
    parser.add_argument("--corner", default=None, choices=soft.CORNERS, help="the side, seen from the front, on which a sofa turns a corner")
    parser.add_argument("--cover", default=None, choices=sorted(COVERS), help="of a pillow: what the sofa it goes with is covered in, as its sidecar says (default: a cloth)")
    parser.add_argument("--shape", default=None, choices=SHAPES, help="a pillow's (default: the seed's)")
    parser.add_argument("--edge", default=None, choices=EDGES, help="a pillow's (default: the seed's, among the shape's)")
    parser.add_argument("--pose", default=None, choices=POSES, help="a pillow's (default: the seed's)")
    parser.add_argument("--lean", type=float, default=None, help="how many degrees off upright a pillow leans: a sofa's `pillow_at` says (default: the seed's)")
    parser.add_argument("--type", default=None, choices=desk.TYPES, help="an office chair's (default: the seed's)")
    parser.add_argument("--headrest", default=None, choices=("yes", "no"), help="of an office chair at a desk (default: the seed's)")
    parser.add_argument("--color-seed", type=int, default=None,
                        help="picks the colours only (default: same as --seed)")


def triangle_targets(args: argparse.Namespace) -> tuple[int, int]:
    """The chosen kind's triangle suggestion and ceiling (see kinds.py)."""
    from .makers import MAKERS
    return MAKERS[args.kind].triangles


def level_triangles(args: argparse.Namespace) -> tuple[int, ...]:
    """The chosen kind's triangle suggestion at each level of detail."""
    from .makers import MAKERS
    maker = MAKERS[args.kind]
    return maker.triangles[0], *maker.coarser


def spec_from_args(args: argparse.Namespace):
    from .makers import spec_of
    options = {name: getattr(args, name) for name in OPTIONS}
    options["arms"] = {"yes": True, "no": False}.get(args.arms, args.arms)
    options["headrest"] = {"yes": True, "no": False}.get(args.headrest)
    return spec_of(args.kind, seed=args.seed, color_seed=args.color_seed, **options)


@functools.lru_cache(maxsize=1)
def _plan(spec):
    """The plan of a spec, made once for `generate` and `validate`."""
    from .makers import plan_of
    return plan_of(spec)


def generate(args: argparse.Namespace) -> tuple[list, dict]:
    """Build one seat from the parsed args. Returns (objects, sidecar dict).
    `args.level` is seen by the geometry alone."""
    from .build import build_seat
    from .makers import MAKERS

    plan = _plan(spec_from_args(args))
    return build_seat(plan.spec, plan=plan, level=args.level), MAKERS[args.kind].sidecar(plan)


def validate(args: argparse.Namespace):
    """What the plan of these args says of its asset (core/rules.py)."""
    from core.furniture.solids import relit
    from core.rules import Validation

    from .makers import MAKERS
    plan, maker = _plan(spec_from_args(args)), MAKERS[args.kind]
    return Validation(plan.spec.kind, maker.problem(plan), maker.size_ranges(plan), light=relit(plan.parts))
