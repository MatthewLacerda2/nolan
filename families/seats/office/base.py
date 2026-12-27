"""What of an office chair stands: a star of five arms on castors or glides, the gas column with its sleeve, a ring for the feet; and the rod in that
column, which goes up and down with the seat. Pure Python."""
import math
from dataclasses import dataclass, replace

from core.furniture.lines import curved
from core.furniture.parts import FIRST, LAST, Bar, Joint, Shape, Slab, beside, rests, sunk
from core.furniture.supports import glides, spun, star, ways
from core.mesh import Vec2, Vec3, add, scale
from core.streams import Streams

from .kinds import BODIES
from .structure import OfficeSizes, OfficeVariants

UP: Vec3 = (0.0, 0.0, 1.0)
ARMS = 5
WHEEL_WIDE, GAP = 0.021, 0.012      # one of the two wheels of a castor, and from one to the other, m
HOOD = 0.003                        # how thick the cover over them is
STEM = 0.010
ROD = 0.014                         # the radius of the column's rod, which carries the seat
BORE = 0.018                        # and of the column's hidden foot round it, in the hub
HOLD = 0.020                        # how much of the rod is still in the column with the seat at its highest
WORKS = 0.046                       # how tall the mechanism on the rod is
CLEAR = 0.010                       # from that down to the column, with the seat at its lowest


@dataclass(frozen=True)
class Star:
    """One kind of base."""

    section: Vec2                   # an arm's, wide and tall, at the hub
    sizes: tuple[float, ...]        # and its scale along it
    rise: float                     # how much higher it is at the hub than at its tip, m
    arch: float                     # and how much of that is left halfway
    hub: float                      # the radius of the hub
    edge: float = 0.006
    round: bool = False
    turned: bool = False            # the hub is turned from wood


STARS: dict[str, Star] = {
    "moulded": Star((0.052, 0.036), (1.0, 0.94, 0.82, 0.66, 0.6), 0.046, 0.62, 0.050, 0.010),
    "cast": Star((0.044, 0.028), (1.0, 0.86, 0.76, 0.74, 0.74), 0.058, 0.40, 0.046, 0.011),
    "tubular": Star((0.028, 0.028), (1.0,) * 5, 0.024, 0.5, 0.040, round=True),
    "wood": Star((0.044, 0.050), (1.0, 0.98, 0.9, 0.78, 0.72), 0.080, 0.70, 0.056, 0.007, turned=True),
}


def standing(v: OfficeVariants, s: OfficeSizes, seeded: Streams, top: float) -> list[Shape]:
    """All of it, and the rod up to the middle of the mechanism, at the height `top`."""
    row, size = STARS[v.base], seeded("star")
    rise, start = row.rise * size.draw((0.85, 1.25)), size.draw((0.0, 2 * math.pi / ARMS))
    out, (wide, tall) = ways(ARMS, start), row.section
    foot = 2 * s.wheel + HOOD + 0.007 if v.feet == "castors" else 0.016
    tip = foot + 0.5 * tall * row.sizes[-1]
    half, neck, end = tall / 2 + 0.008, 0.045 if row.turned else 0.0, top - WORKS / 2 - s.travel / 2 - CLEAR
    rise = min(rise, end - (0.032 if v.shroud else 0.010) - neck - half - tip)      # so that some of the column shows over the hub
    first = 1.04 * wide / 2 / math.tan(math.pi / ARMS)
    line = tuple((first + (s.reach + 0.017 - first) * t, tip + rise * f) for t, f in
                 ((0.0, 1.0), (0.3, 0.5 + 0.5 * row.arch), (0.55, row.arch), (0.88, 0.10), (1.0, 0.0)))
    fine = curved([(d, z, size) for (d, z), size in zip(line, row.sizes)], 3)
    arms = star("base arm", out, tuple(p[:2] for p in fine), row.section, tuple(p[2] for p in fine), sunk("hub", FIRST), row.edge)
    if row.round:
        arms = [replace(a, round=True) for a in arms]
    middle, r = line[0][1], row.hub
    high = middle + half + neck
    if row.turned:
        hub = ((middle - half - 0.012, 0.66 * r), (middle - half - 0.004, 0.9 * r), (middle - half + 0.004, r), (middle + half, r), (middle + half + 0.008, 0.80 * r),
               (middle + half + 0.014, 0.80 * r), (middle + half + 0.020, 0.94 * r), (middle + half + 0.030, 0.88 * r), (high - 0.004, 0.70 * r), (high, 0.62 * r))
    else:
        hub = ((middle - half, 0.92 * r), (middle - half + 0.004, r), (high - 0.010, r), (high - 0.003, 0.93 * r), (high, 0.82 * r))
    parts: list[Shape] = [spun("hub", hub, (), 28), *arms]
    if v.feet == "castors":
        for k, (arm, way) in enumerate(zip(arms, out)):
            parts += castor(k, arm.name, (way[0] * s.reach, way[1] * s.reach), seeded("castor", k).draw((0.0, 2 * math.pi)), s, tip)
    else:
        parts += [replace(p, name=f"foot {k}") for k, p in enumerate(glides(arms, out, s.reach, 0.6 * wide, tip))]
    return parts + _column(v, s, seeded, (hub[0][0], high), end, top)


def castor(k: int, arm: str, at: Vec2, turn: float, s: OfficeSizes, top: float) -> list[Shape]:
    """Two wheels on one axle, a plate between them that carries it, a hood over them and the stem it all turns about. It runs the way `turn`,
    its wheels behind."""
    r, way, axle = s.wheel, (math.cos(turn), math.sin(turn), 0.0), (-math.sin(turn), math.cos(turn), 0.0)
    middle: Vec3 = (at[0] + s.trail * way[0], at[1] + s.trail * way[1], r)
    over = r + 0.0035               # the hood's middle

    def spot(a: float, far: float) -> Vec3:
        return add(middle, add(scale(way, far * math.cos(a)), scale(UP, far * math.sin(a))))
    turns = [2 * math.pi * i / 30 for i in range(30)]
    outline = tuple((far * math.cos(a), far * math.sin(a)) for a in turns for far in [over if 0.7 < a < 3.6 else 0.5 * r])
    # x cross z looks away from the axle's way
    plate = Slab(f"castor {k} plate", "feet", add(middle, scale(axle, GAP / 2)), way, UP, outline, GAP, (), 0.0015, rim=1)
    arc = [0.6 + (3.5 - 0.6) * i / 9 for i in range(10)]
    hood = Bar(f"castor {k} hood", "feet", tuple(spot(a, over) for a in arc), 2 * WHEEL_WIDE + GAP + 0.002, HOOD, None, (rests(plate.name, 0.02),), False,
               edge=0.0012, ups=tuple(add(scale(way, math.cos(a)), scale(UP, math.sin(a))) for a in arc))
    pivot = (at[0], at[1])
    stem = Bar(f"castor {k} stem", "feet", ((*pivot, 1.35 * r), (*pivot, top)), STEM, STEM, (0.0, 1.0, 0.0), (sunk(plate.name, FIRST), sunk(arm, LAST), beside(hood.name, 0.008)), sides=8)
    wheels = []
    for side in (-1, 1):
        a, b = GAP / 2 - 0.0002, GAP / 2 + WHEEL_WIDE
        path = tuple(add(middle, scale(axle, side * d)) for d in (a, a + 0.003, b - 0.004, b, b + 0.0015))
        wheels.append(Bar(f"castor {k} wheel {(side + 1) // 2}", "feet", path, 2 * r, 2 * r, UP, (rests(plate.name),), sizes=(0.94, 1.0, 1.0, 0.86, 0.5), sides=20))
    return [plate, hood, stem, *wheels]


def _column(v: OfficeVariants, s: OfficeSizes, seeded: Streams, hub: Vec2, end: float, top: float) -> list[Shape]:
    """The tube of the gas spring in the hub, whose foot and head are at two heights, bare or in a sleeve of two or three steps, up to `end`; and the
    rod that slides in it, up to `top`: long enough for the whole travel, as it is drawn in the middle of that."""
    low = hub[1]
    if v.shroud:
        start = low - 0.002
        radii = (0.037, 0.0315, 0.0265)[-v.shroud:]
        share = seeded("sleeve").draw((0.42, 0.55)) if v.shroud == 2 else 0.36
        cuts = [start, *((start + (end - start) * share * (k + 1)) for k in range(v.shroud - 1)), end]
        line = [(low - 0.006, radii[0] - 0.002)]
        for r, a, b in zip(radii, cuts, cuts[1:]):
            line += [(a + 0.002, r), (b - 0.003, r), (b, r - 0.003)]
    else:
        r = BODIES[v.type].tube
        line = [(low - 0.006, r), (end - 0.003, r), (end, r - 0.003)]
    # where the hub is too low for so long a spring, its foot comes out under it, as a real one's does
    foot = min(hub[0] + 0.004, end - HOLD - s.travel - 0.008)
    line = [(foot, BORE), (low - 0.0065, BORE), *line]
    inside = (beside("hub", 0.06), *((beside("ring collar", 0.06),) if v.footring else ()))       # with the column between
    parts: list[Shape] = [replace(spun("column", line, (rests("hub", 0.06),), 24), role="column"),
                          replace(spun("rod", ((foot + 0.004 + s.travel / 2, ROD), (top, ROD)), (sunk("column", FIRST, 0.5), sunk("mechanism", LAST), *inside), 14), role="rod")]
    if v.footring:
        z, ring = s.footrest - 0.009, seeded("foot ring")
        spokes, radius = ring.pick((3, 4, 5)), seeded("foot ring size").draw((0.222, 0.25))
        r = max(p for h, p in line if h < z + 0.02)
        parts.append(replace(spun("ring collar", ((z - 0.018, r + 0.005), (z - 0.015, r + 0.010), (z + 0.015, r + 0.010), (z + 0.018, r + 0.005)), (rests("column", 0.06),), 24), role="ring"))
        held: list[Joint] = []
        for k, (x, y) in enumerate(ways(spokes, 0.3)):
            ends = tuple((d * x, d * y, z) for d in (r + 0.002, radius))
            parts.append(Bar(f"ring spoke {k}", "ring", ends, 0.013, 0.013, UP, (sunk("ring collar", FIRST), beside("column", 0.004)), sides=8))
            held.append(rests(f"ring spoke {k}", 0.02))
        circle = tuple((radius * math.cos(2 * math.pi * k / 48), radius * math.sin(2 * math.pi * k / 48), z) for k in range(48))
        parts.append(Bar("foot ring", "ring", circle, 0.018, 0.018, UP, tuple(held), closed=True, sides=10))
    return parts
