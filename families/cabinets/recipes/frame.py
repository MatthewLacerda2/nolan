"""An open frame: posts at the ends, rungs between them and shelves on the rungs, upright or leaning like a ladder; some with a
small case of drawers low between the posts. Pure Python."""
from dataclasses import replace

from core.furniture.parts import FIRST, LAST, REST, Bar, rests, sunk
from core.mesh import Vec3
from core.streams import Streams

from ..boards import Assembly, board
from ..kinds import Form
from ..structure import SAG, Sizes, Variants
from .case import Made, Shelf, _one

UP = (0.0, 0.0, 1.0)
CLEAR = 0.002           # between a shelf or a case and the posts beside it, m


def frame(asm: Assembly, v: Variants, s: Sizes, seeded: Streams, form: Form) -> Made:
    size, metal = seeded("frame"), v.base_of == "metal"
    lean, thick, low, tall = size.draw(form.lean), size.draw((0.020, 0.030)), size.draw((0.06, 0.16)), size.draw((0.24, 0.32))
    shelves_text, _, inside = (t.strip() for t in v.layout.partition("//"))
    bays = shelves_text.split("|")
    count, columns = int(bays[0]), len(bays)
    t = s.leg
    half, deep, top = s.width / 2, s.depth / 2, s.height
    thick = max(thick, (s.width / columns) / SAG)
    head = top - thick                          # the highest shelf lies on the posts
    foot_y = -deep + t / 2

    def front_y(z: float) -> float:
        """Where the middle of the front posts is at a height: a ladder's come back as they rise."""
        return foot_y + lean * s.depth * z / head
    ends = [-half + t / 2 + k * (s.width - t) / columns for k in range(columns + 1)]
    for k, x in enumerate(ends):
        for name, a, b in (("front", (x, foot_y, 0.0), (x, front_y(head), head)), ("rear", (x, deep - t / 2, 0.0), (x, deep - t / 2, head))):
            asm.add(Bar(f"post {name} {k}", "frame", (a, b), t, t, (0.0, 1.0, 0.0), (), False, level=(FIRST, LAST), edge=0.002 if metal else 0.003))
    levels = _levels(low, head, count, thick, tall if inside else 0.0)
    rung = 0.8 * t if metal else 0.6 * t
    shelves, spans = [], []
    for n, z in enumerate(levels[:-1]):         # z: the underside of a shelf
        for k, x in enumerate(ends):
            a: Vec3 = (x, front_y(z - rung / 2), z - rung / 2)
            asm.add(Bar(f"rung {n}.{k}", "frame", (a, (x, deep - t / 2, z - rung / 2)), 0.7 * t, rung, UP,
                        (sunk(f"post front {k}", FIRST), sunk(f"post rear {k}", LAST)), False, edge=0.002))
        y0, y1 = front_y(z + thick) + t / 2 + CLEAR, deep - t - CLEAR
        shelf = board(f"shelf {n}", "body", (-half, y0, z), (half, y1, z + thick), "z", 0.0025, rim=2, joins=tuple(rests(f"rung {n}.{k}") for k in range(len(ends))))
        asm.house(shelf, ())
        for k, (a_, b_) in enumerate(zip(ends, ends[1:])):
            shelves.append(Shelf(f"{n + 1}.{k + 1}", a_ + t / 2, b_ - t / 2, y0, y1, z + thick, levels[n + 1] - z - thick))
        spans.append((f"shelf {n}", (s.width - t) / columns, thick))
    y0 = front_y(head) - t / 2
    lid = board("top", "top", (-half, y0, head), (half, deep, top), "z", 0.0025, rim=2,
                joins=tuple(rests(f"post {name} {k}") for name in ("front", "rear") for k in range(len(ends))))
    asm.house(lid, ())
    _brace(asm, v, t, ends, deep - t / 2, levels, thick)
    made = Made((), tuple(shelves), (), (-half, half, y0, deep), top, tuple(spans), 0.0)
    if not inside:
        return made
    # the case, on the lowest shelf and up to the rungs of the next
    z0, z1 = levels[0] + thick, levels[1] - rung - 0.004
    y0, y1 = front_y(z1) + t / 2 + 0.004, deep - t - 0.004
    box = replace(v, top="flush", base="plinth", edge="square")
    inner = _one(asm, box, s, seeded, form, (-half + t + 0.004, half - t - 0.004, y0, y1), z0, z1, s.board, inside, "lower ", False)
    on = next(k for k, p in enumerate(asm.parts) if p.name == "lower bottom")
    if not any(j.how == REST and j.to == "shelf 0" for j in asm.parts[on].joins):
        raise ValueError("the case of a frame is not on its shelf")
    lowest = replace(shelves[0], z=z1, clear=levels[1] - z1, x0=-half + t, x1=half - t, y0=y0, y1=y1, cell="on the case")
    return replace(made, fronts=inner.fronts, cells=inner.cells, shelves=(*([lowest] if lowest.clear > 0.12 else []), *inner.shelves, *made.shelves[columns:]),
                   inner=inner.inner)


def _levels(low: float, head: float, count: int, thick: float, tall: float) -> list[float]:
    """The underside of each of `count` shelves and of the top; the first gap is `tall` where a case goes in it."""
    if not tall:
        return [low + (head - low) * k / count for k in range(count + 1)]
    second = low + thick + tall
    return [low, *(second + (head - second) * k / (count - 1) for k in range(count))]


def _brace(asm: Assembly, v: Variants, t: float, ends: list[float], y: float, levels: list[float], thick: float) -> None:
    """What ties the ends to each other behind the shelves: two flat bars crossed, or a rail behind every shelf but the top."""
    if v.brace == "cross":
        low, high = levels[0] + thick + 0.035, levels[-1] - 0.06
        flat, wide = 0.004, 0.018
        for k, (a, b) in enumerate(zip(ends, ends[1:])):
            for n, (one, two) in enumerate(((a, b), (b, a))):
                at = y + (n - 0.5) * (flat + 0.002)
                to = (k, k + 1) if n == 0 else (k + 1, k)
                asm.add(Bar(f"brace {k}.{n}", "frame", ((one, at, low), (two, at, high)), flat, wide, None, (sunk(f"post rear {to[0]}", FIRST, 0.16), sunk(f"post rear {to[1]}", LAST, 0.16)),
                            False, ups=((0.0, 0.0, 1.0),) * 2, edge=0.0008))
        return
    for n, z in enumerate(levels[:-1]):
        for k, (a, b) in enumerate(zip(ends, ends[1:])):
            sign = 0.5 * t if v.base_of == "metal" else 0.8 * t
            asm.add(Bar(f"back rail {n}.{k}", "frame", ((a + 0.36 * t, y, z + thick + 0.5 * sign), (b - 0.36 * t, y, z + thick + 0.5 * sign)), 0.4 * t, sign, UP,
                        (sunk(f"post rear {k}", FIRST), sunk(f"post rear {k + 1}", LAST)), False, edge=0.002))
