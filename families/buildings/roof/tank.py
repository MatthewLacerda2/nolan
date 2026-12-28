"""The wooden water tank: staves under iron hoops and a conical roof, high on a stand. No bpy.

`frame`     four steel legs, girts and crossed braces
`trestle`   the same, each side with one brace, turned from side to side
`walls`     two low walls of brick

Coarser, its staves are one smooth side with fewer hoops round it, and its legs, girts and braces flat strips. It keeps the sides it
has, as the hoops, which are iron, lie on the wood and either may be at another level.
"""
import math

from core.mesh import MeshBuilder, Vec3, loft, revolve, sweep
from core.streams import Streams

from ..detail import WHOLE, Fine
from .shape import Meshes, block, pipe, strip

STANDS: tuple[str, ...] = ("frame", "frame", "trestle", "walls")
ACROSS: tuple[float, float] = (3.0, 3.7)
HEIGHT: tuple[float, float] = (3.0, 3.7)            # of the staves
STAND: tuple[float, float] = (3.0, 7.8)             # its floor over the roof
LOW_STAND: tuple[float, float] = (2.0, 2.8)         # on walls
RISE: tuple[float, float] = (0.5, 0.8)              # of the roof, in radii
STAVES: int = 26
GROOVE: float = 0.03                # between two staves
EAVE: float = 0.12
LEG: float = 0.2
BRACE: float = 0.07
JOIST: float = 0.22
GIRDER: float = 0.26


def tank(seeded: Streams, k: int, fine: Fine = WHOLE) -> Meshes:
    """The `k`th tank of a roof."""
    kind = seeded("tank stand", k).pick(STANDS)
    size, stand = seeded("tank size", k), seeded("tank height", k)
    r, tall, rise = size.draw(ACROSS) / 2, size.draw(HEIGHT), size.draw(RISE)
    foot = stand.draw(LOW_STAND if kind == "walls" else STAND)
    tin = seeded("tank roof", k).chance(0.4)
    r -= EAVE           # what was found across is the eave
    return [*_stand(kind, r, foot, fine), *_vessel(r, foot, tall, rise * r, "metal" if tin else "wood", fine),
            *_ladder(r, foot + tall, fine)]


def _vessel(r: float, z: float, tall: float, rise: float, roof: str, fine: Fine) -> Meshes:
    def ring(at: float, shrink: float) -> list[Vec3]:
        return [((r * shrink - GROOVE * (i % 2)) * math.cos(math.pi * i / STAVES),
                 (r * shrink - GROOVE * (i % 2)) * math.sin(math.pi * i / STAVES), at) for i in range(2 * STAVES)]
    top, taper = z + tall, 0.97
    each = 2 if fine.under("wood", GROOVE, 3.0) else 1      # without the grooves
    out = [loft((ring(z, 1.0)[::each], ring(top, taper)[::each]), "wood")]
    hoops = MeshBuilder()
    count = max(7, round(tall / 0.4)) if not fine.slack("metal") else max(4, round(tall / 0.8))
    for i in range(count):              # closer together near the foot, where the water presses most
        at = 0.12 + (tall - 0.3) * (i / (count - 1)) ** 1.35
        here = r * (1 + (taper - 1) * at / tall) + 0.012
        hoops.spin(((here, z + at), (here, z + at + 0.05)), STAVES, "metal", 0.0)
    out.append(hoops.mesh())
    out.append(revolve(((0.0, top - 0.03), (r + EAVE, top - 0.03), (r + EAVE, top + 0.03), (0.16, top + rise),
                        (0.12, top + rise + 0.16), (0.0, top + rise + 0.16)), STAVES, roof))
    return out


def _bar(a: Vec3, b: Vec3, size: float, fine: Fine) -> Meshes:
    h = size / 2
    if fine.under("metal", size, 6.0):      # upright, as broad
        return [strip("metal", *((*p[:2], p[2] + s * h) for p, s in ((a, -1), (b, -1), (b, 1), (a, 1))))]
    return [sweep((a, b), ((-h, -h), (h, -h), (h, h), (-h, h)), ((0.0, 0.0, 1.0),) * 2, "metal")]


def _stand(kind: str, r: float, foot: float, fine: Fine) -> Meshes:
    """What carries the tank's floor at the height `foot`: joists on two girders, on legs or walls."""
    half = 0.68 * r
    out: Meshes = []
    for i in range(-3, 4):
        x = i * 0.27 * r
        out.append(block(0.1, 2 * math.sqrt(r * r - x * x) - 0.1, foot - JOIST, foot, "wood", x))
    under = foot - JOIST
    if kind == "walls":
        for y in (-half, half):
            out.append(block(1.7 * r, 0.32, 0.0, under, "brick", 0.0, y))
        return out
    head = under - GIRDER
    for y in (-half, half):
        out.append(block(2 * half + 0.5, 0.18, head, under, "metal", 0.0, y))
    for x in (-half, half):
        for y in (-half, half):
            out.append(block(LEG, LEG, 0.0, head, "metal", x, y))
            if not fine.under("metal", 0.06, 3.0):
                out.append(block(0.42, 0.42, 0.0, 0.06, "metal", x, y))
    levels = max(1, round(head / 2.6))
    stops = [0.25 + (head - 0.35) * i / levels for i in range(levels + 1)]
    corners = ((-half, -half), (half, -half), (half, half), (-half, half))
    for side, (p, q) in enumerate(zip(corners, corners[1:] + corners[:1])):
        for z in stops[1:]:
            out += _bar((*p, z), (*q, z), 0.12, fine)
        for i, (low, high) in enumerate(zip(stops, stops[1:])):
            if kind == "frame" or (i + side) % 2:
                out += _bar((*p, low), (*q, high), BRACE, fine)
            if kind == "frame" or not (i + side) % 2:
                out += _bar((*q, low), (*p, high), BRACE, fine)
    out.append(pipe(0.16, 0.0, under + 0.1, "metal", fine=fine))
    return out


def _ladder(r: float, top: float, fine: Fine) -> Meshes:
    """Up the back, from the roof to the eave."""
    y = r + 0.1
    if fine.under("metal", 0.05, 3.0):
        rungs = range(1, int(top / 0.36), fine.together("metal", 0.36))
        lines = [(x - 0.02, x + 0.02, 0.0, top) for x in (-0.2, 0.2)]
        return [strip("metal", (a, y, c), (b, y, c), (b, y, d), (a, y, d))
                for a, b, c, d in (*lines, *((-0.2, 0.2, 0.36 * i, 0.36 * i + 0.04) for i in rungs))]
    out = [block(0.04, 0.05, 0.0, top, "metal", x, y) for x in (-0.2, 0.2)]
    for i in range(1, int(top / 0.36)):
        z = 0.36 * i
        out.append(strip("metal", (-0.2, y, z), (0.2, y, z), (0.2, y, z + 0.04), (-0.2, y, z + 0.04)))
    return out
