"""A cup's plan: turns a VesselSpec into the cup's profile, handle, saucer and sidecar.
Pure Python, no bpy.

Conventions: metres, Z up, the vessel stands on z = 0 on its axis. The revolve's seam
faces +Y (the back), so the handle is on +X; the front (-Y) is the face a print would
be on. With a saucer, the saucer stands on z = 0 and the cup on the saucer, at
`rest_height`.

Order of work in plan_vessel:
  form, material and structure, the seeded choices (structure.py) -> the body: foot, wall and
  what it carries, rim and inside (body.py, relief.py) -> the saucer -> the handle's path
  (handle.py) -> the body again, with the handle's rows; all of it again at another scale where
  that finished cup holds too much or too little -> colours -> sidecar.

Every part and every choice draws from a stream of its own (`core.streams`), so changing
how one draws leaves the others alone, and `color_seed` changes colours only.
"""
from dataclasses import asdict, dataclass, replace

from core.levels import detail_at
from core.mesh import FULL, Detail, Mesh
from core.mesh import triangles as count

from .body import Body, capacity, plan_body
from .coarser import coarser, rows_of
from .handle import SHRINK, Handle, Held, plan_handle
from .join import cup_mesh
from .kinds import FORMS, MATERIALS
from .profile import Line, Point, Profile, curve, solid
from .ratios import SPANS
from .relief import Cut
from .spec import VesselSpec
from .structure import Part, Variants, paint_of, pick_variants, seeded_by

PLAN_VERSION: int = 2
SAUCER_CLEARANCE: float = 0.003     # the least gap between a handle and the saucer under it
SAUCER_DISH: float = 0.024         # the least run of a saucer's dish, flat to rim, m
ZONES: tuple[str, ...] = ("outer", "inner", "rim", "foot")   # what the colours paint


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
    cut: Cut | None                 # what is taken out of the turned body's outside
    zones: tuple[str, ...]          # per outline segment: what colour its faces take
    handle: Handle | None
    saucer: Saucer | None
    colors: dict[str, str]          # zone -> hex
    capacity_ml: float              # brim-full, from the inner profile
    rest_height: float              # the cup's underside above z = 0 (0 without a saucer)

    def mesh(self, detail: Detail = FULL) -> Mesh:
        """The cup's solid, its handle joined to it, made on demand."""
        wall = min(self.dims.rim_thickness, self.dims.wall)
        return cup_mesh(self.profile, self.zones, self.cut, self.handle, wall, detail)

    def parts(self, level: int = 0) -> list[Part]:
        """The cup, and the saucer it stands on, at a level of detail."""
        d = self.dims
        cup = Part("Cup", self.mesh(detail_at(level, max(d.height, d.width))), self.variants.material, self.rest_height)
        if not self.saucer:
            return [cup]
        detail = detail_at(level, self.saucer.diameter)
        dish = solid(self.saucer.profile, self.saucer.zones, detail)
        dish, _ = coarser(dish, rows_of(self.saucer.profile), detail, self.saucer.profile.wall)
        return [cup, Part("Saucer", dish, self.variants.material)]


# ---------- colours --------------------------------------------------------

def pick_colors(spec: VesselSpec, v: Variants) -> dict[str, str]:
    paint = paint_of(spec)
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


def zones_of(profile: Profile, height: float, band: float, foot_top: float) -> tuple[str, ...]:
    """Per outline segment, the zone its faces are painted as: the rim band (the top
    `band` metres), the foot (the outer underside up to `foot_top`), outer or inner."""
    pts = profile.outline
    top = profile.top
    out = []
    for k in range(len(pts) - 1):
        a, b = pts[k], pts[k + 1]
        if min(a.z, b.z) >= height - band - 1e-7:
            out.append("rim")
        elif k < top and max(a.z, b.z) <= foot_top + 0.0005:
            out.append("foot")
        else:
            out.append("outer" if k < top else "inner")
    return tuple(out)


# ---------- the saucer -----------------------------------------------------

def plan_saucer(v: Variants, body: Body, spec: VesselSpec) -> Saucer:
    dish = seeded_by(spec)("saucer")
    least, most = (body.rim_radius * share for share in SPANS[v.form]["saucer / rim"])
    radius = min(max(dish.draw(FORMS[v.form].saucer_diameter) / 2, least), most)
    height = min(dish.draw((0.013, 0.02)), 0.33 * body.height)      # a low cup's is flatter
    t = dish.draw((0.0035, 0.0048))
    flat = body.foot_radius + dish.draw((0.004, 0.008))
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
    inner = [(p.r, p.z) for p in pts[profile.top:]]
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


def _held(v: Variants, body: Body) -> Held:
    form, mat = FORMS[v.form], MATERIALS[v.material]
    return Held(Line(body.wall), body.height, body.clear, body.rim_radius, form.handle_half, form.handle_past,
                SPANS[v.form].get("handle past the rim / rim", (0.0, 1.0)), form.opening, mat.handle_section)


def _fit_above(v: Variants, body: Body, spec: VesselSpec, saucer: Saucer) -> Handle:
    """The largest handle of the seed's shape that clears the saucer by
    SAUCER_CLEARANCE: its bottom raised first, then the handle shrunk (SHRINK)."""
    for shrink in SHRINK:
        lowest = 0.0
        for _ in range(6):
            handle = plan_handle(v.handle, _held(v, body), spec, lowest, shrink)
            gap = clearance(handle, saucer)
            if gap >= SAUCER_CLEARANCE:
                return handle
            if handle.bottom_z < lowest - 1e-6:     # capped below the top: shrink instead
                break
            lowest = handle.bottom_z + SAUCER_CLEARANCE - gap + 1e-4
    raise ValueError(f"no {v.handle} handle fits above the saucer (spec {spec})")


def _resized(v: Variants, body: Body, spare: float = 0.0) -> float | None:
    """The scale at which `body` holds what a real cup of its form holds, or None where it does by
    `spare` of its range's ends or more."""
    lo, hi = FORMS[v.form].capacity
    ml = capacity(body.profile) * 1e6
    if lo * (1 + spare) <= ml <= hi * (1 - spare):
        return None
    return body.scale * (min(max(ml, lo * 1.04), hi * 0.96) / ml) ** (1 / 3)


def _furnished(v: Variants, body: Body, spec: VesselSpec) -> tuple[Body, Handle | None, Saucer | None]:
    """`body` with its handle and saucer: planned again, with rows of points where the handle joins it."""
    saucer = plan_saucer(v, body, spec) if v.saucer else None
    if saucer and v.handle != "none":
        handle = _fit_above(v, body, spec, saucer)
    else:
        handle = plan_handle(v.handle, _held(v, body), spec)
    if handle:
        body = plan_body(v, spec, body.scale, tuple(z for ends in handle.joints() for z in ends))
        handle = replace(handle, wall=Line(body.wall))
    return body, handle, saucer


def plan_vessel(spec: VesselSpec) -> Plan:
    v = pick_variants(spec)
    bare = plan_body(v, spec)
    for _ in range(4):      # near its size first, so a handle is only fitted to a cup it suits
        scale = _resized(v, bare, spare=0.005)
        if scale is None:
            break
        bare = plan_body(v, spec, scale)
    body, handle, saucer = _furnished(v, bare, spec)
    for _ in range(4):      # then the finished cup, as a handle's rows move what it holds a little
        scale = _resized(v, body)
        if scale is None:
            break
        body, handle, saucer = _furnished(v, plan_body(v, spec, scale), spec)
    band = body.band if v.colors == "rim_band" else min(0.0015, body.rim_thickness)
    zones = zones_of(body.profile, body.height, band, body.base_top if v.foot != "stem" else 0.0)
    outline = body.profile.outline
    max_r = max(p.r for p in outline)
    dims = Dims(
        height=body.height, rim_diameter=2 * body.rim_radius, max_diameter=2 * max_r,
        resting_radius=max(p.r for p in outline if p.z < 1e-6),
        width=max_r + (handle.reach if handle else max_r),
        wall=body.wall_thickness, rim_thickness=body.rim_thickness, floor_z=body.floor_z)
    return Plan(spec, v, dims, body.profile, body.cut, zones, handle, saucer, pick_colors(spec, v),
                capacity(body.profile) * 1e6, saucer.rest_height if saucer else 0.0)


def triangles(plan: Plan) -> int:
    """What the built vessel has."""
    return count(plan.mesh()) + (count(solid(plan.saucer.profile)) if plan.saucer else 0)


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

