"""Head and tail lamps, fog lamps and side repeaters. Pure Python.

A lamp is a pocket cut in the body with its units standing in it. Glass is opaque here, so a
clear cover would hide what is behind it: each unit wears its own lens instead (a projector's
eye, a bulb's cap, a fluted or pillowed pane), just under the body's surface, and between the
units the housing shows, with a gap all round.
"""
from collections.abc import Sequence
from dataclasses import dataclass

from .laid import (Face, Outline, Point2, across, clip, cup, ellipse, inset, lens, pocket,
                   rounded, shifted, spread, tidy)
from .mesh import Mesh, MeshBuilder

DEPTH = 0.055           # of a head lamp's pocket, m
TAIL_DEPTH = 0.03
GAP = 0.004             # between a lamp's lens and the edge of its pocket, m
SINK = 0.003            # a lens lies this far under the body's surface, m

# corner polygons of the outline shapes, in a unit box, a outward and b up, and the radius
# of their corners as a share of the lower half size
SHAPES: dict[str, tuple[tuple[Point2, ...], float]] = {
    "rect": (((-1, -1), (1, -1), (1, 1), (-1, 1)), 0.35),
    "slim": (((-1, -0.8), (1, -1), (1, 1), (-1, 0.8)), 0.5),
    "swept": (((-1, -0.7), (0.6, -1), (1, -0.6), (1, 1), (-1, 0.3)), 0.45),   # taller outside
    "wing": (((-1, -1), (0.55, -0.85), (1, 0.45), (1, 1), (0.5, 0.95), (-1, 0.25)), 0.4),
    "drop": (((-1, -0.55), (-0.55, -1), (0.9, -1), (1, -0.8), (1, 0.75), (0.7, 1), (-0.3, 0.8),
              (-1, 0.05)), 0.6),
    "wedge": (((-1, -1), (1, -0.45), (1, 1), (-1, 0.85)), 0.35),      # a tail lamp rising outward
    "vertical": (((-1, -1), (1, -1), (1, 1), (-0.6, 1), (-1, 0.8)), 0.5),
}
SHAPE_OF = {"wrap": "wedge", "split": "rect", "bar": "rect"}


def outline(shape: str, hw: float, hh: float) -> Outline:
    """A lamp's convex outline about (0, 0)."""
    if shape in ("oval", "round"):
        return ellipse(hw, hh, 28)
    corners, share = SHAPES[SHAPE_OF.get(shape, shape)]
    return rounded([(a * hw, b * hh) for a, b in corners], share * min(hw, hh), step=0.035)


@dataclass(frozen=True)
class Lamp:
    """One lamp on the +X side (or across the car): its cutter, the meshes in it and the
    outline of its pocket on its face."""

    cutter: Mesh
    meshes: tuple[Mesh, ...]
    face: Face
    points: Outline

    def centre(self) -> tuple[float, float, float]:
        a0, a1, b0, b1 = spread(self.points)
        return self.face.at((a0 + a1) / 2, (b0 + b1) / 2)


# ---------- units ----------------------------------------------------------

def _front_of(face: Face, points: Outline, sink: float) -> float:
    """The depth at which a flat unit with this outline is under the body all over."""
    return max(face.depth(*p) for p in points[::2]) + sink


def _reflector(face: Face, points: Outline, back: float, eye: str) -> list[Mesh]:
    """A bright bowl standing in the housing. Its `eye` is a `bulb` behind a small cap or a
    `projector`, a dome in a ring."""
    front = _front_of(face, points, 0.006)
    deep = max(0.02, min(0.034, back - front - 0.004))
    a0, a1, b0, b1 = spread(points)
    r = 0.5 * min(a1 - a0, b1 - b0)
    c = ((a0 + a1) / 2, (b0 + b1) / 2)
    share = 0.62 if eye == "projector" else 0.3
    out = [cup(face, points, front, ((1.0, back - front), (1.0, 0.002), (0.97, 0.0), (0.92, 0.0),
                                     (0.86, 0.006), (0.7, 0.62 * deep), (0.4, deep)),
               ("trim", "chrome", "chrome", "chrome", "chrome", "chrome", "chrome"))]
    rim = shifted(ellipse(r * share, r * share, 20), *c)
    if eye == "projector":
        out.append(cup(face, rim, front, ((1.0, deep + 0.004), (1.0, 0.009), (0.93, 0.006),
                                          (0.86, 0.009), (0.8, 0.006), (0.6, 0.0015), (0.3, -0.001)),
                       ("chrome", "chrome", "chrome", "headlight", "headlight", "headlight",
                        "headlight")))
    else:
        out.append(cup(face, rim, front, ((0.8, deep + 0.004), (1.0, 0.016), (0.8, 0.01), (0.4, 0.007)),
                       ("chrome", "headlight", "headlight", "headlight")))
    return out


def _pane(face: Face, points: Outline, role: str, back: float, crown: float = 0.004) -> Mesh:
    """A lens that fills its outline: its side goes down into the housing, its front is a
    pillow a little proud of its own rim."""
    return lens(face, points, ((1.0, back), (1.0, SINK + crown), (0.94, SINK + 0.001),
                               (0.8, SINK), (0.4, SINK)), role)


def _flutes(face: Face, points: Outline, role: str, back: float, width: float) -> Mesh:
    """A pane of upright half-round ribs, an older lamp's moulded glass."""
    a0, a1, _, _ = spread(points)
    n = max(3, round((a1 - a0) / width))
    mb = MeshBuilder()
    columns = []
    for k in range(3 * n + 1):
        a = a0 + 0.002 + (a1 - a0 - 0.004) * k / (3 * n)
        b0, b1 = across(points, 0, a)
        sink = SINK + (0.008 if k % 3 == 0 else 0.0)
        ends = [face.at(a, b0, back), face.at(a, b0 + 1e-4, sink)]
        rows = [face.at(a, b0 + (b1 - b0) * t, sink) for t in (0.33, 0.67)]
        columns.append([mb.vert(p) for p in (*ends, *rows, face.at(a, b1 - 1e-4, sink),
                                             face.at(a, b1, back))])
    for one, two in zip(columns, columns[1:]):
        for k in range(len(one) - 1):
            mb.face(face._wind([one[k], two[k], two[k + 1], one[k + 1]]), role)
    for column, turn in ((columns[0], 1), (columns[-1], -1)):
        mb.face(face._wind([*column][::turn]), role)
    return mb.mesh()


# ---------- head lamps -----------------------------------------------------

UNITS = ("bowls", "projector", "quad", "fluted", "strip")


def _unit_row(points: Outline, a0: float, a1: float, count: int, square: bool, largest: float
              ) -> list[Outline]:
    """Outlines of up to `count` like units between a0 and a1, inside the lamp: each as big
    as the lamp allows, the first at its outer end, where most lamps are tallest."""
    out: list[Outline] = []
    reach = 0.95 if square else 0.7     # where along a unit the lamp must be tall enough
    for k in range(count):
        r = min(largest, 0.5 * (a1 - a0) / (count - k))
        while r > 0.014:
            a = a1 - r
            tops = [across(points, 0, a + d * r) for d in (-reach, 0.0, reach)]
            if None not in tops:
                b0, b1 = max(t[0] for t in tops), min(t[1] for t in tops)
                if b1 - b0 >= 2 * r + 0.004:
                    break
            r -= 0.002
        else:
            break
        shape = rounded([(-r, -r), (r, -r), (r, r), (-r, r)], 0.35 * r, step=0.05) if square \
            else ellipse(r, r, 28)
        out.append(shifted(shape, a, (b0 + b1) / 2))
        a1 = a - r - 0.006
    return out


def head_lamp(face: Face, points: Outline, units: str, housing: str) -> Lamp:
    """A head lamp of `units` in a `housing` of role trim (smoked) or chrome (bright)."""
    points = face.fit(points)
    cutter = pocket(face, points, DEPTH, "trim", housing)
    inner = inset(points, GAP)
    a0, a1, b0, b1 = spread(inner)
    width = a1 - a0
    meshes: list[Mesh] = []

    def back(cell: Sequence[Point2]) -> float:
        return max(face.depth(*p) for p in cell) + DEPTH + 0.004

    round_lamp = width < 1.3 * (b1 - b0)
    if round_lamp:                          # one bowl fills a round lamp
        meshes += _reflector(face, inner, back(inner), "projector" if units == "projector" else "bulb")
        return Lamp(cutter, tuple(meshes), face, points)
    # the turn signal takes the outer end, where the body curves away
    corner = a1 - (0.24 if units in ("bowls", "fluted") else 0.13) * width
    signal = tidy(inset(clip(inner, -1.0, 0.0, -corner), 0.002))
    main = clip(inner, 1.0, 0.0, corner)
    m0, m1, _, _ = spread(main)
    if units == "fluted":                   # a ribbed pane beside a bowl of its own
        bowl = _unit_row(main, m0, m1 - 0.004, 1, False, 0.3 * (m1 - m0))
        split = m1
        for cell in bowl:
            meshes += _reflector(face, cell, back(cell), "bulb")
            split = spread(cell)[0] - 0.004
        meshes.append(_flutes(face, inset(clip(main, 1.0, 0.0, split), 0.002), "headlight", DEPTH,
                              0.022))
    else:
        count, square, eye = {"bowls": (2, False, "bulb"), "projector": (2, False, "projector"),
                              "quad": (3, True, "bulb"), "strip": (2, True, "projector")}[units]
        room = main
        if units == "strip":                # a light guide along the lower edge
            guide = inset(clip(main, 0.0, 1.0, b0 + 0.26 * (b1 - b0)), 0.002)
            if len(guide) > 3 and spread(guide)[3] - spread(guide)[2] > 0.008:
                meshes.append(_pane(face, guide, "headlight", DEPTH, crown=0.002))
                room = clip(main, 0.0, -1.0, -(b0 + 0.28 * (b1 - b0)))
        for k, cell in enumerate(_unit_row(room, m0 + 0.006, m1 - 0.006, count, square, 0.09)):
            meshes += _reflector(face, cell, back(cell),
                                 "bulb" if units == "projector" and k else eye)
    if len(signal) > 3:
        meshes.append(_pane(face, signal, "indicator", DEPTH))
    return Lamp(cutter, tuple(meshes), face, points)


# ---------- tail lamps -----------------------------------------------------

CELLS = ("stacked", "columns", "rounds", "band")


def tail_lamp(face: Face, points: Outline, cells: str, seam: float | None = None) -> Lamp:
    """A tail lamp of panes: red, a clear one for reversing and an amber turn signal. `seam`
    is the a of the boot's shut line where the lamp crosses it: no pane spans it."""
    points = face.fit(points)
    cutter = pocket(face, points, TAIL_DEPTH, "trim", "trim")
    inner = inset(points, GAP)
    a0, a1, b0, b1 = spread(inner)
    wide, tall = a1 - a0, b1 - b0
    at = -1.0 if seam is None else (seam - a0) / wide
    meshes: list[Mesh] = []

    def cell(role: str, la: float, ha: float, lb: float, hb: float) -> None:
        """The part of the lamp between these shares of its width and height, as a pane. A side
        near the seam moves to it, so that no sliver is left between."""
        la, ha = (at if abs(at - share) < 0.13 else share for share in (la, ha))
        part = clip(clip(inner, 1, 0, a0 + ha * wide), -1, 0, -(a0 + la * wide))
        part = clip(clip(part, 0, 1, b0 + hb * tall), 0, -1, -(b0 + lb * tall))
        halves = [part]
        if seam is not None and part:
            halves = [clip(part, 1, 0, seam - 0.001), clip(part, -1, 0, -seam - 0.001)]
        for half in halves:
            half = inset(half, 0.0015) if len(half) > 2 else []
            if len(half) > 2 and min(spread(half)[1] - spread(half)[0],
                                     spread(half)[3] - spread(half)[2]) > 0.012:
                meshes.append(_pane(face, half, role, TAIL_DEPTH))

    if wide < 1.3 * tall and tall < 0.2:                    # a round lamp: a ring and its eye
        meshes.append(lens(face, inner, ((1.0, TAIL_DEPTH), (1.0, 0.006), (0.92, SINK), (0.66, SINK),
                                         (0.6, 0.014), (0.5, 0.016)), "taillight"))
        eye = shifted([(p * 0.5, q * 0.5) for p, q in
                       ellipse(wide / 2, tall / 2, 20)], (a0 + a1) / 2, (b0 + b1) / 2)
        meshes.append(lens(face, eye, ((1.0, TAIL_DEPTH), (1.0, 0.008), (0.8, 0.004), (0.4, SINK)),
                           "reverse" if cells == "columns" else "taillight"))
    elif tall > 1.3 * wide:                                 # upright: panes one over another
        if cells in ("stacked", "rounds"):
            cell("taillight", 0, 1, 0.5, 1)
            cell("indicator", 0, 1, 0.27, 0.5)
            cell("reverse", 0, 1, 0, 0.27)
        else:
            cell("indicator", 0, 1, 0.78, 1)
            cell("taillight", 0, 1, 0.24, 0.78)
            cell("reverse", 0, 1, 0, 0.24)
    elif cells == "plain":
        cell("taillight", 0, 1, 0, 1)
    elif cells == "stacked":
        cell("taillight", 0, 1, 0.42, 1)
        cell("reverse", 0, 0.42, 0, 0.42)
        cell("indicator", 0.42, 1, 0, 0.42)
    elif cells == "columns":
        cell("reverse", 0, 0.24, 0, 1)
        cell("taillight", 0.24, 0.7, 0, 1)
        cell("indicator", 0.7, 1, 0, 1)
    elif cells == "band":
        cell("taillight", 0, 1, 0.62, 1)
        cell("reverse", 0, 0.3, 0.3, 0.62)
        cell("indicator", 0.3, 1, 0.3, 0.62)
        cell("taillight", 0, 1, 0, 0.3)
    else:                                                   # round units in a dark housing
        edge = a0 + 0.8 * wide
        rows = _unit_row(clip(inner, 1, 0, edge), a0 + 0.006, edge, 2, False, 0.075)
        for k, unit in enumerate(rows):
            meshes.append(lens(face, unit, ((1.0, TAIL_DEPTH), (1.0, 0.007), (0.93, SINK),
                                            (0.68, SINK), (0.6, 0.012), (0.5, 0.013)), "taillight"))
            ca = 0.5 * (spread(unit)[0] + spread(unit)[1])
            cb = 0.5 * (spread(unit)[2] + spread(unit)[3])
            eye = [(ca + 0.5 * (a - ca), cb + 0.5 * (b - cb)) for a, b in unit]
            meshes.append(lens(face, eye, ((1.0, TAIL_DEPTH), (1.0, 0.007), (0.8, 0.004), (0.4, SINK)),
                               "reverse" if k else "taillight"))
        cell("indicator", 0.8, 1, 0, 1)
    return Lamp(cutter, tuple(meshes), face, points)


# ---------- small lamps ----------------------------------------------------

def fog_lamp(face: Face, points: Outline) -> Lamp:
    points = face.fit(points)
    cutter = pocket(face, points, 0.045, "trim", "trim")
    a0, a1, b0, b1 = spread(inset(points, 0.007))
    r = 0.5 * min(a1 - a0, b1 - b0)
    cell = shifted(ellipse(r, r, 24), (a0 + a1) / 2, (b0 + b1) / 2)
    back = max(face.depth(*p) for p in cell) + 0.05
    return Lamp(cutter, tuple(_reflector(face, cell, back, "projector")), face, points)


def repeater(face: Face, points: Outline) -> Mesh:
    """A side turn signal: a small amber lens standing on the wing."""
    return lens(face, points, ((1.0, 0.004), (1.0, -0.004), (0.85, -0.007), (0.4, -0.008)),
                "indicator")


def bounds_of(lamp: Lamp) -> tuple[float, float]:
    a0, a1, b0, b1 = spread(lamp.points)
    return a1 - a0, b1 - b0

