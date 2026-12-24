"""Tail lamps. Pure Python.

A tail lamp is a pocket round the car's rear corner, its floor and walls the surround, dark or
bright. In it stand cells, each moulded on its own: a big red one that bulges out of the
body, a ribbed clear one for reversing, a small amber one at the outer end, round units in
their rings. The glass is opaque, so what shines through a real lens is relief here.
"""
import math
from collections.abc import Sequence

from core.mesh import Mesh, ellipse

from .laid import (Face, Made, Outline, across, bead, clip, inset, lens, pocket, relief, rounded,
                   shifted, spread, tidy)
from .lamps import Shape, unit_row

DEPTH = 0.032           # of the pocket, m
GAP = 0.007             # of surround seen between the lens and the pocket's edge, m
BETWEEN = 0.0018        # each cell stands back this far from the line it shares, m
LEAST = 0.014           # a cell narrower than this is left out, m
CROWN = {"taillight": 0.011, "reverse": 0.004, "indicator": 0.007}      # how far each bulges

CELLS = ("stacked", "columns", "band", "rounds", "hoop")

# (role, from, to across the lamp from its inner end, from, to up it, relief)
Cell = tuple[str, float, float, float, float, str]
WIDE: dict[str, tuple[Cell, ...]] = {
    "stacked": (("taillight", 0, 1, 0.42, 1, "ribs"), ("reverse", 0, 0.46, 0, 0.42, "flutes"),
                ("taillight", 0.46, 0.8, 0, 0.42, "smooth"),
                ("indicator", 0.8, 1, 0, 0.42, "flutes")),
    "columns": (("taillight", 0, 0.24, 0.46, 1, "ribs"), ("reverse", 0, 0.24, 0, 0.46, "flutes"),
                ("taillight", 0.24, 0.84, 0, 1, "ribs"),
                ("indicator", 0.84, 1, 0, 1, "smooth")),
    "band": (("taillight", 0, 1, 0.64, 1, "smooth"), ("reverse", 0, 0.5, 0.36, 0.64, "flutes"),
             ("taillight", 0.5, 0.8, 0.36, 0.64, "smooth"),
             ("indicator", 0.8, 1, 0.36, 0.64, "smooth"), ("taillight", 0, 1, 0, 0.36, "ribs")),
    "plain": (("taillight", 0, 1, 0, 1, "ribs"),),
}
TALL: dict[str, tuple[Cell, ...]] = {
    "stacked": (("taillight", 0, 1, 0.5, 1, "ribs"), ("indicator", 0, 1, 0.38, 0.5, "smooth"),
                ("reverse", 0, 1, 0.17, 0.38, "flutes"), ("taillight", 0, 1, 0, 0.17, "smooth")),
    "columns": (("indicator", 0, 1, 0.88, 1, "smooth"), ("taillight", 0, 1, 0.2, 0.88, "flutes"),
                ("reverse", 0, 1, 0, 0.2, "ribs")),
    "band": (("taillight", 0, 1, 0.6, 1, "smooth"), ("reverse", 0, 0.62, 0.38, 0.6, "flutes"),
             ("indicator", 0.62, 1, 0.38, 0.6, "smooth"), ("taillight", 0, 1, 0, 0.38, "ribs")),
}

# the boot's line on a face runs between a = slope * b + near and slope * b + far
Seam = tuple[float, float, float]


def tail_lamp(face: Face, shape: Shape, cells: str, surround: str, seam: Seam | None = None,
              share: tuple[float, float] = (0.0, 1.0)) -> Made:
    """A lamp of `cells` in a `surround` of role trim or chrome. No cell spans the `seam`.
    `share` is the part of the whole lamp this one is, where a lamp is split in two."""
    points = shape.fitted(face)
    cutter = pocket(face, points, DEPTH, "trim", surround)
    inner = inset(points, GAP)
    rooms = [inner] if seam is None else [
        inset(clip(inner, 1.0, -seam[0], seam[1]), 0.0015),
        inset(clip(inner, -1.0, seam[0], -seam[2]), 0.0015)]
    a0, a1, b0, b1 = spread(inner)
    tall = b1 - b0 > 1.15 * (a1 - a0)
    if cells in ("rounds", "hoop"):
        meshes = _units(face, rooms, tall, cells == "hoop", share)
    else:
        meshes = _panes(face, rooms, (TALL if tall and share == (0.0, 1.0) else WIDE)[cells],
                        (a0, a1, b0, b1), share, seam)
    return cutter, meshes


def _panes(face: Face, rooms: Sequence[Outline], cells: Sequence[Cell],
           box: tuple[float, float, float, float], share: tuple[float, float],
           seam: Seam | None) -> list[Mesh]:
    a0, a1, b0, b1 = box
    joint = None
    if seam is not None:
        joint = (seam[1] + seam[2]) / 2 + seam[0] * (b0 + b1) / 2

    def at(u: float) -> float:
        """The a of a share of the whole lamp; one near the seam moves to it."""
        a = a0 + (u - share[0]) / (share[1] - share[0]) * (a1 - a0)
        return joint if joint is not None and abs(a - joint) < 0.13 * (a1 - a0) else a
    out = []
    for role, u0, u1, v0, v1, kind in cells:
        for room in rooms:
            part = room
            for na, nb, limit in ((1, 0, at(u1) if u1 < share[1] else a1 + 1),
                                  (-1, 0, -at(u0) if u0 > share[0] else 1 - a0),
                                  (0, 1, b0 + v1 * (b1 - b0)), (0, -1, -(b0 + v0 * (b1 - b0)))):
                part = clip(part, na, nb, limit) if len(part) > 2 else []
            part = inset(part, BETWEEN) if len(part) > 2 else []
            if len(part) < 3:
                continue
            p0, p1, q0, q1 = spread(part)
            if min(p1 - p0, q1 - q0) > LEAST:
                out.append(relief(face, part, role, DEPTH, CROWN[role],
                                  {"smooth": None, "flutes": 0, "ribs": 1}[kind]))
    return [pane for pane in out if pane]


def _units(face: Face, rooms: Sequence[Outline], tall: bool, hoop: bool,
           share: tuple[float, float]) -> list[Mesh]:
    """Round units in the surround, in a red light guide round them where `hoop`: four in a lamp about as
    wide as it is tall. The one nearest the middle of the car (the lowest of a tall lamp), or the next where
    that is much smaller, is for reversing, the outer end (or the smallest unit) the turn signal."""
    meshes: list[Mesh] = []
    squeeze = abs(face.d[1])        # a circle on the tail is this narrow, seen from the corner
    ends = share[0] == 0.0, share[1] == 1.0         # which ends of the whole lamp are here
    rooms = sorted((inset(r, 0.002) for r in rooms if len(r) > 2), key=lambda r: spread(r)[0])
    if hoop:
        for room in rooms:
            path = rounded(tidy(inset(room, 0.0125), 0.012), 0.022, step=0.05)
            meshes.append(bead(face, tidy(path, 0.006), HOOP, "taillight"))
        rooms = [inset(room, 0.0265) for room in rooms]
    if len(rooms) == 1 and all(ends) and (four := _four(face, rooms[0], squeeze)):
        return meshes + four
    if tall and len(rooms) == 1:
        flat = [(a / squeeze, b) for a, b in rooms[-1]]
        a0, a1, b0, b1 = spread(flat)
        eyes = ("reverse", "indicator", "taillight") if b1 - b0 > 2 * (a1 - a0) else (
            "reverse", "indicator")
        slot = (b1 - b0) / len(eyes)
        for k, eye in enumerate(eyes):
            b = b0 + (k + 0.5) * slot
            r = min(0.09, slot / 2 - 0.003)
            while (sides := [across(flat, 1, b + d * r) for d in (-0.7, 0.0, 0.7)]) and (
                    None in sides or min(q for _, q in sides) - max(p for p, _ in sides)
                    < 1.9 * r):
                r -= 0.002
            a = (max(p for p, _ in sides) + min(q for _, q in sides)) / 2
            r *= 0.75 if eye == "indicator" else 1.0
            unit = shifted(ellipse(r, r, 28, face.detail), a, b)
            meshes += _unit(face, [(p * squeeze, q) for p, q in unit], eye)
        return meshes
    if ends[1]:         # the turn signal closes the outer end, where the body curves away
        a0, a1, _, _ = spread(rooms[-1])
        whole = a1 - spread(rooms[0])[0]
        cut = a1 - min(0.15 * whole / (share[1] - share[0]), 0.4 * (a1 - a0))
        signal = inset(clip(rooms[-1], -1, 0, -cut), BETWEEN)
        meshes += [m for m in (relief(face, signal, "indicator", DEPTH, CROWN["indicator"], None),)
                   if m]
        rooms[-1] = clip(rooms[-1], 1, 0, cut - 0.002)
    placed: list[Outline] = []
    for room in rooms:
        a0, a1, b0, b1 = spread(room)
        flat = [(a / squeeze, b) for a, b in room]
        fits = (a1 - a0) / squeeze / (b1 - b0)
        least = 2 if len(rooms) == 1 and ends[0] else 1
        row = unit_row(face, flat, a0 / squeeze + 0.002, a1 / squeeze - 0.002,
                       max(least, min(3, round(fits))), False, 0.1)
        # what is left of the room goes evenly between them
        spare = 0.0
        if row:
            c, r = _middle(row[-1]), spread(row[-1])[1] - _middle(row[-1])[0]
            free = min(c[0] - r * share - across(flat, 1, c[1] + d * r)[0]
                       for d, share in ((-0.7, 0.72), (0.0, 1.0), (0.7, 0.72)))
            spare = max(0.0, free - 0.002) / (len(row) + 1)
        placed += [[((a - spare * (k + 1)) * squeeze, b) for a, b in unit]
                   for k, unit in enumerate(row)]
    placed.sort(key=lambda unit: spread(unit)[0])
    size = [spread(unit)[3] - spread(unit)[2] for unit in placed]
    clear = 0
    if len(placed) > 1 and ends[0]:         # the unit for reversing is no larger than the red one beside it
        if size[1] < 0.75 * size[0]:        # which has little room beside the seam: they change places
            clear = 1
        elif size[0] > size[1]:
            (a, b), k = _middle(placed[0]), size[1] / size[0]
            placed[0] = [(a + (p - a) * k, b + (q - b) * k) for p, q in placed[0]]
    for k, unit in enumerate(placed):
        meshes += _unit(face, unit, "reverse" if k == clear and ends[0] else "taillight")
    return meshes


def _four(face: Face, room: Outline, squeeze: float) -> list[Mesh]:
    """Two red units over the turn signal and the reversing light, which fill a squarish lamp where one row of
    units leaves half of it empty; none in a lamp of another shape or too small for them."""
    flat = [(a / squeeze, b) for a, b in room]
    a0, a1, b0, b1 = spread(flat)
    wide, high = a1 - a0, b1 - b0
    if not 0.7 < wide / high < 1.4:
        return []
    places = []
    for b, eyes in ((b0 + 0.75 * high, ("taillight", "taillight")), (b0 + 0.25 * high, ("reverse", "indicator"))):
        p, q = across(flat, 1, b)
        places += [(p + t * (q - p), b, eye) for t, eye in zip((0.25, 0.75), eyes)]

    def fits(r: float) -> bool:
        levels = [(across(flat, 1, b + d * r), a, w * r) for a, b, _ in places
                  for d, w in ((-0.7, 0.74), (0.0, 1.0), (0.7, 0.74))]
        return all(at and at[0] <= a - w and a + w <= at[1] for at, a, w in levels)
    r = min(wide, high) / 4 - 0.003
    while r > FOUR_LEAST and not fits(r):
        r -= 0.002
    if r <= FOUR_LEAST:
        return []
    return [m for a, b, eye in places
            for m in _unit(face, [(p * squeeze, q) for p, q in shifted(ellipse(r, r, 28, face.detail), a, b)], eye)]


FOUR_LEAST = 0.03       # smallest radius of the units of `_four`, m
HOOP = ((-0.0115, DEPTH), (-0.0115, -0.001), (-0.008, -0.007), (0.0, -0.01), (0.008, -0.007),
        (0.0115, -0.001), (0.0115, DEPTH))


def _middle(points: Outline) -> tuple[float, float]:
    a0, a1, b0, b1 = spread(points)
    return (a0 + a1) / 2, (b0 + b1) / 2


def _unit(face: Face, points: Outline, eye: str) -> list[Mesh]:
    """A round unit: a bright bezel, a red ring that slopes in, and a domed eye."""
    c = _middle(points)
    core = [(c[0] + 0.5 * (a - c[0]), c[1] + 0.5 * (b - c[1])) for a, b in points]
    if spread(core)[3] - c[1] < 0.028:      # fewer sides on a small one
        core = core[::2]
    return [lens(face, points, ((1.0, DEPTH), (1.0, -0.004), (0.95, -0.008), (0.89, -0.004),
                                (0.86, -0.006), (0.72, -0.004), (0.55, 0.004), (0.45, 0.006)),
                 ("chrome", "chrome", "chrome", *("taillight",) * 5)),
            lens(face, core, ((1.0, DEPTH), (1.0, 0.0), (0.86, -0.006), (0.55, -0.01),
                              (0.35, -0.0115)), eye)]


def _circle(face: Face, radius: float) -> Outline:
    """A circle on the tail as the face sees it, from the corner."""
    return [(a * abs(face.d[1]), b) for a, b in ellipse(radius, radius, 32, face.detail)]


def round_points(face: Face, radius: float) -> Outline:
    """What a `round_lamp` covers of the body."""
    return face.fit(_circle(face, radius))


def round_lamp(face: Face, radius: float, eye: str, surround: str) -> Made:
    """A lamp of one round unit in a pocket of its own."""
    return (pocket(face, round_points(face, radius), DEPTH, "trim", surround),
            _unit(face, _circle(face, radius - GAP), eye))


def turned(angle: float) -> tuple[float, float, float]:
    """The direction in which the tail is seen from `angle` degrees round its +X corner."""
    t = math.radians(angle)
    return -math.sin(t), -math.cos(t), 0.0
