"""A plank on two ends: pairs of legs that lean together as a sawhorse's do, crossed legs, or upright boards; and a
beam between the ends."""
from core.furniture.lines import rounded
from core.furniture.members import board, stretchers
from core.furniture.parts import FIRST, LAST, Bar, Shape, Slab, rests, sunk
from core.furniture.supports import crossed, crossing, sawhorse
from core.streams import Streams

from ..structure import Sizes, Variants
from .stance import stance

SIDES = ((-1, "left"), (1, "right"))


def ends(v: Variants, s: Sizes, seeded: Streams) -> list[Shape]:
    size = seeded("ends")
    soft = 0.040 if v.seat == "pad" else 0.0
    top, thick, corner = s.seat - (soft - 0.002 if soft else 0.0), s.board, size.draw((0.012, 0.035))
    x, y = s.width / 2, s.depth / 2
    edge = min(0.006, 0.8 * corner - 0.004)
    outline = rounded(((-x, -y), (x, -y), (x, y), (-x, y)), (corner,) * 4)
    parts: list[Shape] = [board(outline, top, thick, (), edge)]
    if soft:
        cover = tuple((u * (1 - 0.006 / x), w * (1 - 0.006 / y)) for u, w in rounded(((-x, -y), (x, -y), (x, y), (-x, y)), (0.03,) * 4))
        parts.append(board(cover, s.seat, soft, (rests("seat", 0.004),), 0.014, -0.006, "pad", "pad"))
    # how far in from the seat's end each end stands: more of a long one, whose own weight then holds it down
    at = x - min(size.draw((0.12, 0.30)) * s.depth + 0.04 * (v.persons > 1), 0.16) - s.leg / 2
    if v.persons == 1:
        at = max(at, stance(x, s.seat) - 0.2 * s.leg)
    make = {"trestle": _trestle, "crossed": _crossed, "plank": _planks}[v.legs]
    return parts + make(v, s, seeded, at, top - thick, top - 0.5 * thick)


def _trestle(v: Variants, s: Sizes, seeded: Streams, at: float, under: float, into: float) -> list[Shape]:
    """Four square legs, each pair leaning together from front and rear and tied under the seat."""
    size, t = seeded("trestle"), s.leg
    head, foot = size.draw((0.20, 0.30)) * s.depth, stance(s.depth / 2, s.seat) + size.draw((0.01, 0.045))
    spread = max(at + 0.012, stance(s.width / 2, s.seat) if v.persons == 1 else 0.0)
    tall, thin = 1.25 * t, 0.55 * t             # of what ties a pair, right under the seat
    pairs = [sawhorse((f"leg front {side}", f"leg rear {side}", f"tie {side}"), (k * spread, k * at), foot, head, into, t, sunk("seat", LAST),
                      under - tall / 2, (thin, tall), (rests("seat"),)) for k, side in SIDES]
    front, rear, ties = zip(*pairs)
    legs = [*front, *rear]
    parts: list[Shape] = [*legs, *ties]
    thin, tall = 0.5 * t, 0.85 * t
    low = s.footrest - tall / 2 - 1.35 * tall - 0.022 if s.footrest else size.draw((0.24, 0.42)) * s.seat
    if v.stretchers == "beam":
        ends_ = [((k * at, 0.0, under - 0.62 * t)) for k, _ in SIDES]
        return [*parts, Bar("stretcher beam", "frame", tuple(ends_), thin, tall, (0.0, 0.0, 1.0),
                            (sunk("tie left", FIRST), sunk("tie right", LAST)), False)]
    return parts + stretchers(v.stretchers, legs, low, thin, tall, False)


def _crossed(v: Variants, s: Sizes, seeded: Streams, at: float, under: float, _: float) -> list[Shape]:
    """At each end two bars that cross, one before the other, and a beam from crossing to crossing."""
    size = seeded("crossed")
    deep, thin, foot = 1.25 * s.leg, 0.62 * s.leg, stance(s.depth / 2, s.seat) + size.draw((0.0, 0.03))
    # what holds both bars' heads: a cleat right under the seat
    tall, half = 0.052, min(size.draw((0.80, 0.94)) * s.depth / 2, s.depth / 2 - 0.012)
    head, into = half - 0.85 * deep, under - 0.027
    parts: list[Shape] = [Bar(f"cleat {side}", "frame", ((k * at, -half, under - tall / 2), (k * at, half, under - tall / 2)), 2.3 * thin,
                              tall, (0.0, 0.0, 1.0), (rests("seat"),), False, eased=(FIRST, LAST)) for k, side in SIDES]
    for k, side in SIDES:
        held, xs = sunk(f"cleat {side}", LAST), (k * (at - 0.5 * thin), k * (at + 0.5 * thin))
        parts += crossed(f"cross {side}", xs, foot, head, into, (deep, thin), (held, held), 0.004)
    if v.stretchers == "beam":
        inner, z = at - 0.5 * thin, crossing(foot, head, into)
        parts.append(Bar("stretcher beam", "frame", ((-inner, 0.0, z), (inner, 0.0, z)), 0.5 * deep, 0.8 * deep, (0.0, 0.0, 1.0),
                         (sunk("cross left 0", FIRST), sunk("cross right 0", LAST)), False))
    return parts


def _planks(v: Variants, s: Sizes, seeded: Streams, at: float, under: float, _: float) -> list[Shape]:
    """Two upright boards, some with a foot cut in them, and a rail between them, on edge."""
    size, thick = seeded("planks"), 0.72 * s.leg
    foot, slim = max(stance(s.depth / 2, s.seat) + 0.004, 0.46 * s.depth), size.draw((0.80, 1.0))
    h, cut, up = (under + 0.001) / 2, size.draw((0.45, 0.62)) * foot, size.draw((0.16, 0.34)) * under
    head = min(slim * foot, s.depth / 2 - 0.012)
    points, round_ = [(-foot, -h), (foot, -h), (head, h), (-head, h)], (0.008,) * 4
    if seeded("plank foot").chance(0.7):
        points[1:1] = [(-cut, -h), (-0.6 * cut, up - h), (0.6 * cut, up - h), (cut, -h)]
        round_ = (0.008, 0, 0, 0, 0, 0.008, 0.008, 0.008)
    outline = rounded(points, round_)
    parts: list[Shape] = [Slab(f"end {side}", "frame", (k * at - thick / 2, 0.0, h), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), outline,
                               thick, (rests("seat"),), 0.004) for k, side in SIDES]
    if v.stretchers == "beam":
        tall, z = size.draw((0.05, 0.085)), size.draw((0.52, 0.78)) * under
        parts.append(Bar("stretcher beam", "frame", ((-at, 0.0, z), (at, 0.0, z)), 0.022, tall, (0.0, 0.0, 1.0),
                         (sunk("end left", FIRST), sunk("end right", LAST)), False))
    return parts
