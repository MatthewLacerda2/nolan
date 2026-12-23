"""The plan of a tower as a ring of walls, and shapes swept along them. No bpy.

An outline is a closed ring of walls, counter-clockwise from above, so a corner can be
square, stepped or cut across. A part is a profile, a line of (offset, z) points across a
wall, offsets positive outward, swept along that wall. Where two walls that both carry it
meet, `ring` mitres it, whatever the angle and whichever way the corner turns; elsewhere
it ends square and closed. Every quad's winding faces out.
"""
from collections.abc import Callable
from dataclasses import dataclass, replace
from functools import cached_property

from .face import BoxRole, Quad, Tier, Vec3
from .grid import Footprint

XY = tuple[float, float]
Profile = tuple[tuple[float, float], ...]


HAIR: float = 0.01     # keeps two materials out of one plane


@dataclass(frozen=True)
class Wall:
    p0: XY
    p1: XY
    full: bool          # carries trim, and may project past its plane
    module: float       # width of one curtain-wall module, m

    @cached_property
    def length(self) -> float:
        return ((self.p1[0] - self.p0[0]) ** 2 + (self.p1[1] - self.p0[1]) ** 2) ** 0.5

    @cached_property
    def along(self) -> XY:
        n = self.length
        return (self.p1[0] - self.p0[0]) / n, (self.p1[1] - self.p0[1]) / n

    @cached_property
    def out(self) -> XY:
        x, y = self.along
        return y, -x

    @property
    def modules(self) -> int:
        return max(1, round(self.length / self.module))

    def at(self, u: float, off: float = 0.0) -> XY:
        a, n = self.along, self.out
        return self.p0[0] + a[0] * u + n[0] * off, self.p0[1] + a[1] * u + n[1] * off


Outline = tuple[Wall, ...]


def rectangle(fp: Footprint, full: tuple[bool, bool, bool, bool], mx: float, my: float) -> Outline:
    """The four walls front, right, back, left of a footprint."""
    x0, x1, y0, y1 = fp
    pts = ((x0, y0), (x1, y0), (x1, y1), (x0, y1))
    return tuple(Wall(pts[i], pts[(i + 1) % 4], full[i], (mx, my)[i % 2]) for i in range(4))


def cut_corners(rect: Outline, cuts: dict[int, tuple[str, int, int]],
                slot: tuple[int, float, float, float] | None = None) -> Outline:
    """A rectangle with some corners cut and a slot in one wall.

    `cuts` maps a corner (0 to 3: where wall i starts) to ("stepped" | "chamfer", modules
    along the wall that ends there, modules along the wall that starts there). `slot` is
    (wall, start, end, depth) in metres. New walls are full."""
    walls: list[Wall] = []
    for i, w in enumerate(rect):
        before = rect[i - 1]
        start, end = 0.0, w.length
        if i in cuts:
            kind, a, b = cuts[i]
            la, start = a * before.module, b * w.module
            p, q = before.at(before.length - la), w.at(start)
            if kind == "stepped":
                mid = (p[0] + q[0] - w.p0[0], p[1] + q[1] - w.p0[1])
                walls += [Wall(p, mid, True, w.module), Wall(mid, q, True, before.module)]
            else:
                walls.append(Wall(p, q, True, (before.module + w.module) / 2))
        if (i + 1) % 4 in cuts:
            end -= cuts[(i + 1) % 4][1] * w.module
        if slot and slot[0] == i:
            _, s0, s1, depth = slot
            a, b, c, d = w.at(s0), w.at(s0, -depth), w.at(s1, -depth), w.at(s1)
            walls += [Wall(w.at(start), a, w.full, w.module), Wall(a, b, True, before.module),
                      Wall(b, c, True, w.module), Wall(c, d, True, before.module),
                      Wall(d, w.at(end), w.full, w.module)]
        else:
            walls.append(replace(w, p0=w.at(start), p1=w.at(end)))
    return tuple(walls)


def prism(outline: Outline, z0: float, z1: float, role: BoxRole,
          slope: Vec3 | None = None) -> Tier:
    xs, ys = zip(*points(outline))
    return Tier((min(xs), min(ys), z0), (max(xs), max(ys), z1), role, (), points(outline), slope)


def points(outline: Outline) -> tuple[XY, ...]:
    return tuple(w.p0 for w in outline)


def convex(outline: Outline, i: int) -> bool:
    """Whether the corner where wall `i` starts turns outward."""
    a, b = outline[i - 1].along, outline[i].along
    return a[0] * b[1] - a[1] * b[0] > 0


def _mitre(before: Wall, after: Wall, off_before: float, off_after: float) -> XY:
    """The point `off_before` out from one wall and `off_after` out from the next."""
    (ax, ay), (bx, by) = before.out, after.out
    det = ax * by - ay * bx
    x = (off_before * by - off_after * ay) / det
    y = (ax * off_after - bx * off_before) / det
    return after.p0[0] + x, after.p0[1] + y


def inset(outline: Outline, distance: Callable[[Wall], float]) -> Outline:
    """The outline with each wall moved in by its own distance."""
    pts = [_mitre(outline[i - 1], w, -distance(outline[i - 1]), -distance(w))
           for i, w in enumerate(outline)]
    return tuple(replace(w, p0=pts[i], p1=pts[(i + 1) % len(pts)]) for i, w in enumerate(outline))


def sweep(outline: Outline, i: int, profile: Profile, role: BoxRole, tag: str,
          u0: float = 0.0, u1: float | None = None, start: Profile | None = None,
          end: Profile | None = None) -> list[Quad]:
    """`profile` swept along wall `i` from u0 to u1. `start` and `end` are the profiles of
    the walls it is mitred with at the wall's two corners; without one that end is square,
    and closed when the profile has four points."""
    w = outline[i]
    u1 = w.length if u1 is None else u1
    after = outline[(i + 1) % len(outline)]
    a = [(*(_mitre(outline[i - 1], w, start[k][0], off) if start else w.at(u0, off)), z)
         for k, (off, z) in enumerate(profile)]
    b = [(*(_mitre(w, after, off, end[k][0]) if end else w.at(u1, off)), z)
         for k, (off, z) in enumerate(profile)]
    quads = [Quad(role, (a[k], b[k], b[k + 1], a[k + 1]), tag) for k in range(len(profile) - 1)
             if profile[k] != profile[k + 1]]     # a lip a wall does not have
    if len(profile) == 4:
        if not start:
            quads.append(Quad(role, (a[0], a[1], a[2], a[3]), tag))
        if not end:
            quads.append(Quad(role, (b[3], b[2], b[1], b[0]), tag))
    return quads


def ring(outline: Outline, profile: Callable[[Wall], Profile | None], role: BoxRole,
         tag: str) -> list[Quad]:
    """A profile carried round every wall it is not None on. Metal ends a hair short of a
    wall without it, whose plane the masonry ends in."""
    gap = HAIR if role == "trim" else 0.0
    lines = [profile(w) for w in outline]
    out: list[Quad] = []
    for i, line in enumerate(lines):
        if line:
            before, after = lines[i - 1], lines[(i + 1) % len(lines)]
            out += sweep(outline, i, line, role, tag, 0.0 if before else gap,
                         outline[i].length - (0.0 if after else gap), before, after)
    return out


def band(depth: float, z0: float, z1: float) -> Profile:
    """A strip standing `depth` out of the wall."""
    return (0.0, z0), (depth, z0), (depth, z1), (0.0, z1)


def upright(outline: Outline, i: int, u: float, width: float, profile: Profile, role: BoxRole,
            tag: str) -> list[Quad]:
    """A narrow piece of `profile` centred on `u`. At a corner of the outline it stops at
    the corner, mitred with the same piece of the next wall if that one is full, and a hair
    short of a party wall, whose plane the spandrels and the parapet end in."""
    w = outline[i]
    if u < width / 2:
        joined = profile if outline[i - 1].full else None
        return sweep(outline, i, profile, role, tag, 0.0 if joined else HAIR, width, start=joined)
    if u > w.length - width / 2:
        joined = profile if outline[(i + 1) % len(outline)].full else None
        return sweep(outline, i, profile, role, tag, w.length - width,
                     w.length - (0.0 if joined else HAIR), end=joined)
    return sweep(outline, i, profile, role, tag, u - width / 2, u + width / 2)


def uncovered(below: Wall, above: Outline) -> list[tuple[float, float]]:
    """The stretches of a wall's top that no wall of the tier above stands on."""
    a, n = below.along, below.out
    free = [(0.0, below.length)]
    for w in above:
        if w.out[0] * n[0] + w.out[1] * n[1] < 1 - 1e-6:
            continue
        rel = [(p[0] - below.p0[0], p[1] - below.p0[1]) for p in (w.p0, w.p1)]
        if abs(rel[0][0] * n[0] + rel[0][1] * n[1]) > 1e-6:
            continue
        s, e = (r[0] * a[0] + r[1] * a[1] for r in rel)
        free = [(x, y) for f0, f1 in free for x, y in ((f0, min(f1, s)), (max(f0, e), f1))
                if y - x > 0.3]
    return free
