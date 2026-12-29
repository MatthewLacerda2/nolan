"""Plant plan: turns a PlantSpec into a plant's stems, foliage and flowers, its colours and the sidecar. Pure Python, no bpy.

Conventions: metres, Z up, the plant's foot at the origin on z = 0; a hedge runs along X, its middle at the origin; a climber's wall
stands on X behind it, the middle of its foot at the origin (climbing/wall.py). What stands in a pot or a vase has the origin in the
middle of its opening instead, at the height of the soil or the mouth. Order of
work: the recipe of the species (recipes/) gives the parts as data (growth.py), then the season and the colours, the measures and
the sidecar. `color_seed` changes colours only.

The meshes are made on demand at a level of detail (core/levels.py), which nothing else sees: each object is cut by its own size, and what a
coarser level makes larger keeps clear of the ground, the pot and the wall's openings as the plan's own does.
"""
import functools
import math
from collections.abc import Mapping
from dataclasses import asdict, dataclass, field, replace

from core.levels import detail_at, extent_of
from core.mesh import FULL, Detail, Mesh, MeshBuilder, Vec3, add, cross, lerp, norm, scale
from core.vegetation.branches import STEM
from core.vegetation.coarser import coarser
from core.vegetation.leaf import Leaf, Shape, leaf_mesh, lowest
from core.vegetation.paint import furrowed, leaf_colors, linear, noise, turned_colors
from core.vegetation.wood import wood_mesh

from .climbing.kinds import Climbing
from .climbing.leaves import kept_clear
from .climbing.stems import corners, off_wall
from .growth import Disc, Growth, Head, paint_of, seeded_by
from .kinds import Loose
from .potted.broad import Sheets
from .potted.held import hang_of, pot_problem
from .potted.kinds import Potted
from .potted.opening import soil_mesh
from .potted.paint import Tints, leaf_sheets, main_skin, pick_skins
from .recipes import grow
from .shapes import COARSER, SHAPES
from .spec import PlantSpec

PLAN_VERSION: int = 1
CORE_CELL = 0.07        # m
TURNS = 0.4             # the size of the parts of a bush whose leaves turn together, m
INNER = 0.84            # the dome under a head's florets, of the head's size
DOME = 8, 5             # and its sides at the most and at the least
OVER = 0.004            # the least a coarser level's leaf is over the ground, or over the top of a pot, m
NEAR_WALL = 0.02        # a climber's stem runs this near to its line at every level, m: `wall.CLEAR` keeps that off an opening
CORE_SHADE = 0.1        # how light the inside is, of the leaves' green


@dataclass(frozen=True)
class Dims:
    height: float
    spread: float               # the mean of its widths along X and Y; a hedge's length and width are its `outline`'s; of a climber, along its wall
    clear_radius: float         # nine tenths of it stand within this of its foot; of a hedge, of its middle line; of a climber, of its wall
    below: float = 0.0          # how far under z = 0 it reaches: leaves over a pot's side, stems in a vase, m


@dataclass(frozen=True)
class Colors:
    leaf: str
    fresh: str
    salt: int
    autumn: tuple[str, str] | None = None           # what a bush that sheds its leaves turns to
    flower: str | None = None                       # its colour by name, and the two shades it is of
    flowers: tuple[str, str] | None = None
    skins: Mapping[str, tuple[str, ...]] = field(default_factory=dict)      # all that large leaves, petals and green stalks are painted from (potted/paint.py)


@dataclass(frozen=True)
class Plan:
    spec: PlantSpec
    growth: Growth
    dims: Dims
    colors: Colors

    @functools.cached_property
    def parts(self) -> dict[str, tuple[Mesh, list[Vec3]]]:
        """All of it but the wood, by role: (mesh, a colour for each vertex or each run of as many)."""
        return self._parts(0)

    def parts_at(self, level: int) -> dict[str, tuple[Mesh, list[Vec3]]]:
        """The same at a level of detail."""
        return self._parts(level) if level else self.parts

    def _parts(self, level: int) -> dict[str, tuple[Mesh, list[Vec3]]]:
        growth, out = self.growth, {}
        potted = growth.potted
        if growth.foliage or potted and (potted.leaves or potted.fronds or potted.stalks):
            out["leaves"] = self.leaves(level)
        if growth.heads or growth.climb and growth.climb.bracts or potted and potted.petals:
            out["flowers"] = self.flowers(level)
        if potted and not potted.opening.vase:
            salt = int(seeded_by(self.spec)("soil").draw((0, 1e6)))      # its shape: not the colour seed's
            out["soil"] = soil_mesh(potted.opening, salt, self._detail("soil", level))
        return out

    def _detail(self, role: str, level: int) -> Detail:
        return detail_at(level, extent_of(self.parts[role][0])) if level else FULL

    @functools.cached_property
    def _tints(self) -> Tints:
        return Tints(self.spec.species, self.colors.skins, self.colors.salt)

    @functools.cached_property
    def _full_wood(self) -> tuple[Mesh, list[Vec3], dict[int, Vec3]]:
        return self._wood(FULL)

    def wood(self, level: int = 0) -> tuple[Mesh, list[Vec3], dict[int, Vec3]]:
        """The stems' mesh at a level of detail, a clipped plant's dark inside with it, the colour of each of its vertices, and the normals of
        those on a blend."""
        return self._wood(detail_at(level, extent_of(self._full_wood[0]))) if level else self._full_wood

    def wood_detail(self, detail: Detail) -> tuple[Detail, dict[int, list[int]] | None]:
        """How near a coarser level's stems keep to their lines, and the points of each that stay: where one goes over a ledge, and in its pot,
        where it has no room to run straighter."""
        growth = self.growth
        if detail == FULL or not (growth.climb or growth.potted):
            return detail, None
        if growth.climb:
            return detail.at_most(NEAR_WALL), {k: corners(branch) for k, branch in enumerate(growth.branches)}
        stay = {k: [j for j, p in enumerate(branch.points) if p[2] < growth.potted.opening.top] for k, branch in enumerate(growth.branches)}
        # and the last but one of a trunk or a pole: one that ran to a point from lower down would be drawn thicker all along to make up for it
        return detail, {k: [*own, len(growth.branches[k].points) - 2] if growth.branches[k].order == STEM else own for k, own in stay.items()}

    def _wood(self, full: Detail) -> tuple[Mesh, list[Vec3], dict[int, Vec3]]:
        growth, (detail, stay) = self.growth, self.wood_detail(full)
        mesh, thick, grain, normals = wood_mesh(growth.branches, growth.root, detail, stay=stay)
        if growth.climb and stay:
            mesh = replace(mesh, verts=off_wall(mesh.verts, growth.climb.wall))
        colors = furrowed(mesh.verts, thick, grain, self.spec.species.bark, 0.6, self.colors.salt, 0.08)
        if growth.outline:
            core = growth.outline.core(self.spec.species.core, CORE_CELL / detail.share)
            uvs = tuple(tuple((core.verts[i][0] + core.verts[i][1], core.verts[i][2]) for i in face) for face in core.faces)
            mesh = joined([mesh, Mesh(core.verts, core.faces, core.roles, uvs)])
            colors += [tuple(CORE_SHADE * c for c in linear(self.colors.leaf))] * len(core.verts)
        return mesh, colors, normals

    def _sheets(self, role: str, level: int) -> Sheets:
        """Empty ones, whose leaves keep clear of the pot."""
        opening = self.growth.potted.opening
        hang = hang_of(self.spec, opening)
        return Sheets(role, self._detail(role, level), level, lambda leaf: pot_problem(role, leaf, opening, hang) is None)

    def _pieces(self, pieces: tuple[Leaf, ...], name: str, level: int) -> tuple[tuple[Leaf, ...], Shape]:
        """The pieces of one shape that a level keeps, clear of what the plan's keep clear of, and what each is there."""
        some, shape = coarser(pieces, SHAPES[name], COARSER[name], level)
        if not level:
            return some, shape
        if self.growth.climb:
            clear = (kept_clear(leaf, shape, self.spec.species, self.growth.climb.wall) for leaf in some)
            return tuple(leaf for leaf in clear if leaf), shape
        ground = OVER + (self.growth.potted.opening.top if self.growth.potted else 0.0)
        up = (max(0.0, ground - lowest(leaf, shape.points)) for leaf in some)
        return tuple(leaf._replace(base=add(leaf.base, (0.0, 0.0, by))) if by else leaf for leaf, by in zip(some, up)), shape

    def leaves(self, level: int = 0) -> tuple[Mesh, list[Vec3]]:
        """The foliage's mesh at a level of detail and the colour of each vertex."""
        if self.growth.potted and not self.growth.foliage:
            return leaf_sheets(self.growth.potted, self.growth, self._tints, linear(self.spec.species.bark["twig"]), self._sheets("leaves", level)).mesh()
        meshes, colors = [], []
        for part in self.growth.foliage:
            c, (pieces, shape) = self.colors, self._pieces(part.pieces, part.shape, level)
            each = (turned_colors(pieces, c.leaf, c.autumn, self.growth.autumn.turned, c.salt, TURNS) if self.growth.autumn
                    else leaf_colors(pieces, getattr(c, part.green)))
            meshes.append(leaf_mesh(pieces, shape))
            colors += [c for c in each for _ in range(shape.corners)]
        return joined(meshes), colors

    def flowers(self, level: int = 0) -> tuple[Mesh, list[Vec3]]:
        """The flower heads' mesh at a level of detail, a dome under the florets of each so that no gap shows, and the colour of each vertex; or
        a climber's bracts."""
        if self.growth.potted:
            return self._petals(level)
        one, two = map(linear, self.colors.flowers)
        if self.growth.climb:
            pieces, shape = self._pieces(self.growth.climb.bracts, "bracts", level)
            each = (scale(lerp(one, two, noise(leaf.base, 0.25, self.colors.salt)), 0.62 + 0.38 * leaf.tone) for leaf in pieces)
            return leaf_mesh(pieces, shape, "flowers"), [c for c in each for _ in range(shape.corners)]
        meshes, colors, detail = [], [], self._detail("flowers", level)
        for head in self.growth.heads:
            florets, shape = self._pieces(head.florets, "floret", level)
            own = noise(head.middle, 0.05, self.colors.salt)            # each head a shade of its own between the two
            dome = _dome(head, detail)
            meshes += [leaf_mesh(florets, shape, "flowers"), dome]
            for leaf in florets:
                share = min(1.0, max(0.0, own + 0.5 * (leaf.tone - 0.6)))
                colors += [tuple(min(1.0, (0.68 + 0.4 * leaf.tone) * c) for c in lerp(one, two, share))] * shape.corners
            colors += [tuple(0.42 * c for c in lerp(one, two, own))] * len(dome.verts)
        return joined(meshes), colors

    def _petals(self, level: int) -> tuple[Mesh, list[Vec3]]:
        sheets = self._sheets("flowers", level)
        for petal in self.growth.potted.petals:
            sheets.leaf(petal, self._tints)
        for disc in self.growth.potted.discs:
            dome = _dome(disc, sheets.detail)
            low, high = (scale(self._tints.skins["disc"][0], share) for share in (0.55, 1.0))
            sheets.add(dome, [low if k < 2 * _dome_sides(sheets.detail) else high for k in range(len(dome.verts))])
        return sheets.mesh()


def _dome_sides(detail: Detail) -> int:
    return max(DOME[1], detail.steps(DOME[0]))


def _dome(head: Head | Disc, detail: Detail) -> Mesh:
    """The closed inside of a flower head, or the middle of a daisy."""
    mesh = MeshBuilder()
    one = norm(cross(head.axis, (0.31, 0.95, 0.05)))
    two, sides = cross(head.axis, one), _dome_sides(detail)

    def ring(wide: float, high: float) -> list[int]:
        middle = add(head.middle, scale(head.axis, INNER * head.rise * high))
        return mesh.ring([add(middle, add(scale(one, INNER * head.radius * wide * math.cos(t)), scale(two, INNER * head.radius * wide * math.sin(t))))
                          for t in (2 * math.pi * s / sides for s in range(sides))])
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
    leaf, fresh = paint("green").pick(species.greens) if species.greens else "", getattr(species, "fresh", "")
    if isinstance(species, Climbing):
        autumn = paint("autumn colours").pick(species.autumn) if species.autumn else None
        flower = species.flowers and (spec.flower or paint("flower").pick(tuple(species.flowers)))
        if spec.season == "winter" and species.winter:
            leaf = _toward(leaf, species.winter, dull)
        return Plan(spec, growth, measure(growth), Colors(leaf, fresh, salt, autumn, flower, species.flowers[flower] if flower else None))
    if isinstance(species, Loose):
        flower = spec.flower or paint("flower").pick(tuple(species.flowers))
        shades = {"summer": species.flowers[flower], "autumn": species.faded, "winter": (species.dry, _toward(species.dry, "#5c4a36", 0.4))}
        colors = Colors(leaf, fresh, salt, paint("autumn colours").pick(species.autumn), flower, shades[spec.season])
        return Plan(spec, growth, measure(growth), colors)
    if isinstance(species, Potted):         # indoors, or evergreen: the same in every season
        skins = pick_skins(species, growth, leaf, paint)
        return Plan(spec, growth, measure(growth), Colors(skins[main_skin(growth.potted)][0] if skins else leaf, fresh, salt, skins=skins))
    if spec.season == "winter":
        leaf, fresh = (_toward(c, species.winter, dull) if c else c for c in (leaf, fresh))
    return Plan(spec, growth, measure(growth), Colors(leaf, fresh, salt))


def _toward(color: str, other: str, share: float) -> str:
    """A colour some of the way to another, both '#rrggbb'."""
    parts = ([int(c[k:k + 2], 16) for k in (1, 3, 5)] for c in (color, other))
    return "#" + "".join(f"{round(x):02x}" for x in lerp(*map(tuple, parts), share))


def measure(growth: Growth) -> Dims:
    """The plant's sizes, foliage and flowers included; none where nothing grew, which `plant_problem` refuses."""
    if growth.empty:
        return Dims(0.0, 0.0, 0.0)
    ends = [tuple(b + SHAPES[part.shape].reach * leaf.width * a for a, b in zip(leaf.along, leaf.base))
            for part in growth.foliage for leaf in part.pieces]
    ends += [add(head.middle, scale(head.axis, head.rise)) for head in growth.heads]
    ends += [floret.base for head in growth.heads for floret in head.florets]
    if growth.potted:
        ends += _large_ends(growth.potted)
    ends += [leaf.base for leaf in growth.climb.bracts] if growth.climb else []
    points = ends + [p for branch in growth.branches for p in branch.points]
    xs, ys, zs = zip(*points)
    if growth.climb:
        out = sorted(-p[1] for p in ends or points)
        return Dims(max(zs), max(xs) - min(xs), out[int(0.9 * (len(out) - 1))])
    hedge = growth.variants.form == "hedge"
    out = sorted(abs(p[1]) if hedge else math.hypot(p[0], p[1]) for p in ends or points)
    return Dims(max(zs), (max(xs) - min(xs) + max(ys) - min(ys)) / 2, out[int(0.9 * (len(out) - 1))], max(0.0, -min(zs)))


def _large_ends(potted) -> list[Vec3]:
    """Points of the large leaves and the flowers: their ribs, their sides and the ends of their stalks."""
    out = [p for frond in potted.fronds for p in frond.line] + [p for stalk in potted.stalks for p in stalk.points]
    for leaf in (*potted.leaves, *potted.petals):
        last = len(leaf.line) - 1
        out += leaf.line
        for k in (last // 3, last // 2, 2 * last // 3):
            side = scale(cross(norm(tuple(b - a for a, b in zip(leaf.line[k], leaf.line[k + 1]))), leaf.ups[k]), 0.45 * leaf.width)
            out += [add(leaf.line[k], side), add(leaf.line[k], scale(side, -1.0))]
    return out


def plan_to_dict(plan: Plan) -> dict:
    """Plain-data summary of a plant for the engine and the texture program (JSON)."""
    growth, outline, climb, potted = plan.growth, plan.growth.outline, plan.growth.climb, plan.growth.potted
    return {
        "version": PLAN_VERSION,
        "family": "plants",
        "spec": asdict(plan.spec),
        "kind": plan.spec.kind,
        "species": plan.spec.species.label,
        "season": plan.spec.season,
        "variants": asdict(growth.variants),
        "dimensions": {k: round(x, 3) for k, x in asdict(plan.dims).items() if potted or k != "below"},
        "outline": outline and {"length": round(2 * outline.half[0], 3), "width": round(2 * outline.half[1], 3),
                                "height": round(outline.top, 3),
                                "joins": [name for name, on in zip(("left", "right"), outline.joins) if on]},
        "wall": climb and {"width": climb.wall.width, "height": climb.wall.height, "openings": [list(box) for box in climb.wall.openings],
                           "ledges": [list(box) for box in climb.wall.ledges],
                           "cover": round(len(climb.taken) / climb.within, 3)},
        "opening": potted and {"shape": potted.opening.shape, "width": round(potted.opening.width, 5), "depth": round(potted.opening.depth, 5),
                               "in": "vase" if potted.opening.vase else "soil"},
        "stems": len(potted.stalks) if potted and potted.stalks else sum(branch.parent < 0 for branch in growth.branches) - len(potted.poles if potted else ()),
        "leaf_pieces": len(potted.leaves) + len(potted.fronds) if potted and not growth.foliage else sum(len(part.pieces) for part in growth.foliage),
        "flower_heads": len({petal.carrier for petal in potted.petals}) if potted else len(climb.bracts) if climb else len(growth.heads),
        "autumn": growth.autumn and {"turned": round(growth.autumn.turned, 2), "fallen": round(growth.autumn.fallen, 2)},
        "colors": {"leaves": plan.colors.leaf, "flowers": plan.colors.flower, "bark": dict(plan.spec.species.bark),
                   "skins": {name: list(shades) for name, shades in plan.colors.skins.items()}},
    }
