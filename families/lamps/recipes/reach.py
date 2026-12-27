"""What reaches out to a side, +X, from a heavy foot on the floor: an arc, a pharmacy lamp's arm, a tree of heads. Pure Python; what stands on a
desk is in desk.py."""
import math

from core.furniture.lines import curved
from core.furniture.parts import FIRST, Bar, Shape, rests, sunk
from core.mesh import Vec3, add
from core.streams import Streams

from ..balance import foot
from ..light import Light, head
from ..structure import Sizes, Variants
from ..way import UP, Way, leaning, spun, wire


def reach(v: Variants, s: Sizes, seeded: Streams, far: bool = False) -> tuple[list[Shape], list[Light]]:
    return MADE[v.base](v, s, seeded, far)


def surfaces(v: Variants) -> dict[str, str]:
    return {"frame": v.metal, "shade": v.cover if v.cover != "none" else "metal", "bulb": "bulb", "body": v.body, "sleeve": "sleeve", "cord": "rubber"}


def tip(name: str, at: Vec3, along: Vec3, r: float, on: tuple[str, ...], long: float = 0.030) -> tuple[Shape, Way]:
    """A short stub at the end of an arm that turns to where the head points, and the way of the head."""
    way = leaning(at, along)
    return spun(name, "frame", way, [(0.0, r), (0.004, r + 0.001), (long, r + 0.001)], tuple(rests(o, 0.03) for o in on), sides=14), way.on(long)


def _arc(v: Variants, s: Sizes, seeded: Streams, far: bool) -> tuple[list[Shape], list[Light]]:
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
    stub, way = tip("stub", path[-1], (0.0, 0.0, -1.0), r + 0.001, ("pole",), 0.035)
    more, lit = head("", s.shade, v.bulb, way, "stub", v.holder)
    others = [pole, stub, *more]
    surface = v.body if v.body != "none" else v.metal
    heavy = v.body != "none"
    base = foot("body" if heavy else "frame", surface, base_r, (0.045, 0.24) if heavy else (0.020, 0.09), others, surfaces(v), square)
    return [base, *others], lit


def _pharmacy(v: Variants, s: Sizes, seeded: Streams, far: bool) -> tuple[list[Shape], list[Light]]:
    size, r = seeded("pharmacy"), 0.85 * s.stem
    z, out, tilt = s.height - 0.045, 0.22 + 0.12 * s.reach, math.radians(size.draw((8.0, 26.0)))
    slide = spun("slide", "frame", UP.on(z - 0.028), [(0.0, r + 0.004), (0.004, r + 0.0075), (0.052, r + 0.0075), (0.056, r + 0.004)], (rests("pole", 0.04),), sides=20)
    pole = spun("pole", "frame", UP, [(0.006, 2.0 * r), (0.034, 2.0 * r), (0.040, r), (0.52 * z, r), (0.52 * z + 0.004, r + 0.004), (0.52 * z + 0.026, r + 0.004), (0.52 * z + 0.03, 0.86 * r),
                                      (s.height - 0.012, 0.86 * r), (s.height - 0.010, 1.5 * r), (s.height - 0.003, 1.4 * r), (s.height, 0.4 * r)], (sunk("foot", FIRST),), sides=18)
    arm = wire("arm", ((r + 0.002, 0.0, z), (out, 0.0, z)), 1.35 * r, (sunk("slide", FIRST),), sides=12, up=(0.0, 0.0, 1.0))
    knob = spun("knob", "frame", Way((out - 0.012, 0.0, z), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)), [(0.0, 0.007), (0.004, 0.012), (0.020, 0.012), (0.024, 0.006)], (rests("arm", 0.03),), sides=16)
    stub, way = tip("stub", (out, 0.0, z), (math.sin(tilt), 0.0, -math.cos(tilt)), 0.0075, ("knob", "arm"), 0.034)
    more, lit = head("", s.shade, v.bulb, way, "stub", v.holder)
    others = [pole, slide, arm, knob, stub, *more]
    return [foot("frame", v.metal, 0.90 * s.foot, (0.010, 0.040), others, surfaces(v)), *others], lit


def _tree(v: Variants, s: Sizes, seeded: Streams, far: bool) -> tuple[list[Shape], list[Light]]:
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
        end = (out * dx, out * dy, z + lift)
        arm = wire(f"arm {k}", curved(((0.6 * r * dx, 0.6 * r * dy, z), (0.5 * out * dx, 0.5 * out * dy, z + 0.25 * lift), end), 4), 0.0105, (rests(band.name, 0.02), rests("pole", 0.02)),
                   sides=10, up=(0.0, 0.0, 1.0))
        joint = ball(f"joint {k}", end, 0.0125, arm.name)
        slope = math.radians(seeded("tree head", k).draw((15.0, 52.0)))
        down = (math.sin(slope) * dx, math.sin(slope) * dy, -math.cos(slope)) if v.holder == "cap" else (0.0, 0.0, 1.0)
        stub, way = tip(f"stub {k}", end, down, 0.0075, (joint.name, arm.name), 0.030)
        more, lit = head(f" {k}", s.shade, v.bulb, way, stub.name, v.holder)
        parts += [band, arm, joint, stub, *more]
        lights += lit
    return [foot("frame", v.metal, s.foot, (0.012, 0.030), parts, surfaces(v)), *parts], lights


def ball(name: str, at: Vec3, r: float, on: str, role: str = "frame", limit: float = 0.03) -> Bar:
    turns = [math.pi * k / 8 for k in range(9)]
    return spun(name, role, Way(add(at, (0.0, 0.0, -r)), (0.0, 0.0, 1.0)), [(r - r * math.cos(a), max(0.12 * r, r * math.sin(a))) for a in turns], (rests(on, limit),), sides=14)


MADE = {"arc": _arc, "pharmacy": _pharmacy, "tree": _tree}
