"""Tree plan: turns a TreeSpec into the tree's skeleton, its leaves, its colours and the sidecar.
Pure Python, no bpy.

Conventions: metres, Z up, the trunk's foot at the origin on z = 0. Order of work: the form and the
sizes that follow from the trunk's diameter (structure.py) -> the skeleton and its radii (growth.py)
-> the leaves (foliage.py) -> colours (paint.py for the bark) -> sidecar; the meshes and the leaves'
colours are core/vegetation's. The skeleton is the same with leaves or without, and `color_seed`
changes colours only.
"""
import math
from dataclasses import asdict, dataclass

from core.levels import detail_at
from core.mesh import Mesh, Vec3, add, scale
from core.vegetation.branches import TWIG, Branch
from core.vegetation.coarser import coarser, hidden
from core.vegetation.foliage import thinned
from core.vegetation.leaf import COARSER, SHAPES, Leaf, leaf_mesh
from core.vegetation.paint import leaf_colors, turned_colors
from core.vegetation.seasons import Autumn, pick_autumn
from core.vegetation.wood import wood_mesh

from .foliage import plan_leaves
from .growth import grow
from .paint import bark_colors
from .spec import TreeSpec
from .structure import Frame, Variants, paint_of, pick_variants, plan_frame, seeded_by

PLAN_VERSION: int = 2
TURNS, FALLS = 1.7, 1.4         # the size of the patches of a crown in which leaves turn, and in which they fall, m


@dataclass(frozen=True)
class Dims:
    height: float
    trunk_diameter: float       # at breast height, 1.3 m
    crown_width: float          # the mean of its widths along X and Y
    crown_base: float           # the clear height: nothing but the trunk is under it


@dataclass(frozen=True)
class Colors:
    green: str
    autumn: tuple[str, str]     # what the leaves turn to, and the furthest turned
    peel: float                 # how much of the old bark is off, 0 to 1
    salt: int                   # where its flakes lie


@dataclass(frozen=True)
class Plan:
    spec: TreeSpec
    variants: Variants
    frame: Frame
    dims: Dims
    branches: tuple[Branch, ...]
    leaves: tuple[Leaf, ...]
    colors: Colors
    autumn: Autumn | None       # in that season

    def wood(self, level: int = 0) -> tuple[Mesh, list[Vec3], dict[int, Vec3]]:
        """The wood's mesh at a level of detail, the colour of each of its vertices, and the normals of those where one
        branch blends into another; made on demand. Its slack is by the size of the whole tree: the leaves, which take none, reach
        little past it (the two sizes differ by under a tenth)."""
        detail = detail_at(level, max(self.dims.height, self.dims.crown_width))
        mesh, thick, grain, normals = wood_mesh(self.branches, self.frame.root, detail,
                                                hidden(self.branches, TWIG, detail.slack, bool(self.leaves)))
        c = self.colors
        return mesh, bark_colors(mesh.verts, thick, grain, self.spec.species, c.peel, c.salt), normals

    def foliage(self, level: int = 0) -> tuple[Mesh, list[Vec3]]:
        """The leaves' mesh at a level of detail and the colour of each leaf."""
        c, leaf = self.colors, self.spec.species.leaf
        leaves, shape = coarser(self.leaves, SHAPES[leaf], COARSER[leaf], level)
        colors = (turned_colors(leaves, c.green, c.autumn, self.autumn.turned, c.salt, TURNS)
                  if self.autumn else leaf_colors(leaves, c.green))
        return leaf_mesh(leaves, shape), colors


def plan_tree(spec: TreeSpec) -> Plan:
    variants = pick_variants(spec)
    frame = plan_frame(spec, variants)
    species = spec.species
    branches = grow(spec, variants, frame)
    leaves = () if spec.season == "winter" else plan_leaves(branches, frame, species, seeded_by(spec))
    autumn = pick_autumn(seeded_by(spec)) if spec.season == "autumn" else None
    if autumn:
        leaves = thinned(leaves, autumn.fallen, autumn.salt, FALLS)
    paint = paint_of(spec)
    bark = paint("bark")
    colors = Colors(paint("green").pick(species.greens), paint("autumn colours").pick(species.autumn),
                    bark.draw((0.2, 1.0)), int(bark.draw((0, 1e6))))
    return Plan(spec, variants, frame, measure(branches, leaves, frame, SHAPES[species.leaf].reach),
                branches, leaves, colors, autumn)


def measure(branches: tuple[Branch, ...], leaves: tuple[Leaf, ...], frame: Frame, reach: float) -> Dims:
    """The tree's sizes, leaves included where it has any; `reach` is a blade's length for its width."""
    crown = [p for b in branches[1:] for p in b.points] + [p for p in branches[0].points if p[2] > frame.fork]
    crown += [p for leaf in leaves for p in (leaf.base, add(leaf.base, scale(leaf.along, reach * leaf.width)))]
    xs, ys, zs = zip(*crown)
    return Dims(max(zs), frame.dbh, (max(xs) - min(xs) + max(ys) - min(ys)) / 2, min(zs))


def plan_to_dict(plan: Plan) -> dict:
    """Plain-data summary of a tree for the engine and the texture program (JSON)."""
    return {
        "version": PLAN_VERSION,
        "family": "trees",
        "spec": asdict(plan.spec),
        "kind": plan.spec.kind,
        "species": plan.spec.species.label,
        "variants": asdict(plan.variants),
        "dimensions": {k: round(x, 3) for k, x in asdict(plan.dims).items()},
        "lean_degrees": round(plan.frame.lean, 2),
        "leaves": len(plan.leaves),
        "autumn": plan.autumn and {"turned": round(plan.autumn.turned, 2), "fallen": round(plan.autumn.fallen, 2)},
        "colors": {"leaves": plan.colors.green, "autumn": list(plan.colors.autumn),
                   "bark": dict(plan.spec.species.bark)},
    }
