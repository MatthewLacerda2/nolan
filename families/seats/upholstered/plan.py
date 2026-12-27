"""The plan of a sofa or an armchair: its parts, measures, colours and sidecar. Pure Python, no bpy.

Conventions as in `../plan.py`: metres, Z up, the middle of the seat over the origin (of its long run, for one that turns a corner),
on z = 0, facing -Y.
"""
import math
from dataclasses import asdict, dataclass
from functools import cached_property

from core.furniture.parts import Shape
from core.furniture.styles import finish_colours
from core.mesh import bounds

from ..piece import Finish, Piece
from .frames import framed
from .recipes import Lean, Place, padded, placed_at, tub
from .spec import SofaSpec
from .structure import SoftSizes, SoftVariants, pick, plan_sizes, seeded_by

PLAN_VERSION: int = 1
RECIPES = {"padded": padded, "tub": tub, "framed": framed}
LARGEST = 0.60          # a throw pillow's side at most, m
SMALLEST = 0.36         # and the smallest that is sold
SEAM = 0.004            # between two cushions, m


@dataclass(frozen=True)
class SoftDims:
    width: float                # over all
    depth: float
    height: float
    seat_height: float
    seat_width: float           # between the arms, for them all; of the long run of a corner sofa
    seat_depth: float
    arm_height: float | None


@dataclass(frozen=True)
class SofaPlan(Piece):
    sizes: SoftSizes
    places: tuple[Place, ...]
    leans: tuple[Lean, ...]

    def top_at(self, x: float, y: float) -> float:
        """The height of the seat's cushions over a place."""
        best = -1.0
        for p in self.parts:
            if p.role == "cushion" and p.name.replace("return ", "").startswith("cushion"):
                d = (x - p.origin[0], y - p.origin[1])
                u, w = (d[0] * a[0] + d[1] * a[1] for a in (p.x, p.y))
                if abs(u) <= p.half[0] + SEAM and abs(w) <= p.half[1]:
                    best = max(best, p.origin[2] + p.faces_at(u, w)[1])
        return best

    @cached_property
    def dims(self) -> SoftDims:
        lo, hi = bounds([m for some in self.solids.values() for m in some])
        s, sit = self.sizes, [z for _, _, z in self.sitting]
        straight = [place for place in self.places if place.quarter == 0]
        arms = [m for p in self.parts if p.name.replace("return ", "").startswith("arm ") and "post" not in p.name for m in self.solids[p.name]]
        high = bounds(arms)[1][2] if arms else s.arm if self.variants.arms == "shell" else None
        return SoftDims(hi[0] - lo[0], hi[1] - lo[1], hi[2], max(sit), len(straight) * s.share, s.depth, high)

    @property
    def sitting(self) -> tuple[tuple[float, float, float], ...]:
        """The middle of each person's share of the seat, on its top."""
        return tuple((*place.at, self._under(place)) for place in self.places)

    def _under(self, place: Place) -> float:
        """How high someone sits, who may sit where two cushions meet: on the higher side of that."""
        ways = [placed_at((dx, 0.0), place.quarter, (*place.at, 0.0)) for dx in (-0.08, 0.0, 0.08)]
        return max(self.top_at(*p) for p in ways)

    @cached_property
    def pillows(self) -> tuple[dict, ...]:
        """Where a throw pillow can lean: where the plane it leans on meets the seat, which is a leaning pillow's origin."""
        out = []
        for spot in self.leans:
            (y0, z0), t = spot.foot, math.tan(spot.lean)
            y = y0
            for _ in range(4):          # the seat falls to its rear edge, so it is felt under the pillow's middle
                z = max(self.top_at(*placed_at((spot.x + dx, y - 0.075), spot.quarter, spot.shift)) for dx in (-0.1, 0.0, 0.1))
                y = y0 + (z - z0) * t
            each = min((abs(a.x - b.x) for a in self.leans for b in self.leans if a is not b and a.quarter == b.quarter), default=9.0)
            side = self.sizes.share if len(self.places) == 1 else 0.6
            size = (min(LARGEST, side - 0.03, each - 0.02), min(LARGEST, spot.top - z + 0.16))
            out.append({"position": (*placed_at((spot.x, y), spot.quarter, spot.shift), z), "facing_degrees": 90.0 * ((spot.quarter + 1) % 4 - 1),
                        "lean_degrees": math.degrees(spot.lean), "largest": size})
        return tuple(out)

    @property
    def loads(self) -> tuple[tuple[float, float, str], ...]:
        """(x, y) of where people of 80 kg bear: in their places, forward on the seat's edge, and leaning back."""
        out, s = [], self.sizes
        for place in self.places:
            for y, how in ((0.0, "upright"), (0.06 - s.depth / 2, "on the seat's edge"), (0.75 * s.depth / 2, "leaning back")):
                way = placed_at((0.0, y), place.quarter, (0.0, 0.0, 0.0))
                out.append((place.at[0] + way[0], place.at[1] + way[1], how))
        return tuple(out)


def plan_sofa(spec: SofaSpec) -> SofaPlan:
    variants, look = pick(spec)
    sizes = plan_sizes(spec, variants, look)
    made = RECIPES[variants.build](variants, sizes, seeded_by(spec))
    return SofaPlan(spec, variants, made.parts, finish(spec, variants, made.parts), sizes, made.places, made.leans)


def finish(spec: SofaSpec, v: SoftVariants, parts: tuple[Shape, ...]) -> dict[str, Finish]:
    """What each role is of, and its colours, by `color_seed`: as every piece of furniture of its style is coloured."""
    color_seed = spec.seed if spec.color_seed is None else spec.color_seed
    wood = v.frame if v.frame in ("wood", "paint") else "wood"
    of = {"frame": v.frame, "seat": wood, "back": "wicker" if v.fill == "woven" else v.frame, "body": v.cover, "cushion": v.cover}
    there = {role: surface for role, surface in of.items() if any(p.role == role for p in parts)}
    painted = {surface: finish_colours(v.style, v.place, surface, color_seed) for surface in dict.fromkeys(there.values())}
    out = {}
    for role, surface in there.items():
        one, two = painted[surface]
        out[role] = Finish(surface, (one, two if v.piping == "contrast" or role not in ("body", "cushion") else one))
    return out


def plan_to_dict(plan: SofaPlan) -> dict:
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
        "back_angle_degrees": round(math.degrees(plan.sizes.lean), 1),
        "persons": v.persons,
        "sit_at": [[round(c, 3) + 0.0 for c in p] for p in plan.sitting],
        "sit_facing_degrees": [90.0 * ((place.quarter + 1) % 4 - 1) for place in plan.places],
        "pillow_at": [{"position": [round(c, 3) + 0.0 for c in p["position"]], "facing_degrees": p["facing_degrees"],
                       "lean_degrees": round(p["lean_degrees"], 1), "largest": [round(c, 3) for c in p["largest"]]} for p in plan.pillows],
        "swivels": False,
        "weight_kg": round(plan.weight[0], 1),
        "materials": plan.materials,
    }
