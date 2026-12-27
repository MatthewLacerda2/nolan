"""Handles: what a hand takes a door or a drawer by, and where it is. Pure Python."""
import math

from core.furniture.lines import Profile, curved
from core.furniture.parts import FIRST, LAST, Bar, Slab, rests, sunk
from core.mesh import Vec3, add, scale
from core.streams import Streams

from .boards import Assembly
from .fronts import Front
from .structure import Variants

# knobs, from the front out: (share of how far it stands off, thickness)
KNOBS: dict[str, Profile] = {
    "ball": ((0, 0.46), (0.22, 0.42), (0.36, 0.56), (0.52, 0.90), (0.70, 1.0), (0.88, 0.84), (1, 0.44)),
    "disc": ((0, 0.40), (0.55, 0.36), (0.64, 0.92), (0.72, 1.0), (0.92, 1.0), (1, 0.90)),
    "cone": ((0, 0.42), (0.10, 0.42), (0.88, 1.0), (1, 0.86)),
}
WIDE_DRAWER = 0.70      # a wider one has two handles, m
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


def kind_for(v: Variants, front: Front) -> str:
    """A door beside drawers with cups or bails has a knob."""
    return "knob" if v.handle in ("cup", "bail") and not front.drawer else v.handle


def make_handles(asm: Assembly, v: Variants, seeded: Streams, front: Front, lap: float = 0.0) -> tuple[Vec3, ...]:
    """Adds a front's handles; gives where a hand takes it. `lap`: how far a sliding door goes behind the next."""
    kind, size = kind_for(v, front), seeded("handle")
    draws = [size.share() for _ in range(3)]
    shape = seeded("knob").pick({"ball": 3, "disc": 2, "cone": 1} if v.handle_of != "steel" else {"ball": 1, "disc": 2, "cone": 1})
    spots = places(front, kind)
    room = 1.0                              # to the nearer edge of what it is let into
    if front.slides:
        x0, x1, _, _ = front.rect
        side = front.parts[0].half[0] if front.look in ("cane", "framed", "raised") else 0.045
        side += 0.0 if front.first or front.last else lap / 2      # in the middle of what the door before it leaves to see
        room = side - 0.006 - (0.0 if front.first or front.last else lap)
        spots = ((x1 - side if front.last else x0 + side, spots[0][1]),)
    out = []
    for n, (x, z) in enumerate(spots):
        holder, y, sink = _surface(front, x, z)
        at = (x, y, z)
        tag = f"handle {front.name[6:]}.{n}" if front.name.startswith("front ") else f"handle {front.name}.{n}"
        proud = max(0.0, y - front.y0)          # how far the frame round a panel stands out before it
        if kind == "knob":
            _knob(asm, tag, holder, at, sink, 0.026 + 0.010 * draws[0], 0.022 + 0.008 * draws[1], KNOBS[shape])
        elif kind == "bar":
            x0, x1, z0, z1 = front.rect
            span = 0.36 * (x1 - x0) if front.drawer else min(0.40 * (z1 - z0), 0.28)
            length = min(max(0.096, span), 0.34 if front.drawer else 0.28)
            if not front.drawer:            # its head stays under the door's
                at = (x, y, max(min(z, z1 - 0.025 - length / 2), z0 + 0.025 + length / 2))
            _bar(asm, tag, front, at, length, draws, proud)
        elif kind == "cup":
            _cup(asm, tag, holder, at, 0.076 + 0.024 * draws[0])
        elif kind == "ring":
            r = 0.019 + 0.006 * draws[0]
            _ring(asm, tag, holder, at, sink, r if front.drawer else min(r, abs(x - front.rect[front.hinge == "left"]) - 0.002), proud)
        elif kind == "bail":
            _bail(asm, tag, front, at, sink, 0.070 + 0.026 * draws[0], proud)
        elif kind == "recess":
            r = min(0.014 + 0.004 * draws[0], room)
            asm.add(_stud(tag, at, 0.0014, 0.5 * sink, ((0, 1.0), (1, 1.0)), 2 * r, holder, sides=16))
        out.append((x, y, z))
    if front.look == "flat" and v.handle in ("channel", "cutout") or not out:
        out = [((front.rect[0] + front.rect[1]) / 2, front.y0, front.rect[3])]
    return tuple(out)


def _surface(front: Front, x: float, z: float) -> tuple[str, float, float]:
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


def _stud(name: str, at: Vec3, out: float, sink: float, profile: Profile, thick: float, holder: str, sides: int = 12, joins: tuple = ()) -> Bar:
    """A round piece that stands `out` from the front and goes `sink` into it."""
    first = profile[0][1]
    path = [(at[0], at[1] + sink, at[2]), *((at[0], at[1] - out * t, at[2]) for t, _ in profile)]
    return Bar(name, "handle", tuple(path), thick, thick, (0.0, 0.0, 1.0), (sunk(holder, FIRST), *joins), True, (first, *(q for _, q in profile)), sides=sides,
               solid=True)


def _knob(asm: Assembly, name: str, holder: str, at: Vec3, sink: float, wide: float, out: float, profile: Profile) -> None:
    asm.add(_stud(name, at, out, 0.6 * sink, profile, wide, holder))


def _bar(asm: Assembly, name: str, front: Front, at: Vec3, length: float, draws: list[float], proud: float) -> None:
    """A rod on two posts: level on a drawer, upright on a door."""
    along: Vec3 = (1.0, 0.0, 0.0) if front.drawer else (0.0, 0.0, 1.0)
    round_, t, off, over = draws[1] < 0.55, 0.009 + 0.003 * draws[2], 0.026 + 0.006 * draws[0] + proud, (0.0 if draws[1] > 0.3 else 0.022)
    half = length / 2
    rod = Bar(name, "handle", tuple(add(add(at, (0.0, -off, 0.0)), scale(along, k * half)) for k in (-1, 1)),
              t, t, (0.0, 1.0, 0.0), (), round_, eased=(FIRST, LAST), sides=10, edge=0.0015, solid=True)
    asm.add(rod)
    for n, k in enumerate((-1, 1)):
        spot = add(at, scale(along, k * (half - over - 0.7 * t)))
        to, y, deep = _surface(front, spot[0], spot[2])
        path = ((spot[0], y + 0.6 * deep, spot[2]), (spot[0], at[1] - off, spot[2]))
        asm.add(Bar(f"{name} post {n}", "handle", path, 0.72 * t, 0.72 * t, (0.0, 0.0, 1.0), (sunk(to, FIRST), sunk(name, LAST)), round_, sides=8,
                    edge=0.001, solid=True))


def _cup(asm: Assembly, name: str, holder: str, at: Vec3, wide: float) -> None:
    """A half round shell, open below: solid here, as its inside is seen by nobody who stands."""
    turn = [math.pi * k / 8 for k in range(9)]
    h = 0.40 * wide
    line = tuple((wide / 2 * math.cos(a), h * (math.sin(a) ** 0.8) - 0.5 * h) for a in turn)
    out = 0.022
    asm.add(Slab(name, "handle", (at[0], at[1] + 0.0005, at[2]), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), line, 0.009, (rests(holder),), 0.004, dish=0.009 - out, grain="x"))


def _ring(asm: Assembly, name: str, holder: str, at: Vec3, sink: float, r: float, proud: float) -> None:
    """A ring that hangs from a stud on a plate."""
    plate = f"{name} plate"
    asm.add(_stud(plate, at, 0.003, 0.4 * sink, ((0, 1.0), (1, 0.92)), 1.25 * r, holder, sides=14),
            _stud(f"{name} stud", at, 0.013 + proud, 0.6 * sink, ((0, 0.8), (0.5, 0.8), (0.8, 1.0), (1, 0.7)), 0.010, holder, 8, (rests(plate, 0.02),)))
    t, y = 0.0036, at[1] - 0.0085 - proud
    line = tuple((at[0] + r * math.sin(a), y, at[2] - r + 0.001 + r * math.cos(a)) for a in (2 * math.pi * k / 18 for k in range(18)))
    asm.add(Bar(name, "handle", line, t, t, (0.0, 1.0, 0.0), (rests(f"{name} stud", 0.01),), True, closed=True, sides=6, solid=True))


def _bail(asm: Assembly, name: str, front: Front, at: Vec3, sink: float, wide: float, proud: float) -> None:
    """A bent rod that hangs between two studs."""
    x, y, z = at
    out, drop, half = 0.017 + proud, 0.34 * wide, wide / 2
    studs = []
    for n, k in enumerate((-1, 1)):
        holder, face, _ = _surface(front, x + k * half, z)          # each on the bow of its front
        stud = _stud(f"{name} stud {n}", (x + k * half, face, z), out + face - y, 0.6 * sink, ((0, 1.0), (0.12, 1.0), (0.2, 0.5), (0.62, 0.5), (0.72, 0.8), (1, 0.6)), 0.016, holder, 10)
        studs.append(stud.name)
        asm.add(stud)
    line = curved([(x - half, y - 0.76 * out, z), (x - 0.98 * half, y - 1.0 * out, z - 0.62 * drop), (x - 0.5 * half, y - 1.1 * out, z - 0.98 * drop), (x, y - 1.1 * out, z - drop),
                   (x + 0.5 * half, y - 1.1 * out, z - 0.98 * drop), (x + 0.98 * half, y - 1.0 * out, z - 0.62 * drop), (x + half, y - 0.76 * out, z)], 3)
    asm.add(Bar(name, "handle", line, 0.0055, 0.0055, (0.0, 1.0, 0.0), (sunk(studs[0], FIRST, 0.02), sunk(studs[1], LAST, 0.02)), True, sides=8, solid=True))

