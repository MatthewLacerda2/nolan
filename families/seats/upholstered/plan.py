"""The plan of a sofa or an armchair: its parts, measures, colours and sidecar. Pure Python, no bpy.

Conventions as in `../plan.py`: metres, Z up, the middle of the seat over the origin (of its long run, for one that turns a corner),
on z = 0, facing -Y.
"""
import math
from dataclasses import asdict, dataclass
from functools import cached_property

from core.furniture.parts import Shape
from core.furniture.styles import finish_colours
from core.mesh import Vec3, bounds

from ..back import WOVEN
from ..piece import Finish, Piece
from .frames import framed
from .recipes import Lean, Place, padded, placed_at, tub, turned
from .spec import SofaSpec
from .structure import SoftSizes, SoftVariants, pick, plan_sizes, seeded_by

PLAN_VERSION: int = 1
RECIPES = {"padded": padded, "wicker": padded, "tub": tub, **dict.fromkeys(("joined", "tube", "lounge", "bars", "platform"), framed)}
LARGEST = 0.60          # a throw pillow's side at most, m
SMALLEST = 0.36         # and the smallest that is sold
SHORTEST = 0.46         # the shortest bolster, m
ROLL = 0.09             # the radius of a bolster, m
SQUARE = 0.41           # the smallest square one, m
PINCH = 0.020           # how far the shell of a tub may press into either end of one, m
SEAM_OUT = 0.045        # from the plane a thin pillow leans on to its seam, m
SEAM = 0.004            # between two cushions, m


@dataclass(frozen=True)
class SoftDims:
    width: float                # over all
    depth: float
    height: float
    seat_height: float
    seat_width: float           # its cushions from side to side; of a corner sofa along its long run, to the back of the return
    seat_depth: float
    arm_height: float | None


@dataclass(frozen=True)
class SofaPlan(Piece):
    sizes: SoftSizes
    places: tuple[Place, ...]
    leans: tuple[Lean, ...]
    wide: float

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
        arms = [m for p in self.parts if p.name.replace("return ", "").startswith("arm ") and "post" not in p.name for m in self.solids[p.name]]
        high = bounds(arms)[1][2] if arms else s.arm if self.variants.arms == "shell" else None
        return SoftDims(hi[0] - lo[0], hi[1] - lo[1], hi[2], max(sit), self.wide, s.depth, high)

    @property
    def sitting(self) -> tuple[tuple[float, float, float], ...]:
        """The middle of each person's share of the seat, on its top."""
        return tuple((*place.at, self._under(place)) for place in self.places)

    def _under(self, place: Place) -> float:
        """How high someone sits, who may sit where two cushions meet: on the higher side of that."""
        ways = [turned((dx, 0.0), place.facing, place.at) for dx in (-0.08, 0.0, 0.08)]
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
            wide = min(LARGEST, side - 0.03, each - 0.02)
            while wide > SQUARE + 0.01 and self._in_shell(wide, y, z, spot.lean) > PINCH:
                wide -= 0.01
            size = (wide, min(LARGEST, spot.top - z + 0.16))
            out.append({"position": (*placed_at((spot.x, y), spot.quarter, spot.shift), z), "facing_degrees": 90.0 * ((spot.quarter + 1) % 4 - 1),
                        "lean_degrees": math.degrees(spot.lean), "largest": size})
        return tuple(out)

    def _in_shell(self, wide: float, y: float, z: float, lean: float) -> float:
        """How far the two ends of a pillow so wide, a seam that stands `SEAM_OUT` before the plane it leans on, go into a tub, which comes
        round them."""
        shell = next((p for p in self.parts if p.name == "shell"), None)
        if shell is None:
            return 0.0
        return max(shell.depth((x, y + up * math.tan(lean) - SEAM_OUT, z + up)) for x in (-wide / 2, wide / 2) for up in (0.10, 0.16, 0.25))

    def roll_at(self, spot: dict) -> Vec3:
        """Where the origin of a bolster goes at one of `pillows`: a loose cushion is drawn in at its foot, so a low roll touches it
        further back than a pillow does the plane."""
        turn, lean, at = spot["facing_degrees"], math.radians(spot["lean_degrees"]), spot["position"]
        rear = [p for p in self.parts if p.role in ("body", "cushion") and not p.name.replace("return ", "").startswith("cushion")]

        def deep(back: float) -> float:
            """How far a roll that is moved back goes into the back."""
            middle, out = (-(ROLL - (ROLL - 0.008) * math.sin(lean)) / math.cos(lean) + back, ROLL - 0.008), -1.0
            for x in (-0.22, -0.11, 0.0, 0.11, 0.22):
                for k in range(7):
                    a = math.radians(15 * k - 30)
                    y, z = middle[0] + ROLL * math.cos(a), middle[1] + ROLL * math.sin(a)
                    p = (*turned((x, y), turn, at[:2]), at[2] + z)
                    out = max(out, *(part.depth(p, close=True) for part in rear))
            return out
        low, high = -0.08, 0.06
        for _ in range(8):
            half = (low + high) / 2
            low, high = (half, high) if deep(half) < 0.006 else (low, half)
        return (*turned((0.0, low), turn, at[:2]), at[2])

    @property
    def loads(self) -> tuple[tuple[float, float, str], ...]:
        """(x, y) of where people of 80 kg bear: in their places, forward on the seat's edge, and leaning back."""
        out, s = [], self.sizes
        for place in self.places:
            for y, how in ((0.0, "upright"), (0.06 - s.depth / 2, "on the seat's edge"), (0.75 * s.depth / 2, "leaning back")):
                out.append((*turned((0.0, y), place.facing, place.at), how))
        return tuple(out)


def plan_sofa(spec: SofaSpec) -> SofaPlan:
    variants, look = pick(spec)
    sizes = plan_sizes(spec, variants, look)
    made = RECIPES[variants.build](variants, sizes, seeded_by(spec))
    return SofaPlan(spec, variants, made.parts, finish(spec, variants, made.parts), sizes, made.places, made.leans, made.wide)


def finish(spec: SofaSpec, v: SoftVariants, parts: tuple[Shape, ...]) -> dict[str, Finish]:
    """What each role is of, and its colours, by `color_seed`: as every piece of furniture of its style is coloured."""
    color_seed = spec.seed if spec.color_seed is None else spec.color_seed
    wood = v.frame if v.frame in ("wood", "paint") else "wood"
    of = {"frame": v.frame, "seat": wood, "back": "wicker" if v.fill in WOVEN else v.frame,
          "body": "wicker" if v.build == "wicker" else v.cover, "cushion": v.cover}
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
        "cover": v.cover,
        "variants": asdict(v),
        "dimensions": {k: None if x is None else round(x, 3) for k, x in asdict(plan.dims).items()},
        "back_angle_degrees": round(math.degrees(plan.sizes.lean), 1),
        "persons": v.persons,
        "sit_at": [[round(c, 3) + 0.0 for c in p] for p in plan.sitting],
        "sit_facing_degrees": [place.facing for place in plan.places],
        "pillow_at": [{"position": [round(c, 3) + 0.0 for c in p["position"]], "facing_degrees": p["facing_degrees"],
                       "lean_degrees": round(p["lean_degrees"], 1), "largest": [round(c, 3) for c in p["largest"]],
                       "bolster_position": [round(c, 3) + 0.0 for c in plan.roll_at(p)] if p["largest"][0] >= SHORTEST else None} for p in plan.pillows],
        "swivels": False,
        "weight_kg": round(plan.weight[0], 1),
        "materials": plan.materials,
    }
