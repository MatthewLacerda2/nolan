"""Bed plan: turns a BedSpec into the bed's parts, its colours, its places and the sidecar. Pure Python, no bpy.

Conventions: metres, Z up, the middle of the mattress over the origin, on z = 0; the head is to the rear, +Y, and the foot
to the front, -Y. Order of work: the variants and the leading sizes (structure.py) -> the frame with its two ends (frames.py,
ends.py) -> mattress, pillows and covers in it (bedding.py) -> colours -> who lies where -> sidecar. `color_seed` changes colours only.
"""
import math
from dataclasses import asdict, dataclass
from functools import cached_property

from core.furniture.parts import Shape
from core.furniture.solids import part_mesh, role_meshes
from core.furniture.styles import finish_colours
from core.furniture.weight import weight
from core.mesh import FULL, Detail, Mesh, bounds
from core.streams import streams

from .bedding import bed_of, covers, laid, mattress, pillows, place_of
from .cloth import Bed, Cloth
from .frames import Y, frame_parts, tucked
from .kinds import HANDLES, KINDS, SIZES, Kind
from .seen import FINE, Seen, clear_of, from_front, height, place, seen
from .spec import BedSpec
from .structure import Sizes, Variants, pick, plan_sizes, seeded_by

PLAN_VERSION: int = 1
HARD: float = math.radians(50)  # an edge that turns more than this is shaded hard
SOFT: float = math.radians(80)  # and of cloth: little but its seams
ROLES: tuple[str, ...] = ("frame", "panel", "slats", "handle", "body", "spring", "mattress", "sheet", "pillow", "cover", "throw")
CLOTHS: tuple[str, ...] = ("spring", "mattress", "sheet", "pillow", "cover", "throw")      # what is of cloth whatever the style
WHITES: tuple[str, ...] = ("#f3f1ec", "#efeadf", "#e6e7e6")
TICKING: tuple[str, ...] = ("#ecebe7", "#e4dfd3", "#dcdfe2")
BEDDING: dict[str, tuple[str, ...]] = {         # what covers come in, by style; the whites are likelier
    "bistro": ("#e9e0cf", "#7a2b2a", "#5d6b57", "#c9b48c", "#d9c9bd"),
    "farmhouse": ("#d9d2c1", "#a9b5b4", "#8c9a86", "#cfc0a5", "#5f7484"),
    "mid_century": ("#d8cfbd", "#c08a2c", "#4d6a63", "#b06a48", "#a9aca6"),
    "industrial": ("#8a8d8e", "#4a4c4e", "#b5aa9a", "#c9c5bc", "#6f5a4a"),
    "modern": ("#d5cfc3", "#a7abab", "#c9b8a8", "#3b4248", "#8f9f94"),
    "traditional": ("#e3d8c3", "#34465c", "#7d2c30", "#b9a987", "#8f9a80"),
}
LYING = 0.35            # from a lying person's crown to the head's end of the mattress, m: the middle of their pillow is under their head
LARGEST = 0.60          # a throw pillow's side at most, m
SMALLEST = 0.36
PUFF = 0.17             # and how far its middle stands out behind its edges, a share of that side
LEANS: dict[str, float] = {"none": 8.0, "leaning": 18.0, "double": 18.0, "lying": 34.0, "stacked": 34.0}      # by how the sleeping pillows lie, degrees
UNDERSIDE: tuple[str, ...] = ("side rail", "foot rail", "head rail", "slat ", "ledge ", "beam", "deck")        # what is over the floor under a bed


@dataclass(frozen=True)
class Finish:
    """What an object is of, and its colours: the second is a cord's, or that of a cover's other side."""

    surface: str
    colours: tuple[str, str]


@dataclass(frozen=True)
class Plan:
    spec: BedSpec
    variants: Variants
    sizes: Sizes
    parts: tuple[Shape, ...]
    finishes: dict[str, Finish]         # role -> finish
    bed: Bed

    @property
    def kind(self) -> Kind:
        return KINDS[self.spec.kind]

    @cached_property
    def solids(self) -> dict[str, list[Mesh]]:
        """Each part's closed meshes at full detail, by its name."""
        return {p.name: mesh_of(p) for p in self.parts}

    def hard(self, role: str) -> float:
        """An edge of a role's mesh that turns more than this is shaded hard."""
        return SOFT if role in CLOTHS or role == "body" else HARD

    def meshes(self, level: int = 0) -> dict[str, Mesh]:
        """One mesh per role at a level of detail, its faces' roles the zones that `finishes` paints."""
        return role_meshes(self.parts, self.solids, self.finishes, level, self.hard, mesh_of)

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
    def cloths(self) -> tuple[Cloth, ...]:
        return tuple(p for p in self.parts if isinstance(p, Cloth))

    @cached_property
    def _laid(self) -> Seen:
        """The bed from above without its pillows and its frame."""
        return seen(m for p in self.parts if p.role in ("mattress", "sheet", "cover", "throw") for m in self.solids[p.name])

    def top_at(self, x: float, y: float) -> float:
        """How high the bed is at a place, without its pillows."""
        return height(self._laid, x, y)

    @cached_property
    def lying(self) -> tuple[dict, ...]:
        """Each person's place: the middle of their share of the bed, and where their head is, on their lowest pillow and what lies
        on that. Where all of theirs lean, it is on the rear one as it would lie."""
        s, out = self.sizes, []
        for k in range(self.kind.persons):
            x = s.width * ((k + 0.5) / self.kind.persons - 0.5)
            own = [p for p in self.parts if p.role == "pillow" and p.name.endswith(f"pillow {k}")]
            flat = [p for p in own if p.y == Y]
            y = place_of(s) if own else s.length / 2 - LYING
            under = [m for p in flat for m in self.solids[p.name]] or [m for p in own[:1] for m in part_mesh(laid(p, (p.origin[0], y, s.top)))]
            z = max(height(seen(under), x, y) if own else s.top, self.top_at(x, y))
            out.append({"position": (x, 0.0, self.top_at(x, 0.0)), "head": (x, y, z), "pillow": "lies" if flat else "leans" if own else "none"})
        return tuple(out)

    @cached_property
    def getting_in(self) -> tuple[dict, ...]:
        """The sides one gets in from, and where one stands to: at the foot too where nothing stands there."""
        lo, hi = bounds([m for p in self.parts if not p.name.startswith(("head", "case")) for m in self.solids[p.name]])
        out = [{"side": "left", "position": (lo[0] - 0.25, 0.0, 0.0), "facing_degrees": 90.0},
               {"side": "right", "position": (hi[0] + 0.25, 0.0, 0.0), "facing_degrees": -90.0}]
        if not tucked(self.variants):
            out.append({"side": "foot", "position": (0.0, lo[1] - 0.25, 0.0), "facing_degrees": 180.0})
        return tuple(out)

    @cached_property
    def clear_height(self) -> float:
        """From the floor to the lowest of what is over it, feet and what stands on the floor aside: 0 for a bed on a closed base."""
        if self.variants.frame == "storage" or self.variants.feet in ("skirt", "plinth") and self.variants.frame != "upholstered":
            return 0.0
        return min(v[2] for p in self.parts if p.name.startswith(UNDERSIDE) for m in self.solids[p.name] for v in m.verts)

    @cached_property
    def pillow_spots(self) -> tuple[dict, ...]:
        """Where a throw pillow of the seats family can lean: on the sleeping pillows, or on the headboard of a bed without any."""
        s, v, count, out = self.sizes, self.variants, self.kind.persons, []
        if v.headboard == v.pillows == "none":
            return ()
        stands = [p for p in self.parts if p.role == "pillow" or p.name.startswith(("head", "case", "shelf", "divider")) or v.cover == "coverlet" and p.role == "cover"]
        front = from_front(clear_of(m, 0.0) for p in stands for m in self.solids[p.name])
        lean, side = math.radians(LEANS[v.pillows]), min(LARGEST, s.width / count - 0.04)
        for k in range(count):
            x = s.width * ((k + 0.5) / count - 0.5)
            y, z = s.length / 2, s.top
            for _ in range(3):          # its foot stands where it leans, and the bed is not as high everywhere
                y = _leant(front, x, z, lean)
                z = _firm([max(self.top_at(x + dx, y - dy) for dx in (-0.1, 0.0, 0.1)) for dy in (0.04, 0.08, 0.12)])
            out.append({"position": (x, y, z), "facing_degrees": 0.0, "lean_degrees": math.degrees(lean), "largest": (side, LARGEST)})
        return tuple(out)


def _firm(heights: list[float]) -> float:
    """How high a soft thing stands on places of these heights: it sinks into the highest."""
    return (max(heights) + sum(heights) / len(heights)) / 2


def _leant(front: Seen, x: float, z: float, lean: float) -> float:
    """Where the foot of a throw pillow stands that leans on what is seen from the front: halfway between where the smallest and the
    largest would, as each touches at the height of its own middle."""
    near: dict[float, float] = {}           # by height over its foot, what stands out the furthest
    for (i, j), (y, _) in front.items():
        across, up = place((i, j), FINE)
        if abs(across - x) < 0.16 and 0.02 < up - z < LARGEST * math.cos(lean):
            near[up - z] = min(y, near.get(up - z, y))
    at = []
    for side in (SMALLEST, LARGEST):
        tall = side * math.cos(lean)
        at.append(min(y - up * math.tan(lean) + PUFF * side * (1 - math.sqrt(1 - (2 * up / tall - 1) ** 2)) / math.cos(lean) for up, y in near.items() if up < tall))
    return sum(at) / 2


def mesh_of(part: Shape, detail: Detail = FULL, angle: float = HARD) -> list[Mesh]:
    return part.meshes(detail) if isinstance(part, Cloth) else part_mesh(part, detail, angle)


def plan_bed(spec: BedSpec) -> Plan:
    seeded = seeded_by(spec)
    v, _ = pick(spec)
    s = plan_sizes(spec, v)
    frame = frame_parts(v, s, seeded)
    names = [p.name for p in frame]
    holders = ["deck"] if "deck" in names else [n for n in names if n.startswith("slat ")]
    lying = mattress(v, s, seeded, holders)
    bed = bed_of(v, s, frame)
    if v.bedding == "made":
        rest = pillows(v, s, seeded, frame)
        lying += [*rest, *covers(v, s, seeded, bed, rest)]
    parts = (*frame, *lying)
    return Plan(spec, v, s, parts, finish(spec, v, parts), bed)


def finish(spec: BedSpec, v: Variants, parts: tuple[Shape, ...]) -> dict[str, Finish]:
    """What each role is of, and its colours, by `color_seed`: the frame's as every piece of its style is coloured, the bedding's
    from sets of its own."""
    color_seed = spec.seed if spec.color_seed is None else spec.color_seed
    wood = v.surface if v.surface in ("wood", "paint") else "wood"
    of = {"frame": v.surface, "panel": "cane" if v.headboard == "cane" else wood, "slats": "wood", "handle": HANDLES.get(v.style, "metal"), "body": v.upholstery}
    paint = streams("beds", "bedding", color_seed)
    white = paint("white").pick(WHITES)
    shades = BEDDING[v.style]
    main = paint("cover colour", v.style).pick({white: 3, **{c: 1 for c in shades}})
    others = [c for c in shades if c != main]
    lining = paint("lining", v.style).pick((white, white, *others))
    if lining == main:
        lining = others[0]
    cases = paint("pillow colour", v.style).pick((white, white, main))
    warm = [c for c in shades[1:] if c != main]
    throw = paint("throw colour", v.style).pick(warm)
    cloth = {"spring": (TICKING[0],) * 2, "mattress": (paint("ticking").pick(TICKING), "#b9b6ac"), "sheet": (white,) * 2, "pillow": (cases,) * 2,
             "cover": (main, white if v.cover == "blanket" else lining), "throw": (throw,) * 2}
    there = [role for role in ROLES if any(p.role == role for p in parts)]
    painted = {surface: finish_colours(v.style, "indoor", surface, color_seed)[0] for surface in dict.fromkeys(of[role] for role in there if role in of)}
    return {role: Finish("fabric", cloth[role]) if role in cloth else Finish(of[role], (painted[of[role]],) * 2) for role in there}


def plan_to_dict(plan: Plan) -> dict:
    """Plain-data summary for the engine and the texture program (JSON)."""
    v, s, (x, y, z) = plan.variants, plan.sizes, plan.size

    def spot(p) -> list[float]:
        return [round(c, 3) + 0.0 for c in p]
    two = {role for role in plan.finishes for m in (m for p in plan.parts if p.role == role for m in plan.solids[p.name]) if f"{role} 2" in m.roles}
    return {
        "version": PLAN_VERSION,
        "family": "beds",
        "spec": asdict(plan.spec),
        "kind": plan.spec.kind,
        "style": v.style,
        "place": "indoor",
        "variants": asdict(v),
        "dimensions": {"width": round(x, 3), "depth": round(y, 3), "height": round(z, 3), "clear_height": round(plan.clear_height, 3),
                       "headboard_height": None if v.headboard == "none" else round(s.head, 3), "footboard_height": None if v.footboard == "none" else round(s.foot, 3)},
        "mattress": {"size": v.size, "width": SIZES[v.size][0], "length": SIZES[v.size][1], "thickness": round(s.mattress, 3), "top_height": round(s.top, 3)},
        "persons": plan.kind.persons,
        "lie_at": [{"position": spot(p["position"]), "head": spot(p["head"]), "pillow": p["pillow"], "facing_degrees": 0.0} for p in plan.lying],
        "get_in_from": [{**p, "position": spot(p["position"])} for p in plan.getting_in],
        "pillow_at": [{**p, "position": spot(p["position"]), "lean_degrees": round(p["lean_degrees"], 1), "largest": spot(p["largest"])} for p in plan.pillow_spots],
        "weight_kg": round(plan.weight[0], 1),
        "materials": {role: {"surface": f.surface, "color": f.colours[0], **({"second_color": f.colours[1]} if role in two else {})} for role, f in plan.finishes.items()},
    }
