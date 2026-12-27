"""Four legs and the apron between them, straight, turned or splayed, under a top of any outline."""
import math

from core.furniture.boards import HOUSED, Assembly, Shelf, board, shaped
from core.furniture.fronts import Front
from core.furniture.lines import at_height, oval
from core.furniture.members import SHAPES, TURNINGS, leg, rail, stretchers
from core.furniture.parts import FIRST, LAST, Bar, Shape, Slab, rests, sunk
from core.streams import Streams

from ..bases import METALS, Sitter
from ..cases import FRONT, GAP, front_on
from ..made import Made
from ..structure import Sizes, Variants
from ..tops import needs_cleats, under

CORNERS = (("front left", -1, -1), ("front right", 1, -1), ("rear left", -1, 1), ("rear right", 1, 1))
SPARE = 0.012           # over the knees of who sits highest, m


def legs(v: Variants, s: Sizes, seeded: Streams, sitter: Sitter) -> Made:
    size, metal, top, t = seeded("apron"), v.frame in METALS, under(v, s), s.leg
    # an apron as tall as the knees under it allow
    room = top - (sitter.seat_height[1] + sitter.thigh + SPARE)
    tall = min(size.draw((0.036, 0.055) if metal else (0.075, 0.115)), room, 0.080 if v.base == "splayed" else 1.0 if v.nest == "none" else 0.055)      # a lower table goes under it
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
    asm, fronts, shelves = Assembly(), [], []
    if v.drawers != "none":             # a dark board stands back between the front legs, and the drawers before it
        tall = min(max(tall, 0.080), room, 0.27 * top)
        front, fronts = _drawers(asm, v, s.grip, holders, top - tall, top)
    else:
        front = across("apron front", 0, 1)
    sides = [front, across("apron rear", 2, 3)]
    ends = [across("apron left", 0, 2), across("apron right", 1, 3)]
    parts += sides + ends + [p for p in asm.parts if p is not front]
    on = [*sides, *ends, *holders]
    if v.run == "along" and not needs_cleats(v) and s.width > 0.95:     # the boards lie on rails between front and rear
        count = 1 if s.width < 1.7 else 2 if s.width < 2.3 else 3
        for k in range(count):
            at = (2 * (k + 1) / (count + 1) - 1) * x
            z, reach = top - 0.018, sides[1].path[0][1]
            near = reach if v.drawers == "none" else -front.origin[1] + front.thick / 2
            bar = Bar(f"cross rail {k}", "frame", ((at, -near, z), (at, reach, z)), 0.03, 0.036, (0.0, 0.0, 1.0),
                      (sunk("apron front", FIRST), sunk("apron rear", LAST)), False)
            parts.append(bar)
            on.append(bar)
    low = seeded("stretcher height").draw((0.16, 0.26)) * s.height
    tied = stretchers("none" if v.stretchers == "none" else "h", legs_, low, 0.45 * t, (0.45 if round_ else 0.7) * t, round_)
    parts += tied if v.stretchers == "h" else [p for p in tied if p.name != "stretcher middle"]
    if v.panel != "none":               # under the rear rail
        panel = _panel(seeded, legs_, sides[1], tall)
        parts.append(panel)
    if v.shelf != "none":
        rails, shelf, told = _shelf(v, seeded, legs_, t, top, top - tall)
        parts += [*rails, shelf]
        shelves.append(told)
    return Made(parts, on, fronts, shelves)


def _drawers(asm: Assembly, v: Variants, held: tuple, holders: list[Bar], low: float, high: float) -> tuple[Slab, list[Front]]:
    """(the board behind them, the drawers side by side between the two front legs)."""
    a, b = (p.box for p in holders[:2])
    x0, x1, face = a[1][0], b[0][0], a[0][1] + 0.004
    asm.house(board("apron front", "inside", (x0 - HOUSED, face + FRONT, low), (x1 + HOUSED, face + FRONT + 0.014, high), "y", 0.0006,
                    joins=tuple(rests(p.name) for p in holders[:2])))
    count = {"one": 1, "two": 2, "three": 3}[v.drawers]
    count = min(count, max(1, int((x1 - x0) / 0.26)))
    wide = (x1 - x0 - GAP) / count
    rects = [(x0 + GAP + n * wide, x0 + (n + 1) * wide, low + 0.0008, high - GAP) for n in range(count)]
    return asm.parts[0], [front_on(asm, v, held, f"apron {n}", rect, face, "apron front") for n, rect in enumerate(rects)]


def _panel(seeded: Streams, legs_: list[Bar], rear: Bar, tall: float) -> Slab:
    """A board that closes the rear of a desk between its legs."""
    y, z = rear.path[0][1], rear.path[0][2] - tall / 2
    drop = seeded("panel").draw((0.18, 0.28))
    x = max(p[0] for p in legs_[2].samples if z - drop < p[2] < z)
    return board("panel rear", "body", (x - HOUSED, y - 0.008, z - drop), (-x + HOUSED, y + 0.008, z), "y",
                 joins=(rests(rear.name), rests(legs_[2].name, 0.004), rests(legs_[3].name, 0.004)))


def _shelf(v: Variants, seeded: Streams, legs_: list[Bar], t: float, top: float, over: float) -> tuple[list[Bar], Slab, Shelf]:
    """A board low between the legs, on a rail at either end, and how the sidecar tells it."""
    h, thick = seeded("shelf").draw((0.18, 0.34)) * top, 0.018
    at = [at_height(p.path, h) for p in legs_]
    slim = min(b - a for a, b in ((min(xs), max(xs)) for xs in ([p[0] for p in leg_.samples if abs(p[2] - h) < 0.014] for leg_ in legs_)))
    thin, tall = min(0.42 * t, 0.46 * slim), 0.020
    rails = [rail(f"shelf rail {side}", at[a], at[b], (legs_[a].name, legs_[b].name), 0.40 * slim + 0.016, thin, tall) for side, a, b in (("left", 0, 2), ("right", 1, 3))]
    x, y, z = abs(at[0][0]), abs(at[0][1]), h + tall / 2
    on = tuple(rests(p.name) for p in rails)
    if v.shape == "round":
        r = math.hypot(x, y) - 0.60 * t - 0.004
        shelf = shaped("shelf", "body", "z", z, z + thick, oval(2 * r, 2 * r, 2.0), 0.003, rim=2, joins=on)
        x = y = r * math.sqrt(0.5)
    else:
        x, y = x + 0.5 * thin + 0.004, y - 0.5 * t - 0.004
        shelf = board("shelf", "body", (-x, -y, z), (x, y, z + thick), "z", 0.003, rim=2, joins=on)
    y = min(y, min(abs(p[1]) for leg_ in legs_ for p in leg_.samples if p[2] > z) - 0.002)      # clear of legs that lean over it
    return rails, shelf, Shelf("shelf", -x, x, -y, y, z + thick, over - z - thick)
