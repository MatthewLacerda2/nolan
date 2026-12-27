"""Desks that stand on their ends: a stack of drawers, a board or a pair of legs at each, a panel between them at the rear, and drawers
under the top. An L has a third end, at the front of its return, and a panel along the side of that."""
from core.furniture.boards import HOUSED, Assembly, board
from core.furniture.members import SHAPES, leg, rail
from core.furniture.parts import Bar, rests
from core.streams import Streams

from ..bases import METALS, Sitter
from ..cases import Box, make_case, of_drawers, stacked
from ..made import Made, block, grip
from ..places import GAP
from ..structure import SPARE, Sizes, Variants
from ..tops import under

SIDES = {-1: "left", 1: "right"}
PANEL = 0.018           # how thick a panel at the rear is, m
TRAY = 0.44             # how deep the drawers under the top are


def ends(v: Variants, s: Sizes, seeded: Streams, sitter: Sitter) -> Made:
    size, z, asm, held = seeded("ends"), under(v, s), Assembly(), grip(seeded, v.handle_of)
    t, over, front, behind = size.draw((0.022, 0.030)), size.draw((0.0, 0.025)), size.draw((0.008, 0.030)), size.draw((0.0, 0.020))
    wide, kick, post, back = size.draw((0.36, 0.45)), size.draw((0.03, 0.08)), size.draw((0.036, 0.050)), size.draw((0.02, 0.09))
    turned, drop, foot = seeded("stack side").pick((-1, 1)), size.draw((0.28, 0.40)), size.draw((0.07, 0.13))
    k, main, run = s.turn or (0.0, s.depth, 0.0)
    y1 = s.depth / 2 - behind
    y0 = s.depth / 2 - main + front
    if v.frame not in METALS:
        post *= 1.25
    # what stands at each end of the long top
    other = {"boards": "board", "plain": "posts", "pair": "case"}.get(v.form, v.form)
    stack = -k if k else turned
    kinds = {x: "case" if v.base == "cases" and x == stack else other for x in (-1, 1)}
    room = 2 * (sitter.half + GAP) + SPARE                  # between them, for who sits there
    most = s.width - 2 * over - room - (run if k else 0.0 if v.form == "pair" else max(t, post))
    wide = min(wide, most / 2 if v.form == "pair" else most)
    inner, on, fronts, shelves, legs, tops = {}, [], [], [], {}, []

    def ending(name: str, x: float, a: float, b: float) -> None:
        """A pair of legs along y at x, tied under the top."""
        for tag, y in (("front", a), ("rear", b)):
            legs[f"{name} {tag}"] = leg(f"leg {name} {tag}", (x, y, 0.0), (x, y, z), post, SHAPES["square"], (), True)
        bar(f"bar {name}", f"{name} front", f"{name} rear")

    def bar(name: str, a: str, b: str) -> None:
        tall = 0.030 if v.frame in METALS else 0.055
        one, two = legs[a], legs[b]
        tops.append(rail(name, (*one.path[0][:2], z - tall / 2), (*two.path[0][:2], z - tall / 2), (one.name, two.name), post, 0.55 * post, tall))
    for x, what in kinds.items():
        name, edge = SIDES[x], x * (s.width / 2 - over)
        if what == "case":
            a, b = sorted((edge, edge - x * wide))
            asm.add(block(f"kick {name}", "body", _rect(b - a - 0.03, y1 - y0 - 0.055), 0.0, kick, v.body, at=((a + b) / 2, (y0 + y1) / 2 + 0.0225)))
            case = make_case(asm, v, held, f"stack {name}", Box(a, b, y0, y1, kick, z), stacked(v.stack), 0.016 if v.body in METALS else 0.018,
                             joins=(rests(f"kick {name}"),))
            fronts += case.fronts
            on += case.on
            inner[x] = edge - x * wide
        elif what == "board":
            on.append(asm.house(board(f"end {name}", "body", (min(edge, edge - x * t), y0, 0.0), (max(edge, edge - x * t), y1, z), "x", 0.002, "z")))
            inner[x] = edge - x * t
        else:
            ending(name, edge - x * post / 2, y0 + post / 2, y1 - post / 2)
            inner[x] = edge - x * post
    if k:                               # the return: an end across its front, and what ties it to the rear along its side
        name, edge, low = SIDES[int(k)], k * (s.width / 2 - over), -s.depth / 2 + front
        a, b = sorted((edge, edge - k * (run - 2 * over)))
        if other == "board":
            on.append(asm.house(board("end return", "body", (a, low, 0.0), (b, low + t, z), "y", 0.002, "z")))
        else:
            for tag, x in (("outer", edge - k * post / 2), ("inner", edge - k * (run - 2 * over - post / 2))):
                legs[f"return {tag}"] = leg(f"leg return {tag}", (x, low + post / 2, 0.0), (x, low + post / 2, z), post, SHAPES["square"], (), True)
            bar("bar return", "return outer", "return inner")

    bottom = foot if v.panel == "full" else z - drop
    if v.panel != "none":
        y = y1 - back - PANEL
        if "posts" in kinds.values():           # between its two rear legs, or one and the stack
            y = y1 - post / 2 - PANEL / 2
        on.append(_panel(asm, "panel rear", (inner[-1] - HOUSED, y, bottom), (inner[1] + HOUSED, y + PANEL, z), "y", legs, ("left rear", "right rear")))
        if k:
            x = edge - k * (post if other == "posts" else t) / 2       # in the middle of what stands at its two ends
            start = low + (post if other == "posts" else t) - HOUSED
            on.append(_panel(asm, "panel return", (x - PANEL / 2, start, bottom), (x + PANEL / 2, y0 + HOUSED, z), "x", legs, ("return outer", f"{name} front")))
    elif legs:
        bar("bar rear", "left rear", "right rear")
        if k:
            bar("bar side", "return outer", f"{name} front")
    if v.drawers != "none":             # as tall as the knees under them allow, between the ends, or up to the return
        tall = min(seeded("tray").draw((0.085, 0.105)), z - sitter.seat_height[1] - sitter.thigh - SPARE)
        a, b = inner[-1], inner[1]
        if k:
            a, b = (max(a, k * (s.width / 2 - run)), b) if k < 0 else (a, min(b, k * (s.width / 2 - run)))
        if "posts" in kinds.values():
            a, b = a + 0.004, b - 0.004
        columns = of_drawers(v.drawers if b - a > 0.95 or v.drawers in ("one", "niche") else "one" if b - a < 0.75 else "two")
        tray = make_case(asm, v, held, "tray", Box(a, b, y0 + 0.012, min(y0 + 0.012 + TRAY, y1 - back - PANEL - 0.01), z - tall, z), columns, 0.012)
        fronts += tray.fronts
        shelves += tray.shelves
        on += tray.on
    parts = [*legs.values(), *tops, *asm.parts]
    return Made(parts, [*on, *legs.values(), *tops], fronts, shelves)


def _rect(width: float, depth: float):
    x, y = width / 2, depth / 2
    return (-x, -y), (x, -y), (x, y), (-x, y)


def _panel(asm: Assembly, name: str, lo, hi, thin: str, legs: dict[str, Bar], ways: tuple[str, str]):
    """A board between two ends, held by the boards or by the legs there."""
    return asm.house(board(name, "body", lo, hi, thin, joins=tuple(rests(legs[w].name) for w in ways if w in legs)))
