"""Vessel plan: turns a VesselSpec into the vessel's profile, handle, saucer and sidecar.
Pure Python, no bpy.

Conventions: metres, Z up, the vessel stands on z = 0 on its axis. The revolve's seam
faces +Y (the back), so the handle is on +X; the front (-Y) is the face a print would
be on. With a saucer, the saucer stands on z = 0 and the cup on the saucer, at
`rest_height`.

Order of work in plan_vessel:
  form, material and structure (seeded choices) -> dimensions -> the body's profile:
  foot, wall, rim, inner wall and floor -> the handle's path -> the saucer ->
  colours -> sidecar.

Every part and every choice draws from a stream of its own (`core.streams`), so changing
how one draws leaves the others alone, and `color_seed` changes colours only.
"""
import math
from dataclasses import asdict, dataclass, replace

from core.mesh import FULL, Detail, Mesh, ellipse, sweep, triangles as count
from core.streams import Stream, Streams, streams

from .kinds import FORMS, MATERIALS, Form
from .path import bezier, resample, rounded_path
from .profile import Point, Profile, curve, solid, solid_volume
from .spec import VesselSpec

PLAN_VERSION: int = 1
HANDLE_SIDES: int = 12              # around the handle's section
HANDLE_SPACING: float = 0.0025      # between the handle's rings, m
HANDLE_FLARE: float = 0.3           # the handle's section widens by this share into the wall
SAUCER_CLEARANCE: float = 0.003     # the least gap between a handle and the saucer under it
SHRINK: tuple[float, ...] = (1.0, 0.9, 0.8, 0.7, 0.6, 0.5)   # handle sizes tried, largest first
SAUCER_DISH: float = 0.024         # the least run of a saucer's dish, flat to rim, m
BELLY_WALLS: float = 2.0            # a convex wall curves no tighter than this many walls
CURVE_SPAN: int = 5                 # points per span of a curved wall
ZONES: tuple[str, ...] = ("outer", "inner", "rim", "foot")   # what the colours paint

RZ = tuple[float, float]


@dataclass(frozen=True)
class Variants:
    """The structure the seed chose: what tells two cups apart before their sizes."""
    form: str
    material: str
    wall: str           # the wall's shape (kinds.WALLS)
    foot: str           # flat | ring | pedestal | stem
    rim: str            # plain | rolled | flared
    handle: str         # none | ear | d | loop | angular
    saucer: bool
    stem: str | None    # a goblet's stem: plain | knop
    colors: str         # the colour scheme: solid | two_tone | rim_band | bare_foot


@dataclass(frozen=True)
class Dims:
    height: float           # the cup's, saucer not included
    rim_diameter: float     # outer
    max_diameter: float     # the body's widest, handle not included
    resting_radius: float   # the radius of the ring or disc it stands on
    width: float            # along X, the handle included
    wall: float
    rim_thickness: float
    floor_z: float          # the inner floor's height above the cup's underside


@dataclass(frozen=True)
class Handle:
    path: tuple[RZ, ...]    # (x, z) at y = 0, the centre line
    top_z: float            # where the handle meets the wall
    bottom_z: float
    reach: float            # its outermost x
    section: tuple[float, float]    # thickness in the path's plane, width along Y
    squareness: float       # of the section: 2 an ellipse, more a rounded rectangle
    flare_length: float     # how far from each end the section widens

    def mesh(self, detail: Detail = FULL) -> Mesh:
        """The handle's solid, made on demand (planning needs only the path). Within
        `flare_length` of either end the section grows, ever faster, to (1 + HANDLE_FLARE) times
        at the end: it spreads into the body like a trumpet's bell, as a moulded one does."""
        walk = [0.0]
        for p, q in zip(self.path, self.path[1:]):
            walk.append(walk[-1] + math.dist(p, q))
        near = [max(0.0, 1.0 - min(w, walk[-1] - w) / self.flare_length) for w in walk]
        section = ellipse(self.section[0] / 2, self.section[1] / 2, HANDLE_SIDES, detail,
                          self.squareness)
        return sweep([(x, 0.0, z) for x, z in self.path], [(-u, v) for u, v in section],
                     [(0.0, 1.0, 0.0)] * len(walk), "outer", grow=[1.0 + HANDLE_FLARE * t * t for t in near])


@dataclass(frozen=True)
class Saucer:
    profile: Profile
    zones: tuple[str, ...]
    diameter: float
    height: float
    well_radius: float      # of the flat the cup stands on
    rest_height: float      # the flat's height: where the cup's underside sits


@dataclass(frozen=True)
class Plan:
    spec: VesselSpec
    variants: Variants
    dims: Dims
    profile: Profile
    zones: tuple[str, ...]          # per outline segment: what colour its faces take
    handle: Handle | None
    saucer: Saucer | None
    colors: dict[str, str]          # zone -> hex
    capacity_ml: float              # brim-full, from the inner profile
    rest_height: float              # the cup's underside above z = 0 (0 without a saucer)


# ---------- seeded choices -------------------------------------------------

def _seeded(spec: VesselSpec) -> Streams:
    return streams("vessels", spec.kind, spec.seed)


def _paint(spec: VesselSpec) -> Streams:
    """The streams of the colours, which `color_seed` picks alone."""
    return streams("vessels", spec.kind,
                   spec.seed if spec.color_seed is None else spec.color_seed)


def pick_variants(spec: VesselSpec) -> Variants:
    """The seed's structure. Forcing one choice (`--material`, `--handle`, `--saucer`)
    changes that part and nothing else."""
    seeded = _seeded(spec)
    form_name = seeded("form").pick(spec.forms())
    form = FORMS[form_name]
    material = spec.material or seeded("material").pick(
        {m: odds for m, (odds, _) in form.materials.items()})
    wall = seeded("wall shape").pick(form.walls)
    rim = seeded("rim shape").pick(form.rims)
    if wall == "tulip" and rim == "flared":
        rim = "plain"               # a tulip's wall already flares at the rim
    return Variants(
        form_name, material, wall, seeded("foot shape").pick(form.feet), rim,
        handle=spec.handle or seeded("handle shape").pick(form.handles),
        saucer=seeded("has a saucer").chance(form.saucer) if spec.saucer is None else spec.saucer,
        stem=seeded("stem shape").pick(form.stems) if form.stems else None,
        colors=_paint(spec)("colour scheme").pick({
            "ceramic": {"solid": 4, "two_tone": 3, "rim_band": 1.5, "bare_foot": 2},
            "glass": {"solid": 10, "rim_band": 1},
            "metal": {"solid": 1},
            "plastic": {"solid": 7, "two_tone": 3},
        }[material]))


def pick_colors(spec: VesselSpec, v: Variants) -> dict[str, str]:
    paint = _paint(spec)
    outer = paint("outside colour").pick(dict(MATERIALS[v.material].palette))
    colors = {"outer": outer, "inner": outer, "rim": outer, "foot": outer}
    if v.colors == "two_tone":
        colors["inner"] = paint("inside colour").pick(("#f4f2ec", "#ece4d2", "#f2f2ee"))
        if colors["inner"] == outer:
            colors["inner"] = "#1d1d1f"
        colors["rim"] = colors["inner"]
    elif v.colors == "rim_band":
        colors["rim"] = paint("rim colour").pick(("#1d1d1f", "#26354f", "#b8573a", "#c9a45c"))
        if colors["rim"] == outer:
            colors["rim"] = "#f4f2ec"
    elif v.colors == "bare_foot":
        colors["foot"] = paint("clay colour").pick(("#c8b49a", "#a88b6c", "#d8cbb5", "#8a6f57"))
    return colors


# ---------- the body's profile ---------------------------------------------

@dataclass(frozen=True)
class _Body:
    profile: Profile
    wall: tuple[RZ, ...]        # the outer wall's polyline, foot to rim (for the handle)
    height: float
    rim_radius: float
    resting_radius: float
    base_top: float             # top of the foot: the floor's thickness counts from here
    floor_z: float
    rim_thickness: float
    wall_thickness: float
    scale: float                # applied to the drawn height and rim


def _foot(v: Variants, seeded: Streams, height: float, base_r: float, rim_r: float
          ) -> tuple[list[Point], RZ, float, float, float]:
    """The outer points before the wall, the wall's first point, the top of the foot,
    the radius the vessel stands on, and the base corner's round."""
    mat = MATERIALS[v.material]
    foot = seeded("foot")
    base_round = foot.draw(mat.base_round)
    if v.foot == "flat":
        return [Point(0.0, 0.0)], (base_r, 0.0), 0.0, base_r, base_round
    if v.foot == "ring":
        recess, width = foot.draw((0.0015, 0.003)), foot.draw((0.004, 0.007))
        inner_r = base_r - width
        pts = [Point(0.0, recess), Point(inner_r, recess, round=0.0008),
               Point(inner_r + 0.0012, 0.0, round=0.0006)]
        return pts, (base_r, 0.0), recess, base_r, min(base_round, width / 3)
    if v.foot == "pedestal":
        recess, foot_h = foot.draw((0.0015, 0.0025)), foot.draw((0.004, 0.008))
        width, lean = foot.draw((0.0035, 0.005)), foot.draw((0.0005, 0.0025))
        foot_r = base_r + lean
        pts = [Point(0.0, recess), Point(foot_r - width, recess, round=0.0008),
               Point(foot_r - width + 0.0012, 0.0, round=0.0006),
               Point(foot_r, 0.0, round=0.0008)]
        return pts, (base_r, foot_h), foot_h, foot_r, 0.0025
    # stem: a goblet's foot disc, stem and the bowl's start
    stem_r = seeded("stem").draw((0.0035, 0.0055))
    foot_r = max(rim_r * foot.draw((0.85, 1.05)), 0.03)    # a wine glass: about the bowl's
    edge, dome = foot.draw((0.0025, 0.004)), foot.draw((0.004, 0.012))
    bowl_z = height - _bowl_height(v, height, seeded("bowl height"))
    pts = [Point(0.0, 0.0), Point(foot_r, 0.0, round=0.0008),
           Point(foot_r - 0.0006, edge, round=0.0008),
           Point(stem_r * 1.6, edge + dome, round=0.006)]
    stem_lo, stem_hi = edge + dome + 0.004, bowl_z
    if v.stem == "knop":
        knop = seeded("knop")
        mid = stem_lo + (stem_hi - stem_lo) * knop.draw((0.35, 0.6))
        knop_r, knop_h = stem_r * knop.draw((1.6, 2.2)), knop.draw((0.004, 0.007))
        pts += [Point(stem_r, stem_lo, round=0.004)]
        pts += [replace(p, smooth=True) for p in curve(
            ((stem_r, mid - knop_h * 2), (knop_r, mid), (stem_r, mid + knop_h * 2)), 4)]
    else:
        pts.append(Point(stem_r, stem_lo, round=0.004))
    return pts, (stem_r, bowl_z), bowl_z, foot_r, 0.006


def _bowl_height(v: Variants, height: float, bowl: Stream) -> float:
    share = {"u": (0.42, 0.52), "tulip": (0.45, 0.55), "flute": (0.55, 0.65),
             "coupe": (0.25, 0.33)}[v.wall]
    return height * bowl.draw(share)


def _wall_controls(v: Variants, start: RZ, height: float, rim_r: float,
                   bend: Stream) -> list[RZ]:
    """Control points of the outer wall's curve, from its foot to the rim."""
    r0, z0 = start
    h = height - z0
    at = lambda f: z0 + h * f   # noqa: E731
    w = v.wall
    if w in ("straight", "tapered", "wide_base"):
        return [start, (rim_r, height)]
    if w == "bowl":     # convex, rounding into the foot: a teacup
        return [start, (r0 + (rim_r - r0) * bend.draw((0.65, 0.8)), at(0.4)), (rim_r, height)]
    if w == "flared":
        return [start, (r0 + (rim_r - r0) * bend.draw((0.15, 0.3)), at(0.5)), (rim_r, height)]
    if w == "bellied":
        belly = max(r0, rim_r) * bend.draw((1.06, 1.14))
        return [start, (belly, at(bend.draw((0.4, 0.55)))), (rim_r, height)]
    if w == "tulip":
        belly = rim_r * bend.draw((1.04, 1.1))
        neck = rim_r * bend.draw((0.9, 0.95))
        return [start, (belly, at(0.35)), (neck, at(0.75)), (rim_r, height)]
    # goblet bowls, rising from the stem
    if w == "u":
        return [start, (rim_r * 0.75, at(0.12)), (rim_r * bend.draw((1.0, 1.06)), at(0.5)),
                (rim_r, height)]
    if w == "flute":
        return [start, (rim_r * 0.6, at(0.1)), (rim_r * 0.95, at(0.45)), (rim_r, height)]
    return [start, (rim_r * 0.62, at(0.18)), (rim_r * 0.93, at(0.6)), (rim_r, height)]  # coupe


def _bounded_wall(controls: list[RZ], t: float) -> tuple[Point, ...]:
    """The wall's curve through `controls`, its bulges eased toward the straight line
    from foot to rim until no convex bend is tighter than BELLY_WALLS walls: a wall
    thicker than its bend would fold its inside back on itself, as no mould allows."""
    if len(controls) == 2:
        return curve(controls, 1)
    controls = _even(controls)
    (r0, z0), (r1, z1) = controls[0], controls[-1]
    straight = [(r0 + (r1 - r0) * (z - z0) / (z1 - z0), z) for _, z in controls]
    for k in range(9):
        keep = 1.0 - k / 8          # the share of each bulge kept
        eased = [(sr + (r - sr) * keep, z) for (r, z), (sr, _) in zip(controls, straight)]
        wall = curve(eased, CURVE_SPAN)
        if _tightest_bulge([(p.r, p.z) for p in wall]) >= BELLY_WALLS * t:
            return wall
    return wall


def _even(controls: list[RZ]) -> list[RZ]:
    """`controls` with any span more than twice as long as a neighbour split at the
    curve's own middle of it: a Catmull-Rom curve overshoots, and can turn back, past a
    short span that follows a long one (a flared lip on a long straight wall)."""
    pts = list(controls)
    for _ in range(8):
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
        turn = _cross2((b[0] - a[0], b[1] - a[1]), (c[0] - b[0], c[1] - b[1]))
        if turn <= 0:
            continue                # bending outward (concave seen from outside): no fold
        ab, bc, ca = math.dist(a, b), math.dist(b, c), math.dist(c, a)
        best = min(best, ab * bc * ca / (2 * turn))
    return best


def _cross2(u: RZ, v: RZ) -> float:
    return u[0] * v[1] - u[1] * v[0]


def _offset(pts: list[RZ], t: float) -> list[RZ]:
    """Each point of the wall moved `t` inward, square to the wall there."""
    out = []
    for i, p in enumerate(pts):
        a, b = pts[max(0, i - 1)], pts[min(len(pts) - 1, i + 1)]
        dr, dz = b[0] - a[0], b[1] - a[1]
        n = math.hypot(dr, dz)
        out.append((p[0] - dz / n * t, p[1] + dr / n * t))
    return out


def radius_at(pts: list[RZ], z: float) -> float:
    """The radius of polyline `pts` (running up) at height `z`, extended at its ends."""
    for a, b in zip(pts, pts[1:]):
        if a[1] <= z <= b[1] and b[1] > a[1]:
            return a[0] + (b[0] - a[0]) * (z - a[1]) / (b[1] - a[1])
    a, b = (pts[0], pts[1]) if z < pts[0][1] else (pts[-2], pts[-1])
    return a[0] + (b[0] - a[0]) * (z - a[1]) / (b[1] - a[1]) if b[1] != a[1] else a[0]


def plan_body(v: Variants, form: Form, spec: VesselSpec, scale: float = 1.0) -> _Body:
    """The body's profile. `scale` multiplies the drawn height and rim (plan_vessel
    uses it to bring the capacity into the form's range); every draw is the same."""
    seeded = _seeded(spec)
    mat = MATERIALS[v.material]
    height = seeded("height").draw(form.height)
    rim_d = seeded("rim diameter").draw(form.rim_diameter)
    rim_d = scale * min(max(rim_d, height / form.aspect[1]), height / form.aspect[0])
    height *= scale
    rim_r = rim_d / 2
    ratio = {"straight": (0.97, 1.0), "wide_base": (1.05, 1.14)}.get(v.wall, form.base_ratio)
    base_r = rim_r * seeded("base diameter").draw(ratio)
    t = seeded("wall thickness").draw(form.materials[v.material][1])
    t_rim = max(mat.min_rim, t * mat.rim_taper)

    prefix, start, base_top, resting_r, base_round = _foot(v, seeded, height, base_r, rim_r)
    floor = seeded("floor")
    floor_z = base_top + floor.draw(form.floor)

    rim_top = height
    if v.rim == "rolled":
        bead = max(t * seeded("rolled rim").draw((0.7, 0.95)), 0.0011)
        height = rim_top - 2.6 * bead           # where the wall meets the bead
    controls = _wall_controls(v, start, height, rim_r, seeded("wall curve"))
    if v.rim == "flared":
        lips = seeded("flared rim")
        lip = min((rim_top - start[1]) * lips.draw((0.12, 0.2)),
                  0.6 * (rim_top - controls[-2][1]))
        flare = rim_r * lips.draw((0.03, 0.06))
        controls = controls[:-1] + [(controls[-1][0], rim_top - lip), (rim_r + flare, rim_top)]
        rim_r += flare
    wall = _bounded_wall(controls, t)
    wall_rz = [(p.r, p.z) for p in wall]

    outer = [*prefix, replace(wall[0], round=base_round, smooth=False), *wall[1:-1]]
    if v.rim == "rolled":
        centre = (rim_r - t + bead, rim_top - bead)
        arc = [(centre[0] + bead * math.cos(math.radians(a)),
                centre[1] + bead * math.sin(math.radians(a))) for a in range(-90, 181, 18)]
        outer += [Point(*wall_rz[-1]), *(Point(r, z, smooth=True) for r, z in arc[:11])]
        inner = [Point(r, z, smooth=True) for r, z in arc[11:]]
        inner_top = arc[-1][1] - 0.5 * t
        t_rim = 2 * bead
        out_r = centre[0] + bead
    else:
        rnd = t_rim * 0.45
        outer.append(Point(rim_r, rim_top, round=rnd))
        rim_in = _offset(wall_rz, t_rim)[-1]       # square to the wall at the rim
        inner = [Point(*rim_in, round=rnd)]
        inner_top = rim_in[1] - 1.5 * t_rim       # past the rim's round, scaled by the wall
        out_r = rim_r
    offs = _offset(wall_rz, t)
    chain = [p for p in reversed(offs) if floor_z < p[1] < inner_top]
    floor_r = radius_at(offs, floor_z)
    inner += [Point(r, z, smooth=True) for r, z in chain]
    inner += [Point(floor_r, floor_z, round=floor.draw(mat.floor_round)), Point(0.0, floor_z)]
    profile = Profile(outer=tuple(outer), inner=tuple(inner))
    return _Body(profile, tuple(wall_rz), rim_top, out_r, resting_r, base_top, floor_z,
                 t_rim, t, scale)


def zones_of(profile: Profile, height: float, band: float, foot_top: float) -> tuple[str, ...]:
    """Per outline segment, the zone its faces are painted as: the rim band (the top
    `band` metres), the foot (the outer underside up to `foot_top`), outer or inner."""
    pts = profile.outline
    top = max(range(len(pts)), key=lambda i: (pts[i].z, -i))
    out = []
    for k in range(len(pts) - 1):
        a, b = pts[k], pts[k + 1]
        if min(a.z, b.z) >= height - band:
            out.append("rim")
        elif k < top and max(a.z, b.z) <= foot_top + 0.0005:
            out.append("foot")
        else:
            out.append("outer" if k < top else "inner")
    return tuple(out)


def capacity(profile: Profile) -> float:
    """Brim-full volume in m³: the outer envelope up to the top of the rim, less the
    solid."""
    pts = [(p.r, p.z) for p in profile.outline]
    top = max(range(len(pts)), key=lambda i: (pts[i][1], -i))
    envelope = pts[:top + 1] + [(0.0, pts[top][1])]
    return _pappus(envelope) - solid_volume(profile)


def _pappus(pts: list[RZ]) -> float:
    total = 0.0
    for (r0, z0), (r1, z1) in zip(pts, pts[1:] + pts[:1]):
        total += (r0 * z1 - r1 * z0) * (r0 + r1)
    return 2 * math.pi * total / 6


# ---------- the handle -----------------------------------------------------

def _surface(wall: tuple[RZ, ...], z: float) -> tuple[RZ, RZ]:
    """The outer wall's point at height z and its outward unit normal there."""
    for a, b in zip(wall, wall[1:]):
        if a[1] <= z <= b[1] and b[1] > a[1]:
            break
    f = (z - a[1]) / (b[1] - a[1]) if b[1] > a[1] else 0.0
    dr, dz = b[0] - a[0], b[1] - a[1]
    n = math.hypot(dr, dz)
    return (a[0] + dr * f, z), (dz / n, -dr / n)


def plan_handle(v: Variants, form: Form, body: _Body, spec: VesselSpec,
                lowest: float = 0.0, shrink: float = 1.0) -> Handle | None:
    """The handle's path on +X, its bottom attachment at or above `lowest`, its size
    times `shrink` (plan_vessel shrinks it to fit above a saucer)."""
    if v.handle == "none":
        return None
    grip = _seeded(spec)("handle")
    s, mat = form.handle_scale * shrink, MATERIALS[v.material]
    a = grip.draw((0.004, 0.0052)) * max(form.handle_scale, 0.62) * mat.handle_section \
        * (0.5 + 0.5 * shrink)
    b = a * grip.draw((1.25, 1.6))
    reach = grip.draw((0.024, 0.032)) * s + a
    wall = body.wall
    top = wall[-1][1] - max(0.18 * (wall[-1][1] - wall[0][1]), 1.6 * a + 0.002)
    bottom_min = max(lowest, wall[0][1] + 2.2 * a + 0.004, body.floor_z * 0.5)
    if v.handle == "loop":
        rho = grip.draw((0.42, 0.55)) * (reach - a)
        bottom = top - 2.0 * rho
    else:
        bottom = body.height * grip.draw((0.2, 0.32))
    bottom = max(bottom, bottom_min)
    if bottom > top - 2.5 * a - 0.006:
        bottom = top - 2.5 * a - 0.006
    depth = body.wall_thickness * 0.5
    ends = []
    for z in (top, bottom):
        p, n = _surface(wall, z)
        ends.append((p, n))
    (pt, nt), (pb, nb) = ends
    far = max(pt[0], pb[0]) + reach
    span = top - bottom
    start = (pt[0] - nt[0] * depth, pt[1] - nt[1] * depth)
    end = (pb[0] - nb[0] * depth, pb[1] - nb[1] * depth)
    out = lambda p, n, d: (p[0] + n[0] * d, p[1] + n[1] * d)   # noqa: E731
    if v.handle in ("d", "angular"):
        # each arm leaves the wall square to it, then runs level out to the bar
        lt, lb = out(pt, nt, 1.5 * a), out(pb, nb, 1.5 * a)
        kt, kb = (far, lt[1]), (far, lb[1])
        if v.handle == "angular":
            kb = (kb[0] - reach * grip.draw((0.15, 0.3)), kb[1])
            radius = max(1.4 * a, 0.14 * reach)
        else:
            radius = max(1.4 * a, min(0.45 * reach, 0.3 * span))
        path = rounded_path([start, lt, kt, kb, lb, end], [a, radius, radius, a])
    else:
        # two cubic Beziers meeting at the outermost point, where the handle runs
        # straight down; each leaves the wall square to it
        if v.handle == "loop":      # a ring for one finger
            mid_z, k_top, k_bottom = (top + bottom) / 2, 0.9, 0.9
        else:                       # ear: widest high up, narrowing to the bottom
            mid_z = top - span * grip.draw((0.3, 0.42))
            k_top, k_bottom = 0.75, 0.5
        mid = (far, mid_z)
        first = bezier(pt, out(pt, nt, k_top * (far - pt[0])),
                            (far, mid_z + 0.55 * (top - mid_z) + 0.2 * a), mid)
        second = bezier(mid, (far, mid_z - 0.55 * (mid_z - bottom) - 0.2 * a),
                             out(pb, nb, k_bottom * (far - pb[0])), pb)
        path = [start, *first, *second[1:], end]
    path = resample(path, HANDLE_SPACING * max(s, 0.6))
    square = 3.5 if v.handle == "angular" else 2.0
    return Handle(tuple(path), round(top, 6), round(bottom, 6),
                  max(p[0] for p in path) + a, (2 * a, 2 * b), square, depth + 2.5 * a)


# ---------- the saucer -----------------------------------------------------

def plan_saucer(form: Form, body: _Body, spec: VesselSpec, v: Variants) -> Saucer:
    dish = _seeded(spec)("saucer")
    radius = dish.draw(form.saucer_diameter) / 2
    height = dish.draw((0.013, 0.02))
    t = dish.draw((0.0035, 0.0048))
    flat = body.resting_radius + dish.draw((0.004, 0.008))
    radius = max(radius, flat + SAUCER_DISH)    # a wide foot gets a wider saucer
    lift = dish.draw((0.25, 0.45))     # how far up the dish has risen by halfway out
    outer = (Point(0.0, 0.0), Point(flat, 0.0, round=0.004),
             *curve(((flat + 0.004, 0.0004), (flat + (radius - flat) * 0.55, height * lift),
                     (radius, height)), 4)[1:-1],
             Point(radius, height, round=t * 0.45))
    profile = Profile(outer=outer, wall=t)
    band = 0.004 if v.colors == "rim_band" else 0.0     # a saucer matches the cup's outside
    zones = tuple("outer" if z == "inner" else z for z in zones_of(profile, height, band, -1.0))
    return Saucer(profile, zones, 2 * radius, height, flat, t)


def surface_height(profile: Profile, r: float) -> float:
    """The height of a revolved profile's top surface (the inner side) at radius r."""
    pts = profile.outline
    top = max(range(len(pts)), key=lambda i: (pts[i].z, -i))
    inner = [(p.r, p.z) for p in pts[top:]]
    best = 0.0
    for p, q in zip(inner, inner[1:]):
        lo, hi = min(p[0], q[0]), max(p[0], q[0])
        if lo <= r <= hi and hi > lo:
            best = max(best, p[1] + (q[1] - p[1]) * (r - p[0]) / (q[0] - p[0]))
    return best


# ---------- the whole plan -------------------------------------------------

def clearance(handle: Handle, saucer: Saucer) -> float:
    """The least gap between the handle's underside and the saucer's top below it."""
    return min(saucer.rest_height + z - handle.section[0] / 2
               - surface_height(saucer.profile, x) for x, z in handle.path)


def _fit_above(v: Variants, form: Form, body: _Body, spec: VesselSpec,
               saucer: Saucer) -> Handle:
    """The largest handle of the seed's shape that clears the saucer by
    SAUCER_CLEARANCE: its bottom raised first, then the handle shrunk (SHRINK)."""
    for shrink in SHRINK:
        lowest = 0.0
        for _ in range(6):
            handle = plan_handle(v, form, body, spec, lowest, shrink)
            gap = clearance(handle, saucer)
            if gap >= SAUCER_CLEARANCE:
                return handle
            if handle.bottom_z < lowest - 1e-6:     # capped below the top: shrink instead
                break
            lowest = handle.bottom_z + SAUCER_CLEARANCE - gap + 1e-4
    raise ValueError(f"no {v.handle} handle fits above the saucer (spec {spec})")


def plan_vessel(spec: VesselSpec) -> Plan:
    v = pick_variants(spec)
    form = FORMS[v.form]
    body = plan_body(v, form, spec)
    lo, hi = form.capacity
    for _ in range(3):      # sized so it holds what a real one of its form holds
        ml = capacity(body.profile) * 1e6
        if lo <= ml <= hi:
            break
        target = min(max(ml, lo * 1.04), hi * 0.96)
        body = plan_body(v, form, spec, body.scale * (target / ml) ** (1 / 3))
    saucer = plan_saucer(form, body, spec, v) if v.saucer else None
    rest = saucer.rest_height if saucer else 0.0
    handle = plan_handle(v, form, body, spec)
    if handle and saucer:
        handle = _fit_above(v, form, body, spec, saucer)
    band = _paint(spec)("rim band").draw((0.003, 0.007)) \
        if v.colors == "rim_band" else min(0.0015, body.rim_thickness)
    zones = zones_of(body.profile, body.height, band, body.base_top if v.foot != "stem" else 0.0)
    outline = body.profile.outline
    max_r = max(p.r for p in outline)
    dims = Dims(
        height=body.height, rim_diameter=2 * body.rim_radius, max_diameter=2 * max_r,
        resting_radius=body.resting_radius,
        width=(max_r + handle.reach) if handle else 2 * max_r,
        wall=body.wall_thickness, rim_thickness=body.rim_thickness, floor_z=body.floor_z)
    return Plan(spec, v, dims, body.profile, zones, handle, saucer, pick_colors(spec, v),
                capacity(body.profile) * 1e6, rest)


def triangles(plan: Plan) -> int:
    """The plan's triangles before the boolean join: the body, the handle and the saucer. The
    join trims the handle's ends and adds a few at the seam."""
    return sum(map(count, (solid(plan.profile), *([plan.handle.mesh()] if plan.handle else []),
                           *([solid(plan.saucer.profile)] if plan.saucer else []))))


# ---------- sidecar --------------------------------------------------------

def plan_to_dict(plan: Plan) -> dict:
    """Plain-data summary of a vessel for the engine and the texture program (JSON)."""
    def r(x):
        if isinstance(x, float):
            return round(x, 5)
        if isinstance(x, (tuple, list)):
            return [r(i) for i in x]
        return x

    v, h, s = plan.variants, plan.handle, plan.saucer
    parts = ["body"] + (["handle"] if h else []) + (["saucer"] if s else [])
    return {
        "version": PLAN_VERSION,
        "family": "vessels",
        "spec": asdict(plan.spec),
        "kind": plan.spec.kind,
        "form": v.form,
        "variants": asdict(v),
        "material": v.material,
        "parts": parts,
        "dimensions": {k: r(x) for k, x in asdict(plan.dims).items()},
        "capacity_ml": round(plan.capacity_ml, 1),
        "resting_radius": r(plan.dims.resting_radius),
        "rest_height": r(plan.rest_height),
        "handle": None if h is None else {
            "side": "+x", "style": v.handle, "top_z": r(h.top_z), "bottom_z": r(h.bottom_z),
            "reach": r(h.reach), "section": r(h.section)},
        "saucer": None if s is None else {
            "diameter": r(s.diameter), "height": r(s.height), "well_radius": r(s.well_radius),
            "rest_height": r(s.rest_height)},
        "colors": dict(plan.colors),
    }

