"""The framed builds: an open frame, low and leaning, with loose cushions on its seat and against its back. `joined` and `tube` are a
chair's or a bench's (`../recipes/`) made wide; the others are in `garden.py`. Pure Python."""
import math
from dataclasses import replace

from core.furniture.parts import Bar, Shape, Slab, beside, rests
from core.furniture.soft import Dent, Soft, bowed, folds, squared
from core.furniture.solids import part_mesh
from core.mesh import Vec3, add, bounds, scale
from core.streams import Streams

from ..back import WOVEN
from ..recipes import RECIPES
from ..structure import Sizes, Variants
from .garden import FRAMES, Frame
from .recipes import PRESS, X, Y, Lean, Made, Place, even
from .structure import SoftSizes, SoftVariants

LOOSE = 0.03            # how far a cushion's cloth may swell into what is round it, m


def framed(v: SoftVariants, s: SoftSizes, seeded: Streams) -> Made:
    chair, size = frame_of(v, s)
    if v.build in FRAMES:
        frame = FRAMES[v.build](v, s, chair, seeded)
    else:
        parts = tuple(RECIPES[v.build](chair, size, seeded))
        arms = [bounds(part_mesh(p)) for p in parts if p.name in ("arm left", "arm right")]
        frame = Frame(parts, -size.depth / 2 - 0.012, min(-arms[0][1][0], arms[1][0][0]) - 0.004, size.height + 0.03)
    parts, front, half, top = frame.parts, frame.front, frame.half, frame.top
    solids = {p.name: part_mesh(p) for p in parts}
    slats = [p for p in parts if p.name.startswith("seat slat") or p.name == "seat"]
    deck = bounds([m for p in slats for m in solids[p.name]])[1][2]
    up, behind = (0.0, math.sin(s.lean), math.cos(s.lean)), (0.0, math.cos(s.lean), -math.sin(s.lean))
    # the back's cushions lie on the foremost of what the back is made of, above the seat
    backs = [p for p in parts if p.role in ("back", "frame", "swivel") and p.name.startswith(("leg rear", "back post", "back frame", "side", "crest", "low rail", "slat ", "upright",
                                                                                      "mid post", "cross ", "panel")) and p.name not in ("cross front", "cross rear")]
    level = [_along(q, up, behind) for p in backs for m in solids[p.name] for q in m.verts
             if q[2] > deck + 0.10 and abs(q[0]) < half - 0.01 and q[1] > 0]
    plane = min(out for _, out in level)
    y1 = _at(plane, deck + 0.05, up, behind)
    made: list[Shape] = list(parts)
    round_ = tuple(beside(p.name, LOOSE) for p in parts if p not in slats)
    count = 1 if v.seat == "one" else v.persons
    for k, (a, b) in enumerate(even(-half, half, count)):
        shape = bowed(b - a - 0.003, y1 - front, 0.03, (-0.004, 0.0))
        held = (*(((-1.0, 0.0),) if k else ()), *(((1.0, 0.0),) if k < count - 1 else ()))
        under = [p for p in slats if p.box[0][0] < b - 0.03 and p.box[1][0] > a + 0.03 and p.box[0][1] < y1 - 0.03]
        made.append(Soft(f"cushion {k}", "cushion", ((a + b) / 2, (front + y1) / 2, deck - 0.001), X, Y, shape, 0.72 * s.cushion,
                         (*(rests(p.name, 0.01) if p in under else beside(p.name, 0.01) for p in slats), *round_, *((beside(f"cushion {k - 1}", PRESS),) if k else ())), edge=0.009,
                         crown=(0.0, 0.28 * s.cushion), full=0.010, pressed=((0.0, 1.0), *held), blind=("under",),
                         dents=(Dent(0.0, (y1 - front) / 2 - 0.5 * s.loose, 2.0, 0.6 * s.loose, 0.014),),
                         folds=folds(seeded("cushion cloth", "", k), 1.0, 0.28), piped=("top",) if v.piping != "none" else (), grid=squared(shape)))
    start = (deck + s.cushion - 0.016 + 0.4 * s.loose * -math.sin(s.lean) - _z(plane, 0.0, up, behind)) / math.cos(s.lean)
    tall = (top + 0.02 - _z(plane, 0.0, up, behind)) / math.cos(s.lean) - start
    for k, (a, b) in enumerate(even(-half + 0.006, half - 0.006, v.persons)):
        shape = bowed(b - a - 0.003, tall, 0.04, (0.004, 0.006))
        at = add(scale(up, start + tall / 2), scale(behind, plane + 0.0015))
        held = (*(((-1.0, 0.0),) if k else ()), *(((1.0, 0.0),) if k < v.persons - 1 else ()))
        made.append(Soft(f"back cushion {k}", "cushion", ((a + b) / 2, *at[1:]), X, up, shape, 0.45 * s.loose,
                         (*(rests(p.name, LOOSE) for p in _touched(backs, solids, plane, up, behind, (a, b), start, tall)),
                          *(j for j in round_), *(beside(f"cushion {n}", PRESS) for n in range(count)),
                          *((beside(f"back cushion {k - 1}", PRESS),) if k else ())), edge=0.009,
                         crown=(0.0, 0.55 * s.loose), puff=0.56, full=0.010, pressed=held, blind=("under",),        # flat, or it would show through thin slats
                        
                         folds=folds(seeded("back cushion cloth", "", k), 1.2, 0.25), piped=("top",) if v.piping != "none" else (), grid=squared(shape)))
    foot = add(scale(behind, plane - s.loose + 0.006), scale(up, start))
    room = min(0.3, half / 2 if v.persons > 1 else half)
    spots = (0.0,) if v.persons == 1 else (-half + room, half - room)
    return Made(tuple(_once(p) for p in made), tuple(Place(((a + b) / 2, 0.0)) for a, b in even(-half, half, v.persons)),
                tuple(Lean(x, foot[1:], s.lean, top) for x in spots), 2 * half)


def _once(part: Shape) -> Shape:
    """A part with one joint to each other: the first it names."""
    seen = {}
    for j in part.joins:
        seen.setdefault((j.to, j.how) if isinstance(part, Bar) else j.to, j)
    return replace(part, joins=tuple(seen.values()))


def _along(p: Vec3, up: Vec3, behind: Vec3) -> tuple[float, float]:
    return sum(a * b for a, b in zip(p, up)), sum(a * b for a, b in zip(p, behind))


def _z(plane: float, along: float, up: Vec3, behind: Vec3) -> float:
    return plane * behind[2] + along * up[2]


def _at(plane: float, z: float, up: Vec3, behind: Vec3) -> float:
    """The y of a plane of the back at a height."""
    return plane * behind[1] + (z - plane * behind[2]) / up[2] * up[1]


def _touched(backs, solids, plane, up, behind, span, start, tall) -> list[Bar | Slab]:
    """Which parts of the back reach that plane where the cushion is: one of them, the foremost."""
    best = None
    for p in backs:
        for m in solids[p.name]:
            for q in m.verts:
                v, out = _along(q, up, behind)
                if span[0] + 0.05 < q[0] < span[1] - 0.05 and start + 0.05 < v < start + tall - 0.05 and (best is None or out < best[0]):
                    best = (out, p)
    return [best[1]] if best else []


def frame_of(v: SoftVariants, s: SoftSizes) -> tuple[Variants, Sizes]:
    """The chair or bench whose frame this is, or whose back it has."""
    build = v.build
    deck = s.seat - s.cushion
    metal = v.frame in ("metal", "steel")
    leg = 0.030 if metal else 0.050
    width = v.persons * s.share + (0.09 if metal else 0.10)
    weave = {"woven": "broad", "cords": "upright", "lines": "across"}.get(v.fill, "none")
    top = "wood" if metal and v.fill not in WOVEN else v.frame
    chair = Variants(v.style, v.place, build, v.legs, v.fill, "slatted", True, "none", weave, "square", v.frame, top,
                     "none", "none", v.persons, False)
    depth = s.depth + 0.6 * s.loose + 0.05
    high = max(s.height - 0.03, s.arm + 0.14)       # the arms end under the rail that crowns the back
    return chair, Sizes(width, width, depth, deck, high, s.lean, 0.0, leg, math.radians(2.0 if not metal else 4.0), s.arm - deck, 0.03, None,
                        0.0, None)

