"""What a piece of furniture weighs, and where: its parts' meshes by what each is of. Pure Python."""
from collections.abc import Mapping, Sequence

from core.mesh import Mesh, cross, dot, face_area

from .parts import Bar, Shape

DENSITY = {"wood": 650.0, "paint": 650.0, "metal": 7850.0, "steel": 7850.0, "rattan": 600.0, "cane": 500.0, "cord": 700.0,
           "wicker": 900.0, "plastic": 900.0, "mesh": 180.0, "fabric": 120.0, "leather": 150.0, "rubber": 1200.0, "canvas": 120.0, "concrete": 2300.0,
           "stone": 2700.0, "glass": 2500.0, "brass": 8500.0,
           "ceramic": 2300.0, "blown": 2500.0, "milk": 2500.0, "clear": 2500.0, "tinted": 2500.0, "linen": 200.0, "bulb": 300.0,
           "sleeve": 900.0, "enamel": 7850.0, "laminate": 720.0, "card": 700.0}        # kg/m3; of plastic, with the ribs and hollows a moulded part has
HOLLOW = {"ceramic": 0.006, "blown": 0.005}     # thrown, cast or blown round nothing: its wall, m
METALS = ("metal", "steel", "brass", "enamel")
WALL = 0.0012           # of a metal tube, m
SHEET = 0.0010          # and of what is pressed or folded from sheet: seats, backs, legs and rails with flat sides
FRAMES = ("frame", "swivel", "column", "ring", "rod")    # the roles made of tube: what holds a piece up, what of that turns, and an office chair's gas spring and foot ring


def weight(parts: Sequence[Shape], solids: Mapping[str, Sequence[Mesh]], surfaces: Mapping[str, str]) -> tuple[float, float, float]:
    """(kg, x, y) of the centre of mass. `surfaces` is what each role is of; metal of a role of `FRAMES` is tube,
    or folded from sheet where it is not round, and of any other pressed from one sheet; a `solid` part is metal
    all through. What is `filled`, as a cushion or a hollow box is, weighs that for all it holds, whatever its surface."""
    total = mx = my = 0.0
    for p in parts:
        surface = surfaces[p.role]
        for m in solids[p.name]:
            v, x, y = _moments(m)
            filled = getattr(p, "filled", None)
            density = DENSITY[surface] if filled is None else filled
            if filled is None and surface in METALS and not p.solid:   # hollow, or one sheet that the mesh gives two faces
                wall = SHEET / 2 if p.role not in FRAMES else WALL if isinstance(p, Bar) and p.round else SHEET
                density *= min(1.0, wall * sum(face_area(m, f) for f in m.faces) / v)
            elif surface in HOLLOW:
                density *= min(1.0, HOLLOW[surface] * sum(face_area(m, f) for f in m.faces) / v)
            total, mx, my = total + density * v, mx + density * x, my + density * y
    return total, mx / total, my / total


def _moments(mesh: Mesh) -> tuple[float, float, float]:
    """A closed mesh's volume, and that times its middle's x and y."""
    total = mx = my = 0.0
    for f in mesh.faces:
        a = mesh.verts[f[0]]
        for i, j in zip(f[1:-1], f[2:]):
            b, c = mesh.verts[i], mesh.verts[j]
            v = dot(a, cross(b, c)) / 6.0
            total += v
            mx += v * (a[0] + b[0] + c[0]) / 4
            my += v * (a[1] + b[1] + c[1]) / 4
    return total, mx, my
