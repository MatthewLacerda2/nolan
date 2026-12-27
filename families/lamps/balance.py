"""Where a lamp's weight is, and the foot that keeps it standing. Pure Python."""
import math
from collections.abc import Mapping, Sequence

from core.furniture.lines import rounded
from core.furniture.parts import LAST, Bar, Slab
from core.furniture.weight import DENSITY, weight
from core.mesh import Mesh

from .shell import solid_of
from .way import Way, spun

SLOPE = math.radians(6.0)       # what a lamp stands on without tipping, whichever way it leans
STRETCHED = 0.006               # how far inside its feet its weight falls, on the level, with its arm stretched out, m
SPARE = 0.004                   # and how much further in than that a foot is made for, m
STEPS = 24


def centre(parts: Sequence, solids: Mapping[str, Sequence[Mesh]], surfaces: Mapping[str, str]) -> tuple[float, float, float, float]:
    """(kg, x, y, z) of the centre of mass: the third by weighing it again with its axes turned round."""
    kg, x, y = weight(parts, solids, surfaces)
    turned = {name: [Mesh(tuple((z, x, y) for x, y, z in m.verts), m.faces, m.roles) for m in some] for name, some in solids.items()}
    return kg, x, y, weight(parts, turned, surfaces)[1]


def foot(role: str, surface: str, r: float, thick: tuple[float, float], others: Sequence, surfaces: Mapping[str, str], square: bool = False,
         stretched: bool = False, top: float = 0.0) -> Bar:
    """A plate or a block on the floor, at least `r` out from the middle and as thick, between two sizes, as keeps the `others` standing:
    on a slope, or on the level where they are an arm that is `stretched` out. Where the thickest does not, it is broader.
    One that is to swell up to `top` (`domed`) weighs that much more."""
    kg, x, _, z = centre(others, {p.name: solid_of(p) for p in others}, surfaces)
    while True:
        area = (2 * r) ** 2 if square else math.pi * r * r
        for k in range(STEPS + 1):
            t = thick[0] + (thick[1] - thick[0]) * k / STEPS
            own = DENSITY[surface] * area * (t + 0.6 * max(0.0, top - t))
            inside = r - 0.003 - abs(x) * kg / (kg + own)
            need = STRETCHED if stretched else math.tan(SLOPE) * (kg * z + own * max(t, 0.8 * top) / 2) / (kg + own)
            if inside > need + SPARE:
                return plate("foot", role, r, t, square)
        r *= 1.05


def plate(name: str, role: str, r: float, thick: float, square: bool = False) -> Bar:
    """A flat foot on the floor, its upper edge rounded over; a `square` one is as broad as a round one."""
    if square:
        return Bar(name, role, ((0.0, 0.0, 0.0), (0.0, 0.0, thick)), 2 * r, 2 * r, (0.0, 1.0, 0.0), (), False, eased=(LAST,), edge=0.004, solid=True)
    e = min(0.3 * thick, 0.004)
    line = [(0.0, r - 0.4 * e), (0.4 * e, r), (thick - e, r), (thick - 0.3 * e, r - 0.3 * e), (thick, r - e)]
    return spun(name, role, Way((0.0, 0.0, 0.0), (0.0, 0.0, 1.0)), line, sides=48, solid=True)


def domed(name: str, role: str, r: float, thick: float, top: float) -> Bar:
    """A round foot with a rim as `thick` as given, that swells from there to `top`."""
    e = 0.0015
    turns = [math.pi / 2 * k / 9 for k in range(9)]
    line = [(0.0, r - e), (e, r), (thick - e, r), (thick, r - e), *((thick + (top - thick) * math.sin(a), max(0.020, 0.95 * r * math.cos(a))) for a in turns)]
    return spun(name, role, Way((0.0, 0.0, 0.0), (0.0, 0.0, 1.0)), line, sides=48, solid=True)


def board(role: str, surface: str, deep: float, thick: float, others: Sequence[Sequence], surfaces: Mapping[str, str]) -> Slab:
    """A board that lies under an arm, from just behind the stem out to +X, as long as keeps each of `others` standing: a lamp as it is, then
    any with its arm stretched out."""
    masses = [centre(some, {p.name: solid_of(p) for p in some}, surfaces) for some in others]
    back, long = 0.058, 0.20
    while True:
        own, middle = DENSITY[surface] * deep * long * thick, long / 2 - back
        falls = [(kg * x + own * middle) / (kg + own) for kg, x, _, _ in masses]
        margins = [math.tan(SLOPE) * (masses[0][0] * masses[0][3] + own * thick / 2) / (masses[0][0] + own), *(STRETCHED for _ in masses[1:])]
        if all(min(long - back - x, x + back) - 0.003 > need + SPARE for x, need in zip(falls, margins)):
            corners = ((-long / 2, -deep / 2), (long / 2, -deep / 2), (long / 2, deep / 2), (-long / 2, deep / 2))
            return Slab("foot", role, (middle, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), rounded(corners, (0.014,) * 4), thick, (), 0.003, grain="x", solid=True)
        long += 0.01
