"""The pieces a plant's foliage is made of: a spray is several leaves on a twig as one piece, so that thousands of small
leaves cost hundreds of pieces; a floret is one flower of a head. Each is a `core/vegetation/leaf.py` `Shape`, in shares of
its width. Pure Python.
"""
import math

from core.mesh import Vec3, add, cross, norm, scale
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


SHAPES: dict[str, Shape] = {"box": _box_spray(), "yew": _needle_spray(), "scale": _scale_spray(), "broad": _broad(),
                            "floret": _floret(), "olive": _olive_spray(),
                            # what has grown since the last clipping, on a twig that reaches further in
                            "box shoot": _box_spray(6, 1.3 / 0.55 * INSIDE), "yew shoot": _needle_spray(9, 1.3 / 0.55 * INSIDE)}
