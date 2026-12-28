"""What opens in a flat roof: skylights and hatches. No bpy. Skylight sizes are judged by eye.
Coarser, a skylight's bars are strips along its glass and its ends are faces of frame, and a hatch has no handle."""
import math

from core.mesh import Mesh, extrude
from core.streams import Streams

from ..detail import WHOLE, Fine
from .shape import Meshes, block, quarter, strip

SKYLIGHTS: tuple[str, ...] = ("ridge", "ridge", "lean", "flat")
KERB: float = 0.32
EDGE: float = 0.15              # the glass over the kerb is no higher than this where it is only an edge


def skylight(seeded: Streams, k: int, fine: Fine = WHOLE) -> Meshes:
    """The `k`th skylight: glass on a kerb, a `ridge` roof, a `lean`-to or nearly `flat`, its bars over it."""
    kind, size = seeded("skylight form", k).pick(SKYLIGHTS), seeded("skylight size", k)
    turn = seeded("skylight side", k).pick((0, 1, 2, 3))
    w, d, slope = size.draw((1.0, 1.7)), size.draw((1.3, 3.2)), size.draw((0.45, 0.7))
    half = w / 2 - 0.02

    def line(up: float, out: float) -> tuple[tuple[float, float], ...]:
        """Across the glass, `up` higher and `out` wider."""
        x, foot = half + out, KERB - 0.03 - out
        if kind == "ridge":
            return (-x, foot), (x, foot), (x, KERB + 0.05 + up), (0.0, KERB + 0.05 + slope * half + up), (
                -x, KERB + 0.05 + up)
        high = KERB + 0.05 + (0.12 if kind == "flat" else 0.7 * slope * w)
        return (-x, foot), (x, foot), (x, KERB + 0.05 + up), (-x, high + up)

    def slab(y: float, thick: float, role: str, up: float = 0.0, out: float = 0.0) -> Mesh:
        return extrude([(x, y - thick / 2, z) for x, z in line(up, out)], (0.0, thick, 0.0), role)
    count = max(2, round(d / 0.55))
    out = [block(w + 0.14, d + 0.14, 0.0, KERB, "trim"), slab(0.0, d - 0.08, "glass")]
    if fine.slack("frame"):
        for i in range(count + 1):
            y, round_it = (i / count - 0.5) * (d - 0.06), line(0.03, 0.012)
            out += [strip("frame", *((x, y + s * 0.03, z) for (x, z), s in ((a, 1), (b, 1), (b, -1), (a, -1))))
                    for a, b in zip(round_it[1:], (*round_it[2:], round_it[0])) if math.dist(a, b) > EDGE]       # over it, and down its high side
            if i in (0, count):         # which closes the end
                end = [(x, y + math.copysign(0.03, y), z) for x, z in round_it]
                out.append(strip("frame", *(end if y < 0 else reversed(end))))
    else:
        out += [slab((i / count - 0.5) * (d - 0.06), 0.06, "frame", 0.03, 0.012) for i in range(count + 1)]
    return quarter(out, turn)


def hatch(seeded: Streams, k: int, fine: Fine = WHOLE) -> Meshes:
    """A scuttle: a kerb under a sheet-metal lid."""
    size, turn = seeded("hatch size", k), seeded("hatch side", k).pick((0, 1))
    w, d, h = size.draw((0.62, 0.95)), size.draw((0.92, 1.4)), size.draw((0.35, 0.6))
    out = [block(w, d, 0.0, h, "trim"), block(w + 0.12, d + 0.12, h - 0.06, h + 0.06, "metal")]
    if not fine.under("metal", 0.04, 3.0):
        out.append(block(0.2, 0.04, h + 0.05, h + 0.12, "metal", 0.0, -0.3 * d))
    return quarter(out, turn)
