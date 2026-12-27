"""Plants family: bushes, hedges, potted plants and cut flowers by species (kinds.py). See README.md here.

This module is the family's CLI contract for tools/generate.py. It imports bpy only
inside `generate`, so `import families.plants.plan` works outside Blender.
"""
import argparse
import functools

DESCRIPTION = ("Bushes and hedges by species: boxwood and yew, clipped; hydrangea; juniper; potted plants sized to a planter's opening; "
               "cut flowers for a vase")

OPEN = {"Stems": "each branch is a tube that starts inside the wood that carries it, and a stem's foot is open on the ground",
        "Leaves": "a leaf is a single sheet, and a stalk is open where it starts",
        "Flowers": "a petal is a single sheet",
        "Soil": "only its surface is made, and a little of its side along the wall"}


def add_arguments(parser: argparse.ArgumentParser) -> None:
    """Add the plants options to the family's subparser."""
    from core.vegetation.seasons import SEASONS

    from .kinds import ENDS, KINDS
    from .potted.opening import SHAPES
    forms = sorted({form for species in KINDS.values() for form in species.forms})
    parser.add_argument("--kind", default="boxwood", choices=sorted(KINDS), help="the species")
    parser.add_argument("--form", default=None, choices=forms,
                        help="what it is clipped to, or how it grows; each species has some of them (default: the seed's)")
    parser.add_argument("--season", default="summer", choices=SEASONS,
                        help="an evergreen is duller in winter; a hydrangea turns, then stands bare")
    parser.add_argument("--width", type=float, default=None,
                        help="of a clipped plant of the --form given, in metres; a hedge's thickness (default: the seed's)")
    parser.add_argument("--height", type=float, default=None, help="of a clipped plant, in metres (default: the seed's)")
    parser.add_argument("--length", type=float, default=None, help="of a hedge, in metres (default: the seed's)")
    parser.add_argument("--ends", default=None, choices=ENDS,
                        help="of a hedge: both clipped (the default), both joined to the next piece, or the one that is joined")
    parser.add_argument("--flower", default=None, choices=sorted({c for s in KINDS.values() for c in getattr(s, "flowers", ())}),
                        help="a hydrangea's colour (default: the colour seed's)")
    parser.add_argument("--opening", type=float, default=None,
                        help="of a potted plant or cut flowers: how wide the pot or the vase is inside, in metres, `opening.width` in its "
                             "sidecar (default: the species')")
    parser.add_argument("--opening-shape", default=None, choices=SHAPES, help="`opening.shape` there (default: round)")
    parser.add_argument("--opening-depth", type=float, default=None, help="`opening.depth` there; of a long opening")
    parser.add_argument("--opening-height", type=float, default=None,
                        help="`opening.height` there: with it, leaves that hang over a planter's side end over the ground")
    parser.add_argument("--opening-mouth", type=float, default=None,
                        help="`opening.mouth` there: with it, a plant keeps clear of a pot that closes in over its soil")
    parser.add_argument("--depth", type=float, default=None,
                        help="of cut flowers: how deep the vase is, its `opening.height` less its `opening.floor`")
    parser.add_argument("--neck", type=float, default=None, help="of cut flowers: `opening.neck`, where the vase has one")
    parser.add_argument("--neck-height", type=float, default=None,
                        help="and how high it is over the floor: `opening.neck_height` less `opening.floor`")
    parser.add_argument("--color-seed", type=int, default=None,
                        help="picks the colours only (default: same as --seed)")


def triangle_targets(args: argparse.Namespace) -> tuple[int, int]:
    """The chosen kind's triangle suggestion and ceiling (see kinds.py)."""
    species = spec_from_args(args).species
    return species.triangle_suggestion, species.triangle_ceiling


def spec_from_args(args: argparse.Namespace):
    from .spec import PlantSpec
    return PlantSpec(kind=args.kind, seed=args.seed, color_seed=args.color_seed, form=args.form, season=args.season,
                     width=args.width, height=args.height, length=args.length, ends=args.ends, flower=args.flower,
                     opening=args.opening, opening_shape=args.opening_shape, opening_depth=args.opening_depth,
                     opening_height=args.opening_height, opening_mouth=args.opening_mouth, neck=args.neck, neck_height=args.neck_height, depth=args.depth)


@functools.lru_cache(maxsize=1)
def _plan(spec):
    """The plan of a spec, made once for `generate` and `validate`."""
    from .plan import plan_plant
    return plan_plant(spec)


def generate(args: argparse.Namespace) -> tuple[list, dict]:
    """Build one plant from the parsed args. Returns (objects, sidecar dict)."""
    from .build import build_plant
    from .plan import plan_to_dict

    plan = _plan(spec_from_args(args))
    return build_plant(plan.spec, plan=plan), plan_to_dict(plan)


def validate(args: argparse.Namespace):
    """What the plan of these args says of its asset (core/rules.py)."""
    from core.rules import Validation

    from .rules import plant_problem, side_of, size_ranges
    plan = _plan(spec_from_args(args))
    return Validation(plan.spec.kind, plant_problem(plan), size_ranges(plan), OPEN, side_of(plan))
