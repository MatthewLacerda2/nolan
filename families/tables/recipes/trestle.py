"""Two ends that stand by themselves, and a beam or a rod between them: posts on a foot, one or a pair, crossed bars, or legs that
lean together as a sawhorse's do."""
from core.furniture.lines import at_height
from core.furniture.parts import FIRST, LAST, Bar, Shape, sunk
from core.furniture.supports import crossed, crossing, sawhorse
from core.streams import Streams

from ..bases import METALS, Sitter
from ..made import Made
from ..structure import SPARE, Sizes, Variants
from ..tops import under

SIDES = ((-1, "left"), (1, "right"))
ACROSS = (0.0, 0.0, 1.0)
# the one share a form has of its own: a post's depth over its thickness; how far out a pair stands on its foot, and how far
# in the heads of leaning legs do
OWN = {"post": 1.35, "pair": 0.52, "crossed": 1.0, "sawhorse": 0.55}


def trestle(v: Variants, s: Sizes, seeded: Streams, sitter: Sitter) -> Made:
    size, metal, top = seeded("trestle"), v.frame in METALS, under(v, s)
    stout = size.draw((0.062, 0.080))
    t = (0.045 if metal else stout) * (1.0 if s.height < 0.9 else 0.92)
    if v.form == "crossed":             # a head hides the slanted ends of its two bars
        t = min(t, 0.068)
    at = max(s.width / 2 - max(0.15 * s.width, size.draw((0.24, 0.32))), sitter.half + SPARE + 0.5 * max(t, 0.045))
    # as far out as the feet of the seats at its sides leave free
    foot = min(size.draw((0.38, 0.44)) * s.depth, s.depth / 2 - sitter.under - sitter.sides - 0.014)
    tall, half = _head(v), s.depth / 2 - size.draw((0.012, 0.026) if v.top == "slats" else (0.020, 0.045))
    parts: list[Shape] = [Bar(f"head {side}", "frame", ((k * at, -half, top - tall / 2), (k * at, half, top - tall / 2)), max(t, 0.045), tall,
                              ACROSS, (), False, eased=(FIRST, LAST), edge=0.004) for k, side in SIDES]
    on = list(parts)
    make = {"post": _posts, "pair": _posts, "crossed": _crossed, "sawhorse": _sawhorse}[v.form]
    for k, side in SIDES:
        parts += make(v, s, OWN[v.form], side, k * at, t, foot, half, top - tall)
    if v.stretchers == "back":
        parts.append(_back(v, {p.name: p for p in parts}, t, {"pair": 0.62, "crossed": 0.80, "sawhorse": 0.45}[v.form] * top))
    else:
        parts.append(_tie(v, s, seeded, at, t, foot, half, top - tall))
    return Made(parts, on)


def _posts(v: Variants, s: Sizes, own: float, side: str, x: float, t: float, foot: float, half: float, z: float) -> list[Shape]:
    """One broad post, or two, on a foot that lies on the floor; a tie between two."""
    parts: list[Shape] = [Bar(f"foot {side}", "frame", ((x, -foot, 0.45 * t), (x, foot, 0.45 * t)), t, 0.9 * t, ACROSS, (), False,
                              eased=(FIRST, LAST), edge=0.005)]
    places = (0.0,) if v.form == "post" else (-own * foot, own * foot)
    deep = own * t if v.form == "post" else 0.86 * t
    for n, y in enumerate(places):
        parts.append(Bar(f"post {side} {n}", "frame", ((x, y, 0.45 * t), (x, y, z + 0.018)), 0.80 * t, deep, (0.0, 1.0, 0.0),
                         (sunk(f"foot {side}", FIRST), sunk(f"head {side}", LAST)), False, edge=0.004))
    if v.form == "pair":
        h = 0.42 * s.height
        parts.append(Bar(f"tie {side}", "frame", ((x, places[0], h), (x, places[1], h)), 0.5 * t, 0.9 * t, ACROSS,
                         (sunk(f"post {side} 0", FIRST), sunk(f"post {side} 1", LAST)), False))
    return parts


def _crossed(v: Variants, s: Sizes, own: float, side: str, x: float, t: float, foot: float, half: float, z: float) -> list[Shape]:
    """Two bars that cross, one before the other, each from the floor to the far end of the head."""
    thin, held = 0.40 * t, sunk(f"head {side}", LAST, 0.12)
    return crossed(f"cross {side}", (x - 0.5 * thin, x + 0.5 * thin), foot, _far(half, t), z + 0.5 * _head(v), (1.05 * t, thin), (held, held), 0.003)


def _head(v: Variants) -> float:
    """How tall the bar under the top is."""
    return 0.040 if v.frame in METALS else 0.058


def _far(half: float, t: float) -> float:
    """How far out crossed bars meet the head."""
    return half - 1.3 * t


def _sawhorse(v: Variants, s: Sizes, own: float, side: str, x: float, t: float, foot: float, half: float, z: float) -> list[Shape]:
    """Two legs that lean together, tied low down."""
    names = f"leg {side} 0", f"leg {side} 1", f"tie {side}"
    return [*sawhorse(names, (x, x), foot, own * foot, z + 0.018, 0.84 * t, sunk(f"head {side}", LAST), 0.30 * s.height, (0.42 * t, 0.80 * t))]


def _back(v: Variants, parts: dict[str, Bar], t: float, z: float) -> Bar:
    """What ties the two ends of a desk: a board on edge between the uprights behind who sits there, over their knees."""
    names = {"pair": "post {} 1", "crossed": "cross {} 0", "sawhorse": "leg {} 1"}[v.form]
    one, two = (parts[names.format(side)] for _, side in SIDES)
    return Bar("back", "frame", (at_height(one.path, z), at_height(two.path, z)), 0.34 * t, (0.8 if v.form == "crossed" else 1.6) * t, ACROSS, (sunk(one.name, FIRST), sunk(two.name, LAST)), False)


def _tie(v: Variants, s: Sizes, seeded: Streams, at: float, t: float, foot: float, half: float, z: float) -> Bar:
    """What keeps the two ends from racking: a beam on edge, or a round rod."""
    holder = {"post": "post {} 0", "pair": "tie {}", "crossed": "cross {} {}", "sawhorse": "tie {}"}[v.form]
    h = {"post": seeded("beam height").draw((0.28, 0.55)) * s.height, "pair": 0.42 * s.height, "sawhorse": 0.30 * s.height}.get(v.form)
    rod = v.stretchers == "rod"
    thin, tall = 0.42 * t, 1.25 * t if v.form == "post" else 0.62 * t
    if rod:
        thin = tall = 0.016 if v.frame in METALS else 0.42 * t
    if v.form == "crossed":             # through the crossing, into the nearer bar of each end
        h = crossing(foot, _far(half, t), z + 0.5 * _head(v))
        at -= 0.2 * t
        ends = "cross left 1", "cross right 0"
    else:
        ends = holder.format("left"), holder.format("right")
    return Bar(v.stretchers, "frame", ((-at, 0.0, h), (at, 0.0, h)), thin, tall, ACROSS, (sunk(ends[0], FIRST), sunk(ends[1], LAST)), rod)
