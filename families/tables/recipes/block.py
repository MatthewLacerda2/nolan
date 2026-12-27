"""Low tables that stand on one block, or two: a drum, smooth, ribbed or drawn in at its waist, and a plinth."""
import math
from collections.abc import Sequence

from core.furniture.lines import oval, rounded
from core.furniture.parts import FIRST, rests
from core.furniture.supports import spun
from core.mesh import Vec2
from core.rules import depth_inside
from core.streams import Streams

from ..bases import METALS, WITHIN, Sitter
from ..made import Made, block
from ..structure import Sizes, Variants
from ..tops import outline_of, under

Ribs = tuple[tuple[float, float], ...]          # (share of the way to the next, share of its depth in from the face)
REEDS: Ribs = ((0.02, 1.0), (0.16, 0.40), (0.36, 0.03), (0.64, 0.03), (0.84, 0.40), (0.98, 1.0))
NESTS = {"round": (0.43, 0.46), "square": (0.46, 0.51)}      # how wide the higher drum of a nest is, of its top, so that a quarter of the lower one goes under that
SLATS: Ribs = ((0.0, 1.0), (0.16, 1.0), (0.20, 0.0), (0.80, 0.0), (0.84, 1.0))


def blocks(v: Variants, s: Sizes, seeded: Streams, sitter: Sitter) -> Made:
    size, z = seeded("block"), under(v, s)
    a, b, c = size.share(), size.share(), size.share()
    name = v.form
    if name == "waisted":
        r, waist = (0.36 + 0.10 * a) * s.width, 0.14 + 0.20 * b
        r = min(r, NESTS[v.shape][1] * s.width / 2) if v.nest != "none" else r
        line = [(z * k / 12, r * (1 - waist * math.sin(math.pi * (k / 12) ** (0.75 + 0.4 * c)))) for k in range(13)]
        drum = spun("drum", line, (), 64, (FIRST,))
        return Made([drum], [drum])
    if name in ("smooth", "reeded", "slatted"):
        outline = _drawn(v, s, 0.80 + 0.17 * a if v.nest == "none" else (1 - a) * NESTS[v.shape][0] + a * NESTS[v.shape][1])
        if name != "smooth":
            outline = ribbed(outline, 0.022 + 0.020 * b if name == "reeded" else 0.036 + 0.022 * b, 0.008 if name == "reeded" else 0.013,
                             REEDS if name == "reeded" else SLATS)
        drum = block("drum", "frame", outline, 0.0, z, v.frame, edge=0.0008 if name != "smooth" else 0.003, grid=0.045 if name == "smooth" else 0.12)
        return Made([drum], [drum])
    if name == "stepped":               # it seems to float over a foot in its shade
        low = 0.03 + 0.04 * b
        foot = block("foot", "frame", _drawn(v, s, 0.74 + 0.08 * a), 0.0, low, v.frame)
        body = block("body", "frame", _drawn(v, s, 0.93 + 0.05 * c), low, z, v.frame, (rests("foot"),))
        return Made([foot, body], [body])
    if name == "block":
        body = block("body", "frame", _drawn(v, s, 0.55 + 0.20 * a), 0.0, z, v.frame)
        return Made([body], [body])
    wide, deep = (0.17 + 0.09 * a) * s.width, (0.55 + 0.20 * b) * s.depth
    if c < 0.4:                         # two round ones
        wide = deep = min(0.9 * wide + 0.08, deep)
    while depth_inside((0.27 * s.width + wide / 2, deep / 2), outline_of(v, s)) < WITHIN:       # an oval has turned in there
        deep -= 0.004
    outline = oval(wide, deep, 2.0) if c < 0.4 else _rect(wide, deep, 0.008 if c < 0.7 else 0.035)
    pair = [block(f"body {side}", "frame", outline, 0.0, z, v.frame, at=(k * 0.27 * s.width, 0.0)) for k, side in ((-1, "left"), (1, "right"))]
    return Made(pair, pair)


def _drawn(v: Variants, s: Sizes, share: float) -> tuple[Vec2, ...]:
    """The top's outline, smaller."""
    if v.shape in ("square", "rectangular"):
        by = (1 - share) * min(s.width, s.depth) / 2
        return _rect(s.width - 2 * by, s.depth - 2 * by, 0.004 if v.frame in METALS or v.base == "plinth" else 0.11)
    return tuple((share * x, share * y) for x, y in outline_of(v, s))


def _rect(width: float, depth: float, corner: float) -> tuple[Vec2, ...]:
    x, y = width / 2, depth / 2
    return rounded(((-x, -y), (x, -y), (x, y), (-x, y)), (corner,) * 4, 9.0)


def ribbed(outline: Sequence[Vec2], pitch: float, deep: float, ribs: Ribs) -> tuple[Vec2, ...]:
    """An outline with ribs side by side all round it, none cut short."""
    ring = [*outline, outline[0]]
    lengths = [0.0]
    for p, q in zip(ring, ring[1:]):
        lengths.append(lengths[-1] + math.dist(p, q))
    count = round(lengths[-1] / pitch)
    # which way is in at each corner: between the two sides there
    ins = [_unit((a[1] - b[1], b[0] - a[0])) for a, b in zip((outline[-1], *outline), (*outline[1:], outline[0], outline[1]))]
    out, k = [], 0
    for n in range(count):
        for share, depth in ribs:
            at = (n + share) * lengths[-1] / count
            while lengths[k + 1] < at:
                k += 1
            p, q, t = ring[k], ring[k + 1], (at - lengths[k]) / (lengths[k + 1] - lengths[k])
            (ax, ay), (bx, by) = ins[k], ins[k + 1]
            nx, ny = _unit((ax + (bx - ax) * t, ay + (by - ay) * t))
            out.append((p[0] + (q[0] - p[0]) * t + nx * deep * depth, p[1] + (q[1] - p[1]) * t + ny * deep * depth))
    return tuple(out)


def _unit(p: Vec2) -> Vec2:
    d = math.hypot(*p)
    return p[0] / d, p[1] / d
