"""The mesh of a plant's leaves: each a stalk and a blade of a few folded triangles, all of one shape. Pure Python."""
from typing import NamedTuple

from core.mesh import Mesh, Vec3, add, cross, face_area, scale

ROLE = "leaves"
STALK = 0.004           # half as wide as a stalk is at its twig, m


class Shape:
    """A blade, as shares of its width: `points` are across, along, and how far over its middle, the first
    where the stalk ends; `faces` count them from 0. One whose stalk is too short to see has none drawn. A piece of
    several leaves, a spray, gives the UVs of its points itself, so that each of its leaves has a blade's."""

    def __init__(self, points: tuple[Vec3, ...], faces: tuple[tuple[int, int, int], ...], stalk: bool = True,
                 uvs: tuple[tuple[float, float], ...] = ()) -> None:
        self.points, self.stalk = points, stalk
        first = 2 if stalk else 0       # the stalk's two points on the twig come before the blade's
        self.faces = (((0, 1, 2),) if stalk else ()) + tuple(tuple(first + i for i in face) for face in faces)
        self.reach = max(y for _, y, _ in points)
        uvs = ((0.5, 0.0),) * first + (uvs or tuple((round(0.5 + x, 4), round(max(0.0, y) / self.reach, 4))
                                                    for x, y, _ in points))
        self.uvs = tuple(tuple(uvs[i] for i in face) for face in self.faces)
        self.corners = first + len(points)
        corners = [scale(p, 1.0) for p in points]
        blade = Mesh(tuple(corners), faces, (ROLE,) * len(faces))
        areas = [face_area(blade, face) for face in faces]
        self.area = sum(areas)      # of its width squared
        self.middle = tuple(sum(own * sum(points[i][k] for i in face) for own, face in zip(areas, faces)) / (3 * self.area) for k in range(3))


def _pinnate(pairs: int) -> Shape:
    """Leaflets to either side of a rib and one at its end, each a triangle on the rib."""
    points, faces, step = [(0.0, 0.0, 0.0)], [], 1.6 / pairs
    for k in range(pairs):
        y, first = 0.1 + step * k, len(points)
        size = 0.5 * (0.8 + 0.2 * min(k, pairs - 1 - k, 1))
        dip = -0.12 * (y / 1.6) ** 2
        points += [(0.0, y, dip), (0.0, y + 0.8 * step, dip), (size, y + 0.75 * step, dip - 0.1),
                   (-size, y + 0.75 * step, dip - 0.1)]
        faces += [(first, first + 2, first + 1), (first, first + 1, first + 3)]
    end = len(points)
    points += [(-0.12, 1.66, -0.13), (0.12, 1.66, -0.13), (0.0, 2.05, -0.2)]
    return Shape(tuple(points), (*faces, (end, end + 1, end + 2)))


SHAPES: dict[str, Shape] = {
    # a plane's: three broad lobes
    "palmate": Shape(((0.0, 0.0, 0.0), (0.5, 0.38, -0.08), (0.24, 0.52, 0.03), (0.0, 0.92, -0.16), (-0.24, 0.52, 0.03),
                      (-0.5, 0.38, -0.08)), ((0, 1, 2), (0, 2, 3), (0, 3, 4), (0, 4, 5))),
    # an oak's: two pairs of lobes and one at the end, cut nearly to the rib
    "lobed": Shape(((0.0, 0.0, 0.0), (0.0, 0.5, 0.0), (0.0, 0.85, -0.03), (0.46, 0.46, -0.08), (-0.46, 0.46, -0.08),
                    (0.5, 0.95, -0.1), (-0.5, 0.95, -0.1), (0.13, 0.8, -0.03), (0.0, 1.35, -0.14), (-0.13, 0.8, -0.03)),
                   ((0, 3, 1), (0, 1, 4), (1, 5, 2), (1, 2, 6), (7, 8, 9))),
    # a ginkgo's: a fan with a notch in its edge
    "fan": Shape(((0.0, 0.0, 0.0), (0.5, 0.5, -0.05), (0.27, 0.74, 0.04), (0.0, 0.66, -0.02), (-0.27, 0.74, 0.04),
                  (-0.5, 0.5, -0.05)), ((0, 1, 2), (0, 2, 3), (0, 3, 4), (0, 4, 5))),
    # an elm's: a pointed oval folded along its rib
    "oval": Shape(((0.0, 0.0, 0.0), (0.5, 0.8, 0.1), (0.0, 1.9, -0.12), (-0.5, 0.8, 0.1)), ((0, 1, 2), (0, 2, 3)),
                  stalk=False),
    # a honey locust's: a rib with leaflets, each of which stands for about two
    "pinnate": _pinnate(5),
}


# A leaf at a distance, where its outline is a few points of the picture: two triangles or one.
_KITE = Shape(((0.0, 0.0, 0.0), (0.5, 0.42, 0.0), (0.0, 1.0, -0.06), (-0.5, 0.42, 0.0)), ((0, 1, 2), (0, 2, 3)), stalk=False)
_LONG = Shape(((0.0, 0.0, 0.0), (0.5, 0.85, 0.05), (0.0, 1.9, -0.08), (-0.5, 0.85, 0.05)), ((0, 1, 2), (0, 2, 3)), stalk=False)
_CHIP = Shape(((-0.5, 0.2, 0.0), (0.5, 0.2, 0.0), (0.0, 1.1, 0.0)), ((0, 1, 2),), stalk=False)
_LONG_CHIP = Shape(((-0.5, 0.2, 0.0), (0.5, 0.2, 0.0), (0.0, 1.8, 0.0)), ((0, 1, 2),), stalk=False)

# what a leaf of each shape is at levels 1 and 2, and the share of the leaves that is left there (coarser.py)
Coarser = tuple[tuple[Shape, float], tuple[Shape, float]]
COARSER: dict[str, Coarser] = {
    "palmate": ((_KITE, 0.75), (_CHIP, 0.45)),
    "lobed": ((_KITE, 0.8), (_CHIP, 0.5)),
    "fan": ((_KITE, 0.8), (_CHIP, 0.45)),
    "oval": ((_LONG_CHIP, 0.6), (_LONG_CHIP, 0.2)),
    "pinnate": ((_pinnate(2), 0.75), (_LONG_CHIP, 0.6)),
}


class Leaf(NamedTuple):
    branch: int         # what it grows on
    foot: Vec3          # where its stalk leaves, on that branch's line
    base: Vec3          # where the blade starts
    along: Vec3         # from there to the blade's tip
    face: Vec3          # its upper side
    width: float
    tone: float         # 0 the darkest to 1 the lightest of the plant's greens


def lowest(leaf: Leaf, corners: tuple[Vec3, ...]) -> float:
    """The height of the lowest corner of a leaf's blade; `corners` are its shape's `points`."""
    across = leaf.along[0] * leaf.face[1] - leaf.along[1] * leaf.face[0]        # how far up its breadth goes
    return leaf.base[2] + leaf.width * min(x * across + y * leaf.along[2] + z * leaf.face[2] for x, y, z in corners)


def leaf_mesh(leaves: tuple[Leaf, ...], shape: Shape, role: str = ROLE) -> Mesh:
    """`shape.corners` vertices and `shape.faces` a leaf, in the leaves' order. UVs: U across the blade and V
    along it, 0 to 1."""
    verts, faces = [], []
    for leaf in leaves:
        across, first = cross(leaf.along, leaf.face), len(verts)
        if shape.stalk:
            verts += [add(leaf.foot, scale(across, -STALK)), add(leaf.foot, scale(across, STALK))]
        for x, y, z in shape.points:
            x, y, z = x * leaf.width, y * leaf.width, z * leaf.width
            verts.append(tuple(p + x * a + y * b + z * c
                               for p, a, b, c in zip(leaf.base, across, leaf.along, leaf.face)))
        faces += [tuple(first + i for i in f) for f in shape.faces]
    return Mesh(tuple(verts), tuple(faces), (role,) * len(faces), shape.uvs * len(leaves))
