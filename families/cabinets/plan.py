"""Cabinet plan: turns a CabinetSpec into its parts, its colours, its doors, drawers and shelves, and the sidecar. Pure Python,
no bpy.

Conventions: metres, Z up, the middle of the case over the origin, it stands on z = 0, its front to -Y. A kitchen's origin is on the floor
against the wall, y = 0, under the middle of its run. Order of work: the
variants and the leading sizes (structure.py) -> the parts (recipes/) -> colours -> how it stands (standing.py) -> sidecar.
The meshes are made on demand, and `color_seed` changes colours only.
"""
import math
from dataclasses import asdict, dataclass, replace
from functools import cached_property

from core.furniture.boards import Assembly, Shelf
from core.furniture.parts import Shape
from core.furniture.rules import feet
from core.furniture.solids import part_mesh, role_meshes
from core.furniture.weight import weight
from core.mesh import Mesh, bounds
from core.rules import FLOOR, WALL, Side

from .finishes import colours_of
from .fittings import label_and_lock
from .kinds import KINDS, Kind
from .recipes import RECIPES
from .recipes.case import Made, RunMade
from .runs import CHOSEN, Run
from .spec import RUN_OPTIONS, CabinetSpec
from .standing import SCOPE, drawers, hidden, tips
from .structure import Sizes, Variants, form_of, pick_variants, plan_sizes, seeded_by

PLAN_VERSION: int = 1
HARD: float = math.radians(50)  # an edge that turns more than this is shaded hard
ROLES = ("frame", "body", "front", "panel", "top", "handle", "inside", "upper", "sink", "tap", "label", "feet")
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

    @property
    def side(self) -> Side:
        """What it is placed against: the wall units of a kitchen alone hang on theirs."""
        return WALL if self.made.run and self.variants.base == "wall" else FLOOR

    @cached_property
    def solids(self) -> dict[str, list[Mesh]]:
        """Each part's closed meshes at full detail, by its name."""
        return {p.name: part_mesh(p) for p in self.parts}

    def hard(self, role: str) -> float:
        """An edge of a role's mesh that turns more than this is shaded hard."""
        return HARD

    def meshes(self, level: int = 0) -> dict[str, Mesh]:
        """One mesh per role at a level of detail."""
        return role_meshes(self.parts, self.solids, self.finishes, level, self.hard)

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
        more = hidden(self.made.cells, self.made.fronts, self.made.depths)
        whole = kg + sum(m for m, _ in more)
        return whole, kg * x / whole, (kg * y + sum(m * at for m, at in more)) / whole

    def _kg(self, front) -> float:
        return weight(front.parts, self.solids, {role: f.surface for role, f in self.finishes.items()})[0]

    @cached_property
    def tipping(self) -> str | None:
        """What a piece that is tall enough for the standard tips over with, if anything does."""
        if self.size[2] < SCOPE or self.made.run:
            return None
        kg, _, y = self.weight
        made = self.made
        toe = min(p[1] for p in feet(self.solids))
        doors = [(f, self._kg(f)) for f in made.fronts if f.hinge != "none"]
        return tips(kg, y, toe, self.size[2], drawers(made.fronts, made.cells, made.depths, self._kg, self.kind.load), doors, self.kind.one_out)

    @property
    def fixed(self) -> bool:
        """Whether it is screwed to the wall behind it, as a kitchen is, and a tall piece that would tip."""
        return self.made.run is not None or self.tipping is not None


def plan_cabinet(spec: CabinetSpec) -> Plan:
    v = pick_variants(spec)
    s, seeded, form, asm = plan_sizes(spec, v), seeded_by(spec), form_of(spec, v), Assembly()
    made = RECIPES[form.recipe](asm, v, s, seeded, form)
    if KINDS[spec.kind].labelled:
        label_and_lock(asm, made.fronts, seeded)
    parts = tuple(asm.parts)
    return Plan(spec, v, s, parts, made, finish(spec, v, parts))


def finish(spec: CabinetSpec, v: Variants, parts: tuple[Shape, ...]) -> dict[str, Finish]:
    """What each role is of, by its variants, and its colour, by `color_seed`: a chair's and a table's of the same style."""
    color_seed = spec.seed if spec.color_seed is None else spec.color_seed
    glass = any(p.role == "panel" for p in parts) and v.front != "cane"
    of = {"frame": v.base_of, "body": v.body, "front": v.front_of, "panel": "glass" if glass else "cane", "top": v.top_of, "handle": "steel" if v.handle_of == "none" else v.handle_of,       # an office's has a lock at least
          "upper": v.front_of if v.upper_of == "second" else v.upper_of, "label": "card", "feet": "rubber"}
    if v.run:
        of |= {"sink": "ceramic" if v.run.sink == "apron" else "steel", "tap": v.handle_of if v.handle_of in ("steel", "brass") else "steel"}
    there = [role for role in ROLES if any(p.role == role for p in parts)]
    painted = colours_of(v.style, dict.fromkeys(of[r] for r in there if r in of), color_seed)
    out = {role: Finish("paint", DARK) if role == "inside" else Finish(of[role], painted[of[role]][0]) for role in there}
    if v.upper_of == "second" and "upper" in out:
        out["upper"] = replace(out["upper"], colour=painted[v.front_of][1])
    return out


def plan_to_dict(plan: Plan) -> dict:
    """Plain-data summary of a cabinet for the engine and the texture program (JSON)."""
    v, made = plan.variants, plan.made

    x0, x1, y0, y1 = made.top
    fronts, blank = [], {c.name for c in made.cells if c.what == "blank"}
    for f in made.fronts:
        if f.cell in blank:             # it does not open
            continue
        a, b, low, high = f.rect
        fronts.append({"name": f.name, "kind": "drawer" if f.drawer else "sliding door" if f.slides else "door", "front": f.look,
                       "x": _m(a, b), "z": _m(low, high), "y": round(f.y0, 3), "hinge": None if f.hinge == "none" else f.hinge,
                       "pulls": [_m(*p) for p in f.pulls]})
    variants = {k: x for k, x in asdict(v).items() if k not in ("run", "upper_of")}
    spec = {k: x for k, x in asdict(plan.spec).items() if plan.kind.run or k not in RUN_OPTIONS}
    if v.run:
        variants |= {"upper_of": v.upper_of, **{name: getattr(v.run, name) for name in CHOSEN}}
    return {
        "version": PLAN_VERSION,
        "family": "cabinets",
        "spec": spec,
        "kind": plan.spec.kind,
        "style": v.style,
        "variants": variants,
        "dimensions": {k: round(x, 3) for k, x in zip(("width", "depth", "height"), plan.size)},
        "hangs": plan.side is WALL,
        "fixed_to_wall": plan.fixed,
        "weight_kg": round(plan.weight[0], 1),
        "fronts": fronts,
        "shelves": [_surface(h) for h in made.shelves],
        "top": {"x": _m(x0, x1), "y": _m(y0, y1), "z": round(made.top_z, 3), "width": round(x1 - x0, 3), "depth": round(y1 - y0, 3)},
        "materials": {role: {"surface": f.surface, "color": f.colour} for role, f in plan.finishes.items()},
        **(_run_to_dict(v.run, made.run) if made.run else {}),
    }


def _m(*values: float) -> list[float]:
    return [round(x, 3) + 0.0 for x in values]


def _surface(h: Shelf) -> dict:
    return {"cell": h.cell, "x": _m(h.x0, h.x1), "y": _m(h.y0, h.y1), "z": round(h.z, 3), "width": round(h.x1 - h.x0, 3),
            "depth": round(h.y1 - h.y0, 3), "clear_height": None if h.clear is None else round(h.clear, 3)}


def _run_to_dict(run: Run, made: RunMade) -> dict:
    """What a kitchen has besides: how long its run is, the room left for what is not built here, and its sink."""
    sink = made.sink and {"rim": round(made.sink.rim, 3), "bowls": [{k: x for k, x in _surface(b).items() if k not in ("cell", "clear_height")} for b in made.sink.bowls],
                          "tap": _m(*made.sink.tap), "outlet": _m(*made.sink.outlet)}
    gaps = [{"what": g.what, "x": _m(*g.x), "y": _m(*g.y), "z": [round(g.z[0], 3), None if g.z[1] is None else round(g.z[1], 3)], "width": round(g.x[1] - g.x[0], 3),
             "depth": round(g.y[1] - g.y[0], 3), "height": None if g.z[1] is None else round(g.z[1] - g.z[0], 3)} for g in made.gaps]
    return {"length": round(run.length, 3), "gaps": gaps, "sink": sink}
