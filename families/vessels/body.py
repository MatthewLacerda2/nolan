"""The body of a vessel: foot, wall, rim and inside, from its structure to a `Profile`.
Pure Python, no bpy.

The wall is a curve through a few points, then what its feature does to it (`relief.py`). Its
inside follows at the wall's thickness, which thins evenly from the floor to the rim. A goblet's
foot, stem and bowl are one curve, so the stem swells into both without a join.
"""
import math
from collections.abc import Sequence
from dataclasses import dataclass, replace

from .kinds import BOWLS, FORMS, MATERIALS
from .profile import ARC_STEP, Point, Profile, curve, fillet, from_segment, solid_volume
from .ratios import SPANS
from .relief import Cut, Relief, plan_relief, smooth
from .spec import VesselSpec
from .structure import Variants, seeded_by

BELLY_WALLS: float = 2.0            # a convex wall curves no tighter than this many walls
CURVE_SPAN: int = 6                 # points per span of a curved wall
FINE_SPAN: int = 24                 # and of the curve that points between those are read from
ROW: float = 0.006                  # the most height between two rows of a wall's points, m
THIN: float = 3e-5                 # a point this near the line between its neighbours is dropped, m
LEAST_ROW: float = 4e-4             # and the least, m
FIRST_ROW: float = 1.15             # a wall's first row stands this many rounds over its corner
BAND: tuple[float, float] = (0.003, 0.0065)     # how tall a rim's painted band is, m
SHOULDER: float = 0.004             # a heavy base runs into the wall in this height, m

RZ = tuple[float, float]


@dataclass(frozen=True)
class Body:
    profile: Profile
    cut: Cut | None             # what is taken out of the outside
    wall: tuple[RZ, ...]        # the outer wall's polyline, foot to rim, without bands or grooves
    height: float
    rim_radius: float
    foot_radius: float          # the widest of what it stands on
    base_top: float             # top of the foot: the floor's thickness counts from here
    floor_z: float
    clear: tuple[float, float]  # the heights between which a handle may join the wall
    band: float                 # how tall the painted band is where the rim has one; a row of points ends it
    rim_thickness: float
    wall_thickness: float
    scale: float                # applied to the drawn height and rim


@dataclass(frozen=True)
class _Foot:
    under: tuple[Point, ...]    # the outer points before the wall
    start: RZ                   # the wall's first point
    top: float
    radius: float
    round: float                # of the corner where the wall starts
    bulge: tuple[float, float] = (0.0, 0.0)     # a heavy base: how far out, how high


def plan_body(v: Variants, spec: VesselSpec, scale: float = 1.0, rows: tuple[float, ...] = ()) -> Body:
    """`scale` multiplies the drawn height and rim (`plan_vessel` uses it to bring the capacity
    into the form's range); every draw is the same. The wall gets points
    at the heights `rows`, where a handle joins it."""
    seeded, form, mat = seeded_by(spec), FORMS[v.form], MATERIALS[v.material]
    t = seeded("wall thickness").draw(form.materials[v.material][1])
    t_rim = min(max(mat.min_rim, t * seeded("rim thickness").draw(mat.rim_taper)), mat.max_rim)
    if v.wall in BOWLS and v.stem:
        height, rim_r, foot, wall, floor_from = _stemmed(v, spec, scale, t)
        band = seeded("rim band").draw(BAND)
        wall = [p for p in wall if abs(p[1] - height + band) > LEAST_ROW] + [(radius_at(wall, height - band), height - band)]
        wall.sort(key=lambda p: p[1])
        relief, outer_wall = Relief(), wall
        core, bead, flat_top = wall, 0.0, height
    else:
        height, rim_r = _size(form, seeded, scale)
        bead = max(t_rim * seeded("rolled rim").draw((0.62, 0.8)), 0.0011) if v.rim == "rolled" else 0.0
        flat_top = height - 2.6 * bead          # where the wall meets the bead
        foot = _foot(v, spec, height, rim_r)
        band = _band(seeded("rim band").draw(BAND), height, flat_top, 1.2 * t_rim, rows)
        relief, outer_wall, core, wall = _wall(v, spec, foot, rim_r, height, flat_top, t, t_rim, bead, rows, height - band)
        floor_from = foot.top
    floor = seeded("floor")
    floor_z = floor_from + max(floor.draw(form.floor), 0.85 * foot.bulge[1])

    creases = relief.creases
    points = [Point(r, z, smooth=not any(abs(z - c) < 1e-7 for c in creases)) for r, z in outer_wall]
    corner = _corner(foot, points)
    outer = [*foot.under, *corner, *points[1:-1]]
    low, high = core[0][1], core[-1][1]
    thick = [t_rim + (t - t_rim) * (1 - max(0.0, (z - low) / (high - low)) ** 2) for _, z in core]
    offs = _offset(core, thick)
    if bead:
        out_r, centre = rim_r, (rim_r - bead, height - bead)
        arc = [(centre[0] + bead * math.cos(math.radians(a)), centre[1] + bead * math.sin(math.radians(a)))
               for a in range(-90, 181, 18)]
        outer += [Point(*outer_wall[-1]), *(Point(r, z, smooth=True) for r, z in arc[:11])]
        inner = [Point(r, z, smooth=True) for r, z in arc[11:]]
        inner_top = arc[-1][1] - 0.5 * t_rim
    else:
        rnd = t_rim * (0.1 if v.rim == "cut" else 0.45)
        outer.append(Point(*outer_wall[-1], round=rnd))
        inner = [Point(*offs[-1], round=rnd)]
        inner_top = offs[-1][1] - t_rim     # past the rim's round, which needs 0.9 of it
        out_r = rim_r
    inside = [Point(r, z, smooth=True) for r, z in reversed(offs) if floor_z + 0.0005 < z < inner_top]
    inner += _thinned(inside) if len(inside) > 2 else inside
    at, floor_round = (radius_at(offs, floor_z), floor_z), floor.draw(mat.floor_round)
    if floor_round < foot.round - t and _corner_wall(corner, inner[-1], at, floor_round) < mat.min_rim:
        inner = _level_corner(inner, at, foot.round - t)
    else:
        inner.append(Point(*at, round=floor_round))
    inner.append(Point(0.0, floor_z))
    return Body(Profile(outer=tuple(outer), inner=tuple(inner)), relief.cut, tuple(wall), height, out_r,
                foot.radius, foot.top, floor_z,
                (foot.start[1] + FIRST_ROW * foot.round + 0.0005, min(flat_top - 1.2 * t_rim - 0.0005, height - BAND[0] - 1e-4)),
                band, 2 * bead or t_rim, t, scale)


def _band(drawn: float, height: float, top: float, lip: float, joints: tuple[float, ...]) -> float:
    """How tall the band under the rim is: as `drawn`, or to the handle's end where that is nearer, or
    to a rolled rim's bead, which starts at `top`; it never ends in the `lip`, which takes the rim's round."""
    edge, end = height - drawn, max(joints, default=0.0)
    if edge < end + LEAST_ROW:
        edge = end
    if edge <= top - lip:
        return height - edge
    return height - (top if BAND[0] <= height - top else top - lip)


def _size(form, seeded, scale: float) -> RZ:
    """The height and the rim's radius: the height as drawn, the rim held to the form's aspect."""
    height = seeded("height").draw(form.height)
    rim_d = seeded("rim diameter").draw(form.rim_diameter)
    rim_d = min(max(rim_d, height / form.aspect[1]), height / form.aspect[0])
    return height * scale, rim_d / 2 * scale


# ---------- the foot -------------------------------------------------------

def _foot(v: Variants, spec: VesselSpec, height: float, rim_r: float) -> _Foot:
    seeded, form, mat = seeded_by(spec), FORMS[v.form], MATERIALS[v.material]
    foot, base = seeded("foot"), seeded("base diameter").draw(form.base_ratio)
    base_round = foot.draw(mat.base_round)
    straight = v.wall == "straight"
    most = 0.985 * SPANS[v.form]["foot / rim"][1] * rim_r      # what it may stand on
    corner = min(base_round, foot.draw((0.0013, 0.0023))) if v.foot == "ring" else base_round
    # what it stands on is as wide as drawn, its rounded corner wider still
    base_r = rim_r * (seeded("straight base").draw((0.96, 0.995)) if straight else base) \
        + (0.0 if straight or v.foot == "pedestal" else corner)
    if v.foot == "flat":
        return _Foot((Point(0.0, 0.0),), (min(base_r, most), 0.0), 0.0, base_r, base_round)
    if v.foot == "heavy":
        bulge, tall = foot.draw((0.0012, 0.0021)), min(foot.draw((0.011, 0.018)), 0.17 * height)
        base_r = min(base_r, most)
        return _Foot((Point(0.0, 0.0),), (base_r - bulge, 0.0), 0.0, base_r, base_round, (bulge, tall))
    if v.foot == "ring":
        recess, width = foot.draw((0.0015, 0.003)), foot.draw((0.004, 0.007))
        base_r = min(base_r, most)
        return _Foot((Point(0.0, recess), *_ring(base_r - width, recess)), (base_r, 0.0), recess, base_r,
                     corner)
    if v.foot == "set_in":      # a narrower ring under a wall that turns in to it
        recess, tall = foot.draw((0.0012, 0.002)), foot.draw((0.0022, 0.0045))
        width, over = foot.draw((0.0035, 0.005)), foot.draw((0.0035, 0.007))
        foot_r = rim_r * base + 0.0008
        start = max(foot_r + over, base_r if straight else 0.0)
        return _Foot((Point(0.0, recess), *_ring(foot_r - width, recess), Point(foot_r, 0.0, round=0.0008),
                      Point(foot_r - 0.0003, tall, round=0.0009)), (start, tall + 0.0006), tall, foot_r,
                     min(1.0 * (start - foot_r), 0.011))
    recess, tall = foot.draw((0.0015, 0.0025)), foot.draw((0.004, 0.008))       # pedestal
    width, lean = foot.draw((0.0035, 0.005)), foot.draw((0.0005, 0.0025))
    foot_r = min(base_r + 0.0008 + lean, most + 0.0008)
    base_r = min(base_r, foot_r - 0.0005)
    return _Foot((Point(0.0, recess), *_ring(foot_r - width, recess), Point(foot_r, 0.0, round=0.0008)),
                 (base_r, tall), tall, foot_r, 0.0025)


def _ring(inner_r: float, recess: float) -> tuple[Point, Point]:
    """The inner side of a foot ring, from the recessed underside down to the ground."""
    return Point(inner_r, recess, round=0.0008), Point(inner_r + 0.0012, 0.0, round=0.0006)


def _corner(foot: _Foot, wall: list[Point]) -> list[Point]:
    """The corner where the wall starts, as the points of its round: it may take most of the way
    from the foot to it and from it to the wall's first row, where a `Point`'s would take half."""
    if not foot.round:
        return [wall[0]]
    before, at, after = ((p.r, p.z) for p in (foot.under[-1], wall[0], wall[1]))
    share = 0.8 if foot.under[-1].round < 0.001 else 0.5
    arc = fillet(before, at, after, foot.round, share * math.dist(before, at), 0.95 * math.dist(at, after), ARC_STEP)
    return [Point(r, max(0.0, z), smooth=True) for r, z in arc]


def _corner_wall(outer: list[Point], above: Point, at: RZ, floor_round: float) -> float:
    """The least thickness between the `outer` corner's round and the round a `Profile` gives the
    floor's corner `at`, under the inside's point `above`."""
    before = above.r, above.z
    arc = fillet(before, at, (0.0, at[1]), floor_round, math.dist(before, at) / 2, at[0] / 2, ARC_STEP)
    sides = arc, [(p.r, p.z) for p in outer]
    return min(from_segment(p, a, b) for one, other in (sides, sides[::-1]) for p in one for a, b in zip(other, other[1:]))


def _level_corner(inside: list[Point], at: RZ, floor_round: float) -> list[Point]:
    """`inside`, from the rim down, and the points of its round into the floor at `at`. The round is
    level with the outside's, so the wall keeps its thickness; it takes the room of the points it passes."""
    kept = [p for p in inside if p.z > at[1] + 1.1 * floor_round]
    before = kept[-1].r, kept[-1].z
    arc = fillet(before, at, (0.0, at[1]), floor_round, 0.95 * math.dist(before, at), at[0] / 2, ARC_STEP)
    return [*kept, *(Point(r, z, smooth=True) for r, z in arc)]


# ---------- the wall -------------------------------------------------------

def _wall(v: Variants, spec: VesselSpec, foot: _Foot, rim_r: float, height: float, top: float, t: float,
          t_rim: float, bead: float, joints: tuple[float, ...], band: float
          ) -> tuple[Relief, list[RZ], list[RZ], list[RZ]]:
    """What the wall carries, its outer face, the line its inside is offset from, and the outer
    face as a handle meets it, without bands or grooves. `band` is the height a painted one ends at."""
    seeded = seeded_by(spec)
    flare = lip = 0.0
    if v.rim == "flared":
        lips = seeded("flared rim")
        lip, flare = (height - foot.start[1]) * lips.draw((0.12, 0.2)), rim_r * lips.draw((0.03, 0.055))
    wall_r = rim_r - 2 * bead + t_rim if bead else rim_r - flare
    lo = foot.start[1] + max(1.6 * foot.round, 0.004, foot.bulge[1] + SHOULDER)
    hi = top - max(0.09 * height, 0.007)
    relief = plan_relief(v.feature, seeded, lo, hi, top - 1.2 * t_rim, rim_r, t, joints)
    start = foot.start
    if v.feature == "step":     # the step takes back what the wall starts out by
        start = (start[0] - relief.outside(0.0), start[1])
    controls = _wall_controls(v, start, top, wall_r, seeded("wall curve"))
    if v.rim == "flared":
        lip = min(lip, 0.6 * (top - controls[-2][1]))
        r, z = controls[-2]
        on = rim_r - (rim_r - r) * lip / (top - z)      # a wall that leans out goes on leaning in its lip
        controls = [*controls[:-1], (min(controls[-1][0], on), top - lip), (rim_r, top)]
    controls = _bounded(controls, t)
    fine = [(p.r, p.z) for p in curve(controls, FINE_SPAN)] if len(controls) > 2 else controls
    coarse = [p.z for p in curve(controls, CURVE_SPAN)] if len(controls) > 2 else [start[1], top]
    bulge, tall = foot.bulge
    extra = [*relief.rows, *([tall + SHOULDER * f for f in (0.0, 0.25, 0.5, 0.75, 1.0)] if bulge else [])]
    first, last = start[1] + FIRST_ROW * foot.round, top - 1.2 * t_rim
    rows = _rows(coarse, [z for z in extra if first < z < last], first, last, (*joints, *([band] if band <= last else [])))

    def shifted(shift, z: float) -> float:
        return radius_at(fine, z) + shift(z)
    heavy = lambda z: bulge * (1 - smooth((z - tall) / SHOULDER))   # noqa: E731
    outer = [(shifted(relief.outside, z) + heavy(z), z) for z in rows]
    core = [(shifted(relief.inside, z), z) for z in rows]
    plain = relief.outside if v.feature in ("waist", "step") else lambda z: 0.0
    return relief, outer, core, [(shifted(plain, z), z) for z in rows]


def _rows(coarse: list[float], extra: list[float], first: float, last: float,
          fixed: tuple[float, ...]) -> list[float]:
    """The heights of a wall's points: its ends, those `fixed` and of `extra` that stand clear of the
    others, and those of `coarse` between `first` and `last` where there is room, filled up so
    that none are more than ROW apart."""
    kept = [coarse[0]]
    for z in (*sorted(fixed), *sorted(extra)):
        if min(abs(z - k) for k in kept) >= LEAST_ROW:
            kept.append(z)
    for z in (first, *coarse[1:-1], last):
        if first <= z <= last and min(abs(z - k) for k in kept) > 4 * LEAST_ROW:
            kept.append(z)
    kept = sorted([*kept, coarse[-1]])
    out = [kept[0]]
    for z in kept[1:]:
        parts = math.ceil((z - out[-1]) / ROW - 1e-9)
        out += [out[-1] + (z - out[-1]) * i / parts for i in range(1, parts)] if out[-1] >= first else []
        out.append(z)
    return out


def _wall_controls(v: Variants, start: RZ, height: float, rim_r: float, bend) -> list[RZ]:
    """Control points of the outer wall's curve, from its foot to the rim."""
    r0, z0 = start
    at = lambda f: z0 + (height - z0) * f   # noqa: E731
    out = lambda f: r0 + (rim_r - r0) * f   # noqa: E731
    w, end = v.wall, (rim_r, height)
    if w in ("straight", "tapered"):
        return [start, end]
    if w == "rounded":      # upright, turning in to the foot
        return [start, (out(bend.draw((0.55, 0.7))), at(0.09)), (out(0.94), at(0.3)), (out(1.0), at(0.6)), end]
    if w == "bowl":         # convex, rounding into the foot: a teacup
        return [start, (out(bend.draw((0.65, 0.8))), at(0.4)), end]
    if w == "flared":
        return [start, (out(bend.draw((0.15, 0.3))), at(0.5)), end]
    if w == "bellied":
        belly = max(r0, rim_r) * bend.draw((1.06, 1.14))
        return [start, (belly, at(bend.draw((0.4, 0.55)))), end]
    belly, neck = rim_r * bend.draw((1.04, 1.1)), rim_r * bend.draw((0.9, 0.95))    # tulip
    return [start, (belly, at(0.35)), (neck, at(0.75)), end]


def _bounded(controls: list[RZ], t: float) -> list[RZ]:
    """`controls`, their bulges eased toward the straight line from foot to rim until no convex
    bend is tighter than BELLY_WALLS walls: a wall thicker than its bend would fold its inside
    back on itself, as no mould allows."""
    if len(controls) == 2:
        return controls
    controls = _even(controls)
    (r0, z0), (r1, z1) = controls[0], controls[-1]
    straight = [(r0 + (r1 - r0) * (z - z0) / (z1 - z0), z) for _, z in controls]
    for k in range(9):
        keep = 1.0 - k / 8          # the share of each bulge kept
        eased = [(sr + (r - sr) * keep, z) for (r, z), (sr, _) in zip(controls, straight)]
        if _tightest_bulge([(p.r, p.z) for p in curve(eased, CURVE_SPAN)]) >= BELLY_WALLS * t:
            break
    return eased


def _even(controls: list[RZ]) -> list[RZ]:
    """`controls` with any span more than twice as long as a neighbour split at the
    curve's own middle of it: a Catmull-Rom curve overshoots, and can turn back, past a
    short span that follows a long one (a flared lip on a long straight wall)."""
    pts = list(controls)
    for _ in range(24):
        spans = [math.dist(a, b) for a, b in zip(pts, pts[1:])]
        long = next((i for i, d in enumerate(spans)
                     if (i > 0 and d > 2 * spans[i - 1])
                     or (i + 1 < len(spans) and d > 2 * spans[i + 1])), None)
        if long is None:
            break
        mid = curve(pts, 2)[2 * long + 1]       # on the curve, so no flat spot
        pts.insert(long + 1, (mid.r, mid.z))
    return pts


def _tightest_bulge(pts: list[RZ]) -> float:
    """The smallest radius of a convex bend along `pts` (running up the outside), from
    each three neighbours' circumcircle; concave bends are not counted."""
    best = math.inf
    for a, b, c in zip(pts, pts[1:], pts[2:]):
        turn = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
        if turn <= 0:
            continue                # bending outward (concave seen from outside): no fold
        ab, bc, ca = math.dist(a, b), math.dist(b, c), math.dist(c, a)
        best = min(best, ab * bc * ca / (2 * turn))
    return best


def _offset(pts: list[RZ], thick: list[float]) -> list[RZ]:
    """Each point of the wall moved inward by its thickness, square to the wall there, less those
    that a hollow narrower than the wall is thick would fold back: the inside runs straight past it."""
    out = []
    for i, (p, t) in enumerate(zip(pts, thick)):
        a, b = pts[max(0, i - 1)], pts[min(len(pts) - 1, i + 1)]
        dr, dz = b[0] - a[0], b[1] - a[1]
        n = math.hypot(dr, dz)
        q = (p[0] - dz / n * t, p[1] + dr / n * t)
        around = pts[max(0, i - 5):i + 6]
        near = min(from_segment(q, *s) for s in zip(around, around[1:]))
        if near >= 0.985 * t and (not out or q[1] > out[-1][1] + LEAST_ROW / 2):
            out.append(q)
        elif i == len(pts) - 1:         # the rim's always stays
            out = [o for o in out if o[1] < q[1] - LEAST_ROW / 2] + [q]
    return out


def radius_at(pts, z: float) -> float:
    """The radius of polyline `pts` (running up) at height `z`, extended at its ends."""
    for a, b in zip(pts, pts[1:]):
        if a[1] <= z <= b[1] and b[1] > a[1]:
            return a[0] + (b[0] - a[0]) * (z - a[1]) / (b[1] - a[1])
    a, b = (pts[0], pts[1]) if z < pts[0][1] else (pts[-2], pts[-1])
    return a[0] + (b[0] - a[0]) * (z - a[1]) / (b[1] - a[1]) if b[1] != a[1] else a[0]


# ---------- a goblet -------------------------------------------------------

def _stemmed(v: Variants, spec: VesselSpec, scale: float, t: float
             ) -> tuple[float, float, _Foot, list[RZ], float]:
    """A goblet's height and rim radius, its foot and stem up to the bowl, the bowl's outer
    wall, and the height the floor's thickness counts from."""
    seeded, form, bowl = seeded_by(spec), FORMS[v.form], BOWLS[v.wall]
    rim_d = seeded("rim diameter").draw(bowl.rim_diameter)
    height = seeded("height").draw(form.height)
    height = scale * min(max(height, rim_d * bowl.aspect[0]), rim_d * bowl.aspect[1])
    rim_r = scale * rim_d / 2
    foot = seeded("foot")
    foot_r = rim_r * foot.draw(bowl.foot)
    edge, dome = foot.draw((0.0016, 0.0026)), foot.draw((0.003, 0.009))
    stem_r = seeded("stem").draw((0.0041, 0.005))
    shape = seeded("wall curve")
    bowl_z = height * (1 - shape.draw(bowl.share))
    wide = rim_r * shape.draw(bowl.widest)
    low, high = edge + dome + 0.022, bowl_z - 0.02     # the stem's even part
    middle: list[RZ] = [(stem_r * 0.94, (low + high) / 2)]
    if v.stem == "baluster":        # swelling as it rises, drawn in under the bowl
        swell = seeded("baluster")
        out, at = stem_r * swell.draw((1.45, 1.8)), swell.draw((0.66, 0.78))
        middle = [(stem_r * 1.08, low + (high - low) * 0.32), (out, low + (high - low) * at)]
    elif v.stem in ("knop", "collar"):
        knop = seeded("knop")
        at, out, tall = knop.draw((0.4, 0.62)), stem_r * knop.draw((1.6, 2.2)), knop.draw((0.0045, 0.007))
        tall = min(tall, (high - low) / 4.6)        # a short stem has a flatter one
        if v.stem == "collar":      # a flatter, wider one close under the bowl
            at, out, tall = 0.88, stem_r * 2.3, min(tall, 0.0042)
        z = low + 2 * tall + (high - low - 4 * tall) * at
        middle = [(stem_r, z - 2 * tall), (stem_r * 1.12, z - 1.15 * tall), (out, z),
                  (stem_r * 1.12, z + 1.15 * tall), (stem_r, z + 2 * tall)]
    up = lambda f: bowl_z + (height - bowl_z) * f       # noqa: E731
    controls = [(foot_r - 0.0012, edge + 0.0003), (foot_r * 0.62, edge + dome * 0.3),
                (max(foot_r * 0.3, stem_r * 2.0), edge + dome * 0.75), (stem_r * 1.45, edge + dome + 0.004),
                (stem_r * 1.08, edge + dome + 0.012), (stem_r, low), *middle, (stem_r, high),
                (stem_r * 1.22, bowl_z - 0.011), (stem_r * 1.8, bowl_z - 0.0032)]
    start = controls[-1]
    controls += [(wide * r, up(f)) for r, f in bowl.curve]
    if v.wall in ("tulip", "balloon"):      # it draws in to the rim along an even curve
        controls.append((rim_r + (wide - rim_r) * 0.62, up(0.74)))
    controls.append((rim_r, height))
    controls = _even(controls)
    line = curve(controls, CURVE_SPAN)
    split = controls.index(start) * CURVE_SPAN
    under = (Point(0.0, 0.0), Point(foot_r, 0.0, round=0.0007), Point(foot_r, edge, round=0.0007),
             *_thinned(line[1:split + 1])[:-1])
    wall = [(p.r, p.z) for p in _thinned(line[split:])]
    top = wall[-1][1] - 0.0022                  # room for the rim's round
    wall = [*(p for p in wall[:-1] if p[1] < top), wall[-1]]
    return height, rim_r, _Foot(under, wall[0], bowl_z, foot_r, 0.0), wall, bowl_z


def _thinned(points: Sequence[Point]) -> list[Point]:
    """`points` less those a straight run between two others passes within THIN of."""
    first, last = points[0], points[-1]
    if len(points) < 3:
        return list(points)
    far, k = max((from_segment((p.r, p.z), (first.r, first.z), (last.r, last.z)), i)
                 for i, p in enumerate(points[1:-1], 1))
    if far <= THIN:
        return [first, last]
    return [*_thinned(points[:k + 1])[:-1], *_thinned(points[k:])]


# ---------- measures -------------------------------------------------------

def capacity(profile: Profile) -> float:
    """Brim-full volume in m³: the outer envelope up to the top of the rim, less the
    solid."""
    pts = [(p.r, p.z) for p in profile.outline]
    envelope = pts[:profile.top + 1] + [(0.0, pts[profile.top][1])]
    total = sum((r0 * z1 - r1 * z0) * (r0 + r1)
                for (r0, z0), (r1, z1) in zip(envelope, envelope[1:] + envelope[:1]))
    return 2 * math.pi * total / 6 - solid_volume(profile)
