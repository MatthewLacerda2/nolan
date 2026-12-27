"""A park bench: long slats on supports, two or three of them, of cast iron, of concrete or of bent steel strap."""
import math
from dataclasses import replace

from core.furniture.lines import at_height, bent, curved, rounded
from core.furniture.parts import FIRST, LAST, Bar, Shape, Slab, rests, sunk
from core.mesh import Vec3, add, cross, lerp, norm, scale, sub
from core.streams import Streams

from ..structure import Sizes, Variants

BITE = 0.0015           # how far a slat is let into what it lies on, m
FAR = 0.45              # how long a post may go down into a block, m
ACROSS: Vec3 = (1.0, 0.0, 0.0)


def park(v: Variants, s: Sizes, seeded: Streams) -> list[Shape]:
    size = seeded("park")
    thick, dip = size.draw((0.024, 0.034)), size.draw((0.008, 0.024))       # of a slat; and how much the seat falls to the rear
    y0, y1 = -s.depth / 2, s.depth / 2
    front, corner = (0.0, y0, s.seat - thick), (0.0, y1, s.seat - thick - dip)
    lean = (0.0, math.sin(s.lean), math.cos(s.lean))
    long = (s.height - corner[2]) / math.cos(s.lean)
    top = add(corner, scale(lean, long))
    backed = v.back != "none"
    make = {"cast": _cast, "strap": _strap, "concrete": _concrete}[v.legs]
    in_from_end = size.draw((0.10, 0.17)) if v.persons > 2 else size.draw((0.05, 0.12))
    if v.legs == "strap":
        in_from_end = 0.04
    elif v.arms:                        # who sits there has the room between them
        in_from_end = size.draw((0.04, 0.075))
    # an iron support shows in front of the slats, where its arm comes down
    start = {"cast": 0.052, "strap": 0.032}.get(v.legs, 0.006)
    at = s.width / 2 - in_from_end
    three = s.width > 1.45
    places = (("left", -at), *((("middle", 0.0),) if three else ()), ("right", at))
    divided = v.persons % 2 == 0 and seeded("middle arm").chance(0.5)       # as many sit on either side of it
    parts: list[Shape] = []
    shape = seeded("support")
    form = tuple(shape.share() for _ in range(6))
    for side, x in places:
        made = make(v, s, form, side, x, (front, corner, top), v.arms and (side != "middle" or divided))
        parts += [replace(p, solid=v.legs != "concrete") for p in made]         # cast iron, or a thick flat bar
    some = seeded("slats")
    gap, broad = some.draw((0.010, 0.022)), some.draw((0.085, 0.125) if v.legs == "concrete" else (0.045, 0.085))
    parts += _slats("seat slat", "seat", s, front, corner, [(start, s.depth - 0.050)], gap, broad, thick,
                    [f"side {n}" for n, _ in places])
    if backed:
        # from over the seat to a little under the top
        start = 0.13 if v.legs != "concrete" else 0.17
        rooms = [(start, long - 0.012)]
        if v.arms:                      # they come out of the iron behind, between two slats
            arm = (s.seat + s.arm - 0.0125 - corner[2]) / math.cos(s.lean)
            rooms = [(start, arm - 0.022), (arm + 0.040, long - 0.012)]
        on = "post" if v.legs == "concrete" else "side"
        parts += _slats("slat", "back", s, corner, top, rooms, gap, broad, 0.9 * thick, [f"{on} {n}" for n, _ in places])
    return parts


def _slats(name: str, role: str, s: Sizes, a: Vec3, b: Vec3, rooms: list[tuple[float, float]], gap: float, broad: float,
           thick: float, on: list[str]) -> list[Shape]:
    """Boards from end to end whose undersides lie on the line from a to b, as many as fill each room, two distances
    along it; each about as `broad` as asked."""
    way = norm(sub(b, a))
    face = norm(cross(ACROSS, way))                 # to who sits on it
    rows = []
    for low, high in rooms:
        count = max(1, round((high - low + gap) / (broad + gap)))
        wide = (high - low - gap * (count - 1)) / count
        rows += [(low + wide / 2 + k * (wide + gap), wide) for k in range(count) if wide > 0.025]
    out = []
    for k, (at, wide) in enumerate(rows):
        spot = add(a, add(scale(way, at), scale(face, thick / 2 - BITE)))
        path = tuple((x, spot[1], spot[2]) for x in (-s.width / 2, s.width / 2))
        out.append(Bar(f"{name} {k}", role, path, wide, thick, face, tuple(rests(n, 0.004) for n in on), False,
                       eased=(FIRST, LAST), edge=0.005))
    return out


def _inner(line: tuple[Vec3, Vec3, Vec3], deep: float) -> tuple[Vec3, Vec3, Vec3]:
    """The middle line of a bar whose face runs along front, corner and top."""
    front, corner, top = line
    seat, back = (norm(cross(ACROSS, norm(sub(q, p)))) for p, q in ((front, corner), (corner, top)))
    # where the two sides meet, once each is moved in
    a, b = add(front, scale(seat, -deep / 2)), add(top, scale(back, -deep / 2))
    u, w = norm(sub(corner, front)), norm(sub(corner, top))
    d = sub(b, a)
    turn = u[1] * w[2] - u[2] * w[1]
    t = (d[1] * w[2] - d[2] * w[1]) / turn
    return a, add(a, scale(u, t)), b


def _moved(points, x: float) -> tuple[Vec3, ...]:
    return tuple((x, y, z) for _, y, z in points)


def _at_depth(path: tuple[Vec3, ...], y: float) -> Vec3:
    """Where a line first passes a y."""
    for p, q in zip(path, path[1:]):
        if min(p[1], q[1]) <= y <= max(p[1], q[1]) and p[1] != q[1]:
            return lerp(p, q, (y - p[1]) / (q[1] - p[1]))
    raise ValueError(f"the line from {path[0]} to {path[-1]} does not pass y = {y}")


def _cast(v: Variants, s: Sizes, form: tuple, side: str, x: float, line: tuple, arm: bool) -> list[Shape]:
    """One bar for the back, the seat and the front leg, a rear leg that curves out of it, and an arm that rolls over."""
    deep, thin = s.leg, 0.80 * s.leg
    a, corner, top = _inner(line, deep)
    front = (0.0, a[1] + 0.35 * deep, a[2])
    knee = (0.0, front[1] - 0.02 + 0.05 * form[0], 0.45 * s.seat)
    foot = (0.0, front[1] - 0.05 * form[1], 0.0)
    path = bent(_moved((foot, knee, front, corner, top), x), 0.055, 7)
    parts: list[Shape] = [Bar(f"side {side}", "frame", path, deep, thin, ACROSS, (), False, level=(FIRST,), eased=(LAST,), edge=0.006)]
    start = add(front, scale(sub(corner, front), 0.66 + 0.1 * form[2]))
    rear = corner[1] + 0.02 + 0.03 * form[3]
    bow = curved(_moved((start, (0.0, start[1] + 0.05, 0.62 * s.seat), (0.0, rear - 0.035, 0.24 * s.seat), (0.0, rear, 0.0)), x), 5)
    parts.append(Bar(f"rear leg {side}", "frame", bow, 0.86 * deep, 0.9 * thin, ACROSS, (sunk(f"side {side}", FIRST, 0.12),), False,
                     level=(LAST,), edge=0.006))
    low = 0.16 * s.seat + 0.05 * form[4]
    ties = tuple(at_height(p, low) for p in (path, bow))
    parts.append(Bar(f"tie {side}", "frame", ties, 0.5 * deep, 0.5 * thin, ACROSS,
                     (sunk(f"side {side}", FIRST), sunk(f"rear leg {side}", LAST)), False))
    if arm:
        z = s.seat + s.arm - 0.0125
        root = at_height([p for p in path if p[2] > corner[2]], z + 0.02)
        end = _at_depth(path[::-1], front[1] + 0.020)
        nose = end[1] - 0.045 * form[4]
        path = bent((root, (x, nose, z), (x, nose, (z + s.seat) / 2), end), 0.05 + 0.035 * form[5], 7)
        parts.append(Bar(f"arm {side}", "frame", path, 0.025, 0.85 * thin, ACROSS,
                         (sunk(f"side {side}", FIRST), sunk(f"side {side}", LAST, 0.12)), False, edge=0.006))
    return parts


def _strap(v: Variants, s: Sizes, form: tuple, side: str, x: float, line: tuple, arm: bool) -> list[Shape]:
    """A flat bar bent for the seat and the back, on a hoop of the same that stands on the floor and is the arm too."""
    deep, broad = 0.012, 1.1 * s.leg
    a, corner, top = _inner(line, deep)
    path = bent(_moved((a, corner, top), x), 0.035 + 0.025 * form[0], 8)
    parts: list[Shape] = [Bar(f"side {side}", "frame", path, deep, broad, ACROSS, (), False, eased=(), edge=0.002)]
    ys = a[1] + 0.008 + 0.010 * form[1], corner[1] + 0.02 + 0.03 * form[2]
    end = _at_depth(path, corner[1] - 0.05)
    z = s.seat + s.arm - deep / 2 if arm else None
    rim = deep / 2
    if arm:
        root = at_height([p for p in path if p[2] > corner[2]], z)
        corners = (root, (x, ys[0], z), (x, ys[0] - 0.015, rim), (x, ys[1], rim), end)
    else:
        corners = (_at_depth(path, ys[0]), (x, ys[0] - 0.015, rim), (x, ys[1], rim), end)
    joins = (sunk(f"side {side}", FIRST, 1.5), sunk(f"side {side}", LAST, 1.5))         # its front goes past the seat's edge too
    name = f"arm {side}" if arm else f"leg {side}"          # one strap is both
    parts.append(Bar(name, "frame", bent(corners, 0.035 + 0.03 * form[3], 6), deep, broad, ACROSS, joins, False, edge=0.002))
    return parts


def _concrete(v: Variants, s: Sizes, form: tuple, side: str, x: float, line: tuple, arm: bool) -> list[Shape]:
    """A block, wider at its foot or its head, and a post out of its rear for the back."""
    front, corner, top = line
    thick = 1.9 * s.leg
    fore, aft = front[1] + 0.03 + 0.03 * form[0], corner[1] + (0.05 if v.back != "none" else -0.02)
    foot = ((fore - 0.02 + 0.09 * form[1], aft + 0.02) if v.back != "none"       # who leans on a bench without a back
            else (fore - 0.015 - 0.03 * form[1], aft + 0.015 + 0.03 * form[1]))         # is held by a wider foot
    slope = (corner[2] - front[2]) / (corner[1] - front[1])

    def head(y: float) -> float:
        return front[2] + slope * (y - front[1])
    middle, h = (min(fore, foot[0]) + max(aft, foot[1])) / 2, head(0.0) / 2
    points = [(foot[0], 0.0), (foot[1], 0.0), (aft, head(aft)), (fore, head(fore))]
    outline = rounded([(y - middle, z - h) for y, z in points], (0.014,) * 4)
    parts: list[Shape] = [Slab(f"side {side}", "frame", (x - thick / 2, middle, h), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), outline, thick,
                               (), 0.010)]
    if v.back != "none":
        deep = 0.062
        _, inner, end = _inner(line, deep)
        low = add(inner, scale(sub(inner, end), 0.10 / math.dist(inner, end)))
        path = tuple((x, *p[1:]) for p in (low, end))
        parts.append(Bar(f"post {side}", "frame", path, deep, 0.62 * thick, ACROSS, (sunk(f"side {side}", FIRST, FAR),), False,
                         eased=(LAST,), edge=0.008))
    return parts
