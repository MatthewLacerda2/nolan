"""Draws on one wall: blocks, mouldings and ramps, all as quads. No bpy.

`Art` places everything by metres along a wall (`u`), height (`z`) and distance out from it
(`off`), whichever way the wall runs, so a door leaf is the same code in a facade, at the back of
a shop's recess and in the side of a stoop. A moulding is a short list of (off, z) points from its
foot to its top; `run` carries one round every full face of a building with mitred corners.
Coarser, a block loses the sides that are no deeper than the slack, and a moulding the points of its profile.
"""
from .detail import LEVEL, WHOLE, Fine, Line
from .face import NO_BACK, STEP_FACES, BoxRole, Quad, Vec3
from .outline import HAIR, Outline, Profile, Wall, rectangle, sweep

FACE_ORDER: tuple[str, ...] = ("front", "right", "back", "left")      # of `building`'s walls


def building(lo: Vec3, hi: Vec3, full: tuple[str, ...]) -> Outline:
    """The four walls of a box, in FACE_ORDER."""
    return rectangle((lo[0], hi[0], lo[1], hi[1]), tuple(f in full for f in FACE_ORDER), 1.0, 1.0)


def facade(y: float) -> Wall:
    """A wall facing the street in the plane y, whose `u` is X."""
    return Wall((0.0, y), (1.0, y), True, 1.0)


def _caps(wall: Wall, u: float, line: Line, back: float, role: BoxRole, tag: str,
          low: bool) -> list[Quad]:
    """The end of a moulding, in slices from `back` to its edge."""
    out = []
    for (o0, z0), (o1, z1) in zip(line, line[1:]):
        if z1 - z0 > 1e-6 and max(o0, o1) > back + 1e-6:
            pts = [(*wall.at(u, off), z) for off, z in ((back, z0), (o0, z0), (o1, z1), (back, z1))]
            out.append(Quad(role, tuple(pts if low else reversed(pts)), tag))
    return out


def run(walls: Outline, line: Line, back: float, role: BoxRole, tag: str, gap: tuple[float, float] | None = None,
        fine: Fine = WHOLE) -> list[Quad]:
    """The moulding `line` round every full wall, mitred where two meet and closed, a hair short,
    where it stops at a party wall. `back` is how deep its ends are closed: inside the wall. It is left out
    along `gap` of the first wall, from one distance along it to another, and closed on both sides of it."""
    out: list[Quad] = []
    inside = next((k for k, (off, _) in enumerate(line) if off < 0.0), len(line))      # where its lip goes in over the wall
    line = (*fine.line(role, line[:inside], 0.0), *line[inside:])
    for i, w in enumerate(walls):
        if not w.full:
            continue
        proud = max(off for off, _ in line) > fine.slack(role)
        before, after = walls[i - 1].full, walls[(i + 1) % len(walls)].full
        u0, u1 = 0.0 if before else HAIR, w.length - (0.0 if after else HAIR)
        pieces = [(u0, u1, before, after)]          # from, to, and whether each end is mitred
        if gap and i == 0:
            pieces = [(u0, gap[0], before, False), (gap[1], u1, False, after)]
        for start, end, joined, goes_on in pieces:
            if end - start < HAIR:
                raise ValueError(f"{tag} {role} moulding of no length: {(start, end)}")
            for a, b in zip(line, line[1:]):        # by the piece: sweep closes a profile of four points
                out += sweep(walls, i, (a, b), role, tag, start, end, (a, b) if joined else None,
                             (a, b) if goes_on else None)
            if proud and not joined:
                out += _caps(w, start, line, back, role, tag, True)
            if proud and not goes_on:
                out += _caps(w, end, line, back, role, tag, False)
    return out


class Art:
    """Collects the quads drawn on one wall. A part of no size raises: it would be turned round
    or vanish, and hide the mistake."""

    def __init__(self, wall: Wall, tag: str, quads: list[Quad] | None = None, fine: Fine = WHOLE) -> None:
        self.wall, self.tag, self.fine = wall, tag, fine
        self.quads: list[Quad] = [] if quads is None else quads

    def on(self, wall: Wall, tag: str = "") -> "Art":
        """The same collection, drawing on another wall."""
        return Art(wall, tag or self.tag, self.quads, self.fine)

    def quad(self, role: BoxRole, *pts: tuple[float, float, float]) -> None:
        """A quad by its (u, off, z) corners, counter-clockwise from the side it is seen from."""
        self.quads.append(Quad(role, tuple((*self.wall.at(u, off), z) for u, off, z in pts), self.tag))

    def block(self, u0: float, u1: float, z0: float, z1: float, out: float, back: float,
              role: BoxRole, keep: tuple[str, ...] = NO_BACK, whole: bool = False) -> None:
        """A box from `back` to `out` with the faces in `keep` (out, in, u-, u+, z-, z+), and with all of them at every level if it is `whole`:
        what stands so far out from a wall, or before none, that one would look in where a face is gone."""
        if u1 - u0 < 1e-4 or z1 - z0 < 1e-4 or out - back < 1e-4:
            raise ValueError(f"{self.tag} {role} of no size: {(u0, u1, z0, z1, out, back)}")
        a, b, c, d = (self.wall.at(u, off) for u, off in ((u0, out), (u1, out), (u1, back), (u0, back)))
        for name in keep if whole else self.fine.sides(role, keep, u1 - u0, z1 - z0, out - back):
            if name == "z+":
                pts = ((*a, z1), (*b, z1), (*c, z1), (*d, z1))
            elif name == "z-":
                pts = ((*d, z0), (*c, z0), (*b, z0), (*a, z0))
            else:
                p, q = {"out": (a, b), "u+": (b, c), "in": (c, d), "u-": (d, a)}[name]
                pts = ((*p, z0), (*q, z0), (*q, z1), (*p, z1))
            self.quads.append(Quad(role, pts, self.tag))

    def mould(self, u0: float, u1: float, line: Line, role: BoxRole, back: float = 0.0,
              caps: bool = True, whole: bool = False) -> None:
        """A moulding along the wall: `line` from its foot to its top, joined to `back`; one that is `whole` is so at every level."""
        if u1 - u0 < 1e-4:
            raise ValueError(f"{self.tag} {role} moulding of no length: {(u0, u1)}")
        line, least = self.fine.line(role, line, back), self.fine.slack(role)
        closed: Profile = ((back, line[0][1]), *line, (back, line[-1][1]))
        for k, ((o0, z0), (o1, z1)) in enumerate(zip(closed, closed[1:])):
            if abs(o0 - o1) + abs(z0 - z1) > (max(1e-6, least / LEVEL) if k in (0, len(line)) and not whole else 1e-6):
                self.quad(role, (u0, o0, z0), (u1, o0, z0), (u1, o1, z1), (u0, o1, z1))
        if caps and max(off for off, _ in line) - back > (0.0 if whole else least):
            self.quads += _caps(self.wall, u0, line, back, role, self.tag, True)
            self.quads += _caps(self.wall, u1, line, back, role, self.tag, False)

    def ramp(self, u0: float, u1: float, top: Line, foot: Line, role: BoxRole,
             keep: tuple[str, ...] = STEP_FACES) -> None:
        """A bar between two lines of (off, z) running out from the wall, point over point: a
        stoop's sloping cheek, a handrail, a coping."""
        for (o0, t0), (o1, t1), (_, b0), (_, b1) in zip(top, top[1:], foot, foot[1:]):
            if "u-" in keep:
                self.quad(role, (u0, o0, b0), (u0, o1, b1), (u0, o1, t1), (u0, o0, t0))
            if "u+" in keep:
                self.quad(role, (u1, o1, b1), (u1, o0, b0), (u1, o0, t0), (u1, o1, t1))
            if "z+" in keep:
                self.quad(role, (u0, o1, t1), (u1, o1, t1), (u1, o0, t0), (u0, o0, t0))
            if "z-" in keep:
                self.quad(role, (u0, o0, b0), (u1, o0, b0), (u1, o1, b1), (u0, o1, b1))
        (o, t), (_, b) = top[-1], foot[-1]
        if "out" in keep:
            self.quad(role, (u0, o, b), (u1, o, b), (u1, o, t), (u0, o, t))
        (o, t), (_, b) = top[0], foot[0]
        if "in" in keep:
            self.quad(role, (u1, o, b), (u0, o, b), (u0, o, t), (u1, o, t))
