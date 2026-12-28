"""Fire escapes: platforms, railings, stairs and a drop ladder on a facade. No bpy.

The sizes follow New York's Tenement House Act of 1901 (REFERENCES.md): a balcony at least 3 ft
out, a railing of at least 2 ft 9 in, floor slats 1 1/2 in wide and at most 1 1/4 in apart, brackets
at most 4 ft apart, treads of at least 6 in and risers of at most 9.
A thin bar is one flat strip facing the way it is looked at (the metal is double-sided);
only what shows its thickness is a box.

Coarser, every bar is a flat strip, and bars, slats and rungs that would stand too close to tell apart are fewer and as much
wider, so an escape hides as much of the wall behind it. Its platforms, rails and stairs are there at every level.
"""
import math
from dataclasses import dataclass, replace

from .detail import WHOLE, Fine
from .face import NO_BACK, Bay, Box, Quad, Vec3, face_box, face_pt

ESC_DEPTH: float = 0.92                # fire escape platform depth
ESC_RAIL: float = 0.9                  # railing height
ESC_SLAB: float = 0.07                 # platform thickness
ESC_LADDER_STOP: float = 2.5           # drop ladder ends this far above the pavement
IRON: float = 0.035                    # side of a post, a top rail and a platform's edge
MIDDLE_RAIL: float = 0.5               # height of the middle rail
BAR: float = 0.018                     # width of an upright railing bar
BAR_GAP: float = 0.14                  # distance between upright bars
POST_GAP: float = 1.5                  # largest distance between posts
BRACKET_GAP: float = 1.22              # and between brackets
SLAT: float = 0.038
SLAT_PITCH: float = 0.07               # a slat and the gap beside it
BRACE_DROP: float = 0.4                # a bracket's foot below the platform: clears a window head
BRACE_SHORT: float = 0.155             # and that of one over a window: clears the stone on its head
STAIR_BAND: tuple[float, float] = (0.13, 0.67)   # the stair's strings, out from the wall
COURSE_ROOM: float = 0.005             # between a string course or a dressing and the iron in front of it
STAIR_SLOPE: float = math.tan(math.radians(60))
STAIR_LANDING: float = 0.25            # from the platform's end to a flight's foot
STAIR_HATCH: float = 1.06              # longest hole a flight comes up through
BRACKET_ROOM: float = 0.05             # from a hatch to the middle of a bracket
RISER: float = 0.228                   # at the most
TREAD: float = 0.155
STRING: float = 0.11                   # half the height of a stair string
HANDRAIL: float = 0.75
LADDER_WIDTH: float = 0.42
LADDER_OFF: float = 0.81               # the ladder hangs just inside the front railing
RUNG_GAP: float = 0.3

# (u0, u1, off0, off1) of a hole in a platform's floor
Hatch = tuple[float, float, float, float]


@dataclass(frozen=True)
class Escape:
    """Summary of one fire escape, for the sidecar."""
    face: str
    u0: float
    u1: float
    depth: float
    platforms: tuple[float, ...]   # z of every platform
    ladder: bool


def escape_run(bays: list[Bay], count: int, pick: float) -> list[Bay]:
    """The bays an escape hangs over: `count` whole bays (one if there is no such run),
    never the entrance bay. Empty where there is no room."""
    for k in dict.fromkeys((count, 1)):
        runs = [bays[i:i + k] for i in range(len(bays) - k + 1)
                if not any(b.entrance for b in bays[i:i + k])]
        if runs:
            return runs[min(len(runs) - 1, int(pick * len(runs)))]
    return []


def _spread(a: float, b: float, gap: float) -> list[float]:
    """Points from a to b, both included, evenly spaced and at most `gap` apart."""
    n = max(1, math.ceil((b - a) / gap - 1e-9))
    return [a + (b - a) * i / n for i in range(n + 1)]


class _Iron:
    """Collects the metal boxes and strips of one escape, placed on its face."""

    def __init__(self, lo: Vec3, hi: Vec3, face: str, fine: Fine) -> None:
        self.wall, self.fine = (lo, hi, face), fine
        self.flat_bars = fine.under("metal", IRON, 3.0)
        self.boxes: list[Box] = []
        self.quads: list[Quad] = []

    def box(self, u0: float, u1: float, z0: float, z1: float, off0: float, off1: float,
            keep: tuple[str, ...]) -> None:
        if u1 <= u0 or z1 <= z0:    # face_box would turn it round and hide the mistake
            raise ValueError(f"fire escape part of no size: {(u0, u1, z0, z1)}")
        if self.flat_bars:          # its broadest face, the outer one of two
            deep = abs(off1 - off0)
            area = {"out": (u1 - u0) * (z1 - z0), "z-": (u1 - u0) * deep, "u-": (z1 - z0) * deep}
            keep = (max(area, key=lambda k: (round(area[k], 6), k == "out")),)
        self.boxes.append(replace(face_box(*self.wall, u0, u1, z0, z1, off1, off0, "metal", keep), tag="escape"))

    def quad(self, *pts: tuple[float, float, float]) -> None:
        """A flat strip through four (u, z, off) corners."""
        a, b, c, d = (face_pt(*self.wall, *p) for p in pts)
        self.quads.append(Quad("metal", (a, b, c, d), "escape"))

    def across(self, u0: float, u1: float, z0: float, z1: float, off: float) -> None:
        """An upright strip along the wall."""
        self.quad((u0, z0, off), (u1, z0, off), (u1, z1, off), (u0, z1, off))

    def outward(self, off0: float, off1: float, z0: float, z1: float, u: float) -> None:
        """An upright strip standing out from the wall."""
        self.quad((u, z0, off0), (u, z0, off1), (u, z1, off1), (u, z1, off0))

    def flat(self, u0: float, u1: float, off0: float, off1: float, z: float) -> None:
        """A level strip, seen from above and below."""
        self.quad((u0, z, off0), (u1, z, off0), (u1, z, off1), (u0, z, off1))


def _railing(iron: _Iron, u0: float, u1: float, z: float, inner_edge: float) -> None:
    """Posts, top and middle rails, a rail at the foot and upright bars, on the three open
    sides of a platform at height z."""
    top = z + ESC_RAIL
    front = ESC_DEPTH - IRON / 2        # the plane the front bars stand in
    foot = z + 0.07
    levels = ((foot, foot + 0.025), (z + MIDDLE_RAIL, z + MIDDLE_RAIL + 0.025))
    side_keep = ("out", "in", "u-", "u+")

    posts = _spread(u0, u1 - IRON, POST_GAP)
    many = iron.fine.together("metal", BAR_GAP)
    if many > 1:
        posts, levels = [u0, u1 - IRON], levels[1:]
    for u in posts if many == 1 else ():       # a post among bars as wide is one of them
        iron.box(u, u + IRON, z, top - 0.025, ESC_DEPTH - IRON, ESC_DEPTH, side_keep)
    iron.box(u0, u1, top - 0.025, top, ESC_DEPTH - IRON, ESC_DEPTH, (*NO_BACK, "in"))
    for a, b in levels:                 # a hair in front of the bars, so they never share a plane
        iron.across(u0 + IRON, u1 - IRON, a, b, front + 0.004)
    gap, bar = many * BAR_GAP, many * BAR
    for a, b in zip(posts, posts[1:]):
        for u in _spread(a + IRON, b, gap)[1:-1]:
            iron.across(u - bar / 2, u + bar / 2, foot, top - 0.025, front)

    for end, u, inner in ((u0, u0 + IRON / 2, 0.004), (u1 - IRON, u1 - IRON / 2, -0.004)):
        iron.box(end, end + IRON, top - 0.025, top, 0.0, ESC_DEPTH - IRON, ("u-", "u+", "z-", "z+"))
        for (a, b), start in zip(levels, (inner_edge, 0.0)[-len(levels):]):
            iron.outward(start, ESC_DEPTH - IRON, a, b, u + inner)
        for off in _spread(inner_edge, ESC_DEPTH - IRON, gap)[1:-1]:
            iron.outward(off - bar / 2, off + bar / 2, foot, top - 0.025, u)


def _platform(iron: _Iron, u0: float, u1: float, z: float, bearers: list[tuple[float, float]],
              hatches: list[Hatch], inner_edge: float) -> None:
    """A slatted floor in an angle-iron edge, on `bearers` from the wall, each with how far under the
    floor the foot of its brace is.
    The slats stop at the hatches, whose edges get a strip."""
    under = z - ESC_SLAB
    iron.box(u0, u1, under, z, ESC_DEPTH - IRON, ESC_DEPTH, (*NO_BACK, "in"))
    back = inner_edge + IRON
    iron.box(u0, u1, under, z, inner_edge, back, NO_BACK)
    for u in (u0, u1 - IRON):
        iron.box(u, u + IRON, under, z, back, ESC_DEPTH - IRON, ("u-", "u+", "z-", "z+"))

    inner = ESC_DEPTH - IRON - back
    many = iron.fine.together("metal", SLAT_PITCH)
    count = max(1, round(inner / (many * SLAT_PITCH)))
    slat = SLAT * round(inner / SLAT_PITCH) / count
    for i in range(count):
        off = back + (i + 0.5) * inner / count
        a, b = off - slat / 2, off + slat / 2
        cuts = sorted((h0, h1) for h0, h1, o0, o1 in hatches if a < o1 and b > o0)
        start = u0 + IRON
        for h0, h1 in [*cuts, (u1 - IRON, u1)]:
            if h0 - start > 0.02:
                iron.flat(start, h0, a, b, z - 0.01)
            start = max(start, h1)
    for h0, h1, o0, o1 in hatches if not iron.fine.under("metal", ESC_SLAB, 2.0) else ():
        for u in (h0, h1):
            iron.outward(o0, o1, under, z, u)
        for off in (o0, o1):
            iron.across(h0, h1, under, z, off)

    # a level bearer per bracket with a brace under it, clear of the window heads
    for u, drop in bearers:
        if not iron.fine.under("metal", 0.03):
            iron.box(u, u + IRON, under - 0.03, under, 0.0, ESC_DEPTH - 0.06, NO_BACK)
        foot, tip, thick = z - drop, ESC_DEPTH - 0.12, min(0.045, drop - ESC_SLAB - 0.03)
        for side in (u, u + IRON)[:1 if iron.flat_bars else 2]:
            iron.quad((side, foot, 0.0), (side, under - 0.03 - thick, tip),
                      (side, under - 0.03, tip), (side, foot + thick, 0.0))
        if iron.flat_bars:
            continue
        iron.quad((u, foot, 0.0), (u + IRON, foot, 0.0),
                  (u + IRON, under - 0.03 - thick, tip), (u, under - 0.03 - thick, tip))


def _brackets(marks: list[float], hatches: list[Hatch]) -> list[tuple[float, float]]:
    """Where the brackets of one platform stand, and how deep each one's brace is: deep on the
    `marks`, its ends and the bays' boundaries, which are clear of the windows; between them short
    ones, at most BRACKET_GAP apart and none under a hatch."""
    out = [(u, BRACE_DROP) for u in marks]
    for a, b in zip(marks, marks[1:]):
        holes = [(h0 - BRACKET_ROOM - IRON / 2, h1 + BRACKET_ROOM - IRON / 2) for h0, h1, *_ in hatches]
        between = _spread(a, b, BRACKET_GAP)[1:-1]
        if any(h0 < u < h1 for u in between for h0, h1 in holes):       # one on each side of the hatch
            edges = [a, *sorted(u for hole in holes for u in hole if a + IRON < u < b - IRON), b]
            for u in edges[1:-1]:           # a short platform needs only one of them
                k = edges.index(u)
                if edges[k + 1] - edges[k - 1] <= BRACKET_GAP:
                    edges.remove(u)
            between = sorted({u for c, d in zip(edges, edges[1:]) for u in _spread(c, d, BRACKET_GAP)} - {a, b})
        out += [(u, BRACE_SHORT) for u in between]
    return sorted(out)


def _flight(iron: _Iron, a: float, b: float, z0: float, z1: float, band: tuple[float, float]) -> None:
    """A straight flight from (a, z0) up to (b, z1): two strings, treads, two handrails."""
    ahead = 1.0 if b > a else -1.0
    toe = a + (b - a) * STRING / (z1 - z0)      # the string's underside meets the floor here
    for off in band:
        iron.quad((toe, z0, off), (b, z1 - STRING, off), (b, z1 + STRING, off), (a, z0 + STRING, off))
        iron.quad((a, z0 + HANDRAIL, off), (b, z1 + HANDRAIL, off),
                  (b, z1 + HANDRAIL + 0.035, off), (a, z0 + HANDRAIL + 0.035, off))
        for f in (0.04, 0.5, 0.96) if not iron.fine.under("metal", 0.028) else ():
            u, z = a + f * (b - a), z0 + f * (z1 - z0)
            iron.across(u - 0.014, u + 0.014, z + STRING, z + HANDRAIL, off)
    steps = max(2, math.ceil((z1 - z0) / RISER))
    for i in range(1, steps):
        u, z = a + (b - a) * i / steps, z0 + (z1 - z0) * i / steps
        iron.flat(u - ahead * TREAD / 2, u + ahead * TREAD / 2, *band, z)
        if iron.fine.under("metal", 0.03, 2.0):
            continue
        nose = u - ahead * TREAD / 2
        iron.outward(*band, z - 0.03, z, nose)


def _ladder(iron: _Iron, u: float, z0: float, z1: float) -> None:
    """A drop ladder: two strings and rungs."""
    for a in (u, u + LADDER_WIDTH - 0.04):
        iron.box(a, a + 0.04, z0, z1, LADDER_OFF - 0.012, LADDER_OFF + 0.012,
                 (*NO_BACK, "in"))
    for z in _spread(z0, z1, iron.fine.together("metal", RUNG_GAP) * RUNG_GAP)[:-1]:
        iron.box(u + 0.04, u + LADDER_WIDTH - 0.04, z + 0.1, z + 0.125, LADDER_OFF - 0.01,
                 LADDER_OFF + 0.01, ("out", "in", "z-", "z+"))


def fire_escape(lo: Vec3, hi: Vec3, face: str, run: list[Bay], storey_z: list[float],
                direction: int, course: float, dressing: float = 0.0, fine: Fine = WHOLE) -> tuple[list[Box], list[Quad], Escape]:
    """The escape over the bays of `run` (`escape_run`), a platform at every storey but
    the first. Flights zigzag, the first one rising from the u0 end when `direction` is
    0. All of it stands inside u0..u1, so an escape at a party wall stays on its lot. Where a
    string course stands `course` out from the wall at the platforms, their floors stop short of
    it and only the brackets under it and the rails over it reach the wall. The flights pass in front
    of the sills and heads of the windows, which stand `dressing` out."""
    iron = _Iron(lo, hi, face, fine)
    u0, u1 = run[0].u0, run[-1].u1
    length = u1 - u0
    zs = storey_z[1:]
    inner_edge = course + COURSE_ROOM if course else 0.0
    shift = max(0.0, inner_edge + IRON + 0.025 - STAIR_BAND[0], dressing + COURSE_ROOM - STAIR_BAND[0])
    band = STAIR_BAND[0] + shift, STAIR_BAND[1] + shift
    ladder = zs[0] - ESC_LADDER_STOP > 0.3
    # brackets stand on the bay boundaries, clear of the windows and what is round them
    middle = [b.u0 for b in run[1:]]
    marks = [u0, *(u - IRON / 2 for u in middle), u1 - IRON]

    hatches: list[list[Hatch]] = [[] for _ in zs]
    for j, (z0, z1) in enumerate(zip(zs, zs[1:])):
        rising = (j + direction) % 2 == 0
        going = min((z1 - z0) / STAIR_SLOPE, max(length - 1.0, 0.6 * length))
        foot = u0 + STAIR_LANDING if rising else u1 - STAIR_LANDING
        # a flight whose hatch would lie over the middle bracket stops short of it, steeper
        for reach in (abs(u - foot) for u in middle):
            if going - STAIR_HATCH - BRACKET_ROOM < reach < going + BRACKET_ROOM:
                going = reach - BRACKET_ROOM
        top = foot + going if rising else foot - going
        _flight(iron, foot, top, z0, z1, band)
        hole = min(going - 0.1, STAIR_HATCH)
        back = top - hole if rising else top + hole
        hatches[j + 1].append((min(back, top), max(back, top),
                               band[0] - 0.025, band[1] + 0.025))
    if ladder:   # at the end the first flight does not start from
        u = u1 - 0.15 - LADDER_WIDTH if direction == 0 else u0 + 0.15
        _ladder(iron, u, ESC_LADDER_STOP, zs[0] + ESC_RAIL)
        hatches[0].append((u - 0.02, u + LADDER_WIDTH + 0.02, LADDER_OFF - 0.05, LADDER_OFF + 0.05))
    for z, holes in zip(zs, hatches):
        _platform(iron, u0, u1, z, _brackets(marks, holes), holes, inner_edge)
        _railing(iron, u0, u1, z, inner_edge)
    return iron.boxes, iron.quads, Escape(face, round(u0, 4), round(u1, 4), ESC_DEPTH,
                                          tuple(round(z, 4) for z in zs), ladder)
