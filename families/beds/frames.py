"""What carries the mattress: a recipe per frame, each with its headboard and footboard. Pure Python.

Every bed lies with its head to +Y and its foot to -Y, the middle of the mattress over the origin. A frame of posts and rails
(`slatted`, `metal`, `poster`, `sleigh`, `upholstered`) carries slats on ledges of its side rails; the others are a box or a
platform that the mattress lies on. A headboard on posts of its own stands on the floor behind those.
"""
import math
from dataclasses import replace

from core.furniture.lines import Profile, rounded
from core.furniture.members import SHAPES, leg, rail
from core.furniture.parts import FIRST, LAST, Bar, Shape, beside, rests, sunk
from core.furniture.soft import Soft, Wrap, about, bowed, folds, squared
from core.mesh import Vec2, Vec3
from core.streams import Streams

from .ends import SEWN, X, Y, Z, End, board, crown_drop, filled, knobs, padded_board, posts, rectangle, shelved, slab_board
from .kinds import PADDED
from .structure import Sizes, Variants

GAP = 0.012             # between the mattress and what stands round it, m
TUCK = 0.045            # and at a foot where a footboard or a post stands, with the bedding going down there
SLAT = 0.018            # how thick a slat is
BUN: Profile = ((0, 0.5), (0.1, 0.75), (0.4, 1.0), (0.66, 0.92), (0.82, 0.6), (1, 0.6))
TURNED: Profile = ((0, 0.52), (0.12, 0.72), (0.35, 0.95), (0.5, 0.62), (0.58, 0.9), (0.68, 0.9), (0.76, 0.66), (0.9, 1.0), (1, 1.0))
FEET: dict[str, Profile] = {**SHAPES, "bun": BUN, "rod": ((0, 1.0), (1, 1.0)), "turned": TURNED, "tapered": ((0, 0.6), (1, 1.0)), "round": ((0, 0.6), (1, 1.0)),
                            "pencil": ((0, 0.8), (1, 1.0)), "tube": ((0, 1.0), (1, 1.0)), "square": ((0, 1.0), (1, 1.0))}
ROUND = frozenset({"round", "turned", "tube", "rod", "bun"})


def tucked(v: Variants) -> bool:
    """Whether something stands at the foot, over the mattress's underside."""
    return v.footboard != "none" or v.frame in ("sleigh", "poster")


def frame_parts(v: Variants, s: Sizes, seeded: Streams) -> list[Shape]:
    return {"slatted": _posted, "metal": _posted, "poster": _posted, "sleigh": _sleigh, "upholstered": _upholstered}.get(v.frame, _boxed)(v, s, seeded)


def _halves(s: Sizes) -> Vec2:
    return s.width / 2, s.length / 2


# ---------- slats ---------------------------------------------------------------------

def _bearers(v: Variants, s: Sizes, seeded: Streams, limit: float = 0.004) -> list[Shape]:
    """Ledges along the two side rails, the slats on them, and under a wide bed a beam on feet of its own."""
    hx, hy = _halves(s)
    size = seeded("slats")
    wide, share = size.draw((0.065, 0.095)), size.draw((0.0, 1.0))
    ledge = 0.012 if v.frame == "metal" else 0.030
    z, out = s.deck - SLAT, []
    for name, side in (("left", -1), ("right", 1)):
        x = side * (hx + GAP - 0.011 + 0.0015)
        out.append(Bar(f"ledge {name}", "slats", ((x, -hy + 0.02, z - ledge / 2), (x, hy - 0.02, z - ledge / 2)), 0.022, ledge, Z, (rests(f"side rail {name}", limit),), round=False))
    on = ["ledge left", "ledge right"]
    if s.width > 1.2:
        out.append(Bar("beam", "slats", ((0.0, -hy + 0.03, z - 0.03), (0.0, hy - 0.03, z - 0.03)), 0.045, 0.06, Z, round=False))
        for k, y in enumerate((-0.62 * hy, 0.0, 0.62 * hy)):
            out.append(leg(f"middle foot {k}", (0.0, y, 0.0), (0.0, y, z - 0.035), 0.036, ((0, 1.0), (1, 1.0)), (sunk("beam", LAST),), True, role="slats"))
        on.append("beam")
    pitch = wide + 0.05 + 0.025 * share
    count = math.ceil((2 * hy - 0.10 - wide) / pitch) + 1
    step = (2 * hy - 0.10 - wide) / (count - 1)
    half = hx + GAP - 0.004
    for k in range(count):
        y = -hy + 0.05 + wide / 2 + k * step
        out.append(Bar(f"slat {k}", "slats", ((-half, y, s.deck - SLAT / 2), (half, y, s.deck - SLAT / 2)), wide, SLAT, Z, tuple(rests(n) for n in on), round=False, edge=0.002))
    return out


# ---------- posts and rails -------------------------------------------------------------

def _shape(v: Variants, below: float, plain: float, tall: float) -> Profile:
    """A post's: its foot up to the height `below` where the rails start, plain up to `plain`, and what stands over that."""
    feet = "square" if v.frame == "metal" else v.feet
    out = [(t * below / tall, w) for t, w in FEET[feet][:-1]]
    out.append((below / tall, 1.0))
    if tall - plain < 0.25:
        return (*out, (1.0, 1.0))
    if v.feet == "pencil":
        return (*out, (plain / tall, 1.0), (1.0, 0.45))
    if v.feet != "turned":
        return (*out, (plain / tall, 1.0), (plain / tall + 0.02, 0.82), (1.0, 0.72))
    over = 1.0 - plain / tall
    return (*out, *((plain / tall + t * over, w) for t, w in ((0.0, 1.0), (0.04, 0.62), (0.08, 0.86), (0.12, 0.6), (0.38, 0.92), (0.46, 0.56), (0.52, 0.8), (0.58, 0.54),
                                                             (0.92, 0.42), (0.95, 0.62), (1.0, 0.5))))


def _posted(v: Variants, s: Sizes, seeded: Streams) -> list[Shape]:
    hx, hy = _halves(s)
    metal, flat = v.frame == "metal", v.feet not in ROUND
    top = s.deck + s.lip                                    # of the rails
    x, low = hx + GAP + s.past / 2, max(s.base + 0.35 * s.mattress, s.deck + s.lip + 0.055)
    head = End("head", hy + GAP + s.post / 2, x, s.post, low, s.head, flat)
    foot = End("foot", -hy - (TUCK if tucked(v) else GAP) - s.post / 2, x, s.post, max(top + 0.055, s.base + 0.2 * s.mattress), s.foot, flat)
    if v.footboard == "low":
        foot = End("foot", foot.y, x, s.post, top + (0.03 if metal else 0.055), s.foot, flat)
    kinds = {"head": v.headboard, "foot": _foot_kind(v, foot)}
    out: list[Shape] = []
    knobbed = metal or v.feet == "turned"
    over = 1.22 * s.post
    for end in (head, foot):
        kind = kinds[end.name]
        plain = end.top if kind != "none" else top
        if v.crest == "arched" and kind not in ("none", "planks", "panel", "cane"):
            plain -= crown_drop(end, v)
        tall = s.posts if v.frame == "poster" else plain + (0.0 if kind == "none" else 0.02)
        eased = kind != "none" or v.frame == "poster"
        out += posts(end, tall, _shape(v, top - s.rail, plain + 0.01, tall), eased)
        if knobbed and eased:
            wide = over if tall == plain + 0.02 else 0.75 * s.post
            out += knobs(end, tall, wide if v.frame != "poster" else 0.95 * s.post, wide if v.frame != "poster" else 1.1 * s.post)
        if kind != "none":
            out += filled(kind, end, v, seeded)
    for name, side in (("left", -1), ("right", 1)):
        out.append(rail(f"side rail {name}", (side * x, foot.y, top - s.rail / 2), (side * x, head.y, top - s.rail / 2), (f"foot post {name}", f"head post {name}"), s.post,
                        s.past, s.rail))
    for end in (head, foot):
        out.append(rail(f"{end.name} rail", (-x, end.y, top - s.rail / 2), (x, end.y, top - s.rail / 2), end.names, s.post, min(s.past, 0.6 * s.post), s.rail))
    return out + _bearers(v, s, seeded)


def _foot_kind(v: Variants, foot: End) -> str:
    """What fills a footboard: as the headboard, where there is room for it."""
    if v.footboard == "none":
        return "none"
    if foot.top - foot.low < 0.24:
        return "planks" if v.frame != "metal" else "bars"
    return v.headboard


def _sleigh(v: Variants, s: Sizes, seeded: Streams) -> list[Shape]:
    """Two ends that curl outward to a roll."""
    hx, hy = _halves(s)
    size = seeded("sleigh")
    curl, roll = size.draw((0.08, 0.13)), size.draw((0.036, 0.048))
    top, x = s.deck + s.lip, hx + GAP + s.past / 2
    out: list[Shape] = []
    for end, sign, y, high, reach in (("head", 1, hy + GAP + s.post / 2, s.head, curl), ("foot", -1, -hy - TUCK - s.post / 2, s.foot, 0.75 * curl)):
        start, peak = top + 0.02, high - roll
        line = [(0.0, z) for z in (0.0, 0.5 * (top - s.rail), top - s.rail, start)]
        line += [(reach * (t ** 2.1), start + (peak - start) * t) for t in (0.12, 0.24, 0.36, 0.48, 0.6, 0.7, 0.8, 0.9, 1.0)]
        path = {side: tuple((side * x, y + sign * a, z) for a, z in line) for side in (-1, 1)}
        names = (f"{end} post left", f"{end} post right")
        for name, side in zip(names, (-1, 1)):
            out.append(Bar(name, "frame", path[side], s.post, s.post, X, round=False, level=(FIRST,), edge=0.004))
        inner = tuple((0.0, y + sign * a, z) for a, z in ((0.0, top - s.rail), *line[3:]))
        out.append(Bar(f"{end} panel", "frame", inner, 0.022, 2 * x - s.post + 0.014, X, tuple(rests(n, 0.012) for n in names), round=False))
        at = (y + sign * reach, peak)
        out.append(Bar(f"{end} roll", "frame", ((-x - 0.6 * s.post, *at), (x + 0.6 * s.post, *at)), 2 * roll, 2 * roll, Z, tuple(rests(n, 0.06) for n in (*names, f"{end} panel")),
                       eased=(FIRST, LAST), sides=16))
    for name, side in (("left", -1), ("right", 1)):
        out.append(rail(f"side rail {name}", (side * x, -hy - TUCK - s.post / 2, top - s.rail / 2), (side * x, hy + GAP + s.post / 2, top - s.rail / 2),
                        (f"foot post {name}", f"head post {name}"), s.post, s.past, s.rail))
    return out + _bearers(v, s, seeded)


# ---------- padded rails ------------------------------------------------------------------

def _upholstered(v: Variants, s: Sizes, seeded: Streams) -> list[Shape]:
    hx, hy = _halves(s)
    top = s.deck + s.lip
    gap = TUCK if tucked(v) else GAP
    low = top - s.rail
    out: list[Shape] = []
    y0, y1 = -hy - gap, hy + GAP - 0.001

    def padded(name: str, origin: Vec3, x: Vec3, wide: float, tall: float, joins: tuple) -> Soft:
        shape = bowed(wide, tall, 0.018, step=0.11)
        return Soft(name, "body", origin, x, Z, shape, s.past, joins, edge=0.014, crown=(0.0, 0.004), folds=folds(seeded("rail cloth", name), 0.15, 0.1), grid=squared(shape), filled=170.0)
    outer = hx + GAP + s.past
    high = s.foot if v.footboard != "none" else top
    out.append(padded("foot rail", (0.0, y0, (low + high) / 2), X, 2 * outer, high - low, ()))
    for name, side in (("left", -1), ("right", 1)):
        # the outline is seen from outside: along Y on the right, and against it on the left
        out.append(padded(f"side rail {name}", (side * (hx + GAP), (y0 + y1) / 2, (low + top) / 2), (0.0, float(side), 0.0), y1 - y0 + 0.004, s.rail, (rests("foot rail", 0.012),)))
    feet = {"plinth": "square"}.get(v.feet, v.feet)
    thick = min(s.post, s.past - 0.006) if feet != "bun" else s.post - 0.002
    thick = min(thick, 0.022) if feet == "rod" else thick
    for name, side in (("left", -1), ("right", 1)):
        for end, y, on in (("foot", y0 - s.past / 2, "foot rail"), ("head", y1 - 0.10, f"side rail {name}")):
            at = side * (hx + GAP + s.past / 2)
            out.append(leg(f"leg {end} {name}", (at, y, 0.0), (at, y, low + 0.03), min(thick, s.past - 0.004), FEET[feet], (sunk(on, LAST), beside(f"side rail {name}", 0.036)),
                           feet not in ROUND))
    out += padded_board(v.headboard, v, s, seeded, outer + (0.035 if v.headboard == "winged" else 0.0), hy + GAP, outer)
    return out + _bearers(v, s, seeded, 0.006)


# ---------- platforms, boxes, drawers --------------------------------------------------------

def _hollow(name: str, role: str, box: tuple[float, float, float, float], z0: float, z1: float, joins: tuple, corner: float, filled_: float) -> Soft:
    """A box of boards, or a padded one, by its plan (from x, from y, to x, to y)."""
    a, b, c, d = box
    middle = ((a + c) / 2, (b + d) / 2)
    shape = about(rounded(((a, b), (c, b), (c, d), (a, d)), (corner,) * 4, 0.35), middle)
    return Soft(name, role, (*middle, z0), X, Y, shape, z1 - z0, joins, edge=0.004 if role != "body" else 0.014, blind=("under", "top"), filled=filled_)


def _boxed(v: Variants, s: Sizes, seeded: Streams) -> list[Shape]:
    hx, hy = _halves(s)
    size = seeded("base")
    inset, lean = size.draw((0.05, 0.22)), size.draw((0.0, 1.0))
    past = s.past
    y0, y1 = -hy - past, hy + GAP - 0.001
    soft = v.frame == "box"
    tall = {"platform": s.rail, "box": s.rail, "storage": s.deck - 0.055}[v.frame]
    low = max(s.deck - tall, 0.03 if v.feet == "skirt" else 0.05)
    deck = _hollow("deck", "body" if soft else "frame", (-hx - past, y0, hx + past, y1), low, s.deck, (), 0.03 if soft else 0.012,
                   {"platform": 190.0, "box": 75.0, "storage": 85.0}[v.frame])
    out: list[Shape] = [deck]
    if v.feet == "plinth":
        drawn = 0.05 if v.frame == "storage" else inset
        out.append(_hollow("plinth", "frame", (-hx + drawn, -hy + drawn, hx - drawn, hy - 0.5 * drawn), 0.0, low + 0.001, (rests("deck"),), 0.012, 70.0))
    else:
        feet = {"skirt": "square"}.get(v.feet, v.feet)
        thick = 0.026 if feet == "rod" else s.post
        splay = 0.35 * low if feet in ("round", "tapered") else 0.0
        xs = [-hx + 0.09, hx - 0.09] + ([0.0] if s.width > 1.2 else [])
        for i, x in enumerate(xs):
            for k, y in enumerate((-hy + 0.12, *((0.0,) if i == 2 else ()), hy - 0.12)):
                side = 0 if i == 2 else 1 if x > 0 else -1
                out.append(leg(f"foot {i} {k}", (x + splay * side, y + (splay * (1 if y > 0 else -1) if i < 2 else 0.0), 0.0), (x, y, low + 0.03), thick, FEET[feet], (sunk("deck", LAST),),
                               feet not in ROUND))
    if v.feet == "skirt":
        out.append(_skirt((-hx - past, y0, hx + past, y1), s.deck - 0.016, [p.name for p in out]))
    if v.frame == "storage":
        out += _drawers(v, s, seeded, low, lean)
    return out + _behind(v, s, seeded, hx + past)


def _behind(v: Variants, s: Sizes, seeded: Streams, half: float) -> list[Shape]:
    """The headboard of a bed that has no posts, on the floor behind it."""
    _, hy = _halves(s)
    size = seeded("headboard size")
    more, thick = size.draw((0.26, 0.34)), size.draw((0.022, 0.034))
    y, wide = hy + GAP, min(half + more, s.width / 2 + 0.42) if v.wide else half
    if v.headboard == "none":
        return []
    if v.headboard in PADDED:
        return padded_board(v.headboard, v, s, seeded, wide, y, half)
    if v.headboard == "shelved":
        return shelved(v, s, seeded, half, y)
    if v.headboard in ("panel", "planks") and v.style in ("modern", "mid_century", "industrial"):
        return slab_board(v, s, wide, y, thick)
    post = 0.055
    end = End("head", y + post / 2, half - post / 2, post, s.base + 0.35 * s.mattress, s.head, True)
    drop = crown_drop(end, v) if v.headboard in ("arched", "slats", "spindles") else 0.0
    tall = s.head - drop + 0.012
    return [*posts(end, tall, ((0, 1.0), (1, 1.0))), *filled(v.headboard, end, v, seeded),
            rail("head stretcher", (-end.x, end.y, 0.16), (end.x, end.y, 0.16), end.names, post, 0.022, 0.08)]


def _drawers(v: Variants, s: Sizes, seeded: Streams, low: float, share: float) -> list[Shape]:
    """Fronts on both long sides, with a handle or a knob each."""
    hx, hy = _halves(s)
    handle = seeded("handle").pick(("bar", "knob", "none"))
    out: list[Shape] = []
    y0, y1, z0, z1 = -hy + 0.04, hy - 0.04 - 0.30 * share, low + 0.022, s.deck - 0.030
    wide, tall = (y1 - y0) / v.drawers, z1 - z0
    for name, side in (("left", -1), ("right", 1)):
        face = side * (hx + s.past)
        for k in range(v.drawers):
            y = y0 + (k + 0.5) * wide
            front = board(f"drawer {name} {k}", 0.0, 0.0, z0, rectangle(wide / 2 - 0.005, tall), 0.018, (rests("deck"),), edge=0.003)
            front = replace(front, origin=(face - side * 0.001, y, z0 + tall / 2), x=(0.0, float(side), 0.0))
            out.append(front)
            out_ = face + side * 0.017
            if handle == "bar":
                for j, dy in enumerate((-0.07, 0.07)):
                    out.append(Bar(f"stay {name} {k} {j}", "handle", ((out_ - side * 0.004, y + dy, z1 - 0.06), (out_ + side * 0.026, y + dy, z1 - 0.06)), 0.007, 0.007, Z,
                                   (sunk(front.name, FIRST),), sides=6, solid=True))
                out.append(Bar(f"handle {name} {k}", "handle", ((out_ + side * 0.026, y - 0.09, z1 - 0.06), (out_ + side * 0.026, y + 0.09, z1 - 0.06)), 0.011, 0.011, Z,
                               tuple(rests(f"stay {name} {k} {j}", 0.012) for j in (0, 1)), sides=8, solid=True))
            elif handle == "knob":
                path = tuple((out_ + side * d, y, (z0 + z1) / 2) for d in (-0.004, 0.012, 0.016, 0.024, 0.029))
                out.append(Bar(f"knob {name} {k}", "handle", path, 0.032, 0.032, Z, (sunk(front.name, FIRST),), True, (0.4, 0.4, 0.9, 1.0, 0.6), sides=12, solid=True))
    return out


def _skirt(box: tuple[float, float, float, float], top: float, near: list[str]) -> Wrap:
    """A sheet of cloth all round a box, from under the mattress down to a finger over the floor, in shallow pleats."""
    x0, y0, x1, y1 = box
    corners = ((x0, y0), (x1, y0), (x1, y1 - 0.02), (x0, y1 - 0.02))
    line: list[Vec2] = []
    for k, (p, q) in enumerate(zip(corners, (*corners[1:], corners[0]))):
        length = math.dist(p, q)
        way = ((q[0] - p[0]) / length, (q[1] - p[1]) / length)
        before = corners[k - 1]
        size = math.dist(before, p)
        back = ((p[0] - before[0]) / size, (p[1] - before[1]) / size)
        line.append((p[0] + 0.006 * (way[1] + back[1]), p[1] - 0.006 * (way[0] + back[0])))
        pleats = max(2, round(length / 0.30))
        for i in range(1, 6 * pleats):
            t = i / (6 * pleats)
            off = 0.010 - 0.0085 * abs(math.cos(math.pi * pleats * t)) ** 6     # a pleat is a narrow fold that goes in
            line.append((p[0] + way[0] * length * t + way[1] * off, p[1] + way[1] * length * t - way[0] * off))
    return Wrap("skirt", "body", tuple(line), 0.012, (top,) * len(line), 0.006, round=False, closed=True,
                joins=(rests("deck", SEWN), *(beside(n, SEWN) for n in near if n != "deck")), filled=200.0)
