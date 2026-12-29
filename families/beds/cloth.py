"""Bedclothes, as data and as meshes: a sheet of cloth that lies on a mattress, rounds over its edge and hangs. Pure Python.

A `Cloth` is known by two numbers across it, `p` along X and `q` along Y, as if it lay flat: over the mattress they are x and
y, and past its edge they run on down the side. Past a corner of the foot the two together say how far from that corner a
place is and which way, so the square of cloth there hangs as the cone that it is on a real bed. Everything soft is a
number at a place: how high it is lifted by what lies under it, how far a fold of its hanging part stands out, how thick its
filling is there. The folds are drawn from a stream; nothing is simulated.

One cloth may lie `on` another: then it follows that one's upper face.
"""
import math
from collections.abc import Sequence
from dataclasses import dataclass, replace
from functools import cached_property
from itertools import pairwise

from core.furniture.coarser import SOFTER, eased, kept_along
from core.furniture.parts import Part
from core.furniture.soft import smooth
from core.mesh import FULL, Detail, Mesh, MeshBuilder, Vec2, Vec3, add, cross, dot, norm, outward, scale, sub
from core.rules import Box, box_of
from core.streams import Stream

CORNER = 0.62           # how long a corner of the foot counts among the folds along the edge, m
QUARTER = math.pi / 2
LIFTED = 0.17           # how far past the mattress's flat top a cloth is still lifted by a pillow there, m
STEEP = 0.020           # what the creases that meet in a place make of it at most, m
DEEP = 0.02             # what is further under it than this is not measured finely, m
CELL = 0.07             # of the grid in which the nearest place of a cloth is looked for, m
PRESS = 0.002           # how far a cloth sinks into what it lies on, m
WITHIN = 0.008          # how far the underside of its mesh stays under its upper face, m
INWARD = 0.020          # and how far it is drawn in for that where it hangs, at most, m
THROUGH = 0.33          # how much of its thickness a coarser level may leave it off its place
UNSEEN = 4.0            # how much more than the slack its underside may be off its place at a coarser level
CLEAR = 0.0025          # and so far it stays over its underside, which is `PRESS` in what it lies on, m
LEAST = 1e-4            # it is tightened for that down to this slack, m
PINCHED = 0.5           # quilting goes where the slack is this much of the cloth's thickness
FLATTENED = 0.8         # and the cloth is then this much as thick, as it was between its seams and its middles
FAR = 0.11              # what is further than this from a cloth is not near it, m


@dataclass(frozen=True)
class Folds:
    """The long folds of what hangs: `knots` are the valleys between them, along the edge from the head's left round the
    foot to the head's right, and `ridges` how far each stands out, a share of `deep`."""

    knots: tuple[float, ...]
    ridges: tuple[float, ...]
    deep: float
    slant: float = 0.0

    def at(self, walk: float, down: float) -> float:
        walk += self.slant * down * math.sin(3.1 * walk)
        for k, end in enumerate(self.knots[1:]):
            if walk <= end:
                start = self.knots[k]
                t = min(1.0, max(0.0, (walk - start) / (end - start)))
                return self.deep * self.ridges[k] * math.sin(math.pi * t) ** 1.6
        return 0.0


def folds(stream: Stream, side: float, foot: float, deep: float, wide: float = 0.34) -> Folds:
    """Folds about `wide` apart down two sides of the length `side`, and along a foot of the length `foot`, with a large one, or
    two, out of each corner."""
    knots, ridges, at = [0.0], [], 0.0
    pair, slant = stream.share() < 0.5, stream.draw((0.05, 0.22))
    shares = iter([stream.share() for _ in range(64)])      # as many whatever the bed's size: each fold takes its own

    def between(low: float, high: float) -> float:
        return low + (high - low) * next(shares)
    for k, length in enumerate((side, CORNER, foot, CORNER, side)):
        if k % 2:
            cuts = [0.0, 0.5 + 0.12 * (next(shares) - 0.5), 1.0] if pair else [0.0, 1.0]
            ridges += [between(0.9, 1.3) if pair else between(1.3, 1.8) for _ in cuts[1:]]
        else:
            count = max(1, round(length / wide))
            cuts = [0.0, *((i + 0.55 * (next(shares) - 0.5)) / count for i in range(1, count)), 1.0]
            ridges += [between(0.25, 1.0) for _ in cuts[1:]]
        knots += [at + length * c for c in cuts[1:]]
        at += length
    return Folds(tuple(knots), tuple(ridges), deep, slant)


@dataclass(frozen=True)
class Creases:
    """How the cloth over the mattress is rumpled: `lines` are (x, y, angle, length, width, height), `lumps` (across x, across y,
    phase, height)."""

    lines: tuple[tuple[float, float, float, float, float, float], ...] = ()
    lumps: tuple[tuple[float, float, float, float], ...] = ()

    def at(self, x: float, y: float) -> float:
        out = 0.0
        for u, v, c, s, long, wide, high in self._turned:
            dx, dy = x - u, y - v
            along = (dx * c + dy * s) / long
            if -1.0 < along < 1.0:
                off = ((dy * c - dx * s) - 0.22 * long * along * along) / wide
                if -2.6 < off < 2.6:
                    out += high * math.exp(-off * off) * (1.0 - along * along)
        out = min(STEEP, max(-STEEP, out))              # however many meet in a place
        return out + sum(high * math.sin(a * x + b * y + phase) for a, b, phase, high in self.lumps)

    @cached_property
    def _turned(self) -> tuple[tuple[float, ...], ...]:
        return tuple((u, v, math.cos(a), math.sin(a), long, wide, high) for u, v, a, long, wide, high in self.lines)


def creases(stream: Stream, half: float, y0: float, y1: float, amount: float) -> Creases:
    """Over x within `half` and y from `y0` to `y1`; `amount` 1 for a duvet that was shaken out and laid."""
    lumps = tuple((stream.draw((2.0, 8.0)), stream.draw((-8.0, 8.0)), stream.draw((0.0, 2 * math.pi)), amount * stream.draw((0.002, 0.005)))
                  for _ in range(4))
    count = max(6, round(11.0 * 2 * half * (y1 - y0)))
    lines = tuple((stream.draw((-half, half)), stream.draw((y0, y1)), stream.draw((0.0, math.pi)), stream.draw((0.16, 0.50)),
                   stream.draw((0.018, 0.045)), amount * stream.draw((-0.014, 0.010))) for _ in range(count))
    return Creases(lines, lumps)


@dataclass(frozen=True)
class Bump:
    """What lies under a cloth and lifts it: a ridge along X from x0 to x1, from y0 (its front) to y1, `high`."""

    x0: float
    x1: float
    y0: float
    y1: float
    high: float
    ease: float = 0.17          # over which it rises at its front, m
    ends: float = 0.13          # and at its ends

    def at(self, x: float, y: float) -> float:
        lies = 1.0 - 0.10 * (2 * (y - self.y0) / (self.y1 - self.y0) - 1) ** 2 - 0.22 * smooth(1.0 - (self.y1 - y) / 0.13)     # it falls to the headboard
        return lies * self.high * smooth((y - self.y0) / self.ease) * smooth((x - self.x0) / self.ends) * smooth((self.x1 - x) / self.ends)


@dataclass(frozen=True)
class Bed:
    """What a cloth hangs on: the mattress, and the frame round it."""

    half: Vec2                  # of the mattress, along x and y
    top: float                  # its height over the floor
    rail: float = 0.0           # how high the frame round it goes
    out: Vec2 = (0.0, 0.0)      # and how far past the mattress, at the sides and at the foot
    tucked: bool = False        # a footboard or a post stands at the foot: the cloth goes down between that and the mattress
    room: float = 0.03          # and so wide is that gap
    ledge: bool = False         # the frame goes on so far past the mattress that no cloth hangs past it


@dataclass(frozen=True)
class Cloth(Part):
    bed: Bed
    ends: tuple[float, float, float, float]     # from p, to p, from q, to q
    thick: float
    round: float = 0.075                        # over the mattress's edge, of its underside
    folds: Folds | None = None                  # None: it is drawn tight
    creases: Creases = Creases()
    bumps: tuple[Bump, ...] = ()
    quilting: str = "none"                      # none | boxes | channels | diamonds
    pitch: float = 0.30                         # of that
    band: float = 0.0                           # how much of its head's end is turned back over itself, m
    band_thick: float = 0.0                     # and how much that adds
    on: "Cloth | None" = None
    carries: float = 0.0                        # how thick the thinnest cloth on it is, m; 0 for none
    filled: float = 30.0                        # kg/m3
    tight: bool = False                         # its sides go down between the mattress and the frame
    step: float = 0.032                         # between two lines of its mesh, m

    # ---------- where a place of it is --------------------------------------------------

    def under(self, p: float, q: float) -> Vec3:
        """Of its underside."""
        if self.on is not None:
            return self.on.upper(p, q)
        (hx, hy), r = self.bed.half, self.round
        a, foot = hx - r, r - hy
        x, y = min(a, max(-a, p)), max(q, foot)
        e1, e2 = abs(p) - a, foot - q
        lift = max((b.at(x, y) for b in self.bumps), default=0.0) - PRESS
        if e1 <= 0 and e2 <= 0:
            return x, y, self.bed.top + lift
        e1, e2 = max(0.0, e1), max(0.0, e2)
        if self.bed.tucked and not self.tight:
            return self._tucked(p, x, y, e1, e2, lift)
        turn = math.atan2(e2, e1)
        both = math.sin(2 * turn)
        # the corner of the cloth hangs lower than its sides, though less than it would flat, as its folds draw it up
        far = max(e1, e2) * (1.0 if self.tight or self.bed.ledge else 1.0 + 0.16 * both * both)
        cx, cy = math.copysign(math.cos(turn), p), -math.sin(turn)
        out, down = _over(far, r)
        hangs = max(0.0, down - r)
        lift *= 1.0 - smooth(far / LIFTED)
        more = 0.0
        if self.folds is not None and hangs > 0:
            swing = hangs / (hangs + 0.10)
            more = swing * self.folds.at(self._walk(p, turn, x, y, a, foot), hangs) * min(1.0, hangs / 0.24)
            more += 0.20 * hangs * abs(both) ** 1.5
        down -= 0.5 * more * more / max(0.08, hangs + 0.04) + 0.22 * more
        if self.tight:
            return x + cx * out, y + cy * out, self.bed.top + lift - down
        out = self._wall(turn, down, r) + more
        return x + cx * out, y + cy * out, self.bed.top + lift - down

    def _tucked(self, p: float, x: float, y: float, e1: float, e2: float, lift: float) -> Vec3:
        """Where a footboard stands: the foot's end goes down behind the mattress, and the two sides hang on their own and end by it."""
        r = self.round
        (out, side), (on, end) = (_over(e, r) for e in (e1, e2))
        hangs = max(0.0, side - r)
        if hangs > 0:
            more = min(1.0, hangs / 0.24) * hangs / (hangs + 0.10) * self.folds.at(self._walk(p, 0.0, x, y - on, 0.0, 0.0), hangs) if self.folds else 0.0
            side -= 0.5 * more * more / max(0.08, hangs + 0.04) + 0.22 * more
            out = self._wall(0.0, side, r) + more
        whole = smooth(side / 0.12)
        on += whole * (r * e2 / max(1e-6, r - self.bed.half[1] - self.ends[2]) - on)
        lift *= 1.0 - smooth(max(e1, e2) / LIFTED)
        return x + math.copysign(out, p), y - on, self.bed.top + lift - side - (1.0 - whole) * end

    def _wall(self, turn: float, down: float, r: float) -> float:
        """How far out the frame holds it at a depth: it comes to the rail in a slope."""
        s, c = math.sin(turn), math.cos(turn)
        past, square = self.bed.out[0] * c * c + self.bed.out[1] * s * s, 1.0 / max(s, c)
        if self.bed.ledge:
            return r
        near = smooth((down - (self.bed.top - self.bed.rail) + 0.15) / 0.105)
        return r + near * ((r + past + 0.004) * square - r) if past > 0 else r

    def _walk(self, p: float, turn: float, x: float, y: float, a: float, foot: float) -> float:
        """How far along the edge a place hangs, from the head's left round the foot."""
        side, wide = self.bed.half[1] - foot, 2 * a
        if self.bed.tucked:
            return self.bed.half[1] - y if p < 0 else self.folds.knots[-1] - self.bed.half[1] + y
        if turn <= 0:
            at = self.bed.half[1] - y
        elif turn >= QUARTER - 1e-9:
            at = side + CORNER + (x + a if p < 0 or abs(p) < a else 2 * a)
            return at
        else:
            at = side + CORNER * turn / QUARTER
        return at if p < 0 else 2 * side + 2 * CORNER + wide - at

    def filling(self, p: float, q: float, seams: bool = True) -> float:
        """How thick it is at a place; without its `seams`, as what lies on it bridges them."""
        p0, p1, q0, q1 = self.ends
        t = self.thick
        hem = min(p - p0, p1 - p, q - q0, q1 - q)
        soft = min(0.08, 2.2 * t)
        thin = 0.42 if self.on is None else 0.75        # of its hem
        full = thin + (1.0 - thin) * smooth(hem / soft)
        if seams and self.quilting != "none":
            full *= 0.38 + 0.62 * self._stands(p, q)
        out = t * full
        relief = self.creases.at(p, q) - (self._pinch(p, q) if seams else 0.0)
        out += max(-0.55 * out, relief * min(1.0, 3 * max(0.0, hem) / soft))
        if self.band:
            out += self.band_thick * smooth((q - (q1 - self.band)) / 0.016) * (0.45 + 0.55 * smooth((q1 - q) / 0.05))
        if self.bed.tucked:             # pressed thin between the mattress and the footboard
            gone = smooth((self.round - self.bed.half[1] + 0.05 - q) / 0.07) * smooth((self.bed.half[0] + 0.04 - abs(p)) / 0.06)
            out += gone * (min(out, 0.5 * self.bed.room) - out)
        return out

    def _pinch(self, p: float, q: float) -> float:
        """How deep a crease runs up over the mattress's edge from the valley between two folds."""
        if self.folds is None:
            return 0.0
        (hx, hy), r, knots = self.bed.half, self.round, self.folds.knots
        a, foot = hx - r, r - hy
        at_side, at_foot = abs(p) - hx, -hy - q
        if q > foot and at_side > -0.22:
            walk, edge = hy - q if p < 0 else knots[-1] - hy + q, at_side
        elif abs(p) < a and at_foot > -0.22 and not self.bed.tucked:
            walk, edge = hy - foot + CORNER + p + a, at_foot
        else:
            return 0.0
        near = min(range(len(knots)), key=lambda k: abs(knots[k] - walk))
        if near in (0, len(knots) - 1):
            return 0.0
        off = (walk - knots[near] - 0.12 * edge * math.sin(5.0 * near)) / (0.020 + 0.05 * abs(edge))
        return 0.42 * self.thick * math.exp(-off * off) * smooth((edge + 0.22) / 0.16) if abs(off) < 2.6 else 0.0

    def _stands(self, p: float, q: float) -> float:
        u, v = p / self.pitch, (q - self.ends[3]) / self.pitch
        if self.quilting == "channels":
            return abs(math.sin(math.pi * v)) ** 0.5
        if self.quilting == "diamonds":
            u, v = u + v, u - v
        return (abs(math.sin(math.pi * u)) * abs(math.sin(math.pi * v))) ** 0.4

    # ---------- its two faces -----------------------------------------------------------

    @cached_property
    def lines(self) -> tuple[tuple[float, ...], tuple[float, ...]]:
        """The places across and along that its mesh has points at: closer where it bends, and on every seam."""
        p0, p1, q0, q1 = self.ends
        if self.on is not None:         # those of the cloth under it, so that neither comes through the other
            return tuple((lo, *(c for c in some if lo + 0.006 < c < hi - 0.006), hi) for some, lo, hi in zip(self.on.lines, (p0, q0), (p1, q1)))
        (hx, hy), r = self.bed.half, self.round
        a, foot, arc = hx - r, r - hy, r * QUARTER
        seam = self.pitch if self.quilting in ("boxes", "diamonds") else 0.0
        ps = _cuts(p0, p1, (-a - arc, -a, a, a + arc), self.step, arc, seam, 0.0)
        extra = (q1 - self.band - 0.004, q1 - self.band + 0.018) if self.band else ()
        qs = _cuts(q0, q1, (foot - arc, foot, *extra), self.step, arc, self.pitch if self.quilting != "none" else 0.0, q1)
        return ps, qs

    @cached_property
    def _faces(self) -> tuple[list[list[Vec3]], list[list[Vec3]], list[list[Vec3]]]:
        """(its underside, its upper face, the way its filling goes from one to the other), by line along and line across. That way
        is square to it as it would hang without folds and rails, as where it is hollow its two sides would grow into each other."""
        ps, qs = self.lines
        low = [[self.under(p, q) for p in ps] for q in qs]
        ways = _normals(low if self.folds is None else [[self._unfolded.under(p, q) for p in ps] for q in qs])
        high = [[add(a, scale(way, self.filling(p, q))) for a, way, p in zip(row, some, ps)] for row, some, q in zip(low, ways, qs)]
        return low, high, ways

    @cached_property
    def _unfolded(self) -> "Cloth":
        """It with no folds, and no rail to go round."""
        return replace(self, folds=None, bed=replace(self.bed, ledge=True))

    @cached_property
    def _outward(self) -> list[list[Vec3]]:
        """Square to its upper face."""
        return _normals(self._faces[1])

    def covers(self) -> list[Vec3]:
        """The points of the cloth it lies on that are under it."""
        (ps, qs), (p0, p1, q0, q1) = self.on.lines, self.ends
        return [self.on._faces[1][j][i] for j, q in enumerate(qs) if q0 < q < q1 for i, p in enumerate(ps) if p0 < p < p1]

    @cached_property
    def _bridged(self) -> list[list[Vec3]]:
        """Its upper face without the seams of its quilting."""
        ps, qs = self.lines
        low, _, ways = self._faces
        return [[add(low[j][i], scale(ways[j][i], self.filling(p, q, False))) for i, p in enumerate(ps)] for j, q in enumerate(qs)]

    def upper(self, p: float, q: float) -> Vec3:
        """A place of its upper face, as its mesh has it but for the seams."""
        ps, qs = self.lines
        i, s = _between(ps, p)
        j, t = _between(qs, q)
        high = self._bridged
        return tuple((high[j][i][k] * (1 - s) + high[j][i + 1][k] * s) * (1 - t) + (high[j + 1][i][k] * (1 - s) + high[j + 1][i + 1][k] * s) * t
                     for k in range(3))

    # ---------- what the rules ask --------------------------------------------------------

    @cached_property
    def _cells(self) -> dict[tuple[int, int, int], list[tuple[int, int]]]:
        cells: dict = {}
        for j, row in enumerate(self._faces[1]):
            for i, (x, y, z) in enumerate(row):
                cells.setdefault((math.floor(x / CELL), math.floor(y / CELL), math.floor(z / CELL)), []).append((j, i))
        return cells

    def beyond(self, p: Vec3) -> float | None:
        """How far out of its upper face a point is, below 0 for what is in it or under it; None where it is not near, or past its hem."""
        x, y, z = (math.floor(c / CELL) for c in p)
        high, best, found = self._faces[1], FAR * FAR, None
        for a in (x - 1, x, x + 1):
            for b in (y - 1, y, y + 1):
                for c in (z - 1, z, z + 1):
                    for j, i in self._cells.get((a, b, c), ()):
                        d = sub(p, high[j][i])
                        far = dot(d, d)
                        if far < best:
                            best, found = far, (j, i, d)
        if found is None:
            return None
        j, i, d = found
        way = self._outward[j][i]
        rim = j in (0, len(high) - 1) or i in (0, len(high[0]) - 1)
        if dot(d, way) < -DEEP and not rim:     # well under it, whatever its faces are there
            return dot(d, way)
        near = None
        for b in (j - 1, j):                    # the faces round the nearest point
            for a in (i - 1, i):
                if 0 <= b < len(high) - 1 and 0 <= a < len(high[0]) - 1:
                    one, two, three, four = high[b][a], high[b][a + 1], high[b + 1][a + 1], high[b + 1][a]
                    for face in ((one, two, three), (one, three, four)):
                        gap = sub(p, _closest(p, *face))
                        if near is None or dot(gap, gap) < dot(near, near):
                            near = gap
        far = dot(near, near)
        if rim:                                 # past the hem: on from it, the way the cloth goes there
            inner = high[min(len(high) - 2, max(1, j))][min(len(high[0]) - 2, max(1, i))]
            if far > 9e-4 or dot(near, norm(sub(high[j][i], inner))) > 0.003:
                return None
        out = dot(near, self._faces[2][j][i])       # which side it is on is asked of the way through it, as a fold's flanks face any way
        if out > 0 and p[2] < min(self._hem, key=lambda h: (h[0] - p[0]) ** 2 + (h[1] - p[1]) ** 2)[2] + 0.004:      # lower than its hem there
            return None
        return math.copysign(math.sqrt(far), out)

    @cached_property
    def _hem(self) -> list[Vec3]:
        high = self._faces[1]
        return [*high[0], *(p for row in high for p in (row[0], row[-1]))]

    @cached_property
    def samples(self) -> tuple[Vec3, ...]:
        return tuple(p for face in self._faces[:2] for j, row in enumerate(face) for i, p in enumerate(row) if (i + j) % 2 == 0)

    @cached_property
    def box(self) -> Box:
        return box_of(self.samples)

    # ---------- its mesh -----------------------------------------------------------------

    def meshes(self, detail: Detail = FULL) -> list[Mesh]:
        """One closed mesh: the upper face, the hem rounded over, and an underside with fewer lines where nobody sees it."""
        if detail.slack:
            me = self._fewer(detail)
            return [me._mesh(me._under(detail, math.prod(map(len, self._thin))))]
        return [self._mesh()]

    def _fewer(self, detail: Detail) -> "Cloth":
        """It with those of its lines alone that make a difference, their points where they are on it: by less than would let what it lies on
        come through. Its quilting goes where that is hardly deeper than the slack."""
        if self.quilting != "none" and detail.slack > PINCHED * self.thick:
            plain = replace(self, quilting="none", thick=FLATTENED * self.thick)
            plain.__dict__["lines"] = self.lines
            return plain._fewer(detail)
        (ps, qs), (low, high, ways) = self.lines, self._faces
        detail = detail.at_most(THROUGH * min(self.thick, self.carries or self.thick) / SOFTER)
        seen = [eased(row) for row in high]
        last, most = len(qs) - 1, len(ps) - 1           # two at least within its hem each way, for an underside
        while True:
            rows = kept_along(seen, detail, [last // 3, last - last // 3, *(last - k for k in (1, 2, 3) if self.band)])
            columns = kept_along(list(zip(*seen)), detail, (most // 3, most - most // 3))
            if self._clears(rows, columns) or detail.slack < LEAST:
                break
            detail = detail.at_most(0.6 * detail.slack)         # it is thinner somewhere, as where it is tucked in
        out = replace(self)
        out.__dict__.update(lines=(tuple(ps[i] for i in columns), tuple(qs[j] for j in rows)),      # in the place of what it would work out
                            _faces=tuple([[face[j][i] for i in columns] for j in rows] for face in (low, high, ways)))
        return out

    def split(self, mesh: Mesh) -> tuple[Mesh, Mesh]:
        """Its finished mesh in two: its upper face with its hem, and its underside."""
        (ps, qs), around = self.lines, len(self._border)
        first = (len(ps) - 1) * (len(qs) - 1) + around * len(self._turns)
        return tuple(replace(mesh, faces=some) for some in (mesh.faces[:first], mesh.faces[first:]))

    @cached_property
    def _border(self) -> list[tuple[int, int]]:
        """All round it, by line along and line across."""
        m, n = map(len, self.lines)
        return ([(0, i) for i in range(m - 1)] + [(j, m - 1) for j in range(n - 1)]
                + [(n - 1, i) for i in range(m - 1, 0, -1)] + [(j, 0) for j in range(n - 1, 0, -1)])

    @property
    def _turns(self) -> tuple[int, ...]:
        """The steps by which its hem is rounded over, degrees."""
        return (45, 90, 135) if self.thick > 0.012 or self.band_thick > 0.012 else (90,)

    def _clears(self, rows: list[int], columns: list[int]) -> bool:
        """Whether its upper face, of these lines alone, stays over what it lies on wherever one is left out."""
        (ps, qs), (low, high, ways) = self.lines, self._faces
        for a, b in pairwise(rows):
            for c, d in pairwise(columns):
                for j in range(max(1, a), min(b, len(qs) - 2) + 1):
                    t = (qs[j] - qs[a]) / (qs[b] - qs[a])
                    for i in range(max(1, c), min(d, len(ps) - 2) + 1):
                        u = (ps[i] - ps[c]) / (ps[d] - ps[c])
                        at = tuple((high[a][c][k] * (1 - u) + high[a][d][k] * u) * (1 - t) + (high[b][c][k] * (1 - u) + high[b][d][k] * u) * t for k in range(3))
                        under, way = low[j][i], ways[j][i]
                        if dot(sub(at, under), way) < min(CLEAR, 0.5 * dot(sub(high[j][i], under), way)):
                            return False
        return True

    @property
    def _thin(self) -> tuple[list[int], list[int]]:
        """The lines along and across that its underside has at full detail: every other one where it hangs, and every third where it lies."""
        (ps, qs), (hx, hy), r = self.lines, self.bed.half, self.round
        return [1 + j for j in _thinned(qs[1:-1], hy - r, hy + 1.0)], [1 + i for i in _thinned(ps[1:-1], hx - r, hx - r)]

    def _under(self, detail: Detail, most: int) -> tuple[list[int], list[int]]:
        """And at a coarser level, where it has fewer lines to choose from: those that make a difference to it without the folds and creases of
        the upper face; or as at full detail, where that is no fewer than `most`, the points it has there."""
        low, detail = self._faces[0], detail.at_most(THROUGH * self.thick / UNSEEN)
        rows, columns = ([eased(line, UNSEEN) for line in some[1:-1]] for some in (low, list(zip(*low))))
        kept = [1 + j for j in kept_along(rows, detail)], [1 + i for i in kept_along(columns, detail)]
        return kept if math.prod(map(len, kept)) < most else self._thin

    def _mesh(self, under: tuple[list[int], list[int]] | None = None) -> Mesh:
        """`under` names the lines along and across that its underside has."""
        ps, qs = self.lines
        low, high, _ = self._faces
        n, m = len(qs), len(ps)
        mb, uvs = MeshBuilder(), []
        top = [mb.ring(row) for row in high]
        turned = [q > self.ends[3] - self.band - 1e-9 + 0.008 for q in qs]
        two = f"{self.role} 2"

        def face(ids: Sequence[int], at: Sequence[Vec2], role: str) -> None:
            mb.face(ids, role)
            uvs.append(tuple(at))
        for j in range(n - 1):
            role = two if self.band and turned[j + 1] and turned[j] else self.role
            for i in range(m - 1):
                face((top[j][i], top[j][i + 1], top[j + 1][i + 1], top[j + 1][i]),
                     ((ps[i], qs[j]), (ps[i + 1], qs[j]), (ps[i + 1], qs[j + 1]), (ps[i], qs[j + 1])), role)
        border = self._border
        loops, rim = [[top[j][i] for j, i in border]], []
        for degrees in self._turns:
            c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
            rim = []
            for j, i in border:
                over, below = high[j][i], low[j][i]
                half = scale(sub(over, below), 0.5)
                inner = low[min(n - 2, max(1, j))][min(m - 2, max(1, i))]
                way = sub(below, inner)
                way = norm(sub(way, scale(norm(half), dot(way, norm(half)))))
                rim.append(add(add(below, half), add(scale(half, c), scale(way, s * math.sqrt(dot(half, half))))))
            loops.append(mb.ring(rim))
        places = [(ps[i], qs[j]) for j, i in border]
        walk, count = 0.0, len(border)
        roles = [two if self.band and turned[a[0]] and turned[b[0]] else self.role for a, b in zip(border, (*border[1:], border[0]))]
        for one, other in zip(loops, loops[1:]):
            for k in range(count):
                e = (k + 1) % count
                face((one[e], one[k], other[k], other[e]), (places[e], places[k], (places[k][0], places[k][1] - walk), (places[e][0], places[e][1] - walk)), roles[k])
        # the underside, from one line in
        keep_q, keep_p = under or self._thin
        points = self._lowered(keep_q, keep_p)
        strip = self._strip(points, rim)
        under = {at: mb.vert(point) for at, point in points.items()}
        for j, l in pairwise(keep_q):
            for i, k in pairwise(keep_p):
                face((under[j, i], under[l, i], under[l, k], under[j, k]), ((ps[i], qs[j]), (ps[i], qs[l]), (ps[k], qs[l]), (ps[k], qs[j])), self.role)
        for corners in strip:
            face([loops[-1][at] if isinstance(at, int) else under[at] for at in corners],
                 [places[at] if isinstance(at, int) else (ps[at[1]], qs[at[0]]) for at in corners], roles[corners[0]])
        return outward(replace(mb.mesh(), uvs=tuple(uvs)))


    def _lowered(self, keep_q: list[int], keep_p: list[int]) -> dict[tuple[int, int], Vec3]:
        """The points of an underside of these lines alone. Between them it runs straight, and would come up through the cloth where
        that is hollow: there they go into the bed, as far as keeps it `WITHIN` under the upper face."""
        low, high, _ = self._faces
        ps, qs = self.lines
        ways = {(j, i): self._from_bed(ps[i], qs[j]) for j in keep_q for i in keep_p}
        back = dict.fromkeys(ways, 0.0)
        for j, l in pairwise(keep_q):
            for i, k in pairwise(keep_p):
                corners = (j, i), (j, k), (l, k), (l, i)
                for n in range(4):              # each half of it, as either way of cutting it in two has it
                    half, out = (corners[n - 1], corners[n], corners[n - 3]), corners[n - 2]
                    a, b, c = (low[y][x] for y, x in half)
                    square = norm(cross(sub(b, a), sub(c, b)))
                    most = max(WITHIN - dot(sub(high[y][x], b), square) for y in range(j, l + 1) for x in range(i, k + 1)
                               if abs(y - out[0]) / (l - j) + abs(x - out[1]) / (k - i) >= 1.0)
                    if most > 0:
                        for at in half:
                            back[at] = max(back[at], most / max(0.35, dot(ways[at], square)))
        # what hangs can be seen from under its hem, and stays thin
        return {at: add(low[at[0]][at[1]], scale(way, -(back[at] if way[2] > 0.5 else min(back[at], INWARD)))) for at, way in ways.items()}

    def _strip(self, points: dict[tuple[int, int], Vec3], rim: list[Vec3]) -> list[tuple]:
        """The triangles between the hem, which has every line, and the underside: each corner is a number along `rim` or a line along
        and across of `points`. These are moved further into the bed where a triangle would come up through the cloth."""
        ps, qs = self.lines
        n, m, border, high = len(qs), len(ps), self._border, self._faces[1]
        inner = [(min(n - 2, max(1, j)), min(m - 2, max(1, i))) for j, i in border]
        turns = [k for k, (j, i) in enumerate(border) if j in (0, n - 1) and i in (0, m - 1)]
        turned = {inner[k] for k in turns}
        kept = [k for k, at in enumerate(inner) if k in turns or at in points and at not in turned]
        out: list[tuple] = []
        for a, b in zip(kept, (*kept[1:], kept[0] + len(border))):
            some = [k % len(border) for k in range(a, b + 1)]
            middle, one, other = len(some) // 2, inner[some[0]], inner[some[-1]]
            fans = [(e, k, one if i < middle else other) for i, (k, e) in enumerate(pairwise(some))]       # each to the nearer of the two
            for corners in (*fans, (some[middle], one, other)):
                out.append(corners)
                p, q, r = (rim[at] if isinstance(at, int) else points[at] for at in corners)
                square = cross(sub(q, p), sub(r, p))
                if dot(square, square) < 1e-16:
                    continue
                square = scale(norm(square), -1.0)          # out of the bed, as the triangle faces into it
                near = [inner[k] for k in (corners[:2] if corners in fans else some)]
                deep = max(0.5 * WITHIN - dot(sub(high[j][i], r), square) for j, i in near)
                if deep > 0:
                    for at in {at for at in corners if not isinstance(at, int)}:
                        way = self._from_bed(ps[at[1]], qs[at[0]])
                        points[at] = add(points[at], scale(way, -min(INWARD, deep / max(0.35, dot(way, square)))))
        return out

    def _from_bed(self, p: float, q: float) -> Vec3:
        """The way out of the bed at a place: up over the mattress, and to its side where the cloth hangs."""
        (hx, hy), r = self.bed.half, self.round
        e1, e2 = max(0.0, abs(p) - hx + r), max(0.0, r - hy - q)
        turn, over = math.atan2(e2, e1), min(1.0, max(e1, e2) / (r * QUARTER)) * QUARTER
        return math.copysign(math.cos(turn), p) * math.sin(over), -math.sin(turn) * math.sin(over), math.cos(over)


def _normals(face: list[list[Vec3]]) -> list[list[Vec3]]:
    """Square to a grid of points, at each; at its four corners, where a cone's lines run together, as at the point inside."""
    n, m = len(face), len(face[0])
    out = [[norm(cross(sub(face[j][min(m - 1, i + 1)], face[j][max(0, i - 1)]), sub(face[min(n - 1, j + 1)][i], face[max(0, j - 1)][i])))
             for i in range(m)] for j in range(n)]
    for j, b in ((0, 1), (-1, -2)):
        for i, a in ((0, 1), (-1, -2)):
            out[j][i] = out[b][a]
    return out


def _closest(p: Vec3, a: Vec3, b: Vec3, c: Vec3) -> Vec3:
    """The place of a triangle that is nearest to a point."""
    ab, ac, ap = sub(b, a), sub(c, a), sub(p, a)
    d1, d2 = dot(ab, ap), dot(ac, ap)
    if d1 <= 0 and d2 <= 0:
        return a
    bp = sub(p, b)
    d3, d4 = dot(ab, bp), dot(ac, bp)
    if d3 >= 0 and d4 <= d3:
        return b
    vc = d1 * d4 - d3 * d2
    if vc <= 0 and d1 >= 0 and d3 <= 0:
        return add(a, scale(ab, d1 / (d1 - d3)))
    cp = sub(p, c)
    d5, d6 = dot(ab, cp), dot(ac, cp)
    if d6 >= 0 and d5 <= d6:
        return c
    vb = d5 * d2 - d1 * d6
    if vb <= 0 and d2 >= 0 and d6 <= 0:
        return add(a, scale(ac, d2 / (d2 - d6)))
    va = d3 * d6 - d5 * d4
    if va <= 0 and d4 >= d3 and d5 >= d6:
        return add(b, scale(sub(c, b), (d4 - d3) / ((d4 - d3) + (d5 - d6))))
    whole = va + vb + vc
    return add(a, add(scale(ab, vb / whole), scale(ac, vc / whole)))


def _over(along: float, r: float) -> Vec2:
    """(how far out, how far down) a cloth is that has gone so far over a round edge."""
    if along < r * QUARTER:
        return r * math.sin(along / r), r * (1.0 - math.cos(along / r))
    return r, r + along - r * QUARTER


def _between(lines: tuple[float, ...], at: float) -> tuple[int, float]:
    """(which line is before a place, how far on to the next one it is)."""
    at = min(lines[-1], max(lines[0], at))
    low, high = 0, len(lines) - 1
    while high - low > 1:
        mid = (low + high) // 2
        low, high = (mid, high) if lines[mid] <= at else (low, mid)
    return low, (at - lines[low]) / (lines[low + 1] - lines[low])


def _thinned(lines: tuple[float, ...], low: float, high: float) -> list[int]:
    """Every third line of those that lie within -low and high, and every other one of the rest."""
    out, since = [0], 0
    for k in range(1, len(lines) - 1):
        since += 1
        if since >= (3 if -low < lines[k] < high else 2):
            out.append(k)
            since = 0
    return [*out, len(lines) - 1]


def _cuts(start: float, end: float, keys: Sequence[float], step: float, arc: float, seam: float, origin: float) -> tuple[float, ...]:
    """The lines from `start` to `end`: on every key and every seam between, `step` apart at most, and closer over a bend."""
    marks = {round(k, 6) for k in keys if start + 0.012 < k < end - 0.012} | {round(start, 6), round(end, 6)}
    bends = sorted(k for k in keys)
    if seam:
        k = math.ceil((start - origin) / seam)
        while origin + k * seam < end - 0.012:
            at = round(origin + k * seam, 6)
            if at > start + 0.012 and all(abs(at - other) > 0.012 for other in marks):
                marks.add(at)
            k += 1
    fine = sorted(marks)
    out: list[float] = []
    for a, b in zip(fine, fine[1:]):
        middle = (a + b) / 2
        bent = any(abs((lo + hi) / 2 - middle) < arc / 2 and hi - lo < arc * 1.01 for lo, hi in zip(bends, bends[1:]))
        count = max(1, math.ceil((b - a) / (min(step, arc / 4) if bent else step) - 1e-6))
        out += [a + (b - a) * k / count for k in range(count)]
    return (*out, fine[-1])

