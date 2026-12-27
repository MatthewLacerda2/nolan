"""What stands on a desk, or is clamped to it, and holds its light out to +X: a goose neck, a post with an arm that slides on it, one long arm with
a weight, an arm with joints, one on a ball, a beam of light on a post, and the banker's lamp, whose shade lies across its stem. Pure Python.
A lamp's `form` is its foot, `post` what stands on that, and `arms` what goes out from there."""
import math
from dataclasses import replace

from core.furniture.lines import curved, oval
from core.furniture.parts import FIRST, LAST, Bar, Shape, Slab, rests, sunk
from core.mesh import Vec3, add, norm, scale, sub
from core.streams import Streams

from ..balance import board, domed, foot
from ..light import BULBS, HOLDER, MIDDLE, SOCKET, Light, bulb_bar, cone, head, make_shell, neck_of, over
from ..structure import Sizes, Variants
from ..way import UP, Way, spun, wire
from .reach import ball, surfaces, tip

Made = tuple[list[Shape], list[Light]]
JAW = 0.045             # where the pad of a clamp's screw is, m under the table top; it holds one of 4 cm at most
SOLE = 0.008            # the metal under a wooden foot, which is too light to hold a lamp, m thick at least
# a foot's thickness, from the least to the most, m: of metal, and of wood or stone
THICK = {"disc": ((0.010, 0.030), (0.018, 0.036)), "block": ((0.022, 0.033), (0.026, 0.046)), "domed": ((0.007, 0.020), (0.010, 0.028)), "board": ((0.009, 0.009), (0.022, 0.022)),
         "clamp": ((0.008, 0.008), (0.008, 0.008))}
DOME = 0.044            # how high a domed foot is, m
ACROSS: Vec3 = (0.0, 1.0, 0.0)


def desk(v: Variants, s: Sizes, seeded: Streams, far: bool = False) -> Made:
    if v.base == "banker":
        return _banker(v, s, seeded)
    near = MADE[v.base](v, s, seeded, False)
    out = _stretched(v, s, seeded)
    parts, lights = out if far else near
    if v.form == "clamp":
        return [*_clamp(), *parts], lights
    return [*_foot(v, s, near[0], out[0]), *parts], lights


def _stretched(v: Variants, s: Sizes, seeded: Streams) -> Made:
    """The same lamp with its arm stretched out, or as it is where that does not move."""
    return MADE[v.base](v, s, seeded, True)


def _foot(v: Variants, s: Sizes, near: list[Shape], out: list[Shape]) -> list[Shape]:
    """What holds a lamp as it is, and with its arm stretched out."""
    of_body = v.body != "none" and not any(p.role == "body" for p in near)       # or its arms are
    role, surface, thick = ("body", v.body, THICK[v.form][1]) if of_body else ("frame", v.metal, THICK[v.form][0])
    if v.form == "board":
        return [board(role, surface, 0.112 + 0.02 * s.reach, thick[0], (near, out), surfaces(v))]
    square = v.form == "block"
    r = (0.078 + 0.9 * (s.foot - 0.130)) * (0.80 if square else 1.0)
    wooden = surface == "wood"
    heavy, span = ("frame", v.metal), (SOLE, 0.024) if wooden else thick
    kept = [foot(*(heavy if wooden else (role, surface)), r, span, some, surfaces(v), square, stretched, DOME if v.form == "domed" and not wooden else 0.0) for some, stretched in ((near, False), (out, True))]
    under = max(kept, key=lambda p: (p.width, p.path[-1][2]))
    r, t = under.width / 2, under.path[-1][2]
    if v.form == "domed" and not wooden:
        return [domed("foot", role, r, t, DOME)]
    if not wooden:
        return [under]
    sole = replace(under, name="sole")
    low, high = UP.on(t), _levels(v)[1] - t
    on, r = (rests("sole"),), r + 0.004         # the wood stands a little out over its sole
    if square:
        return [sole, Bar("foot", role, ((0.0, 0.0, t), (0.0, 0.0, t + high)), 2 * r, 2 * r, ACROSS, on, False, eased=(FIRST, LAST), edge=0.004, solid=True)]
    if v.form == "domed":
        turns = [math.pi / 2 * k / 9 for k in range(9)]
        line = [(0.0, r - 0.002), (0.002, r), (0.008, r), *((0.008 + (high - 0.008) * math.sin(a), max(0.020, 0.985 * r * math.cos(a))) for a in turns)]
        return [sole, spun("foot", role, low, line, on, sides=48, solid=True)]
    return [sole, spun("foot", role, low, [(0.0, r), (high, r)], on, sides=48, solid=True, eased=0.003)]


def _levels(v: Variants, body: bool | None = None) -> tuple[float, float]:
    """Where a stem begins, inside its foot and over the metal under a wooden one; and the most that foot is high, where what is on it begins.
    `body` says that the foot is of the lamp's body, as it is by default where it has one."""
    body = v.body != "none" if body is None else body
    least, most = THICK[v.form][body]
    rise = DOME if v.form == "domed" else most
    return (0.7 * rise if body and v.body == "wood" else 0.6 * least), rise


def _held(v: Variants) -> str:
    """What a desk lamp's stem is let into."""
    return "clamp top" if v.form == "clamp" else "foot"


def _clamp() -> list[Shape]:
    """A jaw on the table's edge: a plate on top, a back beyond the edge, a tongue under it with a screw. The table is at +X of the edge."""
    edge, wide = -0.030, 0.040
    top = Bar("clamp top", "frame", ((edge - 0.010, 0.0, 0.004), (0.026, 0.0, 0.004)), wide, 0.008, (0.0, 0.0, 1.0), (), False, eased=(LAST,), edge=0.002, solid=True)
    back = Bar("clamp back", "frame", ((edge - 0.006, 0.0, 0.001), (edge - 0.006, 0.0, -0.058)), 0.008, wide, ACROSS, (rests("clamp top", 0.009),), False, edge=0.002, solid=True)
    low = Bar("clamp low", "frame", ((edge - 0.010, 0.0, -0.060), (0.020, 0.0, -0.060)), wide, 0.008, (0.0, 0.0, 1.0), (rests("clamp back", 0.009),), False, eased=(LAST,), edge=0.002, solid=True)
    screw = spun("clamp screw", "frame", Way((0.0, 0.0, -0.088), (0.0, 0.0, 1.0)), [(0.0, 0.010), (0.003, 0.013), (0.012, 0.013), (0.015, 0.0045), (JAW - 0.007, 0.0045), (JAW - 0.006, 0.012),
                                                                                       (0.088 - JAW + 0.004, 0.012)], (rests("clamp low", 0.03),), sides=14, solid=True)
    return [top, back, low, screw]


def _down(tilt: float) -> Vec3:
    return (math.sin(tilt), 0.0, -math.cos(tilt))


def _knuckle(name: str, at: Vec3, r: float, half: float, joins: tuple = ()) -> Bar:
    return spun(name, "frame", Way(add(at, (0.0, half, 0.0)), (0.0, -1.0, 0.0)), [(0.0, r - 0.002), (0.002, r), (2 * half - 0.002, r), (2 * half, r - 0.002)], joins, sides=18)


def _gooseneck(v: Variants, s: Sizes, seeded: Streams, far: bool) -> Made:
    """A neck that bends, from the foot itself or from a stiff post."""
    size, r, (low, rise) = seeded("gooseneck"), 0.0065, _levels(v)
    out, z = 0.16 + 0.10 * s.reach, s.height - r
    tilt = math.radians(size.draw((0.0, 30.0)))
    end = (out, 0.0, z - size.draw((0.03, 0.08)))
    post = v.post != "none"
    stiff = max(0.42 * z, rise + 0.06) if post else 0.30 * z         # so far up it does not bend
    start = stiff - 0.050 if post else low
    line = curved(((0.0, 0.0, start), (0.0, 0.0, stiff), (0.004, 0.0, 0.62 * z), (0.16 * out, 0.0, 0.88 * z), (0.52 * out, 0.0, z), (0.88 * out, 0.0, z - 0.25 * (z - end[2])), end), 6)
    line = tuple((x, y, min(h, z)) for x, y, h in line)
    if far:                     # its lower part is stiff, the rest bent flat
        long = sum(math.dist(a, b) for a, b in zip(line, line[1:]))
        line = curved(((0.0, 0.0, start), (0.0, 0.0, stiff + 0.03), (0.12 * long, 0.0, stiff + 0.03 + 0.16 * long), (0.72 * long, 0.0, stiff + 0.03 + 0.24 * long)), 6)
    if post:
        holder = spun("post", "frame", UP, [(low, 0.015), (rise + 0.006, 0.015), (rise + 0.012, 0.009), (stiff - 0.018, 0.009), (stiff - 0.014, 0.012), (stiff - 0.002, 0.012), (stiff, 0.010)],
                      (sunk(_held(v), FIRST),), sides=18)
        neck = wire("neck", line, 2 * r, (sunk("post", FIRST),), sides=12, up=ACROSS)
    else:
        neck = wire("neck", line, 2 * r, (sunk(_held(v), FIRST),), sides=12, up=ACROSS)
        holder = spun("collar foot", "frame", UP, [(low, 0.016), (rise + 0.014, 0.0155), (rise + 0.021, 0.009)], (sunk(_held(v), FIRST), rests("neck", 0.05)), sides=18)
    stub, way = tip("stub", line[-1], _down(tilt), r + 0.001, ("neck",), 0.022)
    more, lit = head("", s.shade, v.bulb, way, "stub", v.holder)
    return [holder, neck, stub, *more], lit


def _student(v: Variants, s: Sizes, seeded: Streams, far: bool) -> Made:
    """An arm that slides up and down a post, or one to each side."""
    size, (low, rise) = seeded("student"), _levels(v)
    z, wide = s.height - size.draw((0.035, 0.075)), s.shade.wide
    out = max(0.13 + 0.06 * s.reach, wide / 2 + 0.036)
    tilt = 0.0 if v.holder == "carrier" else math.radians(size.draw((0.0, 26.0)))
    held, up = (sunk("foot", FIRST),), (0.0, 0.0, 1.0)
    if v.post == "round":
        r = 0.0075
        posts: list[Shape] = [spun("post", "frame", UP, [(low, 2.0 * r), (rise + 0.012, 2.0 * r), (rise + 0.018, r), (s.height - 0.018, r), (s.height - 0.016, 1.5 * r), (s.height - 0.010, 1.7 * r),
                                                         (s.height - 0.003, 1.2 * r), (s.height, 0.4 * r)], held, sides=18)]
        slide: Shape = spun("slide", "frame", UP.on(z - 0.022), [(0.0, r + 0.004), (0.004, r + 0.0075), (0.040, r + 0.0075), (0.044, r + 0.004)], (rests("post", 0.04),), sides=20)
        side = r + 0.0075
    elif v.post == "square":
        posts = [Bar("post", "frame", ((0.0, 0.0, low), (0.0, 0.0, s.height)), 0.014, 0.014, ACROSS, held, False, eased=(LAST,), edge=0.0015)]
        side = 0.0125
        slide = Bar("slide", "frame", ((0.0, 0.0, z - 0.020), (0.0, 0.0, z + 0.020)), 2 * side, 2 * side, ACROSS, (rests("post", 0.04),), False, eased=(FIRST, LAST), edge=0.002)
    else:
        gap, side = 0.020, 0.010
        posts = [wire(f"post {k}", ((0.0, y, low), (0.0, y, s.height - 0.006)), 0.0095, held, sides=12, up=ACROSS) for k, y in enumerate((-gap, gap))]
        posts.append(Bar("post top", "frame", ((0.0, 0.0, s.height - 0.014), (0.0, 0.0, s.height)), 0.018, 2 * gap + 0.020, ACROSS, (rests("post 0", 0.02), rests("post 1", 0.02)), False,
                         eased=(LAST,), edge=0.003))
        slide = Bar("slide", "frame", ((0.0, 0.0, z - 0.013), (0.0, 0.0, z + 0.013)), 2 * side, 2 * gap + 0.020, ACROSS, (rests("post 0", 0.02), rests("post 1", 0.02)), False,
                    eased=(FIRST, LAST), edge=0.003)
    parts, lights = [*posts, slide], []
    for tag, way_out in ((" right", 1.0), (" left", -1.0)) if v.lights == 2 else (("", 1.0),):
        start = side - 0.002
        marks = ((0.0, 0.0), (0.5, 0.0), (1.0, 0.0)) if v.arms == "straight" else ((0.0, 0.0), (0.10, 0.003), (0.26, 0.022), (0.52, 0.044), (0.82, 0.038), (0.98, 0.010), (1.0, -0.012))
        path = [(way_out * (start + (out - start) * t), 0.0, z + h) for t, h in marks]
        arm = wire("arm" + tag, path if v.arms == "straight" else curved(path, 5), 0.0102, (sunk("slide", FIRST),), sides=12, up=ACROSS)
        joint = ball("joint" + tag, path[-1], 0.0115, arm.name)
        x, y, h = _down(tilt)
        stub, way = tip("stub" + tag, path[-1], (way_out * x, y, h), 0.0070, (joint.name, arm.name), 0.030)
        more, lit = head(tag, s.shade, v.bulb, way, stub.name, v.holder)
        parts += [arm, joint, stub, *more]
        lights += lit
    if v.lights == 1:           # the screw that holds the slide
        parts.append(spun("screw", "frame", Way((-side + 0.002, 0.0, z), (-1.0, 0.0, 0.0), ACROSS), [(0.0, 0.0032), (0.009, 0.0032), (0.010, 0.0085), (0.016, 0.0085), (0.018, 0.006)],
                          (rests("slide", 0.008),), sides=14))
    return parts, lights


def _boom(v: Variants, s: Sizes, seeded: Streams, far: bool) -> Made:
    """One long arm that tips on a post, or between two plates, a weight at its short end."""
    size, (low, rise) = seeded("boom"), _levels(v)
    long, short, slope = 0.24 + 0.12 * s.reach, size.draw((0.08, 0.13)), math.radians(size.draw((-4.0, 30.0)))
    tilt = math.radians(size.draw((4.0, 34.0)))
    up = s.height - 0.03 - max(0.0, long * math.sin(slope))
    if far:
        slope = 0.0
    d, n, yoke = (math.cos(slope), 0.0, math.sin(slope)), (-math.sin(slope), 0.0, math.cos(slope)), v.post == "yoke"
    pivot, side = (0.0, 0.0, up), (0.0, 0.0 if yoke else 0.0162, 0.0)        # the arm passes beside a post
    ends = [add(add(pivot, side), scale(d, t)) for t in (-short, long)]
    if yoke:
        posts: list[Shape] = [Bar(f"post {k}", "frame", ((0.0, y, low), (0.0, y, up + 0.014)), 0.022, 0.004, ACROSS, (sunk("foot", FIRST),), False, eased=(LAST,), edge=0.001)
                              for k, y in enumerate((-0.0135, 0.0135))]
    else:
        posts = [spun("post", "frame", UP, [(low, 0.015), (rise + 0.012, 0.015), (rise + 0.019, 0.0075), (up - 0.020, 0.0075), (up - 0.014, 0.010), (up + 0.014, 0.010), (up + 0.020, 0.004)],
                      (sunk("foot", FIRST),), sides=18)]
    pin = _knuckle("pin", add(pivot, scale(side, 0.8)), 0.0085, 0.0195 if yoke else 0.0165, tuple(rests(p.name, 0.03) for p in posts))
    arms = [wire(name, tuple(add(p, scale(n, off)) for p in ends), thick, (rests("pin", 0.03),), sides=12, up=ACROSS)
            for name, off, thick in ((("arm", 0.0072, 0.0068), ("arm 2", -0.0072, 0.0068)) if v.arms == "pair" else (("arm", 0.0, 0.0110),))]
    held = tuple(rests(a.name, 0.03) for a in arms)
    weights = {"cylinder": [(-0.004, 0.012), (0.0, 0.0165), (0.040, 0.0165), (0.045, 0.012)], "disc": [(-0.002, 0.024), (0.0, 0.026), (0.016, 0.026), (0.018, 0.024)],
               "drop": [(-0.004, 0.012), (0.006, 0.0175), (0.018, 0.0205), (0.032, 0.018), (0.044, 0.011), (0.052, 0.004)]}
    heavy = spun("weight", "frame", Way(ends[0], scale(d, -1.0), ACROSS), weights[seeded("boom weight").pick(tuple(weights))], held, sides=20, solid=True)
    wrist = _knuckle("wrist", ends[1], 0.0112, 0.012, held)
    stub, way = tip("stub", ends[1], _down(tilt), 0.0075, ("wrist", arms[-1].name), 0.032)
    more, lit = head("", s.shade, v.bulb, way, "stub", v.holder)
    return [*posts, pin, *arms, heavy, wrist, stub, *more], lit


def _arm(tag: str, form: str, a: Vec3, b: Vec3, joints: tuple[str, str], off: float, role: str) -> list[Shape]:
    """A jointed lamp's arm between two knuckles: one tube, or two flat bars with, on some, a spring between them."""
    joins = (sunk(joints[0], FIRST), sunk(joints[1], LAST))
    if form == "single":
        side = (0.0, math.copysign(0.0062, off - 0.010), 0.0)       # the two pass each other in the elbow
        return [wire(f"arm {tag}", (add(a, side), add(b, side)), 0.0115, joins, role, sides=12, up=ACROSS)]
    out: list[Shape] = [Bar(f"arm {tag} {side}", role, (add(a, (0.0, y, 0.0)), add(b, (0.0, y, 0.0))), 0.0075 if role == "frame" else 0.0130, 0.0045, ACROSS, joins, False, edge=0.001)
                        for side, y in (("front", -off), ("rear", off))]
    if form == "sprung":
        way = norm(sub(b, a))
        p, q = add(a, scale(way, 0.045)), add(a, scale(way, 0.045 + 0.38 * math.dist(a, b)))
        out.append(wire(f"rod {tag}", (a, add(q, scale(way, 0.02))), 0.0032, (sunk(joints[0], FIRST),), up=ACROSS))
        coils = 14
        line = [(math.dist(p, q) * (k + t) / coils, min(0.0068, off - 0.0036) if t else min(0.0052, off - 0.0048)) for k in range(coils) for t in (0.0, 0.5)] + [(math.dist(p, q), min(0.0052, off - 0.0048))]
        out.append(spun(f"spring {tag}", "frame", Way(p, way, ACROSS), line, (rests(f"rod {tag}", 0.02),), sides=10))
    return out


def _jointed(v: Variants, s: Sizes, seeded: Streams, far: bool) -> Made:
    """Two arms, their elbow behind the foot."""
    size, role = seeded("jointed"), "body" if v.body != "none" else "frame"
    share, back, tilt = size.draw((0.98, 1.12)), math.radians(size.draw((8.0, 30.0))), math.radians(size.draw((6.0, 34.0)))
    slope = math.radians(size.draw((-22.0, 34.0)))
    start, rise = _levels(v, False)         # its body is its arms
    z0 = rise + (0.020 if v.post == "short" else 0.105)
    low = 0.27 + 0.13 * s.reach
    low = min(low, (s.height - z0 - 0.04) / math.cos(back))         # its elbow is the highest it goes, or its head is
    high = max(share * low * 0.92, 0.20)
    a = (0.0, 0.0, z0)
    if far:
        b, c, tilt = add(a, (low, 0.0, 0.0)), add(a, (low + high, 0.0, 0.0)), math.radians(34.0)
    else:
        b = add(a, (-low * math.sin(back), 0.0, low * math.cos(back)))
        clear = rise + 0.015 + (0.050 if v.shade == "strip" else 0.034 + over(s.shade, v.bulb, v.holder) + 0.5 * s.shade.wide * math.sin(tilt))
        slope = max(slope, math.asin(max(-1.0, min(0.9, (clear - b[2]) / high))))        # its head is off the table
        c = add(b, (high * math.cos(slope), 0.0, high * math.sin(slope)))
    half = 0.0165
    post = spun("post", "frame", UP, [(start, 0.014), (rise + 0.002, 0.014), (rise + 0.006, 0.010), (z0 - 0.006, 0.010)], (sunk(_held(v), FIRST),), sides=18)
    parts: list[Shape] = [post, _knuckle("joint low", a, 0.0125, half, (rests("post", 0.02),)), _knuckle("joint elbow", b, 0.0125, half), _knuckle("joint wrist", c, 0.0115, half)]
    parts += _arm("low", v.arms, a, b, ("joint low", "joint elbow"), 0.0128, role)
    upper = _arm("high", v.arms, b, c, ("joint elbow", "joint wrist"), 0.0070, role)
    parts += upper
    on = ("joint wrist", *(p.name for p in upper if p.name.startswith("arm")))
    if v.shade == "strip":
        neck, way = tip("stub", c, (0.0, 0.0, -1.0), 0.0075, on, 0.034)
        more, lit = _strip(s, (c[0] - 0.030, 0.0, way.at[2] - 0.0047), 0.0, rests("stub", 0.004))
        return [*parts, neck, *more], lit
    stub, way = tip("stub", c, _down(tilt), 0.0075, on, 0.034)
    more, lit = head("", s.shade, v.bulb, way, "stub", v.holder)
    return [*parts, stub, *more], lit


def _ball(v: Variants, s: Sizes, seeded: Streams, far: bool) -> Made:
    """One arm that leans any way from a ball in the foot, or on a short post."""
    size, (low, rise) = seeded("ball"), _levels(v)
    slope, tilt = math.radians(size.draw((38.0, 50.0))), math.radians(size.draw((0.0, 24.0)))
    r, stem, z0 = 0.0165, 0.045, rise + (0.018 if v.post == "low" else 0.105)
    long = min((s.height - z0) / math.sin(slope), 0.32 + 0.08 * s.reach)
    stands = v.shade == "globe"             # a globe is on the end of its arm, what opens hangs from it
    if not stands:                          # and is clear of the arm
        near = ((s.shade.wide / 2 + 0.018, stem + over(s.shade, v.bulb, v.holder)), (neck_of(s.shade) + 0.010, stem))     # its rim, and the cup at its neck
        tilt = max(tilt, *(math.asin(max(0.0, min(0.7, out / h - 1.0 / math.tan(slope)))) for out, h in near))
    if far:
        slope = 0.0
    at = (0.0, 0.0, z0)
    end = add(at, (long * math.cos(slope), 0.0, long * math.sin(slope)))
    post = spun("post", "frame", UP, [(low, 0.017), (rise + 0.003, 0.017), (rise + 0.008, 0.012), (z0 - 0.006, 0.012)], (sunk("foot", FIRST),), sides=18)
    joint = ball("joint low", at, r, "post")
    arm = wire("arm", (at, end), 0.0110, (sunk("joint low", FIRST),), sides=12, up=ACROSS)
    knob = ball("joint", end, 0.0125, "arm")
    stub, way = tip("stub", end, UP.along if stands else _down(tilt), 0.0075, ("joint", "arm"), stem)
    more, lit = head("", s.shade, v.bulb, way, "stub", v.holder)
    return [post, joint, arm, knob, stub, *more], lit


def _beam(v: Variants, s: Sizes, seeded: Streams, far: bool) -> Made:
    """A long flat light on a hinge at the top of a post."""
    size, (low, rise) = seeded("beam"), _levels(v)
    tilt, back = math.radians(size.draw((-3.0, 12.0))), size.draw((0.05, 0.11)) if v.post == "leaning" else 0.0
    if v.form == "clamp":
        back = min(back, 0.05)
    top = (-back, 0.0, s.height - 0.010)
    held = (sunk(_held(v), FIRST),)
    path = ((0.0, 0.0, low), top)
    if v.post == "round":
        post: Shape = spun("post", "frame", UP, [(low, 0.013), (rise + 0.006, 0.013), (rise + 0.010, 0.0075), (top[2], 0.0075)], held, sides=18, solid=True)
    elif v.post == "blade":
        post = Bar("post", "frame", path, 0.007, 0.034, ACROSS, held, False, edge=0.0015, solid=True)
    else:
        post = Bar("post", "frame", path, 0.013, 0.013 if v.post == "square" else 0.020, ACROSS, held, False, edge=0.0015, solid=True)
    hinge = _knuckle("hinge", top, 0.0100, 0.018, (rests("post", 0.03),))
    more, lit = _strip(s, add(top, scale((math.cos(tilt), 0.0, math.sin(tilt)), 0.009)), tilt, rests("hinge", 0.008))
    return [post, hinge, *more], lit


def _strip(s: Sizes, start: Vec3, tilt: float, held) -> Made:
    """A flat bar from `start` on, its far end `tilt` up, with a line of small lights under it."""
    long, wide, thick, y = s.shade.wide, 0.036, 0.011, 0.013
    d, n = (math.cos(tilt), 0.0, math.sin(tilt)), (-math.sin(tilt), 0.0, math.cos(tilt))

    def at(along: float, under: float) -> Vec3:
        return add(start, add(scale(d, along), scale(n, -under)))
    bar = Bar("shade", "shade", (at(0.0, 0.0), at(long, 0.0)), wide, thick, n, (held,), False, eased=(FIRST, LAST), edge=0.004)
    lamp = Bar("bulb", "bulb", tuple(at(t, thick / 2 + 0.0008) for t in (0.024, long - 0.012)), 2 * y, 0.0024, n, (rests("shade", 0.003),), False, edge=0.0006)
    return [bar, lamp], [Light(at((long + 0.012) / 2, thick / 2 + 0.0008), "down", scale(n, -1.0), "strip", 120.0)]


def _banker(v: Variants, s: Sizes, seeded: Streams) -> Made:
    """Its shade lies across, held at its two ends by a fork on the stem, and so do its socket and its bulb, up inside it."""
    size, shade = seeded("banker"), s.shade
    top, half = s.height, shade.wide / 2
    rim = top - shade.tall
    at, hub = rim + 0.36 * shade.tall, rim - size.draw((0.050, 0.070))
    way = Way((0.0, 0.0, top), (0.0, 0.0, -1.0))
    shell = make_shell("shade", shade, way, 0.0, False)
    # where its outer face is at the height that the fork takes it
    out = _radius(shell.line, shade.tall * 0.64)
    r, thick, heavy = 0.0075, size.draw((0.012, 0.020)), v.body != "none"
    role = "body" if heavy else "frame"
    wide, deep = 0.150 + 0.04 * s.reach, 0.125

    def slab(name: str, z: float, share: float, tall: float, joins: tuple = ()) -> Slab:
        w, d = share * wide, share * deep
        outline = ((-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2)) if v.form == "block" else oval(w * 1.1, d * 1.1, 2.0 if v.form == "disc" else 5.0)
        return Slab(name, role, (0.0, 0.0, z), (1.0, 0.0, 0.0), ACROSS, outline, tall, joins, 0.003, solid=not heavy)
    if v.form == "stepped":
        feet = [slab("foot low", 0.0, 1.0, 0.012), slab("foot", 0.012, 0.72, thick, (rests("foot low"),))]
        thick += 0.012
    else:
        thick += 0.006 if v.form == "block" else 0.0
        feet = [slab("foot", 0.0, 1.0, thick)]
    long = hub - thick
    line = [(thick - 0.006, 3.6 * r), (thick + 0.004, 3.6 * r), (thick + 0.010, 2.6 * r), (thick + 0.020, 1.3 * r), (thick + 0.030, r)]
    if v.post == "turned":
        line += [(thick + 0.45 * long + d, q * r) for d, q in ((-0.014, 1.0), (-0.008, 1.9), (0.0, 2.3), (0.008, 1.9), (0.014, 1.0))]
    if v.post == "column":
        line = [*line[:3], (thick + 0.020, 2.3 * r), (thick + 0.45 * long, 2.0 * r), (hub - 0.034, 1.5 * r), (hub - 0.030, 2.2 * r), (hub - 0.024, 2.2 * r), (hub - 0.020, r)]
    stem = spun("stem", "frame", UP, [*line, (hub - 0.012, r), (hub - 0.008, 0.0125), (hub + 0.010, 0.0125), (hub + 0.014, 0.010)], (sunk("foot", FIRST),), sides=20, solid=True)
    parts: list[Shape] = [*feet, stem, shell]
    for k, x in (("left", -1.0), ("right", 1.0)):
        end = (x * (out + 0.0075), 0.0, at)
        path = curved(((x * 0.004, 0.0, hub), (x * 0.45 * half, 0.0, hub - 0.004), (x * (half + 0.004), 0.0, hub + 0.45 * (at - hub)), end), 5)
        parts.append(wire(f"fork {k}", path, 0.0062, (sunk("stem", FIRST),), sides=10, up=ACROSS))
        parts.append(spun(f"knob {k}", "frame", Way((x * (out - 0.0015), 0.0, at), (x, 0.0, 0.0), ACROSS), [(0.0, 0.005), (0.004, 0.0085), (0.013, 0.0085), (0.017, 0.004)],
                          (rests("shade", 0.007), rests(f"fork {k}", 0.02)), sides=14))
    middle, tall = rim + 0.44 * shade.tall, BULBS[v.bulb].tall         # of the bulb, which lies along the shade
    lies = Way((-0.030, 0.0, middle), (1.0, 0.0, 0.0), ACROSS)
    neck = spun("neck", "frame", UP, [(hub + 0.013, 0.0085), (hub + 0.016, 0.0085), (hub + 0.018, 0.0060), (middle - SOCKET + 0.002, 0.0060)], (rests("stem", 0.013),), sides=14)
    inner = spun("socket", "frame", lies, [(0.0, SOCKET - 0.003), (0.003, SOCKET), (HOLDER, SOCKET)], (rests("neck", 0.008),), sides=16)
    lamp = bulb_bar("bulb", v.bulb, lies.on(HOLDER), "socket")
    return [*parts, neck, inner, lamp], [Light(lies.point(HOLDER + MIDDLE * tall), "down", (0.0, 0.0, -1.0), v.bulb, cone(half, middle - rim))]


def _radius(line, h: float) -> float:
    for (a, r), (b, q) in zip(line, line[1:]):
        if a <= h <= b:
            return r + (q - r) * (h - a) / (b - a)
    return line[-1][1]


MADE = {"gooseneck": _gooseneck, "student": _student, "boom": _boom, "jointed": _jointed, "ball": _ball, "beam": _beam}
