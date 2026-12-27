"""A small seat on three or four legs that spread to where they have to stand, or on a column: a stool."""
import math
from dataclasses import replace

from core.furniture.lines import Profile, at_height, banded, oval, spaced
from core.furniture.members import SHAPES, TURNINGS, board, leg, stretchers
from core.furniture.parts import FIRST, LAST, Bar, Shape, Slab, rests, sunk
from core.furniture.supports import spun
from core.mesh import Vec3
from core.rules import depth_inside
from core.streams import Streams

from ..structure import Sizes, Variants
from .stance import stance
from .stick import SIDES, back_of, column, field_of

OUTLINES = {"round": 2.05, "square": 5.0, "saddle": 4.2}        # squareness
ROD: Profile = ((0, 1.0), (1, 1.0))
HUB = 0.034                                                     # how tall the plate a seat turns on is, m
BATTEN = (0.040, 0.058)         # how wide one of a slatted seat's is, m


def perch(v: Variants, s: Sizes, seeded: Streams) -> list[Shape]:
    soft = seeded("stool pad").draw((0.034, 0.062)) * (v.seat == "pad")
    top, thick = s.seat - (soft - 0.002 if soft else 0.0), s.board if not soft else min(s.board, 0.024)
    hollow = 0.0 if soft else seeded("dish").draw((0.004, 0.009))
    # a saddle rises to its sides, and is not hollowed as well
    rise = seeded("saddle").draw((0.014, 0.024)) if v.outline == "saddle" and not soft else 0.0
    hollow = 0.0 if rise or v.seat == "slatted" else hollow
    outline = oval(s.width, s.depth, OUTLINES[v.outline], 0.0)
    if v.seat == "slatted":
        slats, top, thick = _slats(v, s, seeded, outline, rise)
        seat = board(oval(s.width - 0.024, s.depth - 0.024, OUTLINES[v.outline]), top, thick, (), 0.003, curve=(-rise, 0.0),
                     role="swivel" if v.swivels else "frame")
        parts: list[Shape] = [seat, *slats]
    else:
        seat = board(outline, top, thick, (), min(0.45 * thick, 0.012), hollow, curve=(-rise, 0.0))
        parts = [seat]
    f, post = field_of(v, s, seeded, outline, top)
    f = replace(f, high=f.low + 0.4 * (f.high - f.low))         # so low a back spreads less than a chair's
    behind = f.y - 0.55 * post if v.back != "none" else math.inf
    if v.legs in ("pedestal", "star"):
        parts += _column(v, s, seeded, top - hollow - 0.45 * (thick - hollow))
    else:
        parts += _legs(v, s, seeded, seat, top - thick, behind)
    if soft:
        share = 1.0 if v.back == "none" else (f.y - 0.7 * post) / (s.depth / 2)     # clear of the back's posts
        y = -0.98 * s.depth * (1.0 - share) / 4
        cover = tuple((u, w + y) for u, w in oval(0.98 * s.width, 0.98 * s.depth * (1.0 + share) / 2, OUTLINES[v.outline]))
        parts.append(board(cover, s.seat, soft, (rests("seat", 0.004),), min(0.016, 0.4 * soft), -0.008, "pad", "pad", y=y))
    if v.back != "none":
        back = back_of(v, s, seeded, f, post, outline, hollow, thick)
        parts += [replace(p, role="swivel") if v.swivels and p.role == "frame" else p for p in back]
    return parts


def _slats(v: Variants, s: Sizes, seeded: Streams, outline: tuple, rise: float) -> tuple[list[Shape], float, float]:
    """The seat's outline cut into slats, across it or from front to rear, as a saddle's always are; and the top and the
    thickness of the plate under them, which holds the legs. A saddle's slats lie on its curve, each leaning with it."""
    size, wood = seeded("stool slats"), v.top in ("wood", "paint")
    turned = size.chance(0.5) or rise > 0
    thick, gap = 0.017 if wood else 0.010, size.draw((0.007, 0.012))
    if turned:
        outline = tuple((y, -x) for x, y in outline)
    half = max(w for _, w in outline)
    count = max(5, round((2 * half + gap) / (size.draw(BATTEN) + gap)))
    wide, under = (2 * half - gap * (count - 1)) / count, s.seat - thick
    out: list[Shape] = []
    for k in range(count):
        low = -half + k * (wide + gap)
        middle = low + wide / 2
        shape = spaced([(u, w - middle) for u, w in banded(outline, low, low + wide)], 0.006)
        x, y, origin = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, middle, under)
        if turned:
            lean = math.atan(2 * rise * middle / (s.width / 2 - 0.012) ** 2)
            x, y = (0.0, 1.0, 0.0), (-math.cos(lean), 0.0, math.sin(lean))
            origin = (-middle, 0.0, under - rise * (1.0 - (middle / (s.width / 2 - 0.012)) ** 2))
        out.append(Slab(f"seat slat {k}", "seat", origin, x, y, shape, thick, (rests("seat"),), 0.0025,
                        grain="x"))
    return out, under + 0.001, 0.022 if v.frame in ("wood", "paint") else 0.014


def _legs(v: Variants, s: Sizes, seeded: Streams, seat: Slab, under: float, behind: float) -> list[Shape]:
    """Three legs round the middle or four at the corners, let into the seat, or into a plate it turns on."""
    place, parts = seeded("stool legs"), []
    flat, inset = v.legs in ("square", "tapered"), s.leg / 2 + 0.008
    share, more = place.draw((0.68, 0.82)), place.draw((0.0, 0.028))
    shape = (TURNINGS[seeded("leg turning").pick(tuple(TURNINGS))] if v.legs == "turned" else ROD if v.legs == "rod"
             else SHAPES["round" if v.legs == "tripod" else v.legs])
    hx, hy = (share * half for half in (s.width / 2, s.depth / 2))
    while depth_inside((hx, hy), seat.outline) < inset:         # its corners are round
        hx, hy = 0.97 * hx, 0.97 * hy
    wide, deep = (stance(half, s.seat) + more for half in (s.width / 2, s.depth / 2))
    if v.legs == "tripod":          # one behind, or one before; the sides between them are half as far out as the feet
        turn, reach = seeded("tripod").pick((1, -1)), max(2 * stance(s.depth / 2, s.seat) + 0.4 * more, 1.1 * hy)
        names = ("leg single", "leg left", "leg right")
        ways = [(math.sin(a), turn * math.cos(a)) for a in (0.0, -2 * math.pi / 3, 2 * math.pi / 3)]
        spots = [((x * hy, y * hy), (x * reach, y * reach)) for x, y in ways]
    else:
        round_ = v.outline == "round"
        names = ("leg front left", "leg front right", "leg rear left", "leg rear right")
        hx, hy = (hx * 0.76, hy * 0.76) if round_ else (hx, hy)
        wide, deep = (max(wide, deep, hx + 0.01),) * 2 if round_ else (max(wide, hx + 0.01), max(deep, hy + 0.01))
        rear = min(hy, behind - 0.62 * s.leg)
        spots = [((x * hx, -hy if y < 0 else rear), (x * wide, y * deep)) for y in (-1, 1) for x in (-1, 1)]
    if v.swivels:
        r = 0.095
        line = ((under - HUB, 0.96 * r), (under - HUB + 0.004, r), (under - 0.004, r), (under + 0.006, r))
        parts.append(spun("hub", line, (sunk("seat", LAST),), SIDES))
        spots = [(tuple(c * (r - s.leg / 2 - 0.014) / math.hypot(*head) for c in head), foot) for head, foot in spots]
    legs = []
    for name, (head, foot) in zip(names, spots):
        if v.swivels:
            z = under - HUB / 2
        else:
            low, high = seat.faces_at(*head)
            z = seat.origin[2] + low + 0.55 * (high - low)
        legs.append(leg(name, (*foot, 0.0), (*head, z), s.leg, shape, (sunk("hub" if v.swivels else "seat", LAST),), flat))
    parts += legs
    low = seeded("stretcher height").draw((0.34, 0.46)) * s.seat
    if v.stretchers == "ring":
        parts.append(_ring(s, legs, low, seeded("stool ring").chance(0.35)))
    else:
        t = (0.62 if v.legs != "rod" else 0.8) * s.leg
        if s.footrest:                              # the ones in front and behind are the higher, and are stood on
            low = s.footrest - t / 2 - 1.35 * t - 0.022
        parts += stretchers(v.stretchers, legs, low, t, t, not flat)
    return parts


def _ring(s: Sizes, legs: list[Bar], low: float, outside: bool) -> Bar:
    """A hoop against the insides of the legs, or round them."""
    thin = 0.018 if legs[0].width > 0.022 else 0.012
    z = s.footrest - thin / 2 if s.footrest else low
    x, y, _ = at_height(legs[0].path, z)
    size = legs[0].nearest((x, y, z))[1] / legs[0].lengths[-1]
    k = min(range(len(legs[0].path)), key=lambda i: abs(legs[0].lengths[i] / legs[0].lengths[-1] - size))
    # a square leg has a corner to the hoop, which lies in a notch of it
    half = (0.5 if legs[0].round else 0.575) * legs[0].width * legs[0].scales[k] + thin / 2 - 0.0035
    radius = math.hypot(x, y) + (half if outside else -half)
    return _hoop(radius, z, thin, tuple(rests(p.name, 0.009) for p in legs))


def _hoop(radius: float, z: float, thin: float, joins: tuple) -> Bar:
    circle = tuple((radius * math.cos(2 * math.pi * k / 40), radius * math.sin(2 * math.pi * k / 40), z) for k in range(40))
    return Bar("lower ring", "frame", circle, thin, thin, (0.0, 0.0, 1.0), joins, closed=True, sides=10)


def _column(v: Variants, s: Sizes, seeded: Streams, top: float) -> list[Shape]:
    """A column on a disc or a star, and a ring round it for the feet."""
    least = stance(max(s.width, s.depth) / 2, s.seat)
    # the outline of a star goes in between its arms
    wide = (1.42 * least, 1.0, (0.0, 0.012)) if v.legs == "star" else (least, 1.0, (0.035, 0.060))
    parts = column(v.legs, wide, (0.021, 0.031), seeded, top)
    r = parts[0].width / 2 * min(parts[0].sizes)
    if v.stretchers == "ring":
        ring, thin = seeded("column ring"), 0.018
        spokes, radius, z = ring.pick((2, 3, 4)), ring.draw((0.135, 0.18)), s.footrest - thin / 2
        for k in range(spokes):
            a = 2 * math.pi * (k + 0.5) / spokes
            way: Vec3 = (math.cos(a), math.sin(a), 0.0)
            ends = tuple((d * way[0], d * way[1], z) for d in (0.4 * r, radius))
            parts.append(Bar(f"ring spoke {k}", "frame", ends, 0.013, 0.013, (0.0, 0.0, 1.0), (sunk("column", FIRST),), sides=8))
        parts.append(_hoop(radius, z, thin, tuple(rests(f"ring spoke {k}", 0.02) for k in range(spokes))))
    return parts
