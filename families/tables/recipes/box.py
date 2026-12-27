"""Low tables that are a box: bays and drawers side by side on a foot in the shade, or a top that runs down to the floor at both ends."""
from core.furniture.boards import HOUSED, Assembly, Shelf, board
from core.furniture.parts import rests
from core.streams import Streams

from ..bases import Sitter
from ..cases import Box, Columns, in_row, make_case
from ..made import Made, block
from ..structure import Sizes, Variants
from ..tops import under

BAYS: dict[str, Columns] = {
    "one": ((1.0, ((1.5, "open"), (1.0, "drawer"))),),
    "two": ((1.0, ((1.4, "open"), (1.0, "drawer"))),) * 2,
    "four": ((1.0, ((1.0, "drawer"), (1.0, "drawer"))), (1.3, ((1.0, "open"),)), (1.0, ((1.0, "drawer"), (1.0, "drawer")))),
}


def box(v: Variants, s: Sizes, seeded: Streams, sitter: Sitter) -> Made:
    """Bays side by side between boards, on a foot that stands back."""
    size, z, asm = seeded("box"), under(v, s), Assembly()
    t, low, over = size.draw((0.020, 0.030)), size.draw((0.03, 0.07)), size.draw((0.0, 0.020))
    x, y = s.width / 2 - over, s.depth / 2 - over
    asm.add(block("foot", "body", ((-x + 0.04, -y + 0.04), (x - 0.04, -y + 0.04), (x - 0.04, y - 0.04), (-x + 0.04, y - 0.04)), 0.0, low, v.body))
    open_ = v.drawers == "niche"
    columns = in_row(seeded("bays").pick((1, 2, 3) if s.width > 0.95 else (1, 2)), "open") if open_ else BAYS[v.drawers]
    case = make_case(asm, v, s.grip, "box", Box(-x, x, -y, y, low, z), columns, t, back=not open_, joins=(rests("foot"),))
    return Made(asm.parts, case.on, case.fronts, case.shelves)


def waterfall(v: Variants, s: Sizes, seeded: Streams, sitter: Sitter) -> Made:
    """The top's own material, as thick as it, down to the floor at both ends; a shelf between them, or none."""
    size, z, asm = seeded("waterfall"), under(v, s), Assembly()
    x, y, t = s.width / 2, s.depth / 2, s.thick
    on = [asm.house(board(f"side {name}", "body", (min(k * x, k * (x - t)), -y, 0.0), (max(k * x, k * (x - t)), y, z), "x", 0.0015, "z"))
          for k, name in ((-1, "left"), (1, "right"))]
    if v.shelf == "none":
        return Made(asm.parts, on)
    low, deep = size.draw((0.16, 0.42)) * z, size.draw((0.80, 0.96)) * y
    high = low + t
    asm.house(board("shelf", "body", (t - x - HOUSED, -deep, low), (x - t + HOUSED, deep, high), "z", 0.0015))
    return Made(asm.parts, on, (), (Shelf("shelf", t - x, x - t, -deep, deep, high, z - high),))
