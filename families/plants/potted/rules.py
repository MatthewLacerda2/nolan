"""What a plant in a pot, or a bunch in a vase, keeps beside what any plant does. Pure Python."""
import math

from core.mesh import Vec3
from core.rules import Problem
from core.vegetation.rules import leaf_problem

from ..growth import Growth
from ..shapes import SHAPES
from .held import ROOTED, hang_of, into
from .opening import KEEP, Opening, edges_near

OFF = 0.004             # a leaf starts at most this far off what carries it, m, over its radius
ON_STEM = 0.016         # a petal or a daisy's middle starts at most this far off its stem's end, m
NEAR = 1e-6
SLACK = 0.003           # a mesh may stand this much further out than the line it was planned by, m


def potted_problem(growth: Growth, plan) -> Problem | None:
    """`plan` gives the meshes: what goes through the wall is looked for on them."""
    potted = growth.potted
    for part in growth.foliage:
        shape = SHAPES[part.shape]
        problem = leaf_problem(part.pieces, growth.branches, 0.0, shape.reach, shape.points, potted.opening.top)
        if problem:
            return problem
    return _attached_problem(growth, plan.spec.species.heaped) or _pole_problem(growth) or _petal_problem(growth) or _inside_problem(growth) or _wall_problem(growth, plan)


def _attached_problem(growth: Growth, heaped: float) -> Problem | None:
    """A leaf off its stalk, or a stalk off its stem or the soil."""
    potted = growth.potted
    high = max(ROOTED, heaped * max((leaf.length for leaf in potted.leaves), default=0.0))
    for index, leaf in enumerate(potted.leaves):
        name, foot = f"leaf {index}", leaf.foot
        if leaf.stalk and math.dist(leaf.stalk.points[-1], leaf.line[0]) > NEAR:
            return Problem(name, "floats", "its blade is off its stalk")
        if leaf.carrier >= 0:
            off = _off(foot, zip(growth.branches[leaf.carrier].points, growth.branches[leaf.carrier].points[1:]))
        elif potted.stalks:
            off = min(_off(foot, zip(stalk.points, stalk.points[1:])) for stalk in potted.stalks)
        else:
            off = max(potted.opening.out(foot), foot[2] - high, -ROOTED - foot[2])
        if off > (0.05 if potted.stalks else OFF):      # a leaflet is on its leaf's own stalk
            return Problem(name, "floats", f"it starts {off:.3f} m off what carries it")
    for index, frond in enumerate(potted.fronds):
        if potted.opening.out(frond.line[0]) > 0.0 or abs(frond.line[0][2]) > ROOTED:
            return Problem(f"frond {index}", "floats", "it does not start in the soil")
    return None


def _pole_problem(growth: Growth) -> Problem | None:
    """A stalk that goes through a pole."""
    poles = [growth.branches[index] for index in growth.potted.poles]
    for index, leaf in enumerate(growth.potted.leaves if poles else ()):
        deep = into(leaf.stalk, poles) if leaf.stalk else 0.0
        if deep > 0.0:
            return Problem(f"leaf {index}", "through a pole", f"its stalk goes {deep:.3f} m into it")
    return None


def _off(p: Vec3, pieces) -> float:
    best = math.inf
    for a, b in pieces:
        way = tuple(y - x for x, y in zip(a, b))
        t = min(1.0, max(0.0, sum((q - x) * w for q, x, w in zip(p, a, way)) / max(1e-18, sum(w * w for w in way))))
        best = min(best, math.dist(p, tuple(x + t * w for x, w in zip(a, way))))
    return best


def _petal_problem(growth: Growth) -> Problem | None:
    """A petal off its flower's stem."""
    ends = [stalk.points[-1] for stalk in growth.potted.stalks]
    for index, petal in enumerate(growth.potted.petals):
        off = math.dist(petal.line[0], ends[petal.carrier]) if 0 <= petal.carrier < len(ends) else math.inf
        if off > ON_STEM:
            return Problem(f"petal {index}", "floats", f"it is {off:.3f} m off its stem's end")
    for index, disc in enumerate(growth.potted.discs):
        off = min((math.dist(disc.middle, end) for end in ends), default=math.inf)
        if off > ON_STEM:
            return Problem(f"disc {index}", "floats", f"it is {off:.3f} m off the nearest stem's end")
    return None


def _inside_problem(growth: Growth) -> Problem | None:
    """A cut stem that comes out of what its vase is surely wide inside, stands on nothing, or runs into another."""
    potted = growth.potted
    for index, stalk in enumerate(potted.stalks):
        for p, r in zip(stalk.points, stalk.halves):
            if p[2] > 0.0:
                break
            down = -p[2]
            if down >= potted.inside[-1][0]:
                return Problem(f"flower {index}", "through the vase", "its stem goes through the floor")
            k = next(k for k, (at, _) in enumerate(potted.inside) if at > down - 1e-9)
            (a, wide), (b, other) = potted.inside[max(0, k - 1)], potted.inside[k]
            room = wide + (other - wide) * ((down - a) / (b - a) if b > a else 0.0)
            if math.hypot(p[0], p[1]) + r > room:
                return Problem(f"flower {index}", "through the vase", f"its stem is {math.hypot(p[0], p[1]) + r - room:.4f} m into the wall")
        for other, two in enumerate(potted.stalks[:index]):
            for p in stalk.points[:-1]:
                if p[2] <= 0.0 and _off(p, zip(two.points, two.points[1:])) < stalk.halves[0] + two.halves[0] - 1e-6:
                    return Problem(f"flower {index}", "runs through a stem", f"of flower {other}")
    return None


def _wall_problem(growth: Growth, plan) -> Problem | None:
    """Anything where the pot's wall may be, or that hangs further than the species does."""
    opening: Opening = growth.potted.opening
    hang = hang_of(plan.spec, opening)
    parts = {role: mesh for role, (mesh, _) in plan.parts.items() if role != "soil"}
    if growth.branches:
        parts["stems"] = plan.wood()[0]
    for role, mesh in parts.items():
        for p in edges_near(mesh.verts, mesh.faces, opening):
            if opening.in_post(p, -SLACK):
                return Problem(role, "through the pot's post", f"at {tuple(round(c, 3) for c in p)}")
            if p[2] >= opening.brim:
                continue
            out = opening.out(p)
            if opening.vase and p[2] < 0.0 and out < 0.0:
                continue        # `_inside_problem`'s
            if SLACK - KEEP - opening.inset(p[2]) < out < opening.wall - SLACK:
                return Problem(role, "through the pot's wall", f"at {tuple(round(c, 3) for c in p)}, {out:.3f} m past the opening")
            if out <= 0.0 and p[2] < -0.02:
                return Problem(role, "in the soil", f"at {tuple(round(c, 3) for c in p)}")
            if p[2] < -hang - 0.01:
                return Problem(role, "hangs too low", f"it reaches z = {p[2]:.3f}")
    return None
