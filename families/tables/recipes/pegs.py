"""Legs that are screwed on, each by a plate or a block of its own: turned pegs that lean out, or hairpins of bent rod, under the top or
under a tray with drawers."""
import math

from core.furniture.boards import Assembly
from core.furniture.lines import bent, oval
from core.furniture.members import SHAPES, leg
from core.furniture.parts import Bar, Slab, rests
from core.furniture.supports import ways
from core.furniture.weight import DENSITY
from core.mesh import Vec2
from core.streams import Streams

from ..bases import LEANS, METALS, Sitter
from ..cases import Box, make_case, of_drawers
from ..made import Made
from ..structure import SPARE, Sizes, Variants
from ..tops import drawn_in, outline_of, under

UP = (0.0, 0.0, 1.0)
REAR = math.pi / 2
HALF = 0.048            # how far apart the two halves of a hairpin are at its head, halved, m
PLATE = (0.022, HALF + 0.016)       # half its plate, along the way it leans and across
BLOCK = 0.092           # how wide the block over a peg is
SHEETS = 15.0           # what a top of folded sheet weighs, kg/m2


def pegs(v: Variants, s: Sizes, seeded: Streams, sitter: Sitter) -> Made:
    size, z, asm = seeded("pegs"), under(v, s), Assembly()
    share, lean, thick = size.draw((0.0, 1.0)), math.tan(math.radians(size.draw((6.0, 12.0)))), size.draw((0.036, 0.048))
    rod, three = size.draw((0.010, 0.013)), seeded("three legs").chance(0.6)
    on, fronts, shelves = [], (), ()
    if v.drawers != "none":
        over = seeded("tray over").draw((0.01, 0.05))
        room = z - (sitter.seat_height[1] + sitter.thigh + SPARE if sitter.half else 0.20)
        tall = min(seeded("tray").draw((0.085, 0.120)), room)
        x, y = s.width / 2 - over, s.depth / 2 - over
        tray = make_case(asm, v, s.grip, "tray", Box(-x, x, -y, y, z - tall, z), of_drawers(v.drawers), 0.014)
        on, fronts, shelves, z = list(tray.on), tray.fronts, tray.shelves, z - tall
    hair, tall = v.form == "hairpin", max(0.45, z)
    out = 0.022 if hair else lean * z
    plate = 0.004 if hair else 0.020
    # the corners of a hairpin's plate and its bend, or the block over a peg and its foot
    foot = ((PLATE[0], PLATE[1]), (PLATE[0], -PLATE[1]), (out + rod, 0.03), (out + rod, -0.03)) if hair else (*oval(BLOCK, BLOCK, 2.0, count=8), (out + thick / 2, 0.0))
    for n, (way, (x, y)) in enumerate(_places(v, s, out + 0.012 + 0.03 * share, 0.055 if hair else 0.045, three, foot)):
        if hair:
            _hairpin(asm, n, way, (x, y), z, plate, rod * (1.15 if tall > 0.6 else 1.0), out, on)
        else:
            toe, held = (x + way[0] * out, y + way[1] * out, 0.0), "tray bottom"
            if not on:
                held = f"block {n}"
                asm.add(Slab(held, "frame", (x, y, z - plate), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), oval(BLOCK, BLOCK, 2.0, count=20), plate, (), 0.004, rim=2))
            asm.add(leg(f"leg {n}", toe, (x, y, z - (0.0 if on else plate)), thick, SHAPES["round"], (rests(held),), False))
    return Made(asm.parts, on or [p for p in asm.parts if p.name.startswith(("block", "plate"))], fronts, shelves)


def _places(v: Variants, s: Sizes, inside: float, wide: float, three: bool, foot: tuple[Vec2, ...]) -> list[tuple[Vec2, Vec2]]:
    """(which way it leans, where its head is) of each leg, so far inside the edge that its foot is under the top, and all that `foot` tells of it."""
    if v.shape == "rectangular" or v.shape == "square" and v.nest == "none":
        x, y, d = s.width / 2 - inside - wide, s.depth / 2 - inside - wide, math.sqrt(0.5)
        return [((kx * d, ky * d), (kx * x, ky * y)) for kx, ky in ((-1, -1), (1, -1), (-1, 1), (1, 1))]
    outline = outline_of(v, s)
    kg = 0.7 * s.width * s.depth * (SHEETS if v.surface in METALS else s.thick * DENSITY[v.surface])
    if v.nest != "none":                    # as far out as they go, so that the lower table goes in between them
        inside = -wide
    elif kg < 9.0:
        inside -= 0.028                     # a light one stands on feet as far out as they go
    three = three and v.shape not in ("square", "oval")
    if three:                               # who leans between two of them is held by the weight of the top, or there are four
        far, near = max(math.hypot(*p) for p in outline), min(_reach(outline, w) for w in ways(3, REAR)) - 0.02
        three = LEANS * (far - 0.05) < (LEANS + kg) * (0.5 * near - 0.03)
    # an oval's four stand towards its ends
    out = ways(3, REAR) if three else [_unit((s.width * a, s.depth * b)) for a, b in ways(4, math.pi / 4)]
    return [(w, (w[0] * r, w[1] * r)) for w in out for r in (drawn_in(outline, w, _reach(outline, w) - inside - wide, foot),)]


def _unit(p: Vec2) -> Vec2:
    d = math.hypot(*p)
    return p[0] / d, p[1] / d


def _reach(outline, way: Vec2) -> float:
    """How far an outline goes that way."""
    return max(p[0] * way[0] + p[1] * way[1] for p in outline if abs(p[0] * way[1] - p[1] * way[0]) < 0.06)


def _hairpin(asm: Assembly, n: int, way: Vec2, at: Vec2, z: float, plate: float, rod: float, out: float, on: list) -> None:
    """A rod from its plate down to a tight bend on the floor, and up again: its two halves stand across the way it leans."""
    (wx, wy), (x, y), r, half, top = way, at, rod / 2, HALF, z - plate - 0.0003

    def spot(across: float, ahead: float, h: float):
        return x - wy * across + wx * ahead, y + wx * across + wy * ahead, h
    line = bent((spot(half, 0.0, top), *(spot(0.021 * k, out, r) for k in (1, 0, -1)), spot(-half, 0.0, top)), 0.0145, 6)
    name, c = f"plate {n}", PLATE
    ring = tuple((x + a * wx - b * wy, y + a * wy + b * wx) for a, b in ((-c[0], -c[1]), (c[0], -c[1]), (c[0], c[1]), (-c[0], c[1])))
    asm.add(Slab(name, "frame", (x, y, z - plate), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), tuple((a - x, b - y) for a, b in ring), plate,
                 (rests("tray bottom"),) if on else (), 0.001, rim=1, solid=True),
            Bar(f"leg {n}", "frame", line, rod, rod, (wx, wy, 0.0), (rests(name, 0.006),), True, sides=8, solid=True))
