"""The plan of an office chair: its parts, measures, colours and sidecar. Pure Python, no bpy.

Conventions as in `../plan.py`: metres, Z up, on z = 0, facing -Y. The column's axis is the origin, and the middle of the seat is over it.
"""
import math
from dataclasses import asdict, dataclass
from functools import cached_property

from core.furniture.styles import finish_colours
from core.mesh import Mesh, bounds, lerp

from ..piece import Finish, Piece
from .backs import SMALL
from .kinds import BODIES
from .recipes import office
from .spec import OfficeSpec
from .structure import OfficeSizes, OfficeVariants, pick, plan_sizes, seeded_by

PLAN_VERSION: int = 1
STANDS: tuple[str, ...] = ("frame", "column", "ring", "feet")       # the roles that stay when the seat turns, goes up or goes down


@dataclass(frozen=True)
class OfficeDims:
    width: float                    # over all
    depth: float
    height: float
    seat_height: float
    seat_width: float
    seat_depth: float               # from its front to the small of the back, in the middle of both
    arm_height: float | None
    base_width: float               # across the circle its feet stand on
    footrest_height: float | None


@dataclass(frozen=True)
class OfficePlan(Piece):
    sizes: OfficeSizes
    back: tuple[str, ...]           # the parts one leans on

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
        """The middle of the seat, on its top as it is drawn: a crease of the cloth may be finer than its mesh."""
        return 0.0, 0.0, max(_over_axis(m) for m in self.of("cushion", "seat panel", "seat", "pad"))

    @cached_property
    def lean_at(self) -> float:
        """The y of the back's front at the small of one's back, as it is drawn: the foremost of it within 5 cm of its middle, 16 to 20 cm over the seat."""
        z = self.sitting[2] + SMALL
        return min(p[1] for m in self.of(*self.back) for p in _in_box(m, ((0, -0.05, 0.05), (2, z - 0.02, z + 0.02))))

    @property
    def seat_range(self) -> tuple[float, float]:
        z, half = self.sitting[2], self.sizes.travel / 2
        return z - half, z + half

    @property
    def moving(self) -> list[str]:
        """The objects that turn, with their pivot on the axis, and go up and down with the seat."""
        return [role.capitalize() for role in self.finishes if role not in STANDS]


def _in_box(mesh: Mesh, sides: tuple[tuple[int, float, float], ...]) -> list[tuple[float, float, float]]:
    """The corners of what of a mesh's surface is between two planes of each axis of `sides`."""
    out = []
    for f in mesh.faces:
        for i, j in zip(f[1:-1], f[2:]):
            piece = [mesh.verts[k] for k in (f[0], i, j)]
            for axis, *planes in sides:
                for plane, way in zip(planes, (1, -1)):
                    kept = []
                    for p, q in zip(piece, (*piece[1:], *piece[:1])):
                        a, b = way * (p[axis] - plane), way * (q[axis] - plane)
                        if a >= 0:
                            kept.append(p)
                        if a * b < 0:
                            kept.append(lerp(p, q, a / (a - b)))
                    piece = kept
            out += piece
    return out


def _over_axis(mesh: Mesh) -> float:
    """How high a mesh reaches on the column's axis."""
    best = 0.0
    for f in mesh.faces:
        a = mesh.verts[f[0]]
        for b, c in ((mesh.verts[i], mesh.verts[j]) for i, j in zip(f[1:-1], f[2:])):
            # the axis is in a triangle where it is on one side of all three of its edges, seen from above
            one, two, three = (p[0] * q[1] - q[0] * p[1] for p, q in ((b, c), (c, a), (a, b)))
            if min(one, two, three) >= 0.0 and one + two + three > 1e-15:
                best = max(best, (one * a[2] + two * b[2] + three * c[2]) / (one + two + three))
    return best


def plan_office(spec: OfficeSpec) -> OfficePlan:
    variants = pick(spec)
    sizes = plan_sizes(spec, variants)
    made = office(variants, sizes, seeded_by(spec))
    return OfficePlan(spec, variants, made.parts, finish(spec, variants, made.parts), sizes, made.back)


def finish(spec: OfficeSpec, v: OfficeVariants, parts: tuple) -> dict[str, Finish]:
    """What each role is of, and its colours, by `color_seed`: as every piece of furniture of its style is coloured."""
    color_seed = spec.seed if spec.color_seed is None else spec.color_seed
    body = BODIES[v.type]
    bare = "metal" if "metal" in (v.frame, body.works) else "steel"
    of = {"frame": v.frame, "column": "plastic" if v.shroud else bare, "ring": bare, "feet": "plastic" if v.feet == "castors" else "rubber", "rod": bare, "works": body.works,
          "swivel": v.shell, "shell": v.board, "seat": "wood", "cushion": v.cover, "back": "mesh",
          "pad": v.cover if body.covered_arms and v.cover == "leather" else "plastic"}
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
        "turns": plan.moving,
        "rises": plan.moving,
        "rolls": v.feet == "castors",
        "weight_kg": round(plan.weight[0], 1),
        "materials": plan.materials,
    }
