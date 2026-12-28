"""What sits on the shell besides its lamps: grille and intakes, number plates, door handles,
mouldings, mirrors, wipers and the exhaust. Pure Python, +X side where a part has two."""
import math
from collections.abc import Sequence
from dataclasses import replace

from core.mesh import Mesh, MeshBuilder, Vec3, add, ellipse, extrude, loft, moved, revolve, scale, turned

from .body import Surface
from .laid import (Bridge, Face, Made, Outline, Path, across, around, bar, bead, groove, lens, pocket, ribbon, rounded,
                   shifted, sides, slab, spread, thinned_path)
from .parts import DOWN

PLATE = (0.1525, 0.076)         # half a North American plate, 12 x 6 inches, m
GRILLE_DEPTH = 0.05
DARK_DEPTH = 0.012              # of an opening at a coarser level that has lost its bars: a dark face, no hole, m
THIN_BAR = 1.2                  # a bar narrower than this many times the slack is too thin to be seen
INTAKE_DEPTH = 0.06
SILL = (0.05, 0.014)             # the same of a sill
STRIP = (0.04, 0.009)           # a rub strip's height and how far it stands out, m


# ---------- grille and intakes ---------------------------------------------

FRAMES: dict[str, tuple[float, str]] = {        # width of the rim round the grille and its role
    "chrome": (0.017, "chrome"), "slim": (0.008, "chrome"), "black": (0.01, "trim"),
    "body": (0.02, "body")}
FILLS = ("slats", "blades", "bars", "mesh")


def grille_outline(face: Face, shape: str, hw: float, b0: float, b1: float) -> Outline:
    """A grille's outline between heights b0 and b1, half as wide as hw at its widest."""
    if shape == "oval":
        return shifted(ellipse(hw, (b1 - b0) / 2, 36), 0.0, (b0 + b1) / 2)
    lower, upper = {"arch": (0.8, 1.0), "tall": (0.82, 1.0), "wide": (1.0, 0.92)}.get(shape, (1, 1))
    corners = [(-hw * lower, b0), (hw * lower, b0), (hw * upper, b1), (-hw * upper, b1)]
    r = min(0.4 * (b1 - b0), {"arch": 0.05, "tall": 0.06}.get(shape, 0.02))
    return rounded(corners, (r, r, 0.5 * r, 0.5 * r), step=0.06)


def fill(face: Face, points: Outline, style: str, role: str, depth: float) -> list[Mesh]:
    """What closes a pocket short of its floor: level `slats` or a few thick `blades`,
    upright `bars`, or a `mesh` of both. Every bar ends in the pocket's walls. At a coarser level bars too thin
    to be seen go, and the opening is a dark face; bright ones are drawn as fewer that cover as much."""
    a0, a1, b0, b1 = spread(points)
    out: list[Mesh] = []

    def lay(axis: int, count: int, half: float, sinks: tuple[float, float]) -> None:
        merged = max(1, math.ceil(THIN_BAR * face.detail.slack / (2 * half)))
        if merged > 1 and role != "chrome":
            return
        fewer = max(1, round(count / merged))
        count, half = fewer, half * count / fewer       # which cover as much
        lo, hi = (b0, b1) if axis == 1 else (a0, a1)
        front, back = sinks
        section = ((-half, back), (half, back), (half, front + 0.4 * half), (0.5 * half, front),
                   (-0.5 * half, front), (-half, front + 0.4 * half))
        for k in range(count):
            at = lo + (hi - lo) * (k + 0.5) / count
            ends = across(points, axis, at)
            if ends is None or ends[1] - ends[0] < 0.03:
                continue
            p, q = ((e, at) if axis == 1 else (at, e) for e in (ends[0] - 0.003, ends[1] + 0.003))
            out.append(bar(face, p, q, section, role, box=role != "chrome"))      # the edges of a bright one catch the sky
    tall, wide = b1 - b0, a1 - a0
    if style == "slats":
        lay(1, max(2, round(tall / 0.026)), 0.0055, (0.008, 0.03))
    elif style == "blades":
        lay(1, max(1, round(tall / 0.055)), 0.011, (0.004, 0.03))
    elif style == "bars":
        lay(0, max(5, round(wide / 0.032)), 0.006, (0.007, 0.03))
    else:
        lay(1, max(2, round(tall / 0.024)), 0.003, (0.014, 0.03))
        lay(0, max(4, round(wide / 0.03)), 0.003, (0.0155, 0.03))
    return out


FRAME_OFF = 0.25        # of a frame's width, what it may stray at a coarser level: it is what marks the front of a dark car


UNDER_FRAME = 0.0015    # the edge of a coarser opening is this near to its own, m: its frame laps over it by 4 mm, and may stray too


def grille(face: Face, shape: str, hw: float, b0: float, b1: float, style: str, bar_role: str,
           frame: str) -> Made:
    """The grille's pocket, what fills it and its frame. A `split` one has a body-coloured bar
    across its middle, and a `tall` one bridges the bumper's edge."""
    points, seen = grille_outline(face, shape, hw, b0, b1), face
    over = 0.01
    if shape == "tall":     # it hangs over the bumper's edge, straight
        _, _, b0, b1 = spread(points)
        face, over = Bridge(face, b0 - 0.004, b1 + 0.004), 0.05
    meshes = fill(face, points, style, bar_role, GRILLE_DEPTH)
    cutter = _opening(seen, points, meshes, GRILLE_DEPTH, GRILLE_DEPTH if shape == "tall" else DARK_DEPTH, UNDER_FRAME)      # past the bumper's edge
    width, role = FRAMES[frame]
    section = frame_section(width, over)
    if seen.detail.slack:       # both its sides go as deep, so that what joins them is its back, which goes
        deep = max(sink for _, sink in section)
        section = ((section[0][0], deep), *section[1:-1], (section[-1][0], deep))
    meshes.append(bead(face, points, section, role, box=False, slack=FRAME_OFF * width))
    if shape == "split":
        a0, a1, b0, b1 = spread(points)
        ends = across(points, 1, (b0 + b1) / 2)
        half = min(0.022, 0.2 * (b1 - b0))
        meshes.append(bar(face, (ends[0] - 0.002, (b0 + b1) / 2), (ends[1] + 0.002, (b0 + b1) / 2),
                          ((-half, 0.03), (half, 0.03), (half, 0.003), (0.6 * half, -0.004),
                           (-0.6 * half, -0.004), (-half, 0.003)), "body"))
    return cutter, meshes


def _opening(face: Face, points: Outline, bars: Sequence[Mesh], depth: float, bare: float = DARK_DEPTH, slack: float = math.inf) -> Mesh:
    """The pocket that `bars` stand in, or one that has lost them, only `bare` deep: its floor is as dark as they were with what is
    behind them, darker than one of their own plastic in the light."""
    return pocket(face, points, depth, "trim", "trim", slack) if bars else pocket(face, points, bare, "trim", "opening", slack)


def frame_section(width: float, over: float = 0.01) -> tuple[tuple[float, float], ...]:
    """The section of a rim that turns into a pocket and laps over the body round it, its outer
    side `over` deep."""
    return ((-0.004, 0.03), (-0.004, -0.003), (0.15 * width, -0.0065), (0.7 * width, -0.0055),
            (width, 0.001), (width, over))


def intake(face: Face, points: Outline, style: str) -> Made:
    points = face.fit(points)
    bars = fill(face, points, style, "trim", INTAKE_DEPTH)
    return _opening(face, points, bars, INTAKE_DEPTH), bars


# ---------- number plates --------------------------------------------------

def plate_outline(b: float, margin: float = 0.0) -> Outline:
    hw, hh = PLATE[0] + margin, PLATE[1] + margin
    return shifted(rounded([(-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh)], 0.012, step=0.08), 0.0, b)


PLATE_RIM = 0.008               # what its holder shows round a plate, m
PLATE_OUT = 0.0025              # a plate's face stands this far out of its holder's, m


PLATE_CLEAR = 0.0045            # and at a coarser level a holder's stands this far before all of level 0's body: what any level's strays by, m


def _holder_front(face: Face, b: float, sunk: bool) -> float:
    """How far along the view the face of a plate's holder lies: at the same place at every coarser level, clear of the body at each."""
    front = min(face.depth(*p) for p in (*plate_outline(b, 0.008), (0.0, b)))
    if face.detail.slack and not sunk:
        hw, hh = PLATE[0] + PLATE_RIM, PLATE[1] + PLATE_RIM
        front = min(front, min(face.depth(hw * i / 8, b + hh * j / 6) for i in range(-8, 9) for j in range(-6, 7)) - PLATE_CLEAR + 0.004)
    return front - (-0.012 if sunk else 0.004)


def plate_centre(face: Face, b: float, sunk: bool = False) -> Vec3:
    """The middle of a plate's face."""
    return face.plane(0.0, b, _holder_front(face, b, sunk) - PLATE_OUT)


def plate(face: Face, b: float, sunk: bool = False) -> Made:
    """A number plate at height b in a black holder, `sunk` in a hollow or standing on the body. Where the slack is as wide as
    what shows of the holder, both are square. The hollow stays at every level, as the plate of any lies in it, and a coarser plate
    is a sheet on its holder: its sides are never seen, whichever of the two is square first."""
    front, square = _holder_front(face, b, sunk), face.detail.slack > PLATE_RIM

    def outline(margin: float) -> Outline:
        hw, hh = PLATE[0] + margin, PLATE[1] + margin
        return [(-hw, b - hh), (hw, b - hh), (hw, b + hh), (-hw, b + hh)] if square else plate_outline(b, margin)
    return pocket(face, recess_outline(b), 0.02, "body", "body") if sunk else None, [
        slab(face, outline(PLATE_RIM), "trim", 0.0, bevel=0.003, front=front),
        slab(face, outline(0.0), "plate", 0.0, bevel=0.001, front=front - PLATE_OUT, back=front + 0.0005 if face.detail.slack else None)]


def recess_outline(b: float) -> Outline:
    """The hollow a sunk plate sits in, wider at its foot."""
    hw, hh = PLATE[0] + 0.05, PLATE[1] + 0.022
    return shifted(rounded([(-hw, -hh), (hw, -hh), (hw - 0.03, hh), (-hw + 0.03, hh)], 0.025,
                           step=0.06), 0.0, b)


def badge_outline(face: Face, b: float) -> Outline:
    return shifted(ellipse(0.058, 0.036, 28), 0.0, b)


def badge(face: Face, b: float) -> Made:
    """A plain oval badge at height b: a bright rim round a dark field with a bright bar."""
    return None, [lens(face, badge_outline(face, b), (
        (1.0, 0.004), (1.0, -0.004), (0.93, -0.007), (0.8, -0.007), (0.74, -0.0035), (0.36, -0.0035),
        (0.3, -0.007)), ("chrome", "chrome", "chrome", "chrome", "trim", "chrome", "chrome"))]


# ---------- the sides ------------------------------------------------------

def moulding(on: Surface, path: Path, height: float, out: float, role: str) -> Made:
    """A strip with rounded edges along a path, sunk a little into the body."""
    h, slack = height / 2, on.detail.slack
    if slack > (2 * out if role == "body" else height):
        return None, []         # the paint goes on over it
    section = ((-h, -0.012), (h, -0.012), (h, out), (-h, out)) if slack else (
        (-h, -0.012), (h, -0.012), (h, 0.4 * out), (0.7 * h, out), (-0.7 * h, out), (-h, 0.4 * out))
    return None, [ribbon(thinned_path(path, on.detail.at_most(0.3 * out)), section, role)]


def door_rail(on: Surface, path: Path) -> Made:
    """The slot in which a sliding door runs back, and the bright rail in it."""
    path = thinned_path(path, on.detail.at_most(0.003))
    return groove(path, 0.03, 0.016), [] if on.detail.slack > 0.01 else [ribbon(path, ((-0.005, -0.02), (0.005, -0.02), (0.005, -0.005), (-0.005, -0.005)), "chrome")]


def hinge(face: Face, a: float, b: float, role: str) -> Made:
    """A door hinge about (a, b): a leaf on the door and the barrel at its outer edge."""
    leaf = [(a - 0.07, b - 0.018), (a, b - 0.026), (a, b + 0.026), (a - 0.07, b + 0.018)]
    if face.detail.slack:
        whole = [(a - 0.07, b - 0.03), (a + 0.016, b - 0.03), (a + 0.016, b + 0.03), (a - 0.07, b + 0.03)]
        return None, [slab(face, whole, role, 0.012)] if face.detail.slack < 0.009 or role != "body" else []
    barrel = [(a - 0.004, b - 0.04), (a + 0.016, b - 0.04), (a + 0.016, b + 0.04), (a - 0.004, b + 0.04)]
    return None, [slab(face, leaf, role, 0.009, 0.003), slab(face, barrel, role, 0.017, 0.005)]


HANDLES = ("pull", "flap")


HANDLE = (0.115, 0.036)     # half the length of what a handle covers of the door, half its height


def handle(face: Face, a: float, b: float, style: str, role: str) -> Made:
    """A door handle about (a, b), over a hollow. A `pull` is a bar that
    stands clear of the door over a black hollow; a `flap` lies in a black tray. One that is
    not chrome has a bright edge, so that it stands out from any paint."""
    edge = "chrome"
    if style == "flap":
        tray = shifted(rounded([(-0.094, -0.031), (0.094, -0.031), (0.094, 0.031), (-0.094, 0.031)],
                               0.014, step=0.05), a, b)
        rim = shifted(rounded([(-0.086, -0.013), (0.086, -0.013), (0.086, 0.024), (-0.086, 0.024)],
                              0.009, step=0.05), a, b)
        return pocket(face, tray, 0.022, "trim", "trim"), [
            lens(face, rim, ((1.0, 0.023), (1.0, -0.001), (0.97, -0.004), (0.86, -0.0045),
                             (0.4, -0.006)), (edge, edge, role, role))]
    hollow = shifted(rounded([(-0.07, -0.034), (0.07, -0.034), (0.07, 0.032), (-0.07, 0.032)],
                             0.03, step=0.05), a, b - 0.002)
    stations = ((-0.113, 0.0, 0.8), (-0.106, 0.015, 0.95), (-0.082, 0.03, 1.0), (-0.035, 0.036, 1.0),
                (0.035, 0.036, 1.0), (0.082, 0.03, 1.0), (0.106, 0.015, 0.95), (0.113, 0.0, 0.8))

    def loop(height: float, thick: float, lift: float, colour: str) -> Mesh:
        """A bar that bows out from the door and comes back to it."""
        rings = []
        for u, out, k in stations:
            depth, h = face.depth(a + u, b), height * k
            under = max(out - thick, -0.012 if face.detail.slack else -0.006)
            if face.detail.slack:       # a bar with a flat face
                rings.append([face.plane(a + u, b + v, depth - up - lift) for v, up in ((-h, under), (-h, out), (h, out), (h, under))])
                continue
            rings.append([face.plane(a + u, b + v, depth - up - lift) for v, up in (
                (-h, under), (-h, out - 0.004), (-0.6 * h, out), (0.6 * h, out), (h, out - 0.004),
                (h, under))])
        return loft([rings[k] for k in face.detail.kept(rings)], colour, fan=not face.detail.slack)
    bar = [loop(0.0165, 0.016, 0.0, role)]
    if role != edge and face.detail.slack < 0.0055:
        bar.append(loop(0.0055, 0.008, 0.0025, edge))
    return pocket(face, hollow, 0.018, "trim", "trim"), bar


def mirror_tip(on: Surface, y: float, z: float, reach: float, height: float) -> Vec3:
    """The outer end of a `mirror`."""
    return on.side(y, z) + 0.045 + reach, y, z + 0.045 + height / 2


def mirror(on: Surface, y: float, z: float, reach: float, height: float, role: str) -> Made:
    """A door mirror on the +X side: a housing with a rounded back, its glass looking
    rearward out of a rim, on a stalk from the door's skin at (y, z), up and out."""
    rx, ry, rz = on.side(y, z), y, z
    x0, zc = rx + 0.045, rz + 0.045 + height / 2
    hw, hh = reach / 2, height / 2
    corners = [(-hw, -0.72 * hh), (0.8 * hw, -hh), (hw, 0.75 * hh), (-0.86 * hw, hh)]
    face = rounded(corners, (0.35 * hh, 0.7 * hh, 0.6 * hh, 0.5 * hh), step=0.07)
    # from the nose of the housing back to its rim, then in to the glass
    profile = ((-0.085, 0.42), (-0.08, 0.6), (-0.065, 0.8), (-0.04, 0.94), (-0.005, 1.0), (0.02, 1.0),
               (0.024, 0.97), (0.022, 0.92), (0.012, 0.9))
    if on.detail.slack:         # its rim falls to the glass in one face
        profile = (*profile[:5], (0.022, 1.0), (0.019, 0.9))
    # x falls as the outline runs, so that the rings wind outward along +Y
    rings = [[(x0 + hw + a * k, ry + dy, zc + b * k) for a, b in face[::-1]] for dy, k in profile]
    shell = MeshBuilder()       # open at the back, where the glass stands
    if on.detail.slack:
        detail = on.detail.at_most(0.035 * height if on.detail.slack < 0.01 else 0.045 * height)
        ks = detail.kept(rings, (len(rings) - 2,))
        keep = around([rings[k] for k in ks], detail)
        rings = [[rings[k][s] for s in keep] for k in ks]
    ids = [shell.ring(ring) for ring in rings]
    for one, two in zip(ids, ids[1:]):
        shell.band(one, two, role)
    shell.fan(ids[0][::-1], role)
    glass = extrude(rings[-1], (0.0, -0.004, 0.0), "chrome")
    sections = []
    for t, h, d in ((0.0, 0.05, 0.075), (0.35, 0.036, 0.062), (0.7, 0.03, 0.055), (1.0, 0.03, 0.05)):
        x = rx - 0.03 + (0.03 + 0.045 + 0.45 * hw) * t
        z = rz + 0.012 + (0.045 + 0.02) * t ** 1.5
        sections.append([(x, ry - 0.03 + u * d / 2, z + v * h / 2) for u, v in (
            ((1, -0.8), (1, 0.8), (-1, 0.8), (-1, -0.8)) if on.detail.slack else
            ((1, -0.6), (1, 0.6), (0.6, 1), (-0.5, 1), (-1, 0.4), (-1, -0.4), (-0.5, -1), (0.6, -1)))])
    return None, [shell.mesh(), glass, loft([sections[k] for k in on.detail.kept(sections)], role, fan=not on.detail.slack)]


# ---------- wipers and exhaust ---------------------------------------------

def wiper(on: Surface, blade: Sequence[Vec3], normals: Sequence[Vec3], pivot: Vec3) -> Made:
    """A wiper: its blade along points on the glass, its arm from the pivot in the cowl."""
    if on.detail.slack > 0.012:         # as thin as it is
        return None, []
    path = thinned_path(list(zip(blade, normals)), on.detail.at_most(0.004))
    rubber = ribbon(path, ((-0.005, -0.002), (0.005, -0.002), (0.004, 0.012), (-0.004, 0.012)),
                    "trim")
    k = len(blade) // 2
    up = [scale(normals[k], 0.018), scale(normals[k], 0.026)]
    head, mid = add(blade[k], up[0]), add(add(scale(pivot, 0.55), scale(blade[k], 0.45)), up[1])
    line = [(add(pivot, (0.0, 0.0, 0.02)), (0.0, 0.0, 1.0)),
            (mid, normals[k]), (head, normals[k])]
    arm = ribbon(line, ((-0.008, -0.004), (0.008, -0.004), (0.006, 0.005), (-0.006, 0.005)), "trim")
    if on.detail.slack:
        return None, [rubber, arm]
    post = revolve(((0.0, 0.024), (0.012, 0.022), (0.016, 0.0), (0.016, -0.03), (0.0, -0.03)), 12, "trim")
    return None, [rubber, arm, moved(post, pivot)]


GRIP = (0.2, 0.017)         # half the length and half the height of a tailgate's grip, m


def grip_outline(half: float, hh: float) -> Outline:
    return rounded([(-half, -hh), (half, -hh), (half, hh), (-half, hh)], 0.01, step=0.05)


def grip(face: Face, half: float, hh: float, role: str) -> Made:
    """The bar a tailgate is lifted by, over the dark hollow for the fingers under it."""
    return None, [bar(face, (-half, -0.35 * hh), (half, -0.35 * hh), ((-hh, 0.02), (hh, 0.02), (hh, -0.002), (-hh, -0.002)), "trim"),
                  bar(face, (-half, 0.35 * hh), (half, 0.35 * hh), (
                      (-0.65 * hh, 0.01), (0.65 * hh, 0.01), (0.65 * hh, -0.008), (0.3 * hh, -0.014),
                      (-0.4 * hh, -0.014), (-0.65 * hh, -0.008)), role)]


TIPS = ("round", "oval", "twin")


def exhaust(on: Surface, centre: Vec3, reach: float, style: str) -> Made:
    """A hollow tail pipe that ends at `centre` and runs `reach` forward under the car."""
    r = {"round": 0.032, "oval": 0.03, "twin": 0.026}[style]
    outline = ((0.0, -reach), (r, -reach), (r, -0.004), (r - 0.002, 0.0), (r - 0.005, 0.0),
               (r - 0.006, -0.004), (r - 0.006, -0.1), (0.0, -0.1))
    if on.detail.slack:         # a dark mouth in a plain pipe
        outline = ((0.0, -reach), (r, -reach), (r, 0.0), (r - 0.006, 0.0), (0.0, -0.012))
    pipe = turned(revolve(outline, sides(on.detail, r, 24), ("chrome",) * (len(outline) - 2) + ("trim",), start=DOWN), "y")
    if style == "oval":
        pipe = replace(pipe, verts=tuple((1.6 * x, y, z) for x, y, z in pipe.verts))
    offsets = (-0.034, 0.034) if style == "twin" else (0.0,)
    return None, [moved(pipe, add(centre, (dx, 0.0, 0.0))) for dx in offsets]
