"""The plan of an office chair: its parts, measures, colours and sidecar. Pure Python, no bpy.

Conventions as in `../plan.py`: metres, Z up, on z = 0, facing -Y. The column's axis is the origin, and the middle of the seat is over it.
"""
import math
from dataclasses import asdict, dataclass
from functools import cached_property

from core.furniture.styles import finish_colours
from core.mesh import Mesh, bounds

from ..piece import Finish, Piece
from .recipes import office
from .spec import OfficeSpec
from .structure import OfficeSizes, OfficeVariants, pick, plan_sizes, seeded_by

PLAN_VERSION: int = 1
STANDS: tuple[str, ...] = ("frame", "column", "feet")           # the roles that stay when it turns


@dataclass(frozen=True)
class OfficeDims:
    width: float                    # over all
    depth: float
    height: float
    seat_height: float
    seat_width: float
    seat_depth: float               # from its front to the small of the back
    arm_height: float | None
    base_width: float               # across the circle its feet stand on
    footrest_height: float | None


@dataclass(frozen=True)
class OfficePlan(Piece):
    sizes: OfficeSizes
    lean_at: float

    def of(self, *names: str) -> list[Mesh]:
        return [m for name in names if name in self.solids for m in self.solids[name]]

    @cached_property
    def dims(self) -> OfficeDims:
        s, lo, hi = self.sizes, *bounds([m for some in self.solids.values() for m in some])
        seat, arms, ring = self.of("cushion", "seat"), self.of("arm left", "arm right"), self.of("foot ring")
        a, b = bounds(seat)
        return OfficeDims(hi[0] - lo[0], hi[1] - lo[1], hi[2], self.sitting[2], b[0] - a[0], self.lean_at - a[1], bounds(arms)[1][2] if arms else None,
                          2 * s.reach, bounds(ring)[1][2] if ring else None)

    @cached_property
    def sitting(self) -> tuple[float, float, float]:
        """The middle of the seat, on its top."""
        over = [p for p in self.parts if p.name in ("cushion", "seat panel", "seat", "pad")]
        return 0.0, 0.0, max(p.origin[2] + p.faces_at(-p.origin[0], -p.origin[1])[1] for p in over)

    @property
    def seat_range(self) -> tuple[float, float]:
        z, half = self.sitting[2], self.sizes.travel / 2
        return z - half, z + half

    @property
    def turning(self) -> list[str]:
        """The objects that turn, with their pivot on the axis."""
        return [role.capitalize() for role in self.finishes if role not in STANDS]


def plan_office(spec: OfficeSpec) -> OfficePlan:
    variants = pick(spec)
    sizes = plan_sizes(spec, variants)
    made = office(variants, sizes, seeded_by(spec))
    return OfficePlan(spec, variants, made.parts, finish(spec, variants, made.parts), sizes, made.lean_at)


def finish(spec: OfficeSpec, v: OfficeVariants, parts: tuple) -> dict[str, Finish]:
    """What each role is of, and its colours, by `color_seed`: as every piece of furniture of its style is coloured."""
    color_seed = spec.seed if spec.color_seed is None else spec.color_seed
    of = {"frame": v.frame, "column": "steel" if v.frame == "steel" else "metal", "feet": "plastic" if v.feet == "castors" else "rubber", "swivel": v.shell, "seat": "wood",
          "cushion": v.cover, "back": "mesh", "pad": v.cover if v.type == "executive" and v.cover == "leather" else "plastic"}
    there = [role for role in of if any(p.role == role for p in parts)]
    painted = {surface: finish_colours(v.style, v.place, surface, color_seed) for surface in dict.fromkeys(of[r] for r in there)}
    return {role: Finish(of[role], (painted[of[role]][0], painted[of[role]][1 if v.piping == "contrast" and role == "cushion" else 0])) for role in there}


def plan_to_dict(plan: OfficePlan) -> dict:
    """Plain-data summary for the engine and the texture program (JSON)."""
    v = plan.variants
    return {
        "version": PLAN_VERSION,
        "family": "seats",
        "spec": asdict(plan.spec),
        "kind": plan.spec.kind,
        "style": v.style,
        "place": v.place,
        "variants": asdict(v),
        "dimensions": {k: None if x is None else round(x, 3) for k, x in asdict(plan.dims).items()},
        "seat_height_range": [round(z, 3) for z in plan.seat_range],
        "back_angle_degrees": round(math.degrees(plan.sizes.lean), 1),
        "persons": 1,
        "sit_at": [[round(c, 3) for c in plan.sitting]],
        "swivels": True,
        "turns": plan.turning,
        "rolls": v.feet == "castors",
        "weight_kg": round(plan.weight[0], 1),
        "materials": plan.materials,
    }
