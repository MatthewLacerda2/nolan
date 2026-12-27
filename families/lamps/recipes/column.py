"""What stands on one spot with its head on top: a turned column, a vase, a stick on a disc, a candlestick, blocks, stacked balls, three
legs, a loop of tube. Pure Python. The head begins at `Sizes.mount`."""
import math
from dataclasses import replace

from core.furniture.lines import bent
from core.furniture.members import TURNINGS
from core.furniture.parts import FIRST, LAST, Bar, Shape, rests, sunk
from core.furniture.supports import flared, glides, star, ways
from core.furniture.weight import DENSITY
from core.streams import Streams

from ..balance import plate
from ..light import SOCKET, Light, head
from ..structure import Sizes, Variants
from ..way import UP, soft, spun, wire

HEAVIEST = 9.0                  # kg, of a body of stone: a bigger one is a door stop
NECK = SOCKET - 0.002           # the radius of what a socket stands on, m
Made = tuple[list[Shape], str]          # a base's parts, and the name of the last

# a vase from its foot up: (share of its height, share of its radius), and its height for its width
VASES = {
    "ginger": (1.30, ((0, 0.62), (0.03, 0.64), (0.22, 0.78), (0.48, 0.97), (0.66, 1.0), (0.80, 0.90), (0.91, 0.58), (0.955, 0.42), (1, 0.42))),
    "gourd": (1.62, ((0, 0.58), (0.03, 0.62), (0.16, 0.92), (0.30, 1.0), (0.44, 0.86), (0.55, 0.52), (0.63, 0.50), (0.76, 0.66), (0.87, 0.54), (0.95, 0.30), (1, 0.27))),
    "baluster": (1.65, ((0, 0.60), (0.04, 0.60), (0.08, 0.46), (0.14, 0.46), (0.34, 0.82), (0.56, 1.0), (0.72, 0.86), (0.86, 0.46), (0.94, 0.33), (1, 0.38))),
    "orb": (0.92, ((0, 0.40), (0.05, 0.55), (0.20, 0.85), (0.38, 0.99), (0.52, 1.0), (0.70, 0.88), (0.86, 0.60), (0.96, 0.32), (1, 0.28))),
    "cylinder": (1.45, ((0, 0.95), (0.02, 1.0), (0.10, 1.0), (0.50, 1.0), (0.88, 1.0), (0.95, 0.93), (0.985, 0.70), (1, 0.45))),
    "bottle": (1.75, ((0, 0.78), (0.03, 0.86), (0.18, 1.0), (0.34, 0.95), (0.52, 0.66), (0.68, 0.36), (0.84, 0.23), (1, 0.21))),
    "urn": (1.45, ((0, 0.62), (0.04, 0.62), (0.07, 0.30), (0.16, 0.24), (0.24, 0.40), (0.46, 0.86), (0.68, 1.0), (0.80, 0.96), (0.86, 0.72), (0.93, 0.66), (1, 0.44))),
}


def column(v: Variants, s: Sizes, bulb: str, seeded: Streams, far: bool = False) -> tuple[list[Shape], list[Light]]:
    parts, on = MADE[v.base](v, s, seeded)
    more, light = head("", s.shade, bulb, UP.on(s.mount), on, v.holder)
    return [*parts, *more], [light]


def _neck(name: str, z: float, s: Sizes, on: str, wide: float) -> Shape:
    """The metal between a body and the socket: a cap on the body, a rod where there is room, a ring under the socket."""
    room = s.mount - z
    if room < 0.030:
        return spun(name, "frame", UP.on(z), [(0.0, wide), (0.35 * room, wide), (0.6 * room, 0.7 * wide + 0.3 * NECK), (room, NECK)], (rests(on),))
    rod = max(0.0055, 0.7 * s.stem)
    return spun(name, "frame", UP.on(z), [(0.0, wide), (0.004, wide), (0.010, 0.72 * wide), (0.014, rod + 0.001), (0.018, rod), (room - 0.013, rod),
                                          (room - 0.010, NECK), (room, NECK)], (rests(on),))


def _turned(v: Variants, s: Sizes, seeded: Streams) -> Made:
    """A wooden column and its foot, from one lathe; over a metre up it has its turning twice."""
    size, tall = seeded("turned"), s.mount > 0.9
    c = size.draw((0.024, 0.030)) if tall else size.draw((0.030, 0.042))
    foot = s.foot * (1.02 if tall else 0.95)
    rise = size.draw((0.05, 0.075)) * (1.35 if tall else 1.0)
    top = s.mount - 0.05
    base = [(0.0, foot - 0.003), (0.003, foot), (0.32 * rise, foot), (0.40 * rise, 0.93 * foot), (0.46 * rise, 0.80 * foot), (0.66 * rise, 0.55 * foot),
            (0.86 * rise, 0.36 * foot + 0.3 * c), (rise, c), (rise + 0.006, 1.12 * c), (rise + 0.014, 1.12 * c), (rise + 0.020, 0.72 * c)]
    z = rise + 0.022
    if v.form == "spool":
        count = max(3, round((top - z) / (2.3 * c)))
        step = (top - z) / count
        shaft = [(z + step * (k + t), r * c) for k in range(count) for t, r in ((0.06, 0.62), (0.25, 0.92), (0.5, 1.05), (0.75, 0.92), (0.94, 0.62))] + [(top, 0.62 * c)]
    elif v.form == "tapered":
        shaft = [(z + (top - z) * t, r * c) for t, r in ((0.02, 0.95), (0.3, 0.92), (0.7, 0.74), (0.93, 0.60), (0.95, 0.85), (0.98, 0.85), (1.0, 0.62))]
    elif tall:
        half = (top - z) / 2
        shaft = [(z + half * t, r * c) for t, r in TURNINGS[v.form][1:-1]]
        shaft += [(z + half * (2 - t), r * c) for t, r in TURNINGS[v.form][::-1]]
    else:
        shaft = [(z + (top - z) * t, r * c) for t, r in TURNINGS[v.form][1:]]
    body = spun("body", "body", UP, [*base, *shaft], sides=28)
    return [body, _neck("neck", top, s, "body", 0.62 * c + 0.002)], "neck"


def _vase(v: Variants, s: Sizes, seeded: Streams) -> Made:
    size, (share, line) = seeded("vase"), VASES[v.form]
    r, plinth = s.body, size.draw((0.010, 0.020))
    room = s.mount - plinth
    tall = 2 * r * share * size.draw((0.92, 1.10))
    longest = room - 0.028
    tall = min(max(tall, 0.62 * longest), longest)      # a small one on a long neck looks like a bulb on a stick
    r = min(r, tall / share / 1.6 if tall < 2 * r * share * 0.8 else r)
    foot = spun("foot", "frame", UP, [(0.0, line[0][1] * r + 0.008), (0.5 * plinth, line[0][1] * r + 0.008), (0.7 * plinth, line[0][1] * r + 0.003),
                                      (plinth, line[0][1] * r + 0.003)], sides=36, solid=True)
    points = [(a * tall, b * r) for a, b in line]
    body = spun("body", "body", UP.on(plinth), soft(points, 3), (rests("foot"),), sides=40)
    return [foot, body, _neck("neck", plinth + tall, s, "body", min(line[-1][1] * r + 0.002, 0.034))], "neck"


def _stick(v: Variants, s: Sizes, seeded: Streams) -> Made:
    size, tall = seeded("stick"), s.mount > 0.9
    thick, square = size.draw((0.012, 0.018)) if tall else size.draw((0.010, 0.020)), seeded("stick foot").chance(0.25)
    foot, top, r = plate("foot", "frame", (s.foot if tall else 0.92 * s.foot) * (0.9 if square else 1.0), thick, square), s.mount, s.stem
    if v.form == "double":
        gap = 2.6 * r
        bridge = spun("bridge", "frame", UP.on(top - 0.030), [(0.0, gap + 1.5 * r), (0.008, gap + 1.5 * r), (0.012, NECK), (0.030, NECK)], sides=20)
        rods = [wire(f"rod {k}", ((x, 0.0, 0.5 * thick), (x, 0.0, top - 0.026)), 2 * r * 0.8, (sunk("foot", FIRST), sunk("bridge", LAST)), sides=12)
                for k, x in enumerate((-gap, gap))]
        return [foot, *rods, bridge], "bridge"
    if v.form == "star":                # four or five flat arms on the floor for a plate, the stem in their middle
        count, out = 5 if seeded("stick star").chance(0.5) else 4, s.foot * (1.28 if tall else 1.05)
        turned, high = ways(count, math.pi / 2), 0.036 if tall else 0.026
        wide, deep, near = (0.022, 0.013, 0.024) if tall else (0.016, 0.010, 0.018)
        arms = star("arm", turned, ((near, high), (0.55 * out, 0.62 * high), (out, 0.010)), (wide, deep), (1.0, 0.95, 0.75), sunk("stem", FIRST), 0.002, True)
        hub = near + 0.007
        line = [(high - 0.020, hub - 0.006), (high - 0.014, hub), (high + 0.014, hub), (high + 0.022, 0.6 * hub), (high + 0.030, r), (top - 0.016, r), (top - 0.010, NECK), (top, NECK)]
        return [*arms, *glides(arms, turned, out - 0.012, 0.011, 0.010), spun("stem", "frame", UP, line, sides=20)], "stem"
    line = [(0.5 * thick, 1.9 * r), (thick + 0.010, 1.9 * r), (thick + 0.016, 1.3 * r), (thick + 0.020, r)]
    if v.form == "ringed":
        low, high = thick + 0.034, top - 0.030
        for z in ((low + 0.04, (low + high) / 2, high - 0.06) if tall else (low, high) if high - low > 0.03 else ()):
            line += [(z - 0.012, r), (z - 0.006, 1.5 * r), (z - 0.003, 1.95 * r), (z + 0.003, 1.95 * r), (z + 0.006, 1.5 * r), (z + 0.012, r)]
    line += [(top - 0.016, r), (top - 0.010, NECK), (top, NECK)]
    return [foot, spun("stem", "frame", UP, line, (sunk("foot", FIRST),), sides=20)], "stem"


def _candlestick(v: Variants, s: Sizes, seeded: Streams) -> Made:
    size, tall = seeded("candlestick"), s.mount > 0.9
    r, thick = s.stem * size.draw((1.15, 1.45)), 0.007 if tall else 0.006
    f, rise, top = s.foot * (1.0 if tall else 0.86), size.draw((0.045, 0.075)) * (1.5 if tall else 1.0), s.mount
    line = [(0.5 * thick, 0.88 * f), (thick + 0.004, 0.88 * f), (thick + 0.008, 0.80 * f), (thick + 0.012, 0.80 * f)]
    line += flared(thick + 0.014, rise, r, 0.74 * f - r, (1.5, 2.4), (0.1, 0.25, 0.42, 0.6, 0.8, 1.0))
    z, room = line[-1][0], top - 0.016 - line[-1][0]

    def knop(at: float, out: float, half: float) -> list[tuple[float, float]]:
        return [(z + at * room + half * a, r + (out - 1) * r * b) for a, b in ((-1.0, 0.0), (-0.7, 0.55), (-0.3, 0.95), (0.3, 0.95), (0.7, 0.55), (1.0, 0.0))]
    if v.form == "column":              # a fluted one's proportions, plain: it swells, and stands on a block
        line += [(z + 0.02 * room, 1.9 * r), (z + 0.05 * room, 1.9 * r), (z + 0.07 * room, 1.55 * r), (z + 0.40 * room, 1.5 * r), (z + 0.86 * room, 1.2 * r),
                 (z + 0.88 * room, 1.8 * r), (z + 0.91 * room, 2.0 * r)]
    elif v.form == "knopped":
        for at, out in ((0.12, 2.4), (0.30, 1.7), (0.62, 2.8), (0.82, 1.8)) if tall else ((0.16, 2.2), (0.46, 2.9), (0.76, 2.0)):
            line += knop(at, out, 0.013 if tall else 0.011)
    else:
        line += [*knop(0.08, 1.8, 0.008), *knop(0.50, 1.8, 0.008), *knop(0.88, 1.8, 0.008)]
    line += [(top - 0.012, r), (top - 0.008, NECK), (top, NECK)]
    return [plate("foot", "frame", f, thick), spun("stem", "frame", UP, line, (sunk("foot", FIRST),), sides=32)], "stem"


def _block(v: Variants, s: Sizes, seeded: Streams) -> Made:
    size, r, up = seeded("block"), s.body, (0.0, 1.0, 0.0)
    share = size.draw((0.50, 0.80))
    room = s.mount - 0.030
    if v.form == "round":
        r *= 0.82 * min(1.0, math.sqrt(HEAVIEST / (DENSITY[v.body] * math.pi * (0.82 * r) ** 2 * share * room)))
        body = spun("body", "body", UP, [(0.0, r), (share * room, r)], sides=48, eased=0.004)
        return [body, _neck("neck", share * room, s, "body", 0.024)], "neck"
    if v.form == "slabs":                       # three of them, each turned a little on the one below
        parts, z, turn, count = [], 0.0, math.radians(size.draw((8.0, 24.0))), 4
        each = max(0.032, 0.72 * room * share / count + 0.012)
        r *= min(1.0, math.sqrt(HEAVIEST / (DENSITY[v.body] * (1.55 * r) ** 2 * each * count)))
        for k in range(count):
            a = turn * k
            parts.append(Bar(f"body {k}", "body", ((0.0, 0.0, z), (0.0, 0.0, z + each)), 1.55 * r, 1.55 * r, (-math.sin(a), math.cos(a), 0.0),
                             (rests(f"body {k - 1}"),) if k else (), False, eased=(FIRST, LAST), edge=0.005))
            z += each
        return [*parts, _neck("neck", z, s, f"body {count - 1}", 0.024)], "neck"
    if v.form == "obelisk":
        path, wide, deep, sizes = (0.0, 0.12, 0.88, 1.0), max(1.5 * r, 0.105), max(1.5 * r, 0.105), (1.0, 0.99, 0.44, 0.38)
        tall = 0.94 * room
    elif v.form == "pillar":
        path, wide, deep, sizes = (0.0, 1.0), 1.65 * r, max(size.draw((1.10, 1.35)) * r, 0.092), (1.0, 1.0)
        tall = min(0.9 * room, max(share * room, 2.2 * r))
    else:
        tall = min(0.8 * room, 1.6 * r)
        path, wide, deep, sizes = (0.0, 1.0), max(1.6 * r, 0.115), max(1.6 * r, 0.115), (1.0, 1.0)
    thin = min(1.0, math.sqrt(HEAVIEST / (DENSITY[v.body] * wide * deep * tall * (0.5 if v.form == "obelisk" else 1.0))))
    wide, deep = thin * wide, thin * deep
    body = Bar("body", "body", tuple((0.0, 0.0, t * tall) for t in path), wide, deep, up, (), False, sizes, eased=(FIRST, LAST), edge=0.004)
    return [body, _neck("neck", tall, s, "body", min(0.024, 0.18 * min(wide, deep)) if v.form != "obelisk" else 0.018)], "neck"


def _stack(v: Variants, s: Sizes, seeded: Streams) -> Made:
    size, parts, z = seeded("stack"), [plate("foot", "frame", max(0.62 * s.body, 0.050), 0.014)], 0.014
    room, count = 0.94 * (s.mount - 0.05), seeded("stack count").pick((2, 3, 3, 4) if v.form != "discs" else (4, 5, 6))
    shares = {"balls": [1.0] * count, "graded": [1.0 - 0.19 * k for k in range(count)], "discs": [1.0 - 0.10 * (k % 2) for k in range(count)]}[v.form]
    flat = size.draw((0.80, 0.98)) if v.form != "discs" else size.draw((0.34, 0.46))
    r = min(s.body, (room - 0.005 * count) / (2 * flat * 0.95 * sum(shares)))
    if v.body == "stone":
        r *= min(1.0, (HEAVIEST / (DENSITY["stone"] * 4.0 * flat * sum((share * r) ** 3 for share in shares))) ** (1 / 3))
    on = "foot"
    for k, share in enumerate(shares):
        q = share * r
        half = flat * q * math.cos(math.asin(0.34))
        turns = [math.pi * j / 12 - math.pi / 2 for j in range(13)]
        line = [(half + max(-half, min(half, flat * q * math.sin(a))), max(0.34 * q, q * math.cos(a))) for a in turns]
        line = [p for j, p in enumerate(line) if j == 0 or p[0] > line[j - 1][0] + 1e-4]
        parts.append(spun(f"body {k}", "body", UP.on(z), line, (rests(on),), sides=32))
        z, on = z + line[-1][0], f"body {k}"
        if k < count - 1:
            parts.append(spun(f"washer {k}", "frame", UP.on(z), [(0.0, 0.40 * q), (0.005, 0.40 * q)], (rests(on),), sides=24))
            z, on = z + 0.005, f"washer {k}"
    return [*parts, _neck("neck", z, s, on, max(0.012, 0.32 * shares[-1] * r))], "neck"


def _tripod(v: Variants, s: Sizes, seeded: Streams) -> Made:
    size, tall, wooden = seeded("tripod"), s.mount > 0.9, v.body == "wood"
    out = size.draw((0.31, 0.345)) if tall else size.draw((0.112, 0.135))
    out *= 1.05 if tall and v.form == "crossed" else 1.0        # its legs come together lower, and leave more weight above
    thick = (size.draw((0.029, 0.036)) if tall else size.draw((0.013, 0.017))) * (1.0 if wooden else 0.62)
    role, ways = "body" if wooden else "frame", [math.pi / 2 + 2 * math.pi * k / 3 for k in range(3)]
    if v.form == "crossed":             # each leg leans past the axis, and they meet the head's plate on the far side
        neck = 0.082 if tall else 0.045     # long enough for a wide shade to come down over the plate
        z, head_out = s.mount - neck, 0.42 * out
        hub = spun("hub", "frame", UP.on(z), [(0.0, head_out + 1.3 * thick), (0.014, head_out + 1.3 * thick), (0.018, 0.024), (0.045, NECK), (neck, NECK)], sides=32, solid=True)
        turn = math.radians(132.0)
        ends = [((out * math.cos(a), out * math.sin(a), 0.0), (head_out * math.cos(a + turn), head_out * math.sin(a + turn), z + 0.007)) for a in ways]
    else:
        r = max(2.1 * thick, 0.026)
        z = s.mount - (0.12 if tall else 0.055)
        hub = spun("hub", "frame", UP.on(z - 0.5 * r), [(0.0, 0.8 * r), (0.004, r), (r, r), (1.25 * r, 0.55 * r), (1.4 * r, 0.009), (s.mount - z + 0.5 * r - 0.012, 0.009),
                                                       (s.mount - z + 0.5 * r - 0.008, NECK), (s.mount - z + 0.5 * r, NECK)], sides=24, solid=True)
        near = 0.62 * thick / math.sin(math.pi / 3) + 0.001
        ends = [((out * math.cos(a), out * math.sin(a), 0.0), (near * math.cos(a), near * math.sin(a), z)) for a in ways]
    legs = [Bar(f"leg {k}", role, (foot, tuple(p + (q - p) * 0.75 for p, q in zip(foot, top)), top), thick, thick, (0.0, 1.0, 0.0), (sunk("hub", LAST),),
                sizes=(0.62, 1.0, 0.9), level=(FIRST,), sides=14) for k, (foot, top) in enumerate(ends)]
    return [*legs, hub], "hub"


def _loop(v: Variants, s: Sizes, seeded: Streams) -> Made:
    size, tall = seeded("loop"), s.mount > 0.9
    thick, r, square = size.draw((0.016, 0.026)), s.stem * 1.05, seeded("loop foot").chance(0.5)
    foot = plate("foot", "frame", s.foot * (0.95 if tall else 0.82) * (0.9 if square else 1.0), thick, square)
    half, high = size.draw((0.10, 0.14)), size.draw((1.15, 1.6))
    half = half if tall else min(1.1 * s.body, 0.155)
    room = s.mount - thick - 0.030
    high = room if v.form != "ring" and tall else min(room, 2 * half * (1.0 if v.form == "ring" else high))
    half = min(half, high / 2)
    low, top = thick + r - 0.0006, thick + high - r
    loops = []
    for k, (x, y) in enumerate(((1.0, 0.0), (0.0, 1.0)) if v.form == "twist" else ((1.0, 0.0),)):
        if v.form == "ring":
            mid = (low + top) / 2
            path = [((top - low) / 2 * math.cos(a) * x, 0.0, mid + (top - low) / 2 * math.sin(a)) for a in (2 * math.pi * j / 48 - math.pi / 2 for j in range(48))]
        else:
            w = half * (1.0 if v.form == "frame" else 0.95)
            corners = ((0.0, low), (w, low), (w, top), (-w, top), (-w, low), (0.0, low))
            path = bent([(a * x, a * y, z) for a, z in corners], (0.022 if v.form == "frame" else 0.9 * w), 6)[:-1]
        side = (-y, x, 0.0)
        loops.append(Bar(f"loop {k}", "frame", tuple(path), 2 * r, 2 * r, side, (rests("foot", 0.004), *((rests("loop 0", 0.02),) if k else ())), closed=True, sides=12))
    neck = _neck("neck", top + r - 0.0012, s, "loop 0", 0.014)
    if v.form == "twist":
        neck = replace(neck, joins=(*neck.joins, rests("loop 1", 0.004)))
    return [foot, *loops, neck], "neck"


MADE = {"turned": _turned, "vase": _vase, "stick": _stick, "candlestick": _candlestick, "block": _block, "stack": _stack, "tripod": _tripod, "loop": _loop}
