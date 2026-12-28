"""Handles: what a hand takes a door or a drawer by, and where it is. Pure Python."""
import math
from dataclasses import dataclass, replace

from core.mesh import Vec3, sub

from .boards import Assembly
from .fronts import Front, hole
from .lines import Profile, curved
from .parts import FIRST, LAST, Bar, Slab, rests, sunk

# knobs, from the front out: (share of how far it stands off, thickness)
KNOBS: dict[str, Profile] = {
    "ball": ((0, 0.46), (0.22, 0.42), (0.36, 0.56), (0.52, 0.90), (0.70, 1.0), (0.88, 0.84), (1, 0.44)),
    "disc": ((0, 0.40), (0.55, 0.36), (0.64, 0.92), (0.72, 1.0), (0.92, 1.0), (1, 0.90)),
    "cone": ((0, 0.42), (0.10, 0.42), (0.88, 1.0), (1, 0.86)),
}
WIDE_DRAWER = 0.70      # a wider one has two handles, m
ACROSS = 0.020          # to either side of a handle, where the turn of a bowed face is read, m
REACH = 0.95            # how high the handles of a tall door are, m


def places(front: Front, kind: str) -> tuple[tuple[float, float], ...]:
    """Where its handles are: (x, z) of the middle of each."""
    x0, x1, z0, z1 = front.rect
    wide, tall = x1 - x0, z1 - z0
    if front.drawer:
        z = z0 + tall * (0.5 if tall < 0.26 or front.look in ("framed", "raised") else 0.62)
        if wide > WIDE_DRAWER and kind != "bar":
            return (x0 + 0.23 * wide, z), (x1 - 0.23 * wide, z)
        return ((x0 + x1) / 2, z),
    stile = front.parts[0]
    side = stile.half[0] if front.look not in ("flat", "reeded", "boarded", "slatted") else 0.026
    x = x1 - side if front.hinge == "left" else x0 + side
    if z0 > 0.75:                           # an upper case's: low on the door
        z = z0 + min(0.22 * tall, 0.20)
    else:
        z = REACH + 0.06 if z1 > 1.35 else z1 - min(0.30 * tall, 0.14)
    return (x, min(max(z, z0 + 0.3 * min(tall, 0.25)), z1 - 0.3 * min(tall, 0.25))),


def kind_for(handle: str, front: Front) -> str:
    """A door beside drawers with cups or bails has a knob."""
    return "knob" if handle in ("cup", "bail") and not front.drawer else handle


@dataclass(frozen=True)
class Spot:
    """A place on a front that a handle is fixed to. Where the face is bowed, the handle turns with it."""

    at: Vec3
    front: Front
    slope: float                # how much further back the face is for each metre to the right
    proud: float                # how far the frame round a panel stands out before it

    def place(self, along: float, up: float, out: float) -> Vec3:
        """A point so far to the right along the face, up, and out before it."""
        long = math.hypot(1.0, self.slope)
        c, s = 1.0 / long, self.slope / long
        x, y, z = self.at
        return x + along * c + out * s, y + along * s - out * c, z + up

    def holder(self, along: float = 0.0, up: float = 0.0) -> tuple[str, float, float]:
        """(the part of the front that is there, how far its face lies behind this handle's plane, how thick it is)."""
        x, y, z = self.place(along, up, 0.0)
        name, face, thick = surface_at(self.front, x, z)
        return name, face - y, thick


def make_handles(asm: Assembly, handle: str, draws: tuple[float, ...], knob: str, front: Front, lap: float = 0.0) -> tuple[Vec3, ...]:
    """Adds a front's handles; gives where a hand takes it: on the handle, in the hole, at the edge under the gap, or on its
    face where it has none of them. `handle`: knob, bar, cup, ring, bail, recess, cutout, channel or none; `draws`: three shares, 0 to 1, that
    its sizes are; `knob`: a row of KNOBS. `lap`: how far a sliding door goes behind the next."""
    kind = kind_for(handle, front)
    x0, x1, z0, z1 = front.rect
    if kind == "channel" and front.look != "glass":         # a glazed door goes up to the head of its opening
        return ((x0 + x1) / 2, front.y0, z1),
    if kind == "cutout":
        x, z = hole(front.rect, "head" if front.drawer else "right" if front.hinge == "left" else "left")
        return (x, front.y0, z),
    spots = places(front, kind)
    room = 1.0                              # to the nearer edge of what it is let into
    if front.slides:
        side = front.parts[0].half[0] if front.look in ("cane", "framed", "raised") else 0.045
        side += 0.0 if front.first or front.last else lap / 2      # in the middle of what the door before it leaves to see
        room = side - 0.006 - (0.0 if front.first or front.last else lap)
        spots = ((x1 - side if front.last else x0 + side, spots[0][1]),)
    out = []
    for n, (x, z) in enumerate(spots):
        _, y, _ = surface_at(front, x, z)
        spot = Spot((x, y, z), front, _slope(front, x, z), 0.0 if front.look == "flat" else max(0.0, y - front.y0))
        tag = f"handle {front.name.removeprefix('front ')}.{n}"
        if kind == "knob":
            pull = _knob(asm, tag, spot, 0.026 + 0.010 * draws[0], 0.022 + 0.008 * draws[1], KNOBS[knob])
        elif kind == "bar":
            span = 0.36 * (x1 - x0) if front.drawer else min(0.40 * (z1 - z0), 0.28)
            length = min(max(0.096, span), 0.34 if front.drawer else 0.28)
            if not front.drawer:            # its head stays under the door's
                spot = replace(spot, at=(x, y, max(min(z, z1 - 0.025 - length / 2), z0 + 0.025 + length / 2)))
            pull = _bar(asm, tag, spot, length, draws)
        elif kind == "cup":
            pull = _cup(asm, tag, spot, 0.076 + 0.024 * draws[0])
        elif kind == "ring":
            r = 0.019 + 0.006 * draws[0]
            pull = _ring(asm, tag, spot, r if front.drawer else min(r, abs(x - front.rect[front.hinge == "left"]) - 0.002))
        elif kind == "bail":
            pull = _bail(asm, tag, spot, 0.070 + 0.026 * draws[0])
        elif kind == "recess":
            pull = _stud(asm, tag, spot, 0.0, 0.0014, 0.5, ((0, 1.0), (1, 1.0)), 2 * min(0.014 + 0.004 * draws[0], room), sides=16)
        else:
            pull = spot.at
        out.append(pull)
    return tuple(out)


def _slope(front: Front, x: float, z: float) -> float:
    """How a bowed face turns to a side at a place; 0 for any other."""
    if not front.bowed:
        return 0.0
    (_, a, _), (_, b, _) = (surface_at(front, x + k * ACROSS, z) for k in (-1, 1))
    return (b - a) / (2 * ACROSS)


def surface_at(front: Front, x: float, z: float) -> tuple[str, float, float]:
    """(the part of a front that stands at a place, where its face is there, how thick it is)."""
    best = None
    for p in front.parts:
        if not isinstance(p, Slab):
            continue
        u, v, w = p.origin
        if p.normal[1] < -0.5:              # upright, its face to the front
            if abs(x - u) < p.half[0] and abs(z - w) < p.half[1] and (best is None or v - p.thick < best[1]):
                best = p.name, v - p.thick, p.thick
        elif p.normal[2] > 0.5 and abs(x - u) < p.half[0] and w < z < w + p.thick:     # an outline in plan
            ys = [v + a[1] + (b[1] - a[1]) * (x - u - a[0]) / (b[0] - a[0]) for a, b in zip(p.outline, (*p.outline[1:], p.outline[0]))
                  if (a[0] > x - u) != (b[0] > x - u)]
            return p.name, min(ys), max(ys) - min(ys)
    if best is None:
        raise ValueError(f"{front.name}: nothing to fix a handle to at {x:.3f}, {z:.3f}")
    return best


def _stud(asm: Assembly, name: str, spot: Spot, along: float, out: float, sink: float, profile: Profile, thick: float, sides: int = 12,
          joins: tuple = ()) -> Vec3:
    """A round piece that stands `out` from the plane of its handle and goes into the front by the share `sink` of its thickness. Gives
    the middle of its head."""
    holder, behind, deep = spot.holder(along)
    path = [spot.place(along, 0.0, -behind - sink * deep), *(spot.place(along, 0.0, (out + behind) * t - behind) for t, _ in profile)]
    asm.add(Bar(name, "handle", tuple(path), thick, thick, (0.0, 0.0, 1.0), (sunk(holder, FIRST), *joins), True, (profile[0][1], *(q for _, q in profile)),
                sides=sides, solid=True))
    return path[-1]


def _knob(asm: Assembly, name: str, spot: Spot, wide: float, out: float, profile: Profile) -> Vec3:
    return _stud(asm, name, spot, 0.0, out, 0.6, profile, wide)


def _bar(asm: Assembly, name: str, spot: Spot, length: float, draws: tuple[float, ...]) -> Vec3:
    """A rod on two posts: level on a drawer, upright on a door."""
    level = spot.front.drawer
    round_, t, off, over = draws[1] < 0.55, 0.009 + 0.003 * draws[2], 0.026 + 0.006 * draws[0] + spot.proud, (0.0 if draws[1] > 0.3 else 0.022)

    def place(way: float, out: float) -> Vec3:
        return spot.place(way, 0.0, out) if level else spot.place(0.0, way, out)
    half = length / 2
    asm.add(Bar(name, "handle", (place(-half, off), place(half, off)), t, t, sub(place(0.0, -1.0), place(0.0, 0.0)), (), round_, eased=(FIRST, LAST), sides=10,
                edge=0.0015, solid=True))
    for n, k in enumerate((-1, 1)):
        way = k * (half - over - 0.7 * t)
        holder, behind, deep = spot.holder(*((way, 0.0) if level else (0.0, way)))
        asm.add(Bar(f"{name} post {n}", "handle", (place(way, -behind - 0.6 * deep), place(way, off)), 0.72 * t, 0.72 * t, (0.0, 0.0, 1.0),
                    (sunk(holder, FIRST), sunk(name, LAST)), round_, sides=8, edge=0.001, solid=True))
    return place(0.0, off)


def _cup(asm: Assembly, name: str, spot: Spot, wide: float) -> Vec3:
    """A half round shell, open below: solid here, as its inside is seen by nobody who stands."""
    turn = [math.pi * k / 8 for k in range(9)]
    h = 0.40 * wide
    line = tuple((wide / 2 * math.cos(a), h * (math.sin(a) ** 0.8) - 0.5 * h) for a in turn)
    out, (holder, _, _) = 0.022, spot.holder()
    asm.add(Slab(name, "handle", spot.place(0.0, 0.0, -0.0005), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), line, 0.009, (rests(holder),), 0.004, dish=0.009 - out, grain="x"))
    return spot.place(0.0, 0.0, out / 2)


def _ring(asm: Assembly, name: str, spot: Spot, r: float) -> Vec3:
    """A ring that hangs from a stud on a plate."""
    plate = f"{name} plate"
    _stud(asm, plate, spot, 0.0, 0.003, 0.4, ((0, 1.0), (1, 0.92)), 1.25 * r, sides=14)
    _stud(asm, f"{name} stud", spot, 0.0, 0.013 + spot.proud, 0.6, ((0, 0.8), (0.5, 0.8), (0.8, 1.0), (1, 0.7)), 0.010, 8, (rests(plate, 0.02),))
    t, out = 0.0036, 0.0085 + spot.proud
    line = tuple(spot.place(r * math.sin(a), -r + 0.001 + r * math.cos(a), out) for a in (2 * math.pi * k / 18 for k in range(18)))
    asm.add(Bar(name, "handle", line, t, t, sub(spot.place(0.0, 0.0, -1.0), spot.at), (rests(f"{name} stud", 0.01),), True, closed=True, sides=6, solid=True))
    return line[9]


def _bail(asm: Assembly, name: str, spot: Spot, wide: float) -> Vec3:
    """A bent rod that hangs between two studs."""
    out, drop, half = 0.017 + spot.proud, 0.34 * wide, wide / 2
    studs = [f"{name} stud {n}" for n in range(2)]
    for stud, k in zip(studs, (-1, 1)):
        _stud(asm, stud, spot, k * half, out, 0.6, ((0, 1.0), (0.12, 1.0), (0.2, 0.5), (0.62, 0.5), (0.72, 0.8), (1, 0.6)), 0.016, 10)
    line = curved([spot.place(a * half, -b * drop, c * out) for a, b, c in ((-1, 0, 0.76), (-0.98, 0.62, 1.0), (-0.5, 0.98, 1.1), (0, 1, 1.1), (0.5, 0.98, 1.1),
                                                                          (0.98, 0.62, 1.0), (1, 0, 0.76))], 3)
    asm.add(Bar(name, "handle", line, 0.0055, 0.0055, sub(spot.place(0.0, 0.0, -1.0), spot.at), (sunk(studs[0], FIRST, 0.02), sunk(studs[1], LAST, 0.02)), True,
                sides=8, solid=True))
    return spot.place(0.0, -drop, 1.1 * out)
