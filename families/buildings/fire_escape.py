"""Fire escapes: platforms, railings, stairs and a drop ladder on a facade. No bpy."""
from dataclasses import dataclass

from .face import NO_BACK, Bay, Box, Quad, Vec3, face_box, face_pt

ESC_DEPTH: float = 0.9                 # fire escape platform depth
ESC_RAIL: float = 0.9                  # railing height
ESC_SLAB: float = 0.07                 # platform thickness
ESC_LADDER_STOP: float = 2.5           # drop ladder ends this far above the pavement


@dataclass(frozen=True)
class Escape:
    """Summary of one fire escape, for the sidecar."""
    face: str
    u0: float
    u1: float
    depth: float
    platforms: tuple[float, ...]   # z of every platform
    ladder: bool


def fire_escape(lo: Vec3, hi: Vec3, face: str, bays: list[Bay], storey_z: list[float],
                 n: int, v) -> tuple[list[Box], list[Quad], Escape | None]:
    """Platforms, rails, stairs, brackets and a drop ladder over one or two whole bays.
    Never over the entrance bay. Platforms start at the second storey."""
    if n < 2:
        return [], [], None

    def runs(k: int) -> list[int]:
        return [i for i in range(len(bays) - k + 1)
                if not any(b.entrance for b in bays[i:i + k])]

    k = v.escape_bays
    cand = runs(k)
    if not cand:
        k, cand = 1, runs(1)
    if not cand:
        return [], [], None
    i = cand[min(len(cand) - 1, int(v.escape_pick * len(cand)))]
    u0, u1 = bays[i].u0, bays[i + k - 1].u1
    boxes: list[Box] = []
    quads: list[Quad] = []

    def pt(u: float, z: float, off: float) -> Vec3:
        return face_pt(lo, hi, face, u, z, off)

    zs = [storey_z[s] for s in range(1, n)]
    for z in zs:
        boxes.append(face_box(lo, hi, face, u0, u1, z - ESC_SLAB, z, ESC_DEPTH, 0.0,
                               "metal", NO_BACK))
        for a in (u0 + 0.15, u1 - 0.23):
            boxes.append(face_box(lo, hi, face, a, a + 0.08, z - 0.4, z - ESC_SLAB,
                                   0.6, 0.0, "metal", ("out", "u-", "u+", "z-")))
        top = z + ESC_RAIL
        quads.append(Quad("metal", (pt(u0, z, ESC_DEPTH), pt(u1, z, ESC_DEPTH),
                                    pt(u1, top, ESC_DEPTH), pt(u0, top, ESC_DEPTH))))
        for u in (u0, u1):
            quads.append(Quad("metal", (pt(u, z, 0.0), pt(u, z, ESC_DEPTH),
                                        pt(u, top, ESC_DEPTH), pt(u, top, 0.0))))
    for j in range(len(zs) - 1):
        a, b = (u0 + 0.2, u1 - 0.2) if (j + v.escape_dir) % 2 == 0 else (u1 - 0.2, u0 + 0.2)
        quads.append(Quad("metal", (pt(a, zs[j], 0.15), pt(a, zs[j], 0.7),
                                    pt(b, zs[j + 1], 0.7), pt(b, zs[j + 1], 0.15))))
    ladder = zs[0] - ESC_LADDER_STOP > 0.3
    if ladder:
        boxes.append(face_box(lo, hi, face, u0 + 0.15, u0 + 0.6, ESC_LADDER_STOP,
                               zs[0] - ESC_SLAB, 0.62, 0.55, "metal", ("out", "u-", "u+")))
    return boxes, quads, Escape(face, round(u0, 4), round(u1, 4), ESC_DEPTH,
                                tuple(round(z, 4) for z in zs), ladder)
