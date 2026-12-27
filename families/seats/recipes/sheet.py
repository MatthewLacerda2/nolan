"""Pressed sheet metal: a square seat with round corners on four legs folded out of sheet, two faces to each that meet
under a corner and spread to the floor, so that one goes over the next in a stack."""
from core.streams import Streams

from ..base import board
from ..lines import at_height, rounded
from ..parts import FIRST, LAST, Bar, Shape, rests, sunk
from ..structure import Sizes, Variants

THICK = 0.006           # of a leg's face, m
INSET = 0.006           # and how far under the seat's edge it is


def sheet(v: Variants, s: Sizes, seeded: Streams) -> list[Shape]:
    size = seeded("sheet")
    r, slant, dish = size.draw((0.015, 0.020)), size.draw((0.078, 0.092)), size.draw((0.003, 0.008))
    x, y = s.width / 2, s.depth / 2
    outline = rounded(((-x, -y), (x, -y), (x, y), (-x, y)), (r,) * 4, 0.04)
    thick = 0.026
    parts: list[Shape] = [board(outline, s.seat, thick, (), 0.007, dish)]
    top, off = s.seat - dish - 0.45 * thick, INSET + THICK / 2
    foot, parts_of = 0.52, {}
    spread = slant * top                # of the feet past the seat, which takes them out to where they have to stand, too
    for ky, end in ((-1, "front"), (1, "rear")):
        for kx, side in ((-1, "left"), (1, "right")):
            for name, along_x in ((f"leg {end} {side}", True), (f"side {end} {side}", False)):
                path = []
                for z, size_ in ((0.0, foot), (top, 1.0)):
                    out = [h + spread * (1.0 - z / top) for h in (x, y)]      # where the corner is
                    # the face in front goes out to the corner, and the one at the side ends against it
                    back = INSET + (0.0 if along_x else (1.0 + size_) / 2 * THICK) + size_ * s.leg / 2
                    a, b = (out[0] - back, out[1] - off) if along_x else (out[0] - off, out[1] - back)
                    path.append((kx * a, ky * b, z))
                up = (0.0, float(ky), 0.0) if along_x else (float(kx), 0.0, 0.0)
                parts_of[name] = Bar(name, "frame", tuple(path), s.leg, THICK, up,
                                     (sunk("seat", LAST), *(() if along_x else (rests(f"leg {end} {side}"),))), False, (foot, 1.0), (FIRST,),
                                     edge=0.002)
    parts += parts_of.values()
    if v.stretchers == "none":
        return parts
    tall, thin, low = 0.020, 0.008, seeded("stretcher height").draw((0.34, 0.44)) * s.seat
    up = s.footrest - tall / 2 if s.footrest else low + 0.03
    down = up - 1.2 * tall
    # each lies against the insides of two faces, a pair across and maybe a pair along, a little lower
    for name, a, b, axis, z in (("front", "leg front left", "leg front right", 1, up), ("rear", "leg rear left", "leg rear right", 1, up),
                                ("left", "side front left", "side rear left", 0, down),
                                ("right", "side front right", "side rear right", 0, down))[:4 if v.stretchers == "box" else 2]:
        ends = []
        for leg in (a, b):
            p = list(at_height(parts_of[leg].path, z))
            p[axis] -= (THICK + thin - 0.003) / 2 * (1 if p[axis] > 0 else -1)
            ends.append(tuple(p))
        parts.append(Bar(f"stretcher {name}", "frame", tuple(ends), thin, tall, (0.0, 0.0, 1.0), (rests(a, 0.006), rests(b, 0.006)),
                         False, edge=0.002))
    return parts
