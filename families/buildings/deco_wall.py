"""The walls of a deco tower: piers, spandrels, parapets and finials round one tier. No bpy.

A tier is a plain closed core, and everything seen is laid over it: main piers on the bay
lines, slim piers between the windows of a bay, a spandrel from each window to the next, a
parapet where no tier stands above. A window is what is left between them, so no hole is
cut. Piers are one box the height of their tier, whatever its floors.

Offsets are metres out of the wall's plane, which on the lot's edge is the lot line:
    pier 0.2  |  slim pier 0  |  parapet -0.05  |  spandrel -0.18  |  window -0.3  |  core -0.45
A plain face has everything but its windows in the plane; a blank one is the core itself.

Coarser, masonry keeps its place and loses the sides that are no deeper than the slack, and what is laid on it in its own colour (ribs up a
pier, what is cast in a spandrel) goes.
"""
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field

from .detail import WHOLE, Fine
from .face import (NO_BACK, NORMAL_AXIS, OUT_ONLY, U_AXIS, Box, BoxRole, Quad, Tier, Vec3,
                   face_box, face_pt)
from .outline import Outline, Wall, inset, prism

PIER_OUT: float = 0.2
RIB_OUT: float = 0.12            # ribs and prows, past the pier
PARAPET: float = 0.95
COPING: float = 0.16
COPING_IN: float = 0.07          # past the back of the parapet
STEP_IN: float = 0.14            # each upper stage of a finial


@dataclass(frozen=True)
class Relief:
    """Offsets of one level of wall, and what fills it between windows."""
    core: float
    pier: float
    slim: float
    spandrel: float
    parapet: float
    coping: float
    spandrel_role: BoxRole | None       # None: the masonry of the tier


RELIEFS: dict[str, Relief] = {
    "full": Relief(-0.45, PIER_OUT, 0.0, -0.18, -0.05, 0.08, "trim"),
    "plain": Relief(-0.3, 0.0, 0.0, 0.0, 0.0, 0.0, None),
    "blank": Relief(0.0, 0.0, 0.0, 0.0, 0.0, 0.0, None),
}
PARAPET_THICK: float = 0.4


@dataclass(frozen=True)
class Grid:
    """The bay lines of a tower and the masonry on them. The outer lines stand `edge` in
    from the lot, so a corner is a broader pier than the ones between."""
    xs: tuple[float, ...]
    ys: tuple[float, ...]
    windows: int                # in one bay
    pier: float                 # width of a main pier
    slim: float                 # and of one between two windows of a bay
    edge: float

    @property
    def nx(self) -> int:
        return len(self.xs) - 1

    @property
    def ny(self) -> int:
        return len(self.ys) - 1

    def spans(self, a: float, b: float) -> list[tuple[float, float]]:
        """The windows of the bay from line a to line b."""
        u0, u1 = a + self.pier / 2, b - self.pier / 2
        w = (u1 - u0 - (self.windows - 1) * self.slim) / self.windows
        return [(u0 + i * (w + self.slim), u0 + i * (w + self.slim) + w)
                for i in range(self.windows)]


@dataclass(frozen=True)
class Shape:
    """The plan of a tier in whole bays: lines i0..i1 by j0..j1, and `cut` bays (along x,
    along y) stepped out of the `corners` (0 front left, then counter-clockwise)."""
    i0: int
    i1: int
    j0: int
    j1: int
    cut: tuple[int, int] = (0, 0)
    corners: tuple[int, ...] = ()

    def points(self, g: Grid) -> list[tuple[float, float]]:
        def corner(i: int, j: int, right: bool, back: bool) -> tuple[float, float]:
            return g.xs[i] + (g.edge if right else -g.edge), g.ys[j] + (g.edge if back else -g.edge)

        out = []
        for k, (right, back) in enumerate(((False, False), (True, False), (True, True), (False, True))):
            i, j = (self.i1 if right else self.i0), (self.j1 if back else self.j0)
            if k not in self.corners or self.cut == (0, 0):
                out.append(corner(i, j, right, back))
                continue
            ci, cj = i + (-1 if right else 1) * self.cut[0], j + (-1 if back else 1) * self.cut[1]
            at_y, mid, at_x = (corner(i, cj, right, back), corner(ci, cj, right, back),
                               corner(ci, j, right, back))
            # the wall that ends at corner 0 or 2 runs along y, at 1 or 3 along x
            out += [at_y, mid, at_x] if k % 2 == 0 else [at_x, mid, at_y]
        return out


@dataclass(frozen=True)
class Side:
    """One wall of a tier: its extent along the face's axis and the bay lines on it."""
    face: str
    level: str
    plane: float
    lo: float
    hi: float
    lines: tuple[float, ...]
    fine: Fine = field(default=WHOLE, compare=False)

    @property
    def relief(self) -> Relief:
        return RELIEFS[self.level]

    @property
    def corners(self) -> tuple[Vec3, Vec3]:
        """The box corners `face_box` finds this wall's plane in."""
        return (self.plane, self.plane, 0.0), (self.plane, self.plane, 1.0)

    def box(self, u0: float, u1: float, z0: float, z1: float, out: float, back: float,
            role: BoxRole, keep: tuple[str, ...], tag: str) -> Box:
        keep = self.fine.sides(role, keep, u1 - u0, z1 - z0, out - back)
        b = face_box(*self.corners, self.face, u0, u1, z0, z1, out, back, role, keep)
        return Box(b.role, b.lo, b.hi, b.faces, tag)

    def quad(self, pts: Iterable[Vec3], role: BoxRole, tag: str) -> Quad:
        """A quad of (u, z, out) points, counter-clockwise seen from outside with u to the
        right, which it is on the front and the right face and not on the others."""
        p = tuple(face_pt(*self.corners, self.face, *q) for q in pts)
        return Quad(role, p if self.face in ("front", "right") else p[::-1], tag)


def sides(shape: Shape, g: Grid, levels: dict[str, str], fine: Fine = WHOLE) -> list[Side]:
    """The walls of a shape, counter-clockwise from the one after corner 0."""
    pts = shape.points(g)
    out = []
    for p, q in zip(pts, pts[1:] + pts[:1]):
        along_x = abs(p[1] - q[1]) < 1e-9
        face = (("front" if q[0] > p[0] else "back") if along_x
                else ("right" if q[1] > p[1] else "left"))
        ua = U_AXIS[face]
        lo, hi = sorted((p[ua], q[ua]))
        lines = tuple(u for u in (g.xs if along_x else g.ys) if lo - g.edge - 1e-6 <= u <= hi + g.edge + 1e-6)
        # a line `edge` past the end is the far side of an inward corner, one on it is ours
        out.append(Side(face, levels[face], p[NORMAL_AXIS[face]], lo, hi, lines, fine))
    return out


def outline(shape: Shape, g: Grid, levels: dict[str, str]) -> Outline:
    pts = shape.points(g)
    walls = sides(shape, g, levels)
    return tuple(Wall(p, q, s.level == "full", max(1.0, g.xs[1] - g.xs[0]))
                 for p, q, s in zip(pts, pts[1:] + pts[:1], walls))


def core(shape: Shape, g: Grid, levels: dict[str, str]) -> Outline:
    """The outline of the closed solid behind the walls."""
    ring = outline(shape, g, levels)
    depth = {w: -s.relief.core for w, s in zip(ring, sides(shape, g, levels))}
    return inset(ring, lambda w: depth[w])


@dataclass(frozen=True)
class Row:
    """One storey of windows: `fill` draws what stands in the hole from u0 to u1. A `whole`
    row has one hole a bay and no slim piers."""
    z0: float
    z1: float
    fill: Callable[[Side, float, float, float, float], None]
    whole: bool = False


@dataclass(frozen=True)
class Look:
    """The seed's choices for a tower's walls."""
    pier: str = "flat"          # flat | ribbed | fluted | prow
    spandrel: str = "plain"     # plain | ribbed | panel | chevron


def _ends(z0: float) -> tuple[str, ...]:
    """The top and the foot of masonry from z0 up. Both are built: what stands on a tier is not
    always the width of what is under it, and the difference is seen."""
    return ("z+", "z-") if z0 > 0.0 else ("z+",)


class Cladding:
    """Collects the boxes and quads of a tier's walls."""

    def __init__(self, g: Grid, levels: dict[str, str], look: Look, fine: Fine = WHOLE) -> None:
        self.g, self.levels, self.look, self.fine = g, levels, look, fine
        self.ribs = RIB_OUT if look.pier in ("ribbed", "fluted") else 0.0
        self.boxes: list[Box] = []
        self.quads: list[Quad] = []

    # ---------- piers ------------------------------------------------------

    def _dress_pier(self, s: Side, u: float, width: float, z0: float, z1: float,
                    role: BoxRole, style: str) -> None:
        """Ribs up a pier's front."""
        if style == "ribbed":
            ribs = [(0.0, 0.4)]
        elif style == "fluted":
            ribs = [(-0.32, 0.2), (0.0, 0.2), (0.32, 0.2)]
        else:
            return
        if self.fine.under(role, RIB_OUT):
            return
        for at, share in ribs:
            c, h = u + at * width, share * width / 2
            self.boxes.append(s.box(c - h, c + h, z0, z1, PIER_OUT + RIB_OUT, PIER_OUT, role,
                                    ("out", "u-", "u+", *_ends(z0)), "pier"))

    def _prow(self, s: Side, u: float, width: float, z0: float, z1: float, role: BoxRole) -> None:
        """A canted front, the full width of the pier at its foot."""
        a, b, near, far = width / 2, 0.17 * width, PIER_OUT, PIER_OUT + 1.4 * RIB_OUT
        plan = ((-a, near), (-b, far), (b, far), (a, near))
        for (p, d), (q, e) in zip(plan, plan[1:]):
            self.quads.append(s.quad(((u + p, z0, d), (u + q, z0, e), (u + q, z1, e), (u + p, z1, d)),
                                     role, "pier"))
        self.quads.append(s.quad([(u + p, z1, d) for p, d in plan], role, "pier"))
        if z0 > 0.0:
            self.quads.append(s.quad([(u + p, z0, d) for p, d in reversed(plan)], role, "pier"))

    def pier(self, s: Side, u: float, z0: float, z1: float, role: BoxRole, finial: float | None,
             style: str) -> None:
        """A main pier; with a `finial` it rises that far past the parapet's coping, in two
        stages, else it ends at z1 under what stands there."""
        w, r = self.g.pier, s.relief
        out = "prow" if style == "prow" and s.level == "full" else ""
        keep = ("u-", "u+") if out else ("out", "u-", "u+")
        if finial is None:
            self.boxes.append(s.box(u - w / 2, u + w / 2, z0, z1, r.pier, r.core, role,
                                    (*keep, *_ends(z0)), "pier"))
            top = z1
        else:
            top = z1 + PARAPET + COPING + 0.55 * finial
            self.boxes.append(s.box(u - w / 2, u + w / 2, z0, top, r.pier, r.core, role,
                                    (*keep, "in", *_ends(z0)), "pier"))
            self.boxes.append(s.box(u - w / 2 + STEP_IN, u + w / 2 - STEP_IN, top, top + 0.45 * finial,
                                    r.pier - STEP_IN, r.core + STEP_IN / 2, role,
                                    (*NO_BACK[:3], "in", "z+"), "finial"))
        if out:
            self._prow(s, u, w, z0, top, role)
        elif s.level == "full":
            self._dress_pier(s, u, w, z0, top - (0.25 if finial else 0.0), role, style)

    # ---------- corners ----------------------------------------------------

    def corner(self, a: Side, b: Side, p: tuple[float, float], z0: float, z1: float, role: BoxRole,
               finial: float | None, style: str, grow: float = 0.0, tag: str = "corner") -> None:
        """The masonry where wall `a` ends and `b` starts, at `p`: a square pier round an
        outward corner, a small one filling an inward corner."""
        def way(s: Side, q: float) -> int:       # along the wall, away from the corner
            return 1 if abs(s.lo - q) < 1e-6 else -1

        (x_side, y_side) = (a, b) if U_AXIS[a.face] == 0 else (b, a)   # the walls along x and y
        out_x = -1 if y_side.face == "left" else 1           # outward normals
        out_y = -1 if x_side.face == "front" else 1
        full = a.level == b.level == "full"
        if "full" not in (a.level, b.level):
            finial = None        # the parapets of two flat walls make their own corner
        lo, hi = [0.0, 0.0, z0], [0.0, 0.0, z1]
        margin = self.g.edge + self.g.pier / 2
        if way(x_side, p[0]) == out_x:       # it runs the way the other wall faces: an inward corner
            m = self.g.pier / 2 - self.g.edge
            for k, (d, back) in enumerate(((out_x, y_side.relief.core), (out_y, x_side.relief.core))):
                lo[k], hi[k] = sorted((p[k] + d * m, p[k] + d * back))
            ends = ("+z", "-z") if z0 > 0.0 else ("+z",)
            faces = ("-x" if out_x < 0 else "+x", "-y" if out_y < 0 else "+y", *ends)
            if finial is not None:
                hi[2], faces = z1 + PARAPET + COPING + 0.04, ("+x", "+y", "-x", "-y", *ends)
            self.boxes.append(Box(role, tuple(lo), tuple(hi), faces, tag))
            return
        reach = (margin if x_side.level != "blank" else -y_side.relief.core,
                 margin if y_side.level != "blank" else -x_side.relief.core)
        if min(reach) <= 0.0:    # two blank walls: the core is the corner
            return
        outs = (y_side.relief.pier + (grow if y_side.level == "full" else 0.0),
                x_side.relief.pier + (grow if x_side.level == "full" else 0.0))
        inner = (grow if x_side.level != "blank" else 0.0, grow if y_side.level != "blank" else 0.0)
        for k, d in enumerate((out_x, out_y)):
            lo[k], hi[k] = sorted((p[k] + d * outs[k], p[k] - d * (reach[k] + inner[k])))
        faces = {"-x" if out_x < 0 else "+x", "-y" if out_y < 0 else "+y", "+z"}
        if z0 > 0.0:
            faces.add("-z")
        if finial is None and tag == "corner":      # its top is over the core's too
            if role == "base":
                faces.discard("+z")                 # under the belt course
            else:
                hi[2] = z1 + 0.01
        if x_side.level != "blank" or finial is not None:
            faces.add("+x" if out_x < 0 else "-x")
        if y_side.level != "blank" or finial is not None:
            faces.add("+y" if out_y < 0 else "-y")
        if finial is not None:
            hi[2] = z1 + PARAPET + COPING + 0.55 * finial
            if full:
                self.boxes.append(Box(role, (lo[0] + STEP_IN, lo[1] + STEP_IN, hi[2]),
                                      (hi[0] - STEP_IN, hi[1] - STEP_IN, hi[2] + 0.45 * finial),
                                      ("+x", "+y", "+z", "-x", "-y"), "finial"))
        self.boxes.append(Box(role, tuple(lo), tuple(hi), tuple(sorted(faces)), tag))
        if tag == "corner":
            for s, k in ((x_side, 0), (y_side, 1)):
                if s.level == "full":
                    self._dress_pier(s, (lo[k] + hi[k]) / 2, hi[k] - lo[k], z0,
                                     hi[2] - 0.25 if finial else z1, role, style)

    # ---------- between the piers ------------------------------------------

    def _relief(self, s: Side, u0: float, u1: float, z0: float, z1: float) -> None:
        """What is cast into a spandrel under one window."""
        style, front = self.look.spandrel, s.relief.spandrel
        w, h = u1 - u0, z1 - z0
        if style == "plain" or w < 0.7 or h < 0.7 or self.fine.under("trim", 0.06):
            return
        a, b = z0 + 0.12, z1 - 0.12
        if style == "panel":
            for grow, deep in ((0.0, 0.05), (0.16, 0.09)):
                self.boxes.append(s.box(u0 + 0.12 + grow, u1 - 0.12 - grow, a + grow, b - grow,
                                        front + deep, front, "trim", NO_BACK, "relief"))
        elif style == "ribbed":
            count = max(3, round(w / 0.32))
            pitch = w / count
            for k in range(count):
                c = u0 + (k + 0.5) * pitch
                self.boxes.append(s.box(c - 0.3 * pitch, c + 0.3 * pitch, a, b, front + 0.06, front,
                                        "trim", NO_BACK, "relief"))
        else:       # chevrons: two rows of a V, each arm a sloping bar
            mid, arm = (u0 + u1) / 2, 0.16
            rise = min(0.42 * w, h - 0.24 - 2 * arm - 0.1)
            if rise < 0.1:
                return
            d = front + 0.06
            for k in range(2):
                z = a + k * (arm + 0.1)
                for p, q, zp, zq in ((u0 - 0.02, mid, z + rise, z), (mid, u1 + 0.02, z, z + rise)):
                    self.quads += [
                        s.quad(((p, zp, d), (q, zq, d), (q, zq + arm, d), (p, zp + arm, d)), "trim", "relief"),
                        s.quad(((p, zp + arm, d), (q, zq + arm, d), (q, zq + arm, front),
                                (p, zp + arm, front)), "trim", "relief"),
                        s.quad(((p, zp, front), (q, zq, front), (q, zq, d), (p, zp, d)), "trim", "relief")]

    def bay(self, s: Side, a: float, b: float, z0: float, z1: float, rows: list[Row],
            role: BoxRole, covered: bool, raised: float, ends: tuple[bool, bool]) -> None:
        """One bay, from line a to line b: windows, spandrels, slim piers and, where nothing
        stands on it, its parapet, `raised` higher than the rest. `ends` says which of its
        sides meet a stretch of wall that goes on up."""
        r, g = s.relief, self.g
        u0, u1 = a + g.pier / 2, b - g.pier / 2
        between = r.spandrel_role or role
        spans = g.spans(a, b)
        across = [(u0, u1)] if r.spandrel < r.slim else spans       # behind the slim piers, or flush
        z = z0
        for k, row in enumerate(rows):
            if row.z0 - z > 1e-6:
                keep = ("out", "z+") if k == 0 else ("out", "z-", "z+")
                self.boxes += [s.box(p, q, z, row.z0, r.spandrel, r.core, between, keep, "spandrel")
                               for p, q in across]
                if k and between == "trim":
                    for p, q in spans:
                        self._relief(s, p, q, z, row.z0)
            for p, q in [(u0, u1)] if row.whole else spans:
                row.fill(s, p, q, row.z0, row.z1)
            z = row.z1
        top = z1 if covered else z1 + PARAPET + raised
        if covered:
            if z1 - z > 1e-6:
                self.boxes += [s.box(p, q, z, z1, r.spandrel, r.core, between, ("out", "z-"), "spandrel")
                               for p, q in across]
        else:
            back = min(r.core, r.parapet - PARAPET_THICK)
            sideways = [e for e, on in zip(("u-", "u+"), ends) if on or raised]
            self.boxes.append(s.box(u0, u1, z, top, r.parapet, back, role,
                                    ("out", "in", "z-", "z+", *sideways), "parapet"))
            # into the piers at its sides, or up to the ribs of a corner that goes on up
            stop = g.edge + PIER_OUT + self.ribs
            c0 = a + stop if ends[0] and self.ribs else u0 - 0.03
            c1 = b - stop if ends[1] and self.ribs else u1 + 0.03
            self.boxes.append(s.box(c0, c1, top, top + COPING, r.coping, back - COPING_IN, "base",
                                    (*NO_BACK, "in"), "coping"))
        foot = next((row.z1 + 0.05 for row in rows[:1] if row.whole), z0)
        for (_, p), (q, _) in zip(spans, spans[1:]):
            keep = OUT_ONLY + ("u-", "u+") + (("z-",) if foot > z0 else ())
            if top - foot > 1e-6 and rows and not all(row.whole for row in rows):
                self.boxes.append(s.box(p, q, foot, top, r.slim, r.core, role, keep, "slim"))

    def flat_parapet(self, s: Side, runs: list[tuple[float, float]], z1: float, role: BoxRole) -> None:
        """The parapet of a face that is not full: a wall in its plane under a flush coping,
        which stops at the ribs of a corner that goes on up and at the coping round a flat corner."""
        top = z1 + PARAPET

        def stop(u: float, end: float) -> float:
            if abs(u - end) > self.g.pier:
                return self.ribs
            return COPING_IN if abs(abs(u - end) - PARAPET_THICK) < 1e-6 else 0.0

        for u0, u1 in runs:
            self.boxes.append(s.box(u0, u1, z1, top, 0.0, -PARAPET_THICK, role,
                                    ("out", "in", "u-", "u+", *_ends(z1)), "parapet"))
            self.boxes.append(s.box(u0 + stop(u0, s.lines[0]), u1 - stop(u1, s.lines[-1]), top, top + COPING,
                                    0.0, -PARAPET_THICK - COPING_IN, "base", (*NO_BACK, "in"), "coping"))


def clad(cl: Cladding, shape: Shape, z0: float, z1: float, rows: Callable[[Side], list[Row]],
         role: BoxRole, above: Shape | None, finial: float, style: str,
         skip: tuple[float, float] | None = None, raise_middle: float = 0.0) -> Tier:
    """Dress every wall of a tier from z0 to z1 and return its core. `above` is the shape that
    stands on it, `skip` a stretch of the front left open for the entrance."""
    g, walls = cl.g, sides(shape, cl.g, cl.levels, cl.fine)
    pts = shape.points(g)
    upper = {(s.face, round(s.plane, 5), round(a, 5))
             for s in (sides(above, g, cl.levels) if above else ()) for a in s.lines[:-1]}
    kept = {(round(x, 5), round(y, 5)) for x, y in (above.points(g) if above else ())}
    for i, s in enumerate(walls):
        before = walls[i - 1]
        x, y = pts[i]
        cl.corner(before, s, (x, y), z0, z1, role, None if (round(x, 5), round(y, 5)) in kept else finial,
                  style)
    for s in walls:
        key = [(s.face, round(s.plane, 5), round(a, 5)) in upper for a in s.lines[:-1]]
        full = s.level == "full"
        if not full and not all(key):
            cl.flat_parapet(s, _open_runs(s, key, walls, g), z1, role)
        if s.level == "blank":
            continue
        fills = rows(s)
        bays = list(zip(s.lines, s.lines[1:]))
        for k, (a, b) in enumerate(bays):
            lift = raise_middle if full and 2 * k == len(bays) - 1 and k else 0.0
            ends = (k > 0 and key[k - 1], k + 1 < len(bays) and key[k + 1])
            if not (skip and s.face == "front" and skip[0] - 1e-6 <= a and b <= skip[1] + 1e-6):
                cl.bay(s, a, b, z0, z1, fills, role, key[k] or not full, lift, ends)
            elif not key[k]:
                cl.bay(s, a, b, z1, z1, [], role, False, lift, ends)
        for k, u in enumerate(s.lines[1:-1]):
            hidden = skip and s.face == "front" and skip[0] + 1e-6 < u < skip[1] - 1e-6
            up = finial if full and not (key[k] or key[k + 1]) else None
            if not hidden or up is not None:
                cl.pier(s, u, z1 if hidden else z0, z1, role, up, style)
    return prism(core(shape, g, cl.levels), z0, z1, "base" if role == "base" else "facade")


def _open_runs(s: Side, key: list[bool], walls: list[Side], g: Grid) -> list[tuple[float, float]]:
    """Where a face that is not full has nothing above it. A run ends at the corner pier of a
    full wall; where two such faces meet, the front or the back takes the corner."""
    level = {w.face: w.level for w in walls}
    along_x = U_AXIS[s.face] == 0

    def end(other: str) -> float:
        if level[other] == "full":
            return g.edge + g.pier / 2 if s.level == "plain" else -RELIEFS["full"].core
        return 0.0 if along_x else PARAPET_THICK

    low, high = ("left", "right") if along_x else ("front", "back")
    runs: list[tuple[float, float]] = []
    for k, (a, b) in enumerate(zip(s.lines, s.lines[1:])):
        if key[k]:
            continue
        # beside a bay that goes on up, the run ends at the corner of the tier above
        a = s.lo + end(low) if k == 0 else a + (g.edge + RELIEFS[level[high]].pier if key[k - 1] else 0.0)
        b = (s.hi - end(high) if k == len(key) - 1
             else b - (g.edge + RELIEFS[level[low]].pier if key[k + 1] else 0.0))
        if runs and abs(runs[-1][1] - a) < 1e-6:
            a = runs.pop()[0]
        runs.append((a, b))
    return runs
