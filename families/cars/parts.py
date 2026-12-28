"""Wheels, wheel arches, the pickup bed and the optional parts. Pure Python, no bpy.

A part is a function of the body it stands on and its own measures, in car coordinates, and
gives (cutter or None, meshes) (`structure.Part`). A wheel is made on its own: origin at the
hub, axle along X, outer face towards +X.
"""
import math
from collections.abc import Sequence
from dataclasses import replace

from core.mesh import (FULL, Detail, Mesh, MeshBuilder, Vec3, add, bounds, box, dot, ellipse, extrude, loft,
                       moved, norm, revolve, sub, sweep, turned, with_mirror)
from core.rays import RayMesh

from .body import Surface
from .laid import Made, around, clip, lofted, sides

DOWN = -math.pi / 2         # where a turned part's seam is, so that a tyre has a vertex on the ground
TYRE_SEGMENTS = 40
RIM_SEGMENTS = 40
VENTS = 8                   # of a vented rim, at every level, each ..
VENT_EVERY = 4              # .. in this many of its segments at level 0
TYRE_LEAST, RIM_LEAST = 20, 16      # sides at the coarsest level: a wheel has its own size, so it is seen as large as a car is
ARCH_SEGMENTS = 48
ROD_SIDES = 6               # at every level: with fewer, a tube no longer reaches what holds it, and takes the light another way
WELD = 1e-6                 # build.py welds the rings two parts of a rim share, m: far below the
                            # gap of two spokes that all but touch, which must stay apart
LIP_OUT = 0.006             # how far the lip round a wheel arch stands out of the body, m
FLARE_OUT = 0.025           # and a flare, where the car has them
FLARE = 0.07                # how far a flare covers the body round its arch, m
COVER = 0.02                # how much deeper a spare wheel's cover is than its tyre is wide, m
SPARE_OUT = 0.26            # what a spare wheel adds to a car's length, m
ROOF_EXTRA = {"roof_rails": 0.055, "roof_rack": 0.09, "ladder_rack": 0.1}     # height they add over the roof, m
SPOKES: dict[str, tuple[int, float, float, float, float]] = {
    # count, width at the hub and at the rim; of a pair, how far each stands aside there, radians
    "spoke5": (5, 0.085, 0.062, 0.0, 0.0), "spoke6": (6, 0.072, 0.052, 0.0, 0.0),
    "spoke7": (7, 0.06, 0.046, 0.0, 0.0), "spoke10": (10, 0.04, 0.03, 0.0, 0.0),
    "split5": (5, 0.036, 0.03, 0.15, 0.1125), "lattice": (12, 0.016, 0.014, 0.2, -0.2)}

PAIR_STEP = 1e-4            # between the rings of a pair's two spokes, as a share of their length: two corners that
                            # met in one place would be welded into one


# ---------- wheels ---------------------------------------------------------

def wheel_mesh(style: str, radius: float, width: float, rim_ratio: float,
               detail: Detail = FULL) -> Mesh:
    """One wheel (roles "tyre", "rim" and "rim_recess", the dark back of a spoked rim or of
    a vent, which shares the rim's material slot), origin at the hub, outer face towards +X.

    Styles: steel (pressed steel, vented), hubcap (plastic wheel cover with slots),
    spokeN (N straight spokes), split5 (five pairs of thin spokes), lattice (pairs that cross).

    Its rings are open, each closed by the next or hidden behind it, and turn about Z until
    the wheel is laid on its axle. A coarser one is of fewer sides and rows; its barrel, which no one sees, goes."""
    mb = MeshBuilder()
    whole = not detail.slack


    def spin(outline: Sequence[tuple[float, float]], segments: int, role: str | Sequence[str], slack: float = 1.0) -> None:
        """An outline turned about the axle, without the rows that make no difference; its ends meet other rings."""
        bands = [role] * (len(outline) - 1) if isinstance(role, str) else role
        ks = replace(detail, slack=slack * detail.slack).kept([[(r, 0.0, z)] for r, z in outline], [k for k in range(1, len(bands)) if bands[k] != bands[k - 1]])
        mb.spin([outline[k] for k in ks], segments, [bands[k] for k in ks[:-1]], DOWN)
    hw = width / 2
    rr = radius * rim_ratio                 # radius of the rim's flange
    sw = radius - rr                        # sidewall height
    # half a tyre, bead to tread: a hollow by the rim, the bulge, the shoulder, the tread
    half = [(rr - 0.004, hw - 0.031), (rr + 0.08 * sw, hw - 0.012), (rr + 0.2 * sw, hw - 0.003),
            (rr + 0.45 * sw, hw), (rr + 0.7 * sw, hw - 0.004), (rr + 0.86 * sw, hw - 0.014),
            (radius - 0.006, hw - 0.027), (radius - 0.001, hw - 0.04), (radius, hw - 0.06)]
    inner = [(r, -x) for r, x in (half[0], half[3], half[6], half[8])]      # rarely seen
    spin(inner + half[::-1], max(TYRE_LEAST, detail.turn(TYRE_SEGMENTS)), "tyre", TYRE_SLACK)
    face = hw - 0.016                       # x of the rim's outer face
    m = max(RIM_LEAST, detail.turn(VENTS * VENT_EVERY if style in ("steel", "hubcap") else RIM_SEGMENTS, VENTS))
    flange = [(rr - 0.004, face - 0.014), (rr + 0.005, face - 0.006), (rr + 0.004, face + 0.002),
              (rr - 0.006, face + 0.003), (rr - 0.014, face - 0.008)]
    if whole:
        mb.spin([(rr - 0.004, -hw + 0.02), (rr - 0.004, face - 0.014)], m, "rim", DOWN)     # barrel
    if style == "steel":
        spin([*flange, (rr - 0.022, face - 0.05), (rr * 0.86, face - 0.052)], m, "rim")
        _vents(mb, (rr * 0.86, face - 0.052), (rr * 0.62, face - 0.034), m, 0.02, detail)
        spin([(rr * 0.62, face - 0.034), (rr * 0.5, face - 0.03), (rr * 0.42, face - 0.05),
                 (rr * 0.24, face - 0.05), (rr * 0.22, face - 0.022), (rr * 0.17, face - 0.016),
                 (0.0, face - 0.016)], m, "rim")
        return turned(mb.mesh(), "x")
    if style == "hubcap":
        spin([*flange[:4], (rr * 0.92, face - 0.004), (rr * 0.88, face)], m, "rim")
        _vents(mb, (rr * 0.88, face), (rr * 0.7, face + 0.007), m, 0.014, detail)
        spin([(rr * 0.7, face + 0.007), (rr * 0.5, face + 0.01), (rr * 0.27, face + 0.002),
                 (rr * 0.24, face + 0.008), (0.0, face + 0.011)], m, "rim")
        return turned(mb.mesh(), "x")
    # spoked: a deep barrel, the dark back, the hub with its cap and the spokes
    back = face - 0.085
    spin([*flange, (rr - 0.024, face - 0.03), (rr - 0.034, back), (0.0, back)], m,
         ["rim"] * (len(flange) + 1) + ["rim_recess"])
    hub_r = rr * 0.27
    hub = face - 0.026
    cap = [(hub_r, back), (hub_r, hub - 0.01), (hub_r - 0.01, hub), (rr * 0.17, hub),
           (rr * 0.16, hub - 0.006), (rr * 0.15, hub + 0.006), (rr * 0.12, hub + 0.011), (0.0, hub + 0.012)]
    spin(cap if whole else [*cap[:3], *([(rr * 0.15, hub), (rr * 0.15, hub + 0.011)] if detail.slack < HUB_PLAIN else []),
                            (0.0, hub + 0.011 * (detail.slack < HUB_PLAIN))], sides(detail, hub_r, RIM_SEGMENTS // 2, 12), "rim")
    count, w_hub, w_rim, apart, across = SPOKES[style]
    for k in range(count):
        for off in ((-1, 1) if apart else (0,)):
            a = 2 * math.pi * k / count + math.pi / 2
            _spoke(mb, a + off * apart, a + off * across, (hub_r - 0.012, rr - 0.016), (w_hub, w_rim),
                   (hub - 0.002, face - 0.006), back, PAIR_STEP if off > 0 else 0.0, detail)
    return turned(mb.mesh(), "x")


def _vents(mb: MeshBuilder, outer: tuple[float, float], inner: tuple[float, float],
           segments: int, depth: float, detail: Detail) -> None:
    """A band of a wheel's face, between two (radius, z) circles, with VENTS pockets in it, as wide at
    every level. Its edges meet the rings on either side vertex for vertex, and
    build.py welds them. Where a pocket's wall is lost its floor lies in the band."""
    every = segments // VENTS
    wide, narrow = (0.02, 0.98), (0.1, 0.9)     # of a segment, at its outer and its inner end
    if every != VENT_EVERY:
        wide, narrow = (tuple(u * every / VENT_EVERY for u in ends) for ends in (wide, narrow))
    walls = depth > 5 * detail.slack
    def at(p: tuple[float, float], s: float, back: float = 0.0) -> int:
        a = DOWN + 2 * math.pi * s / segments
        return mb.vert((p[0] * math.cos(a), p[0] * math.sin(a), p[1] - back))

    def between(t: float) -> tuple[float, float]:
        return (outer[0] + (inner[0] - outer[0]) * t, outer[1] + (inner[1] - outer[1]) * t)

    for s in range(segments):
        ring = [at(outer, s), at(outer, s + 1), at(inner, s + 1), at(inner, s)]
        if s % every:
            mb.face(ring, "rim")
            continue
        hole = ((between(0.12), s + wide[0]), (between(0.12), s + wide[1]),
                (between(0.88), s + narrow[1]), (between(0.88), s + narrow[0]))
        edge = [at(p, q) for p, q in hole]
        floor = [at(p, q, depth) for p, q in hole] if walls else edge
        for i in range(4):
            j = (i + 1) % 4
            mb.face([ring[i], ring[j], edge[j], edge[i]], "rim")
            if walls:
                mb.face([edge[i], edge[j], floor[j], floor[i]], "rim_recess")
        mb.face(floor, "rim_recess")


TYRE_SLACK = 2.0            # a tyre is dark: its rows may stray by so many times what the rim's may
HUB_PLAIN = 0.002           # with this much slack a hub has no cap of its own, m
SPOKE_DEEP = 0.045          # how deep a spoke is, m


def _spoke(mb: MeshBuilder, ang0: float, ang1: float, reach: tuple[float, float],
           widths: tuple[float, float], fronts: tuple[float, float], back: float, step: float,
           detail: Detail) -> None:
    """A tapered spoke from the hub (angle ang0) to the rim (ang1), its front face bevelled
    and curving out from fronts[0] to fronts[1]. Its ends are hidden in the hub and the
    rim, so they are left open. `step` moves its middle rings along it. A coarser one loses the back
    that no one sees, and at last its bevels and its sides."""
    if detail.slack:
        section = ((1, -SPOKE_DEEP), (1, -0.009), (0.7, 0.0), (-0.7, 0.0), (-1, -0.009), (-1, -SPOKE_DEEP)) if 5 * detail.slack < SPOKE_DEEP / 4 else (
            (0.85, 0.0), (-0.85, 0.0))
    else:
        section = ()
    rings = []
    for t in (0.0, 0.35 + step, 0.7 + step, 1.0):
        ang = ang0 + (ang1 - ang0) * t
        c, s = math.cos(ang), math.sin(ang)
        r = reach[0] + (reach[1] - reach[0]) * t
        w = widths[0] + (widths[1] - widths[0]) * t
        z1 = fronts[0] + (fronts[1] - fronts[0]) * t ** 1.6
        z0 = max(back, z1 - SPOKE_DEEP)
        base = (r * c, r * s, 0.0)
        if section:
            rings.append([add(base, (-s * sw * w / 2, c * sw * w / 2, max(z0, z1 + low))) for sw, low in section])
            continue
        rings.append(mb.ring([add(base, (-s * sw * w / 2, c * sw * w / 2, z)) for sw, z in (
            (-1, z0), (1, z0), (1, z1 - 0.009), (0.7, z1), (-0.7, z1), (-1, z1 - 0.009))]))
    if section:
        ids = [mb.ring(rings[k]) for k in detail.kept(rings)]
        for one, two in zip(ids, ids[1:]):
            for k in range(len(section) - 1):
                mb.face((one[k], one[k + 1], two[k + 1], two[k]), "rim")
        return
    for one, two in zip(rings, rings[1:]):
        mb.band(one, two, "rim")


# ---------- wheel arches and the bed ---------------------------------------

def arch_reach(form: float, a: float) -> float:
    """How far an arch's outline is from its middle at angle `a`, over its radius: 1 all round where
    `form` is 2, further in the corners where it is more."""
    return (abs(math.cos(a)) ** form + abs(math.sin(a)) ** form) ** (-1.0 / form)


def _formed(mesh: Mesh, form: float) -> Mesh:
    """A round part about the X axis in the form of an arch."""
    return replace(mesh, verts=tuple((x, y * k, z * k) for x, y, z in mesh.verts
                                     for k in (arch_reach(form, math.atan2(z, y)),)))


ARCH_OFF = 0.009            # a coarser arch is this near to its own round, m: with less than a dozen sides, a wheel shows its corners


def arch_outline(radius: float, form: float, detail: Detail) -> list[tuple[float, float]]:
    """The (y, z) points of a coarser arch about its middle, of those it has at level 0. What is cut, what fills the well and
    the lip round it are all made of these, so they meet however few there are."""
    n = max(8, detail.turn(ARCH_SEGMENTS))
    points = [(k * math.cos(a), k * math.sin(a)) for a in (DOWN + 2 * math.pi * i / n for i in range(n))
              for k in (radius * arch_reach(form, a),)]
    return [points[k] for k in around([[(0.0, *p) for p in points]], detail.at_most(ARCH_OFF))]


def _over(outline: Sequence[tuple[float, float]], low: float) -> list[tuple[float, float]]:
    """What of an arch's outline is over height `low`, from where it leaves that at the greater y round to the other."""
    kept = clip(outline, 0.0, -1.0, -low)
    start = max(range(len(kept)), key=lambda k: (abs(kept[k][1] - low) < 1e-9, kept[k][0]))
    return [*kept[start:], *kept[:start]]


def arch(on: Surface, y: float, z: float, radius: float, form: float, half_span: float, inner: float | None = None) -> Made:
    """A cylinder along X through the whole car: subtracted, it makes both wheel arches
    of one axle and the well between them (`well_core` closes its middle). One with an `inner` end is the +X wheel's alone."""
    end = -half_span if inner is None else inner
    if on.detail != FULL:
        ring = [(end, y + b, z + c) for b, c in arch_outline(radius, form, on.detail)]
        return extrude(ring, (half_span - end, 0.0, 0.0), "under"), []
    cylinder = revolve(((0.0, half_span), (radius, half_span), (radius, end), (0.0, end)), ARCH_SEGMENTS, "under", on.detail, DOWN)
    return moved(_formed(turned(cylinder, "x"), form), (0.0, y, z)), []


def well_core(on: Surface, y: float, z: float, radius: float, form: float, half: float, z_low: float) -> Made:
    """What stands between the two wheels of an axle, |x| <= half: without it a wheel well
    is a tunnel, and daylight shows beside the tyres. The arch's own round, a little larger
    so its rim hides in the body, flat at z_low; a coarser one has the points of the arch, and is
    no more than what closes it on either side."""
    if on.detail != FULL:
        ring = [(half, y + b, z + c) for b, c in _over(arch_outline(radius, form, on.detail), z_low - z)]
        mb = MeshBuilder()          # its two ends, all that is seen of it
        mb.face(mb.ring(ring), "under")
        mb.face(mb.ring([(-x, b, c) for x, b, c in ring[::-1]]), "under")
        return None, [mb.mesh()]
    a0 = _foot(z_low - z, radius, form)
    n = ARCH_SEGMENTS // 2
    angles = [a0 + (math.pi - 2 * a0) * i / n for i in range(n + 1)]
    reach = [radius * arch_reach(form, a) + 0.004 for a in angles]
    return None, [extrude([(-half, y + r * math.cos(a), z + r * math.sin(a)) for r, a in zip(reach, angles)], (2 * half, 0.0, 0.0), "under")]


def _foot(low: float, radius: float, form: float) -> float:
    """The angle at which an arch's outline is `low` over its middle, on the side where y grows."""
    side = max(0.0, radius ** form - abs(low) ** form) ** (1.0 / form)
    return math.atan2(low, side)


def arch_lip(on: Surface, y: float, z: float, radius: float, form: float, z_low: float) -> Made:
    """The rolled edge round one wheel arch, on the +X side: a body-coloured bead that
    follows the body's surface and turns into the arch, down to height z_low. It goes where it stands out by little."""
    if on.detail.slack > 2 * LIP_OUT:
        return None, []
    d = (-1.0, 0.0, 0.0)
    reach = 1.2 * radius + 0.05
    near = on.own.skin.near((0.0, 1.0, 0.0), (0.0, 0.0, 1.0),
                            (y - reach, y + reach, z - reach, z + reach))
    a0 = _foot(z_low - z, radius, form)
    # radius beyond the arch, x out of the body's surface, and where between the two rays
    # below that surface is taken
    section = ((-0.004, -0.045, 0), (-0.004, 0.6 * LIP_OUT, 0), (0.004, LIP_OUT, 0),
               (0.016, 0.8 * LIP_OUT, 0.5), (0.03, -0.004, 1), (0.03, -0.045, 1))
    if on.detail == FULL:
        turns = [(t, radius * arch_reach(form, t)) for t in (a0 + (math.pi - 2 * a0) * i / 30 for i in range(31))]
    else:
        turns = [(math.atan2(c, b), math.hypot(b, c)) for b, c in _over(arch_outline(radius, form, on.detail), z_low - z)]
        section = ((-0.004, -0.045, 0), *section[1:4], (0.03, -0.004, 1))
    rings = []
    for t, edge in turns:
        c, s = math.cos(t), math.sin(t)
        hits = [near.cast((4.0, y + (edge + dr) * c, z + (edge + dr) * s), d)
                for dr in (0.0, 0.03)]
        if None in hits:        # the lip ends where the body does
            continue
        xs = [hit[0][0] for hit in hits]
        rings.append([(xs[0] + (xs[1] - xs[0]) * k + out, y + (edge + dr) * c,
                       z + (edge + dr) * s) for dr, out, k in section])
    if on.detail == FULL:
        return None, [loft(rings, "body", fan=True)]
    mb = MeshBuilder()          # without what lies in the body
    ids = [mb.ring(ring) for ring in rings]
    for one, two in zip(ids, ids[1:]):
        for k in range(len(section) - 1):
            mb.face((one[k], one[k + 1], two[k + 1], two[k]), "body")
    return None, [mb.mesh()]


def arch_flare(on: Surface, y: float, z: float, radius: float, form: float, z_low: float) -> Made:
    """A black plastic flare round one wheel arch, on the +X side, down to height z_low."""
    n = 14 if form == 2.0 else 24       # the corners of a squarer one take more
    rings = []
    a0 = math.asin(max(-1.0, min(1.0, (z_low - z) / (radius + 0.06))))
    if on.detail == FULL:
        turns = [(t, radius * arch_reach(form, t)) for t in (math.pi - a0 - (math.pi - 2 * a0) * i / n for i in range(n + 1))]
    else:
        turns = [(math.atan2(c, b), math.hypot(b, c)) for b, c in _over(arch_outline(radius, form, on.detail), z_low - z)[::-1]]
    for t, edge in turns:
        c, s = math.cos(t), math.sin(t)
        y_in, z_in = y + edge * c, z + edge * s
        y_out, z_out = y + (edge + FLARE) * c, z + (edge + FLARE) * s
        hit = on.cast(0, y + (edge + FLARE / 2) * c, z + (edge + FLARE / 2) * s)
        if hit is None:         # the flare ends where the body does
            continue
        x = hit[0]
        rings.append([(x - 0.03, y_in, z_in), (x + FLARE_OUT, y_in, z_in),
                      (x + FLARE_OUT - 0.01, y_out, z_out), (x - 0.03, y_out, z_out)])
    return None, [loft(rings, "trim", fan=on.detail == FULL)]


BED_SIDE = 0.07             # how thick a bed's side walls are at their upper edge, m


def cab_gap(on: Surface, y0: float, y1: float, z: float, over: float, half: float) -> Made:
    """What parts a cab from its bed: a slot across the car, from height z up."""
    return box((-half, y0, z), (half, y1, over), "trim"), []


def bed(on: Surface, x: float, y0: float, y1: float, floor: float, over: float, house: tuple[float, float, float, float]) -> Made:
    """The hollow of a pickup bed, |x| wide, cut from the height `over` down: its walls in the body's colour, its floor
    black (a bed liner). A wheel house stands in it on each side: `house` is its inner side, where it starts and ends
    and its height."""
    inner, a, b, top = house
    xs = (-x, -inner, inner, x)
    ys = tuple(y for y in (y0, a, b, y1) if y0 + 0.03 < y < y1 - 0.03 or y in (y0, y1))
    zs = (floor, top, over)

    def hollow(i: int, j: int, k: int) -> bool:
        if not (0 <= i < 3 and 0 <= j < len(ys) - 1 and 0 <= k < 2):
            return False
        return k == 1 or i == 1 or not a < (ys[j] + ys[j + 1]) / 2 < b
    mb, ids = MeshBuilder(), {}

    def corner(*at: int) -> int:
        if at not in ids:
            ids[at] = mb.vert((xs[at[0]], ys[at[1]], zs[at[2]]))
        return ids[at]
    for cell in ((i, j, k) for i in range(3) for j in range(len(ys) - 1) for k in range(2) if hollow(i, j, k)):
        for axis in range(3):
            for side in (0, 1):
                beside = list(cell)
                beside[axis] += 2 * side - 1
                if hollow(*beside):
                    continue
                u, v = (axis + 1) % 3, (axis + 2) % 3
                ring = []
                for du, dv in ((0, 0), (1, 0), (1, 1), (0, 1)):
                    at = list(cell)
                    at[axis] += side
                    at[u] += du
                    at[v] += dv
                    ring.append(corner(*at))
                mb.face(ring if side else ring[::-1], "trim" if axis == 2 and not side and cell[2] == 0 else "body")
    return mb.mesh(), []


def bed_cover(on: Surface, x: float, y0: float, y1: float, top: float) -> Made:
    """A flat black lid over the bed, in place of the hollow."""
    return None, [box((-x - 0.03, y0 - 0.02, top - 0.03), (x + 0.03, y1 + 0.02, top + 0.025), "trim")]


def _vault(foot: float, z0: float, z1: float, lean: float, soft: float, crown: float, ledge: float = 0.0) -> list[tuple[float, float]]:
    """The (x, z) section of a cap from its foot on the +X side over its ridge to the other: sides that lean in by
    `lean` m per m, a round eave that starts `soft` under it, a roof that rises by `crown` to the middle. A `ledge` stands out round its foot."""
    eave = z1 - crown
    edge = foot - lean * (eave - z0)

    def roof(x: float) -> tuple[float, float]:
        return x, z1 - crown * (x / edge) ** 2
    side, top = (foot - lean * (eave - soft - z0), eave - soft), roof(edge - 1.5 * soft)
    half = [(foot + ledge, z0), (foot + ledge, z0 + 0.7 * soft), (foot, z0 + 0.7 * soft + ledge)] if ledge else [(foot, z0)]
    for k in range(6):
        u = k / 5
        half.append(tuple((1 - u) ** 2 * a + 2 * u * (1 - u) * b + u * u * c for a, b, c in zip(side, (edge, eave), top)))
    half.append(roof(0.5 * top[0]))
    return [*half, (0.0, z1), *((-x, z) for x, z in half[::-1])]


def _turn(radius: float) -> list[tuple[float, float]]:
    """A quarter round at the end of a cap: (how far ahead of the end, how far drawn in), from the end on."""
    return [(radius * (1 - math.cos(a)), radius * (1 - math.sin(a))) for a in (math.pi * k / 8 for k in range(5))]


def cap(on: Surface, y0: float, y1: float, z0: float, z1: float) -> Made:
    """A cap over the whole bed, up to the cab's height, in the body's colour: two dark panes a side and one in the
    door at its rear. Its foot follows the bed's walls, round the corners of the tail too."""
    lean, back = 0.16, 0.14             # how far its sides and its rear lean in, m per m of height

    def foot(y: float) -> float:
        return on.side(y, z0 - 0.05) - 0.012

    def ring(ahead: float, short: float, share: float = 1.0, inside: float = 0.0) -> list[Vec3]:
        """The section `ahead` of the rear end, drawn in by `short`; it has `share` of the rear's lean. One further
        `inside` its end keeps that flat up to the edge: smooth shading would carry the round into a wide face."""
        y = y1 - ahead
        return [(x, y - share * back * (z - z0), z)
                for x, z in _vault(foot(y) - inside, z0 - 0.05 + inside, z1 - short - inside, lean, 0.07, 0.035)]
    rings = [ring(0.0, 0.045, inside=0.025), *(ring(ahead, short) for ahead, short in _turn(0.045))]
    rings += [ring((y1 - y0) * (1 - t), 0.0, t) for t in (0.85, 0.65, 0.35)]
    rings += [ring(y1 - y0 - ahead, short, 0.0) for ahead, short in _turn(0.03)[::-1]]
    rings.append(ring(y1 - y0, 0.03, 0.0, inside=0.025))
    meshes = [lofted(on.detail, rings[::-1], "body", fan=True)]
    low, high = z0 + 0.09, z1 - 0.13
    middle = 0.5 * (y0 + y1)

    def side(y: float, z: float) -> Vec3:
        return foot(y) - lean * (z - z0 + 0.05) - 0.01, y, z
    for a, b in ((y0 + 0.12, middle - 0.03), (middle + 0.03, y1 - 0.14 - back * (high - z0))):
        meshes.append(with_mirror(extrude([side(a, low), side(b, low), side(b, high), side(a, high)], (0.015, 0.0, 0.0), "glass")))
    w = side(y1 - 0.045, high)[0] - 0.1
    meshes.append(extrude([(x, y1 - back * (z - z0) - 0.01, z) for x, z in ((-w, low), (w, low), (w, high), (-w, high))],
                          (0.0, 0.015, 0.0), "glass"))
    return None, meshes


def roof_cap(on: Surface, y0: float, y1: float, rise: float, slope: float) -> Made:
    """A moulded cap that stands `rise` over a van's own roof, inside its edges on a ledge, its front sloping back
    over `slope` m."""
    def ring(y: float, share: float, short: float = 0.0) -> list[Vec3]:
        """The section at y, where the cap has `share` of its height."""
        foot = on.side(y, on.top(0.0, y) - 0.12) - 0.075 - short
        z0 = on.top(foot, y) - 0.025
        return [(x, y, z) for x, z in _vault(foot, z0, max(z0 + 0.05, on.top(0.0, y) + share * rise - short), 0.1, 0.13 * share, 0.05 * share, 0.014)]
    rings = [ring(y0 + t * slope, h) for t, h in ((0.0, 0.1), (0.12, 0.32), (0.27, 0.56), (0.44, 0.76), (0.62, 0.9), (0.8, 0.975), (1.0, 1.0))]
    rings += [ring(y0 + slope + (y1 - 0.1 - y0 - slope) * t, 1.0) for t in (0.33, 0.67)]
    rings += [ring(y1 - ahead, 1.0, short) for ahead, short in _turn(0.09)[::-1]]
    rings.append(ring(y1, 1.0, 0.12))       # flat up to the edge, as in `cap`
    return None, [lofted(on.detail, rings, "body", fan=True)]


def tool_box(on: Surface, x: float, y0: float, top: float) -> Made:
    """A bright chest across the front of the bed, its lid a little over the walls."""
    lid = [(-x + 0.012, top + 0.02), (x - 0.012, top + 0.02), (x - 0.012, top + 0.055), (x - 0.04, top + 0.07),
           (-x + 0.04, top + 0.07), (-x + 0.012, top + 0.055)]
    return None, [box((-x - 0.005, y0 + 0.015, top - 0.3), (x + 0.005, y0 + 0.415, top + 0.024), "chrome"),
                  extrude([(a, y0, b) for a, b in lid], (0.0, 0.43, 0.0), "chrome"),
                  *(box((side * 0.6 * x - 0.05, y0 + 0.41, top - 0.05), (side * 0.6 * x + 0.05, y0 + 0.422, top + 0.01), "trim")
                    for side in (-1, 1))]


def roll_bar(on: Surface, x: float, y: float, foot: float, top: float, back: float, role: str, lamps: int) -> Made:
    """A hoop behind the cab on the bed's walls, a stay back from each side of it, and a row of lamps on top."""
    lean, radius = 0.12, 0.032
    hoop = [(-x, y, foot), (-x + lean, y, top - 0.12), (-x + lean + 0.1, y, top - radius),
            (x - lean - 0.1, y, top - radius), (x - lean, y, top - 0.12), (x, y, foot)]
    stay = [(x - lean + 0.005, y + 0.01, top - 0.14), (x - 0.01, y + back, foot)]
    meshes = [rod(hoop, radius, role, on.detail), with_mirror(rod(stay, 0.8 * radius, role, on.detail))]
    for k in range(lamps):
        at = ((k - (lamps - 1) / 2) * 0.24, y - 0.05, top - 0.135)
        pod = revolve(((0.0, 0.07), (0.05, 0.06), (0.075, 0.0), (0.075, -0.012), (0.066, -0.012), (0.062, -0.004), (0.0, -0.01)),
                      sides(on.detail, 0.075, 20), ("trim",) * 5 + ("headlight",), start=DOWN)
        meshes.append(moved(turned(pod, "y"), at))
    if lamps:
        meshes.append(rod([(-x + lean - 0.02, y, top - 0.135), (x - lean + 0.02, y, top - 0.135)], 0.02, role, on.detail))
    return None, meshes


def ladder_rack(on: Surface, x: float, y0: float, posts: tuple[float, float], foot: float, top: float) -> Made:
    """A rack for long loads, from over the cab to the gate: posts on the bed's walls, a rail a side, bars across."""
    r, z = 0.02, top - 0.02
    y1 = posts[1] + 0.06
    side = [rod([(x, y0, z), (x, y1, z)], r, "trim", on.detail)]
    side += [rod([(x, y, foot), (x, y, z)], r, "trim", on.detail) for y in posts]
    side.append(rod([(x, posts[1], z - 0.3), (x, posts[1] - 0.3, z)], 0.7 * r, "trim", on.detail))
    bars = [y0 + 0.05, posts[0], 0.5 * sum(posts), posts[1]]
    return None, [*map(with_mirror, side), *(rod([(-x - 0.02, y, z), (x + 0.02, y, z)], 0.8 * r, "trim", on.detail) for y in bars)]


SKID_OUT = 0.02             # how far the ribs of a skid plate stand off the bumper and the underside, m


def step_bumper(on: Surface, z0: float, z1: float, gap: float, half: float, out: float, role: str) -> Made:
    """A rear bumper to stand on: a black tread all across, over a block a side that leaves `gap` each way from the
    middle for the plate. Its ends are cut back at the corner."""
    def ring(x: float, low: float, high: float, short: float) -> list[Vec3]:
        front = min(on.tail(min(x, half - 0.06), z) for z in (low, high)) - 0.05
        back = on.tail(0.0, z1) + out - short
        return [(x, front, low), (x, back - 0.018, low), (x, back, low + 0.018), (x, back, high - 0.006),
                (x, back - 0.006, high), (x, front, high)]
    tread, corner = z1 - 0.03, half - 0.13
    middle = [ring(x, tread, z1, s) for x, s in ((0.0, 0.0), (corner, 0.0), (half, 0.07))]
    whole = [[(-x, y, z) for x, y, z in r] for r in middle[:0:-1]] + middle
    block = [ring(x, z0 + up, tread + 0.002, s) for x, up, s in (
        (gap, 0.05, 0.012), (gap + 0.04, 0.0, 0.004), (corner, 0.0, 0.004), (half - 0.004, 0.03, 0.074))]
    return None, [lofted(on.detail, whole, "trim", fan=True), with_mirror(lofted(on.detail, block, role, fan=True))]


def skid_plate(on: Surface, top: float, floor: Sequence[tuple[float, float]], low: float, half: float) -> Made:
    """A bright plate that comes down the front bumper's face from height `top` and runs back under the engine, along
    the underside's (y, z) points `floor`: SKID_OUT clear of both at its ribs, and no lower than `low`."""
    (_, lip), *back = floor

    def ring(x: float, out: float) -> list[Vec3]:
        face = [(on.nose(x, z), z) for z in (top, top - 0.5 * (top - lip - 0.02), lip + 0.02)]
        ahead = [(y - out, z) for y, z in face]
        under = [(y, max(low, z - out)) for y, z in back]
        inner = [(back[-1][0], back[-1][1] + 0.03), (back[0][0], lip + 0.03), (face[-1][0] + 0.03, lip + 0.04), (face[0][0] + 0.03, top)]
        return [(x, y, z) for y, z in (*ahead, *under, *inner)]
    ribs = [(x + d, out) for x in (-0.55 * half, 0.0, 0.55 * half)        # pressed along it
            for d, out in ((-0.045, 0.65), (-0.025, 1.0), (0.025, 1.0), (0.045, 0.65))]
    rings = [ring(x, out * SKID_OUT) for x, out in ((-half, 0.3), (0.02 - half, 0.65), *ribs, (half - 0.02, 0.65), (half, 0.3))]
    return None, [lofted(on.detail.at_most(0.4 * SKID_OUT), rings, "chrome", fan=True)]


def stands_before(one: Mesh, other: Mesh) -> Vec3 | None:
    """A place of `one` that hides the foot of `other` from who stands ahead of the car, or None."""
    (x0, _, z0), (x1, _, z1) = bounds([other])
    top = min(z1, max(z for _, _, z in one.verts))      # the height they share
    near, far = RayMesh(one), RayMesh(other)
    for z in (z0 + (top - z0) * (0.02 + 0.96 * j / 15) for j in range(16) if top > z0):
        for x in (x0 + (x1 - x0) * i / 16 for i in range(1, 16)):
            hits = [rays.cast((x, -9.0, z), (0.0, 1.0, 0.0)) for rays in (near, far)]
            if None not in hits and hits[0][0][1] < hits[1][0][1]:
                return hits[0][0]
    return None


# ---------- extras ---------------------------------------------------------

def rod(path: Sequence[Vec3], radius: float, role: str, detail: Detail = FULL) -> Mesh:
    """A round bar along a path, a roof rail or a tube of a bull bar."""
    along = norm(sub(path[-1], path[0]))
    up = (0.0, 0.0, 1.0) if abs(dot(along, (0.0, 0.0, 1.0))) < 0.9999 else (1.0, 0.0, 0.0)
    path = [path[k] for k in detail.kept([[p] for p in path])]
    return sweep(path, ellipse(radius, radius, ROD_SIDES), [up] * len(path), role, mitre=True)


def tube(on: Surface, path: Sequence[Vec3], radius: float, role: str) -> Made:
    return None, [rod(path, radius, role, on.detail)]


GAP_BEHIND = 0.012          # between a spare wheel and the nearest of the tail, m
RAIL, RACK = 0.017, 0.016       # radius of a roof rail and of a rack's bars, m


def roof_rail(on: Surface, x: float, y0: float, y1: float, lift: float, role: str) -> Made:
    """A rail along the roof on the +X side, `lift` over it all the way between its two feet."""
    a, b = y0 + 0.16, y1 - 0.16
    n = max(2, round((b - a) / 0.15))
    path = [(y0, -0.01), (y0 + 0.07, lift - 0.012), *((a + (b - a) * i / n, lift) for i in range(n + 1)),
            (y1 - 0.07, lift - 0.012), (y1, -0.01)]
    return None, [rod([(x, y, on.top(x, y) + up) for y, up in path], RAIL, role, on.detail.at_most(0.25 * RAIL))]     # a rack lies on it


def _across(on: Surface, sections: Sequence[tuple[float, Sequence[tuple[float, float]]]], role: str) -> Mesh:
    """A solid lofted across the car, spoilers and the like: `sections` are closed (y, z)
    outlines, each at its x from the middle (0) outwards, mirrored to the other side."""
    both = [(-x, ring) for x, ring in reversed(sections) if x > 0] + list(sections)
    return lofted(on.detail, [[(x, y, z) for y, z in ring] for x, ring in both], role, fan=True)


def _tail_edge(on: Surface, x: float, y_tail: float) -> float:
    """The y of the tail's upper edge at x, a little inside it."""
    deck = on.top(x, y_tail - 0.25)
    return on.tail(x, deck - 0.06) - 0.01


def _xs(half: float) -> list[float]:
    return [half * i / 6 for i in range(7)]


def spoiler_lip(on: Surface, y_tail: float, half: float) -> Made:
    """A low lip along the boot's rear edge, `half` to each side, where it dies away."""
    sections = []
    for x in _xs(half):
        y1 = _tail_edge(on, x, y_tail)
        y0 = y1 - 0.15
        z0, z1 = on.top(x, y0), on.top(x, y1 - 0.02)
        rise = 0.045 * (1 - (x / half) ** 4)
        sections.append((x, ((y0, z0 - 0.015), (y1, z1 - 0.03), (y1, z1 + 0.004 + rise),
                             (y0, z0 + 0.002))))
    return None, [_across(on, sections, "body")]


def spoiler_wing(on: Surface, y_tail: float, half: float) -> Made:
    """A wing over the boot on two struts."""
    def rear(x: float) -> float:
        return _tail_edge(on, x, y_tail)

    blade = max(on.top(x, rear(x) - 0.12) for x in _xs(half)) + 0.13
    wing = _across(on, [(x, ((rear(x) - 0.24, blade), (rear(x), blade + 0.03), (rear(x), blade + 0.055),
                         (rear(x) - 0.24, blade + 0.02))) for x in _xs(half)], "body")
    x = 0.7 * half
    y0, y1 = rear(x) - 0.17, rear(x) - 0.08
    foot = min(on.top(xx, y) for xx in (x - 0.015, x + 0.015) for y in (y0, y1)) - 0.02
    return None, [wing, with_mirror(box((x - 0.015, y0, foot), (x + 0.015, y1, blade + 0.015), "body"))]


def spoiler_roof(on: Surface, header: float) -> Made:
    """A spoiler that carries the roof on over the rear glass, whose upper edge is at y = header."""
    half = on.side(header - 0.05, on.top(0.0, header - 0.05) - 0.08) - 0.1
    header -= 0.02
    sections = []
    for x in _xs(half):
        y0, y1 = header - 0.08, header + 0.1
        z0, z1 = on.top(x, y0), on.top(x, header)
        sections.append((x, ((y0, z0 - 0.03), (y1, z1 - 0.045), (y1, z1 - 0.02), (y0, z0 + 0.003))))
    return None, [_across(on, sections, "body")]


def running_board(on: Surface, y0: float, y1: float, z: float) -> Made:
    """A step along the sill on the +X side, over the underside at height z."""
    x = on.side(0.5 * (y0 + y1), z + 0.05)
    return None, [box((x - 0.1, y0, z - 0.02), (x + 0.03, y1, z + 0.03), "trim")]


def tail_rest(on: Surface, z: float, radius: float) -> tuple[float, float]:
    """How a wheel hangs on the tail, its middle at height z: the y of its back there and how far it leans
    forward with the tailgate, radians. It clears the tail all round by GAP_BEHIND."""
    low, high = z - 0.75 * radius, z + 0.75 * radius
    lean = math.atan2(on.tail(0.0, low) - on.tail(0.0, high), high - low)
    c, s = math.cos(lean), math.sin(lean)
    out = max(on.tail(r * math.cos(a), z + c * r * math.sin(a)) + s * r * math.sin(a)
              for r in (0.0, 0.5 * radius, radius) for a in (math.pi * k / 8 for k in range(-4, 5)))
    return out + GAP_BEHIND / c, lean


def spare_wheel(on: Surface, centre: Vec3, radius: float, depth: float, lean: float, role: str) -> Made:
    """The cover of a spare wheel, a short cylinder that stands out from `centre`, its far face dished, and the black
    bracket that holds it to the tail behind."""
    dish = 0.02

    def on_tail(outline: Sequence[tuple[float, float]], of: str) -> Mesh:
        mesh = turned(revolve(outline, sides(on.detail, radius, 32, 10), of, start=DOWN), "y")
        c, s = math.cos(lean), math.sin(lean)
        return moved(replace(mesh, verts=tuple((x, y * c - z * s, y * s + z * c) for x, y, z in mesh.verts)), centre)
    back = on.tail(0.0, centre[2]) - centre[1] - 0.04
    hold = 0.32 * radius
    return None, [on_tail(((0.0, 0.0), (radius, 0.0), (radius, depth), (radius * 0.6, depth + dish),
                           (0.0, depth + dish)), role),
                  on_tail(((0.0, back), (hold, back), (hold, 0.02), (0.0, 0.02)), "trim")]
