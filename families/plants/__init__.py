"""Plants family: bushes, hedges, wall climbers, potted plants and cut flowers by species (kinds.py). See README.md here.

This module is the family's CLI contract for tools/generate.py. It imports bpy only
inside `generate`, so `import families.plants.plan` works outside Blender.
"""
import argparse
import functools
import re

DESCRIPTION = ("Bushes, hedges and wall climbers by species: boxwood and yew, clipped; hydrangea; juniper; ivy, Boston ivy and bougainvillea; "
               "potted plants sized to a planter's opening; cut flowers for a vase")

OPEN = {"Stems": "each branch is a tube that starts inside the wood that carries it, and a stem's foot is open on the ground",
        "Leaves": "a leaf is a single sheet, and a stalk is open where it starts",
        "Flowers": "a petal is a single sheet",
        "Soil": "only its surface is made, and a little of its side along the wall"}


# what the shared check of light (core/light.py) does not look at; core/vegetation/cover.py judges the foliage as a whole
LIGHT = {"Stems": "a stem a few points of the picture wide runs straighter than at level 0, and beside it; a clipped plant's dark inside is behind its leaves",
         "Leaves": "a coarser level has plainer and larger leaves, none of which lies along one of level 0",
         "Flowers": "petals and florets, as leaves, are fewer or plainer",
         "Soil": "its crumbs, some millimetres high, are fewer"}


def _numbers(count: int, what: str):
    """The type of an option that is `count` numbers with commas between them."""
    def read(text: str) -> tuple[float, ...]:
        try:
            found = tuple(float(x) for x in text.split(","))
        except ValueError:
            found = ()
        if len(found) != count:
            raise argparse.ArgumentTypeError(f"{text!r} is not {what}")
        return found
    return read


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
    parser.add_argument("--flower", default=None, choices=sorted({c for s in KINDS.values() for c in getattr(s, "flowers", None) or ()}),
                        help="a hydrangea's or a bougainvillea's colour (default: the colour seed's)")
    parser.add_argument("--wall", type=float, nargs=2, default=None, metavar=("W", "H"),
                        help="of a climber: the wall it grows over, in metres (default: the seed's, with its openings)")
    # an opening left of the middle starts with a minus, which argparse would take for an option
    parser._negative_number_matcher = re.compile(r"^-[\d.]")
    parser.add_argument("--openings", type=_numbers(4, "x0,z0,x1,z1"), nargs="+", default=None, metavar="X0,Z0,X1,Z1",
                        help="and the windows and doors it leaves free: x from the wall's middle and z from its foot, as u0,z0,u1,z1 "
                             "in a building's sidecar (default: none)")
    parser.add_argument("--ledges", type=_numbers(5, "x0,z0,x1,z1,out"), nargs="+", default=None, metavar="X0,Z0,X1,Z1,OUT",
                        help="and what stands out of it and is grown over, as a string course or a pier, 0.3 m at the most (default: none)")
    parser.add_argument("--cover", type=float, default=None, help="and the share of it that is grown over, 0.05 to 0.95 (default: the seed's)")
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


def level_triangles(args: argparse.Namespace) -> tuple[int, ...]:
    """The chosen kind's triangle suggestion at each level of detail."""
    species = spec_from_args(args).species
    return species.triangle_suggestion, *species.coarser_suggestions


def spec_from_args(args: argparse.Namespace):
    from .spec import PlantSpec
    return PlantSpec(kind=args.kind, seed=args.seed, color_seed=args.color_seed, form=args.form, season=args.season,
                     width=args.width, height=args.height, length=args.length, ends=args.ends, flower=args.flower, wall=args.wall and tuple(args.wall),
                     openings=args.openings and tuple(args.openings), ledges=args.ledges and tuple(args.ledges), cover=args.cover,
                     opening=args.opening, opening_shape=args.opening_shape, opening_depth=args.opening_depth,
                     opening_height=args.opening_height, opening_mouth=args.opening_mouth, neck=args.neck, neck_height=args.neck_height, depth=args.depth)


@functools.lru_cache(maxsize=1)
def _plan(spec):
    """The plan of a spec, made once for `generate` and `validate`."""
    from .plan import plan_plant
    return plan_plant(spec)


def generate(args: argparse.Namespace) -> tuple[list, dict]:
    """Build one plant from the parsed args. Returns (objects, sidecar dict). `args.level` is seen by the geometry alone."""
    from .build import build_plant
    from .plan import plan_to_dict

    plan = _plan(spec_from_args(args))
    return build_plant(plan.spec, plan=plan, level=args.level), plan_to_dict(plan)


def validate(args: argparse.Namespace):
    """What the plan of these args says of its asset (core/rules.py)."""
    from core.rules import WALL, Validation

    from .rules import plant_problem, side_of, size_ranges
    plan = _plan(spec_from_args(args))
    return Validation(plan.spec.kind, plant_problem(plan), size_ranges(plan), OPEN, side_of(plan), (WALL,) if plan.growth.climb else (), LIGHT)
