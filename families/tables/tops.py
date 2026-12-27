"""The tops: a slab, boards or slats, and what they lie on. Pure Python."""
import math
from collections.abc import Sequence
from dataclasses import replace

from core.furniture.boards import shaped
from core.furniture.lines import banded, oval, rounded
from core.furniture.parts import FIRST, LAST, Bar, Shape, Slab, rests
from core.furniture.solids import inset
from core.mesh import Vec2
from core.rules import depth_inside
from core.streams import Streams

from .bases import BASES, BOARDED
from .structure import Sizes, Variants

GAPS = {"boards": 0.0012, "slats": 0.008}
CLEAT = 0.026           # how tall what lies under loose boards is, m
TWIN_CLEAT = 0.13        # how far to either side of each of two pedestals its cleats lie
SAMPLED = 0.045         # between two samples of a top, m
BLUNT = 0.012           # how broad the end of the outermost slat of a round top is, m
ROUND = 72              # sides of a round top


def needs_cleats(v: Variants) -> bool:
    """Whether loose boards lie on cleats of their own: where the base has no rail that reaches them all."""
    return v.run == "along" and v.base in ("splayed", "disc", "cast", "cross", "claws", "twin")


def under(v: Variants, s: Sizes) -> float:
    """The height the base goes up to."""
    return s.height - s.thick - (CLEAT if needs_cleats(v) else 0.0)


def outline_of(v: Variants, s: Sizes, corner: float = 0.0, by: float = 0.0) -> tuple[Vec2, ...]:
    """The top's from above, drawn in `by` so much, its corners rounded."""
    width, depth = s.width - 2 * by, s.depth - 2 * by
    if v.shape == "free":                       # it swells twice and three times round
        a, p, b, q = s.wave
        turns = [2 * math.pi * k / ROUND for k in range(ROUND)]
        line = [(r * math.cos(t), r * math.sin(t)) for t in turns for r in (1 + a * math.cos(2 * t + p) + b * math.cos(3 * t + q),)]
        (lx, ly), (hx, hy) = (tuple(f(c) for c in zip(*line)) for f in (min, max))
        return tuple(((x - (lx + hx) / 2) * width / (hx - lx), (y - (ly + hy) / 2) * depth / (hy - ly)) for x, y in line)
    if v.shape == "corner":
        k, main, run = s.turn
        x, y, inner, front = width / 2, depth / 2, k * (s.width / 2 - run + by), s.depth / 2 - main + by
        line = ((-k * x, front), (inner, front), (inner, -y), (k * x, -y), (k * x, y), (-k * x, y))
        return line if k > 0 else line[::-1]
    if v.shape in ("round", "oval"):
        return oval(width, depth, 2.0 if v.shape == "round" else 2.25, count=ROUND)
    x, y = width / 2, depth / 2
    return rounded(((-x, -y), (x, -y), (x, y), (-x, y)), (corner,) * 4, 9.0)


def drawn_in(outline: Sequence[Vec2], way: Vec2, far: float, foot: Sequence[Vec2], within: float = 0.006) -> float:
    """How far that way from the axis something stands, `far` or less, so that all of it is under the top: `foot` is the places of
    it that reach furthest, (ahead, across) of where it stands."""
    (x, y), step = way, 0.002
    while far > 0 and any(depth_inside((x * (far + a) - y * b, y * (far + a) + x * b), outline) < within for a, b in foot):
        far -= step
    return far


def make_top(v: Variants, s: Sizes, seeded: Streams, on: Sequence[Shape]) -> list[Shape]:
    """The top's parts, `on` those of the base whose upper sides lie at `under`."""
    if v.top == "slab":
        return _slab(v, s, seeded, on)
    parts: list[Shape] = []
    if needs_cleats(v):
        parts = _cleats(v, s, on)
        on = parts
    return parts + _planks(v, s, seeded, on)


def _slab(v: Variants, s: Sizes, seeded: Streams, on: Sequence[Shape]) -> list[Shape]:
    size = seeded("top edge")
    z, t = s.height - s.thick, s.thick
    wide = seeded("band").draw((0.003, 0.0045)) if v.edge == "band" else 0.0
    corner = size.draw((0.012, 0.045))
    if BASES[v.base].recipe in BOARDED:       # the corners of the boards under it would stand out
        corner = 0.0
    edge = {"square": 0.0015, "eased": min(0.28 * t, 0.007), "bullnose": 0.47 * t, "band": 0.001}[v.edge]
    if v.shape == "corner":
        return _two(s, z, t, edge, on)
    outline = outline_of(v, s, max(corner, edge + 0.004), wide)
    parts: list[Shape] = [Slab("top", "top", (0.0, 0.0, z), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), outline, t,
                               tuple(rests(p.name) for p in on if carries(p, outline, z)), edge, grain="x", grid=SAMPLED)]
    if v.edge == "band":            # a strip of metal bent round it, a hair taller
        parts.append(_hoop(outline, -wide / 2 + 0.0004, wide, z + t / 2, t + 0.0012, ("top",)))
    return parts


def _two(s: Sizes, z: float, t: float, edge: float, on: Sequence[Shape]) -> list[Shape]:
    """The tops of an L: the long one, and its return against the front of that."""
    k, main, run = s.turn
    x, y, front = s.width / 2, s.depth / 2, s.depth / 2 - main
    a, b = sorted((k * x, k * (x - run)))
    out: list[Shape] = []
    for name, lo, hi, grain in (("top", (-x, front), (x, y), "x"), ("top return", (a, -y), (b, front), "y")):
        area = (lo, (hi[0], lo[1]), hi, (lo[0], hi[1]))
        joins = (*(rests(p.name) for p in on if carries(p, area, z)), *(rests(p.name) for p in out))
        out.append(shaped(name, "top", "z", z, z + t, rounded(area, (edge + 0.006,) * 4, 9.0), edge, grain, 3, joins))
    return out


def _hoop(outline: Sequence[Vec2], by: float, wide: float, z: float, tall: float, on: Sequence[str]) -> Bar:
    return Bar("band", "band", tuple((x, y, z) for x, y in inset(tuple(outline), by)), wide, tall, (0.0, 0.0, 1.0),
               tuple(rests(name, 0.003) for name in on), False, closed=True, edge=0.0009)


def _cleats(v: Variants, s: Sizes, on: Sequence[Shape]) -> list[Shape]:
    """Battens across the boards, each on what of the base passes under it."""
    top = s.height - s.thick
    out: list[Shape] = []
    for k, x in enumerate(cleat_places(v, s)):
        half = (math.sqrt(max(0.0, s.width ** 2 / 4 - (abs(x) + 0.021) ** 2)) if v.shape == "round" else s.depth / 2) - 0.022
        bar = Bar(f"cleat {k}", "frame", ((x, -half, top - CLEAT / 2), (x, half, top - CLEAT / 2)), 0.042, CLEAT, (0.0, 0.0, 1.0),
                  (), False, eased=(FIRST, LAST), edge=0.003)
        area = ((x - 0.021, -half), (x + 0.021, -half), (x + 0.021, half), (x - 0.021, half))
        out.append(replace(bar, joins=tuple(rests(p.name) for p in on if carries(p, area, top - CLEAT))))
    return out


def cleat_places(v: Variants, s: Sizes) -> tuple[float, ...]:
    if v.base == "twin":
        return tuple(x * twin_at(s) + d for x in (-1, 1) for d in (-TWIN_CLEAT, TWIN_CLEAT))
    if v.base == "splayed":
        return tuple(x * s.width for x in ((-0.3, 0.3) if s.width < 1.3 else (-0.34, 0.0, 0.34)))
    return -0.19 * s.width, 0.19 * s.width


def cleat_reach(v: Variants, s: Sizes) -> float:
    """How far along the table a pedestal's arms go to pass under its cleats."""
    return (TWIN_CLEAT if v.base == "twin" else max(cleat_places(v, s))) + 0.018


def twin_at(s: Sizes) -> float:
    """How far from the middle each of two pedestals stands."""
    return 0.295 * s.width


def carries(part: Shape, outline: Sequence[Vec2], z: float) -> bool:
    """Whether some of a part's upper side, at `z`, lies well inside an outline."""
    lx, ly = map(min, zip(*outline))
    hx, hy = map(max, zip(*outline))
    return any(abs(p[2] - z) < 0.0015 and lx < p[0] < hx and ly < p[1] < hy and depth_inside(p, outline) > 0.004 for p in part.samples)


def _planks(v: Variants, s: Sizes, seeded: Streams, on: Sequence[Shape]) -> list[Shape]:
    size, z, t, gap = seeded("planks"), s.height - s.thick, s.thick, GAPS[v.top]
    metal = v.surface == "metal"
    wide = size.draw((0.095, 0.165) if v.top == "boards" else (0.033, 0.045) if metal else (0.045, 0.068))
    hoop = size.draw((0.007, 0.012)) if v.edge == "band" else 0.0
    ends = size.draw((0.08, 0.12)) if v.top == "boards" and v.shape == "rectangular" and v.run == "along" and seeded("board ends").chance(0.4) else 0.0
    whole = outline_of(v, s)
    area = tuple(inset(whole, hoop - 0.0005)) if hoop else tuple((x * (1 - 2 * ends / s.width) if ends else x, y) for x, y in whole)
    parts: list[Shape] = []
    flat = area if v.run == "along" else tuple((y, x) for x, y in area)       # (along the boards, across them)
    half = max(q for _, q in flat)
    count = max(3, round((2 * half + gap) / (wide + gap)))
    w = (2 * half - gap * (count - 1)) / count
    edge = min(0.0035 if v.top == "slats" else 0.0028, 0.3 * t)
    for k in range(count):
        low = -half + k * (w + gap)
        piece = _tidy(banded(flat, low, low + w), low, low + w)
        if hoop and k in (0, count - 1):    # its two ends would be too sharp to round: they stop short of the hoop
            near = low + (w - BLUNT if k == 0 else BLUNT)
            far = max(p for p, q in banded(flat, near - 1e-3, near + 1e-3))
            piece = _tidy([(p, q) for q, p in banded([(q, p) for p, q in piece], -far, far)], low, low + w, far)
        if v.run == "across":
            piece = tuple((q, p) for p, q in piece)
        joins = tuple(rests(p.name) for p in on if carries(p, piece, z)) + ((rests("band", 0.003),) if hoop else ())
        parts.append(_board(f"board {k}", piece, z, t, joins, edge, "x" if v.run == "along" else "y"))
    if ends:
        for x, side in ((-1, "left"), (1, "right")):
            a, b = sorted((x * (s.width / 2 - ends), x * s.width / 2))
            piece = ((a, -s.depth / 2), (b, -s.depth / 2), (b, s.depth / 2), (a, s.depth / 2))
            joins = tuple(rests(p.name) for p in on if carries(p, piece, z)) + tuple(rests(f"board {k}", 0.004) for k in range(count))
            parts.append(_board(f"board end {side}", piece, z, t, joins, edge, "y"))
    if hoop:
        tall = t + 0.010
        parts.append(_hoop(whole, hoop / 2, hoop, s.height - tall / 2 + 0.0008, tall, ()))
    return parts


def _board(name: str, piece: Sequence[Vec2], z: float, t: float, joins: tuple, edge: float, grain: str) -> Slab:
    """A slab over an outline that lies anywhere: its origin is moved into it, and it is turned counter-clockwise."""
    turn = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(piece, (*piece[1:], piece[0])))
    piece = piece if turn > 0 else piece[::-1]
    (lx, ly), (hx, hy) = (tuple(f(c) for c in zip(*piece)) for f in (min, max))
    x, y = (lx + hx) / 2, (ly + hy) / 2
    return Slab(name, "top", (x, y, z), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), tuple((u - x, w - y) for u, w in piece), t, joins, edge,
                grain=grain, grid=0.03)


def _tidy(piece: Sequence[Vec2], low: float, high: float, end: float = 9.0, least: float = 0.010) -> tuple[Vec2, ...]:
    """An outline cut from a round one, without the points of its arc that stand too near a corner of the cut."""
    piece = [p for p, q in zip(piece, (*piece[1:], piece[0])) if math.dist(p, q) > 1e-4]
    corner = [min(abs(q - low), abs(q - high), abs(abs(p) - end)) < 1e-9 for p, q in piece]
    keep = [p for p, c in zip(piece, corner) if c or all(math.dist(p, o) > least for o, d in zip(piece, corner) if d)]
    return tuple(keep)
