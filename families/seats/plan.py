"""Seat plan: turns a SeatSpec into the seat's parts, its colours and the sidecar. Pure Python, no bpy.

Conventions: metres, Z up, the seat's middle over the origin, it stands on z = 0 and faces -Y. Order of work: the
variants and the leading sizes (structure.py) -> the parts and what holds each (recipes/) -> colours -> sidecar. The
meshes are made on demand (solids.py), and `color_seed` changes colours only.
"""
from dataclasses import asdict, dataclass
from functools import cached_property

from core.furniture.parts import Bar, Shape
from core.furniture.solids import joined, part_mesh
from core.furniture.stacking import stack_step
from core.furniture.styles import finish_colours
from core.furniture.weight import weight
from core.mesh import FULL, Detail, Mesh, bounds

from .recipes import RECIPES
from .spec import SeatSpec
from .structure import Sizes, Variants, pick_variants, plan_sizes, seeded_by, solid_back

PLAN_VERSION: int = 1
RIMS = ("ring", "cross front", "cross rear")     # what goes round a woven seat, and is sat on with it
PERSON = 80.0           # who sits on it, kg


@dataclass(frozen=True)
class Dims:
    width: float                # over all
    depth: float
    height: float
    seat_height: float
    seat_width: float
    seat_depth: float
    arm_height: float | None    # of the arms' top over the floor
    leg_thickness: float


@dataclass(frozen=True)
class Finish:
    """What an object is of, and its colours: the second is of a two-coloured weave."""

    surface: str
    colours: tuple[str, str]


@dataclass(frozen=True)
class Plan:
    spec: SeatSpec
    variants: Variants
    sizes: Sizes
    parts: tuple[Shape, ...]
    finishes: dict[str, Finish]         # role -> finish

    @cached_property
    def solids(self) -> dict[str, list[Mesh]]:
        """Each part's closed meshes at full detail, by its name."""
        return {p.name: part_mesh(p) for p in self.parts}

    def meshes(self, detail: Detail = FULL) -> dict[str, Mesh]:
        """One mesh per role, its faces' roles the zones that `finishes` paints."""
        solids = self.solids if detail == FULL else {p.name: part_mesh(p, detail) for p in self.parts}
        return {role: joined([m for p in self.parts if p.role == role for m in solids[p.name]]) for role in self.finishes}

    @cached_property
    def dims(self) -> Dims:
        lo, hi = bounds([m for some in self.solids.values() for m in some])
        top = [p for p in self.parts if p.name in ("pad", "seat", *RIMS) or p.name.startswith("seat slat")]
        wide = bounds([m for p in top for m in self.solids[p.name]])
        if any(p.name == "pad" for p in top):
            top = [p for p in top if p.name == "pad"]
        a, b = wide[0], (*wide[1][:2], bounds([m for p in top for m in self.solids[p.name]])[1][2])
        arms = [m for p in self.parts if p.name in ("arm left", "arm right") for m in self.solids[p.name]]
        return Dims(hi[0] - lo[0], hi[1] - lo[1], hi[2], b[2], b[0] - a[0], b[1] - a[1],
                    bounds(arms)[1][2] if arms else None, self.leg_thickness)

    @property
    def leg_thickness(self) -> float:
        legs = [p.width for p in self.parts if isinstance(p, Bar) and is_leg(p)]
        column = [p.width * min(p.sizes) for p in self.parts if p.name == "column"]
        return max(legs or column)

    @cached_property
    def weight(self) -> tuple[float, float, float]:
        """(kg, x, y) of its centre of mass."""
        return weight(self.parts, self.solids, {role: f.surface for role, f in self.finishes.items()})

    @property
    def sat_on(self) -> tuple[tuple[float, float], ...]:
        """Where a person's weight falls: upright, leaning back, and to either side."""
        d, w = self.sizes.depth, self.sizes.width
        return (0.0, 0.0), (0.0, 0.26 * d), (0.0, -0.18 * d), (0.2 * w, 0.0), (-0.2 * w, 0.0)

    @cached_property
    def stack(self) -> tuple[float, float] | None:
        return stack_step(self.parts) if self.variants.build == "tube" else None


def stands(p: Bar) -> bool:
    """Whether an end of it is a foot on the floor."""
    return any(p.path[0 if end == "first" else -1][2] == 0.0 for end in p.level)


def is_leg(p: Bar) -> bool:
    return stands(p) and p.role == "frame" and p.name != "column" or p.name.startswith("side ")


def plan_seat(spec: SeatSpec) -> Plan:
    variants, design = pick_variants(spec)
    sizes = plan_sizes(spec, variants, design)
    parts = tuple(RECIPES[variants.build](variants, sizes, seeded_by(spec)))
    return Plan(spec, variants, sizes, parts, finish(spec, variants, parts))


def finish(spec: SeatSpec, v: Variants, parts: tuple[Shape, ...]) -> dict[str, Finish]:
    """What each role of the seat is of, by its variants, and its colours, by `color_seed`. Parts of one surface match."""
    color_seed = spec.seed if spec.color_seed is None else spec.color_seed
    woven = {"woven": "cane" if v.place == "indoor" else "wicker", "rush": "cord"}
    of = {"frame": v.frame, "seat": woven.get(v.seat, v.top), "back": woven["woven"] if v.back == "woven" else v.frame,
          "pad": v.pad, "feet": "rubber"}
    if solid_back(v.build, v.frame, v.back):
        of["back"] = v.top
    there = [role for role in of if any(p.role == role for p in parts)]
    painted = {surface: finish_colours(v.style, v.place, surface, color_seed) for surface in dict.fromkeys(of[r] for r in there)}
    return {role: Finish(of[role], painted[of[role]]) for role in there}


def plan_to_dict(plan: Plan) -> dict:
    """Plain-data summary of a seat for the engine and the texture program (JSON)."""
    d, v = plan.dims, plan.variants
    return {
        "version": PLAN_VERSION,
        "family": "seats",
        "spec": asdict(plan.spec),
        "kind": plan.spec.kind,
        "style": v.style,
        "place": v.place,
        "variants": asdict(v),
        "dimensions": {k: None if x is None else round(x, 3) for k, x in asdict(d).items()},
        "back_angle_degrees": round(plan.sizes.lean * 57.29578, 1),
        "folds": v.build == "folding",
        "stacks": plan.stack is not None,
        "stack_step": None if plan.stack is None else [0.0, *(round(x, 3) for x in plan.stack[::-1])],
        "weight_kg": round(plan.weight[0], 1),
        "materials": {role: {"surface": f.surface, "color": f.colours[0],
                             **({"second_color": f.colours[1]} if _two(plan, role) else {})}
                      for role, f in plan.finishes.items()},
    }


def _two(plan: Plan, role: str) -> bool:
    return any(p.role == role and getattr(p, "checks", 0) for p in plan.parts)

