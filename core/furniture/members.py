"""The members most furniture has: legs and their shapes, rails, stretchers, boards and slats. Pure Python."""
from collections.abc import Sequence

from core.mesh import Vec2, Vec3, lerp

from .lines import Profile, along, at_height, rounded, toward
from .parts import FIRST, LAST, Bar, Basket, Joint, Slab, rests, sunk

# turned legs, from the foot up: (share of the way, thickness), 1 at the thickest
TURNINGS: dict[str, Profile] = {
    "baluster": ((0, 0.52), (0.05, 0.6), (0.2, 0.86), (0.31, 0.88), (0.35, 0.62), (0.365, 0.8), (0.385, 0.8), (0.40, 0.58),
                 (0.5, 0.84), (0.62, 1.0), (0.76, 0.66), (0.79, 0.52), (0.81, 0.8), (0.835, 0.8), (0.85, 0.56), (1, 0.62)),
    "bamboo": ((0, 0.62), (0.19, 0.84), (0.29, 0.88), (0.305, 0.76), (0.32, 0.88), (0.45, 0.94), (0.62, 0.98), (0.635, 0.82),
               (0.65, 0.98), (0.82, 0.86), (1, 0.68)),
    "ringed": ((0, 0.5), (0.03, 0.72), (0.06, 0.72), (0.08, 0.52), (0.2, 0.78), (0.32, 0.82), (0.34, 0.66), (0.355, 0.86),
               (0.375, 0.86), (0.39, 0.66), (0.405, 0.84), (0.42, 0.66), (0.6, 0.92), (0.78, 1.0), (0.83, 0.7), (0.845, 0.92),
               (0.87, 0.92), (0.885, 0.7), (1, 0.72)),
}
SHAPES: dict[str, Profile] = {          # the other legs'
    "square": ((0, 1.0), (1, 1.0)),
    "tapered": ((0, 0.62), (0.72, 1.0), (1, 1.0)),
    "round": ((0, 0.56), (0.35, 0.8), (0.75, 1.0), (1, 0.94)),
}


def leg(name: str, foot: Vec3, top: Vec3, thick: float, shape: Profile, joins: tuple[Joint, ...], flat: bool,
        eased: tuple[str, ...] = (), role: str = "frame") -> Bar:
    """A straight leg from the floor up; `flat` for a square section."""
    path, sizes = along(foot, top, shape)
    return Bar(name, role, path, thick, thick, (0.0, 1.0, 0.0), joins, not flat, sizes, (FIRST,) if eased else (FIRST, LAST), eased,
               edge=0.004)


def rail(name: str, a: Vec3, b: Vec3, legs: tuple[str, str], leg_thick: float, thick: float, tall: float,
         round_: bool = False) -> Bar:
    """A rail between two legs. Its tenons are short, as another meets the same leg at its height."""
    short = max(leg_thick / 2 - 0.008, thick / 2 + 0.0015)
    return Bar(name, "frame", (toward(a, b, short), toward(b, a, short)), thick, tall, (0.0, 0.0, 1.0),
               (sunk(legs[0], FIRST), sunk(legs[1], LAST)), round_, sides=10)


def stretchers(kind: str, legs: Sequence[Bar], low: float, thick: float, tall: float, round_: bool) -> list[Bar]:
    """Between four legs (front left, front right, rear left, rear right): `box`, one on each side, or `h`, two
    sides with one between them. Those that meet in a leg do so at different heights."""
    if kind not in ("box", "h"):
        return []

    def bar(name: str, a: tuple[str, Vec3], b: tuple[str, Vec3], size: float = 1.0) -> Bar:
        profile = ((0, 0.8), (0.5, 1.12), (1, 0.8)) if round_ else ((0, 1.0), (1, 1.0))
        path, sizes = along(a[1], b[1], profile)
        return Bar(name, "frame", path, thick * size, tall * size, (0.0, 0.0, 1.0), (sunk(a[0], FIRST), sunk(b[0], LAST)),
                   round_, sizes, sides=10)
    fl, fr, rl, rr = ((leg.name, leg.path) for leg in legs)

    def on(which: tuple, z: float) -> tuple[str, Vec3]:
        return which[0], at_height(which[1], z)
    sides = [bar("stretcher left", on(fl, low), on(rl, low)), bar("stretcher right", on(fr, low), on(rr, low))]
    if kind == "h":
        ends = [(s.name, lerp(s.path[0], s.path[-1], 0.46)) for s in sides]
        return [*sides, bar("stretcher middle", *ends, 0.86)]
    up = low + 1.35 * tall + 0.022
    return [*sides, bar("stretcher front", on(fl, up), on(fr, up)), bar("stretcher rear", on(rl, up), on(rr, up))]


def slats_across(rails: dict[str, Bar], y0: float, y1: float, half_at, z: float, thick: float, count: int, gap: float,
                 posts: Sequence[tuple[float, float, float]] = (), role: str = "seat") -> list[Bar]:
    """`count` slats from side to side, whose undersides lie at `z` on the rails. `half_at(y)` says how far out
    they go, and `posts` what stands in their way: (y from, y to, no further out than)."""
    width = (y1 - y0 - gap * (count - 1)) / count
    out = []
    for k in range(count):
        a = y0 + k * (width + gap)
        b, y = a + width, a + width / 2
        half = min([half_at(y), *(x for lo, hi, x in posts if a < hi and lo < b)])
        ends = ((-half, y, z + thick / 2), (half, y, z + thick / 2))
        under = tuple(rests(name) for name, r in rails.items() if _under(r, a, b, half, z))
        out.append(Bar(f"{role} slat {k}", role, ends, width, thick, (0.0, 0.0, 1.0), under, round=False, eased=(FIRST, LAST),
                       edge=0.0035))
    return out


def _under(bar: Bar, a: float, b: float, half: float, z: float) -> bool:
    """Whether a rail whose top is at z passes well under a slat from y = a to b, `half` long to each side."""
    there = [abs(p[0]) for p in bar.samples if a + 0.004 < p[1] < b - 0.004 and abs(p[2] - z) < 0.003]
    return bool(there) and min(there) < half - 0.002


def board(outline: tuple[Vec2, ...], top: float, thick: float, joins: tuple[Joint, ...], edge: float, dish: float = 0.0,
          role: str = "seat", name: str = "seat", curve: tuple[float, float] = (0.0, 0.0), y: float = 0.0) -> Slab:
    """A level board or pad: its top at the height `top`, its middle at `y`."""
    moved = tuple((u, v - y) for u, v in outline)
    return Slab(name, role, (0.0, y, top - thick), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), moved, thick, joins, edge, curve, dish)


def basket(name: str, role: str, origin: Vec3, x: Vec3, y: Vec3, size: Vec3, corner: float, joins: tuple[Joint, ...] = (), **more) -> Basket:
    """A woven box of (width, depth, height) that stands on `origin`, the middle of its foot."""
    a, b, corner = size[0] / 2, size[1] / 2, min(corner, 0.45 * size[0], 0.45 * size[1])
    outline = rounded(((-a, -b), (a, -b), (a, b), (-a, b)), (corner,) * 4, 0.3)
    return Basket(name, role, origin, x, y, outline, size[2], joins, corner=corner, **more)
