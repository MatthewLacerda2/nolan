"""The pieces a plant's foliage is made of: a spray is several leaves on a twig as one piece, so that thousands of small
leaves cost hundreds of pieces; a floret is one flower of a head. Each is a `core/vegetation/leaf.py` `Shape`, in shares of
its width. Pure Python.
"""
import math

from core.mesh import Vec3, add, cross, norm, scale, sub
from core.vegetation.leaf import Shape

RIB = 0.012             # half as wide as a spray's twig is, of the spray's width
INSIDE = -0.55          # how far behind its first leaves a spray's twig starts, into the plant


class _Pieces:
    """Blades put together into one shape, each with a leaf's own UVs."""

    def __init__(self) -> None:
        self.points, self.faces, self.uvs = [], [], []

    def _put(self, points: list[Vec3], uvs: list, faces: tuple) -> None:
        first = len(self.points)
        self.points += points
        self.uvs += uvs
        self.faces += [tuple(first + i for i in face) for face in faces]

    def blade(self, foot: Vec3, along: Vec3, up: Vec3, length: float, wide: float, fold: float) -> None:
        """A pointed oval of two triangles, folded along its rib."""
        along = norm(along)
        across = norm(cross(along, up))
        up = cross(across, along)
        middle = add(foot, scale(along, 0.45 * length))
        lift = scale(up, fold * wide)
        left, right = (add(add(middle, scale(across, side * wide / 2)), lift) for side in (-1.0, 1.0))
        self._put([foot, right, add(foot, scale(along, length)), left], [(0.5, 0.0), (1.0, 0.45), (0.5, 1.0), (0.0, 0.45)],
                  ((0, 1, 2), (0, 2, 3)))

    def twig(self, start: float, end: float, half: float) -> None:
        self._put([(-half, start, 0.0), (half, start, 0.0), (0.0, end, 0.0)], [(0.45, 0.0), (0.55, 0.0), (0.5, 1.0)], ((0, 1, 2),))

    def leaf(self, points: tuple[Vec3, ...], faces: tuple, foot: Vec3, along: Vec3, up: Vec3, size: float) -> None:
        """A leaf with an outline of its own, as shares of its width: across, along and over its middle."""
        along = norm(along)
        across = norm(cross(along, up))
        up = cross(across, along)
        low, high = min(y for _, y, _ in points), max(y for _, y, _ in points)
        self._put([add(foot, scale(add(add(scale(across, x), scale(along, y)), scale(up, z)), size)) for x, y, z in points],
                  [(0.5 + 0.8 * x, (y - low) / (high - low)) for x, y, _ in points], faces)

    def shape(self) -> Shape:
        return Shape(tuple(self.points), tuple(self.faces), stalk=False, uvs=tuple(self.uvs))


def _box_spray(pairs: int = 4, inside: float = INSIDE) -> Shape:
    """Small ovals in pairs, each pair turned a quarter from the last, and one at the tip."""
    p = _Pieces()
    p.twig(inside, 0.2 * pairs + 0.15, RIB)
    for k in range(pairs):
        y, turn = 0.2 * k, 0.5 * math.pi * k + 0.35
        for side in (0.0, math.pi):
            out = (math.cos(turn + side), 0.0, math.sin(turn + side))
            p.blade((0.0, y, 0.0), add(out, (0.0, 0.75 + 0.12 * k, 0.0)), (-out[0], 1.0, -out[2]), 0.56 - 0.03 * k, 0.32, 0.12)
    p.blade((0.0, 0.2 * pairs - 0.04, 0.0), (0.1, 1.0, 0.06), (0.0, 0.0, 1.0), 0.42, 0.26, 0.12)
    return p.shape()


def _needle_spray(pairs: int = 7, inside: float = INSIDE) -> Shape:
    """Needles in two ranks along a twig, a little over it."""
    p = _Pieces()
    p.twig(inside, 0.21 * pairs + 0.15, 1.3 * RIB)
    for k in range(pairs):
        for side in (-1.0, 1.0):
            y = 0.21 * k + (0.1 if side > 0 else 0.0)
            p.blade((0.0, y, 0.0), (side, 0.62, 0.34 - 0.2 * (k % 2)), (0.0, 0.0, 1.0), 0.6 - 0.25 * k / pairs, 0.135, 0.1)
    p.blade((0.0, 0.21 * pairs - 0.02, 0.0), (0.05, 1.0, 0.1), (0.0, 0.0, 1.0), 0.42, 0.13, 0.1)
    return p.shape()


def _scale_spray(pairs: int = 8) -> Shape:
    """A flat plume of cords clad in scales, the longest a third of the way out; no single scale is drawn."""
    p = _Pieces()
    p.blade((0.0, -0.12, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), 2.0, 0.075, 0.2)
    for k in range(pairs):
        long = 0.68 * (1.0 - 0.75 * abs(k / (pairs - 1) - 0.25))
        for side in (-1.0, 1.0):
            y = 0.02 + 0.185 * k + (0.08 if side > 0 else 0.0)
            p.blade((0.0, y, 0.0), (0.62 * side, 1.0, 0.34 - 0.46 * (k % 2)), (0.0, 0.0, 1.0), long, 0.085, 0.2)
    return p.shape()


def _olive_spray(pairs: int = 5) -> Shape:
    """Narrow leaves in pairs, each pair turned a quarter from the last, and one at the tip."""
    p = _Pieces()
    p.twig(-0.15, 0.24 * pairs, RIB)
    for k in range(pairs):
        turn = 0.5 * math.pi * k + 0.4
        for side in (0.0, math.pi):
            out = (math.cos(turn + side), 0.0, math.sin(turn + side))
            p.blade((0.0, 0.24 * k, 0.0), add(out, (0.0, 0.85 + 0.1 * k, 0.0)), (-out[0], 1.0, -out[2]), 0.86 - 0.05 * k, 0.17, 0.1)
    p.blade((0.0, 0.24 * pairs - 0.05, 0.0), (0.1, 1.0, 0.06), (0.0, 0.0, 1.0), 0.6, 0.15, 0.1)
    return p.shape()


def _broad() -> Shape:
    """A hydrangea's leaf: a broad oval with a sunk rib and a tip that hangs."""
    edge = ((0.38, 0.28, 0.07), (0.5, 0.7, 0.05), (0.34, 1.12, -0.08))
    points = ((0.0, 0.0, 0.0), (0.0, 0.5, -0.03), (0.0, 1.0, -0.12), (0.0, 1.52, -0.32), *edge, *((-x, y, z) for x, y, z in edge))
    return Shape(points, ((0, 4, 1), (4, 5, 1), (1, 5, 2), (5, 6, 2), (2, 6, 3), (0, 1, 7), (7, 1, 8), (1, 2, 8), (8, 2, 9), (2, 3, 9)))


def _floret() -> Shape:
    """Four broad petals, a little cupped, about its middle."""
    p = _Pieces()
    for k in range(4):
        turn = 0.5 * math.pi * k + 0.25 * math.pi
        p.blade((0.0, 0.0, 0.0), (math.cos(turn), math.sin(turn), 0.3 if k % 2 else 0.12), (0.0, 0.0, 1.0), 0.54, 0.42, 0.1)
    return p.shape()


# an ivy's: three lobes, the middle one the longest, and the heart's two corners by the stalk
IVY = (((0.0, 0.0, 0.0), (0.27, -0.13, -0.04), (0.5, 0.27, -0.1), (0.24, 0.5, 0.03), (0.0, 1.08, -0.14), (-0.24, 0.5, 0.03),
        (-0.5, 0.27, -0.1), (-0.27, -0.13, -0.04)), ((0, 1, 2), (0, 2, 3), (0, 3, 4), (0, 4, 5), (0, 5, 6), (0, 6, 7)))


def _ivy_spray(leaves: tuple[tuple[float, float, float, float], ...]) -> Shape:
    """Ivy leaves that hang from a twig one under the other, each with its foot under the one before: (across, along, turn, size) of each."""
    p = _Pieces()
    p.twig(0.0, 1.2, 0.03)
    for k, (x, y, turn, size) in enumerate(leaves):
        p.leaf(*IVY, (x, y, 0.4 - 0.07 * k), (math.sin(turn), math.cos(turn), -0.22 + 0.1 * (k % 3)), (0.12 * x, 0.0, 1.0), size)
    return p.shape()


def _creeper() -> Shape:
    """A Boston ivy's leaf: broad, three lobes that point forward, folded a little along the rib of each."""
    edge = ((0.3, -0.16, -0.05), (0.5, 0.22, -0.08), (0.45, 0.68, -0.14), (0.21, 0.6, 0.02))
    points = ((0.0, 0.0, 0.0), (0.0, 0.5, 0.05), (0.0, 1.0, -0.12), *edge, *((-x, y, z) for x, y, z in edge))
    return Shape(points, ((0, 3, 4), (0, 4, 1), (4, 5, 6), (4, 6, 1), (1, 6, 2), (0, 8, 7), (0, 1, 8), (8, 10, 9), (8, 1, 10), (1, 2, 10)),
                 uvs=tuple((0.5 + 0.8 * x, (y + 0.16) / 1.16) for x, y, _ in points))


# a bougainvillea's: a broad oval with a point, folded along its rib
OVAL = (((0.0, 0.0, 0.0), (0.31, 0.2, 0.06), (0.3, 0.55, 0.03), (0.0, 1.0, -0.12), (-0.3, 0.55, 0.03), (-0.31, 0.2, 0.06)),
        ((0, 1, 2), (0, 2, 3), (0, 3, 4), (0, 4, 5)))


def _oval_spray() -> Shape:
    """A bougainvillea's leaves, one by one along a twig, no two turned alike; the unit is a leaf's length."""
    p = _Pieces()
    p.twig(0.0, 1.5, 0.02)
    for y, turn, rise, roll, size in ((0.05, -0.9, 0.35, -0.5, 0.85), (0.35, 1.15, 0.1, 0.45, 1.0), (0.72, -1.3, 0.3, 0.2, 0.95),
                                      (1.05, 0.75, -0.15, -0.35, 0.9), (1.35, -0.25, 0.2, 0.25, 0.72)):
        p.leaf(*OVAL, (0.08 * math.sin(turn), y, 0.05), (math.sin(turn), math.cos(turn), rise), (roll, 0.0, 1.0), size)
    return p.shape()


def _bracts() -> Shape:
    """Three flowers of a bougainvillea, each three papery bracts that stand round it; the unit is a bract's length."""
    p = _Pieces()
    for k in range(3):
        way = 2.0 * math.pi * k / 3 + 0.4
        out = (math.cos(way), math.sin(way), 0.0)
        axis = norm(add(out, (0.0, 0.0, 1.1)))
        one = norm(cross(axis, (0.31, 0.95, 0.05)))
        two, foot = cross(axis, one), add(scale(out, 0.42), (0.0, 0.0, 0.1))
        for j in range(3):
            turn = 2.0 * math.pi * j / 3 + way
            side = add(scale(one, math.cos(turn)), scale(two, math.sin(turn)))
            p.blade(foot, add(side, scale(axis, 0.85)), sub(axis, side), 1.0, 0.74, 0.14)
    return p.shape()


SHAPES: dict[str, Shape] = {"box": _box_spray(), "yew": _needle_spray(), "scale": _scale_spray(), "broad": _broad(),
                            "floret": _floret(), "olive": _olive_spray(),
                            "ivy": _ivy_spray(((-0.3, 0.0, -0.55, 0.95), (0.38, 0.22, 0.5, 1.0), (-0.36, 0.62, -0.3, 1.0), (0.3, 0.86, 0.35, 0.92),
                                               (-0.04, 1.2, -0.05, 0.85))),
                            "ivy young": _ivy_spray(((0.24, 0.05, 0.6, 0.8), (-0.26, 0.4, -0.45, 0.75), (0.06, 0.75, 0.1, 0.62))),
                            "creeper": _creeper(), "oval spray": _oval_spray(), "bracts": _bracts(),
                            # what has grown since the last clipping, on a twig that reaches further in
                            "box shoot": _box_spray(6, 1.3 / 0.55 * INSIDE), "yew shoot": _needle_spray(9, 1.3 / 0.55 * INSIDE)}
