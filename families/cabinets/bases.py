"""What a case stands on: boards round its foot, legs, or a frame of metal. Pure Python.

Each is made for a case whose underside is at `s.base`, over the rectangle `foot`, and rests under its part `bottom`.
"""
import math

from core.furniture.boards import Assembly, Shelf, board, shaped
from core.furniture.lines import Profile, bent
from core.furniture.members import SHAPES, TURNINGS, leg
from core.furniture.parts import FIRST, LAST, Bar, Shape, rests, sunk
from core.mesh import Vec2
from core.streams import Streams

from .kinds import LEGS, Range
from .layout import Rect
from .structure import Sizes, Variants

UP = (0.0, 0.0, 1.0)
BUN: Profile = ((0, 0.60), (0.10, 0.80), (0.34, 1.0), (0.58, 0.92), (0.76, 0.62), (0.84, 0.50), (0.90, 0.66), (1, 0.66))
CORNERS = (("front left", -1, -1), ("front right", 1, -1), ("rear left", -1, 1), ("rear right", 1, 1))
FAR = 1.50              # a longer case has a leg in the middle too, m
UNDER = "bottom"


def make_base(asm: Assembly, v: Variants, s: Sizes, seeded: Streams, foot: Rect, low_shelf: bool) -> Shelf | None:
    """`foot`: x from, x to, y from, y to. Gives the shelf low between its legs, if it has one."""
    size, shape, runners = seeded("base size"), seeded("bracket shape").pick(("ogee", "arc", "straight")), seeded("metal runners").chance(0.4)
    a, b, c = size.share(), size.share(), size.share()          # what each measures, as shares of ranges of its own
    if v.base in ("plinth", "skirting"):
        _plinth(asm, v, s, foot, _of((0.020, 0.055), a), _of((0.006, 0.012), b))
    elif v.base == "bracket":
        _bracket(asm, s, foot, shape, _of((0.10, 0.15), a), _of((0.35, 0.50), b), _of((0.002, 0.008), c))
    elif v.base in LEGS:
        return _legs(asm, v, s, foot, low_shelf, _of((0.0, 0.012), a), _of((0.03, 0.07), b))
    elif v.base == "metal":
        return _metal(asm, s, foot, low_shelf, runners and s.base > 0.10, _of((0.008, 0.05), a))
    elif v.base == "hairpin":
        _hairpin(asm, s, foot, _of((0.015, 0.05), a), _of((0.075, 0.105), b), _of((0.02, 0.05), c))
    elif v.base == "castors":
        _castors(asm, s, foot)
    elif v.base == "sled":
        _sled(asm, s, foot, _of((0.03, 0.16), a), _of((1.3, 2.6), b))
    return None


def _of(span: Range, share: float) -> float:
    return span[0] + (span[1] - span[0]) * share


def _round(asm: Assembly, foot: Rect, z1: float, thick: float, fronts, edge: float) -> None:
    """Four boards round a rectangle, the front one `fronts(name)`."""
    x0, x1, y0, y1 = foot
    asm.house(fronts("base front"))
    for name, a in (("left", x0), ("right", x1 - thick)):
        asm.house(board(f"base {name}", "frame", (a, y0 + thick - 0.001, 0.0), (a + thick, y1 - thick + 0.001, z1), "x", edge, "y"))
    asm.house(board("base rear", "frame", (x0, y1 - thick, 0.0), (x1, y1, z1), "y", edge))


def _plinth(asm: Assembly, v: Variants, s: Sizes, foot: Rect, back: float, out: float) -> None:
    x0, x1, y0, y1 = foot
    if v.base == "plinth":          # set back, in the shade of the case
        back = min(back, 0.10 * (y1 - y0))      # or a shallow piece would fall over it
        side = min(back, 0.03)
        at, edge = (x0 + side, x1 - side, y0 + back, y1 - 0.01), 0.0015
    else:                           # a skirting that stands out, its head rounded
        at, edge = (x0 - out, x1 + out, y0 - out, y1), 0.005
    _round(asm, at, s.base, 0.018, lambda name: board(name, "frame", (at[0], at[2], 0.0), (at[1], at[2] + 0.018, s.base), "y", edge, rim=2),
           edge)


def _bracket(asm: Assembly, s: Sizes, foot: Rect, form: str, wide: float, belly: float, out: float) -> None:
    """Feet cut from the boards round the foot, their inner sides in a double curve."""
    x0, x1, y0, y1 = foot[0] - out, foot[1] + out, foot[2] - out, foot[3]
    z = s.base

    def cut(a: float, b: float) -> tuple[Vec2, ...]:
        """The outline of a side from a to b, its middle cut away."""
        reach = min(wide, 0.36 * (b - a))
        high = z * (1 - belly)
        curve = {"ogee": ((0.0, 0.0), (0.04, 0.18), (0.16, 0.36), (0.34, 0.46), (0.46, 0.58), (0.52, 0.76), (0.66, 0.93), (1.0, 1.0)),
                 "arc": tuple((1 - math.cos(t * math.pi / 12), math.sin(t * math.pi / 12)) for t in range(7)),
                 "straight": ((0.0, 0.0), (0.5, 1.0))}[form]
        left = [(a + reach * (0.62 + 0.38 * p), high * q) for p, q in curve]
        right = [(a + b - u, w) for u, w in left]
        return ((a, 0.0), *left, *right[::-1], (b, 0.0), (b, z), (a, z))
    t = 0.020
    asm.house(shaped("base front", "frame", "y", y0, y0 + t, cut(x0, x1), 0.002))
    for name, a in (("left", x0), ("right", x1 - t)):
        asm.house(shaped(f"base {name}", "frame", "x", a, a + t, cut(y0 + t - 0.001, y1), 0.002, "y"))


def _legs(asm: Assembly, v: Variants, s: Sizes, foot: Rect, low_shelf: bool, inset: float, set_in: float) -> Shelf | None:
    x0, x1, y0, y1 = foot
    t = s.leg * (1.12 if x1 - x0 > 0.75 else 1.0)
    if v.base == "splayed":
        inset = set_in + math.tan(math.radians(s.splay)) * s.base * 0.4
    if v.base == "bun":
        inset = 0.006
    x, y = (x1 - x0) / 2 - inset - t / 2, (y1 - y0) / 2 - inset - t / 2
    middle, z = (y0 + y1) / 2, s.base
    out = math.tan(math.radians(s.splay)) * z if v.base == "splayed" else 0.0
    shape = TURNINGS[v.turning] if v.base == "turned" else BUN if v.base == "bun" else SHAPES["round" if v.base == "splayed" else v.base]
    if v.base == "turned" and z > 0.25:     # a block at its head, where the rails meet it
        shape = tuple((0.72 * a, b) for a, b in shape[:-1]) + ((0.725, 0.62), (0.75, 1.0), (1.0, 1.0))
    legs = []
    for name, kx, ky in CORNERS:
        head = (kx * x, middle + ky * y, z)
        ground = (head[0] + kx * out, min(head[1] + ky * out, y1 - 0.3 * t) if ky > 0 else head[1] - out, 0.0)
        legs.append(leg(f"leg {name}", ground, head, t, shape, (rests(UNDER),), v.base in ("square", "tapered")))
    asm.add(*legs)
    if x1 - x0 > FAR and v.base != "bun":
        for name, ky in (("front", -1), ("rear", 1)):
            at = middle + ky * y
            asm.add(leg(f"leg middle {name}", (0.0, at, 0.0), (0.0, at, z), 0.9 * t, shape, (rests(UNDER),), v.base in ("square", "tapered")))
    if not low_shelf:
        return None
    rung = 0.34 * z
    for side, k in (("left", 0), ("right", 1)):
        a, b = legs[k], legs[k + 2]
        asm.add(Bar(f"rail {side}", "frame", ((a.path[0][0], a.path[-1][1], rung), (a.path[0][0], b.path[-1][1], rung)), 0.016, 0.026, UP,
                    (sunk(a.name, FIRST), sunk(b.name, LAST)), False))
    keep = y - t / 2 - 0.003
    asm.house(board("low shelf", "body", (-x - 0.004, middle - keep, rung + 0.013), (x + 0.004, middle + keep, rung + 0.013 + 0.016), "z", 0.003, rim=2,
                    joins=(rests("rail left"), rests("rail right"))), ())
    for name, ky in (("front", -1), ("rear", 1)):               # and rails under the case
        at, first = middle + ky * y, 0 if ky < 0 else 2
        asm.add(Bar(f"rail {name}", "frame", ((-x, at, z - 0.022), (x, at, z - 0.022)), 0.016, 0.030, UP,
                    (sunk(legs[first].name, FIRST), sunk(legs[first + 1].name, LAST)), False))
    top = rung + 0.013 + 0.016
    return Shelf("low shelf", -x - 0.004, x + 0.004, middle - keep, middle + keep, top, z - 0.037 - top)


def _metal(asm: Assembly, s: Sizes, foot: Rect, low_shelf: bool, low: bool, inset: float) -> Shelf | None:
    """Four square tubes and the rails between their heads."""
    x0, x1, y0, y1 = foot
    t = s.leg
    x, y = (x1 - x0) / 2 - inset - t / 2, (y1 - y0) / 2 - 0.4 * inset - t / 2
    middle, z = (y0 + y1) / 2, s.base
    for name, kx, ky in CORNERS:
        at = (kx * x, middle + ky * y)
        asm.add(Bar(f"leg {name}", "frame", ((*at, 0.0), (*at, z)), t, t, (0.0, 1.0, 0.0), (rests(UNDER),), False, level=(FIRST, LAST), edge=0.002))
    rails = [("front", (-x, middle - y), (x, middle - y), "front left", "front right"), ("rear", (-x, middle + y), (x, middle + y), "rear left", "rear right"),
             ("left", (-x, middle - y), (-x, middle + y), "front left", "rear left"), ("right", (x, middle - y), (x, middle + y), "front right", "rear right")]
    for name, a, b, one, two in rails:
        asm.add(_between(f"rail {name}", (*a, z - 0.45 * t), (*b, z - 0.45 * t), 0.7 * t, 0.9 * t, f"leg {one}", f"leg {two}"))
    if low or low_shelf:                # and low down at the two ends
        h = 0.30 * z if low_shelf else max(0.02, 0.18 * z)
        for name, a, b, one, two in rails[2:]:
            asm.add(_between(f"runner {name}", (*a, h), (*b, h), 0.7 * t, 0.7 * t, f"leg {one}", f"leg {two}"))
        if low_shelf:
            on = (rests("runner left"), rests("runner right"))
            asm.house(board("low shelf", "body", (-x - 0.3 * t, middle - y + 0.55 * t, h + 0.35 * t), (x + 0.3 * t, middle + y - 0.55 * t, h + 0.35 * t + 0.016),
                            "z", 0.002, joins=on), ())
            top = h + 0.35 * t + 0.016
            return Shelf("low shelf", -x - 0.3 * t, x + 0.3 * t, middle - y + 0.55 * t, middle + y - 0.55 * t, top, z - 0.9 * t - top)
    return None


def _between(name: str, a, b, wide: float, tall: float, one: str, two: str) -> Bar:
    """A tube between two uprights, its ends a hair short of their middles."""
    length = math.dist(a, b)
    cut = (0.5 * wide + 0.002) / length
    path = tuple(tuple(p + (q - p) * k for p, q in zip(a, b)) for k in (cut, 1 - cut))
    return Bar(name, "frame", path, wide, tall, UP, (sunk(one, FIRST), sunk(two, LAST)), False, edge=0.002)


def _hairpin(asm: Assembly, s: Sizes, foot: Rect, inset: float, wide: float, lean: float) -> None:
    """Legs of a rod bent like a hairpin, on a plate each."""
    x0, x1, y0, y1 = foot
    lean = min(lean, inset)                 # its feet stay under the case
    r, z, middle = s.leg / 2, s.base, (y0 + y1) / 2
    places = [(name, kx, ky) for name, kx, ky in CORNERS]
    if x1 - x0 > FAR + 0.15:
        places += [("middle front", 0, -1), ("middle rear", 0, 1)]
    for name, kx, ky in places:
        x, y = kx * ((x1 - x0) / 2 - inset - wide), middle + ky * ((y1 - y0) / 2 - inset - 0.016)
        plate = 0.004
        a = (x + (kx or 1) * wide, y, z - plate - 0.0003)
        b = (x, y, z - plate - 0.0003)
        tip, way = x + (kx * (wide + lean) if kx else wide / 2), 1.0 if a[0] > b[0] else -1.0
        line = bent((a, *((tip + k * way * 0.021, y, r) for k in (1, 0, -1)), b), 0.0145, 6)         # flat where it stands
        left, right = sorted((a[0], b[0]))
        asm.house(board(f"plate {name}", "frame", (left - 0.016, y - 0.014, z - plate), (right + 0.016, y + 0.014, z), "z", 0.001, joins=(rests(UNDER),)), ())
        asm.add(Bar(f"leg {name}", "frame", line, s.leg, s.leg, (0.0, 1.0, 0.0), (rests(f"plate {name}", 0.006),),
                    True, sides=8, solid=True))


def _castors(asm: Assembly, s: Sizes, foot: Rect) -> None:
    """Four twin wheels, each pair on an axle through a hood under a plate."""
    x0, x1, y0, y1 = foot
    z, plate = s.base, 0.003
    r = min(s.leg / 2, 0.40 * z)
    inset = r + 0.012
    for name, kx, ky in CORNERS:
        x, y = (x1 - inset if kx > 0 else x0 + inset), (y1 - inset if ky > 0 else y0 + inset)
        asm.house(board(f"plate {name}", "frame", (x - 0.022, y - 0.022, z - plate), (x + 0.022, y + 0.022, z), "z", 0.001, joins=(rests(UNDER),)), ())
        hood = ((y - 0.5 * r, 0.6 * r), (y + 0.5 * r, 0.6 * r), (y + 0.9 * r, 1.5 * r), (y + 0.6 * r, z - plate), (y - 0.6 * r, z - plate), (y - 0.9 * r, 1.5 * r))
        asm.add(shaped(f"hood {name}", "frame", "x", x - 0.005, x + 0.005, hood, 0.001, "y", joins=(rests(f"plate {name}"),)))
        held = (rests(f"hood {name}", 0.006), sunk(f"wheel {name} left", FIRST), sunk(f"wheel {name} right", LAST))
        asm.add(Bar(f"axle {name}", "frame", ((x - 0.013, y, r), (x + 0.013, y, r)), 0.007, 0.007, UP, held, True, sides=8, solid=True))
        for side, k in (("left", -1), ("right", 1)):
            path = tuple((x + k * d, y, r) for d in (0.006, 0.008, 0.016, 0.018))
            asm.add(Bar(f"wheel {name} {side}", "feet", path, 2 * r, 2 * r, UP, (), True, (0.90, 1.0, 1.0, 0.90), sides=20))


def _sled(asm: Assembly, s: Sizes, foot: Rect, over: float, bend: float) -> None:
    """Two closed frames across the case, on the floor."""
    x0, x1, y0, y1 = foot
    t, middle, z = s.leg, (y0 + y1) / 2, s.base
    x, y = (x1 - x0) / 2 - min(over, 0.12 * (x1 - x0)) - t, (y1 - y0) / 2 - 0.008 - t / 2
    for name, k in (("left", -1), ("right", 1)):
        start = (k * x, middle, t / 2)
        ring = [(k * x, middle - y, t / 2), (k * x, middle - y, z - t / 2), (k * x, middle + y, z - t / 2), (k * x, middle + y, t / 2)]
        line = bent((start, *ring, start), bend * t, 5)[:-1]
        ups = tuple((0.0, a[2] - b[2], b[1] - a[1]) for a, b in zip((line[-1], *line), (*line[1:], line[0])))
        asm.add(Bar(f"sled {name}", "frame", line, 1.5 * t, t, joins=(rests(UNDER),), round=False, closed=True, ups=ups, edge=0.002))
    asm.add(Bar("rail", "frame", ((-x, middle, z - t / 2), (x, middle, z - t / 2)), 0.8 * t, 0.7 * t, UP, (sunk("sled left", FIRST), sunk("sled right", LAST)),
                False, edge=0.002))


def runners(parts: list[Shape]) -> list[str]:
    """What lies on the floor along its length."""
    return [p.name for p in parts if isinstance(p, Bar) and p.closed and p.name.startswith("sled")]


