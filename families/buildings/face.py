"""What a facade is described with: openings, bays, boxes and quads placed on a face.

Pure bookkeeping, no bpy. A part is placed in face-local terms: u along the face (X on
the front and back, Y on the sides), z up, and an offset along the face's normal,
positive outward from the wall.
"""
from dataclasses import dataclass
from functools import lru_cache
from typing import Literal

from core.mesh import Mesh

FACES: tuple[str, ...] = ("front", "back", "left", "right")
NORMAL_AXIS: dict[str, int] = {"front": 1, "back": 1, "left": 0, "right": 0}
_SIGN: dict[str, float] = {"front": -1.0, "back": 1.0, "left": -1.0, "right": 1.0}
U_AXIS: dict[str, int] = {"front": 0, "back": 0, "left": 1, "right": 1}

# visible-face sets in face-local terms (see face_box)
NO_BACK: tuple[str, ...] = ("out", "u-", "u+", "z-", "z+")
OUT_ONLY: tuple[str, ...] = ("out",)
STEP_FACES: tuple[str, ...] = ("out", "u-", "u+", "z+")

Vec3 = tuple[float, float, float]
OpeningKind = Literal["window", "shopfront", "door"]
BoxRole = Literal["facade", "base", "curtain", "trim", "frame", "glass", "door", "metal",
                  "blind", "ac", "awning", "shutter", "brick", "wood", "old_wall", "cut"]


@dataclass(frozen=True)
class Opening:
    kind: OpeningKind
    face: str
    u0: float        # extent along the face (X for front/back, Y for sides)
    u1: float
    z0: float
    z1: float
    recess: float
    uc: float        # centre along the face
    variant: str = ""  # window dressing, entrance type for doors, layout for shops
    bay_u0: float = 0.0   # the bay the opening sits in (doors only)
    bay_u1: float = 0.0
    blind: float = 0.0    # share of the window's height a drawn blind covers, from the top
    air_conditioner: bool = False   # a unit stands in the lower sash


@dataclass(frozen=True)
class Box:
    role: BoxRole
    lo: Vec3
    hi: Vec3
    faces: tuple[str, ...] | None = None  # subset of "-x +x -y +y -z +z"; None = closed box
    tag: str = ""         # what it is a part of, for the tests; a row building's windows have none


@dataclass(frozen=True)
class Quad:
    """A flat quad given by its four corners, counter-clockwise from the side it is seen
    from. Only "metal" (rails, bars, stairs) and "awning" are seen from both."""
    role: BoxRole
    pts: tuple[Vec3, Vec3, Vec3, Vec3]
    tag: str = ""


@dataclass(frozen=True)
class Solid:
    """A mesh made with the operations of core/mesh.py, in metres on the building; its faces name their roles."""
    mesh: Mesh
    tag: str


@dataclass(frozen=True)
class RoofPart:
    """Something that stands on the roof: the middle of its foot and its size along x, y and z."""
    kind: str
    position: Vec3
    size: Vec3

    @property
    def box(self) -> tuple[Vec3, Vec3]:
        (x, y, z), (w, d, h) = self.position, self.size
        return (x - w / 2, y - d / 2, z), (x + w / 2, y + d / 2, z + h)


@dataclass(frozen=True)
class Tier:
    """A closed solid: the box lo..hi less its cutters or, on a tower, `outline` pushed up
    from lo to hi (lo and hi then bound it)."""
    lo: Vec3
    hi: Vec3
    role: Literal["facade", "base", "curtain"]   # material of the solid
    cutters: tuple[Box, ...] = ()     # role "cut", subtracted from this solid
    outline: tuple[tuple[float, float], ...] = ()    # counter-clockwise from above
    slope: Vec3 | None = None         # (a, b, c): the top is z = a x + b y + c, not flat


@dataclass(frozen=True)
class Bay:
    u0: float
    u1: float
    windows: int          # 1 or 2 windows side by side
    entrance: bool = False


def _plane(lo: Vec3, hi: Vec3, face: str) -> float:
    return {"front": lo[1], "back": hi[1], "left": lo[0], "right": hi[0]}[face]


@lru_cache(maxsize=None)
def _global_faces(face: str, keep: tuple[str, ...] | None) -> tuple[str, ...] | None:
    """Translate face-local names (out, in, u-, u+, z-, z+) to box faces (-x ... +z)."""
    if keep is None:
        return None
    axis = "xyz"
    na, ua = NORMAL_AXIS[face], U_AXIS[face]
    out = "-" if _SIGN[face] < 0 else "+"
    inn = "+" if out == "-" else "-"
    names = {"out": out + axis[na], "in": inn + axis[na], "u-": "-" + axis[ua],
             "u+": "+" + axis[ua], "z-": "-z", "z+": "+z"}
    return tuple(sorted(names[k] for k in keep))


def face_box(lo: Vec3, hi: Vec3, face: str, u0: float, u1: float,
             z0: float, z1: float, off0: float, off1: float, role: BoxRole,
             keep: tuple[str, ...] | None = None) -> Box:
    """Box on a facade. off0/off1 are offsets along the face normal,
    positive = outward from the wall, negative = into the building.
    `keep` lists the visible faces in face-local terms; None keeps all six."""
    plane = _plane(lo, hi, face)
    d0 = plane + _SIGN[face] * off0
    d1 = plane + _SIGN[face] * off1
    a: list[float] = [0.0, 0.0, 0.0]
    b: list[float] = [0.0, 0.0, 0.0]
    ua, na = U_AXIS[face], NORMAL_AXIS[face]
    a[ua], b[ua] = min(u0, u1), max(u0, u1)
    a[2], b[2] = min(z0, z1), max(z0, z1)
    a[na], b[na] = min(d0, d1), max(d0, d1)
    return Box(role=role, lo=(a[0], a[1], a[2]), hi=(b[0], b[1], b[2]),
               faces=_global_faces(face, keep))


def face_pt(lo: Vec3, hi: Vec3, face: str, u: float, z: float, off: float) -> Vec3:
    """A point on a facade: u along the face, z up, off out from the wall."""
    p: list[float] = [0.0, 0.0, z]
    p[U_AXIS[face]] = u
    p[NORMAL_AXIS[face]] = _plane(lo, hi, face) + _SIGN[face] * off
    return (p[0], p[1], p[2])


def face_ring(lo: Vec3, hi: Vec3, z0: float, z1: float, out: float, inward: float,
              role: BoxRole = "trim", faces: tuple[str, ...] = FACES,
              keep: tuple[str, ...] | None = None) -> list[Box]:
    """Band around the top of a solid, on the given faces only.

    Front and back run past a corner by `out` when the neighbouring side face is
    in `faces` too (the band wraps the corner); otherwise they stop flush with the
    side plane. The sides fit between the front and back bands.
    """
    parts: list[Box] = []
    for face in faces:
        ua = U_AXIS[face]
        if face in ("front", "back"):
            u0 = lo[ua] - (out if "left" in faces else 0.0)
            u1 = hi[ua] + (out if "right" in faces else 0.0)
        else:
            u0 = lo[ua] + (inward if "front" in faces else 0.0)
            u1 = hi[ua] - (inward if "back" in faces else 0.0)
        parts.append(face_box(lo, hi, face, u0, u1, z0, z1, out, -inward, role, keep))
    return parts
