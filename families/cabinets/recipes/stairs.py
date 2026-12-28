"""Open cubes stacked in columns of different heights, like a stair. Pure Python."""
from itertools import groupby

from core.furniture.boards import HOUSED, Assembly, Shelf, board
from core.streams import Streams

from ..kinds import Form
from ..structure import Sizes, Variants
from .case import BACK, BACK_IN, Made


def stairs(asm: Assembly, v: Variants, s: Sizes, seeded: Streams, form: Form) -> Made:
    heights = [int(n) for n in v.layout.split()]
    if seeded("mirrored").chance(0.5):
        heights = heights[::-1]
    t, columns = s.board, len(heights)
    cube = (s.width - t) / columns - t              # the clear width and height of a cell
    step, half, deep = cube + t, s.width / 2, s.depth / 2
    padded = [0, *heights, 0]
    for k, (a, b) in enumerate(zip(padded, padded[1:])):
        x, tall = -half + k * step, max(a, b)
        asm.house(board(f"upright {k}", "body", (x, -deep, 0.0), (x + t, deep, tall * step), "x", grain="z"))
    shelves, spans = [], []
    for c, tall in enumerate(heights):
        x0, x1 = -half + c * step + t, -half + (c + 1) * step
        left, right = padded[c] > tall, padded[c + 2] > tall
        for n in range(tall + 1):
            z = n * step
            if n < tall:
                asm.house(board(f"shelf {c}.{n}", "body", (x0 - HOUSED, -deep, z), (x1 + HOUSED, deep - BACK_IN + HOUSED, z + t), "z"))
                shelves.append(Shelf(f"{c + 1}.{n + 1}", x0, x1, -deep, deep - BACK_IN, z + t, cube))
                spans.append((f"shelf {c}.{n}", cube, t))
                continue
            # the top goes over the uprights that end here, and against those that rise past it
            a, b = x0 - HOUSED if left else x0 - t, x1 + HOUSED if right else x1 + t
            if not left and c and padded[c] == tall:
                a = x0 - t / 2
            if not right and c < columns - 1 and padded[c + 2] == tall:
                b = x1 + t / 2
            asm.house(board(f"top {c}", "top", (a, -deep, z), (b, deep, z + t), "z"))
        asm.house(board(f"back {c}", "body", (x0 - HOUSED, deep - BACK_IN, t - HOUSED), (x1 + HOUSED, deep - BACK_IN + BACK, tall * step + HOUSED), "y", 0.0008, "z"))
    steps = []
    for tall, run in groupby(range(columns), lambda c: heights[c]):         # neighbours of one height carry one surface
        first, *more = run
        end = first + len(more) + 1
        a = -half + first * step + (t if padded[first] > tall else 0.0)
        b = -half + end * step + (0.0 if padded[end + 1] > tall else t)
        steps.append(Shelf(f"on {first + 1}", a, b, -deep, deep, tall * step + t, None))
    top = max(steps, key=lambda h: h.z)
    return Made((), (*shelves, *(h for h in steps if h is not top)), (), (top.x0, top.x1, top.y0, top.y1), top.z, tuple(spans), {},
                backs=tuple((f"back {c}", deep - BACK_IN) for c in range(columns)))
