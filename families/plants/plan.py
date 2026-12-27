"""Plant plan: turns a PlantSpec into a plant's stems, foliage and flowers, its colours and the sidecar. Pure Python, no bpy.

Conventions: metres, Z up, the plant's foot at the origin on z = 0; a hedge runs along X, its middle at the origin. Order of
work: the recipe of the species (recipes/) gives the parts as data (growth.py), then the season and the colours, the measures and
the sidecar. `color_seed` changes colours only.
"""
import math
from dataclasses import asdict, dataclass

from core.mesh import FULL, Detail, Mesh, MeshBuilder, Vec3, add, cross, lerp, norm, scale
from core.vegetation.leaf import leaf_mesh, lowest
from core.vegetation.paint import furrowed, leaf_colors, linear, noise, turned_colors
from core.vegetation.seasons import Autumn, pick_autumn
from core.vegetation.wood import wood_mesh

from .growth import Growth, Head, paint_of, seeded_by
from .kinds import Loose
from .recipes import grow
from .shapes import SHAPES
from .spec import PlantSpec

PLAN_VERSION: int = 1
CORE_CELL = 0.07        # m
TURNS = 0.4             # the size of the parts of a bush whose leaves turn together, m
INNER = 0.84            # the dome under a head's florets, of the head's size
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
    autumn: tuple[str, str] | None = None           # what a bush that sheds its leaves turns to
    flower: str | None = None                       # its colour by name, and the two shades it is of
    flowers: tuple[str, str] | None = None


@dataclass(frozen=True)
class Plan:
    spec: PlantSpec
    growth: Growth
    dims: Dims
    colors: Colors
    autumn: Autumn | None = None        # in that season, of one that sheds its leaves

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
            c, shape = self.colors, SHAPES[part.shape]
            each = (turned_colors(part.pieces, c.leaf, c.autumn, self.autumn.turned, c.salt, TURNS) if self.autumn
                    else leaf_colors(part.pieces, getattr(c, part.green)))
            meshes.append(leaf_mesh(part.pieces, shape))
            colors += [c for c in each for _ in range(shape.corners)]
        return joined(meshes), colors

    def flowers(self) -> tuple[Mesh, list[Vec3]]:
        """The flower heads' mesh, a dome under the florets of each so that no gap shows, and the colour of each vertex."""
        one, two = map(linear, self.colors.flowers)
        shape, meshes, colors = SHAPES["floret"], [], []
        for head in self.growth.heads:
            own = noise(head.middle, 0.05, self.colors.salt)            # each head a shade of its own between the two
            dome = _dome(head)
            meshes += [leaf_mesh(head.florets, shape, "flowers"), dome]
            for leaf in head.florets:
                share = min(1.0, max(0.0, own + 0.5 * (leaf.tone - 0.6)))
                colors += [tuple(min(1.0, (0.68 + 0.4 * leaf.tone) * c) for c in lerp(one, two, share))] * shape.corners
            colors += [tuple(0.42 * c for c in lerp(one, two, own))] * len(dome.verts)
        return joined(meshes), colors


def _dome(head: Head) -> Mesh:
    """The closed inside of a flower head."""
    mesh = MeshBuilder()
    one = norm(cross(head.axis, (0.31, 0.95, 0.05)))
    two = cross(head.axis, one)

    def ring(wide: float, high: float) -> list[int]:
        middle = add(head.middle, scale(head.axis, INNER * head.rise * high))
        return mesh.ring([add(middle, add(scale(one, INNER * head.radius * wide * math.cos(t)), scale(two, INNER * head.radius * wide * math.sin(t))))
                          for t in (2 * math.pi * s / 8 for s in range(8))])
    rings = [ring(0.8, -0.28), ring(1.0, 0.1), ring(0.75, 0.68)]
    for a, b in zip(rings, rings[1:]):
        mesh.band(a, b, "flowers")
    mesh.fan(rings[-1], "flowers", add(head.middle, scale(head.axis, INNER * head.rise)))
    mesh.fan(rings[0][::-1], "flowers", head.middle)
    solid = mesh.mesh()
    return Mesh(solid.verts, solid.faces, solid.roles, tuple(((0.5, 0.5),) * len(face) for face in solid.faces))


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
    leaf, fresh = paint("green").pick(species.greens), getattr(species, "fresh", "")
    if isinstance(species, Loose):
        flower = spec.flower or paint("flower").pick(tuple(species.flowers))
        shades = {"summer": species.flowers[flower], "autumn": species.faded, "winter": (species.dry, _toward(species.dry, "#5c4a36", 0.4))}
        colors = Colors(leaf, fresh, salt, paint("autumn colours").pick(species.autumn), flower, shades[spec.season])
        return Plan(spec, growth, measure(growth), colors, pick_autumn(seeded_by(spec)) if spec.season == "autumn" else None)
    if spec.season == "winter":
        leaf, fresh = (_toward(c, species.winter, dull) if c else c for c in (leaf, fresh))
    return Plan(spec, growth, measure(growth), Colors(leaf, fresh, salt))


def _toward(color: str, other: str, share: float) -> str:
    """A colour some of the way to another, both '#rrggbb'."""
    parts = ([int(c[k:k + 2], 16) for k in (1, 3, 5)] for c in (color, other))
    return "#" + "".join(f"{round(x):02x}" for x in lerp(*map(tuple, parts), share))


def measure(growth: Growth) -> Dims:
    """The plant's sizes, foliage and flowers included."""
    ends = [tuple(b + SHAPES[part.shape].reach * leaf.width * a for a, b in zip(leaf.along, leaf.base))
            for part in growth.foliage for leaf in part.pieces]
    ends += [add(head.middle, scale(head.axis, head.rise)) for head in growth.heads]
    ends += [floret.base for head in growth.heads for floret in head.florets]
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
        "autumn": plan.autumn and {"turned": round(plan.autumn.turned, 2), "fallen": round(plan.autumn.fallen, 2)},
        "colors": {"leaves": plan.colors.leaf, "flowers": plan.colors.flower, "bark": dict(plan.spec.species.bark)},
    }


def lowest_piece(growth: Growth) -> float:
    """The height of the lowest corner of the foliage."""
    return min((lowest(leaf, SHAPES[part.shape].points) for part in growth.foliage for leaf in part.pieces), default=0.0)
