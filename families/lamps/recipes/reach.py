"""What reaches out to a side, +X, from a heavy foot: an arc, a pharmacy lamp's arm, a tree of heads, a goose neck, a jointed desk lamp, and
the banker's lamp, whose shade lies across its stem. Pure Python."""
import math

from core.furniture.lines import curved, oval
from core.furniture.parts import FIRST, LAST, Bar, Shape, Slab, rests, sunk
from core.mesh import Vec3, add, norm, scale, sub
from core.streams import Streams

from ..balance import foot
from ..light import SHORT, Light, bulb_bar, head, make_shell, over
from ..shell import solid_of
from ..structure import Sizes, Variants
from ..way import UP, Way, leaning, spun, wire

JAW = 0.045             # where the pad of a clamp's screw is, m under the table top; it holds one of 4 cm at most


def reach(v: Variants, s: Sizes, bulb: str, seeded: Streams, far: bool = False) -> tuple[list[Shape], list[Light]]:
    return MADE[v.base](v, s, bulb, seeded, far)


def _surfaces(v: Variants) -> dict[str, str]:
    return {"frame": v.metal, "shade": v.cover if v.cover != "none" else "metal", "bulb": "bulb", "body": v.body, "sleeve": "sleeve", "cord": "rubber"}


def _tip(name: str, at: Vec3, along: Vec3, r: float, on: tuple[str, ...], long: float = 0.030) -> tuple[Shape, Way]:
    """A short stub at the end of an arm that turns to where the head points, and the way of the head."""
    way = leaning(at, along)
    return spun(name, "frame", way, [(0.0, r), (0.004, r + 0.001), (long, r + 0.001)], tuple(rests(o, 0.03) for o in on), sides=14), way.on(long)


def _arc(v: Variants, s: Sizes, bulb: str, seeded: Streams, far: bool) -> tuple[list[Shape], list[Light]]:
    size, r = seeded("arc"), 1.05 * s.stem
    out, base_r = 0.80 + 0.34 * s.reach, size.draw((0.145, 0.175))
    square, x0 = seeded("arc foot").chance(0.45), -0.45 * base_r
    top, end = s.height - r, s.height - size.draw((0.14, 0.26))
    # straight up, then two quarters of ellipses: up to its highest point, and down to where the head hangs
    bend, crest = size.draw((0.34, 0.52)) * top, size.draw((0.50, 0.68)) * out
    turns = [math.pi / 2 * k / 12 for k in range(1, 13)]
    path = [(x0, 0.0, 0.008), (x0, 0.0, 0.5 * bend), (x0, 0.0, bend)]
    path += [(x0 + crest * (1 - math.cos(a)), 0.0, bend + (top - bend) * math.sin(a)) for a in turns]
    path += [(x0 + crest + (out - crest) * math.sin(a), 0.0, end + (top - end) * math.cos(a)) for a in turns]
    pole = wire("pole", path, 2 * r, (sunk("foot", FIRST, 0.3),), sides=14, up=(0.0, 1.0, 0.0))
    stub, way = _tip("stub", path[-1], (0.0, 0.0, -1.0), r + 0.001, ("pole",), 0.035)
    more, light = head("", s.shade, bulb, way, "stub", v.holder, r)
    others = [pole, stub, *more]
    surface = v.body if v.body != "none" else v.metal
    heavy = v.body != "none"
    base = foot("body" if heavy else "frame", surface, base_r, (0.045, 0.24) if heavy else (0.020, 0.09), others, _surfaces(v), square)
    return [base, *others], [light]


def _pharmacy(v: Variants, s: Sizes, bulb: str, seeded: Streams, far: bool) -> tuple[list[Shape], list[Light]]:
    size, r = seeded("pharmacy"), 0.85 * s.stem
    tall = s.height > 0.9
    z, out, tilt = s.height - 0.045, 0.22 + 0.12 * s.reach if tall else 0.13 + 0.06 * s.reach, math.radians(size.draw((8.0, 26.0)))
    slide = spun("slide", "frame", UP.on(z - 0.028), [(0.0, r + 0.004), (0.004, r + 0.0075), (0.052, r + 0.0075), (0.056, r + 0.004)], (rests("pole", 0.04),), sides=20)
    pole = spun("pole", "frame", UP, [(0.006, 2.0 * r), (0.034, 2.0 * r), (0.040, r), (0.52 * z, r), (0.52 * z + 0.004, r + 0.004), (0.52 * z + 0.026, r + 0.004), (0.52 * z + 0.03, 0.86 * r),
                                      (s.height - 0.012, 0.86 * r), (s.height - 0.010, 1.5 * r), (s.height - 0.003, 1.4 * r), (s.height, 0.4 * r)], (sunk("foot", FIRST),), sides=18)
    arm = wire("arm", ((r + 0.002, 0.0, z), (out, 0.0, z)), 1.35 * r, (sunk("slide", FIRST),), sides=12, up=(0.0, 0.0, 1.0))
    knob = spun("knob", "frame", Way((out - 0.012, 0.0, z), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)), [(0.0, 0.007), (0.004, 0.012), (0.020, 0.012), (0.024, 0.006)], (rests("arm", 0.03),), sides=16)
    stub, way = _tip("stub", (out, 0.0, z), (math.sin(tilt), 0.0, -math.cos(tilt)), 0.0075, ("knob", "arm"), 0.034)
    more, light = head("", s.shade, bulb, way, "stub", v.holder, 0.0085)
    others = [pole, slide, arm, knob, stub, *more]
    return [foot("frame", v.metal, (0.90 if tall else 0.62) * s.foot, (0.010, 0.040), others, _surfaces(v)), *others], [light]


def _tree(v: Variants, s: Sizes, bulb: str, seeded: Streams, far: bool) -> tuple[list[Shape], list[Light]]:
    size, r, count = seeded("tree"), 0.9 * s.stem, v.lights
    top, out, tall = s.height, 0.12 + 0.06 * s.reach, s.shade.tall
    lift, step = size.draw((0.02, 0.07)), max(0.17, 0.62 * tall + 0.07)
    turn = size.draw((0.0, 1.0))
    parts: list[Shape] = [spun("pole", "frame", UP, [(0.006, 2.0 * r), (0.030, 2.0 * r), (0.036, r), (top - 0.014, r), (top - 0.012, 1.5 * r), (top - 0.003, 1.4 * r), (top, 0.4 * r)],
                               (sunk("foot", FIRST),), sides=18)]
    lights = []
    for k in range(count):
        a, z = 2 * math.pi * (k + turn) / count, top - 0.05 - lift - (tall + 0.06 if v.holder == "gallery" else 0.03) - k * step
        dx, dy = math.cos(a), math.sin(a)
        band = spun(f"band {k}", "frame", UP.on(z - 0.014), [(0.0, r + 0.003), (0.003, r + 0.006), (0.025, r + 0.006), (0.028, r + 0.003)], (rests("pole", 0.04),), sides=16)
        tip = (out * dx, out * dy, z + lift)
        arm = wire(f"arm {k}", curved(((0.6 * r * dx, 0.6 * r * dy, z), (0.5 * out * dx, 0.5 * out * dy, z + 0.25 * lift), tip), 4), 0.0105, (rests(band.name, 0.02), rests("pole", 0.02)),
                   sides=10, up=(0.0, 0.0, 1.0))
        joint = _ball(f"joint {k}", tip, 0.0125, arm.name)
        slope = math.radians(seeded("tree head", k).draw((15.0, 52.0)))
        down = (math.sin(slope) * dx, math.sin(slope) * dy, -math.cos(slope)) if v.holder == "cap" else (0.0, 0.0, 1.0)
        stub, way = _tip(f"stub {k}", tip, down, 0.0075, (joint.name, arm.name), 0.030)
        more, light = head(f" {k}", s.shade, bulb, way, stub.name, v.holder, 0.0085)
        parts += [band, arm, joint, stub, *more]
        lights.append(light)
    return [foot("frame", v.metal, s.foot, (0.012, 0.030), parts, _surfaces(v)), *parts], lights


def _ball(name: str, at: Vec3, r: float, on: str, role: str = "frame", limit: float = 0.03) -> Bar:
    turns = [math.pi * k / 8 for k in range(9)]
    return spun(name, role, Way(add(at, (0.0, 0.0, -r)), (0.0, 0.0, 1.0)), [(r - r * math.cos(a), max(0.12 * r, r * math.sin(a))) for a in turns], (rests(on, limit),), sides=14)


def _on_foot(make):
    """A desk lamp whose arm moves: what `make` gives, on a foot that holds it as it is and with its arm stretched out, or on a clamp."""
    def whole(v: Variants, s: Sizes, bulb: str, seeded: Streams, far: bool) -> tuple[list[Shape], list[Light]]:
        near, out = make(v, s, bulb, seeded, False), _stretched(make, v, s, bulb, seeded)
        parts, light = out if far else near
        if v.form == "clamp":
            return [*_clamp(), *parts], [light]
        square = v.form == "block"
        r, thick = (0.078 + 0.9 * (s.foot - 0.130)) * (0.80 if square else 1.0), (0.022, 0.033) if square else (0.010, 0.026)
        two = [foot("frame", v.metal, r, thick, some[0], _surfaces(v), square, stretched) for some, stretched in ((near, False), (out, True))]
        return [max(two, key=lambda p: (p.width, p.path[-1][2])), *parts], [light]
    return whole


def _stretched(make, v: Variants, s: Sizes, bulb: str, seeded: Streams) -> tuple[list[Shape], Light]:
    """The same lamp with its arm stretched out."""
    return make(v, s, bulb, seeded, True)


def _held(v: Variants) -> str:
    """What a desk lamp's stem is let into."""
    return "clamp top" if v.form == "clamp" else "foot"


def _clamp() -> list[Shape]:
    """A jaw on the table's edge: a plate on top, a back beyond the edge, a tongue under it with a screw. The table is at +X of the edge."""
    edge, wide = -0.030, 0.040
    top = Bar("clamp top", "frame", ((edge - 0.010, 0.0, 0.004), (0.026, 0.0, 0.004)), wide, 0.008, (0.0, 0.0, 1.0), (), False, eased=(LAST,), edge=0.002, solid=True)
    back = Bar("clamp back", "frame", ((edge - 0.006, 0.0, 0.001), (edge - 0.006, 0.0, -0.058)), 0.008, wide, (0.0, 1.0, 0.0), (rests("clamp top", 0.009),), False, edge=0.002, solid=True)
    low = Bar("clamp low", "frame", ((edge - 0.010, 0.0, -0.060), (0.020, 0.0, -0.060)), wide, 0.008, (0.0, 0.0, 1.0), (rests("clamp back", 0.009),), False, eased=(LAST,), edge=0.002, solid=True)
    screw = spun("clamp screw", "frame", Way((0.0, 0.0, -0.088), (0.0, 0.0, 1.0)), [(0.0, 0.010), (0.003, 0.013), (0.012, 0.013), (0.015, 0.0045), (JAW - 0.007, 0.0045), (JAW - 0.006, 0.012),
                                                                                       (0.088 - JAW + 0.004, 0.012)], (rests("clamp low", 0.03),), sides=14, solid=True)
    return [top, back, low, screw]


def _gooseneck(v: Variants, s: Sizes, bulb: str, seeded: Streams, far: bool) -> tuple[list[Shape], Light]:
    size, r = seeded("gooseneck"), 0.0065
    out, z = 0.16 + 0.10 * s.reach, s.height - r
    tilt = math.radians(size.draw((0.0, 30.0)))
    end = (out, 0.0, z - size.draw((0.03, 0.08)))
    line = curved(((0.0, 0.0, 0.006), (0.0, 0.0, 0.30 * z), (0.004, 0.0, 0.62 * z), (0.16 * out, 0.0, 0.88 * z), (0.52 * out, 0.0, z), (0.88 * out, 0.0, z - 0.25 * (z - end[2])), end), 6)
    line = tuple((x, y, min(h, z)) for x, y, h in line)
    if far:                     # its lower half is stiff, the rest bent flat
        long = sum(math.dist(a, b) for a, b in zip(line, line[1:]))
        line = curved(((0.0, 0.0, 0.006), (0.0, 0.0, 0.30 * long), (0.10 * long, 0.0, 0.48 * long), (0.52 * long, 0.0, 0.54 * long)), 6)
    neck = wire("neck", line, 2 * r, (sunk(_held(v), FIRST),), sides=12, up=(0.0, 1.0, 0.0))
    stub, way = _tip("stub", line[-1], (math.sin(tilt), 0.0, -math.cos(tilt)), r + 0.001, ("neck",), 0.022)
    more, light = head("", s.shade, bulb, way, "stub", v.holder, r)
    collar = spun("collar foot", "frame", UP, [(0.005, 0.016), (0.040, 0.0155), (0.047, 0.009)], (sunk(_held(v), FIRST), rests("neck", 0.05)), sides=18)
    return [collar, neck, stub, *more], light


def _arm(tag: str, form: str, a: Vec3, b: Vec3, joints: tuple[str, str], off: float) -> list[Shape]:
    """A jointed lamp's arm between two knuckles: one tube, or two flat bars with, on some, a spring between them."""
    across, joins = (0.0, 1.0, 0.0), (sunk(joints[0], FIRST), sunk(joints[1], LAST))
    if form == "single":
        side = (0.0, math.copysign(0.0062, off - 0.010), 0.0)       # the two pass each other in the elbow
        return [wire(f"arm {tag}", (add(a, side), add(b, side)), 0.0115, joins, sides=12, up=across)]
    out: list[Shape] = [Bar(f"arm {tag} {side}", "frame", (add(a, (0.0, y, 0.0)), add(b, (0.0, y, 0.0))), 0.0075, 0.0045, across, joins, False, edge=0.001)
                        for side, y in (("front", -off), ("rear", off))]
    if form == "sprung":
        way = norm(sub(b, a))
        p, q = add(a, scale(way, 0.045)), add(a, scale(way, 0.045 + 0.38 * math.dist(a, b)))
        out.append(wire(f"rod {tag}", (a, add(q, scale(way, 0.02))), 0.0032, (sunk(joints[0], FIRST),), up=across))
        coils = 14
        line = [(math.dist(p, q) * (k + t) / coils, min(0.0068, off - 0.0036) if t else min(0.0052, off - 0.0048)) for k in range(coils) for t in (0.0, 0.5)] + [(math.dist(p, q), min(0.0052, off - 0.0048))]
        out.append(spun(f"spring {tag}", "frame", Way(p, way, across), line, (rests(f"rod {tag}", 0.02),), sides=10))
    return out


def _knuckle(name: str, at: Vec3, r: float, half: float, joins: tuple = ()) -> Bar:
    return spun(name, "frame", Way(add(at, (0.0, half, 0.0)), (0.0, -1.0, 0.0)), [(0.0, r - 0.002), (0.002, r), (2 * half - 0.002, r), (2 * half, r - 0.002)], joins, sides=18)


def _jointed(v: Variants, s: Sizes, bulb: str, seeded: Streams, far: bool) -> tuple[list[Shape], Light]:
    size = seeded("jointed")
    share, back, tilt = size.draw((0.98, 1.12)), math.radians(size.draw((8.0, 30.0))), math.radians(size.draw((6.0, 34.0)))
    rise = math.radians(size.draw((-22.0, 34.0)))
    z0 = 0.050
    low = 0.27 + 0.13 * s.reach
    low = min(low, (s.height - z0 - 0.04) / math.cos(back))         # its elbow is the highest it goes, or its head is
    high = share * low * 0.92
    a = (0.0, 0.0, z0)
    if far:
        b, c, tilt = add(a, (low, 0.0, 0.0)), add(a, (low + high, 0.0, 0.0)), math.radians(34.0)
    else:
        b = add(a, (-low * math.sin(back), 0.0, low * math.cos(back)))
        clear = 0.030 + (0.050 if v.shade == "strip" else 0.034 + over(s.shade, bulb, v.holder) + 0.5 * s.shade.wide * math.sin(tilt))
        rise = max(rise, math.asin(max(-1.0, min(0.9, (clear - b[2]) / high))))        # its head is off the table
        c = add(b, (high * math.cos(rise), 0.0, high * math.sin(rise)))
    half = 0.0165
    post = spun("post", "frame", UP, [(0.005, 0.014), (0.022, 0.014), (0.026, 0.010), (z0 - 0.006, 0.010)], (sunk(_held(v), FIRST),), sides=18)
    parts: list[Shape] = [post, _knuckle("joint low", a, 0.0125, half, (rests("post", 0.02),)), _knuckle("joint elbow", b, 0.0125, half), _knuckle("joint wrist", c, 0.0115, half)]
    parts += _arm("low", v.arms, a, b, ("joint low", "joint elbow"), 0.0128)
    upper = _arm("high", v.arms, b, c, ("joint elbow", "joint wrist"), 0.0070)
    parts += upper
    on = ("joint wrist", *(p.name for p in upper if p.name.startswith("arm")))
    if v.shade == "strip":
        more, light = _strip(s, c, on)
    else:
        stub, way = _tip("stub", c, (math.sin(tilt), 0.0, -math.cos(tilt)), 0.0075, on, 0.034)
        more, light = head("", s.shade, bulb, way, "stub", v.holder, 0.0085)
        more = [stub, *more]
    parts += more
    return parts, light


def _boom(v: Variants, s: Sizes, bulb: str, seeded: Streams, far: bool) -> tuple[list[Shape], Light]:
    """One long arm that tips on a post, a weight at its short end."""
    size, r = seeded("boom"), 0.0055
    long, short, rise = 0.24 + 0.12 * s.reach, size.draw((0.08, 0.13)), math.radians(size.draw((-4.0, 30.0)))
    tilt = math.radians(size.draw((4.0, 34.0)))
    up = s.height - 0.03 - max(0.0, long * math.sin(rise))
    if far:
        rise = 0.0
    d = (math.cos(rise), 0.0, math.sin(rise))
    pivot, side = (0.0, 0.0, up), (0.0, 0.0162, 0.0)        # the arm passes beside the post
    ends = [add(add(pivot, side), scale(d, t)) for t in (-short, long)]
    post = spun("post", "frame", UP, [(0.005, 0.015), (0.045, 0.015), (0.052, 0.0075), (up - 0.020, 0.0075), (up - 0.014, 0.010), (up + 0.014, 0.010), (up + 0.020, 0.004)],
                (sunk("foot", FIRST),), sides=18)
    pin = _knuckle("pin", add(pivot, scale(side, 0.8)), 0.0085, 0.0165, (rests("post", 0.03),))
    arm = wire("arm", (*ends,), 2 * r, (rests("pin", 0.03),), sides=12, up=(0.0, 1.0, 0.0))
    heavy = spun("weight", "frame", Way(ends[0], scale(d, -1.0), (0.0, 1.0, 0.0)), [(-0.004, 0.012), (0.0, 0.0165), (0.040, 0.0165), (0.045, 0.012)], (rests("arm", 0.03),), sides=20, solid=True)
    wrist = _knuckle("wrist", ends[1], 0.0105, 0.012, (rests("arm", 0.03),))
    stub, way = _tip("stub", ends[1], (math.sin(tilt), 0.0, -math.cos(tilt)), 0.0075, ("wrist", "arm"), 0.032)
    more, light = head("", s.shade, bulb, way, "stub", v.holder, 0.0085)
    return [post, pin, arm, heavy, wrist, stub, *more], light


def _strip(s: Sizes, at: Vec3, on: tuple[str, ...]) -> tuple[list[Shape], Light]:
    """A flat bar with a line of small lights under it, on the wrist by a short neck."""
    neck, way = _tip("stub", at, (0.0, 0.0, -1.0), 0.0075, on, 0.034)
    long, wide, thick = s.shade.wide, 0.036, 0.011
    z, x0 = way.at[2] - thick / 2 + 0.0008, at[0] - 0.030
    bar = Bar("shade", "shade", ((x0, 0.0, z), (x0 + long, 0.0, z)), wide, thick, (0.0, 0.0, 1.0), (rests("stub", 0.004),), False, eased=(FIRST, LAST), edge=0.004)
    y, under = 0.013, z - thick / 2
    ends = ((x0 + 0.012, 0.0, under - 0.0008), (x0 + long - 0.012, 0.0, under - 0.0008))
    lamp = Bar("bulb", "bulb", ends, 2 * y, 0.0024, (0.0, 0.0, 1.0), (rests("shade", 0.003),), False, edge=0.0006)
    return [neck, bar, lamp], Light((x0 + long / 2, 0.0, under - 0.002), "down", (0.0, 0.0, -1.0), "strip", 120.0)


def _banker(v: Variants, s: Sizes, bulb: str, seeded: Streams, far: bool) -> tuple[list[Shape], list[Light]]:
    """Its shade lies across, held at its two ends by a fork on the stem."""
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
    if v.form == "block":
        base: Shape = Slab("foot", role, (0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), ((-wide / 2, -deep / 2), (wide / 2, -deep / 2), (wide / 2, deep / 2), (-wide / 2, deep / 2)),
                           thick + 0.006, (), 0.003, solid=not heavy)
        thick += 0.006
    else:
        base = Slab("foot", role, (0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), oval(wide * 1.1, deep * 1.1, 2.0), thick, (), 0.0035, solid=not heavy)
    fancy = seeded("banker stem").chance(0.5)
    middle = [(thick + 0.45 * (hub - thick) + d, q * r) for d, q in ((-0.014, 1.0), (-0.008, 1.9), (0.0, 2.3), (0.008, 1.9), (0.014, 1.0))] if fancy else []
    stem = spun("stem", "frame", UP, [(0.5 * thick, 3.6 * r), (thick + 0.004, 3.6 * r), (thick + 0.010, 2.6 * r), (thick + 0.020, 1.3 * r), (thick + 0.030, r), *middle,
                                      (hub - 0.012, r), (hub - 0.008, 0.0125), (hub + 0.010, 0.0125), (hub + 0.014, 0.010)], (sunk("foot", FIRST),), sides=20, solid=True)
    parts: list[Shape] = [base, stem, shell]
    for k, x in (("left", -1.0), ("right", 1.0)):
        end = (x * (out + 0.0075), 0.0, at)
        line = curved(((x * 0.004, 0.0, hub), (x * 0.45 * half, 0.0, hub - 0.004), (x * (half + 0.004), 0.0, hub + 0.45 * (at - hub)), end), 5)
        parts.append(wire(f"fork {k}", line, 0.0062, (sunk("stem", FIRST),), sides=10, up=(0.0, 1.0, 0.0)))
        parts.append(spun(f"knob {k}", "frame", Way((x * (out - 0.0015), 0.0, at), (x, 0.0, 0.0), (0.0, 1.0, 0.0)), [(0.0, 0.005), (0.004, 0.0085), (0.013, 0.0085), (0.017, 0.004)],
                          (rests("shade", 0.007), rests(f"fork {k}", 0.02)), sides=14))
    start = hub + 0.013
    inner = spun("socket", "frame", UP.on(start), [(0.0, 0.010), (0.006, 0.0135), (SHORT, 0.0135)], (rests("stem", 0.004),), sides=14)
    lamp = bulb_bar("bulb", "mini", UP.on(start + SHORT), "socket")
    return [*parts, inner, lamp], [Light((0.0, 0.0, start + SHORT + 0.03), "down", (0.0, 0.0, -1.0), "mini", 130.0)]


def _radius(line, h: float) -> float:
    for (a, r), (b, q) in zip(line, line[1:]):
        if a <= h <= b:
            return r + (q - r) * (h - a) / (b - a)
    return line[-1][1]


MADE = {"arc": _arc, "pharmacy": _pharmacy, "tree": _tree, "gooseneck": _on_foot(_gooseneck), "jointed": _on_foot(_jointed), "boom": _on_foot(_boom), "banker": _banker}
