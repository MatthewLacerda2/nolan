"""The seats that are not a plain board: cut round the posts, woven, or of cord. Pure Python."""
from collections.abc import Sequence

from core.furniture.lines import reach_at, rounded
from core.furniture.parts import Joint, Rush, Weave
from core.mesh import Vec2


def notched(front: float, back: float, y0: float, y1: float, rear: tuple[float, float], fore: tuple[float, float] | None,
            corner: float, ease: float) -> tuple[Vec2, ...]:
    """A seat's outline, `front` and `back` half wide from y0 to y1, cut away round what stands at its corners:
    `rear` and `fore` say from where outward, and how far along y. Without `fore` its front corners are
    round, by `corner`; every other one that stands out is by `ease`, which is to be more than the board's edge."""
    (xr, yr) = rear
    wide = back + (front - back) * (y1 - yr) / (y1 - y0)
    ends = [(wide, yr), (xr, yr), (xr, y1), (-xr, y1), (-xr, yr), (-wide, yr)]
    if fore:
        (xf, yf) = fore
        wide = back + (front - back) * (y1 - yf) / (y1 - y0)
        points = [(-xf, y0), (xf, y0), (xf, yf), (wide, yf), *ends, (-wide, yf), (-xf, yf)]
        return rounded(points, (ease, ease, 0, ease, ease, 0, ease, ease, 0, ease, ease, 0))
    return rounded([(-front, y0), (front, y0), *ends], (corner, corner, ease, 0, ease, ease, 0, ease))


def woven_seat(outline: tuple[Vec2, ...], z: float, joins: tuple[Joint, ...], weave: dict, y: float = 0.0) -> Weave:
    """A woven sheet whose middle lies at z, sagging a little."""
    moved = tuple((u, v - y) for u, v in outline)
    return Weave("seat", "seat", (0.0, y, z - 0.003), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), moved, 0.006, joins,
                 curve=(-0.004, 0.0), **weave)


def rush_seat(corners: tuple[Vec2, ...], out: float, cut: Sequence[float], top: float, joins: tuple[Joint, ...]) -> Rush:
    """Cord over four rails whose lines run between `corners`, `out` past them; `cut` is how much of each corner,
    from the leg's middle in, its post takes."""
    (fl, fr, rr, rl) = corners
    (xf, yf), (xb, yb) = fr, rr
    c = ((-xf - out, yf - out), (xf + out, yf - out), (xb + out, yb + out), (-xb - out, yb + out))
    f, r = cut

    def side(y: float) -> float:
        return xf + out + (xb - xf) * (y - yf + out) / (yb - yf + 2 * out)
    right = [(xf - f, yf - out), (xf - f, yf + f), (side(yf + f), yf + f), (side(yb - r), yb - r), (xb - r, yb - r),
             (xb - r, yb + out)]
    outline = tuple(right + [(-u, v) for u, v in right[::-1]])
    notch = 2 * max(f, r) / (2 * xb) + 0.03
    return Rush("seat", "seat", (0.0, 0.0, top - 0.032), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), rounded(outline, (0,) * 12), 0.032,
                joins, dish=0.008, corners=c, notch=notch)


def inside(outline: Sequence[Vec2], y: float, margin: float) -> float:
    """How far out a part may stand on a seat at some y, `margin` in from its edge."""
    return reach_at(outline, y) - margin
