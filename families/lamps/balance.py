"""Where a lamp's weight is, and the foot that keeps it standing. Pure Python."""
import math
from collections.abc import Mapping, Sequence

from core.furniture.parts import LAST, Bar
from core.furniture.weight import weight
from core.mesh import Mesh

from .shell import solid_of
from .way import Way, spun

SLOPE = math.radians(6.0)       # what a lamp stands on without tipping, whichever way it leans
STRETCHED = 0.006               # how far inside its feet its weight falls, on the level, with its arm stretched out, m
SPARE = 0.004                   # and how much further in than that a foot is made for, m
RHO = {"stone": 2700.0, "metal": 7850.0, "steel": 7850.0, "brass": 8500.0}      # kg/m3, of what feet are of
STEPS = 24


def centre(parts: Sequence, solids: Mapping[str, Sequence[Mesh]], surfaces: Mapping[str, str]) -> tuple[float, float, float, float]:
    """(kg, x, y, z) of the centre of mass: the third by weighing it again with its axes turned round."""
    kg, x, y = weight(parts, solids, surfaces)
    turned = {name: [Mesh(tuple((z, x, y) for x, y, z in m.verts), m.faces, m.roles) for m in some] for name, some in solids.items()}
    return kg, x, y, weight(parts, turned, surfaces)[1]


def foot(role: str, surface: str, r: float, thick: tuple[float, float], others: Sequence, surfaces: Mapping[str, str], square: bool = False,
         stretched: bool = False) -> Bar:
    """A plate or a block on the floor, at least `r` out from the middle and as thick, between two sizes, as keeps the `others` standing:
    on a slope, or on the level where they are an arm that is `stretched` out. Where the thickest does not, it is broader."""
    kg, x, _, z = centre(others, {p.name: solid_of(p) for p in others}, surfaces)
    while True:
        area = (2 * r) ** 2 if square else math.pi * r * r
        for k in range(STEPS + 1):
            t = thick[0] + (thick[1] - thick[0]) * k / STEPS
            own = RHO[surface] * area * t
            inside = r - 0.003 - abs(x) * kg / (kg + own)
            need = STRETCHED if stretched else math.tan(SLOPE) * (kg * z + own * t / 2) / (kg + own)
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
