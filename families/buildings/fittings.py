"""What stands out of the walls of a row building, for whoever puts something on them. No bpy.

`fittings` reads it off the plan's own parts, so a part that is moved, resized or new is in the sidecar as it is built. A piece
(the stone of a door, a stoop, a fire escape, a string course) is given as one box, or as a few on top of each other where one
round them all would take much more room than it does.
"""
from collections.abc import Iterable
from dataclasses import dataclass
from itertools import pairwise

from core.mesh import bounds

from .face import FACES, NORMAL_AXIS, U_AXIS

EPS: float = 1e-6
SPARE: float = 1.15             # one box is given for two that it is at most this many times the size of


@dataclass(frozen=True)
class Fitting:
    """One box on a wall: its extent along the face and up it, as an opening's, and how far it stands out. `kind` is the tag of
    the parts in it, or their role where they have none."""
    face: str
    kind: str
    u0: float
    u1: float
    z0: float
    z1: float
    out: float


Part = tuple[float, float, float, float, float]        # u0, u1, z0, z1, out


def fittings(plan) -> tuple[Fitting, ...]:
    """Every one on the four faces of a row building, from the pavement to the roof, where the cornice begins."""
    half, roof = (plan.spec.width / 2, plan.spec.depth / 2), plan.tiers[-1].hi[2]
    parts = [(b.tag or b.role, b.lo, b.hi) for b in plan.parts]
    parts += [(q.tag or q.role, tuple(map(min, *q.pts)), tuple(map(max, *q.pts))) for q in plan.quads]
    parts += [(s.tag, *bounds([s.mesh])) for s in plan.solids]
    found: dict[tuple[str, str], list[Part]] = {}
    for kind, lo, hi in parts:
        if lo[2] > roof - EPS:
            continue
        for face in FACES:
            across, along = NORMAL_AXIS[face], U_AXIS[face]
            out = (-lo[across] if face in ("front", "left") else hi[across]) - half[across]
            u0, u1 = max(lo[along], -half[along]), min(hi[along], half[along])      # past the corner it is another face's
            if out > EPS and u1 - u0 > (EPS if hi[along] - lo[along] > EPS else -EPS):
                found.setdefault((face, kind), []).append((u0, u1, lo[2], min(hi[2], roof), out))
    return tuple(Fitting(face, kind, *(round(x, 4) for x in box))
                 for (face, kind), own in found.items() for piece in _pieces(own) for box in _boxes(piece))


def _pieces(parts: list[Part]) -> list[list[Part]]:
    """The parts by the piece they make: apart along the wall or up it, with nothing between."""
    for axis in (0, 2):
        runs, reach = [], float("-inf")
        for part in sorted(parts, key=lambda p: p[axis]):
            if part[axis] > reach + EPS:
                runs.append([])
            runs[-1].append(part)
            reach = max(reach, part[axis + 1])
        if len(runs) > 1:
            return [piece for run in runs for piece in _pieces(run)]
    return [parts]


def _boxes(piece: Iterable[Part]) -> list[Part]:
    """The boxes a piece is given as, from its foot up."""
    levels = sorted({z for part in piece for z in part[2:4]})
    levels = [z for z, above in pairwise((*levels, float("inf"))) if above - z > EPS]
    place = {z: k for k, z in enumerate(levels)}

    def level(z: float) -> int:
        return place[z] if z in place else min(place.values(), key=lambda k: abs(levels[k] - z))
    rows: list[list[float] | None] = [None] * (len(levels) - 1)
    for u0, u1, z0, z1, out in piece:
        for k in range(level(z0), level(z1)):
            row = rows[k]
            rows[k] = [min(row[0], u0), max(row[1], u1), max(row[2], out)] if row else [u0, u1, out]
    boxes: list[Part] = []
    room = 0.0          # what the rows in the last box take
    for (z0, z1), row in zip(pairwise(levels), rows):
        if row is None:
            continue
        one, own = (row[0], row[1], z0, z1, row[2]), (row[1] - row[0]) * (z1 - z0) * row[2]
        if boxes:
            a = boxes[-1]
            both = (min(a[0], one[0]), max(a[1], one[1]), a[2], z1, max(a[4], one[4]))
            if (both[1] - both[0]) * (both[3] - both[2]) * both[4] <= SPARE * (room + own):
                boxes[-1], room = both, room + own
                continue
        boxes.append(one)
        room = own
    return boxes
