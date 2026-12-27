"""Where the seats round a table stand: as many as there is room for, each as far under the top as its feet go before the
base does, and clear of its neighbours. Pure Python; what a seat takes is a `Sitter` (bases.py).
"""
import math
from collections.abc import Sequence
from dataclasses import dataclass

from core.furniture.lines import reach_at
from core.furniture.parts import Bar, Shape
from core.mesh import Vec2, Vec3, lerp

from .bases import Sitter

TUCK = 0.10             # how far under the edge a seat's front goes where nothing is in its way, m
GAP = 0.006             # between a seat and the base, and between two seats
BESIDE = 0.20           # a seat goes under a top that is there this far to either side of its middle
KNEES = 0.25            # how far in from the edge the knees under a top reach
LAP = 0.20              # and to either side of a place's middle
SHINS = 0.12            # and nothing stands between them so near the edge
ANKLE = 0.13            # higher than their feet go over a plate or an arm on the floor
RING = 9                # samples in a ring of a bar's
WIDEST = 0.80           # between two who sit side by side


@dataclass(frozen=True)
class Place:
    out: Vec2           # the way from the table to who sits there
    along: float        # how far along that side, to its left seen from the seat
    front: float        # how far out the middle of the seat's front edge is
    arms: float         # the same of a seat whose arms do not go under the top: they stop at its edge

    def at(self, front: float) -> Vec2:
        (ox, oy), a = self.out, self.along
        return ox * front - oy * a, oy * front + ox * a

    @property
    def yaw(self) -> float:
        """Degrees that turn a seat made to face -Y so that it faces the table."""
        return round(math.degrees(math.atan2(self.out[1], self.out[0])) - 90.0, 3) % 360.0


class Room:
    """What is in the way of the seats: the base below their height, and the top's outline over it."""

    def __init__(self, parts: Sequence[Shape], outline: Sequence[Vec2], sitter: Sitter) -> None:
        self.outline, self.sitter = outline, sitter
        self.low = [p for part in parts if part.role != "top" for p in part.samples if p[2] < sitter.seat_height[1]]
        self.seen: dict[Vec2, tuple] = {}

    def _turned(self, out: Vec2) -> tuple[list[Vec3], list[Vec2]]:
        """The base's points and the outline as seen from a side: (how far out, how far along, and how high)."""
        if out not in self.seen:
            ox, oy = out
            self.seen[out] = ([(x * ox + y * oy, y * ox - x * oy, z) for x, y, z in self.low],
                              [(x * ox + y * oy, y * ox - x * oy) for x, y in self.outline])
        return self.seen[out]

    def blocked(self, out: Vec2, along: float) -> float:
        """How far out the front of a seat stands at least, for what it has on the floor to clear the base."""
        s, edge = self.sitter, self.edge(out, along)
        least = -9.0
        for w, u, z in self._turned(out)[0]:
            u = abs(u - along)
            if u < LAP and _stops_shins(w, z, edge):
                return math.inf
            if u < s.half + GAP:
                least = max(least, w + (s.middle if u < s.core + GAP else s.sides) + GAP)
        return least

    def edge(self, out: Vec2, along: float) -> float:
        """How far out the top goes at a place."""
        return reach_at(self._turned(out)[1], along)

    def place(self, out: Vec2, along: float, least: float = -9.0) -> Place | None:
        """The seat there, its front at `least` so far out; None where it cannot go under the top."""
        edge = self.edge(out, along)
        front = max(edge - TUCK, least, self.blocked(out, along))
        if front > edge - self.sitter.under or not all(self.edge(out, along + u) for u in (-BESIDE, BESIDE)):
            return None
        widest = max(self.edge(out, along + u * self.sitter.half / 3) for u in range(-3, 4))
        return Place(out, along, front, max(front, widest + self.sitter.arms + GAP))


def _stops_shins(w: float, z: float, edge: float) -> bool:
    """Whether what is so far out and so high stands where the shins of who sits there go: near the edge, and higher
    than their feet are lifted."""
    return w > edge - SHINS and z > ANKLE


def apart(a: Place, b: Place, s: Sitter) -> bool:
    """Whether two seats clear each other: the rectangles round them, square to one of their own sides."""
    def corners(p: Place) -> list[Vec2]:
        return [replace_along(p, u).at(p.front + w) for u in (-s.half - GAP, s.half + GAP) for w in (-s.sides, s.behind)]
    one, two = corners(a), corners(b)
    for ox, oy in (a.out, (-a.out[1], a.out[0]), b.out, (-b.out[1], b.out[0])):
        p, q = ([x * ox + y * oy for x, y in some] for some in (one, two))
        if max(p) <= min(q) + 1e-9 or max(q) <= min(p) + 1e-9:
            return True
    return False


def replace_along(p: Place, by: float) -> Place:
    return Place(p.out, p.along + by, p.front, p.arms)


def seats(parts: Sequence[Shape], outline: Sequence[Vec2], round_: bool, sitter: Sitter, most: int) -> tuple[Place, ...]:
    """The places at a table, the first at its front."""
    room = Room(parts, outline, sitter)
    return _ring(room, most) if round_ else _sides(room, most)


def one_seat(parts: Sequence[Shape], outline: Sequence[Vec2], sitter: Sitter) -> tuple[Place, ...]:
    """The one at the front of a desk: in the middle of the widest stretch that nothing stands in, clear of a return."""
    room, out, half = Room(parts, outline, sitter), (0.0, -1.0), max(x for x, _ in outline)
    need = 2 * (sitter.half + GAP)
    edge = min(room.edge(out, k * half / 10) for k in range(-9, 10))       # of the long top; a return comes further out
    for tuck in (TUCK, TUCK / 2, sitter.under):
        closed = [u for w, u, _ in room._turned(out)[0] if w + sitter.sides + GAP > edge - tuck] + [x for x, y in outline if -y > edge + 1e-6]
        ends = sorted({-half, half, *(max(-half, min(half, u)) for u in closed)})
        wide, middle = max((b - a, (a + b) / 2) for a, b in zip(ends, ends[1:]))
        found = room.place(out, middle) if wide >= need else None
        if found:
            return (found,)
    return ()


def legroom(parts: Sequence[Shape], place: Place, outline: Sequence[Vec2], sitter: Sitter) -> float:
    """How deep it is free under a top for the knees and the shins of who sits at a place."""
    room, top = Room((), outline, sitter), sitter.seat_height[1] + sitter.thigh
    (ox, oy), edge = place.out, room.edge(place.out, place.along)
    there = [x * ox + y * oy for p in parts if p.role != "top" for x, y, z in p.samples if ANKLE < z < top and abs(y * ox - x * oy - place.along) < LAP]
    rear = -room.edge((-ox, -oy), -place.along)
    return edge - max(there, default=rear)


def _ring(room: Room, most: int) -> tuple[Place, ...]:
    s, r = room.sitter, max(x for x, _ in room.outline)
    for n in range(min(most, int(2 * math.pi * r / (2 * s.half))), 1, -1):
        least = (s.half + GAP) / math.tan(math.pi / n) + s.sides + 1e-6 if n > 2 else -9.0
        if least > r - s.under:
            continue
        for shift in (0.0, 0.5, 0.25):      # turned until the base is out of their way
            turns = [2 * math.pi * (k + shift) / n - math.pi / 2 for k in range(n)]
            found = [room.place((round(math.cos(a), 9), round(math.sin(a), 9)), 0.0, least) for a in turns]
            if all(found):
                front = max(p.front for p in found)
                return tuple(Place(p.out, 0.0, front, p.arms) for p in found)
    return ()


def _side(room: Room, out: Vec2, length: float, n: int) -> list[Place] | None:
    """`n` seats at one side, as wide apart as it leaves them."""
    pitch = 2 * (room.sitter.half + GAP) + 1e-6
    for apart_ in (min(WIDEST, length / n), pitch):
        if apart_ >= pitch or n == 1:
            found = [room.place(out, (k - (n - 1) / 2) * apart_) for k in range(n)]
            if all(found):
                return found
    return None


def _sides(room: Room, most: int) -> tuple[Place, ...]:
    """At the two long sides as many as fit, and at the ends whom those leave room for."""
    (w, d), best = (2 * max(c) for c in zip(*room.outline)), []
    front, right, rear, left = (0.0, -1.0), (1.0, 0.0), (0.0, 1.0), (-1.0, 0.0)
    for n in range(int(w / (2 * room.sitter.half)), 0, -1):
        sides = [_side(room, out, w, n) for out in (front, rear)]
        if not all(sides):
            continue
        for m in range(int(d / (2 * room.sitter.half)), -1, -1):
            found = [p for some in sides for p in some]
            ends = [_ends(room, out, d, m, found) for out in (right, left)] if m else [[], []]
            if None not in ends and len(best) < len(found) + 2 * m <= most:
                best = [*sides[0], *ends[0], *sides[1], *ends[1]]
    if not best:                    # the base has room at its two other sides alone, as a folding one has
        ends = [_side(room, out, d, 1) for out in (right, left)]
        best = [p for some in ends for p in some] if all(ends) else []
    return tuple(best)


def _ends(room: Room, out: Vec2, length: float, n: int, others: Sequence[Place]) -> list[Place] | None:
    """Those at an end, less far under than the ones at the sides where they would meet."""
    found = _side(room, out, length, n)
    if not found:
        return None
    for k, p in enumerate(found):
        far = room.edge(out, p.along) - room.sitter.under
        for front in (p.front, (p.front + far) / 2, far):
            moved = Place(out, p.along, front, max(front, p.arms))
            if all(apart(moved, q, room.sitter) for q in others):
                break
        else:
            return None
        found[k] = moved
    return found


def knee_room(parts: Sequence[Shape], outline: Sequence[Vec2], places: Sequence[Place], sitter: Sitter) -> float:
    """The height of what hangs lowest over the knees: a rail, a cleat, or the top itself. The block over a turned leg stands beside them."""
    low = min(p.box[0][2] for p in parts if p.role == "top")
    room = Room((), outline, sitter)
    for part in parts:
        z = part.box[0][2]
        if lies(part) and part.role != "top" and sitter.seat_height[1] < z < low:
            for p in places:
                (ox, oy), edge = p.out, room.edge(p.out, p.along)
                if any(x * ox + y * oy > edge - KNEES and abs(y * ox - x * oy - p.along) < LAP for x, y, _ in part.samples):
                    low = z
                    break
    return low


def lies(part: Shape) -> bool:
    """Whether a part is long and low, as a rail or a stretcher is, and does not stand as a leg, a post or a claw does."""
    (lx, ly, z), (hx, hy, top) = part.box
    return 2 * (top - z) < max(hx - lx, hy - ly)


def _just_over(bar: Bar) -> list[Vec3]:
    """Where a bar passes the height of the ankles: one that leans out may be near the edge there and between no two rings of its samples."""
    rings = zip(bar.samples, bar.samples[RING:])
    return [(*lerp(p, q, (ANKLE - p[2]) / (q[2] - p[2]))[:2], ANKLE + 1e-6) for p, q in rings if (p[2] < ANKLE) != (q[2] < ANKLE)]


def clear_width(parts: Sequence[Shape], outline: Sequence[Vec2], out: Vec2, sitter: Sitter) -> float | None:
    """The widest room between two things that stand near the edge of one side, where shins go (`_stops_shins`): its two legs, or a
    post in the middle and the upright beside it. None where nothing stands there. A stretcher is not counted, though nobody sits
    where it runs across: the places say where they do."""
    stands = [p for p in parts if not lies(p)]
    room = Room(stands, outline, sitter)
    edge = room.edge(out, 0.0)
    cut = [(x * out[0] + y * out[1], y * out[0] - x * out[1], z) for p in stands if isinstance(p, Bar) and p.role != "top" for x, y, z in _just_over(p)]
    near = sorted(u for w, u, z in (*room._turned(out)[0], *cut) if _stops_shins(w, z, edge))
    return max((b - a for a, b in zip(near, near[1:])), default=None)
