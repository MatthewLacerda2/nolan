"""A desk that goes up and down: a telescopic column on a long foot at each side, and the frame between their heads."""
from core.furniture.boards import Assembly, board
from core.furniture.parts import FIRST, LAST, Bar, rests, sunk
from core.streams import Streams

from ..bases import Sitter
from ..made import Made
from ..places import GAP
from ..structure import SPARE, Sizes, Variants
from ..tops import under

UP = (0.0, 0.0, 1.0)
KNEES = 0.47            # how far in from the front edge a panel is, m
SIDES = ((-1, "left"), (1, "right"))


def lift(v: Variants, s: Sizes, seeded: Streams, sitter: Sitter) -> Made:
    size, z, asm = seeded("lift"), under(v, s), Assembly()
    broad, deep, cut = size.draw((0.066, 0.084)), size.draw((0.044, 0.056)), size.draw((0.42, 0.62)) * z       # of the outer tube; where it ends
    foot, tall, head = min(size.draw((0.84, 0.93)) * s.depth, 0.74), size.draw((0.026, 0.040)), 0.032
    wide = broad + 0.012
    x = max(s.width / 2 - size.draw((0.15, 0.27)), sitter.half + GAP + SPARE + wide / 2)
    x = min(x, s.width / 2 - wide / 2 - 0.02)
    arched, reach = v.form == "arched", 0.40 * s.depth
    for k, side in SIDES:
        at, lift_ = k * x, 0.014 if arched else 0.0
        low = lift_ + tall / 2
        line = ((at, -foot / 2, low), (at, -0.3 * foot, low), (at, 0.0, low), (at, 0.3 * foot, low), (at, foot / 2, low))
        ends = {"sizes": (0.72, 0.86, 1.0, 0.86, 0.72)} if arched else {}
        asm.add(Bar(f"foot {side}", "frame", line if arched else (line[0], line[-1]), wide, tall, UP, (), False, eased=(FIRST, LAST), edge=0.005, **ends),
                Bar(f"column {side}", "frame", ((at, 0.0, low), (at, 0.0, cut)), broad, deep, (0.0, 1.0, 0.0), (sunk(f"foot {side}", FIRST),), False,
                    eased=(LAST,), edge=0.006),
                Bar(f"tube {side}", "frame", ((at, 0.0, cut - 0.03), (at, 0.0, z - head / 2)), broad - 0.012, deep - 0.012, (0.0, 1.0, 0.0),
                    (sunk(f"column {side}", FIRST), sunk(f"head {side}", LAST)), False, edge=0.005),
                Bar(f"head {side}", "frame", ((at, -reach, z - head / 2), (at, reach, z - head / 2)), wide, head, UP, (), False, eased=(FIRST, LAST), edge=0.003))
        if arched:
            for n, y in enumerate((-0.42 * foot, 0.42 * foot)):
                asm.add(Bar(f"glide {side} {n}", "feet", ((at, y, 0.0), (at, y, low)), 0.040, 0.040, (0.0, 1.0, 0.0), (sunk(f"foot {side}", LAST),),
                            level=(FIRST,)))
    rear = 0.10 if v.panel == "none" else min(max(0.10, KNEES - s.depth / 2), reach - 0.03)       # what a panel hangs from is behind the knees
    for name, y in (("front", -0.10), ("rear", rear)):
        asm.add(Bar(f"beam {name}", "frame", ((-x, y, z - 0.015), (x, y, z - 0.015)), 0.034, 0.026, UP, (sunk("head left", FIRST), sunk("head right", LAST)), False))
    if v.panel != "none":
        half, drop = x - wide / 2 - 0.02, size.draw((0.26, 0.36))
        asm.add(board("panel rear", "body", (-half, rear - 0.008, z - 0.028 - drop), (half, rear + 0.008, z - 0.028), "y", joins=(rests("beam rear"),)))
    return Made(asm.parts, [p for p in asm.parts if p.name.startswith(("head", "beam"))])
