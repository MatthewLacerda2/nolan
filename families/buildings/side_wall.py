"""A `blank` face of a row building: a flat wall that shows where a lower neighbour or a gap stands. No bpy.

It never leaves its plane and has no openings. Its relief is cut in: the wall between the chimney
breasts, the corners and the top lies RELIEF deeper, so the breasts, which carry the stacks on the
roof, stay in the plane of the lot. In that wall the brick of a lower house that once stood here may show,
from the pavement
or the base up, a shade off the wall's own colour.
Over the roof a parapet steps down from the cornice to the back, round the stacks.
"""
from collections.abc import Sequence

from core.mesh import extrude
from core.streams import Streams

from .detail import WHOLE, Fine
from .face import Box, RoofPart, Solid, Vec3, face_box, face_pt

THICK: float = 0.22             # of the parapet: a brick and a half shared by two houses
COPING: float = 0.08
COPING_IN: float = 0.05         # past the inside of the parapet
LOWEST: float = 0.61            # of the parapet, its coping included
STEP_UP: tuple[float, float] = (0.15, 0.5)      # of its front end over the cornice
CAPPED: float = 0.45            # a breast without a stack ends this much over the parapet
RELIEF: float = 0.06
CORNER: float = 0.6             # of whole wall at both ends of the face
HEAD: float = 0.35              # and under the roof
FOOT: float = 0.3
FIELD_MIN: float = 0.5          # the narrowest field worth cutting
BREAST: tuple[float, float] = (1.0, 2.0)        # a breast's width where it has no stack
BESIDE: float = 0.12            # and how much wider than its stack it is
OLD_LENGTH: tuple[float, float] = (5.0, 15.0)   # of an old house, from the street back
OLD_STOREYS: tuple[float, float] = (1.0, 4.0)   # and its height, in storeys of this building
OLD_CHANCE: float = 0.14        # of a wall; many have no room for one
OLD_OUT: float = 0.03           # the old brick stands this far out of the field


def _parapet(lo: Vec3, hi: Vec3, face: str, runs: Sequence[tuple[float, float, float]],
             lip: float = COPING_IN, fine: Fine = WHOLE) -> list[Box]:
    """A wall in the plane of a face with a coping, by runs of (u0, u1, height with the coping).
    The coping stands `lip` over its inside. Coarser, it has no underside."""
    out = []
    shut = ("+x", "+y", "+z", "-x", "-y") if fine.slack("trim") else None
    for u0, u1, h in runs:
        if u1 - u0 > 0.005:
            top = hi[2] + h
            wall = face_box(lo, hi, face, u0, u1, hi[2], top - COPING, 0.0, -THICK, "facade")
            cope = face_box(lo, hi, face, u0, u1, top - COPING, top, 0.0, -THICK - lip, "trim")
            out += [Box("facade", wall.lo, wall.hi, None, "side_parapet"), Box("trim", cope.lo, cope.hi, shut, "side_coping")]
    return out


def end_wall(lo: Vec3, hi: Vec3, face: str, ends: tuple[float, float], fine: Fine = WHOLE) -> list[Box]:
    """A blank front or back: a level parapet, as chimneys stand by the side walls."""
    return _parapet(lo, hi, face, [(*ends, LOWEST)], 0.0, fine)


def _steps(seeded: Streams, face: str, a: float, b: float, crest: float) -> list[tuple[float, float, float]]:
    """The parapet's runs from the street at a to the back at b, each lower than the one before."""
    count = seeded("parapet steps", face).pick((2, 2, 3, 4))
    size = seeded("parapet line", face)
    high, first = crest + size.draw(STEP_UP), size.draw((0.12, 0.4))
    stops = [a, *(a + (b - a) * (first + (1 - first) * i / (count - 1)) for i in range(count - 1)), b]
    return [(u0, u1, high + (LOWEST - high) * i / (count - 1)) for i, (u0, u1) in enumerate(zip(stops, stops[1:]))]


def side_wall(lo: Vec3, hi: Vec3, face: str, ends: tuple[float, float], crest: float, stacks: Sequence[RoofPart],
              field_foot: float, storey: float, seeded: Streams, fine: Fine = WHOLE
              ) -> tuple[list[Box], list[Solid], tuple[Box, ...]]:
    """The blank `face`, left or right, of the top tier lo..hi. `ends` are where the parapets of the front
    and the back end, `crest` is the height of the cornice over the roof, `stacks` are the chimneys in
    this wall, `field_foot` is where the relief may begin,
    `storey` the height of one. Gives its parapet, its old house, and what is cut from the tier, at every level: an old
    house stands in it, and its cut goes down past its foot."""
    stood = sorted((c.box[0][1], c.box[1][1]) for c in stacks)
    breasts = [(a - BESIDE, b + BESIDE, True) for a, b in stood]
    if not breasts:
        size = seeded("breast", face)
        wide = min(size.draw(BREAST), 0.3 * (hi[1] - lo[1]))
        mid = lo[1] + (hi[1] - lo[1]) * size.draw((0.3, 0.7))
        breasts = [(mid - wide / 2, mid + wide / 2, False)]

    # the parapet stops at a stack, which is in its place, and steps up over a breast without one
    runs = []
    for a, b, h in _steps(seeded, face, *ends, crest):
        for u0, u1, stack in breasts:
            cut0, cut1 = (u0 + BESIDE, u1 - BESIDE) if stack else (u0, u1)
            if a < cut1 and cut0 < b:
                runs.append((a, cut0, h))
                if not stack and a <= cut0:
                    runs.append((cut0, cut1, h + CAPPED))
                a = max(a, cut1)
        runs.append((a, b, h))
    boxes = _parapet(lo, hi, face, runs, fine=fine)

    z0, z1 = field_foot + FOOT, hi[2] - HEAD
    edges = [lo[1] + CORNER, *(u for a, b, _ in breasts for u in (a, b)), hi[1] - CORNER]
    fields = [(a, b) for a, b in zip(edges[::2], edges[1::2]) if b - a > FIELD_MIN] if z1 - z0 > 1.0 else []
    cutters = [face_box(lo, hi, face, a, b, z0, z1, 0.1, -RELIEF, "cut") for a, b in fields]
    solids: list[Solid] = []
    if fields and fields[0][0] < lo[1] + CORNER + 1e-6 and seeded("old neighbour", face).chance(OLD_CHANCE):
        solids = _old_house(lo, hi, face, fields[0], z1, storey, seeded)
        if solids:
            cutters[0] = face_box(lo, hi, face, *fields[0], lo[2] - 0.1, z1, 0.1, -RELIEF, "cut")
    return boxes, solids, tuple(cutters)


def _old_house(lo: Vec3, hi: Vec3, face: str, span: tuple[float, float], most: float, storey: float,
               seeded: Streams) -> list[Solid]:
    """The outline, in the shade its shelter left, of the house that stood against this wall from the
    street to the first chimney breast at the most: its roof flat, or a gable, under the height `most`.
    None where there is no room for a house."""
    gable = seeded("old roof", face).chance(0.5)
    size = seeded("old house", face)
    eave, back = size.draw((0.25, 0.7)), size.draw((0.75, 1.0))
    u0, u1 = span[0], span[0] + min(back * (span[1] - span[0]), OLD_LENGTH[1])
    # its foot on this tier: over a base in another colour its trace is not a shade of the wall
    z0, least, most = lo[2], lo[2] + OLD_STOREYS[0] * storey, min(most - 0.05, OLD_STOREYS[1] * storey)
    if u1 - u0 < OLD_LENGTH[0] or most < least:
        return []
    z = least + (most - least) * eave
    rise = min(size.draw((0.3, 0.5)) * (u1 - u0) / 2, most - z)
    line = [(u0, z0), (u1, z0), (u1, z), *([((u0 + u1) / 2, z + rise)] if gable else []), (u0, z)]
    ring = [face_pt(lo, hi, face, u, h, -RELIEF - 0.01) for u, h in line]
    out = tuple(q - p for p, q in zip(ring[0], face_pt(lo, hi, face, *line[0], OLD_OUT - RELIEF)))
    return [Solid(extrude(ring, out, "old_wall"), "old_neighbour")]
