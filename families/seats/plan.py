"""Seat plan: turns a SeatSpec into the seat's parts, its colours and the sidecar. Pure Python, no bpy.

Conventions: metres, Z up, the seat's middle over the origin, it stands on z = 0 and faces -Y. Order of work: the
variants and the leading sizes (structure.py) -> the parts and what holds each (recipes/) -> colours -> sidecar. The
meshes are made on demand (solids.py), and `color_seed` changes colours only.
"""
from dataclasses import asdict, dataclass
from functools import cached_property

from core.mesh import FULL, Detail, Mesh, bounds, cross, dot, face_area

from .kinds import GRAVITY, KINDS, Load
from .parts import Bar, Shape, Slab
from .recipes import RECIPES
from .solids import part_mesh
from .spec import SeatSpec
from .stacking import stack_step
from .structure import Sizes, Variants, pick_variants, plan_sizes, seeded_by, solid_back
from .styles import finish_colours

PLAN_VERSION: int = 1
RIMS = ("ring", "cross front", "cross rear")     # what goes round a woven seat, and is sat on with it
DENSITY = {"wood": 650.0, "paint": 650.0, "metal": 7850.0, "steel": 7850.0, "rattan": 600.0, "cane": 500.0, "cord": 700.0,
           "wicker": 900.0, "fabric": 120.0, "leather": 150.0, "rubber": 1200.0, "concrete": 2300.0}        # kg/m3
FOOTRESTS = ("stretcher front", "lower ring")
WALL = 0.0012           # of a metal tube, m
SHEET = 0.0010          # and of what is pressed or folded from sheet: seats, backs, legs and rails with flat sides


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
    footrest_height: float | None       # of its top, on a seat too high for the feet to reach the floor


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
                    bounds(arms)[1][2] if arms else None, self.leg_thickness, self.footrest)

    @property
    def footrest(self) -> float | None:
        rests = [m for p in self.parts if p.name in FOOTRESTS for m in self.solids[p.name]]
        return bounds(rests)[1][2] if rests and self.sizes.footrest else None

    @property
    def leg_thickness(self) -> float:
        legs = [p.width for p in self.parts if isinstance(p, Bar) and is_leg(p)]
        column = [p.width * min(p.sizes) for p in self.parts if p.name == "column"]
        ends = [p.thick for p in self.parts if isinstance(p, Slab) and p.box[0][2] < 1e-6]      # boards, or blocks
        return max(legs or column or ends)

    @cached_property
    def weight(self) -> tuple[float, float, float]:
        """(kg, x, y) of its centre of mass."""
        total = mx = my = 0.0
        for p in self.parts:
            surface = self.finishes[p.role].surface
            for m in self.solids[p.name]:
                v, x, y = _moments(m)
                density = DENSITY[surface]
                if surface in ("metal", "steel"):       # it is hollow, or one sheet that the mesh gives two faces
                    wall = SHEET / 2 if p.role != "frame" else WALL if isinstance(p, Bar) and p.round else SHEET
                    density *= min(1.0, wall * sum(face_area(m, f) for f in m.faces) / v)
                total, mx, my = total + density * v, mx + density * x, my + density * y
        return total, mx / total, my / total

    @property
    def loads(self) -> tuple[tuple[float, float, Load], ...]:
        """(x, y) of where each of its kind's loads bears on the floor, an outward push at the seat's height with it."""
        s, out = self.sizes, []
        for load in KINDS[self.spec.kind].loads:
            shift = load.push * s.seat / (load.kg * GRAVITY)
            x, y = (a * (half - load.inset) + a * shift for a, half in zip(load.at, (s.width / 2, s.depth / 2)))
            out.append((x, y, load))
        return tuple(out)

    @property
    def sitting(self) -> tuple[tuple[float, float, float], ...]:
        """The middle of each person's share of the seat, from the left, on its top: as many in each stretch."""
        each = self.variants.persons // len(self.stretches)
        z = self.dims.seat_height
        if self.variants.outline == "saddle" and self.variants.seat != "pad":   # lower there than at its sides
            seat = next(p for p in self.parts if p.name == "seat")
            z = seat.origin[2] + seat.faces_at(0.0, 0.0)[1] + max((p.thick for p in self.parts if p.name.startswith("seat slat")), default=0.0)
        return tuple((a + (b - a) * (k + 0.5) / each, 0.0, z) for a, b in self.stretches for k in range(each))

    @cached_property
    def stretches(self) -> tuple[tuple[float, float], ...]:
        """Where the seat is free from side to side: all of it, or between its arms."""
        arms = [bounds(self.solids[name]) for name in ("arm left", "arm middle", "arm right") if name in self.solids]
        if not arms:
            return ((-self.dims.seat_width / 2, self.dims.seat_width / 2),)
        return tuple((one[1][0], two[0][0]) for one, two in zip(arms, arms[1:]))

    @cached_property
    def stack(self) -> tuple[float, float] | None:
        return stack_step(self.parts) if KINDS[self.spec.kind].builds[self.variants.build].stacks else None


def stands(p: Bar) -> bool:
    """Whether an end of it is a foot on the floor."""
    return any(p.path[0 if end == "first" else -1][2] == 0.0 for end in p.level)


def is_leg(p: Bar) -> bool:
    return stands(p) and p.role == "frame" and p.name != "column" or p.name.startswith("side ")


def joined(meshes: list[Mesh]) -> Mesh:
    """Several meshes as one, UVs with them."""
    verts, faces, roles, uvs = [], [], [], []
    for m in meshes:
        base = len(verts)
        verts += m.verts
        faces += [tuple(i + base for i in f) for f in m.faces]
        roles += m.roles
        uvs += m.uvs
    return Mesh(tuple(verts), tuple(faces), tuple(roles), tuple(uvs))


def _moments(mesh: Mesh) -> tuple[float, float, float]:
    """A closed mesh's volume, and that times its middle's x and y."""
    total = mx = my = 0.0
    for f in mesh.faces:
        a = mesh.verts[f[0]]
        for i, j in zip(f[1:-1], f[2:]):
            b, c = mesh.verts[i], mesh.verts[j]
            v = dot(a, cross(b, c)) / 6.0
            total += v
            mx += v * (a[0] + b[0] + c[0]) / 4
            my += v * (a[1] + b[1] + c[1]) / 4
    return total, mx, my


def plan_seat(spec: SeatSpec) -> Plan:
    variants, design = pick_variants(spec)
    sizes = plan_sizes(spec, variants, design)
    parts = tuple(RECIPES[variants.build](variants, sizes, seeded_by(spec)))
    return Plan(spec, variants, sizes, parts, finish(spec, variants, parts))


def finish(spec: SeatSpec, v: Variants, parts: tuple[Shape, ...]) -> dict[str, Finish]:
    """What each role of the seat is of, by its variants, and its colours, by `color_seed`. Parts of one surface match."""
    color_seed = spec.seed if spec.color_seed is None else spec.color_seed
    woven = {"woven": "cane" if v.place == "indoor" else "wicker", "rush": "cord"}
    of = {"frame": v.frame, "swivel": v.frame, "seat": woven.get(v.seat, v.top), "back": woven["woven"] if v.back == "woven" else v.frame,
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
        "back_angle_degrees": None if v.back == "none" else round(plan.sizes.lean * 57.29578, 1),
        "persons": v.persons,
        "sit_at": [[round(c, 3) + 0.0 for c in p] for p in plan.sitting],
        "swivels": v.swivels,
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

