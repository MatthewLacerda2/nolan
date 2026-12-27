"""The back of a seat: the leaning, curving surface it lies in, and what fills it. Pure Python.

`Field` is that surface. A filling takes the names of the parts that hold it: the two posts at its sides,
or what is under and over it.
"""
import math
from dataclasses import dataclass

from core.furniture.lines import curved, rounded
from core.furniture.parts import FIRST, LAST, Bar, Joint, Shape, Slab, Weave, rests, sunk
from core.mesh import Vec3, add, scale
from core.streams import Streams

from .structure import Variants

X: Vec3 = (1.0, 0.0, 0.0)


@dataclass(frozen=True)
class Field:
    """A place in it is (u, v): metres to the left of the middle, and up along the lean from the seat's top."""

    y: float                    # of its foot, at its sides
    z: float
    lean: float                 # radians
    low: float                  # half its width at the foot
    high: float                 # and at the top
    top: float                  # the length up along it
    curve: float                # how far its middle stands behind its sides

    @property
    def up(self) -> Vec3:
        return (0.0, math.sin(self.lean), math.cos(self.lean))

    @property
    def behind(self) -> Vec3:
        return (0.0, math.cos(self.lean), -math.sin(self.lean))

    def half(self, v: float) -> float:
        return self.low + (self.high - self.low) * max(0.0, min(1.0, v / self.top))

    def at(self, u: float, v: float, out: float = 0.0) -> Vec3:
        """`out` is how far behind the surface."""
        out += self.curve * (1.0 - (u / self.half(v)) ** 2)
        return add((u, self.y, self.z), add(scale(self.up, v), scale(self.behind, out)))

    def sunk(self, u: float, sink: float) -> float:
        """The v at which a place of the back lies `sink` under the level of its foot, wherever u is: its
        middle, being further back, is lower."""
        return (self.curve * (1.0 - (u / self.low) ** 2) * math.sin(self.lean) - sink) / math.cos(self.lean)

    def facing(self, u: float, v: float) -> Vec3:
        """The direction square to it at a place, to the front."""
        slope = 2 * self.curve * u / self.half(v) ** 2
        size = math.hypot(1.0, slope)
        return add(scale(X, -slope / size), scale(self.behind, -1.0 / size))

    def across(self, v: float, out: float = 0.0, arch: float = 0.0, over: float = 0.0, steps: int = 12
               ) -> tuple[Vec3, ...]:
        """A line from side to side, `over` past each and `arch` higher in the middle."""
        h = self.half(v)
        us = [(h + over) * (2 * k / steps - 1) for k in range(steps + 1)]
        return tuple(self.at(u, v + arch * (1 - (u / (h + over)) ** 2) ** 2, out) for u in us)      # level at its ends


def crest(f: Field, v: float, tall: float, thick: float, left: str, right: str, name: str = "crest",
          over: float | None = None, short: float = 0.0, arch: float = 0.0, role: str = "back") -> Bar:
    """A curved rail across the back: sunk in the posts, its ends `short` of
    their middles; or, `over` past them, on top of them, which are
    sunk in it."""
    ends = () if over is None else (FIRST, LAST)
    joins = () if ends else (sunk(left, FIRST), sunk(right, LAST))
    return Bar(name, role, f.across(v, arch=arch, over=-short if over is None else over), thick, tall, f.up, joins, round=False,
               eased=ends, edge=min(0.006, 0.3 * thick))


def places(count: int, reach: float) -> list[float]:
    """Evenly across, the outermost `reach` from the middle."""
    return [0.0] if count == 1 else [reach * (2 * k / (count - 1) - 1) for k in range(count)]


def uprights(f: Field, count: int, reach: float, v0: float, v1: float, low: str, high: str, width: float, thick: float,
             name: str, role: str = "back", spindle: tuple | None = None) -> list[Bar]:
    """Slats, or `spindle`s of a profile, from what is under them to what is over."""
    out = []
    for k, u in enumerate(places(count, reach)):
        a, b = f.at(u * f.half(v0), v0 if v0 > 0 else f.sunk(u * f.low, -v0)), f.at(u * f.half(v1), v1)
        joins = (sunk(low, FIRST), sunk(high, LAST))
        if spindle:
            path, sizes = tuple(add(a, scale(add(b, scale(a, -1)), t)) for t, _ in spindle), tuple(s for _, s in spindle)
            out.append(Bar(f"{name} {k}", role, path, width, width, joins=joins, sizes=sizes, sides=8))
        else:
            out.append(Bar(f"{name} {k}", role, (a, b), width, thick, f.facing(u * f.half(v0), v0), joins, round=False,
                           edge=0.002))
    return out


def sheet(f: Field, v0: float, v1: float, thick: float, joins: tuple[Joint, ...], inset: tuple[float, float], corner: float = 0.0,
          weave: dict | None = None, role: str = "back", name: str = "panel", crown: float = 0.0, edge: float = 0.003
          ) -> Slab:
    """A panel or a woven sheet between v0 and v1, `inset` from the field's sides there."""
    middle, h = (v0 + v1) / 2, (v1 - v0) / 2
    a, b = f.half(v0) - inset[0], f.half(v1) - inset[1]
    if corner:                      # room for the edge to be rounded in it
        corner = max(corner, edge + 0.002)
    outline = rounded(((-a, -h), (a, -h), (b, h), (-b, h)), (0, 0, corner, corner), 0.03)
    # the slab's middle surface lies in the field
    half = max(a, b)
    rise = f.curve * (half / f.half(middle)) ** 2
    origin = f.at(0.0, middle, thick / 2)
    # it stands out to the front, so a hollow back sinks from the height of its sides to its middle
    origin = add(origin, scale(f.behind, -rise))
    return (Weave if weave else Slab)(name, role, origin, X, f.up, outline, thick, joins, edge, (-rise, 0.0), -crown,
                                      **(weave or {}))


def crossed(f: Field, v0: float, v1: float, width: float, thick: float, left: str, right: str, bays: int = 1, low: str = "",
            high: str = "", over: float = 0.0) -> list[Bar]:
    """An X from post to post, one leg of it before the other. Of several `bays` each has one, between posts of its own
    that go from the rail `low` to the rail `high`, each `over` past the X."""
    if bays > 1:
        out, square = [], 1.25 * width
        at = [f.half(0.0) * (2 * k / bays - 1) for k in range(1, bays)]
        out += [Bar(f"mid post {k}", "back", (f.at(u, v0 - over), f.at(u, v1 + over)), square, 3.2 * thick, scale(f.behind, -1.0),
                    (sunk(low, FIRST), sunk(high, LAST)), round=False) for k, u in enumerate(at)]
        names = (left, *(p.name for p in out), right)
        for n in range(bays):
            for k, (a, b) in enumerate(((v0, v1), (v1, v0))):
                off = (k - 0.5) * thick
                joins = (sunk(names[n], FIRST), sunk(names[n + 1], LAST)) + ((rests(f"cross {n} 0"),) if k else ())
                line = tuple(f.at(at[m - 1] if 0 < m < bays else math.copysign(f.half(w), m - 0.5), w, off)
                             for m, w in ((n, a), (n + 1, b)))
                out.append(Bar(f"cross {n} {k}", "back", line, width, thick, scale(f.behind, -1.0), joins, round=False, edge=0.002))
        return out
    out = []
    for k, (a, b) in enumerate(((v0, v1), (v1, v0))):
        off = (k - 0.5) * thick
        us = [2 * i / 8 - 1 for i in range(9)]
        path = [f.at(u * f.half(a + (b - a) * (u + 1) / 2), a + (b - a) * (u + 1) / 2, off) for u in us]
        joins = (sunk(left, FIRST), sunk(right, LAST)) + ((rests("cross 0"),) if k else ())
        out.append(Bar(f"cross {k}", "back", tuple(path), width, thick, scale(f.behind, -1.0), joins, round=False, edge=0.002,
                       sizes=(0.8, 0.9, *(1.0,) * 5, 0.9, 0.8)))
    return out


def splat(f: Field, v0: float, v1: float, wide: float, thick: float, low: str, high: str, shape: str) -> Slab:
    """One broad board up the middle, its sides cut to a `shape`."""
    shapes = {"vase": ((0.62, 0.0), (0.5, 0.1), (0.36, 0.2), (0.5, 0.33), (0.86, 0.5), (1.0, 0.63), (0.8, 0.78), (0.62, 0.86),
                       (0.8, 0.95), (0.85, 1.0)),
              "fiddle": ((0.8, 0.0), (0.66, 0.12), (0.5, 0.25), (0.45, 0.4), (0.7, 0.55), (0.95, 0.68), (1.0, 0.82),
                         (0.92, 1.0)),
              "plain": ((0.85, 0.0), (0.9, 0.33), (0.95, 0.66), (1.0, 1.0))}[shape]
    h, middle = (v1 - v0) / 2, (v0 + v1) / 2
    side = [(u, w) for u, w, _ in curved([(wide / 2 * a, h * (2 * t - 1), 0.0) for a, t in shapes], 3)]
    # a place of the side nearer to the foot or the head than the rim is round would be drawn in past it
    side = [side[0], *(p for p in side[1:-1] if h - abs(p[1]) > 2 * SPLAT_EDGE), side[-1]]
    end = side[0][0], side[-1][0]
    outline = (*((end[0] * (2 * k / STRIPS - 1), -h) for k in range(STRIPS)), *side,
               *((end[1] * (1 - 2 * k / STRIPS), h) for k in range(1, STRIPS)), *((-u, v) for u, v in side[:0:-1]))
    rise = f.curve * (wide / 2 / f.half(middle)) ** 2
    origin = add(f.at(0.0, middle, thick / 2), scale(f.behind, -rise))
    return Slab("splat", "back", origin, X, f.up, outline, thick, (rests(low, 0.03), rests(high, 0.03)), SPLAT_EDGE,
                (-rise, 0.0), strips=STRIPS)


# ---------- the filling -------------------------------------------------------

@dataclass(frozen=True)
class Holders:
    """What a filling is held by, and its room."""

    left: str
    right: str
    post: float                 # the thickness of the posts at the sides
    rail: float                 # and of the rails that this makes between them
    crest: float                # and of the one on top
    low: float                  # where the filling starts, up from the seat's top
    seat: str | None = None     # uprights stand in the seat itself, from `sink` under its top; else on a rail
    sink: float = 0.0
    arm: float | None = None    # how far up the arms meet the posts
    high: str | None = None     # what is over it, where that is there already; else a crest is made
    taper: float = 1.0          # the posts' thickness at the top, over that at the seat
    corner: float = 0.0         # how round the corners of that are, which uprights and panels keep off
    rungs: int = 1              # the fewest slats across, where the back has room for them
    over: float | None = None   # a made crest sits on the posts, this far past them; None: between them


WEAVES: dict[str, dict] = {"plain": {"pitch": 0.016, "strand": 0.9}, "checked": {"pitch": 0.016, "strand": 0.9, "checks": True},
                           "open": {"pitch": 0.013, "strand": 0.55},
                           "broad": {"pitch": 0.032, "strand": 0.93},      # of a sofa, whose cushions hide most of it
                           "upright": {"pitch": 0.026, "strand": 0.31, "ways": (0,)}, "across": {"pitch": 0.026, "strand": 0.31, "ways": (1,)}}
WOVEN = ("woven", "cords", "lines")     # backs of a weave, or of cords strung up or across a frame
SPLATS = ("vase", "fiddle", "plain")
STRIPS = 4                      # across a splat, which bends that way
SPLAT_EDGE = 0.003              # the rounding of a splat's rim, m
RUNG = 0.52                     # how thick the slats of a ladder are, over a rail
GROOVE = 0.004                  # how deep a panel sits in the posts and rails round it, m


def fill(v: Variants, f: Field, h: Holders, seeded: Streams) -> list[Shape]:
    """The back's own parts, by `v.back`."""
    size = seeded("back rails")
    share, arch, slim = size.draw((0.0, 1.0)), size.draw((0.0, 0.022)), size.draw((0.8, 1.0))
    round_rails = v.build == "tube"
    rails = "frame" if v.back in WOVEN else "back"         # what a weave is stretched in is not woven
    if h.post < 0.015:          # a flat bar is too thin to hold a rail that rises from it
        arch = 0.0
    if v.back == "ladder":
        return _rungs(f, h, seeded, share, arch)
    tall = 0.048 + 0.05 * share if v.back != "open" else 0.075 + 0.07 * share
    if v.back in ("panel", *WOVEN):
        tall, arch = 0.75 * tall, 0.0
    if v.back == "cross" and v.persons > 1:         # posts of one height end in the crest
        arch = 0.0
    arch = min(arch, 0.28 * tall)           # what ends in the crest's middle line stays in it
    parts: list[Shape] = []
    top = f.top - (h.post if h.high else tall) / 2
    if not h.high:
        parts.append(crest(f, top, tall, h.crest, h.left, h.right, over=h.over, short=0.22 * h.post, arch=arch, role=rails))
    high = h.high or "crest"
    edge = h.high and h.post / 2 or tall / 2            # from `top` to the underside of what is there

    def low_rail(at: float, size: float) -> tuple[str, float]:
        if h.arm is not None and abs(at - h.arm) < size / 2 + 0.022:
            at = h.arm + (size / 2 + 0.022) * (1 if at > h.arm else -1)
        if round_rails:
            parts.append(Bar("low rail", "frame", f.across(at), h.rail, h.rail, f.up,
                             (sunk(h.left, FIRST), sunk(h.right, LAST))))
        else:
            thick = max(h.rail * slim, 0.0125 if v.back == "spindles" else 0.0)     # a spindle's foot goes in whole
            parts.append(crest(f, at, size, thick, h.left, h.right, "low rail", short=0.22 * h.post, role=rails))
        return "low rail", at
    if v.back == "open":
        if f.top - tall - h.low > 0.2 or h.high:
            low_rail(h.low + (0.45 + 0.15 * share) * (top - h.low), 0.03 + 0.012 * share)
        return parts
    if v.back in ("slats", "spindles", "splat"):
        if h.seat:
            low, v0 = h.seat, -h.sink
        else:
            low, v0 = low_rail(h.low, 0.035 + 0.02 * share)
        room = f.half(h.low) - h.post / 2
        if v.back == "splat":
            wide = 2 * room * (0.36 + 0.2 * share)
            shape = seeded("splat shape").pick(SPLATS if v.frame in ("wood", "paint") else ("plain",))
            low_top = 0.0 if low == h.seat else v0 + (0.035 + 0.02 * share) / 2
            parts.append(splat(f, low_top - 0.006, top - edge + 0.006 + (arch if not h.high else 0.0), wide,
                               0.45 * h.rail, low, high, shape))
            return parts
        parts += _uprights(v, f, h, seeded, room, v0, top, low, high, arch)
        return parts
    if v.back == "cross":
        _, at = low_rail(h.low, 0.04)
        wide = min(0.026 + 0.010 * share, 1.8 * h.taper * h.post)       # its ends go into a slim post whole
        gap = 0.62 * wide + 0.004
        parts += crossed(f, at + 0.02 + gap, top - edge - gap, wide, 0.28 * h.rail, h.left, h.right, v.persons, "low rail", high,
                         gap + 0.012)
        return parts
    # a panel or a woven sheet in a frame
    side = max(0.014, 0.5 * h.post)
    held = (rests(h.left, side), rests(h.right, side), rests(high, 0.03))
    if round_rails:
        (low, at), half = low_rail(h.low, h.rail), h.rail / 2
    else:
        (low, at), half = low_rail(h.low, 0.035), 0.0175
    held = tuple(dict.fromkeys((*held, rests(low, 0.03))))
    v0, v1 = at + half - GROOVE, top - edge + GROOVE
    groove = GROOVE if h.arm is None else min(GROOVE, 0.23 * h.post)        # an arm ends in the same post
    inset = tuple(h.post / 2 * (1 - (1 - h.taper) * w / f.top) - groove for w in (v0, v1))
    corner = 0.6 * max(0.0, h.corner - h.post / 2)      # less round than the tube's, to go under it all along the bend
    if v.back in WOVEN:
        parts.append(sheet(f, v0, v1, 0.006 if v.back == "woven" else 0.008, held, inset, corner, weave=WEAVES[v.weave]))
    elif v.seat == "pad":
        parts.append(sheet(f, v0, v1, min(0.026, (0.6 if h.arm else 1.5) * h.rail), held, inset, corner, role="pad", crown=0.012,
                           edge=0.009))
    else:
        parts.append(sheet(f, v0, v1, 0.45 * h.rail, held, inset, corner))
    return parts


def _uprights(v: Variants, f: Field, h: Holders, seeded: Streams, room: float, v0: float, top: float, low: str, high: str,
              arch: float) -> list[Bar]:
    """Slats or spindles, as many as go in at a real spacing."""
    some = seeded("uprights")
    wide, share = some.draw((0.0, 1.0)), some.draw((0.0, 1.0))
    if v.back == "spindles":
        thick = 0.010 + 0.003 * wide
        count = max(4, round(2 * room / (0.042 + 0.018 * share)) - 1)
        shape = seeded("spindle shape").pick(("plain", "swelled", "turned") if v.frame in ("wood", "paint") else ("plain",))
        spindle = {"plain": ((0, 1.0), (1, 0.85)),
                   "swelled": ((0, 0.8), (0.18, 1.15), (0.34, 1.35), (0.55, 1.15), (0.8, 0.9), (1, 0.75)),
                   "turned": ((0, 0.8), (0.12, 0.9), (0.24, 1.35), (0.36, 1.55), (0.42, 1.0), (0.44, 1.35), (0.46, 1.0),
                              (0.6, 1.2), (0.85, 0.9), (1, 0.75))}[shape]
        width = thick
    else:
        width, thick, spindle = 0.022 + 0.034 * wide, 0.42 * h.rail, None
        count = max(2, round((2 * room + 0.03) / (width * (1.5 + 0.9 * share))) - (width > 0.045))
    gap = (2 * room - count * width) / (count + 1)
    if gap < 0.01:
        count, gap = count - 1, (2 * room - (count - 1) * width) / count
    reach = min((room - gap - width / 2) / f.half(h.low), (f.half(top) - 1.1 * h.corner - width / 2) / f.half(top))
    while count > 2 and 2 * reach * f.half(h.low) / (count - 1) < width + 0.01:
        count -= 1
    return uprights(f, count, reach, v0, top, low, high, width, thick, "upright", spindle=spindle)


def _rungs(f: Field, h: Holders, seeded: Streams, share: float, arch: float) -> list[Shape]:
    """Slats across, the top one the tallest: two on a low back, up to five on a high one."""
    room = f.top - h.low - (h.corner if h.high else 0.0)
    most = max(2, min(5, int(room / 0.085)))
    count = min(most, max(h.rungs, seeded("rungs").pick((1, 2, 3, 3, 4, 5))))
    pitch = room / count
    tall = min(0.105, pitch * (0.42 + 0.22 * share))
    first = f.top - tall / 2 - (max(h.post + 0.012, h.corner) if h.high else 0.0)
    while count > 1 and (first - h.low - tall / 2) / max(1, count - 0.4) < tall + 0.012:
        count -= 1
    out = []
    for k in range(count):
        at = first - k * (first - h.low - tall / 2) / max(1, count - 0.4)
        out.append(crest(f, at, tall * (1.0 if k == 0 else 0.86), RUNG * h.rail, h.left, h.right, f"slat {k}",
                         short=(0.32 if h.high else 0.24) * h.post, arch=0.0 if h.high else arch * (1.0 if k == 0 else 0.7)))
    return out
