"""The outdoor frames that no chair or bench has, for `frames.py` to put cushions on: a side of flat metal bar at either end, a low
platform of boards, and a timber frame under wide flat arms. Pure Python.

Each has a deck of `seat slat`s whose top is where the cushions lie, a back that leans from a rail behind it, and what it stands on.
"""
import math
from dataclasses import dataclass

from core.furniture.lines import bent, rounded
from core.furniture.members import SHAPES, leg
from core.furniture.parts import FIRST, LAST, Bar, Joint, Shape, Slab, rests, sunk
from core.streams import Streams

from ..back import RUNG, Field, Holders, fill
from ..structure import Variants
from .structure import SoftSizes, SoftVariants

X = (1.0, 0.0, 0.0)
UP = (0.0, 0.0, 1.0)
LAP = 0.0005            # how far what lies on another part goes into it, m
STARTS = {"ladder": 0.15, "slats": 0.09, "cross": 0.09}        # how far over the deck the filling of a back begins, m


@dataclass(frozen=True)
class Frame:
    parts: tuple[Shape, ...]
    front: float            # the y of the cushions' front
    half: float             # half of the room for them, from side to side
    top: float              # the height of the back


@dataclass(frozen=True)
class Post:
    """The section of a back's two posts, how thick the rails between them are, and how thick the foremost of what is between
    them, m."""

    wide: float
    deep: float
    rail: float
    face: float


def post_of(chair: Variants, wide: float, deep: float, rail: float) -> Post:
    return Post(wide, deep, rail, RUNG * rail if chair.back == "ladder" else rail)


def field_of(s: SoftSizes, half: float, post: Post) -> Field:
    """The back's middle surface: the front of what fills it is the plane that the cushions lean on."""
    deck, high = s.seat - s.cushion, half - post.wide / 2 - 0.004
    y = s.depth / 2 + s.loose + post.face / 2 / math.cos(s.lean)
    return Field(y, deck, s.lean, high, high, (s.height - deck) / math.cos(s.lean), 0.0)


def _behind(post: Post) -> float:
    """How far behind that surface a post's middle is, whose front is level with the rails'."""
    return (post.deep - post.face) / 2 - 0.001


def foot_y(f: Field, post: Post, z: float) -> float:
    """Where the posts pass a height at or under the deck."""
    return f.at(0.0, 0.0, _behind(post))[1] + (z - f.at(0.0, 0.0, _behind(post))[2]) * math.tan(f.lean)


def backing(chair: Variants, f: Field, post: Post, z: float, joint: Joint, seeded: Streams) -> list[Shape]:
    """Two posts that lean from the height `z`, and what fills the back between them."""
    down = (z - f.at(0.0, 0.0, _behind(post))[2]) / math.cos(f.lean)
    posts = [Bar(f"back post {side}", "frame", (f.at(k * f.low, down, _behind(post)), f.at(k * f.low, f.top, _behind(post))), post.wide, post.deep,
                 (0.0, 1.0, 0.0), (joint,), False, eased=(LAST,), edge=0.0025)
             for k, side in ((-1, "left"), (1, "right"))]
    held = Holders("back post left", "back post right", post.wide, post.rail, post.rail, STARTS.get(chair.back, 0.11), rungs=2)
    return [*posts, *fill(chair, f, held, seeded)]


def flat_arm(name: str, x: float, wide: float, y0: float, y1: float, top: float, thick: float, on: tuple[str, ...]) -> Slab:
    """A broad board with a round front, that lies on what is under it."""
    middle, half = (y0 + y1) / 2, (y1 - y0) / 2
    outline = rounded(((-wide / 2, -half), (wide / 2, -half), (wide / 2, half), (-wide / 2, half)), (0.030, 0.030, 0.012, 0.012), 0.3)
    return Slab(name, "seat", (x, middle, top - thick), X, (0.0, 1.0, 0.0), outline, thick, tuple(rests(n) for n in on), 0.005)


def bars(v: SoftVariants, s: SoftSizes, chair: Variants, seeded: Streams) -> Frame:
    """Flat bar bent into a loop at either end, or into a bridge with two feet, rails of it between them, and straps to lie on."""
    size = seeded("bars")
    broad, thin, bend = size.draw((0.040, 0.060)), size.draw((0.009, 0.012)), size.draw((0.014, 0.050))
    half, deck, tall, strap = v.persons * s.share / 2, s.seat - s.cushion, 0.045, 0.005
    post = post_of(chair, 0.034, 0.013, 0.010)
    f = field_of(s, half, post)
    armed, flat = v.arms != "none", v.arms == "flat"
    board = 0.022
    x = half + 0.004 + max(broad, s.arm_wide if flat else 0.0) / 2
    zr = deck - strap - tall / 2
    y0, y1 = -s.depth / 2 + 0.02, foot_y(f, post, zr)
    rear = y1 if armed else y1 + bend + 0.012       # rails that lie on a loop do so where it is straight
    top = (s.arm - (board if flat else 0.0) if armed else deck - strap - tall) - thin / 2
    parts: list[Shape] = []
    names = [f"arm {side}" if armed and not flat else f"side {side}" for side in ("left", "right")]
    for k, name in zip((-1, 1), names):
        over = [(k * x, y0, top), (k * x, rear, top)]
        if v.legs == "sled":
            a, b = (k * x, rear, thin / 2), (k * x, y0, thin / 2)
            start = (k * x, (y0 + rear) / 2, thin / 2)
            parts.append(Bar(name, "frame", bent((start, b, *over, a, start), bend)[:-1], thin, broad, X, (), False, closed=True, edge=0.002))
        else:
            parts.append(Bar(name, "frame", bent(((k * x, y0, 0.0), *over, (k * x, rear, 0.0)), bend), thin, broad, X, (), False, level=(FIRST, LAST),
                             edge=0.002))
    if armed:                   # the rails end in the uprights of the loops; without arms they lie on them
        ends, joins, zr_ = x, (sunk(names[0], FIRST), sunk(names[1], LAST)), zr
    else:
        ends, joins, zr_ = x + broad / 2 + 0.012, tuple(rests(n) for n in names), zr - LAP
    for name, y in (("rail front", y0 if armed else y0 + 0.07), ("rail rear", y1)):
        parts.append(Bar(name, "frame", ((-ends, y, zr_), (ends, y, zr_)), 0.0068, tall, UP, joins, False, edge=0.0015))
    room = 2 * (f.low - post.wide / 2 - 0.012)
    count = max(4, round(room / size.draw((0.075, 0.115))))
    for k in range(count):
        at = room * ((k + 0.5) / count - 0.5)
        parts.append(Bar(f"seat slat {k}", "frame", ((at, y0 - 0.008, deck - strap / 2 - LAP), (at, y1 + 0.003, deck - strap / 2 - LAP)), 0.036, strap, UP,
                         (rests("rail front"), rests("rail rear")), False, edge=0.0015))
    parts += backing(chair, f, post, zr - tall / 2 + 0.004, rests("rail rear", 0.02), seeded)
    if flat:
        parts += [flat_arm(f"arm {side}", k * x, s.arm_wide, y0 - 0.03, y1 + 0.03, s.arm - LAP, board, (f"side {side}",)) for k, side in ((-1, "left"), (1, "right"))]
    return Frame(tuple(parts), -s.depth / 2, half, s.height)


def lounge(v: SoftVariants, s: SoftSizes, chair: Variants, seeded: Streams) -> Frame:
    """Four square posts, rails between them, and a broad board on each two for an arm."""
    size = seeded("lounge")
    t, tall, board = size.draw((0.064, 0.080)), size.draw((0.075, 0.105)), size.draw((0.022, 0.032))
    half, deck, slat = v.persons * s.share / 2, s.seat - s.cushion, 0.014
    x, zr = half + 0.004 + max(s.arm_wide, t) / 2, deck - slat - tall / 2
    post = post_of(chair, 0.6 * t, 0.55 * t, 0.018)
    f = field_of(s, half, post)
    y0, y1 = -s.depth / 2 + t / 2, foot_y(f, post, zr)
    parts: list[Shape] = [leg(f"leg {end} {side}", (k * x, y, 0.0), (k * x, y, s.arm - board), t, SHAPES["square"], (), True)
                          for end, y in (("front", y0), ("rear", y1)) for k, side in ((-1, "left"), (1, "right"))]
    short = t / 2 - 0.008
    thick = 0.8 * t
    for end, y in (("front", y0), ("rear", y1)):
        parts.append(Bar(f"rail {end}", "frame", ((-x + short, y, zr), (x - short, y, zr)), thick if end == "rear" else 0.5 * t, tall, UP,
                         (sunk(f"leg {end} left", FIRST), sunk(f"leg {end} right", LAST)), False))
    for k, side in ((-1, "left"), (1, "right")):
        parts.append(Bar(f"rail {side}", "frame", ((k * x, y0 + short, zr), (k * x, y1 - short, zr)), 0.45 * t, tall, UP,
                         (sunk(f"leg front {side}", FIRST), sunk(f"leg rear {side}", LAST)), False))
        if v.legs == "plank":   # its sides closed with boards from the rail up to the arm
            low, high = zr + tall / 2 - 0.02, s.arm - board + 0.006
            count = max(2, round((y1 - y0 - t) / 0.105))
            for n in range(count):
                y = y0 + t / 2 + (y1 - y0 - t) * (n + 0.5) / count
                parts.append(Bar(f"side slat {side} {n}", "frame", ((k * x, y, low), (k * x, y, high)), 0.013, 0.062, (0.0, 1.0, 0.0),
                                 (sunk(f"rail {side}", FIRST), rests(f"arm {side}", 0.008)), False))
        parts.append(flat_arm(f"arm {side}", k * x, s.arm_wide, y0 - t / 2 - 0.025, y1 + t / 2 + 0.02, s.arm - LAP, board,
                              (f"leg front {side}", f"leg rear {side}")))
    room = 2 * (f.low - post.wide / 2 - 0.012)
    count = max(4, round(room / 0.115))
    for k in range(count):
        at, z = room * ((k + 0.5) / count - 0.5), deck - slat / 2 - LAP
        parts.append(Bar(f"seat slat {k}", "seat", ((at, y0 - 0.2 * t, z), (at, y1, z)), 0.075, slat, UP, (rests("rail front"), rests("rail rear")), False))
    parts += backing(chair, f, post, zr, sunk("rail rear", FIRST), seeded)
    return Frame(tuple(parts), -s.depth / 2, half, s.height)


def platform(v: SoftVariants, s: SoftSizes, chair: Variants, seeded: Streams) -> Frame:
    """Boards from end to end on beams on short legs, going on past the cushions at one end for a shelf where it has one."""
    size = seeded("platform")
    half, deck, board = v.persons * s.share / 2, s.seat - s.cushion, 0.026
    metal = v.frame in ("metal", "steel")
    beam, tall, over, shelf = 0.040 if metal else 0.055, size.draw((0.045, 0.060)), size.draw((0.014, 0.040)), size.draw((0.28, 0.40))
    flat = v.arms == "flat"
    post = post_of(chair, *((0.034, 0.016, 0.012) if metal else (0.044, 0.036, 0.018)))
    f = field_of(s, half, post)
    zh = deck - board / 2
    y0, y1 = -s.depth / 2 - over, foot_y(f, post, zh)
    edge = half + (s.arm_wide + 0.012 if flat else over)
    left, right = -edge - (shelf if v.shelf == "left" else 0.0), edge + (shelf if v.shelf == "right" else 0.0)
    count = max(3, math.ceil((right - left) / 0.85) + 1) if v.persons > 1 else 2
    xs = [left + 0.10 + (right - left - 0.20) * k / (count - 1) for k in range(count)]
    under = deck - board + LAP                  # of the beams' tops
    parts: list[Shape] = []
    for k, x in enumerate(xs):
        ends = y0 + 0.035, y1 + 0.022
        parts.append(Bar(f"bearer {k}", "frame", ((x, ends[0], under - tall / 2), (x, ends[1], under - tall / 2)), beam, tall, UP, (), False,
                         eased=(FIRST, LAST)))
        foot = under - tall + LAP
        held = (rests(f"bearer {k}"),)
        if v.legs == "plank":
            thick = 0.012 if metal else 0.032
            middle, long = sum(ends) / 2, 0.86 * (ends[1] - ends[0])
            parts.append(Bar(f"leg {k}", "frame", ((x, middle, 0.0), (x, middle, foot)), thick, long, (0.0, 1.0, 0.0), held, False, level=(FIRST, LAST)))
            continue
        t = 0.045 if metal else 0.070
        for end, y in (("front", ends[0] + 0.055), ("rear", ends[1] - 0.05)):
            parts.append(leg(f"leg {end} {k}", (x, y, 0.0), (x, y, foot), t, SHAPES[v.legs], held, v.legs != "round"))
    beams = tuple(rests(f"bearer {k}") for k in range(count))
    heel = 0.055
    parts.append(Bar("rail rear", "seat", ((left, y1, zh), (right, y1, zh)), heel, board, UP, beams, False, eased=(FIRST, LAST), edge=0.004))
    deep = y1 - heel / 2 - 0.007 - y0
    rows = max(4, round(deep / size.draw((0.085, 0.145))))
    wide = (deep - 0.007 * (rows - 1)) / rows
    middles = [y0 + wide / 2 + k * (wide + 0.007) for k in range(rows)]
    parts += [Bar(f"seat slat {k}", "seat", ((left, y, zh), (right, y, zh)), wide, board, UP, beams, False, eased=(FIRST, LAST), edge=0.004)
              for k, y in enumerate(middles)]
    parts += backing(chair, f, post, zh, sunk("rail rear", FIRST), seeded)
    if flat:
        thick, stand = 0.028, 0.044
        for k, side in ((-1, "left"), (1, "right")):
            x = k * (half + 0.004 + s.arm_wide / 2)
            for end, row in (("front", 0), ("rear", rows - 1)):
                parts.append(Bar(f"arm post {end} {side}", "frame", ((x, middles[row], deck - LAP), (x, middles[row], s.arm - thick)), stand, stand,
                                 (0.0, 1.0, 0.0), (rests(f"seat slat {row}"),), False))
            parts.append(flat_arm(f"arm {side}", x, s.arm_wide, y0 + 0.004, y1 + 0.02, s.arm - LAP, thick, (f"arm post front {side}", f"arm post rear {side}")))
    return Frame(tuple(parts), -s.depth / 2, half, s.height)


FRAMES = {"bars": bars, "lounge": lounge, "platform": platform}
