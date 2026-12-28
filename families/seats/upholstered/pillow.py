"""Throw pillows, an asset of their own: their data, options, plan, sidecar and rules. Pure Python.

A pillow lies flat or leans. **One that leans** has its origin where the plane it leans on meets what it stands on, so that it is
put to a sofa by that sofa's `pillow_at` as it is; `lean` asks for the angle there. One that lies has it under its middle. It goes
with every piece of its style, place, cover and colour seed (`colours`); by itself it is simply a pillow.
"""
import math
from dataclasses import asdict, dataclass, replace
from functools import cached_property

from core.furniture.rules import LEVEL, fold_problem
from core.furniture.solids import part_mesh
from core.furniture.soft import Dent, Soft, bowed, folds, squared
from core.furniture.styles import PLACES, STYLES
from core.furniture.styles import colours as shades_of
from core.furniture.styles import finish_colours
from core.mesh import Mesh, Vec2, Vec3, add, bounds, ellipse, scale
from core.rules import Problem, Range
from core.streams import streams

from ..kinds import Odds
from ..piece import Finish, Piece
from .structure import seeded_by

PLAN_VERSION: int = 1
SHAPES: tuple[str, ...] = ("square", "oblong", "round", "bolster")
EDGES: tuple[str, ...] = ("plain", "piped", "flanged", "fringed")
POSES: tuple[str, ...] = ("lying", "leaning")
COVERS: dict[str, str] = {"fabric": "indoor", "leather": "indoor", "canvas": "outdoor"}      # what a sofa is covered in, and where
SINK = 0.010                    # how far its foot is pressed flat, m
PRESSED = 0.006                 # and how far it goes into what it leans on
TRIANGLE_SUGGESTION, TRIANGLE_CEILING = 5_000, 40_000
COARSER_SUGGESTIONS = (2_200, 1_600)      # at levels 1 and 2

SIZES: dict[str, tuple[Vec2, ...]] = {          # what they are sold in, m: (wide, tall), a bolster's (long, across)
    "square": ((0.41, 0.41), (0.46, 0.46), (0.46, 0.46), (0.51, 0.51), (0.56, 0.56)),
    "oblong": ((0.51, 0.31), (0.56, 0.36), (0.61, 0.41), (0.91, 0.36)),
    "round": ((0.36, 0.36), (0.41, 0.41), (0.46, 0.46)),
    "bolster": ((0.46, 0.16), (0.51, 0.18), (0.61, 0.20)),
}
SHAPE_ODDS: Odds = {"square": 5, "oblong": 3, "round": 1.5, "bolster": 1.2}
EDGE_ODDS: dict[str, Odds] = {"square": {"plain": 3, "piped": 3, "flanged": 1.5, "fringed": 1.5}, "oblong": {"plain": 3, "piped": 3, "flanged": 1, "fringed": 1.5},
                              "round": {"plain": 1, "piped": 2, "fringed": 1}, "bolster": {"plain": 1, "piped": 2}}
BUTTONS: dict[str, dict[int, float]] = {"square": {0: 6, 1: 2, 4: 1, 5: 0.6}, "oblong": {0: 6, 2: 1.2, 3: 1}, "round": {0: 1, 1: 3}, "bolster": {0: 1}}
# what a pillow is to the sofa of its style and colour seed
MATCHES: Odds = {"cloth": 1.2, "tone": 2, "accent": 3}
ACCENTS: tuple[str, ...] = ("#c9b037", "#a4452c", "#2f5d62", "#e6dcc6", "#33383d", "#7f8f6a", "#c98a7a")
SPANS: dict[str, dict[str, Range]] = {          # over all, with a hem or a fringe
    "square": {"width": (0.38, 0.68), "thickness": (0.09, 0.24)},
    "oblong": {"width": (0.48, 1.02), "thickness": (0.08, 0.22)},
    "round": {"width": (0.34, 0.56), "thickness": (0.08, 0.20)},
    "bolster": {"width": (0.44, 0.68), "thickness": (0.13, 0.22)},
}


@dataclass(frozen=True)
class PillowSpec:
    """Everything needed to build one pillow. Frozen; invalid values raise ValueError. What is None is the seed's."""

    kind: str = "pillow"
    seed: int = 0
    color_seed: int | None = None
    style: str | None = None
    place: str | None = None
    cover: str | None = None            # of the sofa it goes with
    shape: str | None = None
    edge: str | None = None
    pose: str | None = None
    lean: float | None = None           # degrees off upright, of one that leans

    def __post_init__(self) -> None:
        if self.kind != "pillow":
            raise ValueError(f"a PillowSpec is of a pillow, not {self.kind!r}")
        if self.seed < 0 or (self.color_seed or 0) < 0:
            raise ValueError("seed and color_seed must be non-negative")
        for name, known in (("style", STYLES), ("place", PLACES), ("shape", SHAPES), ("edge", EDGES), ("pose", POSES), ("cover", COVERS)):
            value = getattr(self, name)
            if value is not None and value not in known:
                raise ValueError(f"{name} must be one of {sorted(known)}, not {value!r}")
        if self.cover and self.place not in (None, COVERS[self.cover]):
            raise ValueError(f"no sofa {self.place} is covered in {self.cover}")
        if self.lean is not None and (self.pose == "lying" or not 3.0 <= self.lean <= 35.0):
            raise ValueError(f"a pillow that leans does so by 3 to 35 degrees, and one that lies by none; got {self.lean} and {self.pose}")
        if self.shape and self.edge and self.edge not in EDGE_ODDS[self.shape]:
            raise ValueError(f"a {self.shape} pillow is not made {self.edge}")


@dataclass(frozen=True)
class PillowVariants:
    style: str
    place: str
    cover: str          # of the sofa it goes with; what it is of itself is in the plan's finishes
    shape: str
    edge: str
    buttons: int
    dented: bool        # chopped in at the top, as it is set out in a room
    pose: str
    match: str          # to the sofa it goes with: cloth | tone | accent


@dataclass(frozen=True)
class PillowSizes:
    width: float        # of its cloth, without a hem or a fringe
    height: float
    thick: float
    lean: float         # radians


@dataclass(frozen=True)
class PillowPlan(Piece):
    sizes: PillowSizes

    @cached_property
    def over_all(self) -> tuple[float, float, float]:
        lo, hi = bounds([m for some in self.solids.values() for m in some])
        return hi[0] - lo[0], hi[1] - lo[1], hi[2]


def plan_pillow(spec: PillowSpec) -> PillowPlan:
    seeded = seeded_by(spec)
    place = spec.place or COVERS.get(spec.cover, "indoor")
    cover = spec.cover or ("fabric" if place == "indoor" else "canvas")
    style = spec.style or seeded("style").pick({s: row.places[place] for s, row in STYLES.items()})
    shape = spec.shape or seeded("shape").pick({s: w for s, w in SHAPE_ODDS.items() if spec.edge in (None, *EDGE_ODDS[s])})
    edge = spec.edge or seeded("edge").pick(EDGE_ODDS[shape])
    buttons, dented = seeded("buttons").pick(BUTTONS[shape]), seeded("dent").chance(0.35)
    pose = spec.pose or ("leaning" if spec.lean is not None else seeded("pose").pick(POSES))
    if shape in ("round", "bolster") or buttons or pose == "lying":
        dented = False
    v = PillowVariants(style, place, cover, shape, edge, buttons, dented, pose, seeded("match").pick(MATCHES))
    wide, tall = seeded("size").pick(SIZES[shape])
    body = seeded("body")
    full, lean = body.draw((0.32, 0.44)), body.draw((14.0, 24.0))
    thick = tall if shape == "bolster" else full * min(wide, tall) * (1.1 if shape == "oblong" else 0.92)
    s = PillowSizes(wide, tall, thick, 0.0 if pose == "lying" else math.radians(spec.lean if spec.lean is not None else lean))
    pillow = _pillow(v, s, seeded)
    if pose == "leaning":               # put to the plane it leans on by what of its cloth stands out the furthest
        pillow = replace(pillow, origin=add(pillow.origin, (0.0, (PRESSED - _behind(part_mesh(pillow)[0], s.lean)) / math.cos(s.lean), 0.0)))
    parts = (pillow,)
    return PillowPlan(spec, v, parts, finish(spec, v, seeded), s)


def _pillow(v: PillowVariants, s: PillowSizes, seeded) -> Soft:
    size = seeded("cloth size")
    bow, corner, hem = size.draw((0.010, 0.024)), size.draw((0.012, 0.022)), size.draw((0.028, 0.042))
    cloth = folds(seeded("cloth"), 0.5 if v.shape == "bolster" else 1.5, min(s.width, s.height) / 2)
    extra = {"piped": ("middle",)}.get(v.edge, ())
    up, front = (0.0, math.sin(s.lean), math.cos(s.lean)), (0.0, -math.cos(s.lean), math.sin(s.lean))
    x: Vec3 = (1.0, 0.0, 0.0)
    if v.shape == "bolster":            # a roll that lies along X, its two ends flat
        r = s.height / 2
        ring = tuple(ellipse(r, r, 28))
        at = (-s.width / 2, 0.0, r - 0.8 * SINK) if v.pose == "lying" else (-s.width / 2, *_against(r, r, s.lean))
        return Soft("pillow", "pillow", at, (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), ring, s.width, edge=0.014, crown=(0.024, 0.024), oval=True, full=0.010,
                    folds=replace(cloth, creases=()), piped=("under", "top") if extra else (), filled=25.0, floor=0.0)
    seam = 0.008
    crown = (s.thick - seam) / 2
    if v.shape == "round":
        outline, grid = tuple(ellipse(s.width / 2, s.width / 2, 44)), None
        cloth = replace(cloth, creases=())
    else:
        outline = bowed(s.width, s.height, corner, (bow, bow), 0.03)
        grid = squared(outline)
    dents, spots = [], _buttons(v.buttons, s)
    if v.dented:                        # its upper edge sinks, and its front below that
        deep = 0.09 * s.height
        outline = tuple((a, b - deep * math.exp(-(a / (0.17 * s.width)) ** 2) * max(0.0, 2 * b / s.height) ** 3) for a, b in outline)
        dents.append(Dent(0.0, 0.42 * s.height, 0.10 * s.width, 0.24 * s.height, 0.42 * crown))
    dents += [Dent(a, b, 0.05, 0.05, (0.55 if v.buttons == 1 else 0.38) * crown) for a, b in spots]
    if v.pose == "lying":               # as low as its lower face lies flat
        at, y = (0.0, 0.0, crown - 0.16 * s.thick - SINK), (0.0, 1.0, 0.0)
    else:
        out = add(scale(front, 0.97 * crown), scale(up, s.height / 2 - (SINK + 0.004 + 0.97 * crown * math.sin(s.lean)) / math.cos(s.lean)))
        at, y = out, up
    return Soft("pillow", "pillow", at, x, y, outline, seam, edge=0.0035, crown=(crown, crown), puff=0.5, oval=v.shape == "round", folds=cloth,
                dents=tuple(dents), buttons=spots, piped=extra, cord=0.005, filled=25.0, grid=grid, floor=0.0,
                flange=hem if v.edge == "flanged" else 0.0, fringe=1.1 * hem if v.edge == "fringed" else 0.0)


def _behind(mesh: Mesh, lean: float) -> float:
    """How far a mesh goes past a plane through the origin that leans back."""
    return max(y * math.cos(lean) - z * math.sin(lean) for _, y, z in mesh.verts)


def _against(r: float, high: float, lean: float) -> Vec2:
    """(y, z) of the middle of a roll that lies on the floor and touches a plane leaning back from the origin."""
    z = high - 0.8 * SINK
    return -(r - z * math.sin(lean)) / math.cos(lean), z


def _buttons(count: int, s: PillowSizes) -> tuple[Vec2, ...]:
    a, b = 0.21 * s.width, 0.21 * s.height
    return {0: (), 1: ((0.0, 0.0),), 2: ((-a, 0.0), (a, 0.0)), 3: ((-1.3 * a, 0.0), (0.0, 0.0), (1.3 * a, 0.0)),
            4: ((-a, -b), (a, -b), (a, b), (-a, b)), 5: ((-a, -b), (a, -b), (a, b), (-a, b), (0.0, 0.0))}[count]


def _mixed(one: str, two: str, share: float) -> str:
    """`share` of the way from a colour to another."""
    a, b = ([int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in (one, two))
    return "#" + "".join(f"{round(x + (y - x) * share):02x}" for x, y in zip(a, b))


def finish(spec: PillowSpec, v: PillowVariants, seeded) -> dict[str, Finish]:
    """The colours: from those of the sofa of its style, place, cover and colour seed. Its own seed says how it goes with that, so
    that several on one sofa differ. On leather only one of the sofa's own cloth is leather; the others are fabrics that go with it."""
    fabric = "fabric" if v.place == "indoor" else "canvas"
    surface = v.cover if v.match == "cloth" else fabric
    color_seed = spec.seed if spec.color_seed is None else spec.color_seed
    sofa = finish_colours(v.style, v.place, v.cover, color_seed)[0]
    paint = streams("furniture", "pillow", color_seed)
    dark = sum(int(sofa[i:i + 2], 16) for i in (1, 3, 5)) < 330
    if v.match == "cloth":
        main = sofa
    elif v.match == "tone":
        main = _mixed(sofa, "#f4efe4" if dark else "#2a2622", 0.38)
    else:
        others = [c for c in (*shades_of(v.style, v.place, fabric), *ACCENTS) if _apart(c, sofa) > 90]
        main = paint("accent", spec.seed).pick(others)
    light = sum(int(main[i:i + 2], 16) for i in (1, 3, 5)) > 480
    trim = {"cloth": main, "tone": _mixed(main, "#2a2622", 0.45), "accent": sofa if _apart(sofa, main) > 60 else "#e6dcc6"}
    second = trim[paint("trim", spec.seed).pick(("cloth", "tone", "accent", "accent"))]
    if v.edge == "fringed" and second == main:
        second = _mixed(main, "#2a2622" if light else "#f4efe4", 0.25)
    return {"pillow": Finish(surface, (main, second))}


def _apart(one: str, two: str) -> float:
    return math.dist(*([int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in (one, two)))


# ---------- the sidecar and the rules --------------------------------------------------

def plan_to_dict(plan: PillowPlan) -> dict:
    v, s, (x, y, z) = plan.variants, plan.sizes, plan.over_all
    return {
        "version": PLAN_VERSION, "family": "seats", "spec": asdict(plan.spec), "kind": "pillow", "style": v.style, "place": v.place,
        "variants": asdict(v),
        "dimensions": {"width": round(x, 3), "depth": round(y, 3), "height": round(z, 3), "side": [round(s.width, 3), round(s.height, 3)],
                       "thickness": round(s.thick, 3)},
        "pose": v.pose, "lean_degrees": round(math.degrees(s.lean), 1), "weight_kg": round(plan.weight[0], 2), "materials": plan.materials,
    }


def pillow_problem(plan: PillowPlan) -> Problem | None:
    folded = fold_problem([p for p in plan.parts if plan.variants.shape != "bolster"], lambda part: part_mesh(replace(part, floor=None))[0])        # as it was before it lay down
    if folded:
        return folded
    low = min(v[2] for m in plan.solids["pillow"] for v in m.verts)
    if abs(low) > 10 * LEVEL:
        return Problem("pillow", "off the ground" if low > 0 else "below the ground", f"its lowest point is at z = {low:.5f}")
    if plan.variants.pose == "leaning":
        out = _behind(plan.solids["pillow"][0], plan.sizes.lean)
        if not 0.0 < out < 2 * PRESSED:
            return Problem("pillow", "floats" if out < 0 else "sinks into what it leans on", f"by {abs(out) * 1000:.0f} mm")
    s = plan.sizes
    for name, value in (("width", plan.over_all[0]), ("thickness", s.thick)):
        lo, hi = SPANS[plan.variants.shape][name]
        if not lo <= value <= hi:
            return Problem("pillow", "unlike a measured one", f"its {name} is {value:.3f}, not {lo} to {hi}")
    return None


def size_ranges(plan: PillowPlan) -> tuple[Range, Range, Range]:
    """The least and the most it may measure, over all."""
    s, wide = plan.sizes, SPANS[plan.variants.shape]["width"]
    if plan.variants.pose == "lying":
        return wide, (0.8 * s.height, s.height + 0.12), (0.4 * s.thick, 1.2 * s.thick + 0.02)
    return wide, (0.5 * s.thick, s.height * math.sin(s.lean) + 1.5 * s.thick + 0.05), (0.75 * s.height, s.height + 0.10)


