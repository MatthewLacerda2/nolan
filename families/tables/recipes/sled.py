"""Two closed frames of metal, one at each end, that lie on the floor and carry the top, and rails between them. Upright or
leaning, with a rail along the front and the rear, or a bar up the middle of each; some with a bar between the two."""
import math

from core.furniture.boards import Shelf, board
from core.furniture.lines import bent
from core.furniture.parts import FIRST, LAST, Bar, Shape, rests, sunk
from core.mesh import Vec3
from core.streams import Streams

from ..bases import LEANING, Sitter
from ..made import Made
from ..structure import SPARE, Sizes, Variants
from ..tops import under

UP = (0.0, 0.0, 1.0)
FURTHEST = 0.30         # how far in from the end the frames stand at most, m


def sled(v: Variants, s: Sizes, seeded: Streams, sitter: Sitter) -> Made:
    size, top, tube = seeded("sled"), under(v, s), v.form == "tube"
    wide = size.draw((0.028, 0.036) if tube else (0.050, 0.080))       # along the table
    flat, loose = size.draw((0.020, 0.028) if v.top == "slab" else (0.019, 0.023)), size.draw((0.045, 0.080))
    inset, over = size.draw((0.010, 0.05)), size.draw((0.02, FURTHEST))
    lean = math.tan(math.radians(size.draw((5.0, 8.0)))) * top if v.form in LEANING else 0.0
    thick = wide if tube else flat
    if s.width < 1.0:
        wide = min(wide, 0.045)
    sharp = v.top != "slab" or v.form == "railed"           # as the outermost board, and a rail in the corner, need
    bend = loose if tube else (0.75 if sharp else 1.2) * thick
    y = s.depth / 2 - (0.002 if v.top != "slab" else inset) - thick / 2
    # as far in as leaves a seat its room between them, and one at the end, if it can, its feet before the frame
    most = s.width / 2 - wide - (sitter.half + SPARE) * (1 if s.width < 1.40 else 2)
    over = max(0.006, min(over * (s.width > 1.0), most - lean, FURTHEST - lean))
    if not sitter.half:                 # a light one would tip over frames that stand far in
        over *= 0.4
    outer = s.width / 2 - wide / 2 - over
    foot, head = (outer - lean, outer) if v.form == "tucked" else (outer, outer - lean)
    low, high = thick / 2, top - thick / 2
    parts: list[Shape] = []
    for k, side in ((-1, "left"), (1, "right")):
        start = (k * foot, 0.0, low)
        corners = [(k * foot, -y, low), (k * head, -y, high), (k * head, y, high), (k * foot, y, low)]
        line = bent((start, *corners, start), bend, 6)[:-1]
        parts.append(Bar(f"frame {side}", "frame", line, wide, thick, joins=(), round=tube, closed=True, ups=_square_to(line), edge=0.003))
    on = list(parts)
    if v.form == "railed":              # as tall as the knees under it allow, its ends in the corners of the frames
        up = top - 0.6 * thick
        tall = min(size.draw((0.034, 0.055)), up - (sitter.seat_height[1] + sitter.thigh + SPARE))
        rails, section = (("front", -y + 0.1 * thick), ("rear", y - 0.1 * thick)), (0.5 * thick, tall)
        z = up - tall / 2
    else:
        rails, section, z = (("front", -0.55 * y), ("rear", 0.55 * y)), (0.7 * thick, 0.7 * thick), high
    parts += [_between(f"rail {name}", (head, at, z), "frame", section, tube) for name, at in rails]
    if v.form == "barred":
        broad = size.draw((0.8, 1.3)) * wide
        parts += [Bar(f"post {side}", "frame", ((k * foot, 0.0, low), (k * foot, 0.0, high)), 0.8 * wide, broad, (0.0, 1.0, 0.0),
                      (sunk(f"frame {side}", FIRST), sunk(f"frame {side}", LAST)), False) for k, side in ((-1, "left"), (1, "right"))]
    if v.stretchers == "beam":          # on the floor, or between the two bars
        if v.form == "barred":
            parts.append(_between("beam", (foot, 0.0, seeded("beam height").draw((0.25, 0.45)) * s.height), "post", (0.020, 0.035), False))
        else:
            parts.append(_between("beam", (foot, 0.0, low), "frame", (0.8 * wide, 0.9 * thick), tube))
    if v.shelf == "none":
        return Made(parts, on)
    h = seeded("shelf").draw((0.22, 0.42)) * top
    x, d, t = foot + (head - foot) * (h - low) / (high - low), 0.6 * thick, 0.018
    for k, side in ((-1, "left"), (1, "right")):       # a bar across each frame, and a board on the two
        parts.append(Bar(f"shelf bar {side}", "frame", ((k * x, -y, h), (k * x, y, h)), d, d, UP, (sunk(f"frame {side}", FIRST), sunk(f"frame {side}", LAST)), tube))
    x, y, z = x + 0.4 * d, y - thick, h + d / 2
    parts.append(board("shelf", "body", (-x, -y, z), (x, y, z + t), "z", 0.002, joins=(rests("shelf bar left"), rests("shelf bar right"))))
    free = min(foot, head) - wide / 2 - 0.002           # clear of the frames that lean over it
    below = min(p.box[0][2] for p in on + parts if p.name.startswith("rail"))
    return Made(parts, on, (), (Shelf("shelf", -free, free, -y, y, z + t, below - z - t),))


def _between(name: str, at: Vec3, to: str, section: tuple[float, float], round_: bool) -> Bar:
    """A bar along the table from the left one of a pair to the right one."""
    x, y, z = at
    return Bar(name, "frame", ((-x, y, z), (x, y, z)), *section, UP, (sunk(f"{to} left", FIRST), sunk(f"{to} right", LAST)), round_)


def _square_to(line: tuple[Vec3, ...]) -> tuple[Vec3, ...]:
    """An up for each point of a closed frame, square to it as seen from the end, so that its flat side is across the
    table and it lies flat on the floor however it leans."""
    return tuple((0.0, a[2] - b[2], b[1] - a[1]) for a, b in zip((line[-1], *line), (*line[1:], line[0])))
