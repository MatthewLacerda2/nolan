"""Palm plan: turns a PalmSpec into the trunk, the fronds, the fruit, the colours and the sidecar. Pure Python, no bpy.

Conventions: metres, Z up, the trunk's foot at the origin on z = 0. Order of work: the choices and the trunk's line
(structure.py) -> the fronds (crown.py) -> the bark (trunk.py) and the fruit (fruit.py) -> colours -> sidecar. The meshes are
made on demand, and `color_seed` changes colours only.
"""
from dataclasses import asdict, dataclass
from functools import cached_property

from core.levels import detail_at
from core.mesh import FULL, Detail, Mesh, Vec3, lerp
from core.rules import box_of
from core.vegetation.frond import KITE, Foliage, Tint
from core.vegetation.paint import linear

from .crown import Frond, plan_crown, skirt_of
from .fruit import Bunch, clad, dates_of, nut_mesh, plan_fruit
from .kinds import Feather
from .spec import PalmSpec
from .structure import Stem, Variants, paint_of, pick_variants, plan_stem, seeded_by
from .trunk import Bark, plan_bark, trunk_mesh

PLAN_VERSION: int = 1


@dataclass(frozen=True)
class Dims:
    height: float
    trunk_height: float         # to where the newest frond leaves
    trunk_diameter: float       # at breast height, 1.3 m
    crown_width: float          # the mean of its widths along X and Y
    crown_base: float           # the clear height: nothing but the trunk is under it


@dataclass(frozen=True)
class Colors:
    green: str
    rib: str
    fruit: tuple[str, str] | None
    yellow: float               # how far the old fronds have turned, 0 to 1


@dataclass(frozen=True)
class Plan:
    spec: PalmSpec
    variants: Variants
    stem: Stem
    fronds: tuple[Frond, ...]
    bark: Bark
    bunches: tuple[Bunch, ...]
    colors: Colors

    @property
    def leaves(self) -> tuple[Frond, ...]:
        """What the family's build asks any tree for: whether it bears leaves."""
        return self.fronds

    def wood(self, level: int = 0) -> tuple[Mesh, list[Vec3], None]:
        """The trunk's mesh at a level of detail and the colour of each of its vertices; all its normals are the faces'."""
        return (*(self._trunk(level, detail_at(level, _extent(self._full_trunk[0]))) if level else self._full_trunk), None)

    def foliage(self, level: int = 0) -> tuple[Mesh, list[Vec3]]:
        """The mesh of the fronds and the fruit at a level of detail, and the colour of each vertex."""
        return self._foliage(Foliage(detail_at(level, _extent(self._full_crown[0])), level)) if level else self._full_crown

    @cached_property
    def _full_trunk(self) -> tuple[Mesh, list[Vec3]]:
        return self._trunk()

    @cached_property
    def _full_crown(self) -> tuple[Mesh, list[Vec3]]:
        return self._foliage(Foliage())

    def _trunk(self, level: int = 0, detail: Detail = FULL) -> tuple[Mesh, list[Vec3]]:
        return trunk_mesh(self.stem, self.spec.species, self.bark, level, detail)

    def _foliage(self, out: Foliage) -> tuple[Mesh, list[Vec3]]:
        leaf = self.spec.species.leaf
        for frond in self.fronds:
            stalk, blade = self._tints(frond)
            out.rib(frond.rib, stalk)
            if isinstance(leaf, Feather):
                out.blades(frond.blades, leaf.cuts, leaf.fold, blade)
            else:
                out.fan(frond.fan, blade)
        for bunch in self.bunches:
            color = lerp(*map(linear, self.colors.fruit), bunch.ripe)
            rib = linear(self.colors.rib)
            out.rib(bunch.stalk, (rib, color if bunch.strands else rib))
            for j, nut in enumerate(bunch.nuts):
                out.add(nut_mesh(nut, out.level), tuple((0.8 + 0.25 * (j * 0.618 % 1.0)) * c for c in color))
            for strand in bunch.strands:
                if out.level:
                    out.blade(clad(strand), 1 if out.level == 1 else KITE, 0.0, (color, color))
                    continue
                out.blade(strand, 2, 0.0, (color, color))
                for date in dates_of(strand):
                    out.add(date, color)
        return out.mesh()

    def _tints(self, frond: Frond) -> tuple[Tint, Tint]:
        """The colours of a frond's rib and of its blades, each from the foot to the tip: the newest the palest, the oldest
        yellowing from the tips."""
        green, rib = linear(self.colors.green), linear(self.colors.rib)
        dry = tuple(map(linear, self.spec.species.dry))
        if frond.dead:
            shade = 0.6 + 0.5 * frond.tone
            brown = tuple(tuple(shade * c for c in one) for one in dry)
            return (brown[0], brown[1]), brown
        shade = 0.78 + 0.3 * frond.tone + 0.35 * max(0.0, 1.0 - 4 * frond.age)
        own = tuple(shade * c for c in green)
        old = max(0.0, frond.age - 0.6) / 0.4 * self.colors.yellow
        own = lerp(own, rib, 0.55 * old * frond.tone)
        tip = lerp(own, dry[1], 0.12 + 0.55 * old)
        return (rib, own), (tuple(0.72 * c for c in own), tip)

    @cached_property
    def dims(self) -> Dims:
        verts = self.foliage()[0].verts
        xs, ys, zs = zip(*verts)
        return Dims(max(zs), self.stem.top[2], self.stem.breast, (max(xs) - min(xs) + max(ys) - min(ys)) / 2, min(zs))


def _extent(mesh: Mesh) -> float:
    """The largest extent of an object, m: rusty shows the trunk and the crown each by its own size on the screen."""
    return max(b - a for a, b in zip(*box_of(mesh.verts)))


def plan_palm(spec: PalmSpec) -> Plan:
    variants, species, seeded = pick_variants(spec), spec.species, seeded_by(spec)
    stem = plan_stem(spec, variants)
    skirt = skirt_of(variants, stem, seeded)
    fronds = plan_crown(spec, variants, stem, skirt)
    paint = paint_of(spec)
    colors = Colors(paint("green").pick(species.greens), paint("rib colour").pick(species.ribs),
                    paint("fruit colour").pick(species.fruit.colours) if species.fruit else None, paint("yellowing").draw((0.15, 1.0)))
    return Plan(spec, variants, stem, fronds, plan_bark(variants, stem, species, skirt, seeded),
                plan_fruit(variants, stem, fronds, species, seeded), colors)


def plan_to_dict(plan: Plan) -> dict:
    """Plain-data summary of a palm for the engine and the texture program (JSON)."""
    living = [f for f in plan.fronds if not f.dead]
    species = plan.spec.species
    return {
        "version": PLAN_VERSION,
        "family": "trees",
        "spec": asdict(plan.spec),
        "kind": plan.spec.kind,
        "species": species.label,
        "variants": asdict(plan.variants),
        "dimensions": {k: round(x, 3) for k, x in asdict(plan.dims).items()},
        "lean_degrees": round(plan.stem.lean, 2),
        "crown_center": [round(x, 3) for x in plan.stem.top],
        "leaves": len(living),
        "dead_leaves": len(plan.fronds) - len(living),
        "autumn": None,
        "fruit": {"bunches": len(plan.bunches), "nuts": sum(len(b.nuts) for b in plan.bunches)} if plan.bunches else None,
        "colors": {"leaves": plan.colors.green, "ribs": plan.colors.rib, "fruit": plan.colors.fruit and list(plan.colors.fruit),
                   "bark": dict(species.bark)},
    }
