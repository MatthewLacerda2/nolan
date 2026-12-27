"""Four legs and the apron between them, straight, turned or splayed, under a top of any outline."""
import math

from core.furniture.lines import at_height
from core.furniture.members import SHAPES, TURNINGS, leg, rail, stretchers
from core.furniture.parts import FIRST, LAST, Bar, Shape, sunk
from core.streams import Streams

from ..kinds import METALS, Sitter
from ..structure import Sizes, Variants
from ..tops import needs_cleats, under

CORNERS = (("front left", -1, -1), ("front right", 1, -1), ("rear left", -1, 1), ("rear right", 1, 1))
SPARE = 0.012           # over the knees of who sits highest, m


def legs(v: Variants, s: Sizes, seeded: Streams, sitter: Sitter) -> tuple[list[Shape], list[Shape]]:
    size, metal, top, t = seeded("apron"), v.frame in METALS, under(v, s), s.leg
    # an apron as tall as the knees under it allow
    room = top - (sitter.seat_height[1] + sitter.thigh + SPARE)
    tall = min(size.draw((0.036, 0.055) if metal else (0.075, 0.115)), room, 0.080 if v.base == "splayed" else 1.0)
    thin = min(size.draw((0.020, 0.028)), (0.34 if v.base == "splayed" else 0.62) * t)
    out = math.tan(s.splay)
    x, y = s.width / 2 - s.inset, s.depth / 2 - s.inset
    if v.shape in ("round", "oval"):        # the outer corner of each on the diagonal
        x, y = (h * math.sqrt(0.5) for h in (x, y))
    x, y = x - t / 2, y - t / 2             # of the feet's middles
    round_ = v.base in ("turned", "splayed")
    parts: list[Shape] = []
    legs_, holders = [], []
    for name, kx, ky in CORNERS:
        foot, head = (kx * x, ky * y, 0.0), (kx * (x - out * top), ky * (y - out * top), top)
        if v.base == "turned":              # a square block for the apron, over the turned part
            low = top - tall - 0.035
            legs_.append(leg(f"leg {name}", foot, (kx * x, ky * y, low + 0.02), t, TURNINGS[v.form], (sunk(f"block {name}", LAST),), False))
            holders.append(Bar(f"block {name}", "frame", ((kx * x, ky * y, low), head), t, t, (0.0, 1.0, 0.0), (), False,
                               eased=(FIRST,), edge=0.004))
        else:
            shape = SHAPES["round" if v.base == "splayed" else v.base]
            legs_.append(leg(f"leg {name}", foot, head, t, shape, (), not round_))
    holders = holders or legs_
    parts += legs_ + (holders if holders is not legs_ else [])
    names = [p.name for p in holders]

    def across(name: str, a: int, b: int) -> Bar:
        z = top - tall / 2
        return rail(name, at_height(holders[a].path, z), at_height(holders[b].path, z), (names[a], names[b]), 0.0 if v.base == "splayed" else t, thin, tall)
    sides = [across("apron front", 0, 1), across("apron rear", 2, 3)]
    ends = [across("apron left", 0, 2), across("apron right", 1, 3)]
    parts += sides + ends
    on = [*sides, *ends, *holders]
    if v.run == "along" and not needs_cleats(v) and s.width > 0.95:     # the boards lie on rails between front and rear
        count = 1 if s.width < 1.7 else 2 if s.width < 2.3 else 3
        for k in range(count):
            at = (2 * (k + 1) / (count + 1) - 1) * x
            z, reach = top - 0.018, abs(sides[0].path[0][1])
            bar = Bar(f"cross rail {k}", "frame", ((at, -reach, z), (at, reach, z)), 0.03, 0.036, (0.0, 0.0, 1.0),
                      (sunk("apron front", FIRST), sunk("apron rear", LAST)), False)
            parts.append(bar)
            on.append(bar)
    low = seeded("stretcher height").draw((0.16, 0.26)) * s.height
    tied = stretchers("none" if v.stretchers == "none" else "h", legs_, low, 0.45 * t, (0.45 if round_ else 0.7) * t, round_)
    parts += tied if v.stretchers == "h" else [p for p in tied if p.name != "stretcher middle"]
    return parts, on
