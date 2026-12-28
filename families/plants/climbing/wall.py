"""The wall a climber grows on, which is no part of the asset. Pure Python.

Metres; x runs along the wall from its middle, z up from its foot, and the wall's plane is y = 0 with the open air towards -Y, as
on the front of a building: an opening is (x0, z0, x1, z1), the `u0`, `z0`, `u1` and `z1` of one in a building's sidecar. A ledge
is what stands out of the wall and is grown over (a string course, a pier): the same four, and how far out it stands.
"""
import functools
import math
from collections.abc import Mapping
from dataclasses import dataclass
from itertools import pairwise

from core.mesh import Vec3, lerp
from core.streams import Streams

Rect = tuple[float, float, float, float]        # x0, z0, x1, z1
Ledge = tuple[float, float, float, float, float]        # and how far it stands out

WIDTHS, HEIGHTS, MOST_OPENINGS = (1.0, 8.0), (2.0, 15.0), 60
COVERS = (0.05, 0.95)
CLEAR = 0.05            # the middle of a stem stays this far from an opening and from the wall's edges, m
OVERHANG = 0.04         # and a leaf hangs over either by so much at most, m
FOOT = 0.16             # the least width of wall that a root needs between two openings that reach the ground, m
LEAST = 0.1             # the width and the height of an opening, m
GROUNDED = 0.6          # under an opening that starts lower than this a stem has no room to rise and go round it, m
LOW = 0.18              # no place of a growth is lower, m
ROOM = 0.15             # a root has at least so much wall to grow over from where it stands, m2
OUT = (0.0, 0.3)        # a ledge stands out more than the one, and the other at most, m
HUG = 0.003             # from a stem to the side of a ledge it is going over, m
RAMP = (0.03, 1.0)      # it leaves the wall for a ledge over at least so many metres, and over this share of what that stands out
# of a building's fittings (its sidecar), what is grown over; any other is kept free
GROWN_OVER = ("course", "water_table", "pier")
AIR = 0.05              # between what is kept free of a building and the opening that a climber's wall has for it, m: over OVERHANG


@dataclass(frozen=True)
class Wall:
    width: float
    height: float
    openings: tuple[Rect, ...] = ()
    ledges: tuple[Ledge, ...] = ()

    def problem(self) -> str | None:
        """Why nothing can be grown on it."""
        for name, size, (lo, hi) in (("width", self.width, WIDTHS), ("height", self.height, HEIGHTS)):
            if not lo <= size <= hi:
                return f"a wall's {name} is {lo:g} to {hi:g} m, not {size}"
        if len(self.openings) > MOST_OPENINGS:
            return f"a wall has {MOST_OPENINGS} openings at most, not {len(self.openings)}"
        for box in self.openings:
            if len(box) != 4 or not (box[2] - box[0] >= LEAST and box[3] - box[1] >= LEAST):
                return f"an opening is x0,z0,x1,z1, {LEAST} m wide and high or more, not {box}"
        for box in self.ledges:
            if len(box) != 5 or not (box[0] < box[2] and box[1] < box[3] and OUT[0] < box[4] <= OUT[1]):
                return f"a ledge is x0,z0,x1,z1,out, and stands out {OUT[1]} m at the most, not {box}"
        for name, boxes in (("opening", self.openings), ("ledge", self.ledges)):
            for box in boxes:
                if not (box[0] < self.width / 2 and box[2] > -self.width / 2 and box[1] < self.height and box[3] > 0.0):
                    return f"the {name} {_said(box)} is not on the wall, which is {self.width:g} by {self.height:g} m with x = 0 in its middle"
        if self.feet():
            return None
        low = [box for box in self.openings if box[1] < GROUNDED] or self.openings
        if not low:
            return "its ledges leave no place at the ground for a climber to root by"
        return (f"the opening {_said(max(low, key=lambda box: box[2] - box[0]))} leaves no wall at the ground for a climber to root by: "
                f"it needs {FOOT} m beside those that start under {GROUNDED} m, and a way up from there")

    def feet(self) -> tuple[tuple[float, float], ...]:
        """The pieces of the wall's foot where a root has room, from x to x, and wall to grow over from there."""
        return _feet(self)

    @property
    def most(self) -> float:
        """How far its ledges stand out at the most, m."""
        return max((ledge[4] for ledge in self.ledges), default=0.0)

    def under(self, box: Rect) -> float:
        """How far out the wall is, at the most, behind what fills `box`, m."""
        x0, z0, x1, z1 = box
        return max((out for a, b, c, d, out in self.ledges if x0 < c and a < x1 and z0 < d and b < z1), default=0.0)

    def surface(self, x: float, z: float, r: float) -> float:
        """How far out the wall is for a stem of the radius `r` that goes over its ledges and down again beside them, m."""
        most = 0.0
        for a, b, c, d, out in self.ledges:
            off = max(a - x, x - c, b - z, z - d) - r - HUG
            ramp = max(RAMP[0], RAMP[1] * out)
            if off < ramp:
                most = max(most, out * min(1.0, 1.0 - off / ramp))
        return most

    def bends(self, p: Vec3, q: Vec3, r: float) -> list[float]:
        """Where between two points of a stem, as shares of the way, `surface` may bend."""
        found = []
        for a, b, c, d, out in self.ledges:
            far = r + HUG + max(RAMP[0], RAMP[1] * out)
            if (min(p[0], q[0]) > c + far or max(p[0], q[0]) < a - far or min(p[2], q[2]) > d + far or max(p[2], q[2]) < b - far):
                continue
            # how far off each of its four sides both points are
            sides = ((a - p[0], a - q[0]), (p[0] - c, q[0] - c), (b - p[2], b - q[2]), (p[2] - d, q[2] - d))
            lines = [(one - at, two - at) for one, two in sides for at in (r + HUG, far)]
            lines += [(m[0] - n[0], m[1] - n[1]) for m in sides[:2] for n in sides[2:]]
            found += [one / (one - two) for one, two in lines if one * two < 0.0]
        near = 0.0005 / math.dist(p, q)
        out = [0.0]
        for t in sorted(found):
            if out[-1] + near < t < 1.0 - near:
                out.append(t)
        return out[1:]

    def sunk(self, p: Vec3, q: Vec3, r: float, end: float) -> float:
        """How far a piece of a stem, of the radius `r` at p and `end` at q, goes into the wall or a ledge at the most, m; negative where it is off them."""
        most = max(p[1] + r, q[1] + end)
        for a, b, c, d, out in self.ledges:
            first, last = _within(p[::2], q[::2], (a - r, b - r, c + r, d + r))
            if first < last:
                most = max(most, *(lerp(p, q, t)[1] + r + t * (end - r) + out for t in (first, last)))
        return most

    def free(self, x: float, z: float, clear: float = CLEAR) -> bool:
        """Whether a place is on the wall and `clear` of its edges and openings."""
        return (abs(x) <= self.width / 2 - clear and z <= self.height - clear
                and not any(x0 - clear < x < x1 + clear and z0 - clear < z < z1 + clear for x0, z0, x1, z1 in self.openings))

    def passes(self, a: tuple[float, float], b: tuple[float, float], clear: float = CLEAR) -> bool:
        """Whether a straight stem from one free place to another stays clear of every opening."""
        for x0, z0, x1, z1 in self.openings:
            first, last = _within(a, b, (x0 - clear, z0 - clear, x1 + clear, z1 + clear))
            if last - first > 1e-9:
                return False
        return True

    def over(self, box: Rect) -> float:
        """How far what fills `box` hangs over an opening or the wall's edge at the most, m; 0 where it does not."""
        x0, z0, x1, z1 = box
        most = max(0.0, x1 - self.width / 2, -self.width / 2 - x0, z1 - self.height)
        for a, b, c, d in self.openings:
            most = max(most, min(x1 - a, c - x0, z1 - b, d - z0))
        return most


def _said(box: tuple[float, ...]) -> str:
    return ",".join(f"{x:g}" for x in box)


def _within(p: tuple[float, float], q: tuple[float, float], box: Rect) -> tuple[float, float]:
    """The part of the way from p to q that is inside a box, from share to share; the first is the greater where none is."""
    first, last = 0.0, 1.0
    for a, b, lo, hi in ((p[0], q[0], box[0], box[2]), (p[1], q[1], box[1], box[3])):
        if a == b:
            if not lo < a < hi:
                return 1.0, 0.0
            continue
        s, t = (lo - a) / (b - a), (hi - a) / (b - a)
        first, last = max(first, min(s, t)), min(last, max(s, t))
    return first, last


@functools.lru_cache(maxsize=64)
def _feet(wall: Wall) -> tuple[tuple[float, float], ...]:
    half = wall.width / 2
    # a root is not under a low opening, nor on the side of a ledge that is on the ground
    shut = [(x0 - CLEAR, x1 + CLEAR) for x0, z0, x1, _ in wall.openings if z0 < GROUNDED]
    shut += [(x - CLEAR, x + CLEAR) for x0, z0, x1, *_ in wall.ledges if z0 < LOW for x in (x0, x1)]
    left, out = -half + CLEAR, []
    for x0, x1 in (*sorted(box for box in shut if box[1] > -half and box[0] < half), (half - CLEAR, half)):
        if min(x0, half - CLEAR) - left >= FOOT - 2 * CLEAR - 1e-9:
            out.append((left, min(x0, half - CLEAR)))
        left = max(left, x1)
    return tuple(foot for foot in out if _reach(wall, foot) >= ROOM)


def _reach(wall: Wall, foot: tuple[float, float]) -> float:
    """The wall that a growth can get to from a piece of its foot, m2: the cells between the edges of its openings, one after another."""
    half, top = wall.width / 2 - CLEAR, wall.height - CLEAR
    boxes = [(x0 - CLEAR, z0 - CLEAR, x1 + CLEAR, z1 + CLEAR) for x0, z0, x1, z1 in wall.openings]
    xs = sorted({-half, half, *foot, *(min(half, max(-half, x)) for box in boxes for x in box[::2])})
    zs = sorted({LOW, top, *(min(top, max(LOW, z)) for box in boxes for z in box[1::2])})
    wide, high = [(a, b) for a, b in pairwise(xs) if b - a > 1e-6], [(a, b) for a, b in pairwise(zs) if b - a > 1e-6]

    def free(i: int, j: int) -> bool:
        x, z = sum(wide[i]) / 2, sum(high[j]) / 2
        return not any(x0 < x < x1 and z0 < z < z1 for x0, z0, x1, z1 in boxes)
    queue = [(i, 0) for i, (a, b) in enumerate(wide) if foot[0] <= (a + b) / 2 <= foot[1] and free(i, 0)]
    seen, area = set(queue), 0.0
    while queue and area < ROOM:
        i, j = queue.pop()
        area += (wide[i][1] - wide[i][0]) * (high[j][1] - high[j][0])
        for m, n in ((i - 1, j), (i + 1, j), (i, j - 1), (i, j + 1)):
            if 0 <= m < len(wide) and 0 <= n < len(high) and (m, n) not in seen and free(m, n):
                seen.add((m, n))
                queue.append((m, n))
    return area


def draw_wall(seeded: Streams, climbs: float) -> Wall:
    """A likely wall: one to three storeys of a house or a yard, with none to four windows and perhaps a door, in line."""
    dice = seeded("wall")
    storeys = seeded("storeys").pick((1, 1, 2, 2, 3) if climbs > 9.0 else (1, 1, 2, 2))
    storey, columns = dice.draw((2.9, 3.5)), seeded("columns").pick((1, 2, 2, 3))
    width = max(1.9 * columns, dice.draw((2.4, 4.2)) * (1.0 + 0.32 * (columns - 1)))
    height = round(storeys * storey + dice.draw((0.0, 0.7)), 2)
    wide, tall, sill = dice.draw((0.85, 1.15)), dice.draw((1.4, 1.95)), dice.draw((0.7, 0.95))
    bay, places = width / columns, [(c, s) for s in range(storeys) for c in range(columns)]
    middles = [(c + 0.5) * bay - width / 2 for c in range(columns)]
    door = seeded("door").pick((None, None, *range(columns)))
    openings = []
    if door is not None:
        openings.append((middles[door] - 0.52, 0.0, middles[door] + 0.52, 2.15))
        places.remove((door, 0))
    windows = min(len(places), seeded("how many windows").pick((0, 1, 2, 2, 3, 4)))
    order = sorted(places, key=lambda place: seeded("window", *place).share())
    openings += [(middles[c] - wide / 2, s * storey + sill, middles[c] + wide / 2, s * storey + sill + tall) for c, s in sorted(order[:windows])]
    return Wall(round(width, 2), height, tuple(tuple(round(x, 3) for x in box) for box in openings))


def wall_of(building: Mapping, face: str = "front", height: float | None = None) -> Wall:
    """The wall of a row building's sidecar on one of its faces, up to `height` or to where its cornice begins; its middle, where it
    is larger than a wall can be. Its openings are those of the face and its `fittings`, AIR round each; the string courses and piers
    among them are its ledges. Raises ValueError for a face that nothing can climb."""
    name = f"the {face} of this {building['kind']}"
    if building.get("fittings") is None:
        raise ValueError(f"nothing can climb {name}: a tower steps back and stands on columns, so it has no flat wall from the ground up")
    turn = -1.0 if face in ("back", "left") else 1.0        # seen from outside, those run the other way along the building's axis

    def seen(box: Mapping) -> Rect:
        a, b = sorted((turn * box["u0"], turn * box["u1"]))
        return a, box["z0"], b, box["z1"]
    top = building["tiers"][-1]["hi"]
    half = min(top[0 if face in ("front", "back") else 1], WIDTHS[1] / 2)
    top = min(math.inf if height is None else height, top[2] - AIR, HEIGHTS[1])
    kept = [seen(o) for o in building["openings"] if o["face"] == face]
    ledges = []
    for fitting in building["fittings"]:
        if fitting["face"] != face:
            continue
        box = seen(fitting)
        if fitting["kind"] in GROWN_OVER:
            ledges.append((*box, fitting["out"]))
            continue
        # the sill and the head of a window are one with it
        own = next((k for k, o in enumerate(kept) if fitting["kind"] == "dressing" and _touch(o, box)), None)
        if own is None:
            kept.append(box)
        else:
            kept[own] = _round(kept[own], box)
    openings: list[Rect] = []
    for a, b, c, d in sorted(kept, key=lambda box: (box[0] - box[2]) * (box[3] - box[1])):       # the largest first
        box = (a - AIR, max(0.0, b - AIR), c + AIR, d + AIR)
        if not any(o[0] <= box[0] and o[1] <= box[1] and box[2] <= o[2] and box[3] <= o[3] for o in openings):
            openings.append(box)

    def on(boxes: list) -> tuple:
        return tuple(tuple(round(x, 4) for x in box) for box in sorted(boxes) if box[1] < top and box[0] < half and box[2] > -half)
    wall = Wall(round(2 * half, 4), round(top, 4), on(openings), on(ledges))
    problem = wall.problem()
    if problem:
        raise ValueError(f"nothing can climb {name}: {problem}")
    return wall


def _touch(one: Rect, two: Rect) -> bool:
    return one[0] <= two[2] and two[0] <= one[2] and one[1] <= two[3] + 1e-3 and two[1] <= one[3] + 1e-3


def _round(one: Rect, two: Rect) -> Rect:
    return min(one[0], two[0]), min(one[1], two[1]), max(one[2], two[2]), max(one[3], two[3])
