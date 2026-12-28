"""What a pot is like from above, round, with flat faces, square or long, and the mesh of a `Profile`
carried round it. Pure Python, no bpy.

A footprint is a run of `Station`s, counter-clockwise from the back: where each lies for a ring of the
profile at a distance `r` from the middle to the front. The solid keeps the layout of `profile.solid`:
the underside's centre, a ring of points for each point of the profile, the floor's centre.
"""
import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace

from core.mesh import FULL, Detail, Mesh, revolve

from .coarser import Rows, coarser, rows_at, rows_of
from .profile import Profile

SAG: float = 0.00022        # a round's chord lies at most this far inside it, m
ACROSS: int = 6             # points across a flute or a rib, at most and by default
FLAT: float = 0.0003        # `points_across` leaves its middle at most this far off, m
CORNER_STEPS: int = 4       # of a corner's round
LAND: float = 0.10          # the flat between two flutes / their pitch


@dataclass(frozen=True)
class Waves:
    """Flutes or ribs, from the height `low` to `high`, which end round in the height `end`."""
    shape: str
    count: int              # round a turned pot; along the front of any other
    depth: float            # m
    low: float
    high: float
    end: float
    across: int = ACROSS    # points across one, even

    def reach(self, z: float) -> float:
        """The share of its depth that a wave has at height z."""
        inside = min(z - self.low, self.high - z)
        if inside <= 0:
            return 0.0
        return math.sqrt(max(0.0, 1.0 - max(0.0, 1.0 - inside / self.end) ** 2))

    def sink(self, u: float) -> float:
        """How far in the surface lies at `u` across a wave (0 to 1), of its depth."""
        bow = 2 * u - 1
        if self.shape == "ribs":
            return 1.0 - math.sqrt(max(0.0, 1.0 - 0.92 * bow * bow))
        return max(0.0, 1.0 - (bow / (1 - LAND)) ** 2)


def _steps_across(waves: Waves, detail: Detail) -> int:
    """From the edge of a wave to its middle: no fewer than leave its curve within half the slack, as the light on a
    wall of deep ones turns before the outline does."""
    round_ = math.ceil(math.sqrt(waves.depth / (2 * detail.slack))) if detail.slack else 0
    return min(waves.across // 2, max(detail.steps(waves.across // 2), round_))


def points_across(depth: float) -> int:
    """How many points a flute or a rib of `depth` takes for its curve to look round."""
    return min(ACROSS, 2 * math.ceil(math.sqrt(depth / FLAT) / 2))


@dataclass(frozen=True)
class Station:
    """One column of the mesh: how it is reached from the middle of a ring."""
    toward: tuple[float, float]     # the centre of its corner's round, for each metre from the middle ..
    past: float                     # .. and how much of `longer` is added to it along X
    out: tuple[float, float]        # the way the surface faces
    sink: float = 0.0               # of a wave's depth
    hard: bool = False              # the edge between two waves
    first: bool = False             # of a corner's round


@dataclass(frozen=True)
class Footprint:
    shape: str              # of pots.FOOTPRINTS
    longer: float = 0.0     # how much farther out its ends stand than its front
    corner: float = 0.0     # the radius of its corners, 0 for a round one

    def stations(self, radius: float, detail: Detail = FULL, waves: Waves | None = None) -> list[Station]:
        """The columns of a pot whose widest ring is at `radius`."""
        if self.shape == "round":
            return self._round(radius, detail, waves)
        sides = {"hexagon": 6, "octagon": 8}.get(self.shape, 4)
        halves = radius, radius + self.longer       # of the side after an even corner, an end, and an odd one
        half = math.pi / sides
        corners = [self._corner(math.pi / 2 + (2 * j + 1) * half, half) for j in range(sides)]
        steps, out = detail.steps(CORNER_STEPS), []
        for j, (toward, past) in enumerate(corners):
            turn = math.pi / 2 + 2 * j * half
            for k in range(steps + 1):
                a = turn + 2 * half * k / steps
                out.append(Station(toward, past, (math.cos(a), math.sin(a)), first=k == 0))
            after, further = corners[(j + 1) % sides]
            facing = out[-1].out
            side = 2 * (halves[j % 2] - self.corner) if sides == 4 else 2 * radius * math.tan(half)
            for f, sink, hard in _along(side, self.corner, waves, round(waves.count * side / (2 * radius)) if waves else 0,
                                        detail):
                out.append(Station((toward[0] + (after[0] - toward[0]) * f, toward[1] + (after[1] - toward[1]) * f),
                                   past + (further - past) * f, facing, sink, hard))
        return out

    def _corner(self, angle: float, half: float) -> tuple[tuple[float, float], float]:
        reach = 1 / math.cos(half)
        x, y = reach * math.cos(angle), reach * math.sin(angle)
        return (x, y), math.copysign(1.0, x)

    def _round(self, radius: float, detail: Detail, waves: Waves | None) -> list[Station]:
        if waves:
            across = 2 * _steps_across(waves, detail)
            count = waves.count * across
        else:
            across, count = 1, detail.turn(max(32, math.ceil(math.pi / math.acos(1 - SAG / radius) / 8) * 8), 4)
        out = []
        for s in range(count):
            a = math.pi / 2 + 2 * math.pi * s / count
            sink = waves.sink(s % across / across) if waves else 0.0
            out.append(Station((0.0, 0.0), 0.0, (math.cos(a), math.sin(a)), sink, bool(waves) and s % across == 0))
        return out

    def place(self, station: Station, r: float, sunk: float = 0.0) -> tuple[float, float]:
        """Where a station lies on the ring at `r`, `sunk` metres behind it."""
        corner = min(self.corner, 0.5 * r) if self.shape != "round" else r
        x, y = ((r - corner) * c for c in station.toward)
        return (x + self.longer * station.past + (corner - sunk) * station.out[0], y + (corner - sunk) * station.out[1])

    def ring(self, r: float, widest: float) -> list[tuple[float, float]]:
        """The ring at `r` of a pot whose widest is at `widest`, as it is made but for its waves."""
        return [self.place(s, r) for s in self.stations(widest)]

    def farthest(self, r: float) -> float:
        """How far from the middle the ring at `r` comes: to its corners."""
        return r if self.shape == "round" else max(math.hypot(*spot) for spot in self.ring(r, r))

    def beside(self, r: float, angle: float, radius: float) -> float:
        """How far from the middle, towards `angle`, a round post of `radius` stands that touches the ring
        at `r` of a round or flat-faced pot: it touches the face it stands before."""
        if self.shape == "round":
            return r + radius
        turn = 2 * math.pi / {"hexagon": 6, "octagon": 8}[self.shape]
        off = (angle - math.pi / 2 + turn / 2) % turn - turn / 2
        return (r + radius) / math.cos(off)

    def fits(self, r: float) -> tuple[float, float]:
        """Half of what fits in the ring at `r` along X and Y: a round in a round or flat-faced one."""
        return (r + self.longer, r) if self.shape == "long" else (r, r)

    def reach(self, r: float) -> tuple[float, float]:
        """Half of what the ring at `r` measures along X and Y."""
        if self.shape == "round":
            return r, r
        if self.shape in ("hexagon", "octagon"):
            spots = self.ring(r, r)
            return max(x for x, _ in spots), max(y for _, y in spots)
        return r + self.longer, r


def _along(side: float, corner: float, waves: Waves | None, count: int, detail: Detail) -> list[tuple[float, float, bool]]:
    """(share of the way, sink, hard) of the points between two corners `side` apart: one by each corner,
    where the face is flat again, and those of its waves."""
    near = min(0.2, max(0.4 * corner, 0.002) / side)
    if not waves or count < 1:
        return [(near, 0.0, False), (1 - near, 0.0, False)]
    margin, across = max(near, 0.25 / (count + 0.5)), 2 * _steps_across(waves, detail)
    out = [(near / 2, 0.0, False)]
    for k in range(count * across + 1):
        end = k in (0, count * across)
        sink = 0.0 if end and waves.shape == "flutes" else waves.sink(k % across / across)
        out.append((margin + (1 - 2 * margin) * k / (count * across), sink, k % across == 0))
    return [*out, (1 - near / 2, 0.0, False)]


def shell(profile: Profile, footprint: Footprint, zones: Sequence[str] | str, detail: Detail = FULL,
          waves: Waves | None = None) -> Mesh:
    """The solid of a profile carried round a footprint, its waves pressed into the outside. `zones` is
    one role, or one for each step of the outline. UVs: U round it at its widest, V along the outline."""
    outline, top = profile.outline, profile.top
    widest = max(p.r for p in outline)
    stations = footprint.stations(widest, detail, waves)
    n = len(stations)
    mesh = revolve([(p.r, p.z) for p in outline], n, zones, sharp=[k for k, p in enumerate(outline) if p.sharp])
    verts, hard = [mesh.verts[0]], list(mesh.sharp)
    for k, p in enumerate(outline[1:-1], 1):
        deep = waves.depth * waves.reach(p.z) if waves and k <= top else 0.0
        verts += [(*footprint.place(s, p.r, deep * s.sink), p.z) for s in stations]
        if deep and k < top and waves.reach(outline[k + 1].z):
            hard += [(1 + (k - 1) * n + s, 1 + k * n + s) for s, at in enumerate(stations) if at.hard]
    verts.append(mesh.verts[-1])

    spots = [footprint.place(s, widest) for s in stations]
    u, v = [0.0], [0.0]
    for a, b in zip(spots, (*spots[1:], spots[0])):
        u.append(u[-1] + math.dist(a, b))
    for p, q in zip(outline, outline[1:]):
        v.append(v[-1] + math.dist((p.r, p.z), (q.r, q.z)))
    uvs = [((u[s], v[k]), (u[s + 1], v[k]), (u[s + 1], v[k + 1]), (u[s], v[k + 1])) if len(face) == 4
           else tuple(verts[i][:2] for i in face)
           for (k, s), face in zip(((k, s) for k in range(len(outline) - 1) for s in range(n)), mesh.faces)]
    return replace(mesh, verts=tuple(verts), uvs=tuple(uvs), sharp=tuple(hard))


def coarser_shell(profile: Profile, footprint: Footprint, zones: Sequence[str] | str, detail: Detail, wall: float,
                  waves: Waves | None = None, fixed: Callable[[Mesh, Rows], list[int]] | None = None) -> tuple[Mesh, Rows]:
    """The `shell` as `detail` leaves it, and the rows it then has. `fixed` says which of the full one's rows stay."""
    mesh, rows = shell(profile, footprint, zones, detail, waves), rows_of(profile)
    corners = None
    if footprint.shape != "round":
        stations = footprint.stations(max(p.r for p in profile.outline), detail, waves)
        corners = [s for s, station in enumerate(stations) if station.first]
    stay = fixed(mesh, rows) if fixed else []
    if waves:           # they end where they did
        low, _, _, high = ends = rows_at(rows, (waves.low, waves.low + waves.end, waves.high - waves.end, waves.high))
        stay += {*ends, max(1, low - 1), min(rows.top, high + 1)}       # and the wall beside them is plain at once
    return coarser(mesh, rows, detail, wall, stay, corners)
