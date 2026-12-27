"""Table plan: turns a TableSpec into the table's parts, its colours, its places and the sidecar. Pure Python, no bpy.

Conventions: metres, Z up, the top's middle over the origin, it stands on z = 0, its long side to the front, -Y. Order of
work: the variants and the leading sizes (structure.py) -> the base (recipes/) -> the top on it (tops.py) -> colours ->
where the seats go (places.py) -> sidecar. The meshes are made on demand, and `color_seed` changes colours only.
"""
from dataclasses import asdict, dataclass
from functools import cached_property

from core.furniture.parts import Shape
from core.furniture.solids import joined, part_mesh
from core.furniture.styles import finish_colours
from core.furniture.weight import weight
from core.mesh import FULL, Detail, Mesh, Vec2, bounds

from .kinds import BASES, KINDS, Kind
from .places import Place, clear_width, knee_room, seats
from .recipes import RECIPES
from .spec import TableSpec
from .structure import Sizes, Variants, pick_variants, plan_sizes, seeded_by
from .tops import make_top, outline_of

PLAN_VERSION: int = 1
ROLES = ("frame", "top", "band", "feet")


@dataclass(frozen=True)
class Finish:
    """What an object is of, and its colour."""

    surface: str
    colour: str


@dataclass(frozen=True)
class Plan:
    spec: TableSpec
    variants: Variants
    sizes: Sizes
    parts: tuple[Shape, ...]
    finishes: dict[str, Finish]         # role -> finish

    @property
    def kind(self) -> Kind:
        return KINDS[self.spec.kind]

    @cached_property
    def solids(self) -> dict[str, list[Mesh]]:
        """Each part's closed meshes at full detail, by its name."""
        return {p.name: part_mesh(p) for p in self.parts}

    def meshes(self, detail: Detail = FULL) -> dict[str, Mesh]:
        """One mesh per role."""
        solids = self.solids if detail == FULL else {p.name: part_mesh(p, detail) for p in self.parts}
        return {role: joined([m for p in self.parts if p.role == role for m in solids[p.name]]) for role in self.finishes}

    @cached_property
    def size(self) -> tuple[float, float, float]:
        """Over all."""
        lo, hi = bounds([m for some in self.solids.values() for m in some])
        return tuple(b - a for a, b in zip(lo, hi))

    @cached_property
    def weight(self) -> tuple[float, float, float]:
        """(kg, x, y) of its centre of mass."""
        return weight(self.parts, self.solids, {role: f.surface for role, f in self.finishes.items()})

    @cached_property
    def outline(self) -> tuple[Vec2, ...]:
        """The top's, from above."""
        return outline_of(self.variants, self.sizes.width, self.sizes.depth, 0.0)

    @cached_property
    def places(self) -> tuple[Place, ...]:
        kind = self.kind
        return seats(self.parts, self.outline, self.variants.shape == "round", kind.sitter, int(kind.persons[1]))

    @cached_property
    def knee_room(self) -> float:
        return knee_room(self.parts, self.outline, self.places, self.kind.sitter)

    @property
    def arms_under(self) -> float:
        """The height of the highest arms that go under the top."""
        return self.knee_room - 0.01


def plan_table(spec: TableSpec) -> Plan:
    v, _ = pick_variants(spec)
    s, seeded = plan_sizes(spec, v), seeded_by(spec)
    base, on = RECIPES[BASES[v.base].recipe](v, s, seeded, KINDS[spec.kind].sitter)
    parts = tuple([*base, *make_top(v, s, seeded, on)])
    return Plan(spec, v, s, parts, finish(spec, v, parts))


def finish(spec: TableSpec, v: Variants, parts: tuple[Shape, ...]) -> dict[str, Finish]:
    """What each role is of, by its variants, and its colour, by `color_seed`: a chair's of the same style and place."""
    color_seed = spec.seed if spec.color_seed is None else spec.color_seed
    of = {"frame": v.frame, "top": v.surface, "band": v.band, "feet": "rubber"}
    there = [role for role in ROLES if any(p.role == role for p in parts)]
    painted = {surface: finish_colours(v.style, v.place, surface, color_seed)[0] for surface in dict.fromkeys(of[r] for r in there)}
    return {role: Finish(of[role], painted[of[role]]) for role in there}


def plan_to_dict(plan: Plan) -> dict:
    """Plain-data summary of a table for the engine and the texture program (JSON)."""
    v, s, sitter = plan.variants, plan.sizes, plan.kind.sitter
    clear = {name: clear_width(plan.parts, plan.outline, out, sitter) for name, out in (("width", (0.0, -1.0)), ("end_width", (1.0, 0.0)))}

    def spot(p: Vec2) -> list[float]:
        return [round(c, 3) + 0.0 for c in p]
    return {
        "version": PLAN_VERSION,
        "family": "tables",
        "spec": asdict(plan.spec),
        "kind": plan.spec.kind,
        "style": v.style,
        "place": v.place,
        "variants": asdict(v),
        "dimensions": {k: round(x, 3) for k, x in zip(("width", "depth", "height"), plan.size)},
        "top": {"shape": v.shape, "width": round(s.width, 3), "depth": round(s.depth, 3), "height": round(s.height, 3), "thickness": round(s.thick, 3)},
        "room_under": {"height": round(plan.knee_room, 3), **{k: None if x is None else round(x, 3) for k, x in clear.items()}},
        "seat": sitter.seat,
        "seat_height": list(sitter.seat_height),
        "arms_under": round(plan.arms_under, 3),
        "seats": len(plan.places),
        "places": [{"seat_front": spot(p.at(p.front)), "seat_front_with_arms": spot(p.at(p.arms)), "yaw_degrees": p.yaw} for p in plan.places],
        "folds": v.base == "folding",
        "weight_kg": round(plan.weight[0], 1),
        "materials": {role: {"surface": f.surface, "color": f.colour} for role, f in plan.finishes.items()},
    }
