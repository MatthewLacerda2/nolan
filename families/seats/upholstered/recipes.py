"""The padded builds: a body of base, arms and back with cushions on it, straight or round a corner, and a tub. Pure Python.

A sofa is made as a `Run`, in a frame of its own: its seats side by side along X, facing -Y, the middle of the seat over the
origin. One that turns a corner is two runs, the second turned a quarter and put to the end of the first.
"""
import math
from dataclasses import dataclass, replace

from core.furniture.lines import Profile, rounded
from core.furniture.members import SHAPES, basket, leg
from core.furniture.parts import LAST, Shape, beside, rests, sunk
from core.furniture.soft import Dent, Quilt, Soft, Wrap, about, bowed, folds, placed, scroll, squared
from core.mesh import Vec2, Vec3, add, scale
from core.streams import Streams

from .structure import SoftSizes, SoftVariants

X: Vec3 = (1.0, 0.0, 0.0)
Y: Vec3 = (0.0, 1.0, 0.0)
Z: Vec3 = (0.0, 0.0, 1.0)
SEWN = 0.11             # how deep one part of a body may go into another that it is sewn to, m
PRESS = 0.045           # and a cushion into what it lies on or leans on
SINK = 0.02             # how far the back's foot is let into the base
BUN: Profile = ((0, 0.5), (0.08, 0.72), (0.34, 1.0), (0.58, 0.92), (0.74, 0.56), (0.8, 0.56), (0.84, 0.78), (1, 0.78))
SHAPE: dict[str, Profile] = {**SHAPES, "bun": BUN, "rod": ((0, 1.0), (1, 1.0)), "skirt": ((0, 1.0), (1, 1.0))}
BASE_FILLED, BODY_FILLED = 130.0, 95.0     # what a base weighs with its frame and springs, and an arm or a back, kg/m3
PADDED = 0.045          # how far a tufted or channelled panel stands out of the back


@dataclass(frozen=True)
class Lean:
    """A place on the seat where a pillow can lean on the back: the middle of the pillow is at `x` of the run."""

    x: float
    foot: Vec2              # (y, z) of a place of the plane that it leans on, and that plane's lean
    lean: float
    top: float              # how high the back goes there
    quarter: int = 0        # how the run is turned
    shift: Vec3 = (0.0, 0.0, 0.0)


@dataclass(frozen=True)
class Place:
    """Someone's: the middle of their share of the seat, and how many degrees about Z they are turned from facing -Y."""

    at: Vec2
    facing: float = 0.0


@dataclass(frozen=True)
class Made:
    parts: tuple[Shape, ...]
    places: tuple[Place, ...]
    leans: tuple[Lean, ...]
    wide: float             # the seat's cushions from side to side; of a corner sofa along its long run, to the other's back


@dataclass(frozen=True)
class Run:
    """Seats side by side, and what is at either end of them."""

    tag: str                                # before its parts' names in a stream; "" for the first
    seats: tuple[tuple[float, float], ...]  # from where to where each seat cushion goes
    backs: tuple[tuple[float, float], ...]  # and each back cushion
    arms: tuple[str, str]
    back: tuple[float, float]               # what the back's body spans
    base: tuple[float, float]
    sewn: str = ""                          # its end, "left" or "right", that is sewn to another run and stands on that one's legs
    corner: int = 0                         # the side, -1 or 1, on which its back meets another's


def even(a: float, b: float, count: int) -> tuple[tuple[float, float], ...]:
    return tuple((a + (b - a) * k / count, a + (b - a) * (k + 1) / count) for k in range(count))


def padded(v: SoftVariants, s: SoftSizes, seeded: Streams) -> Made:
    if v.corner != "none":
        return _corner(v, s, seeded)
    half = v.persons * s.share / 2
    out = half + (s.arm_wide if v.arms != "none" else 0.0)
    count = {"one": 1, "each": v.persons, "two_over_three": 2}[v.seat]
    under = out if v.whole_base or v.arms == "none" else half + 0.02
    behind = out - 0.006 if v.wide_back else half + (0.05 if v.back == "wing" else 0.015 if v.arms != "none" else 0.0)
    run = Run("", even(-half, half, count), even(-half, half, v.persons), (v.arms, v.arms), (-behind, behind), (-under, under))
    parts = _run(v, s, seeded, run)
    room = min(0.3, half / 2 if v.persons > 1 else half)
    spots = (0.0,) if v.persons == 1 else (-half + room, half - room)
    return Made(tuple(parts), tuple(Place(((a + b) / 2, 0.0)) for a, b in run.backs), tuple(_lean(v, s, x) for x in spots), 2 * half)


def _back_foot(v: SoftVariants, s: SoftSizes) -> float:
    """Where the front of the back's body meets the base."""
    return s.depth / 2 + s.loose + (PADDED if v.back in ("tufted", "channelled") else 0.0)


def _ways(s: SoftSizes) -> tuple[Vec3, Vec3]:
    """Up along the back, and out of its rear."""
    return (0.0, math.sin(s.lean), math.cos(s.lean)), (0.0, math.cos(s.lean), -math.sin(s.lean))


def _rear(v: SoftVariants, s: SoftSizes) -> float:
    return _back_foot(v, s) + s.thick * math.cos(s.lean)


def _lean(v: SoftVariants, s: SoftSizes, x: float) -> Lean:
    up, behind = _ways(s)
    front = {"loose": s.loose - 0.006, "tufted": PADDED + 0.004, "channelled": PADDED + 0.006, "camel": 0.03, "tight": 0.034, "wing": 0.034}[v.back]
    foot = add((0.0, _back_foot(v, s), s.seat - s.cushion - SINK), scale(behind, -front))
    return Lean(x, foot[1:], s.lean, s.height)


def _corner(v: SoftVariants, s: SoftSizes, seeded: Streams) -> Made:
    """Two seats, a corner, and one or two more to the front of it."""
    main, rest = 2, v.persons - 3
    foot, rear, y0 = _back_foot(v, s), _rear(v, s), -s.depth / 2
    square = foot - y0                                  # of the corner, from the front of the seat to the back's body
    half, more = (main * s.share + square) / 2, rest * s.share / 2
    arm = s.arm_wide if v.arms != "none" else 0.0
    ov = 0.02
    side = 1 if v.corner == "right" else -1
    # made with its corner at the right, and mirrored by its spans for the left
    wall = half + s.thick * math.cos(s.lean)

    def spans(some: tuple[tuple[float, float], ...], k: int) -> tuple[tuple[float, float], ...]:
        return some if k > 0 else tuple((-b, -a) for a, b in some[::-1])
    split = -half + main * s.share
    seats = {"one": ((-half, split), (split, half))}.get(v.seat, (*even(-half, split, main), (split, half)))
    under = half + arm if v.whole_base or not arm else half + ov
    first = Run("", spans(seats, side), spans((*even(-half, split, main), (split, half)), side),
                (v.arms, "none") if side > 0 else ("none", v.arms),
                spans(((-(half + (arm - 0.006 if v.wide_back else 0.015 if arm else 0.0)), wall),), side)[0], spans(((-under, wall),), side)[0], corner=side)
    parts = _run(v, s, seeded, first)
    # the second one: its near end is at the front of the corner; its back runs on to the first one's
    ends = more + arm if v.whole_base or not arm else more + ov
    near = -more - s.depth
    second = Run("return ", spans(even(-more, more, 1 if v.seat == "one" else rest), side),
                 spans(((near, -more), *even(-more, more, rest)), side),
                 ("none", v.arms) if side > 0 else (v.arms, "none"),
                 spans(((-more - square + 0.004, more + (arm - 0.006 if v.wide_back else 0.015 if arm else 0.0)),), side)[0],
                 spans(((-more - 0.012, ends),), side)[0], "left" if side > 0 else "right", -side)
    quarter = 3 if side > 0 else 1
    shift = (side * (half - foot), y0 - more, 0.0)
    names = {p.name for p in parts}
    turned = [placed(p, quarter, shift, second.tag) for p in _run(v, s, seeded, second)]
    sewn = []
    for p in turned:            # the two runs press on each other where they meet
        limit = PRESS if p.role == "cushion" else SEWN
        sewn.append(replace(p, joins=(*p.joins, *(beside(n, limit) for n in sorted(names)))) if p.role != "frame" else p)
    room = min(0.3, main * s.share / 2)
    middles = [(a + b) / 2 for a, b in spans(even(-half, split, main), side)]
    # who sits in the corner looks out of it, their legs between the two runs
    corner = side * (half - s.loose + split) / 2
    places = [*(Place((x, 0.0)) for x in middles), Place((corner, 0.0), -45.0 * side)]
    for a, b in spans(even(-more, more, rest), side):
        x = (a + b) / 2
        places.append(Place(placed_at((x, 0.0), quarter, shift), -90.0 * side))
    leans = [_lean(v, s, side * (-half + room))]
    leans.append(replace(_lean(v, s, side * (more - min(0.3, more))), quarter=quarter, shift=shift))
    return Made((*parts, *sewn), tuple(places), tuple(leans), 2 * half)


def turned(p: Vec2, degrees: float, shift: Vec2 = (0.0, 0.0)) -> Vec2:
    """A place turned about Z, counter-clockwise from above, then moved."""
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    return c * p[0] - s * p[1] + shift[0], s * p[0] + c * p[1] + shift[1]


def placed_at(p: Vec2, quarter: int, shift: Vec3) -> Vec2:
    c, d = ((1, 0), (0, 1), (-1, 0), (0, -1))[quarter % 4]
    return c * p[0] - d * p[1] + shift[0], d * p[0] + c * p[1] + shift[1]


# ---------- one run ----------------------------------------------------------------

def _run(v: SoftVariants, s: SoftSizes, seeded: Streams, run: Run) -> list[Shape]:
    y0, rear, deck = -s.depth / 2, _rear(v, s), s.seat - s.cushion
    piped = v.piping != "none"
    (a, b), front = run.base, y0 + 0.012
    outline = bowed(b - a, rear - front, 0.022)
    base = basket("base", "body", ((a + b) / 2, (front + rear) / 2, s.legs), X, Y, (b - a, rear - front, deck - s.legs), 0.03,
                  blind=True, **woven(v)) if v.build == "wicker" else \
        Soft("base", "body", ((a + b) / 2, (front + rear) / 2, s.legs), X, Y, outline, deck - s.legs, edge=0.014, full=0.004,
                blind=("under", "top"), grid=squared(outline), filled=BASE_FILLED, folds=folds(seeded("base cloth", run.tag), 0.3))
    parts: list[Shape] = [base]
    walls: list[str] = []                       # what stands round the cushions
    for side, kind in zip((-1, 1), run.arms):
        if kind != "none":
            edge = run.seats[0][0] if side < 0 else run.seats[-1][1]
            parts.append(_arm(v, s, seeded, run, kind, side, edge, front, rear, piped))
            walls.append(parts[-1].name)
    parts += _back(v, s, seeded, run, walls, piped)
    walls += [p.name for p in parts if p.name.startswith(("back", "quilt", "wing"))]
    seats = _seats(v, s, seeded, run, walls, piped)
    parts += seats
    if v.back == "loose":
        parts += _loose(v, s, seeded, run, walls, [p.name for p in seats], piped)
    return parts + _stand(v, s, run, parts, front, rear)


def woven(v: SoftVariants) -> dict:
    """The weave of a wicker box: finer on an armchair, which is small for a sofa's, with a smooth upper edge."""
    return {"weave": (0.019, 0.031), "rim": True} if v.persons == 1 else {}


def _arm(v: SoftVariants, s: SoftSizes, seeded: Streams, run: Run, kind: str, side: int, edge: float, front: float, rear: float,
         piped: bool) -> Soft:
    """An arm whose inner side is at x = `edge`: its front's outline carried from the back to the front, or, where its top slopes,
    its side's carried across."""
    name = f"arm {'left' if side < 0 else 'right'}"
    whole = v.whole_base
    foot = s.seat - s.cushion - 0.015 if whole else s.legs
    tall, cloth = s.arm - foot, folds(seeded("arm cloth", run.tag, name), 0.7, 0.1)
    end = _back_foot(v, s) + 0.7 * s.thick if v.wide_back else rear - 0.006
    front += 0.006 if whole else 0.0
    joins = (rests("base", SEWN), beside("back", SEWN))
    if v.build == "wicker":
        tilt = side * math.radians(7.0) if kind == "flared" else 0.0
        long = end - front
        return basket(name, "body", (edge + side * s.arm_wide / 2, (front + end) / 2, foot), (math.cos(tilt), 0.0, -math.sin(tilt)), Y,
                      (s.arm_wide, long, tall / math.cos(tilt)), 0.045, joins, rise=s.slope / long if kind == "sloped" else 0.0, **woven(v))
    if kind == "sloped":
        low, high = tall - 0.35 * s.slope, tall + 0.65 * s.slope
        deep = end - front
        corners = ((-deep / 2, 0.0), (deep / 2, 0.0), (deep / 2, high), (0.12 * deep, high - 0.35 * s.slope), (-deep / 2, low))
        shape = about(rounded(corners, (0.022, 0.022, 0.035, 0.4, 0.05), 0.05), (0.0, 0.45 * tall))
        inner = edge if side > 0 else edge - s.arm_wide
        return Soft(name, "body", (inner, (front + end) / 2, foot + 0.45 * tall), Y, Z, shape, s.arm_wide, joins, edge=0.018, crown=(0.010, 0.010),
                    full=0.004, folds=cloth, piped=("under", "top") if piped else (), filled=BODY_FILLED)
    grid = None
    if kind == "rolled":
        middle = (0.5 * s.arm_wide, tall - 1.25 * s.roll)
        shape = about(scroll(s.arm_wide, tall, s.roll), middle)
        shape = shape if side > 0 else tuple((-x, z) for x, z in shape[::-1])
        origin = (edge + side * middle[0], end, foot + middle[1])
    else:
        shape = bowed(s.arm_wide, tall, 0.024 if kind == "track" else 0.032, (0.0, -0.004))
        grid = squared(shape)
        if kind == "flared":            # leaning out, more the higher
            shape = tuple((x + side * 0.055 * ((z + tall / 2) / tall) ** 2, z) for x, z in shape)
        origin = (edge + side * s.arm_wide / 2, end, foot + tall / 2)
    return Soft(name, "body", origin, X, Z, shape, end - front, joins, edge=0.012 if piped else 0.018, crown=(0.0, 0.010), full=0.006, puff=0.7,
                blind=("under",), folds=cloth, piped=("top",) if piped else (), grid=grid, filled=BODY_FILLED)


def _back(v: SoftVariants, s: SoftSizes, seeded: Streams, run: Run, arms: list[str], piped: bool) -> list[Shape]:
    up, behind = _ways(s)
    z = s.seat - s.cushion - SINK
    foot = (0.0, _back_foot(v, s), z)
    (a, b), top = run.back, s.height - (0.035 if v.back == "loose" else 0.0)
    long, wide, middle = (top - z) / math.cos(s.lean), b - a, (a + b) / 2
    joins = (rests("base", SEWN),)
    cloth = folds(seeded("back cloth", run.tag), 0.5, 0.35)
    if v.build == "wicker":
        # both backs of a corner lean away from it, so each is as much longer there the higher
        out = long * math.sin(s.lean)
        at = add(add(foot, scale(behind, s.thick / 2)), (middle, 0.0, 0.0))
        return [basket("back", "body", at, X, behind, (wide, s.thick, long), 0.04, joins, ends=(out if run.corner < 0 else 0.0, out if run.corner > 0 else 0.0), **woven(v))]
    size = seeded("back shape", run.tag)
    shape_share, pitch = size.draw((0.0, 1.0)), size.draw((0.0, 1.0))
    rolled = v.back == "tufted" and v.arms == "rolled"
    if rolled:
        stem = min(s.thick, 1.7 * s.roll)
        mid = (0.5 * stem, long - 1.25 * s.roll)
        shape = about(scroll(stem, long, s.roll), mid)
        at = add(add(foot, scale(up, mid[1])), scale(behind, mid[0]))
        parts = [Soft("back", "body", (a, *at[1:]), behind, up, shape, wide, joins, edge=0.012, crown=(0.006, 0.006), folds=cloth,
                      piped=("under", "top") if piped else (), filled=BODY_FILLED)]
    else:
        flat = bowed(wide, long, 0.045)
        shape = flat
        if v.back == "camel":           # high in the middle, and falling to the arms in one long curve
            drop = min(0.13, s.height - s.arm - 0.05) * (0.7 + 0.3 * shape_share)
            shape = tuple((x, y - drop * (y / long + 0.5) * (1 - (0.5 + 0.5 * math.cos(math.pi * min(1.0, abs(2 * x / wide)))) ** 0.8)) for x, y in flat)
        if v.back == "wing":            # rounded over at its head
            shape = tuple((x, y - 0.05 * max(0.0, y / long + 0.1) * (2 * x / wide) ** 2) for x, y in flat)
        if run.corner:                  # both backs lean away from the corner, so each is as much longer the higher
            shape = tuple((x + run.corner * long * math.sin(s.lean) * (y / long + 0.5) * (run.corner * x / wide + 0.5), y) for x, y in flat)
        soft = v.back in ("camel", "tight", "wing")
        at = add(add(foot, scale(up, long / 2)), scale(behind, s.thick))
        parts = [Soft("back", "body", (middle, *at[1:]), X, up, shape, s.thick, joins, edge=0.022, crown=(0.008, 0.034 if soft else 0.004),
                      full=0.006, folds=cloth, piped=("top",) if piped and soft else (), blind=() if soft else ("top",),
                      grid=squared(flat), filled=BODY_FILLED)]
    if v.back in ("tufted", "channelled"):
        low = s.seat - 0.035
        high = z + (long - (0.75 * s.roll if rolled else 0.05)) * math.cos(s.lean)
        x0, x1 = run.backs[0][0] + 0.004, run.backs[-1][1] - 0.004
        tall = (high - low) / math.cos(s.lean)
        across, rows = round((x1 - x0) / (0.15 + 0.05 * pitch)), rows_of(tall, rolled)
        at = add(add(foot, scale(up, (low - z) / math.cos(s.lean) + tall / 2)), scale(behind, 0.010))
        step = ((x1 - x0) / across, column(tall, rows))
        if v.back == "channelled":
            step = ((x1 - x0) / (round((x1 - x0) / (0.09 + 0.04 * pitch)) // 2 * 2 + 1), 0.2)     # an odd number, a seam at each end
        parts.append(Quilt("quilt", "body", ((x0 + x1) / 2, *at[1:]), X, up, bowed(x1 - x0, tall, 0.02), 0.024,
                           (rests("back", PRESS), *(beside(n, PRESS) for n in arms)), pattern="tufts" if v.back == "tufted" else "channels",
                           pitch=step, rows=rows, deep=0.034, folds=folds(seeded("quilt cloth", run.tag), 0.25)))
    if rolled:                          # the padding runs on along the inner sides of the arms
        for name in arms:
            side = -1 if name == "arm left" else 1
            x, y0, y1 = (run.backs[0][0] if side < 0 else run.backs[-1][1]), -s.depth / 2 + 0.035, _back_foot(v, s) - 0.030
            low, high = s.seat - 0.03, s.arm - 0.8 * s.roll
            rows = rows_of(high - low, True)
            step = ((y1 - y0) / max(2, round((y1 - y0) / 0.18)), column(high - low, rows))
            parts.append(Quilt(f"quilt {name}", "body", (x + side * 0.008, (y0 + y1) / 2, (low + high) / 2), (0.0, -side, 0.0), Z, bowed(y1 - y0, high - low, 0.02),
                               0.012, (rests(name, PRESS), beside("back", PRESS), beside("quilt", PRESS)), pitch=step, rows=rows, deep=0.026,
                               folds=folds(seeded("arm quilt cloth", run.tag, name), 0.2)))
    if v.back == "wing":
        for name, side in (("wing left", -1), ("wing right", 1)):
            t = math.tan(s.lean)
            foot_z, head, y = s.arm - 0.07, s.height - 0.045, _back_foot(v, s)

            def line(h: float) -> float:
                return y + (h - z) * t
            wing = 0.15 + 0.06 * shape_share
            corners = ((line(foot_z) - wing, foot_z), (line(foot_z) + 0.05, foot_z), (line(head) + 0.05, head), (line(head) - 0.62 * wing, head - 0.01),
                       (line(head) - 1.15 * wing, head - 0.14))
            mid = (line((foot_z + head) / 2) - 0.03, (foot_z + head) / 2)
            shape = about(rounded(corners, (0.02, 0.02, 0.02, 0.07, 0.11), 0.05), mid)
            x = (run.backs[-1][1] - 0.012) if side > 0 else run.backs[0][0] + 0.012 - 0.052
            parts.append(Soft(name, "body", (x, *mid), Y, Z, shape, 0.052, (rests("back", SEWN), beside(f"arm {name[5:]}", SEWN)), edge=0.014,
                              crown=(0.010, 0.010), folds=folds(seeded("wing cloth", name), 0.6, 0.1), piped=("under", "top") if piped else (),
                              filled=60.0))
    return parts


def rows_of(tall: float, chesterfield: bool) -> int:
    """How many rows of buttons a tufted panel has by its height: they stand closer on a Chesterfield."""
    return min(3, max(1, round(tall / (0.105 if chesterfield else 0.20))))


def column(tall: float, rows: int) -> float:
    """From a button to the next one over it, two rows up."""
    return 0.96 * tall if rows == 1 else 2 * tall / (rows + 0.3)


def _seats(v: SoftVariants, s: SoftSizes, seeded: Streams, run: Run, walls: list[str], piped: bool) -> list[Shape]:
    y0, y1 = -s.depth / 2, _back_foot(v, s) - (0.026 if v.back in ("tufted", "channelled") else -0.002)
    deck, out = s.seat - s.cushion, []
    count = len(run.seats)
    for k, (a, b) in enumerate(run.seats):
        wide, deep = b - a - 0.003, y1 - y0
        shape = bowed(wide, deep, 0.035, (-0.004, 0.0))
        held = [(0.0, 1.0)]
        held += [(-1.0, 0.0)] if k or run.arms[0] != "none" else []
        held += [(1.0, 0.0)] if k < count - 1 or run.arms[1] != "none" else []
        loose = v.back == "loose"
        dents = (Dent(0.0, deep / 2 - 0.5 * s.loose, 2.0 * wide, 0.6 * s.loose, 0.016),) if loose else ()
        name = f"cushion {k}"
        joins = (rests("base", PRESS), *(beside(n, PRESS) for n in walls), *((beside(f"cushion {k - 1}", PRESS),) if k else ()))
        out.append(Soft(name, "cushion", ((a + b) / 2, (y0 + y1) / 2, deck - 0.002), X, Y, shape, 0.7 * s.cushion, joins, edge=0.009,
                        crown=(0.0, 0.3 * s.cushion + 0.002), full=0.013, pressed=tuple(held), blind=("under",), dents=dents,
                        folds=folds(seeded("cushion cloth", run.tag, k), 1.0, min(wide, deep) / 2), piped=("top",) if piped else (), grid=squared(shape)))
    return out


def _loose(v: SoftVariants, s: SoftSizes, seeded: Streams, run: Run, walls: list[str], seats: list[str], piped: bool) -> list[Shape]:
    """The back's cushions: each stands on the seat and leans on the back."""
    up, behind = _ways(s)
    size = seeded("back cushions", run.tag)
    over, z = size.draw((0.0, 0.025)), s.seat - s.cushion - SINK
    plane = (0.0, _back_foot(v, s), z)
    thick, rear, crown = (0.014, 0.36 * s.loose, 0.64 * s.loose) if v.pillowy else (0.5 * s.loose, 0.0, 0.5 * s.loose)
    # its foot is on the seat at the middle of its thickness
    start = (s.seat - 0.018 - z + 0.5 * s.loose * -math.sin(s.lean)) / math.cos(s.lean)
    tall = (s.height + over - z) / math.cos(s.lean) - start
    out, count = [], len(run.backs)
    for k, (a, b) in enumerate(run.backs):
        shape = bowed(b - a - 0.003, tall, 0.045, (0.006, 0.010) if v.pillowy else (-0.004, -0.003))
        at = add(add(plane, scale(up, start + tall / 2)), scale(behind, -rear + (0.012 if rear else 0.0)))
        held = [*([(-1.0, 0.0)] if k or run.arms[0] != "none" else []), *([(1.0, 0.0)] if k < count - 1 or run.arms[1] != "none" else [])]
        joins = (rests("back", PRESS), *(beside(n, PRESS) for n in (*walls, *seats) if n != "back"), *((beside(f"back cushion {k - 1}", PRESS),) if k else ()))
        out.append(Soft(f"back cushion {k}", "cushion", ((a + b) / 2, *at[1:]), X, up, shape, thick, joins, edge=0.006 if v.pillowy else 0.009,
                        crown=(rear, crown), puff=0.5 if v.pillowy else 0.56, full=0.0 if v.pillowy else 0.012, pressed=tuple(held),
                        blind=() if v.pillowy else ("under",), folds=folds(seeded("back cushion cloth", run.tag, k), 1.25, min(b - a, tall) / 2),
                        piped=(("middle",) if v.pillowy else ("top",)) if piped else (), grid=squared(shape)))
    return out


def _stand(v: SoftVariants, s: SoftSizes, run: Run, parts: list[Shape], front: float, rear: float) -> list[Shape]:
    """Legs, a plinth, or legs behind a skirt."""
    bodies = [p for p in parts if p.role == "body" and p.box[0][2] < s.legs + 0.05]
    arms = {p.name: p for p in bodies if p.name.startswith("arm")}
    (a, b), wide = run.base, s.arm_wide
    out_l, out_r = (a - wide + 0.02 if "arm left" in arms else a), (b + wide - 0.02 if "arm right" in arms else b)
    if v.base == "plinth":
        inset = 0.045
        shape = rounded(((out_l + inset, front + inset), (out_r - inset, front + inset), (out_r - inset, rear - inset), (out_l + inset, rear - inset)),
                        (0.012,) * 4, 0.5)
        middle = (out_l + out_r) / 2
        across = (front + rear) / 2
        return [_plinth(about(shape, (middle, across)), (middle, across), s.legs, (rests("base", 0.02), *(beside(n, 0.02) for n in arms)))]
    legs: list[Shape] = []
    kind = v.base
    t = 0.05 if kind == "skirt" else s.leg
    lean = 0.35 * s.legs if kind in ("round", "tapered") else 0.0
    xs = [("left", out_l + (wide / 2 if "arm left" in arms else 0.065), "arm left" if "arm left" in arms else "base", -1),
          ("right", out_r - (wide / 2 if "arm right" in arms else 0.065), "arm right" if "arm right" in arms else "base", 1)]
    if out_r - out_l > 1.5:
        xs.append(("middle", (out_l + out_r) / 2, "base", 0))
    for name, x, holder, way in xs:
        if name == run.sewn:
            continue
        for end, y, back in (("front", front + 0.065, -1), ("rear", rear - 0.065, 1)):
            splay = lean if name != "middle" else 0.0
            joins = (sunk(holder, LAST), *((beside("base", 0.06),) if holder != "base" else ()))
            foot = (x + 0.45 * way * splay, y + 0.35 * back * splay, 0.0)
            legs.append(leg(f"leg {end} {name}", foot, (x, y, s.legs + 0.03), t, SHAPE[kind], joins, kind not in ("round", "bun", "rod")))
    if kind != "skirt":
        return legs
    return [*legs, _skirt(s, (out_l, front, out_r, rear), [p.name for p in (*parts, *legs) if p.role != "cushion"])]


def _plinth(shape: tuple[Vec2, ...], at: Vec2, legs: float, joins: tuple) -> Soft:
    """A hollow box of boards under the body."""
    return Soft("plinth", "frame", (*at, 0.0), X, Y, shape, legs + 0.007, joins, edge=0.0035, blind=("under", "top"), filled=90.0)


def _skirt(s: SoftSizes, box: tuple[float, float, float, float], near: list[str]) -> Wrap:
    """A sheet of cloth round the foot of the body, down to a finger over the floor, in shallow pleats."""
    x0, y0, x1, y1 = box
    corners = ((x0, y0), (x1, y0), (x1, y1), (x0, y1))
    line: list[Vec2] = []
    for k, (p, q) in enumerate(zip(corners, (*corners[1:], corners[0]))):
        length = math.dist(p, q)
        way = ((q[0] - p[0]) / length, (q[1] - p[1]) / length)
        pleats = max(2, round(length / 0.22))
        n = 6 * pleats
        for i in range(n):
            t = i / n
            fold = abs(math.cos(math.pi * pleats * t)) ** 6            # a pleat is a narrow fold that goes in
            off = 0.009 - 0.0075 * fold
            along = length * t
            if i == 0:                      # round the corner
                before = corners[k - 1]
                size = math.dist(before, p)
                back = ((p[0] - before[0]) / size, (p[1] - before[1]) / size)
                line.append((p[0] + 0.006 * (way[1] + back[1]), p[1] - 0.006 * (way[0] + back[0])))
                continue
            line.append((p[0] + way[0] * along + way[1] * off, p[1] + way[1] * along - way[0] * off))
    return Wrap("skirt", "body", tuple(line), 0.012, (s.legs + 0.03,) * len(line), 0.006, round=False, closed=True,
                joins=(rests("base", PRESS), *(beside(n, PRESS) for n in near if n != "base")), filled=200.0)


# ---------- a tub -------------------------------------------------------------------

def tub(v: SoftVariants, s: SoftSizes, seeded: Streams) -> Made:
    """One shell from arm to arm round the back, a base in it, and a cushion."""
    size = seeded("tub")
    level, squarish = size.draw((0.0, 1.0)), size.draw((2.0, 2.7))
    inner, deck, y0 = s.share / 2, s.seat - s.cushion, -s.depth / 2
    r = s.thick / 2
    piped = v.piping != "none"
    channels = v.back == "channelled"
    front, rear = y0 + 0.02, s.depth / 2 + r + (0.02 if channels else 0.0)
    a, deep = inner + r + (0.02 if channels else 0.0), 0.60 * s.depth
    centre = rear - deep
    # from the front of the right arm round the back to that of the left one
    turn = [math.pi * k / 28 for k in range(29)]
    straight = max(2, round((centre - front) / 0.06))
    line = [(a, front + (centre - front) * k / straight) for k in range(straight)]
    line += [(a * math.copysign(abs(math.cos(t)) ** (2 / squarish), math.cos(t)), centre + deep * abs(math.sin(t)) ** (2 / squarish)) for t in turn]
    line += [(-x, y) for x, y in line[:straight][::-1]]
    line = _evenly(line, 6 * round(_length(line) / 0.115) if channels else round(_length(line) / 0.05))
    # as high as the arms at the front and as the back behind; or level all round
    arm = s.arm + (s.height - s.arm) * (0.7 if level > 0.7 else 0.0)

    def top(y: float) -> float:
        t = min(1.0, max(0.0, (y - front - 0.12) / (rear - front - 0.12)))
        return arm + (s.height - arm) * t * t * (3 - 2 * t)
    flutes = tuple(0.032 * abs(math.sin(math.pi * k / 6)) ** 0.55 for k in range(len(line))) if channels else ()
    rake = math.tan(s.lean)
    shell = Wrap("shell", "body", tuple(line), s.legs, tuple(top(y) for _, y in line), s.thick, joins=(rests("base", SEWN),), rake=rake,
                 full=0.008, flutes=flutes)
    room = 0.034 if channels else 0.0
    out = _inside(line, r - 0.02)
    middle = (0.0, (front + rear) / 2 - 0.04)
    shape = about((*_front(out, 0.0), *out), middle)
    base = Soft("base", "body", (*middle, s.legs), X, Y, shape, deck - s.legs, (), edge=0.012, blind=("under", "top"), filled=BASE_FILLED,
                folds=folds(seeded("base cloth", ""), 0.2))
    # the shell leans out, so there is more room at the cushion's height
    lift = rake * (deck - s.legs)
    cover = _inside(line, r + room - lift - 0.006)
    cover = about((*_front(cover, y0 - front), *cover), middle)
    cushion = Soft("cushion 0", "cushion", (*middle, deck - 0.002), X, Y, cover, 0.7 * s.cushion, (rests("base", PRESS), beside("shell", PRESS)), edge=0.009,
                   crown=(0.0, 0.3 * s.cushion + 0.002), full=0.012, pressed=((1.0, 0.0), (0.0, 1.0), (-1.0, 0.0)), blind=("under",),
                   folds=folds(seeded("cushion cloth", "", 0), 0.8, s.share / 2),
                   piped=("top",) if piped else ())
    parts: list[Shape] = [base, shell, cushion]
    x, y = 0.45 * a, centre + 0.63 * deep
    if v.base == "plinth":
        round_ = tuple((0.80 * u, 0.80 * w) for u, w in shape)
        parts.append(_plinth(round_, middle, s.legs, (rests("base", 0.02), beside("shell", 0.02))))
    else:
        splay = 0.3 * s.legs if v.base in ("round", "tapered") else 0.0
        for name, (u, w), k in (("leg front left", (-0.78 * a, front + 0.06), -1), ("leg front right", (0.78 * a, front + 0.06), -1),
                                ("leg rear left", (-x, y), 1), ("leg rear right", (x, y), 1)):
            foot = (u + math.copysign(0.5 * splay, u), w + 0.5 * k * splay, 0.0)
            parts.append(leg(name, foot, (u, w, s.legs + 0.03), s.leg, SHAPE[v.base], (sunk("base", LAST), beside("shell", 0.04)), v.base not in ("round", "bun", "rod")))
    face = rear - r - room + rake * (deck - s.legs)
    return Made(tuple(parts), (Place((0.0, 0.0)),), (Lean(0.0, (face - 0.004, deck), s.lean, s.height),), 2 * inner)


def _length(line: list[Vec2]) -> float:
    return sum(math.dist(p, q) for p, q in zip(line, line[1:]))


def _evenly(line: list[Vec2], count: int) -> list[Vec2]:
    """The same line with its points as far apart from each other."""
    step, out, walk, k = _length(line) / count, [line[0]], 0.0, 0
    for i in range(1, count):
        while walk + math.dist(line[k], line[k + 1]) < i * step:
            walk += math.dist(line[k], line[k + 1])
            k += 1
        t = (i * step - walk) / math.dist(line[k], line[k + 1])
        out.append((line[k][0] + (line[k + 1][0] - line[k][0]) * t, line[k][1] + (line[k + 1][1] - line[k][1]) * t))
    return [*out, line[-1]]


def _inside(line: list[Vec2], by: float) -> list[Vec2]:
    """A shell's line drawn in by a distance, every other point of it."""
    out = []
    for k in range(0, len(line), 1 if len(line) < 50 else 2):
        a, b = line[max(0, k - 1)], line[min(len(line) - 1, k + 1)]
        size = math.dist(a, b)
        out.append((line[k][0] - by * (b[1] - a[1]) / size, line[k][1] - by * (a[0] - b[0]) / size))
    if math.dist(out[-1], (-out[0][0], out[0][1])) > 1e-6:
        out.append((-out[0][0], out[0][1]))
    return out


def _front(line: list[Vec2], on: float) -> list[Vec2]:
    """The points of a straight front between the two ends of a line, from the left one, `on` further back than they are."""
    (x, y), n = line[0], 8
    return [(-x + 2 * x * k / n, y + on) for k in range(1 if not on else 0, n if not on else n + 1)]
