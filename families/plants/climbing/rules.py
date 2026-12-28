"""The rules of a climber's plan: `climber_problem` gives the first one it breaks. Pure Python. What any plant's wood and leaves
keep (each stem joined back to a root, each leaf on a stem, none below the ground) is in core/vegetation/rules.py.
"""
import math

from core.rules import Problem
from core.vegetation.branches import TWIG, Branch, Root
from core.vegetation.leaf import Leaf, Shape
from core.vegetation.rules import leaf_problem

from ..growth import Growth
from ..shapes import SHAPES
from .kinds import Climbing
from .leaves import BRACT, extent
from .wall import OVERHANG, Wall

SLACK = 1e-6            # m
SPARE = (0.05, 0.4)     # the cover may miss what was asked by this share of the wall, or of itself where that is less; or by three places
NEAR = 1.6              # a place is leafy with a leaf this near, of the distance between places
LEAFY = 0.9             # and so many of them are at the least, of a growth without gaps, over its bare foot


def climber_problem(growth: Growth, species: Climbing, season: str) -> Problem | None:
    climb = growth.climb
    for index, branch in enumerate(growth.branches):
        problem = _stem_problem(f"stem {index}", branch, climb.wall, species.depth, growth.root)
        if problem:
            return problem
    pieces = [(f"{part.shape} {k}", leaf, SHAPES[part.shape]) for part in growth.foliage for k, leaf in enumerate(part.pieces)]
    for name, leaf, shape in (*pieces, *((f"bracts {k}", leaf, SHAPES["bracts"]) for k, leaf in enumerate(climb.bracts))):
        problem = _leaf_problem(name, leaf, shape, climb.wall, species.depth)
        if problem:
            return problem
    problem = leaf_problem(climb.bracts, growth.branches, BRACT, SHAPES["bracts"].reach, SHAPES["bracts"].points)
    return problem and problem._replace(part="bracts" + problem.part.removeprefix("leaf")) or _cover_problem(growth, species, season, [leaf for _, leaf, _ in pieces])


def _stem_problem(name: str, stem: Branch, wall: Wall, depth: float, root: Root) -> Problem | None:
    """Of a stem's line, and its flare on the ground. One that arches off the wall may hang over an edge as a leaf may, one on it may not."""
    points, clear = stem.points, -OVERHANG if stem.order == TWIG else 0.0
    for (x, y, z), r in zip(points, stem.radii):
        if stem.parent < 0 and z < root.top:
            into = y + r * max(root.swell(z, math.pi * k / 16) * math.sin(math.pi * k / 16) for k in range(17)) + wall.under((x, z, x, z))
            if into > SLACK:
                return Problem(name, "goes into the wall", f"{into:.3f} m with its foot at {x:.2f}, {z:.2f}")
        if y - r < -depth - wall.most:
            return Problem(name, "stands off the wall", f"{r - y:.2f} m at {x:.2f}, {z:.2f}")
        if not wall.free(x, z, clear):
            return Problem(name, "over an opening", f"at {x:.2f}, {z:.2f}, or past the wall's edge")
    for a, b, r, end in zip(points, points[1:], stem.radii, stem.radii[1:]):
        into = wall.sunk(a, b, r, end)
        if into > SLACK:
            return Problem(name, "goes into the wall", f"{into:.3f} m between {a[0]:.2f}, {a[2]:.2f} and {b[0]:.2f}, {b[2]:.2f}")
        if not wall.passes((a[0], a[2]), (b[0], b[2]), clear):
            return Problem(name, "over an opening", f"between {a[0]:.2f}, {a[2]:.2f} and {b[0]:.2f}, {b[2]:.2f}")
    return None


def _leaf_problem(name: str, leaf: Leaf, shape: Shape, wall: Wall, depth: float) -> Problem | None:
    """Of a leaf's corners. That it hangs a little over an opening's edge is as real ones do."""
    box = extent(leaf, shape)
    where = f"at {leaf.base[0]:.2f}, {leaf.base[2]:.2f}"
    into = box.y1 + wall.under((box.x0, box.z0, box.x1, box.z1))
    if into > SLACK:
        return Problem(name, "goes into the wall", f"{into:.3f} m {where}")
    if box.y0 < -depth - wall.most - SLACK:
        return Problem(name, "stands off the wall", f"{-box.y0:.2f} m {where}")
    if box.z0 < 0.0:
        return Problem(name, "below the ground", f"it reaches z = {box.z0:.3f}")
    over = wall.over((box.x0, box.z0, box.x1, box.z1))
    if over > OVERHANG + SLACK:
        return Problem(name, "over an opening", f"{over:.3f} m {where}, or past the wall's edge")
    return None


def _cover_problem(growth: Growth, species: Climbing, season: str, leaves: list[Leaf]) -> Problem | None:
    """A growth that takes more or less of its wall than asked, or stems without the leaves that belong on them."""
    climb = growth.climb
    if not climb.within:
        return Problem("cover", "nothing grows", "no place on the wall can be reached from its foot")
    share = len(climb.taken) / climb.within
    if abs(share - climb.cover) > max(min(SPARE[0], SPARE[1] * climb.cover), 3.0 / climb.within):
        return Problem("cover", "not what was asked", f"{share:.2f} of the wall, not {climb.cover:.2f}")
    if climb.gaps or species.autumn and season != "summer":
        return None
    near, cells = NEAR * species.apart, {}
    for leaf in leaves:
        x, z = leaf.foot[0], leaf.foot[2]
        cells.setdefault((math.floor(x / near), math.floor(z / near)), []).append((x, z))
    over = [p for p in climb.taken if p[1] > 1.4 * climb.bare]
    leafy = sum(any(math.dist(p, q) < near for i in (-1, 0, 1) for j in (-1, 0, 1)
                    for q in cells.get((math.floor(p[0] / near) + i, math.floor(p[1] / near) + j), ())) for p in over)
    if leafy < LEAFY * len(over) - 3:
        return Problem("cover", "bare stems", f"{leafy} of its {len(over)} places have leaves")
    return None
