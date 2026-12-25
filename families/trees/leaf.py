"""The mesh of a tree's leaves: each a stalk and a blade of three folded lobes. Pure Python."""
from core.mesh import Mesh, add, cross, scale

from .foliage import Leaf

ROLE = "leaves"
# the blade, as shares of its width: across, along, and how far it dips below its middle
BASE, TOP = (0.0, 0.0, 0.0), (0.0, 0.92, -0.16)
NOTCH, LOBE = (0.24, 0.52, 0.03), (0.5, 0.38, -0.08)
STALK = 0.004           # half as wide as a stalk is at its twig, m
FACES = ((0, 1, 2), (2, 3, 4), (2, 4, 5), (2, 5, 6), (2, 6, 7))
UVS = tuple(tuple(((0.5, 0.0), (0.5, 0.0), (0.5, 0.05), (1.0, 0.41), (0.74, 0.57), (0.5, 1.0), (0.26, 0.57),
                   (0.0, 0.41))[i] for i in face) for face in FACES)


def leaf_mesh(leaves: tuple[Leaf, ...]) -> Mesh:
    """Eight vertices and five triangles a leaf, in the leaves' order. UVs: U across the blade and V
    along it, 0 to 1."""
    verts, faces = [], []
    left_notch, left_lobe = ((-x, y, z) for x, y, z in (NOTCH, LOBE))
    for leaf in leaves:
        across, first = cross(leaf.along, leaf.face), len(verts)
        verts += [add(leaf.foot, scale(across, -STALK)), add(leaf.foot, scale(across, STALK))]
        for x, y, z in (BASE, LOBE, NOTCH, TOP, left_notch, left_lobe):
            x, y, z = x * leaf.width, y * leaf.width, z * leaf.width
            verts.append(tuple(p + x * a + y * b + z * c
                               for p, a, b, c in zip(leaf.base, across, leaf.along, leaf.face)))
        faces += [tuple(first + i for i in f) for f in FACES]
    return Mesh(tuple(verts), tuple(faces), (ROLE,) * len(faces), UVS * len(leaves))
