"""Large leaves and petals, each with the outline of its species, cut where the species is cut: folded along its rib, drooping by
its own weight, twisted, and as thick as a succulent's where it is one. Pure Python.

A leaf is laid out flat first. Veins run from the rib to the margin, and between two of them lies a strip; where the strips part
the leaf is cut, and where they part and meet again it has a hole. Then every point is carried along the leaf's bent rib.
"""
import math
from collections.abc import Callable, Sequence
from typing import NamedTuple

from core.mesh import Mesh, Vec3, add, cross, dot, lerp, norm, scale, sub
from core.vegetation.frond import bent

Flat = tuple[float, float]


class Outline(NamedTuple):
    """Half of a leaf from its stalk to its tip, by its margin: (where the vein to it leaves the rib, how far out it is, how far
    along it is), as shares of the length, of half the width and of the length again."""
    margin: tuple[tuple[float, float, float], ...]
    veins: int                          # to either side; of a cut leaf, its lobes
    across: tuple[float, ...]           # where the points on a vein are, from the rib to the margin
    quilt: float = 0.0                  # how far it bulges between its veins, of its width


ACROSS = (0.0, 0.05, 0.5, 1.0)
OUTLINES: dict[str, Outline] = {
    "monstera": Outline(((0.0, 0.07, -0.09), (0.0, 0.40, -0.19), (0.03, 0.80, -0.10), (0.12, 0.99, 0.12), (0.28, 1.0, 0.37), (0.47, 0.86, 0.61),
                         (0.70, 0.55, 0.83), (1.0, 0.0, 1.0)), 7, (0.0, 0.05, 0.16, 0.28, 0.40, 0.55, 0.78, 1.0), 0.012),
    "elliptic": Outline(((0.0, 0.0, 0.0), (0.05, 0.42, 0.09), (0.19, 0.84, 0.27), (0.39, 1.0, 0.49), (0.60, 0.92, 0.70), (0.81, 0.52, 0.89),
                         (0.94, 0.09, 0.965), (1.0, 0.0, 1.0)), 12, ACROSS),
    "fiddle": Outline(((0.0, 0.10, -0.02), (0.03, 0.48, 0.04), (0.14, 0.64, 0.21), (0.30, 0.70, 0.41), (0.46, 0.96, 0.64), (0.64, 1.0, 0.84),
                       (0.84, 0.60, 0.98), (1.0, 0.0, 1.0)), 9, ACROSS, 0.02),
    "sword": Outline(((0.0, 0.52, 0.0), (0.2, 0.68, 0.2), (0.4, 0.92, 0.4), (0.6, 1.0, 0.6), (0.8, 0.82, 0.8), (0.94, 0.36, 0.94), (1.0, 0.0, 1.0)),
                     30, (0.0, 0.45, 0.86, 1.0)),
    "spatula": Outline(((0.0, 0.36, 0.0), (0.25, 0.46, 0.25), (0.5, 0.80, 0.5), (0.72, 1.0, 0.72), (0.88, 0.80, 0.88), (0.955, 0.22, 0.965),
                        (1.0, 0.0, 1.0)), 9, (0.0, 0.5, 1.0)),
    "lance": Outline(((0.0, 0.42, 0.0), (0.2, 0.86, 0.2), (0.4, 1.0, 0.4), (0.7, 0.66, 0.7), (1.0, 0.0, 1.0)), 9, (0.0, 0.08, 1.0)),
    "round": Outline(((0.0, 0.0, 0.0), (0.08, 0.74, 0.14), (0.33, 1.0, 0.45), (0.62, 0.80, 0.80), (1.0, 0.0, 1.0)), 5, (0.0, 1.0)),
    # petals
    "tulip": Outline(((0.0, 0.34, 0.0), (0.25, 0.86, 0.29), (0.5, 1.0, 0.56), (0.76, 0.78, 0.84), (1.0, 0.0, 1.0)), 7, (0.0, 0.5, 1.0)),
    "rose": Outline(((0.0, 0.30, 0.0), (0.28, 0.76, 0.33), (0.55, 1.0, 0.68), (0.8, 0.82, 0.95), (1.0, 0.0, 1.0)), 6, (0.0, 0.5, 1.0)),
    "ray": Outline(((0.0, 0.40, 0.0), (0.5, 1.0, 0.55), (0.82, 0.82, 0.92), (1.0, 0.0, 1.0)), 4, (0.0, 1.0)),
}
HOLE, INSIDE = 3, 0.34          # a hole is at this point of a vein, and so wide there, of half a lobe
PARTED = (0.30, 0.36, 0.56)     # how far a lobe draws back from a cut at its foot, on the way and at the margin, of half a lobe
REACH = 0.94                    # how far out a lobe's corners reach, of its middle


class Stalk(NamedTuple):
    """A round stalk, of a leaf or a flower: thin, green and part of the foliage."""
    points: tuple[Vec3, ...]
    halves: tuple[float, ...]   # its radius at each, m


class Broad(NamedTuple):
    outline: str                # of OUTLINES
    carrier: int                # the branch it grows on, or -1 for the soil or a flower's stalk; of a petal, that stalk (growth.py)
    stalk: Stalk | None         # from there to the blade
    line: tuple[Vec3, ...]      # the blade's rib, evenly spaced
    ups: tuple[Vec3, ...]       # and its upper side at each point
    length: float
    width: float
    fold: float                 # how far its halves stand up from level, radians
    curl: float                 # how far its margins turn down (up below 0), of half its width
    wave: float                 # how far its margin sways up and down, of half its width
    phase: float
    tone: float                 # 0 the darkest to 1 the lightest of its colour
    skin: str                   # of the plant's `skins` (paint.py)
    cuts: tuple[tuple[int, int], ...] = ()      # of each side, past each lobe: the point of the vein where the cut starts; the last for none
    holes: tuple[tuple[int, int], ...] = ()     # of each side, past each lobe: 1 for a hole by the rib
    plump: float = 0.0          # how thick it is in its middle, of its width; 0 for a sheet

    @property
    def foot(self) -> Vec3:
        return self.stalk.points[0] if self.stalk else self.line[0]


def broad(outline: str, start: Vec3, way: Vec3, up: Vec3, length: float, width: float, *, carrier: int = -1, stalk: Stalk | None = None,
          sag: float = 0.0, arch: float = 0.0, turn: float = 0.0, twist: float = 0.0, fold: float = 0.0, curl: float = 0.0, wave: float = 0.0,
          phase: float = 0.0, tone: float = 0.5, skin: str = "leaf", steps: int = 8, limp: float = 0.6, **more) -> Broad:
    """A leaf from its measures: held at `start`, it points `way`; the rest is `frond.bent`'s and `Broad`'s."""
    line, ups = bent(start, norm(way), up, length, steps, sag, limp, turn, twist, arch)
    return Broad(outline, carrier, stalk, line, ups, length, width, fold, curl, wave, phase, tone, skin, **more)


def _margin(outline: Outline, s: float) -> tuple[float, float, float]:
    """The margin a share of the way from the stalk to the tip, smooth through its points."""
    rows = outline.margin
    at = min(max(s, 0.0), 1.0) * (len(rows) - 1)
    k = min(int(at), len(rows) - 2)
    t = at - k
    a, b, c, d = rows[max(k - 1, 0)], rows[k], rows[k + 1], rows[min(k + 2, len(rows) - 1)]
    root, out, along = (0.5 * (2 * q + (r - p) * t + (2 * p - 5 * q + 4 * r - s_) * t * t + (3 * q - p - 3 * r + s_) * t ** 3)
                        for p, q, r, s_ in zip(a, b, c, d))
    return min(max(root, 0.0), 1.0), max(out, 0.0), min(along, 1.0)


def _vein(outline: Outline, s: float, reach: float = 1.0) -> list[Flat]:
    """The points of a vein, flat: out from the rib and along it."""
    root, out, along = _margin(outline, s)
    return [(t * reach * out, root + (along - root) * t * reach) for t in outline.across]


def _strips(outline: Outline, leaf: Broad, side: int) -> list[tuple[list[Flat], list[Flat]]]:
    """Between which veins the leaf is, from its stalk to its tip."""
    n = outline.veins
    if not leaf.cuts:
        if outline.quilt:
            n *= 2
        veins = [_vein(outline, k / n) for k in range(n + 1)]
        return list(zip(veins, veins[1:]))
    out, last = [], len(outline.across) - 1
    for k in range(n):
        middle = _vein(outline, (k + 0.5) / n)
        edges = []
        for at in (k, k + 1):
            edge = _vein(outline, at / n)
            if 0 < at < n:
                cut, hole = leaf.cuts[at - 1][side], leaf.holes[at - 1][side]
                for j in range(1, last + 1):
                    back = PARTED[0 if j == cut + 1 else 2 if j == last else 1] if j > cut else INSIDE if hole and j == HOLE else 0.0
                    if back:
                        if j == last:
                            edge[j] = _vein(outline, at / n, REACH)[j]
                        edge[j] = tuple(p + (q - p) * back for p, q in zip(edge[j], middle[j]))
            edges.append(edge)
        out += [(edges[0], middle), (middle, edges[1])]
    return out


Tint = Callable[[Broad, float, float], Vec3]        # the colour of a point: so far out to its margin (-1 to 1) and so far along (0 to 1)


class Sheets:
    """Leaves and stalks put together into one mesh, with a colour for each vertex."""

    def __init__(self, role: str = "leaves") -> None:
        self.role = role
        self.verts: list[Vec3] = []
        self.faces: list[tuple[int, ...]] = []
        self.uvs: list[tuple] = []
        self.colors: list[Vec3] = []

    def leaf(self, leaf: Broad, tint: Tint) -> None:
        outline, half, last = OUTLINES[leaf.outline], leaf.width / 2, len(leaf.line) - 1
        low = min(along for _, _, along in outline.margin)
        ids: dict[tuple[float, float, int], int] = {}
        flat: list[Flat] = []
        first, cos, sin = len(self.verts), math.cos(leaf.fold), math.sin(leaf.fold)
        ways = [norm(sub(leaf.line[min(k + 1, last)], leaf.line[max(k - 1, 0)])) for k in range(last + 1)]

        def lay(p: Flat, under: int, margin: bool) -> int:
            """The vertex of a flat point; one of the underside too, where a thick leaf has two."""
            x, y = p
            key = round(x, 5), round(y, 5), under
            if key in ids:
                return ids[key]
            at = min(max(y, 0.0), 1.0) * last
            k = min(int(at), last - 1)
            t = at - k
            way, up = norm(lerp(ways[k], ways[k + 1], t)), lerp(leaf.ups[k], leaf.ups[k + 1], t)
            spot = add(lerp(leaf.line[k], leaf.line[k + 1], t), scale(way, min(y, 0.0) * leaf.length))
            up = norm(sub(up, scale(way, dot(up, way))))
            out = 1.0 if margin else min(abs(x) / max(_width(outline, y), 1e-3), 1.0)       # of the way to the margin there
            over = half * (abs(x) * sin - leaf.curl * x * x + leaf.wave * x * x * math.sin(11.0 * y + leaf.phase + (1.7 if x > 0 else 0.0)))
            if outline.quilt and abs(x) > 0.0:
                over += outline.quilt * leaf.width * bulge.get(key[:2], 0.0)
            if leaf.plump:
                over += (-1.0 if under else 0.35) * leaf.plump * leaf.width * math.sqrt(max(0.0, 1.0 - out * out)) * min(1.0, 5.0 * (1.0 - y), 0.5 + 3 * y)
            spot = add(spot, add(scale(cross(way, up), half * x * cos), scale(up, over)))
            self.verts.append(spot)
            self.colors.append(tint(leaf, math.copysign(out, x) if x else 0.0, min(max(y, 0.0), 1.0)))
            flat.append((min(max(0.5 + x / 2, 0.0), 1.0), max(0.0, min(1.0, (y - low) / (1.0 - low)))))
            ids[key] = len(self.verts) - 1
            return ids[key]

        bulge: dict[Flat, float] = {}
        for side, sign in enumerate((1.0, -1.0)):
            strips = _strips(outline, leaf, side)
            if outline.quilt:
                for _, vein in strips[::2]:             # every other line of points is between two veins
                    bulge |= {(round(sign * x, 5), round(y, 5)): math.sin(math.pi * t) for (x, y), t in zip(vein, outline.across)}
            for column, (one, two) in enumerate(strips):
                ends = column == 0, column == len(strips) - 1       # its foot and its tip, where the two faces of a thick leaf meet too
                for j in range(len(outline.across) - 1):
                    ring = [((sign * x, y), i == len(outline.across) - 1 or end)
                            for i, end, (x, y) in ((j, ends[0], one[j]), (j + 1, ends[0], one[j + 1]), (j + 1, ends[1], two[j + 1]), (j, ends[1], two[j]))]
                    for under in (0, 1) if leaf.plump else (0,):
                        # the margin is one line, whichever face it is of
                        face = [lay(p, 0 if margin else under, margin) for p, margin in ring]
                        face = [v for i, v in enumerate(face) if v != face[i - 1]]
                        if len(face) < 3 or len(set(face)) < len(face):
                            continue
                        if (sign < 0) != bool(under):
                            face.reverse()
                        self.faces.append(tuple(face))
                        self.uvs.append(tuple(flat[v - first] for v in face))

    def stalk(self, stalk: Stalk, foot: Vec3, tip: Vec3, sides: int = 5) -> None:
        """A tube open at its foot, closed by its last point; `foot` and `tip` are the colours of its ends."""
        points, last, first = stalk.points, len(stalk.points) - 1, len(self.verts)
        side: Vec3 = (1.0, 0.0, 0.0)
        for k, (p, r) in enumerate(zip(points, stalk.halves)):
            way = norm(sub(points[min(k + 1, last)], points[max(k - 1, 0)]))
            side = sub(side, scale(way, dot(side, way)))
            side = norm(side) if dot(side, side) > 1e-6 else norm(cross(way, (0.3, 1.0, 0.2)))
            two, color = cross(way, side), lerp(foot, tip, k / last)
            for s in range(sides):
                a = 2 * math.pi * s / sides
                self.verts.append(add(p, add(scale(side, r * math.cos(a)), scale(two, r * math.sin(a)))))
                self.colors.append(color)
        for k in range(last):
            for s in range(sides):
                a, b = first + k * sides + s, first + k * sides + (s + 1) % sides
                self.faces.append((a, b, b + sides, a + sides))
                self.uvs.append(((s / sides, k / last), ((s + 1) / sides, k / last), ((s + 1) / sides, (k + 1) / last), (s / sides, (k + 1) / last)))
        end = first + last * sides
        self.faces.append(tuple(range(end, end + sides)))
        self.uvs.append(((0.5, 1.0),) * sides)

    def add(self, mesh: Mesh, colors: Sequence[Vec3]) -> None:
        first = len(self.verts)
        self.verts += mesh.verts
        self.faces += [tuple(first + i for i in face) for face in mesh.faces]
        self.uvs += mesh.uvs
        self.colors += colors

    def mesh(self) -> tuple[Mesh, list[Vec3]]:
        return Mesh(tuple(self.verts), tuple(self.faces), (self.role,) * len(self.faces), tuple(self.uvs)), self.colors


def _width(outline: Outline, y: float) -> float:
    """How far out the margin is beside a place on the rib, of half the width."""
    rows = [(along, out) for _, out, along in outline.margin]
    for (a, one), (b, two) in zip(rows, rows[1:]):
        if a <= y <= b and b > a:
            return one + (two - one) * (y - a) / (b - a)
    return 0.0 if y > 0.5 else rows[0][1]
