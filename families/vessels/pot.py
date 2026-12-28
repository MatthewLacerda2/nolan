"""The plan of a pot, a planter or a vase: turns a VesselSpec into its section, its handle, what is put on
it and under it, its opening, its colours and the sidecar. Pure Python, no bpy.

Metres, Z up, the pot stands on z = 0 on its axis, its front to -Y; a long one runs along X, and a handle is on +X. With a
saucer or a stand, that stands on z = 0 and the pot on it, at `rest_height`. Every part and every choice
draws from a stream of its own, and `color_seed` changes colours only.
"""
from dataclasses import asdict, dataclass, replace

from core.levels import detail_at
from core.mesh import FULL, Detail, Mesh, moved, triangles

from .footprint import ACROSS, Footprint, Waves, coarser_shell, points_across
from .handle import Handle, Held, plan_handle
from .join import joint_rows, joined_to
from .kinds import KINDS
from .pot_structure import PotVariants, form_of, made_of, pick_pot
from .pots import CLADDING, WAVES
from .profile import Line, Point, Profile
from .section import Section, held, plan_section, wave_end
from .spec import VesselSpec
from .structure import Part, paint_of, seeded_by
from .trim import CAP, Block, Joinery, Leg, Stand, cladding, feet, joined, plan_joinery, plan_stand, plinth

POT_VERSION: int = 1
SAUCER_GAP: tuple[float, float] = (0.03, 0.07)      # between a pot and its saucer's wall / the opening
JOINT: float = 0.1          # a handle's ends keep off the rim and the foot by this share of the wall's height
NECK: float = 0.001         # a neck is at least this much narrower than the mouth, and than a place under it, m
CUT: float = 0.5            # a flute or a rib goes at most this deep into the wall / its thickness
CUT_THIN: float = 0.42      # and into a vase's, both faces of which are seen
STAND_COLORS: dict[str, dict[str, float]] = {
    "wood": {"#7a4f33": 4, "#a9825a": 3, "#4a3326": 2, "#c2a27a": 2},
    "coated": {"#232527": 5, "#b8945a": 1.5, "#e4e1da": 1},
}


@dataclass(frozen=True)
class Opening:
    """What a plant, or a bunch of flowers, is sized to: the round that fits in a round or flat-faced pot,
    the box in any other."""
    shape: str          # round | square | long
    width: float        # along X, at the soil's height or a vase's mouth
    depth: float        # along Y
    height: float       # of the soil or the mouth, over the ground
    floor: float        # where the inside is closed, over the ground
    neck: float | None = None           # a vase's narrowest width on the way down to where it widens again
    neck_height: float | None = None    # and how high over the ground it is
    mouth: float | None = None          # a planter's narrowest place from the soil to the top, across its depth


@dataclass(frozen=True)
class PotSaucer:
    profile: Profile
    footprint: Footprint
    radius: float
    height: float
    rest_height: float      # of its floor, where the pot stands
    wall: float
    room: float             # between the pot and its wall, at the least


@dataclass(frozen=True)
class PotDims:
    height: float           # of it all, over the ground
    width: float            # of it all, along X
    depth: float            # and along Y
    pot_height: float       # of the pot, less its saucer, its stand, its feet and its posts' tops
    rim_width: float        # the outside of the rim, across the front of a square or long one: its depth
    base_width: float       # what the pot stands on, likewise
    max_width: float        # the pot at its widest, likewise
    wall: float


@dataclass(frozen=True)
class PotPlan:
    spec: VesselSpec
    variants: PotVariants
    dims: PotDims
    opening: Opening
    section: Section
    footprint: Footprint
    waves: Waves | None
    zones: tuple[str, ...]      # per step of the section's outline
    lift: float                 # the section's underside over the pot's own
    joinery: Joinery | None
    under: tuple[Block | Leg, ...]      # feet, or a plinth: part of the pot
    saucer: PotSaucer | None
    stand: Stand | None
    handle: Handle | None
    rest_height: float          # the pot's underside over the ground
    colors: dict[str, str]      # zone -> hex

    def mesh(self, detail: Detail = FULL) -> Mesh:
        """The pot, with its feet or its woodwork."""
        h = self.handle
        body, rows = coarser_shell(self.section.profile, self.footprint, self.zones, detail, self.section.wall_thickness,
                                   self.waves, (lambda mesh, rows: joint_rows(mesh, rows, h, detail)) if h else None)
        if h:
            body = joined_to(body, rows, h, detail)
        wood = cladding(self.variants, self.section, self.joinery, detail) if self.joinery else []
        if not wood and not self.under:
            return body
        return joined([moved(body, (0.0, 0.0, self.lift)), *(moved(m, (0.0, 0.0, self.lift)) for m in wood),
                       *(piece.mesh(detail) for piece in self.under)])

    def parts(self, level: int = 0) -> list[Part]:
        """The pot, and the saucer or the stand it is on, at a level of detail."""
        v, d, dish, stand = self.variants, self.dims, self.saucer, self.stand
        size = max(d.height - self.rest_height, d.max_width + 2 * self.section.longer)
        out = [Part(KINDS[self.spec.kind].label, self.mesh(detail_at(level, size)), v.material, self.rest_height)]
        if dish:
            detail = detail_at(level, 2 * max(dish.footprint.reach(dish.radius))).at_most(dish.room / 3)     # it stays off the pot
            mesh, _ = coarser_shell(dish.profile, dish.footprint, "outer", detail, dish.wall)
            out.append(Part("Saucer", mesh, v.material))
        if stand:
            out.append(Part("Stand", stand.mesh(detail_at(level, max(2 * stand.reach, max(top[2] for top, _ in stand.legs)))), v.stand))
        return out


def plan_pot(spec: VesselSpec) -> PotPlan:
    v, seeded = pick_pot(spec), seeded_by(spec)
    s = plan_section(v, spec)
    handle = plan_handle(v.handle, _held(v, s, spec), spec) if v.handle != "none" else None
    if handle:          # again, with rows of points where the handle meets it
        s = plan_section(v, spec, tuple(z for ends in handle.joints() for z in ends))
        handle = replace(handle, wall=made_wall(s))
    footprint = Footprint(v.footprint, s.longer, _corner(v, s, seeded("corners").share()))
    waves = _waves(v, s, form_of(spec, v.form).soil, seeded("waves"))
    joinery = plan_joinery(v, s, seeded("joinery")) if v.feature in CLADDING else None
    under, lift = (), joinery.lift if joinery else 0.0
    if v.foot == "feet":
        under, lift = feet(s, footprint, seeded("feet"))
    elif form_of(spec, v.form).plinth:
        under, lift = plinth(s, seeded("plinth"))
    saucer = _saucer(v, s, footprint, made_of(spec, v).soft, seeded("saucer")) if v.saucer else None
    stand = plan_stand(v, s, footprint, seeded("stand")) if v.stand else None
    rest = saucer.rest_height if saucer else stand.height if stand else 0.0

    outline = s.profile.outline
    x, y = footprint.fits(s.profile.inside.narrowest(s.soil_z))
    up = rest + lift
    opening = Opening({"square": "square", "long": "long"}.get(v.footprint, "round"), 2 * x, 2 * y, up + s.soil_z, up + s.floor_z)
    if form_of(spec, v.form).soil:
        opening = replace(opening, mouth=min(opening.depth, 2 * min(p.r for p in s.profile.outline if p.z >= s.soil_z)))
    else:
        opening = _with_neck(opening, s, footprint, up)
    widest = max(p.r for p in outline)
    sizes = [footprint.reach(widest)]
    top = s.height + lift + rest
    if joinery:
        over = s.wall_radius + joinery.thick + joinery.proud + (CAP * joinery.post if v.posts == "pyramid" else 0.0)
        sizes.append((over + s.longer, over))
        top += _finial_top(v, joinery)
    if under:
        sizes += [(abs(p[0]), abs(p[1])) for m in under for p in m.mesh().verts]
    if saucer:
        sizes.append(saucer.footprint.reach(saucer.radius))
    if stand:
        sizes.append((max(abs(p[0]) for leg in stand.legs for p in leg) + stand.thick,
                      max(abs(p[1]) for leg in stand.legs for p in leg) + stand.thick))
    dims = PotDims(top, 2 * max(x for x, _ in sizes) if handle is None else widest + handle.reach, 2 * max(y for _, y in sizes), s.height, 2 * s.rim_radius,
                   2 * s.base_radius, 2 * widest, s.wall_thickness)
    return PotPlan(spec, v, dims, opening, s, footprint, waves, _zones(v, s), lift, joinery, tuple(under), saucer, stand,
                   handle, rest, pick_pot_colors(spec, v))


def made_wall(s: Section) -> Line:
    """The outside between the foot's round and the rim, as it is made."""
    return Line(tuple((r, z) for r, z in s.profile.outside.points if s.base_z + 0.02 * s.height < z < s.rim_z - 1e-9))


def _held(v: PotVariants, s: Section, spec: VesselSpec) -> Held:
    grip, wall = form_of(spec, v.form).grip, made_wall(s)
    low, high = wall.points[0][1], wall.points[-1][1]
    keep = JOINT * (high - low)
    return Held(wall, s.height, (low + keep, high - 0.3 * keep), max(r for r, _ in wall.points), grip.half, grip.past, grip.span,
                grip.room, made_of(spec, v).handle, grip.under, grip.low)


def _with_neck(opening: Opening, s: Section, footprint: Footprint, up: float) -> Opening:
    below, necks = 0.0, []
    for r, z in reversed(s.profile.inside.within(s.floor_z, s.soil_z)):
        if 2 * (below - r) > NECK:
            necks.append((r, z))
        below = max(below, r)
    if not necks or 2 * footprint.fits(min(necks)[0])[0] > opening.width - NECK:
        return opening
    r, z = min(necks)
    return replace(opening, neck=2 * footprint.fits(r)[0], neck_height=up + z)


def _finial_top(v: PotVariants, j: Joinery) -> float:
    """How far a tub's posts, with what they end in, stand over its brim."""
    if not v.posts:
        return 0.0
    ball = 0.52 * j.post
    more = {"flat": 0.0, "pyramid": 0.55 * j.post}.get(v.posts)
    return j.rise + (0.22 * j.post + (ball ** 2 - (0.24 * j.post) ** 2) ** 0.5 + ball if more is None else more)


def _corner(v: PotVariants, s: Section, share: float) -> float:
    """The radius of a pot's corners, sawn, folded or cast."""
    if v.footprint == "round":
        return 0.0
    if v.feature in CLADDING:
        return 0.003
    if v.footprint in ("hexagon", "octagon"):
        return (0.02 + 0.05 * share) * s.gauge
    return (0.012 + 0.11 * share * share) * s.gauge


def _waves(v: PotVariants, s: Section, soil: bool, waves) -> Waves | None:
    if v.feature not in WAVES:
        return None
    close, deep = waves.share(), waves.share()
    count = round({"round": 18 + 14 * close, "square": 6 + 4 * close}.get(v.footprint, 4 + 2.2 * close))
    pitch = (3.1416 if v.footprint == "round" else 1.0) * 2 * max(s.wall_radius, s.gauge / 2) / count
    depth = min((0.14 + 0.08 * deep) * pitch, (CUT if soil else CUT_THIN) * s.wall_thickness)
    across = points_across(depth) if v.footprint == "square" and not soil else ACROSS       # a square vase's are many
    return Waves(v.feature, count, depth, *s.waves, wave_end(s.waves, s.gauge), across)


def _saucer(v: PotVariants, s: Section, footprint: Footprint, worn: float, dish) -> PotSaucer:
    """A dish that follows the pot up, a gap away from it all round."""
    height, gap = held((0.10 + 0.05 * dish.share()) * s.across, (0.014, 0.055)), dish.draw(SAUCER_GAP) * s.across
    lean, t = dish.draw((0.12, 0.4)), max(0.0025, 0.75 * s.wall_thickness)
    round_one = footprint.shape in ("round", "hexagon", "octagon")
    inner = max((footprint.farthest(r) if round_one else r) - lean * z
                for r, z in s.profile.outside.within(0.0, height - t)) + gap + 0.003
    wall = lambda z, out: (inner + out * t + lean * (z - t), z)     # noqa: E731
    soft = worn * t
    profile = Profile(outer=(Point(0.0, 0.0), Point(*wall(0.0, 1.0), round=min(2.2 * soft, 0.2 * height)),
                             Point(*wall(height, 1.0), round=soft)),
                      inner=(Point(*wall(height, 0.0), round=soft), Point(inner - 0.02 * height, t, round=min(2.5 * soft, 0.15 * height)),
                             Point(0.0, t)))
    under = Footprint("round") if round_one else Footprint(footprint.shape, s.longer, footprint.corner + gap)
    return PotSaucer(profile, under, max(p.r for p in profile.outline), height, t, t, gap)


# ---------- colours --------------------------------------------------------

def _zones(v: PotVariants, s: Section) -> tuple[str, ...]:
    """Per step of the outline, what colour it takes: the foot up to where a dipped pot changes, the rim
    with its top, the outside and the inside."""
    pts, top, out = s.profile.outline, s.profile.top, []
    brim = s.height - 0.6 * s.wall_thickness
    for k, (a, b) in enumerate(zip(pts, pts[1:])):
        if k < top:
            out.append("foot" if max(a.z, b.z) <= s.dip_z + 1e-7 else "rim" if min(a.z, b.z) >= s.rim_z - 1e-7 else "outer")
        else:
            out.append("rim" if min(a.z, b.z) >= brim else "inner")
    return tuple(out)


def pick_pot_colors(spec: VesselSpec, v: PotVariants) -> dict[str, str]:
    paint, made = paint_of(spec), made_of(spec, v)
    outer = paint("outside colour").pick(made.palette)
    colors = dict.fromkeys(("outer", "inner", "rim", "foot"), outer)
    if made.inside:
        colors["inner"] = paint("inside colour").pick(made.inside)
    second = paint("second colour").pick(made.dips) if made.dips else outer
    if v.colors in ("dipped", "rim"):
        colors["foot" if v.colors == "dipped" else "rim"] = second
    if v.stand:
        colors["stand"] = paint("stand colour").pick(STAND_COLORS[v.stand])
    return colors


def pot_triangles(plan: PotPlan) -> int:
    return sum(triangles(part.mesh) for part in plan.parts())


# ---------- sidecar --------------------------------------------------------

def pot_to_dict(plan: PotPlan) -> dict:
    """Plain-data summary of a pot for the engine (JSON). All heights are over the ground."""
    def r(x: float) -> float:
        return round(x, 5)
    v, s, st, h = plan.variants, plan.saucer, plan.stand, plan.handle
    soil = form_of(plan.spec, v.form).soil      # only what holds flowers may have a neck or a handle, and says so
    variants = {k: x for k, x in asdict(v).items() if not (soil and k == "handle")}
    opening = {k: x if x is None or isinstance(x, str) else r(x) for k, x in asdict(plan.opening).items()
               if k not in (("neck", "neck_height") if soil else ("mouth",))}
    held = {} if soil else {"handle": None if h is None else {
        "side": "+x", "style": v.handle, "top_z": r(h.top_z), "bottom_z": r(h.bottom_z), "reach": r(h.reach),
        "section": [r(x) for x in h.section]}}
    return {
        "version": POT_VERSION, "family": "vessels", "spec": asdict(plan.spec), "kind": plan.spec.kind,
        "form": v.form, "variants": variants, "material": v.material,
        "parts": ["body"] + ["handle"] * bool(h) + ["saucer"] * bool(s) + ["stand"] * bool(st),
        "dimensions": {k: r(x) for k, x in asdict(plan.dims).items()},
        "opening": opening,
        "rest_height": r(plan.rest_height),
        "saucer": None if s is None else {"width": r(2 * s.footprint.reach(s.radius)[0]), "depth": r(2 * s.footprint.reach(s.radius)[1]),
                                          "height": r(s.height), "rest_height": r(s.rest_height)},
        "stand": None if st is None else {"material": v.stand, "legs": len(st.legs), "height": r(st.height)},
        **held,
        "colors": dict(plan.colors),
    }
