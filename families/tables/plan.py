"""Table plan: turns a TableSpec into the table's parts, its colours, its places and the sidecar. Pure Python, no bpy.

Conventions: metres, Z up, the top's middle over the origin, it stands on z = 0, its long side to the front, -Y. Order of
work: the variants and the leading sizes (structure.py) -> the base (recipes/) -> the top on it (tops.py) -> colours ->
where the seats go (places.py) -> sidecar. The meshes are made on demand, and `color_seed` changes colours only.
"""
from collections.abc import Sequence
import math
from dataclasses import asdict, dataclass, replace
from functools import cached_property

from core.furniture.parts import Shape
from core.furniture.solids import part_mesh, role_meshes
from core.furniture.styles import finish_colours
from core.furniture.weight import weight
from core.mesh import Mesh, Vec2, bounds
from core.rules import depth_inside
from core.streams import Stream

from .bases import BASES, FITTINGS, Kind
from .extras import LOW, beside, covered, holes, lower, pigeonholes, seen_of
from .kinds import KINDS
from .made import Made, grip
from .places import Place, clear_width, knee_room, legroom, one_seat, seats
from .recipes import RECIPES
from .spec import TableSpec
from .structure import MORE, Sizes, Variants, pick_variants, plan_sizes, seeded_by
from .tops import make_top, outline_of

PLAN_VERSION: int = 1
HARD: float = math.radians(50)  # an edge that turns more than this is shaded hard
ROLES = ("frame", "body", "front", "handle", "top", "band", "feet", "inside")
DARK = "#0d0b0a"                # what shows in the gaps round a drawer, and in a hole for cables
SOFA = 0.36                     # from the frontmost of a coffee table to the sofa before it, for the legs of who sits there, m
PULLED = 0.10                   # and more where a drawer comes out


@dataclass(frozen=True)
class Finish:
    """What an object is of, and its colour."""

    surface: str
    colour: str


@dataclass(frozen=True)
class Plan:
    spec: TableSpec
    variants: Variants
    sizes: Sizes
    parts: tuple[Shape, ...]
    finishes: dict[str, Finish]         # role -> finish
    made: Made                          # what stands under its top, and on it: drawers and shelves
    holes: tuple[Vec2, ...] = ()        # for cables, where they are
    low: tuple[Sizes, Vec2] | None = None       # the lower table of a nest, and where it stands

    @property
    def kind(self) -> Kind:
        return KINDS[self.spec.kind]

    @cached_property
    def solids(self) -> dict[str, list[Mesh]]:
        """Each part's closed meshes at full detail, by its name."""
        return {p.name: part_mesh(p) for p in self.parts}

    def hard(self, role: str) -> float:
        """An edge of a role's mesh that turns more than this is shaded hard."""
        return HARD

    def meshes(self, level: int = 0) -> dict[str, Mesh]:
        """One mesh per role at a level of detail."""
        return role_meshes(self.parts, self.solids, self.finishes, level, part_mesh)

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
    def outline(self) -> tuple[Vec2, ...]:
        """The top's, from above."""
        return outline_of(self.variants, self.sizes)

    @cached_property
    def covered(self) -> float:
        """How much of the lower top of a nest is under the higher one, as a share of it."""
        return covered(self.pieces[1][1], self.outline)

    @cached_property
    def pieces(self) -> tuple[tuple[tuple[Shape, ...], tuple[Vec2, ...]], ...]:
        """(parts, the top's outline) of each table that stands by itself: one, or the two of a nest."""
        if not self.low:
            return (self.parts, self.outline),
        s, (x, y) = self.low
        high, low = (tuple(p for p in self.parts if p.name.startswith(LOW) == under) for under in (False, True))
        return (high, self.outline), (low, tuple((a + x, b + y) for a, b in outline_of(self.variants, s)))

    @cached_property
    def places(self) -> tuple[Place, ...]:
        kind = self.kind
        if kind.persons[1] <= 1:
            return one_seat(self.parts, self.outline, kind.sitter) if kind.persons[1] else ()
        return seats(self.parts, self.outline, self.variants.shape == "round", kind.sitter, int(kind.persons[1]))

    @cached_property
    def knee_room(self) -> float:
        return knee_room(self.parts, self.outline, self.places, self.kind.sitter)

    @property
    def arms_under(self) -> float:
        """The height of the highest arms that go under the top."""
        return self.knee_room - 0.01


def plan_table(spec: TableSpec) -> Plan:
    v, _ = pick_variants(spec)
    s, seeded = plan_sizes(spec, v), seeded_by(spec)
    if v.handle != "none" or v.front != "none":
        s = replace(s, grip=grip(seeded, v.handle_of))
    made, sitter = RECIPES[BASES[v.base].recipe](v, s, seeded, KINDS[spec.kind].sitter), KINDS[spec.kind].sitter
    if v.drawers not in ("none", "niche"):      # as many as it had room for, not as many as were asked for
        v = replace(v, drawers=FITTINGS["drawers"][sum(not f.cell.startswith("stack") for f in made.fronts)])
    parts, spots, low = [*made.parts, *make_top(v, s, seeded, made.on)], (), None
    if v.pigeonholes != "none":
        more, case = pigeonholes(v, s, seeded)
        parts += more
        made = replace(made, fronts=(*made.fronts, *case.fronts), shelves=(*made.shelves, *case.shelves))
    if v.hole != "none":
        more, spots = holes(v, s, seeded)
        parts += more
    if v.nest != "none":
        less, plain = lower(s, seeded, parts), replace(v, nest="none")

        def its(name: str, *place: int | str) -> Stream:
            """The streams of the lower one."""
            return seeded(name, "low", *place)
        under = RECIPES[BASES[v.base].recipe](plain, less, its, sitter)
        more, at = beside(parts, [*under.parts, *make_top(plain, less, its, under.on)], (outline_of(v, s), outline_of(v, less)), seeded)
        parts, low = parts + more, (less, at)
    return Plan(spec, v, s, tuple(parts), finish(spec, v, parts), made, spots, low)


def finish(spec: TableSpec, v: Variants, parts: Sequence[Shape]) -> dict[str, Finish]:
    """What each role is of, by its variants, and its colour, by `color_seed`: a chair's of the same style and place."""
    color_seed = spec.seed if spec.color_seed is None else spec.color_seed
    of = {"frame": v.frame, "top": v.surface, "band": v.band, "feet": "rubber", "body": v.body, "front": v.front_of, "handle": v.handle_of}
    there = [role for role in ROLES if any(p.role == role for p in parts)]
    painted = {surface: finish_colours(v.style, v.place, surface, color_seed)[0] for surface in dict.fromkeys(of[r] for r in there if r in of)}
    return {role: Finish(of[role], painted[of[role]]) if role in of else Finish("paint", DARK) for role in there}


def plan_to_dict(plan: Plan) -> dict:
    """Plain-data summary of a table for the engine and the texture program (JSON)."""
    v, s, more = plan.variants, plan.sizes, bool(plan.kind.fittings)
    lacks = () if more else MORE        # a table that people sit round has none of these
    return {
        "version": PLAN_VERSION,
        "family": "tables",
        "spec": {k: x for k, x in asdict(plan.spec).items() if more or k != "fitting"},
        "kind": plan.spec.kind,
        "style": v.style,
        "place": v.place,
        "variants": {k: x for k, x in asdict(v).items() if k not in lacks},
        "dimensions": {k: round(x, 3) for k, x in zip(("width", "depth", "height"), plan.size)},
        "top": {"shape": v.shape, "width": round(s.width, 3), "depth": round(s.depth, 3), "height": round(s.height, 3), "thickness": round(s.thick, 3)},
        **(_seats_to_dict(plan) if plan.kind.persons[1] else {"seats": 0, "places": []}),
        **(_more_to_dict(plan) if more else {}),
        "folds": v.base == "folding",
        "weight_kg": round(plan.weight[0], 1),
        "materials": {role: {"surface": f.surface, "color": f.colour} for role, f in plan.finishes.items()},
    }


def _m(*values: float) -> list[float]:
    return [round(x, 3) + 0.0 for x in values]


def _seats_to_dict(plan: Plan) -> dict:
    """Who sits at it, where, and the room they have there."""
    sitter, one = plan.kind.sitter, plan.kind.persons[1] <= 1
    ways = (("width", (0.0, -1.0)), *(() if one else (("end_width", (1.0, 0.0)),)))
    clear = {name: clear_width(plan.parts, plan.outline, out, sitter) for name, out in ways}
    if one:
        clear["depth"] = legroom(plan.parts, plan.places[0], plan.outline, sitter)
    return {
        "room_under": {"height": round(plan.knee_room, 3), **{k: None if x is None else round(x, 3) for k, x in clear.items()}},
        "seat": sitter.seat,
        "seat_height": list(sitter.seat_height),
        "arms_under": round(plan.arms_under, 3),
        "seats": len(plan.places),
        "places": [{"seat_front": _m(*p.at(p.front)), "seat_front_with_arms": _m(*p.at(p.arms)), "yaw_degrees": p.yaw} for p in plan.places],
    }


def _more_to_dict(plan: Plan) -> dict:
    """What a desk or a coffee table has besides: its drawers, and every surface under, on or beside its top that carries something."""
    v, s, made = plan.variants, plan.sizes, plan.made
    fronts = [{"name": f.name, "kind": "drawer", "front": f.look, "x": _m(*f.rect[:2]), "z": _m(*f.rect[2:]), "y": round(f.y0, 3), "pulls": [_m(*p) for p in f.pulls]}
              for f in made.fronts]
    shelves = [{"cell": h.cell, "x": _m(h.x0, h.x1), "y": _m(h.y0, h.y1), "z": round(h.z, 3), "width": round(h.x1 - h.x0, 3),
                "depth": round(h.y1 - h.y0, 3), "clear_height": None if h.clear is None else round(h.clear, 3)} for h in made.shelves]
    out = {"free": _free(plan), "fronts": fronts, "shelves": shelves}
    if plan.kind.persons[1]:
        return out | {"cable_holes": [_m(*p) for p in plan.holes]}
    low = None
    if plan.low:
        less, (x, y) = plan.low
        a, b = _within(plan.pieces[1][1], (x, y), less)
        along, back = seen_of(((x - a, x + a), (y - b, y + b)), plan.outline)
        low = {"position": _m(x, y), "shape": v.shape, "width": round(less.width, 3), "depth": round(less.depth, 3), "height": round(less.height, 3),
               "free_share": round(1.0 - plan.covered, 3), "free": {"x": _m(*along), "y": _m(*back), "z": round(less.height, 3)}}
    front = min(w[1] for some in plan.solids.values() for m in some for w in m.verts)
    return out | {"low_table": low, "front_edge": _m(front)[0], "distance_to_sofa": round(SOFA + (PULLED if made.fronts else 0.0), 3)}


def _within(outline: Sequence[Vec2], at: Vec2, s: Sizes) -> Vec2:
    """Half the width and half the depth of the largest rectangle of a top's own proportions that lies within it."""
    (x, y), half = at, (s.width / 2, s.depth / 2)
    share = next(k / 50 for k in range(50, 0, -1) if all(depth_inside((x + i * k / 50 * half[0], y + j * k / 50 * half[1]), outline) >= -1e-9 for i in (-1, 1) for j in (-1, 1)))
    return share * half[0], share * half[1]


def _free(plan: Plan) -> list[dict]:
    """The rectangles of the top that something can stand on: before the pigeonholes, and on them; of an L, its two."""
    v, s = plan.variants, plan.sizes
    if v.shape in ("round", "oval", "free"):
        a, b = _within(plan.outline, (0.0, 0.0), s)
        return [{"x": _m(-a, a), "y": _m(-b, b), "z": round(s.height, 3)}]
    x, y = s.width / 2, s.depth / 2
    if v.shape == "corner":
        k, main, run = s.turn
        side = sorted((k * x, k * (x - run)))
        return [{"x": _m(-x, x), "y": _m(y - main, y), "z": round(s.height, 3)}, {"x": _m(*side), "y": _m(-y, y - main), "z": round(s.height, 3)}]
    boxes = [p.box for p in plan.parts if p.name.startswith("pigeonhole")]
    if not boxes:
        return [{"x": _m(-x, x), "y": _m(-y, y), "z": round(s.height, 3)}]
    lid = next(p.box for p in plan.parts if p.name == "pigeonhole lid")
    front = min(p.box[0][1] for p in plan.parts if p.name.startswith(("pigeonhole", "front pigeonhole", "handle pigeonhole")))
    return [{"x": _m(-x, x), "y": _m(-y, front), "z": round(s.height, 3)}, {"x": _m(lid[0][0], lid[1][0]), "y": _m(lid[0][1], lid[1][1]), "z": round(lid[1][2], 3)}]
