"""Head lamps, fog lamps and side repeaters. Pure Python.

A lamp is a pocket cut in the body with its units standing in it. Glass is opaque here, so a
clear cover would hide what is behind it: each unit wears its own lens instead (a projector's
eye, a bulb's cap, a fluted or pillowed pane), just under the body's surface, and between the
units the housing shows, with a gap all round.
"""
from dataclasses import dataclass

from core.mesh import Mesh, ellipse

from .laid import (Face, Made, Outline, Point2, Tilt, across, bead, clip, cup, hull, inset, lens, loose,
                   pocket, relief, rounded, shifted, spread)

DEPTH = 0.055           # of a head lamp's pocket, m
GAP = 0.004             # between a lamp's lens and the edge of its pocket, m

# corner polygons of the outline shapes, in a unit box, a outward and b up, and the radius
# of their corners as a share of the lower half size
SHAPES: dict[str, tuple[tuple[Point2, ...], float]] = {
    "rect": (((-1, -1), (1, -1), (1, 1), (-1, 1)), 0.35),
    "slim": (((-1, -0.8), (1, -1), (1, 1), (-1, 0.8)), 0.5),
    "swept": (((-1, -0.7), (0.6, -1), (1, -0.6), (1, 1), (-1, 0.3)), 0.45),   # taller outside
    "wing": (((-1, -1), (0.55, -0.85), (1, 0.45), (1, 1), (0.5, 0.95), (-1, 0.25)), 0.4),
    "tower": (((-1, -1), (0.8, -1), (1, -0.85), (1, 1), (-1, 1)), 0.3),
    "climb": (((-1, -1), (0.35, -1), (1, -0.1), (1, 1), (0.5, 1), (-1, 0.05)), 0.35),
    "drop": (((-1, -0.55), (-0.55, -1), (0.9, -1), (1, -0.8), (1, 0.75), (0.7, 1), (-0.3, 0.8),
              (-1, 0.05)), 0.6),
    # of tail lamps: rising outward, a blade up the corner, a block, an upright
    "wrap": (((-1, -1), (1, -0.45), (1, 1), (-1, 0.85)), 0.35),
    "fin": (((-1, -1), (0.75, -0.8), (1, -0.5), (1, 1), (0.25, 1), (-1, -0.1)), 0.4),
    "block": (((-1, -1), (1, -1), (1, 1), (-0.8, 1)), 0.25),
    "lobe": (((-1, -0.75), (0.5, -1), (1, -0.5), (1, 0.75), (0.5, 1), (-1, 0.7)), 0.8),
    "blade": (((-1, -0.1), (0.1, -1), (1, -0.75), (1, 1), (-1, 0.5)), 0.35),
    "vertical": (((-1, -1), (1, -1), (1, 1), (-0.6, 1), (-1, 0.8)), 0.5),
}


def outline(face: Face, shape: str, hw: float, hh: float) -> Outline:
    """A lamp's convex outline about (0, 0)."""
    if shape in ("oval", "round"):
        return ellipse(hw, hh, 28)
    corners, share = SHAPES[shape]
    return rounded([(a * hw, b * hh) for a, b in corners], share * min(hw, hh), step=0.035)


@dataclass(frozen=True)
class Shape:
    """An outline by its name and half sizes, about (a, b) of its face: as data, so that each
    level of detail draws its own."""

    name: str                   # one of SHAPES, oval or round
    hw: float
    hh: float
    a: float = 0.0
    b: float = 0.0
    beyond: tuple[float, float] | None = None   # (slope, least): kept where a >= slope * b + least

    def on(self, face: Face) -> Outline:
        points = outline(face, self.name, self.hw, self.hh)
        if self.beyond:
            points = clip(points, -1.0, self.beyond[0], -self.beyond[1])
        return shifted(points, self.a, self.b)

    def fitted(self, face: Face) -> Outline:
        """What it covers of the body: drawn in where the body turns away."""
        return hull(face.fit(self.on(face)))


# ---------- units ----------------------------------------------------------

EYE = 0.0009            # an eye keeps its dome at every level, which catches the light: no more than this is left out of it at level 1, m
BOWL_OFF = 0.35         # a bowl is all slopes: the share of the slack that it may stray
EYE_OFF = 0.1           # and at a coarser one than this / its own size


def _reflector(face: Face, points: Outline, deepest: float, eye: str) -> list[Mesh]:
    """A bright bowl standing in the housing. Its `eye` is a `bulb` behind a small cap or a
    `projector`, a dome in a ring. The pocket is `deepest`."""
    a0, a1, b0, b1 = spread(points)
    r = 0.5 * min(a1 - a0, b1 - b0)
    c = ((a0 + a1) / 2, (b0 + b1) / 2)
    face, full = (Tilt(on, *c, 0.8 * r) for on in (face, face.full))
    front, first = (max(on.depth(*p) for p in points[::2]) + 0.006 for on in (face, full))
    room = max(full.depth(*p) for p in points) + deepest + 0.004 - first
    deep = max(0.02, min(0.034, room - 0.012))
    share = 0.62 if eye == "projector" else 0.3 if r > 0.017 else 0.36     # a bulb to be seen
    out = [cup(face, points, front, ((1.0, room), (1.0, 0.002), (0.97, 0.0), (0.92, 0.0),
                                     (0.86, 0.006), (0.7, 0.62 * deep), (0.4, deep)),
               ("trim", "chrome", "chrome", "chrome", "chrome", "chrome", "chrome"), BOWL_OFF * face.detail.slack)]
    # fewer sides on a bulb a few millimetres wide
    rim = shifted(ellipse(r * share, r * share, 20 if r * share > 0.0085 else 10), *c)
    fine = max(EYE, min(EYE * loose(face.detail), EYE_OFF * r * share))
    if eye == "projector":
        out.append(cup(face, rim, front, ((1.0, deep + 0.004), (1.0, 0.009), (0.93, 0.006),
                                          (0.86, 0.009), (0.8, 0.006), (0.6, 0.0015), (0.3, -0.001)),
                       ("chrome", "chrome", "chrome", "headlight", "headlight", "headlight",
                        "headlight"), fine))
    else:
        out.append(cup(face, rim, front, ((0.8, deep + 0.004), (1.0, 0.016), (0.8, 0.01), (0.4, 0.007)),
                       ("chrome", "headlight", "headlight", "headlight"), fine))
    return out


# ---------- head lamps -----------------------------------------------------

UNITS = ("bowls", "projector", "quad", "fluted", "strip")


def unit_row(face: Face, points: Outline, a0: float, a1: float, count: int, square: bool,
             largest: float) -> list[Outline]:
    """Outlines of up to `count` like units between a0 and a1, inside the lamp: each as big
    as the lamp allows, the first at its outer end, where most lamps are tallest."""
    out: list[Outline] = []
    reach = 0.95 if square else 0.7     # where along a unit the lamp must be tall enough
    middle = sum(spread(points)[2:]) / 2
    levels = ((-reach, 0.95 if square else 0.72), (0.0, 1.0), (reach, 0.95 if square else 0.72))

    def sides(level: float, r: float) -> tuple[float, float]:
        """The least and the greatest a at which a unit is clear of slanted ends."""
        ends = [(across(points, 1, level + d * r), share) for d, share in levels]
        if any(at is None for at, _ in ends):
            return 1.0, -1.0
        return max(at[0] + r * w for at, w in ends), min(at[1] - r * w for at, w in ends)
    for k in range(count):
        r = min(largest, 0.5 * (a1 - a0) / (count - k))
        while r > 0.014:
            a = min(a1 - r, sides(middle, r)[1])
            tops = [across(points, 0, a + d * r) for d in (-reach, 0.0, reach)]
            if None not in tops:
                b0, b1 = max(t[0] for t in tops), min(t[1] for t in tops)
                least, most = sides((b0 + b1) / 2, r)
                if b1 - b0 >= 2 * r + 0.004 and least - 1e-6 <= a <= most + 0.002:
                    break
            r -= 0.002
        else:
            break
        shape = rounded([(-r, -r), (r, -r), (r, r), (-r, r)], 0.35 * r, step=0.05) if square \
            else ellipse(r, r, 28)
        out.append(shifted(shape, a, (b0 + b1) / 2))
        a1 = a - r - 0.006
    return out


CORNERS = ("clear", "amber", "stripe")
FLAT = 0.025            # units stand where the body curves away less than this, m
LIP = ((-0.003, 0.012), (-0.003, 0.001), (-0.001, -0.001), (0.001, -0.001), (0.003, 0.001),
       (0.003, 0.012))  # the edge of the glass: (out, sink)
LIP_WIDE = 0.006


def head_lamp(face: Face, shape: Shape, units: str, housing: str, corner: str) -> Made:
    """A head lamp of `units` in a `housing` of role trim (smoked) or chrome (bright). Where
    the body curves away to the side its outer end is a ribbed pane: `clear`, with an `amber`
    foot, or parted from the units by an amber `stripe`."""
    points, full = shape.fitted(face.full), face.full
    cutter = pocket(face, points, DEPTH, "trim", housing)
    inner = inset(points, GAP + 0.0015)
    meshes: list[Mesh] = [bead(face, inner, LIP, "chrome")] if face.detail.slack < LIP_WIDE / 2 else []
    inner = inset(inner, 0.0055)
    a0, a1, b0, b1 = spread(inner)

    if b1 - b0 > 1.3 * (a1 - a0):           # two units over an amber foot
        foot, middle = b0 + 0.2 * (b1 - b0), b0 + 0.6 * (b1 - b0)
        meshes += _cell(face, inset(clip(inner, 0.0, 1.0, foot), 0.001), "indicator", 0)
        for low, high in ((foot, middle), (middle, b1)):
            cell = inset(clip(clip(inner, 0.0, -1.0, -low), 0.0, 1.0, high), 0.003)
            meshes += _reflector(face, cell, DEPTH, "projector" if units == "projector" else "bulb")
        return cutter, meshes
    if a1 - a0 < 1.3 * (b1 - b0):           # one bowl fills a round or a square lamp
        meshes += _reflector(face, inner, DEPTH, "projector" if units == "projector" else "bulb")
        return cutter, meshes

    end = a1 - 0.13 * (a1 - a0)
    p, q = (a0 + t * (a1 - a0) for t in (0.1, 0.45))
    level = (b0 + b1) / 2
    slope = (full.depth(q, level) - full.depth(p, level)) / (q - p)
    while end > q and full.depth(end, level) > full.depth(q, level) + slope * (end - q) + FLAT:
        end -= 0.005
    main = clip(inner, 1.0, 0.0, end)
    wing = inset(clip(inner, -1.0, 0.0, -end), 0.0015)
    if corner == "amber":
        low, high = spread(wing)[2:]
        cut = low + max(0.026, 0.42 * (high - low))
        meshes += _cell(face, inset(clip(wing, 0.0, 1.0, cut), 0.001), "indicator", None)
        wing = inset(clip(wing, 0.0, -1.0, -cut), 0.001)
    elif corner == "stripe":
        low, high = spread(wing)[:2]
        cut = low + max(0.018, min(0.03, 0.35 * (high - low)))
        meshes += _cell(face, inset(clip(wing, 1.0, 0.0, cut), 0.001), "indicator", None)
        wing = clip(wing, -1.0, 0.0, -cut)
        wing = inset(wing, 0.001) if len(wing) > 2 else []      # a short one is all stripe
    meshes += _cell(face, wing, "chrome", 0)

    m0, m1, _, _ = spread(main)
    if units == "fluted":                   # flutes on both sides of one big bowl
        m0, m1 = m0 + 0.18 * (m1 - m0), m1 - 0.08 * (m1 - m0)
    if units == "strip":                    # a light guide along the lower edge
        cut = b0 + 0.24 * (b1 - b0)
        meshes += _cell(face, inset(clip(main, 0.0, 1.0, cut), 0.002), "headlight", None)
        main = clip(main, 0.0, -1.0, -cut - 0.002)
    count, square, eye = {"bowls": (3, False, "bulb"), "projector": (2, False, "projector"),
                          "quad": (4, True, "bulb"), "strip": (4, True, "projector"),
                          "fluted": (1, False, "bulb")}[units]
    tall = max(t - b for a in (m0 + 0.75 * (m1 - m0),) for b, t in (across(main, 0, a),))
    count = max(1 if units == "fluted" else 2, min(count, round((m1 - m0) / tall)))
    largest = 0.11
    while len(row := unit_row(face, main, m0 + 0.002, m1 - 0.002, count, square, largest)) < min(count, 2) \
            and largest > 0.016:
        largest *= 0.85         # one large unit left a narrow lamp no room for its second
    for k, cell in enumerate(row):
        meshes += _reflector(face, cell, DEPTH,
                             "bulb" if units == "projector" and k else eye)
    # what the units leave of the housing is stepped, or fluted
    left, right = spread(row[-1])[0] - 0.004, spread(row[0])[1] + 0.004
    glass = units == "fluted"
    for part in (clip(main, 1.0, 0.0, left), clip(main, -1.0, 0.0, -right)):
        part = inset(part, 0.001) if len(part) > 2 else []
        meshes += _cell(face, part, "chrome", 0 if glass else 1, 0.004 if glass else 0.012,
                        (0.021, 0.008) if glass else (0.015, 0.0034))
    return cutter, meshes


def _cell(face: Face, points: Outline, role: str, ribs: int | None, sink: float = 0.002,
          ribbing: tuple[float, float] = (0.015, 0.0034)) -> list[Mesh]:
    """A moulded pane, where there is room for one; `ribbing` is its ribs' (pitch, press)."""
    if len(points) < 3:
        return []
    a0, a1, b0, b1 = spread(points)
    if min(a1 - a0, b1 - b0) < 0.012:
        return []
    pane = relief(face, points, role, DEPTH, 0.004, ribs, edge=0.01, pitch=ribbing[0], sink=sink,
                  press=ribbing[1])
    return [pane] if pane else []


# ---------- small lamps ----------------------------------------------------

def fog_points(face: Face, shape: Shape | Outline) -> Outline:
    """What a fog lamp covers of the body; an outline without a round in it is given as it is."""
    return face.full.fit(shape.on(face) if isinstance(shape, Shape) else shape)


def fog_lamp(face: Face, shape: Shape | Outline) -> Made:
    points = fog_points(face, shape)
    cutter = pocket(face, points, 0.045, "trim", "trim")
    a0, a1, b0, b1 = spread(inset(points, 0.007))
    r = 0.5 * min(a1 - a0, b1 - b0)
    cell = shifted(ellipse(r, r, 24), (a0 + a1) / 2, (b0 + b1) / 2)
    return cutter, _reflector(face, cell, 0.045, "projector")


def reflector(face: Face, shape: Shape) -> Made:
    """A red reflector standing on the bumper."""
    return None, [lens(face, shape.on(face), ((1.0, 0.004), (1.0, -0.003), (0.9, -0.005), (0.4, -0.006)),
                       "taillight")]


def repeater(face: Face, shape: Shape) -> Made:
    """A side turn signal: a small amber lens standing on the wing."""
    return None, [lens(face, shape.on(face), ((1.0, 0.004), (1.0, -0.004), (0.85, -0.007), (0.4, -0.008)),
                       "indicator")]
