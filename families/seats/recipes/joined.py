"""Four legs and the rails between them, the rear legs running on up as the posts of the back, where there is one. Wide
ones have bearers under the seat, from the front rail to the rear one."""
import math

from core.furniture.lines import along, at_height, bent, rounded, toward
from core.furniture.members import SHAPES, TURNINGS, board, leg, rail, slats_across, stretchers
from core.furniture.parts import FIRST, LAST, Bar, Shape, named, rests, sunk
from core.streams import Streams

from ..back import Field, Holders, fill
from ..base import notched, rush_seat
from ..structure import Sizes, Variants

SEAT = {"solid": 0.020, "slatted": 0.016, "pad": 0.042, "rush": 0.032}      # how thick each is
BEARERS = 0.55          # how far apart what holds a wide seat is at most, m
LOW = 0.32              # the back of a chair is higher over its seat, m
HIGH_ARM = 0.24         # over its rails, the arm of a frame that thick cushions go on; a chair's is lower, m
CLEAR = 0.002           # between a seat and the posts it is cut round, m
METALS = ("metal", "steel")


def joined(v: Variants, s: Sizes, seeded: Streams) -> list[Shape]:
    size = seeded("joinery")
    t, metal, rush = s.leg, v.frame in METALS, v.seat == "rush"
    xf, xb, yf, yb = s.width / 2 - t / 2, s.back_width / 2 - t / 2, -s.depth / 2 + t / 2, s.depth / 2 - t / 2
    # a board that reaches further is thicker
    thick = SEAT[v.seat] * (0.7 if metal and v.seat == "solid" else 1.0) * (1.0 + 0.6 * max(0.0, min(1.0, s.width - 0.6)))
    under = s.seat - thick                      # the top of the rails
    share, flare, finial = size.draw((1.1, 1.75)), size.draw((0.0, 0.03)), size.draw((0.004, 0.022))
    flare *= 0.4 if s.height - s.seat < LOW else 1.0        # a low back, as a stool's, spreads less
    tall = t * share if not rush else min(0.021, 0.56 * t)
    round_ = v.legs in ("round", "turned")
    f = Field(yb, s.seat, s.lean, xb, xb + flare, (s.height - s.seat) / math.cos(s.lean), s.curve)

    # posts
    on_top = v.back != "ladder" and seeded("crest on top").chance(0.45)
    end = f.top - 0.024 if on_top else f.top + (0.0 if metal else finial)
    slim = 0.56 if on_top else 0.78
    parts: list[Shape] = []
    under_crest = (sunk("crest", LAST, 0.16),) if on_top else ()
    for x, side in ((-1, "left"), (1, "right")) if v.back != "none" else ():
        foot = (x * (xb + 0.35 * math.tan(s.splay) * s.seat), yb + 1.2 * math.tan(s.splay) * s.seat, 0.0)
        line = bent((foot, f.at(x * xb, 0.0), f.at(x * f.high, end)), 0.3, 8)
        sizes = tuple(0.74 + 0.26 * min(1.0, p[2] / (0.8 * s.seat)) if p[2] < s.seat
                      else 1.0 - (1.0 - slim) * (p[2] - s.seat) / (line[-1][2] - s.seat) for p in line)
        parts.append(Bar(f"leg rear {side}", "frame", line, t, t, (0.0, 1.0, 0.0), under_crest, round_, sizes, (FIRST,),
                         () if on_top else (LAST,), edge=0.004))
    posts = [p.name for p in parts]

    # front legs, which run on up to carry the arms, and rear ones like them under a seat without a back
    head = s.seat + s.arm - 0.012 if v.arms else s.seat + 0.004 if rush else under
    turned = seeded("front leg turning").pick(tuple(TURNINGS))
    short = []
    rows = [("front", "", -1, xf, yf), *([("rear", " rear", 1, xb, yb)] if not posts else [])]
    for (end, tag, ky, x_, y), x, side in [(row, x, side) for row in rows for x, side in ((-1, "left"), (1, "right"))]:
        out = math.tan(s.splay) * s.seat
        foot, top = (x * (x_ + 0.5 * out), y + ky * 0.5 * out, 0.0), (x * x_, y, head)
        name, eased = f"leg {end} {side}", (LAST,) if rush and not v.arms else ()
        if v.legs == "turned":
            low = under - tall - 0.03               # a square block, for the rails, over the turned part
            short.append(leg(name, foot, (x * x_, y, low + 0.02), t, TURNINGS[turned], (sunk(f"block{tag} {side}", LAST),), False))
            parts.append(Bar(f"block{tag} {side}", "frame", ((x * x_, y, low), top), t, t, (0.0, 1.0, 0.0), (), False,
                             (1.0, 0.8 if v.arms else 1.0), eased=(FIRST, *eased), edge=0.004))
        else:
            short.append(_front(name, foot, top, under, t, v.legs, eased))
    parts += short
    held = [f"block{tag} {side}" if v.legs == "turned" else f"leg {end} {side}"
            for end, tag, *_ in rows for side in ("left", "right")]
    fore, posts, legs = held[:2], posts or held[2:], short if len(rows) > 1 else [*short, *parts[:2]]

    # rails
    zr, wide = (s.seat - 0.016 if rush else under - tall / 2), (tall if rush else 0.5 * t)
    standing = named(parts)
    corners = [at_height(standing[name].path, zr) for name in (*fore, posts[1], posts[0])]
    ends = (*fore, posts[1], posts[0])
    rails = [rail(name, corners[a], corners[b], (ends[a], ends[b]), t, wide, tall, rush)
             for name, a, b in (("rail front", 0, 1), ("rail right", 1, 2), ("rail rear", 3, 2), ("rail left", 0, 3))]
    parts += rails
    low, high = seeded("stretcher place").draw((0.32, 0.5)) * s.seat, (0.5 if round_ else 0.8) * t
    if s.footrest:                      # the ones in front and behind are the higher, and are stood on
        low = s.footrest - high * (0.56 if round_ else 0.5) - 1.35 * high - 0.022
    if v.back == "none":                # under the rails, and the blocks a turned leg has for them
        low = min(low, under - tall - 2.85 * high - 0.062)
    parts += stretchers(v.stretchers, legs, low, 0.5 * t, high, round_)
    if v.seat != "rush":
        count = math.ceil(s.width / BEARERS) - 1 if s.width > 0.8 else 0
        bearers = [Bar(f"bearer {k}", "frame", ((x, yf, zr), (x, yb, zr)), wide, tall, (0.0, 0.0, 1.0),
                       (sunk("rail front", FIRST), sunk("rail rear", LAST)), False)
                   for k, x in enumerate(2 * xf * ((k + 1) / (count + 1) - 0.5) for k in range(count))]
        parts += bearers
        rails = [*rails, *bearers]
    parts += _seat(v, s, rails, thick, xf, xb, yf, yb, under)

    if v.back == "none":
        return parts
    # the back, from post to post
    stands = v.back in ("slats", "spindles", "splat")
    thin = max(0.013, 0.42 * t)
    # a crest on the posts takes their ends whole, where the curve of the back turns it to them the most
    crest = max(0.74 * t, 0.93 * slim * t * (1.0 + 2 * s.curve / f.high) + 0.0022) if on_top else 1.08 * thin
    start = (0.05 if v.back == "cross" else 0.075 if stands else 0.13 if v.back == "ladder" else 0.17)
    parts += fill(v, f, Holders(posts[0], posts[1], t, thin, crest,
                                start + 0.02 * (v.seat == "pad"), taper=slim, over=0.5 * slim * t + 0.014 if on_top else None), seeded)
    if v.arms:
        parts += _arms(v, s, seeded, parts, fore, head)
    return parts


def _front(name, foot, top, under, t, shape, eased) -> Bar:
    """A front leg, thickest where the rails meet it, and slimmer from the seat up under an arm."""
    share = min(1.0, under / top[2])
    profile = tuple((k * share, w) for k, w in SHAPES[shape])
    if share < 0.99:
        profile = (*profile, (1.0, 0.72 if share < 0.9 else 1.0))
    return leg(name, foot, top, t, profile, (), shape != "round", eased)


def _seat(v: Variants, s: Sizes, rails: list[Bar], thick: float, xf: float, xb: float, yf: float, yb: float, under: float
          ) -> list[Shape]:
    t, on = s.leg, tuple(rests(r.name) for r in rails)
    if v.seat == "rush":
        return [rush_seat(((-xf, yf), (xf, yf), (xb, yb), (-xb, yb)), 0.0145, (t / 2 + CLEAR, t / 2 + 2 * CLEAR), s.seat,
                          tuple(rests(r.name, 0.03) for r in rails))]
    over = 0.008 if v.seat != "pad" else -0.001
    y0, y1 = yf - t / 2 - over, yb + t / 2 - 0.004
    front, back = xf + t / 2 + over, xb + t / 2 + over
    rear = (xb - t / 2 - CLEAR, yb - t / 2 - 2 * CLEAR)
    plain = v.back == "none"                    # nothing stands up through it
    if plain:
        y1 = -y0
    fore = (xf - t / 2 - CLEAR, yf + t / 2 + CLEAR) if v.arms else None
    if v.seat == "slatted":
        def half(y: float) -> float:
            return front + (back - front) * (y - y0) / (y1 - y0)
        posts = [] if plain else [(rear[1], 9.0, rear[0])] + ([(-9.0, fore[1], fore[0])] if fore else [])
        count = max(4, round(s.depth / 0.066))
        return slats_across({r.name: r for r in rails}, y0, y1, half, under, thick, count, 0.011, posts)
    y = (y0 + y1) / 2
    edge = min(0.013, 0.38 * t) if v.seat == "pad" else min(0.45 * thick, 0.006)
    outline = (rounded(((-front, y0), (front, y0), (back, y1), (-back, y1)), (0.022,) * 4) if plain
               else notched(front, back, y0, y1, rear, fore, 0.022, edge + 0.002))
    if v.seat == "pad":
        return [board(outline, s.seat - 0.008, thick - 0.008, on, edge, -0.012, "pad", "pad", y=y)]
    metal = v.top in METALS
    return [board(outline, s.seat, thick, on, edge, 0.003 if metal else 0.005, y=y)]


def _arms(v: Variants, s: Sizes, seeded: Streams, parts: list[Shape], fore: list[str], head: float) -> list[Shape]:
    """An arm on top of each front leg, back to the post."""
    size = seeded("joined arm")
    wide, over, rise = size.draw((0.040, 0.058)), size.draw((0.012, 0.035)), size.draw((0.0, 0.015))
    thick, z, made = 0.022, s.seat + s.arm - 0.011, []
    for x, side, front in ((-1, "left", fore[0]), (1, "right", fore[1])):
        post = named(parts)[f"leg rear {side}"]
        tip = named(parts)[front].path[-1]
        root = toward(at_height(post.path, z + rise), tip, 0.22 * s.leg)       # what crosses the back ends behind it
        slim = min(0.62, 0.56 * s.leg / wide)       # where it goes into the post
        if s.arm > HIGH_ARM:                        # which is slimmer that far up
            slim = min(slim, 0.70 * post.scales[min(range(len(post.path)), key=lambda i: abs(post.path[i][2] - root[2]))] * s.leg / wide)
        line, sizes = along(root, (tip[0], tip[1] - s.leg / 2 - over, z), ((0, slim), (0.75, 1.0), (1, 0.94)))
        made.append(Bar(f"arm {side}", "frame", line, wide, thick, (0.0, 0.0, 1.0),
                        (sunk(post.name, FIRST), rests(front, 0.02)), False, sizes, eased=(LAST,), edge=0.006))
    return made
