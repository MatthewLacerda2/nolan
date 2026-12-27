"""A solid seat that holds everything: legs sunk in it from below, the back's posts and spindles from above."""
import math

from core.mesh import Vec3, add, scale
from core.streams import Streams

from ..arms import short_arms
from ..back import Field, Holders, fill
from ..base import SHAPES, TURNINGS, board, inside, leg, stretchers
from ..kinds import Range
from ..lines import along, oval
from ..parts import FIRST, LAST, Bar, Shape, rests, sunk
from ..structure import Sizes, Variants

OUTLINES = {"shield": (2.7, 0.16), "round": (2.15, 0.03), "square": (5.0, 0.09)}    # squareness, narrower behind


def stick(v: Variants, s: Sizes, seeded: Streams) -> list[Shape]:
    pad = v.seat == "pad"
    thick, dish = s.board, seeded("dish").draw((0.004, 0.009))
    squareness, narrower = OUTLINES[v.outline]
    outline = oval(s.width, s.depth, squareness, narrower)
    top = s.seat - (0.028 if pad else 0.0)
    dish = 0.0 if pad else dish
    f, post = field_of(v, s, seeded, outline, top)
    parts: list[Shape] = [board(outline, top, thick, (), min(0.45 * thick, 0.012), dish)]
    sunk_to = top - dish - 0.45 * (thick - dish)           # where a leg ends, well inside
    if v.legs in ("star", "pedestal"):
        parts += column(v.legs, (0.0, s.width, (0.52, 0.58)), (0.019, 0.025), seeded, sunk_to)
    else:
        parts += _legs(v, s, seeded, sunk_to, f.y - 0.55 * post)
    if pad:
        inner = tuple(((0.82 if v.arms else 0.97) * x, 0.97 * y) for x, y in outline)     # clear of the arms' posts
        inner = tuple((x, min(p, f.y - 0.7 * post)) for x, p in inner)
        parts.append(board(_spaced(inner), s.seat, 0.030, (rests("seat", 0.004),), 0.009, -0.007, "pad", "pad"))
    return parts + back_of(v, s, seeded, f, post, outline, dish, thick)


def _spaced(outline: tuple, least: float = 0.012) -> tuple:
    """An outline without the points that stand too close to the one before for an edge to be rounded there."""
    out = [outline[0]]
    for p in outline[1:]:
        if min(math.dist(p, out[-1]), math.dist(p, out[0])) > least:
            out.append(p)
    return tuple(out)


def _legs(v: Variants, s: Sizes, seeded: Streams, top: float, behind: float) -> list[Shape]:
    """Four legs, the rear ones before what stands in the seat at `behind`."""
    place = seeded("leg places")
    across, fore = place.draw((0.58, 0.69)), place.draw((0.56, 0.67))
    shape = (TURNINGS[seeded("leg turning").pick(tuple(TURNINGS))] if v.legs == "turned" else SHAPES[v.legs])
    if v.outline == "round":
        across, fore = 0.86 * across, 0.86 * fore
    out = math.tan(s.splay) * top
    legs = []
    ahead, back = -fore * s.depth / 2, min(fore * s.depth / 2, behind - 0.62 * s.leg)
    for y, side in ((-1, "front"), (1, "rear")):
        for x, hand in ((-1, "left"), (1, "right")):
            head = (x * across * s.width / 2 * (1.0 if y < 0 else 0.92), ahead if y < 0 else back, top)
            # the rear legs rake back more than the front ones do forward
            foot = (head[0] + x * out * 0.8, head[1] + y * out * (0.75 if y < 0 else 1.15), 0.0)
            legs.append(leg(f"leg {side} {hand}", foot, head, s.leg, shape, (sunk("seat", LAST),), False))
    low = seeded("stretcher height").draw((0.36, 0.48)) * s.seat
    return legs + stretchers(v.stretchers, legs, low, 0.58 * s.leg, 0.58 * s.leg, True)


def column(legs: str, wide: tuple[float, float, Range], thick: Range, seeded: Streams, top: float) -> list[Shape]:
    """One foot in the middle: a round plate that runs up into its column, or a column on a star of four or five. The
    foot reaches out by a, and b times what is drawn from a range, of `wide`; the column by what is drawn from `thick`."""
    size = seeded("foot")
    reach, r = wide[0] + wide[1] * size.draw(wide[2]), size.draw(thick)
    head = ((top - 0.035, r), (top - 0.024, 0.09), (top, 0.09))
    if legs == "pedestal":
        flare = size.draw((0.05, 0.16))
        foot = [(0.0, 0.985 * reach), (0.003, reach), (0.008, reach), (0.013, 0.97 * reach)]
        foot += [(0.014 + flare * t ** 1.7, r + (0.93 * reach - r) * (1 - t) ** 2.2)
                 for t in (0.12, 0.25, 0.4, 0.55, 0.7, 0.85, 1.0)]
        line = (*foot, *head)
        return [spun("column", line, reach, ("first",))]
    hub = 0.055 + size.draw((0.0, 0.03))
    line = ((hub - 0.03, 0.9 * r), (hub - 0.026, 1.6 * r), (hub + 0.026, 1.6 * r), (hub + 0.032, r), *head)
    count = seeded("star arms").pick((4, 4, 5))
    parts: list[Shape] = [spun("column", line, 0.09, ())]
    for k in range(count):
        a = 2 * math.pi * k / count + (math.pi / 4 if count == 4 else -math.pi / 2)
        way: Vec3 = (math.cos(a), math.sin(a), 0.0)
        tip = add(scale(way, 1.06 * reach), (0.0, 0.0, 0.022))
        line = (add(scale(way, 0.022), (0.0, 0.0, hub)), add(scale(way, 0.5 * reach), (0.0, 0.0, 0.55 * hub + 0.012)), tip)
        parts.append(Bar(f"foot arm {k}", "frame", line,
                         0.030, 0.022, (0.0, 0.0, 1.0), (sunk("column", FIRST, 0.05),), False, (1.0, 0.95, 0.8), eased=(LAST,)))
        at = add(scale(way, 1.0 * reach), (0.0, 0.0, 0.0))
        parts.append(Bar(f"glide {k}", "feet", (at, add(at, (0.0, 0.0, 0.02))), 0.024, 0.024, (0.0, 1.0, 0.0),
                         (sunk(f"foot arm {k}", LAST),), level=(FIRST,)))
    return parts


def spun(name: str, line: tuple, widest: float, level: tuple[str, ...]) -> Bar:
    """A round part standing on the axis, from (height, radius) points."""
    return Bar(name, "frame", tuple((0.0, 0.0, z) for z, _ in line), 2 * widest, 2 * widest, (0.0, 1.0, 0.0),
               (sunk("seat", LAST),), sizes=tuple(r / widest for _, r in line), sides=32, level=level)


def field_of(v: Variants, s: Sizes, seeded: Streams, outline: tuple, top: float) -> tuple[Field, float]:
    """Where the back stands, and how thick its posts are."""
    size = seeded("stick back")
    post, flare = s.leg * size.draw((0.52, 0.64)), size.draw((1.0, 1.14))
    if v.frame in ("metal", "steel"):
        post = 0.018
    curve = s.curve * (1.0 if v.back == "bow" else 0.62)
    # its middle, `curve` further back, stands on the seat too
    y = s.depth / 2 - (0.034 + curve if v.outline != "square" else max(0.034 + 0.5 * curve, 0.008 + curve))
    low = min(0.44 * s.width, inside(outline, y, 0.028))
    return Field(y, top, s.lean, low, low * flare, (s.height - top) / math.cos(s.lean), curve), post


def back_of(v: Variants, s: Sizes, seeded: Streams, f: Field, post: float, outline: tuple, dish: float, thick: float
          ) -> list[Shape]:
    sink = dish + 0.45 * (thick - dish)
    parts: list[Shape] = []
    if v.back == "bow":
        parts += _bow(f, seeded, sink, 0.62 * post + 0.006)
        left = right = "bow"
    else:
        left, right = "post left", "post right"
        shape = ((0, 0.9), (0.2, 1.1), (0.55, 1.0), (1, 0.72))
        joins = (sunk("seat", FIRST), *(() if v.back == "ladder" else (sunk("crest", LAST, 0.16),)))
        for x, name in ((-1, left), (1, right)):
            a, b = f.at(x * f.half(0.0), -sink), f.at(x * f.high, f.top - 0.022)
            path, sizes = along(a, b, shape)
            parts.append(Bar(name, "frame", path, post, post, joins=joins, sizes=sizes, sides=10))
        stands = v.back in ("spindles", "slats", "splat")
        pad = 0.03 if v.seat == "pad" else 0.0
        h = Holders(left, right, post, 0.62 * post, 1.12 * post, pad + (0.02 if stands else 0.35 * f.top),
                    "seat" if stands else None, sink, taper=0.8, over=0.012 + 0.5 * post)
        parts += fill(v, f, h, seeded)
    if v.arms:
        parts += short_arms(f, s, seeded, left, right, parts, outline, f.z - sink)
    return parts


def _bow(f: Field, seeded: Streams, sink: float, thick: float) -> list[Shape]:
    """A steamed hoop from side to side of the seat, and the spindles inside it."""
    square = 2.45
    line = [f.at(-f.low, -sink), f.at(-f.low, 0.06)]

    def spot(a: float) -> tuple[float, float]:
        e = 2 / square
        v = 0.10 + (f.top - 0.10 - thick / 2) * abs(math.sin(a)) ** e
        return -math.copysign(abs(math.cos(a)) ** e, math.cos(a)) * f.half(v), v
    turns = 26
    line += [f.at(*spot(math.pi * k / turns)) for k in range(turns + 1)]
    line += [f.at(f.low, 0.06), f.at(f.low, -sink)]
    bow = Bar("bow", "frame", tuple(line), thick, thick, joins=(sunk("seat", FIRST), sunk("seat", LAST)))
    some = seeded("bow spindles")
    count, thin = round(some.draw((5.6, 9.4))), some.draw((0.0095, 0.012))
    shape = seeded("bow spindle shape").pick((((0, 0.85), (0.2, 1.25), (0.4, 1.3), (0.7, 1.0), (1, 0.75)),
                                              ((0, 1.0), (0.3, 1.1), (1, 0.8))))
    parts: list[Shape] = [bow]
    reach = 0.80 - 0.1 / count
    for k in range(count):
        at = 0.0 if count == 1 else 2 * k / (count - 1) - 1
        a = math.acos(max(-1.0, min(1.0, -math.copysign(abs(at * 0.86) ** (square / 2), at))))
        u, v = spot(a)
        path, sizes = along(f.at(at * reach * f.low, f.sunk(at * reach * f.low, sink)), f.at(u, v), shape)
        parts.append(Bar(f"spindle {k}", "back", path, thin, thin, joins=(sunk("seat", FIRST), sunk("bow", LAST, 0.11)),
                         sizes=sizes, sides=8))
    return parts

