"""Simple framed panes (shopfronts, lobbies, plain faces) and the stone dressing around a
window. No bpy. The windows of a full face are in glazing.py, with what both become coarser."""
from dataclasses import replace

from .detail import WHOLE, Fine
from .face import NO_BACK, OUT_ONLY, Box, BoxRole, Opening, Vec3, face_box

FRAME: float = 0.07                    # window/door frame member width
FRAME_DEPTH: float = 0.06
PANE_IN: float = 0.02                  # a pane's edge into its hole, behind the frame
DRESS_REACH: float = 0.12              # widest sill or head past a window side (window_dressing)
DRESS_OUT: dict[str, float] = {"flat": 0.12, "surround": 0.12, "keystone": 0.14, "hood": 0.2}   # and off the wall


def frame_ring(lo: Vec3, hi: Vec3, face: str, u0: float, u1: float, z0: float, z1: float,
               depth: float) -> list[Box]:
    """Four frame members lining a hole, `depth` behind the wall. Only the
    street-facing face and the edge facing the opening are built."""
    def box(a: float, b: float, c: float, d: float, keep: tuple[str, ...]) -> Box:
        return face_box(lo, hi, face, a, b, c, d, -depth, -depth - FRAME_DEPTH, "frame", keep)

    iu0, iu1, iz0, iz1 = u0 + FRAME, u1 - FRAME, z0 + FRAME, z1 - FRAME
    return [box(u0, iu0, z0, z1, ("out", "u+")), box(iu1, u1, z0, z1, ("out", "u-")),
            box(iu0, iu1, z0, iz0, ("out", "z+")), box(iu0, iu1, iz1, z1, ("out", "z-"))]


def pane(lo: Vec3, hi: Vec3, face: str, u0: float, u1: float, z0: float, z1: float,
         depth: float) -> Box:
    return face_box(lo, hi, face, u0, u1, z0, z1, -depth - 0.04, -depth - 0.07,
                    "glass", OUT_ONLY)


def bar(lo: Vec3, hi: Vec3, face: str, u0: float, u1: float, z0: float, z1: float,
        depth: float, role: BoxRole = "frame") -> Box:
    return face_box(lo, hi, face, u0, u1, z0, z1, -depth, -depth - FRAME_DEPTH, role,
                    ("out", "u-", "u+", "z-", "z+"))


def framed(lo: Vec3, hi: Vec3, face: str, u0: float, u1: float, z0: float, z1: float,
           depth: float, vbars: tuple[float, ...] = (), hbars: tuple[float, ...] = ()) -> list[Box]:
    """Frame ring, optional bars and one pane."""
    out = frame_ring(lo, hi, face, u0, u1, z0, z1, depth)
    out.append(pane(lo, hi, face, u0 + PANE_IN, u1 - PANE_IN, z0 + PANE_IN, z1 - PANE_IN, depth))
    iu0, iu1, iz0, iz1 = u0 + FRAME, u1 - FRAME, z0 + FRAME, z1 - FRAME
    half = FRAME / 2
    xs = [iu0 + f * (iu1 - iu0) for f in vbars]
    out += [bar(lo, hi, face, x - half, x + half, iz0, iz1, depth) for x in xs]
    edges = [iu0] + [e for x in xs for e in (x - half, x + half)] + [iu1]
    for f in hbars:
        z = iz0 + f * (iz1 - iz0)
        out += [bar(lo, hi, face, a, b, z - half, z + half, depth)
                for a, b in zip(edges[::2], edges[1::2])]
    return out


def window_dressing(lo: Vec3, hi: Vec3, o: Opening, fine: Fine = WHOLE) -> list[Box]:
    """Stone sill and head around a window, standing proud of the wall.
    "plain" (non-full faces) is a thin sill inside the reveal, so nothing leaves the wall."""
    def trim(u0: float, u1: float, z0: float, z1: float, out: float = 0.12) -> Box:
        keep = fine.sides("trim", NO_BACK, u1 - u0, z1 - z0, out)
        return replace(face_box(lo, hi, o.face, u0, u1, z0, z1, out, 0.0, "trim", keep), tag="dressing")

    style = o.variant
    if style == "none":
        return []
    u0, u1, z0, z1 = o.u0, o.u1, o.z0, o.z1
    if style == "plain":
        return [replace(face_box(lo, hi, o.face, u0, u1, z0, z0 + 0.05, -0.02, -0.6 * o.recess,
                                 "trim", fine.sides("trim", ("out", "u-", "u+", "z+"), u1 - u0, 0.05, 0.6 * o.recess)), tag="dressing")]
    parts = [trim(u0 - 0.06, u1 + 0.06, z0 - 0.08, z0)]
    if style == "flat":
        parts.append(trim(u0 - 0.06, u1 + 0.06, z1, z1 + 0.14))
    elif style == "hood":
        parts.append(trim(u0 - 0.08, u1 + 0.08, z1, z1 + 0.1, 0.08))
        parts.append(trim(u0 - 0.12, u1 + 0.12, z1 + 0.1, z1 + 0.18, DRESS_OUT[style]))
    elif style == "keystone":
        parts.append(trim(u0 - 0.1, o.uc - 0.11, z1, z1 + 0.16, 0.08))
        parts.append(trim(o.uc - 0.11, o.uc + 0.11, z1, z1 + 0.24, DRESS_OUT[style]))
        parts.append(trim(o.uc + 0.11, u1 + 0.1, z1, z1 + 0.16, 0.08))
    elif style == "surround":
        parts.append(trim(u0 - 0.1, u0, z0, z1, 0.06))
        parts.append(trim(u1, u1 + 0.1, z0, z1, 0.06))
        parts.append(trim(u0 - 0.1, u1 + 0.1, z1, z1 + 0.14, 0.1))
    return parts
