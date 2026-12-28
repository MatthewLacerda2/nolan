"""Lamp plan: turns a LampSpec into the lamp's parts, its colours, its lights and the sidecar. Pure Python, no bpy.

Conventions: metres, Z up. What stands is on z = 0, under its foot's middle, and reaches out to +X; what hangs has its origin at the
ceiling, z = 0, and is below it; what is on a wall has it in the middle of its plate, its back at y = 0, and stands out to the front, -Y.
Order of work: the variants and the leading sizes (structure.py) -> the parts and the lights (recipes/, light.py) -> colours -> sidecar.
The meshes are made on demand, and `color_seed` changes colours only.
"""
import math
from dataclasses import asdict, dataclass, replace
from functools import cached_property

from core.furniture.parts import Shape
from core.furniture.solids import role_meshes
from core.mesh import Mesh, bounds
from core.rules import Side

from .balance import centre
from .finishes import CLEAR, SURFACES, lamp_colours
from .kinds import BASES, KINDS, Kind
from .light import BULBS, Light
from .recipes import RECIPES
from .shell import Shell, solid_of
from .spec import LampSpec
from .structure import Sizes, Variants, pick_variants, plan_sizes, seeded_by

PLAN_VERSION: int = 1
HARD: float = math.radians(42)  # an edge that turns more than this is shaded hard
ROLES = ("frame", "body", "shade", "sleeve", "cord", "bulb", "feet")
GLOWS = ("linen", "milk", "tinted")         # the shades that light comes through
JAW_ROOM = 0.09                             # how far under the table top a clamp goes, m


@dataclass(frozen=True)
class Finish:
    """What an object is of, its colour and that of its second faces: a metal shade's inside."""

    surface: str
    colours: tuple[str, str]


@dataclass(frozen=True)
class Plan:
    spec: LampSpec
    variants: Variants
    sizes: Sizes
    parts: tuple[Shape | Shell, ...]
    lights: tuple[Light, ...]
    finishes: dict[str, Finish]         # role -> finish

    @property
    def kind(self) -> Kind:
        return KINDS[self.spec.kind]

    @property
    def side(self) -> Side:
        """What it is placed against; a clamp's jaw is under the table top."""
        return self.kind.side._replace(past=JAW_ROOM) if self.variants.form == "clamp" else self.kind.side

    @cached_property
    def solids(self) -> dict[str, list[Mesh]]:
        """Each part's closed meshes at full detail, by its name."""
        return {p.name: solid_of(p) for p in self.parts}

    def hard(self, role: str) -> float:
        """An edge of a role's mesh that turns more than this is shaded hard."""
        return HARD

    def meshes(self, level: int = 0) -> dict[str, Mesh]:
        """One mesh per role at a level of detail."""
        return role_meshes(self.parts, self.solids, self.finishes, level, self.hard, solid_of)

    @cached_property
    def box(self):
        return bounds([m for some in self.solids.values() for m in some])

    @cached_property
    def size(self) -> tuple[float, float, float]:
        """Over all."""
        lo, hi = self.box
        return tuple(b - a for a, b in zip(lo, hi))

    @cached_property
    def weight(self) -> tuple[float, float, float, float]:
        """(kg, x, y, z) of its centre of mass."""
        return centre(self.parts, self.solids, {role: f.surface for role, f in self.finishes.items()})

    def stretched(self) -> "Plan | None":
        """The same lamp with its arm out as far as it goes, where it has one that moves."""
        return _made(self.spec, self.variants, self.sizes, far=True) if BASES[self.variants.base].moves else None


def plan_lamp(spec: LampSpec) -> Plan:
    v, _ = pick_variants(spec)
    sizes, bulb = plan_sizes(spec, v)
    return _made(spec, replace(v, bulb=bulb), sizes)


def _made(spec: LampSpec, v: Variants, s: Sizes, far: bool = False) -> Plan:
    parts, lights = RECIPES[BASES[v.base].recipe](v, s, seeded_by(spec), far)
    return Plan(spec, v, s, tuple(parts), tuple(lights), finish(spec, v, parts))


def finish(spec: LampSpec, v: Variants, parts: list) -> dict[str, Finish]:
    """What each role is of, by its variants, and its colours, by `color_seed`."""
    color_seed = spec.seed if spec.color_seed is None else spec.color_seed
    of = {"frame": v.metal, "body": v.body, "shade": v.cover, "sleeve": "sleeve", "cord": "rubber", "feet": "rubber", "bulb": "bulb"}
    there = {role: of[role] for role in ROLES if any(p.role == role for p in parts)}
    return {role: Finish(there[role], painted) for role, painted in lamp_colours(v.style, there, color_seed).items()}


def plan_to_dict(plan: Plan) -> dict:
    """Plain-data summary of a lamp for the engine and the texture program (JSON)."""
    v, (lo, hi) = plan.variants, plan.box
    side = {(2, 1): "stands", (2, -1): "hangs", (1, -1): "wall"}[plan.side.axis, plan.side.way]
    placed = {"how": "clamped" if v.form == "clamp" else side}
    if side == "hangs":
        placed |= {"by": v.hangs, "drop": round(plan.sizes.drop, 3), "lowest": round(lo[2], 3)}
    elif side == "wall":
        placed |= {"out": round(-lo[1], 3)}
    elif v.form == "clamp":
        placed |= {"table_edge_x": -0.032, "table_top_at_most": 0.040}
    return {
        "version": PLAN_VERSION,
        "family": "lamps",
        "spec": asdict(plan.spec),
        "kind": plan.spec.kind,
        "style": v.style,
        "variants": asdict(v),
        "dimensions": {k: round(x, 3) for k, x in zip(("width", "depth", "height"), plan.size)},
        "box": {"low": [round(c, 3) + 0.0 for c in lo], "high": [round(c, 3) + 0.0 for c in hi]},
        "placed": placed,
        "lights": [_light(light) for light in plan.lights],
        "glows": [role.capitalize() for role, f in plan.finishes.items() if role == "bulb" or role == "shade" and f.surface in GLOWS],
        "weight_kg": round(plan.weight[0], 1),
        "materials": {role: {"surface": f.surface, "color": f.colours[0], **({"inside": f.colours[1]} if _lined(plan, role) else {}),
                             **({"opacity": CLEAR} if f.surface == "clear" else {}), "roughness": SURFACES[f.surface].roughness} for role, f in plan.finishes.items()},
    }


def _lined(plan: Plan, role: str) -> bool:
    return any(isinstance(p, Shell) and p.lined and p.role == role for p in plan.parts)


def _light(light: Light) -> dict:
    lumens, kelvin = (500, 4000) if light.bulb == "strip" else (BULBS[light.bulb].lumens, BULBS[light.bulb].kelvin)
    return {"position": [round(c, 3) + 0.0 for c in light.at], "shines": light.shines, "axis": [round(c, 3) + 0.0 for c in light.axis],
            "beam_degrees": light.beam, "bulb": light.bulb, "lumens": lumens, "kelvin": kelvin}
