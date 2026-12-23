"""What sits on the shell besides its lamps: grille and intakes, number plates, door handles,
mouldings, mirrors, wipers and the exhaust. Pure Python, +X side where a part has two."""
from collections.abc import Sequence

from .laid import (Bridge, Face, Outline, Path, across, bar, bead, ellipse, lens, pocket,
                   ribbon, rounded, shifted, slab, spread)
from .mesh import Mesh, MeshBuilder, Vec3, add, lathe, loft, outward, scale
from .parts import moved, x_to_y

PLATE = (0.1525, 0.076)         # half a North American plate, 12 x 6 inches, m
GRILLE_DEPTH = 0.05
INTAKE_DEPTH = 0.06
SILL = (0.05, 0.016)             # the same of a sill
STRIP = (0.04, 0.009)           # a rub strip's height and how far it stands out, m


# ---------- grille and intakes ---------------------------------------------

FRAMES: dict[str, tuple[float, str]] = {        # width of the rim round the grille and its role
    "chrome": (0.017, "chrome"), "slim": (0.008, "chrome"), "black": (0.01, "trim"),
    "body": (0.02, "body")}
FILLS = ("slats", "blades", "bars", "mesh")


def grille_outline(shape: str, hw: float, b0: float, b1: float) -> Outline:
    """A grille's outline between heights b0 and b1, half as wide as hw at its widest."""
    if shape == "oval":
        return shifted(ellipse(hw, (b1 - b0) / 2, 36), 0.0, (b0 + b1) / 2)
    lower, upper = {"arch": (0.8, 1.0), "tall": (0.82, 1.0), "wide": (1.0, 0.92)}.get(shape, (1, 1))
    corners = [(-hw * lower, b0), (hw * lower, b0), (hw * upper, b1), (-hw * upper, b1)]
    r = min(0.4 * (b1 - b0), {"arch": 0.05, "tall": 0.06}.get(shape, 0.02))
    return rounded(corners, (r, r, 0.5 * r, 0.5 * r), step=0.06)


def fill(face: Face, points: Outline, style: str, role: str, depth: float) -> list[Mesh]:
    """What closes a pocket short of its floor: level `slats` or a few thick `blades`,
    upright `bars`, or a `mesh` of both. Every bar ends in the pocket's walls."""
    a0, a1, b0, b1 = spread(points)
    out: list[Mesh] = []

    def lay(axis: int, count: int, half: float, sinks: tuple[float, float]) -> None:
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
            out.append(bar(face, p, q, section, role))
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


def grille(face: Face, points: Outline, style: str, bar_role: str, frame: str, split: bool,
           crosses: bool) -> tuple[Mesh, list[Mesh]]:
    """(cutter, meshes): the grille's pocket, what fills it and its frame; `split` lays a
    body-coloured bar across the middle, and one that `crosses` the bumper's edge bridges it."""
    cutter = pocket(face, points, GRILLE_DEPTH, "trim", "trim")
    over = 0.01
    if crosses:         # it hangs over the bumper's edge, straight
        _, _, b0, b1 = spread(points)
        face, over = Bridge(face, b0 - 0.004, b1 + 0.004), 0.05
    meshes = fill(face, points, style, bar_role, GRILLE_DEPTH)
    width, role = FRAMES[frame]
    meshes.append(bead(face, points, frame_section(width, over), role))
    if split:
        a0, a1, b0, b1 = spread(points)
        ends = across(points, 1, (b0 + b1) / 2)
        half = min(0.022, 0.2 * (b1 - b0))
        meshes.append(bar(face, (ends[0] - 0.002, (b0 + b1) / 2), (ends[1] + 0.002, (b0 + b1) / 2),
                          ((-half, 0.03), (half, 0.03), (half, 0.003), (0.6 * half, -0.004),
                           (-0.6 * half, -0.004), (-half, 0.003)), "body"))
    return cutter, meshes


def frame_section(width: float, over: float = 0.01) -> tuple[tuple[float, float], ...]:
    """The section of a rim that turns into a pocket and laps over the body round it, its outer
    side `over` deep."""
    return ((-0.004, 0.03), (-0.004, -0.003), (0.15 * width, -0.0065), (0.7 * width, -0.0055),
            (width, 0.001), (width, over))


def intake(face: Face, points: Outline, style: str) -> tuple[Mesh, list[Mesh]]:
    points = face.fit(points)
    return (pocket(face, points, INTAKE_DEPTH, "trim", "trim"),
            fill(face, points, style, "trim", INTAKE_DEPTH))


# ---------- number plates --------------------------------------------------

def plate_outline(b: float, margin: float = 0.0) -> Outline:
    hw, hh = PLATE[0] + margin, PLATE[1] + margin
    return shifted(rounded([(-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh)], 0.012, step=0.08), 0.0, b)


def plate(face: Face, b: float, proud: float = 0.004) -> tuple[list[Mesh], Vec3]:
    """A number plate at height b in a black holder, and the middle of its face."""
    holder = plate_outline(b, 0.008)
    front = min(face.depth(*p) for p in (*holder, (0.0, b))) - proud
    depth = front - 0.0025
    return [slab(face, holder, "trim", 0.0, bevel=0.003, front=front),
            slab(face, plate_outline(b), "plate", 0.0, bevel=0.001, front=depth)], \
        face.plane(0.0, b, depth)


def plate_recess(face: Face, b: float) -> tuple[Mesh, Outline]:
    """The hollow a rear plate sits in, wider at its foot: (cutter, outline)."""
    hw, hh = PLATE[0] + 0.05, PLATE[1] + 0.022
    points = shifted(rounded([(-hw, -hh), (hw, -hh), (hw - 0.03, hh), (-hw + 0.03, hh)], 0.025,
                             step=0.06), 0.0, b)
    return pocket(face, points, 0.02, "body", "body"), points


def badge(face: Face, b: float) -> tuple[Mesh, Outline]:
    """A plain oval badge at height b: a bright rim round a dark field with a bright bar."""
    points = shifted(ellipse(0.058, 0.036, 28), 0.0, b)
    return lens(face, points, ((1.0, 0.004), (1.0, -0.004), (0.93, -0.007), (0.8, -0.007),
                               (0.74, -0.0035), (0.36, -0.0035), (0.3, -0.007)),
                ("chrome", "chrome", "chrome", "chrome", "trim", "chrome", "chrome")), points


# ---------- the sides ------------------------------------------------------

def moulding(path: Path, height: float, out: float, role: str) -> Mesh:
    """A strip with rounded edges along a path, sunk a little into the body."""
    h = height / 2
    return ribbon(path, ((-h, -0.012), (h, -0.012), (h, 0.4 * out), (0.7 * h, out),
                         (-0.7 * h, out), (-h, 0.4 * out)), role)


HANDLES = ("pull", "flap")


HANDLE = (0.115, 0.036)     # half the length of what a handle covers of the door, half its height


def handle(face: Face, a: float, b: float, style: str, role: str) -> tuple[Mesh, list[Mesh]]:
    """A door handle about (a, b): (the hollow behind it, its parts). A `pull` is a bar that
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
            under = max(out - thick, -0.006)
            rings.append([face.plane(a + u, b + v, depth - up - lift) for v, up in (
                (-h, under), (-h, out - 0.004), (-0.6 * h, out), (0.6 * h, out), (h, out - 0.004),
                (h, under))])
        mb = MeshBuilder()
        loft(mb, rings, colour)
        return outward(mb.mesh())
    bar = [loop(0.0165, 0.016, 0.0, role)]
    if role != edge:
        bar.append(loop(0.0055, 0.008, 0.0025, edge))
    return pocket(face, hollow, 0.018, "trim", "trim"), bar


def mirror(root: Vec3, reach: float, height: float, role: str) -> list[Mesh]:
    """A door mirror on the +X side: a housing with a rounded back, its glass looking
    rearward out of a rim, on a stalk from `root`, on the door's skin, up and out."""
    rx, ry, rz = root
    x0, zc = rx + 0.045, rz + 0.045 + height / 2
    hw, hh = reach / 2, height / 2
    corners = [(-hw, -0.72 * hh), (0.8 * hw, -hh), (hw, 0.75 * hh), (-0.86 * hw, hh)]
    face = rounded(corners, (0.35 * hh, 0.7 * hh, 0.6 * hh, 0.5 * hh), step=0.07)
    # from the nose of the housing back to its rim, then in to the glass
    profile = ((-0.085, 0.42), (-0.08, 0.6), (-0.065, 0.8), (-0.04, 0.94), (-0.005, 1.0), (0.02, 1.0),
               (0.024, 0.97), (0.022, 0.92), (0.012, 0.9))
    mb = MeshBuilder()
    # x falls as the outline runs, so that the rings wind outward along +Y
    rings = [[(x0 + hw + a * k, ry + dy, zc + b * k) for a, b in face[::-1]] for dy, k in profile]
    loft(mb, rings, role, cap_end=False)
    shell = mb.mesh()
    glass = MeshBuilder()
    loft(glass, [rings[-1], [(x, y - 0.004, z) for x, y, z in rings[-1]]], "chrome")
    stalk = MeshBuilder()
    sections = []
    for t, h, d in ((0.0, 0.05, 0.075), (0.35, 0.036, 0.062), (0.7, 0.03, 0.055), (1.0, 0.03, 0.05)):
        x = rx - 0.03 + (0.03 + 0.045 + 0.45 * hw) * t
        z = rz + 0.012 + (0.045 + 0.02) * t ** 1.5
        sections.append([(x, ry - 0.03 + u * d / 2, z + v * h / 2) for u, v in
                         ((1, -0.6), (1, 0.6), (0.6, 1), (-0.5, 1), (-1, 0.4), (-1, -0.4),
                          (-0.5, -1), (0.6, -1))])
    loft(stalk, sections, role)
    return [shell, outward(glass.mesh()), outward(stalk.mesh())]


# ---------- wipers and exhaust ---------------------------------------------

def wiper(blade: Sequence[Vec3], normals: Sequence[Vec3], pivot: Vec3) -> list[Mesh]:
    """A wiper: its blade along points on the glass, its arm from the pivot in the cowl."""
    path = list(zip(blade, normals))
    rubber = ribbon(path, ((-0.005, -0.002), (0.005, -0.002), (0.004, 0.012), (-0.004, 0.012)),
                    "trim")
    k = len(blade) // 2
    up = [scale(normals[k], 0.018), scale(normals[k], 0.026)]
    head, mid = add(blade[k], up[0]), add(add(scale(pivot, 0.55), scale(blade[k], 0.45)), up[1])
    arm = MeshBuilder()
    line = [(pivot, (0.0, 0.0, 1.0)), (add(pivot, (0.0, 0.0, 0.02)), (0.0, 0.0, 1.0)),
            (mid, normals[k]), (head, normals[k])]
    arm.add(ribbon(line[1:], ((-0.008, -0.004), (0.008, -0.004), (0.006, 0.005), (-0.006, 0.005)),
                   "trim"))
    cap = MeshBuilder()
    lathe(cap, [(0.0, 0.024), (0.012, 0.022), (0.016, 0.0), (0.016, -0.03), (0.0, -0.03)], 12, "trim")
    post = Mesh(tuple((-z, y, x) for x, y, z in cap.verts), tuple(cap.faces), tuple(cap.roles))
    return [rubber, arm.mesh(), outward(moved(post, pivot))]


TIPS = ("round", "oval", "twin")


def exhaust(centre: Vec3, reach: float, style: str) -> list[Mesh]:
    """A hollow tail pipe that ends at `centre` and runs `reach` forward under the car."""
    r = {"round": 0.032, "oval": 0.03, "twin": 0.026}[style]
    mb = MeshBuilder()
    lathe(mb, [(0.0, -reach), (r, -reach), (r, -0.004), (r - 0.002, 0.0), (r - 0.005, 0.0),
               (r - 0.006, -0.004), (r - 0.006, -0.1), (0.0, -0.1)], 24,
          ("chrome",) * 6 + ("trim",))
    pipe = x_to_y(mb.mesh())
    if style == "oval":
        pipe = Mesh(tuple((1.6 * x, y, z) for x, y, z in pipe.verts), pipe.faces, pipe.roles)
    offsets = (-0.034, 0.034) if style == "twin" else (0.0,)
    return [outward(moved(pipe, add(centre, (dx, 0.0, 0.0)))) for dx in offsets]

