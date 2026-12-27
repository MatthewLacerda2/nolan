"""Two closed frames of metal, one at each end, that lie on the floor and carry the top, and two rails between them."""
from core.furniture.lines import bent
from core.furniture.parts import FIRST, LAST, Bar, Shape, sunk
from core.streams import Streams

from ..kinds import Sitter
from ..structure import SPARE, Sizes, Variants
from ..tops import under


def sled(v: Variants, s: Sizes, seeded: Streams, sitter: Sitter) -> tuple[list[Shape], list[Shape]]:
    size, top, tube = seeded("sled"), under(v, s), v.form == "tube"
    wide = size.draw((0.028, 0.036) if tube else (0.050, 0.080))       # along the table
    flat, loose = size.draw((0.020, 0.028) if v.top == "slab" else (0.019, 0.023)), size.draw((0.045, 0.080))
    inset, over = size.draw((0.010, 0.05)), size.draw((0.02, 0.30))
    thick = wide if tube else flat
    if s.width < 1.0:
        wide = min(wide, 0.045)
    bend = loose if tube else (0.75 if v.top != "slab" else 1.2) * thick
    y = s.depth / 2 - (0.002 if v.top != "slab" else inset) - thick / 2
    # as far in as leaves a seat its room between them, and one at the end, if it can, its feet before the frame
    most = s.width / 2 - wide - (sitter.half + SPARE) * (1 if s.width < 1.40 else 2)
    x = s.width / 2 - wide / 2 - max(0.004, min(over * (s.width > 1.0), most))
    parts: list[Shape] = []
    for k, side in ((-1, "left"), (1, "right")):
        low, high = thick / 2, top - thick / 2
        corners = [(k * x, -y, low), (k * x, -y, high), (k * x, y, high), (k * x, y, low)]
        start = (k * x, 0.0, low)
        line = bent((start, *corners, start), bend, 6)[:-1]
        parts.append(Bar(f"frame {side}", "frame", line, wide, thick, joins=(), round=tube, closed=True, ups=_square_to(line, k * x), edge=0.003))
    on = list(parts)
    for name, at in (("front", -0.55), ("rear", 0.55)):
        parts.append(Bar(f"rail {name}", "frame", ((-x, at * y, top - thick / 2), (x, at * y, top - thick / 2)), 0.7 * thick, 0.7 * thick,
                         (0.0, 0.0, 1.0), (sunk("frame left", FIRST), sunk("frame right", LAST)), tube))
    return parts, on


def _square_to(line: tuple, x: float) -> tuple:
    """An up for each point of a closed frame, square to it in its own plane, so that its flat side is across the table."""
    out = []
    for a, b in zip((line[-1], *line), (*line[1:], line[0])):
        out.append((0.0, a[2] - b[2], b[1] - a[1]))
    return tuple(out)
