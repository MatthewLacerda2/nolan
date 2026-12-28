"""The rules a plant's plan keeps: `plant_problem` gives the first one it breaks. Pure Python; the ones on wood and on leaves
that hang on it are in core/vegetation/rules.py, those on the finished mesh in core/built.py.
"""
import math

from core.mesh import add, scale
from core.rules import FLOOR, Problem, Range, Side
from core.vegetation.leaf import lowest
from core.vegetation.rules import leaf_problem, through_problem, wood_problem

from .climbing.rules import climber_problem
from .climbing.wall import OVERHANG
from .kinds import Clipped
from .measured import ratios, spans
from .plan import Plan
from .potted.rules import potted_problem
from .recipes.clipped import showing
from .shapes import SHAPES

LOOSE = 0.012           # a spray starts at most this far out of the dark inside, m
SHOOT = 0.105           # a shoot stands out of a clipped outline by so much at most, m
BARE = 0.085            # no place of the skin is further than this from a spray, m
OFF = 1e-3              # a flower head sits at most this far off its shoot, m
HANG_SLACK = 0.03       # a leaf's edge or the soil's side is at most this far under what `Dims.below` counts, m
PROUD = 1.35            # a floret is at most this far from its head's middle, of the head's radius


def plant_problem(plan: Plan) -> Problem | None:
    growth, species = plan.growth, plan.spec.species
    if growth.empty:
        return Problem("plant", "nothing grows", "no stem and no leaf finds room")
    problem = growth.branches and (wood_problem(growth.branches, growth.root.top) or through_problem(growth.branches, growth.clump)) or None
    if problem is None and growth.potted:
        problem = potted_problem(growth, plan)
    if problem is None and growth.outline:
        problem = _stems_problem(plan) or _skin_problem(plan)
    elif problem is None:
        for part in growth.foliage:
            shape = SHAPES[part.shape]
            problem = problem or leaf_problem(part.pieces, growth.branches, getattr(species, "petiole", (0.0, 0.0))[1], shape.reach,
                                              shape.points)
    if problem is None and growth.climb:
        problem = climber_problem(growth, species, plan.spec.season)
    return problem or _head_problem(plan) or _size_problem(plan)


def _stems_problem(plan: Plan) -> Problem | None:
    """A stem or a limb of a clipped plant that ends outside its dark inside, where it would carry nothing, or shows through its skin."""
    outline, core = plan.growth.outline, plan.spec.species.core
    for index, branch in enumerate(plan.growth.branches):
        off = -outline.inside(branch.points[-1], core)
        if off > 0.0:
            return Problem(f"stem {index}", "ends outside the plant", f"{off:.3f} m short of its inside")
        if showing(outline, core, branch.points, branch.radii[-1]):
            return Problem(f"stem {index}", "shows through the skin", f"near {tuple(round(c, 2) for c in branch.points[-1])}")
    return None


def _skin_problem(plan: Plan) -> Problem | None:
    """A spray that floats, sticks out or lies in the ground, or a bare place on the skin."""
    outline, core = plan.growth.outline, plan.spec.species.core
    near: dict[tuple[int, ...], list] = {}
    for part in plan.growth.foliage:
        shape = SHAPES[part.shape]
        for index, leaf in enumerate(part.pieces):
            name = f"{part.shape} {index}"
            low = lowest(leaf, shape.points)
            if low < 0.0:
                return Problem(name, "below the ground", f"it reaches z = {low:.3f}")
            off = -outline.inside(leaf.foot, core)
            if off > LOOSE:
                return Problem(name, "floats", f"it starts {off:.3f} m off the dark inside")
            tip = add(leaf.base, scale(leaf.along, shape.reach * leaf.width))
            if outline.depth(tip) < -SHOOT:
                return Problem(name, "stands out of the outline", f"by {-outline.depth(tip):.3f} m")
            if part.green == "leaf":
                near.setdefault(_cell(tip), []).append(tip)
    for row, along, girth in outline.rows(0.05):
        count = max(1, math.ceil(girth / 0.05))
        for back in (False, True):
            for k in range(count):
                p = outline.spot(along, (k + 0.5) / count, back).point
                if outline.cut_away(p):
                    continue
                x, y, z = _cell(p)
                if not any(math.dist(p, tip) < BARE for a in (x - 1, x, x + 1) for b in (y - 1, y, y + 1) for c in (z - 1, z, z + 1)
                           for tip in near.get((a, b, c), ())):
                    return Problem("skin", "a bare place", f"at {tuple(round(c, 2) for c in p)}")
    return None


def _cell(p) -> tuple[int, ...]:
    return tuple(math.floor(c / BARE) for c in p)


def _head_problem(plan: Plan) -> Problem | None:
    """A flower head off its shoot, or without flowers, or that comes apart, or lies on the ground."""
    shape = SHAPES["floret"]
    for index, head in enumerate(plan.growth.heads):
        name, end = f"flower head {index}", plan.growth.branches[head.branch].points[-1]
        if math.dist(end, head.middle) > OFF:
            return Problem(name, "floats", f"{math.dist(end, head.middle):.3f} m off its shoot")
        if not head.florets:
            return Problem(name, "bare", "it has no florets")
        for floret in head.florets:
            if math.dist(floret.base, head.middle) > PROUD * max(head.radius, head.rise):
                return Problem(name, "a floret floats", f"{math.dist(floret.base, head.middle):.3f} m from its middle")
            if lowest(floret, shape.points) < 0.0:
                return Problem(name, "below the ground", f"at {tuple(round(c, 2) for c in floret.base)}")
    return None


def _size_problem(plan: Plan) -> Problem | None:
    found = ratios(plan)
    for name, (lo, hi) in spans(plan.spec).items():
        if not lo <= found[name] <= hi:
            return Problem("plant", "unlike a real one", f"its {name} is {found[name]:.2f}, not {lo} to {hi}")
    return None


def size_ranges(plan: Plan) -> tuple[Range, Range, Range]:
    """The least and the most a plant measures, foliage included."""
    species, outline = plan.spec.species, plan.growth.outline
    if isinstance(species, Clipped):
        (a, b), h = outline.half, outline.top
        return (0.9 * 2 * a, 2 * a + 0.25), (0.8 * 2 * b, 2 * b + 0.25), (0.88 * h, h + 0.14)
    if plan.growth.climb:
        wall = plan.growth.climb.wall
        return (0.01, wall.width + 2 * OVERHANG), (0.002, species.depth + wall.most), (0.15, wall.height + OVERHANG)
    lo, hi = spans(plan.spec)["height"]
    if plan.growth.potted:
        opening, most = plan.growth.potted.opening, spans(plan.spec)["spread"][1]
        return (0.3 * opening.width, opening.width + 1.4 * most), (0.3 * opening.depth, opening.depth + 1.4 * most), (0.8 * lo, hi + plan.dims.below + 0.1)
    across = (0.55 * species.spread[0], 1.5 * species.spread[1])
    return across, across, (lo, hi + 0.1)


def side_of(plan: Plan) -> Side:
    """What it stands on: a potted plant's soil, under which leaves hang over the pot and cut stems stand in the vase."""
    return FLOOR._replace(past=plan.dims.below + HANG_SLACK) if plan.growth.potted else FLOOR
