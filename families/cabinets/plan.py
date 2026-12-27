"""Cabinet plan: turns a CabinetSpec into its parts, its colours, its doors, drawers and shelves, and the sidecar. Pure Python,
no bpy.

Conventions: metres, Z up, the middle of the case over the origin, it stands on z = 0, its front to -Y. Order of work: the
variants and the leading sizes (structure.py) -> the parts (recipes/) -> colours -> how it stands (standing.py) -> sidecar.
The meshes are made on demand, and `color_seed` changes colours only.
"""
from dataclasses import asdict, dataclass
from functools import cached_property

from core.furniture.parts import Shape
from core.furniture.solids import joined, part_mesh
from core.furniture.styles import finish_colours
from core.furniture.rules import feet
from core.furniture.weight import weight
from core.mesh import FULL, Detail, Mesh, bounds

from .boards import Assembly
from .kinds import KINDS, Kind
from .recipes import RECIPES
from .recipes.case import Made
from .spec import CabinetSpec
from .standing import SCOPE, drawers, hidden, tips
from .structure import Sizes, Variants, form_of, pick_variants, plan_sizes, seeded_by

PLAN_VERSION: int = 1
ROLES = ("frame", "body", "front", "panel", "top", "handle", "inside")
DARK = "#0d0b0a"                # what shows in the gaps round a front


@dataclass(frozen=True)
class Finish:
    """What an object is of, and its colour."""

    surface: str
    colour: str


@dataclass(frozen=True)
class Plan:
    spec: CabinetSpec
    variants: Variants
    sizes: Sizes
    parts: tuple[Shape, ...]
    made: Made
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
        """(kg, x, y) of its centre of mass, empty, with what is not built."""
        surfaces = {role: f.surface for role, f in self.finishes.items()}
        seen = [p for p in self.parts if p.role != "inside"]
        kg, x, y = weight(seen, self.solids, surfaces)
        d = self.sizes.depth / 2
        more = hidden(self.made.cells, self.made.fronts, self.made.inner, d - self.made.inner / 2)
        whole = kg + sum(m for m, _ in more)
        return whole, kg * x / whole, (kg * y + sum(m * at for m, at in more)) / whole

    def _kg(self, front) -> float:
        return weight(front.parts, self.solids, {role: f.surface for role, f in self.finishes.items()})[0]

    @cached_property
    def tipping(self) -> str | None:
        """What a piece that is tall enough for the standard tips over with, if anything does."""
        if self.size[2] < SCOPE:
            return None
        kg, _, y = self.weight
        made = self.made
        toe = min(p[1] for p in feet(self.solids))
        doors = [(f, self._kg(f)) for f in made.fronts if f.hinge != "none"]
        return tips(kg, y, toe, self.size[2], drawers(made.fronts, made.cells, made.inner, self._kg), doors)

    @property
    def fixed(self) -> bool:
        """Whether it is screwed to the wall behind it, as a tall piece that would tip is."""
        return self.tipping is not None


def plan_cabinet(spec: CabinetSpec) -> Plan:
    v = pick_variants(spec)
    s, seeded, form, asm = plan_sizes(spec, v), seeded_by(spec), form_of(spec, v), Assembly()
    made = RECIPES[form.recipe](asm, v, s, seeded, form)
    parts = tuple(asm.parts)
    return Plan(spec, v, s, parts, made, finish(spec, v, parts))


def finish(spec: CabinetSpec, v: Variants, parts: tuple[Shape, ...]) -> dict[str, Finish]:
    """What each role is of, by its variants, and its colour, by `color_seed`: a chair's and a table's of the same style."""
    color_seed = spec.seed if spec.color_seed is None else spec.color_seed
    glass = any(p.role == "panel" for p in parts) and v.front != "cane"
    of = {"frame": v.base_of, "body": v.body, "front": v.front_of, "panel": "glass" if glass else "cane", "top": v.top_of, "handle": v.handle_of}
    there = [role for role in ROLES if any(p.role == role for p in parts)]
    painted = {surface: finish_colours(v.style, "indoor", surface, color_seed)[0] for surface in dict.fromkeys(of[r] for r in there if r in of)}
    return {role: Finish("paint", DARK) if role == "inside" else Finish(of[role], painted[of[role]]) for role in there}


def plan_to_dict(plan: Plan) -> dict:
    """Plain-data summary of a cabinet for the engine and the texture program (JSON)."""
    v, made = plan.variants, plan.made

    def m(*values: float) -> list[float]:
        return [round(x, 3) + 0.0 for x in values]
    x0, x1, y0, y1 = made.top
    fronts = []
    for f in made.fronts:
        a, b, low, high = f.rect
        fronts.append({"name": f.name, "kind": "drawer" if f.drawer else "sliding door" if f.slides else "door", "front": f.look,
                       "x": m(a, b), "z": m(low, high), "y": round(f.y0, 3), "hinge": None if f.hinge == "none" else f.hinge,
                       "pulls": [m(*p) for p in f.pulls]})
    return {
        "version": PLAN_VERSION,
        "family": "cabinets",
        "spec": asdict(plan.spec),
        "kind": plan.spec.kind,
        "style": v.style,
        "variants": asdict(v),
        "dimensions": {k: round(x, 3) for k, x in zip(("width", "depth", "height"), plan.size)},
        "hangs": False,
        "fixed_to_wall": plan.fixed,
        "weight_kg": round(plan.weight[0], 1),
        "fronts": fronts,
        "shelves": [{"cell": h.cell, "x": m(h.x0, h.x1), "y": m(h.y0, h.y1), "z": round(h.z, 3), "width": round(h.x1 - h.x0, 3),
                     "depth": round(h.y1 - h.y0, 3), "clear_height": None if h.clear is None else round(h.clear, 3)} for h in made.shelves],
        "top": {"x": m(x0, x1), "y": m(y0, y1), "z": round(made.top_z, 3), "width": round(x1 - x0, 3), "depth": round(y1 - y0, 3)},
        "materials": {role: {"surface": f.surface, "color": f.colour} for role, f in plan.finishes.items()},
    }
