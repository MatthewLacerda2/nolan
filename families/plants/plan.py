"""Plant plan: turns a PlantSpec into a plant's stems, foliage and flowers, its colours and the sidecar. Pure Python, no bpy.

Conventions: metres, Z up, the plant's foot at the origin on z = 0; a hedge runs along X, its middle at the origin. Order of
work: the recipe of the species (recipes/) gives the parts as data (growth.py), then the season and the colours, the measures and
the sidecar. `color_seed` changes colours only.
"""
import math
from dataclasses import asdict, dataclass

from core.mesh import FULL, Detail, Mesh, Vec3, lerp
from core.vegetation.leaf import leaf_mesh, lowest
from core.vegetation.paint import furrowed, leaf_colors, linear
from core.vegetation.wood import wood_mesh

from .growth import Growth, paint_of
from .recipes import grow
from .shapes import SHAPES
from .spec import PlantSpec

PLAN_VERSION: int = 1
CORE_CELL = 0.07        # m
CORE_SHADE = 0.16       # how light the inside is, of the leaves' green


@dataclass(frozen=True)
class Dims:
    height: float
    spread: float               # the mean of its widths along X and Y; a hedge's length and width are its `outline`'s
    clear_radius: float         # nine tenths of it stand within this of its foot; of a hedge, of its middle line


@dataclass(frozen=True)
class Colors:
    leaf: str
    fresh: str
    salt: int


@dataclass(frozen=True)
class Plan:
    spec: PlantSpec
    growth: Growth
    dims: Dims
    colors: Colors

    def wood(self, detail: Detail = FULL) -> tuple[Mesh, list[Vec3], dict[int, Vec3]]:
        """The stems' mesh, a clipped plant's dark inside with it, the colour of each of its vertices, and the normals of those
        on a blend; made on demand."""
        mesh, thick, grain, normals = wood_mesh(self.growth.branches, self.growth.root, detail)
        colors = furrowed(mesh.verts, thick, grain, self.spec.species.bark, 0.6, self.colors.salt, 0.08)
        if self.growth.outline:
            core = self.growth.outline.core(self.spec.species.core, CORE_CELL / detail.share)
            uvs = tuple(tuple((core.verts[i][0] + core.verts[i][1], core.verts[i][2]) for i in face) for face in core.faces)
            mesh = joined([mesh, Mesh(core.verts, core.faces, core.roles, uvs)])
            colors += [tuple(CORE_SHADE * c for c in linear(self.colors.leaf))] * len(core.verts)
        return mesh, colors, normals

    def leaves(self) -> tuple[Mesh, list[Vec3]]:
        """The foliage's mesh and the colour of each vertex."""
        meshes, colors = [], []
        for part in self.growth.foliage:
            shape, each = SHAPES[part.shape], leaf_colors(part.pieces, getattr(self.colors, part.green))
            meshes.append(leaf_mesh(part.pieces, shape))
            colors += [c for c in each for _ in range(shape.corners)]
        return joined(meshes), colors


def joined(meshes: list[Mesh]) -> Mesh:
    """Several meshes as one, their UVs with them."""
    verts, faces, roles, uvs = [], [], [], []
    for mesh in meshes:
        faces += [tuple(len(verts) + i for i in face) for face in mesh.faces]
        verts += mesh.verts
        roles += mesh.roles
        uvs += mesh.uvs
    return Mesh(tuple(verts), tuple(faces), tuple(roles), tuple(uvs))


def plan_plant(spec: PlantSpec) -> Plan:
    growth, paint, species = grow(spec), paint_of(spec), spec.species
    dice = paint("paint")
    salt, dull = int(dice.draw((0, 1e6))), dice.draw((0.45, 0.7))
    leaf, fresh = paint("green").pick(species.greens), species.fresh
    if spec.season == "winter":
        leaf, fresh = (_toward(c, species.winter, dull) for c in (leaf, fresh))
    return Plan(spec, growth, measure(growth), Colors(leaf, fresh, salt))


def _toward(color: str, other: str, share: float) -> str:
    """A colour some of the way to another, both '#rrggbb'."""
    parts = ([int(c[k:k + 2], 16) for k in (1, 3, 5)] for c in (color, other))
    return "#" + "".join(f"{round(x):02x}" for x in lerp(*map(tuple, parts), share))


def measure(growth: Growth) -> Dims:
    """The plant's sizes, foliage and flowers included."""
    ends = [tuple(b + SHAPES[part.shape].reach * leaf.width * a for a, b in zip(leaf.along, leaf.base))
            for part in growth.foliage for leaf in part.pieces]
    points = ends + [p for branch in growth.branches for p in branch.points]
    xs, ys, zs = zip(*points)
    hedge = growth.outline and growth.outline.half[0] > growth.outline.half[1]
    out = sorted(abs(p[1]) if hedge else math.hypot(p[0], p[1]) for p in ends or points)
    return Dims(max(zs), (max(xs) - min(xs) + max(ys) - min(ys)) / 2, out[int(0.9 * (len(out) - 1))])


def plan_to_dict(plan: Plan) -> dict:
    """Plain-data summary of a plant for the engine and the texture program (JSON)."""
    growth, outline = plan.growth, plan.growth.outline
    return {
        "version": PLAN_VERSION,
        "family": "plants",
        "spec": asdict(plan.spec),
        "kind": plan.spec.kind,
        "species": plan.spec.species.label,
        "season": plan.spec.season,
        "variants": asdict(growth.variants),
        "dimensions": {k: round(x, 3) for k, x in asdict(plan.dims).items()},
        "outline": outline and {"length": round(2 * outline.half[0], 3), "width": round(2 * outline.half[1], 3),
                                "height": round(outline.top, 3),
                                "joins": [name for name, on in zip(("left", "right"), outline.joins) if on]},
        "stems": sum(branch.parent < 0 for branch in growth.branches),
        "leaf_pieces": sum(len(part.pieces) for part in growth.foliage),
        "flower_heads": len(growth.heads),
        "colors": {"leaves": plan.colors.leaf, "bark": dict(plan.spec.species.bark)},
    }


def lowest_piece(growth: Growth) -> float:
    """The height of the lowest corner of the foliage."""
    return min((lowest(leaf, SHAPES[part.shape].points) for part in growth.foliage for leaf in part.pieces), default=0.0)
