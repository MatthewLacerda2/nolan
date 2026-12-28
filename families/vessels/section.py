"""The cross-section of a pot, from its structure to a `Profile`: its foot, its wall with what is
turned into it, its rim, and its inside down to below the soil. Pure Python, no bpy.

A section says nothing of the pot's plan: turned, it is a flowerpot, and carried round a square, a tub
(`footprint.py`). There its radius is the distance from the middle to the front, and a long one's ends
stand `longer` farther out. Where soil hides the inside only its top is made, and the section is solid from
`BELOW` under the soil's height down; the inside of a pot without soil goes down to its base.
"""
import math
from collections.abc import Sequence
from dataclasses import dataclass, replace

from .body import RZ, offset, thinned
from .pot_structure import PotVariants, form_of, made_of
from .pots import CLADDING, SHAPES, WAVES
from .profile import ARC_STEP, Point, Profile, curve, fillet, radius_at
from .spec import VesselSpec
from .structure import seeded_by

BELOW: float = 0.033        # how far under the soil's height the inside is closed, m
SOIL: tuple[float, float] = (0.012, 0.055)      # the soil is at least and at most this far under the brim, m
FINE: int = 24              # points per span of the curve that a wall's points are read from
SPAN: int = 6               # and rows of points per span of a curved wall
FOLLOW: float = 0.6         # a straight run is flat from this share of a round's radius after it
SQUAT: float = 0.70         # a bowl on a pedestal is at least this tall / its rim's radius
BOARD: tuple[float, float] = (0.045, 0.05)      # a board's thickness / the opening, before its limits
MOUTH: float = 0.45         # a narrow mouth's rim is made as for one this wide / the pot's widest
STEM: float = 0.42          # without soil a pedestal takes at most this much of the height
FINE_OUT: float = 8e-5      # without soil, a point of the outside this near the line between its neighbours is dropped, m
FINE_IN: float = 2.5e-4     # and one of the inside
WAVED: tuple[float, float] = (0.002, 0.003)     # up to where flutes or ribs end, whose columns are many, those two are at least these shares of its gauge
THROAT: tuple[float, float] = (2e-4, 3.5e-4)        # and over them, where the throat turns, they are at most these, m
WAVED_CUT: float = 0.1      # but no more than this share of the wall's thickness, which flutes thin as well
GROOVES: int = 60           # without soil, a wall has this many grooves at most: a slender one's would be hairlines
SAME: float = 1e-5          # a colour that would end this near a row ends at it: a face between them has no width, m
SOIL_GROOVES: int = 45      # and with it: a planter is wider, so each of its rows has more points
CLOSE: float = 0.0007       # and rows are at least this far apart
BOARDS: tuple[float, float] = (0.012, 0.020)    # its limits, m


@dataclass(frozen=True)
class Section:
    """All heights are over the pot's own underside, `lift` over the ground or what it stands on."""
    profile: Profile
    across: float               # the opening's width, a long one's depth
    gauge: float                # what shares are taken of: the opening's width, or a vase's widest
    longer: float               # how much farther out than the front the ends stand, 0 but for a long one
    height: float
    rim_radius: float           # the outside of the rim
    wall_radius: float          # the outside of the wall under it
    base_radius: float          # what it stands on
    wall_thickness: float
    wall: tuple[RZ, ...]        # the outer wall's line, foot to rim, without what is turned into it
    waves: tuple[float, float]      # the heights that flutes or ribs run between
    rim_z: float                # where the rim starts
    dip_z: float                # where a dipped pot changes colour
    soil_z: float               # the height the opening is measured at: the soil's, or that of a mouth
    floor_z: float
    base_z: float               # the top of the foot, where the wall starts


def held(value: float, span: tuple[float, float]) -> float:
    return min(max(value, span[0]), span[1])


def board_of(across: float) -> float:
    """How thick the boards of a tub are."""
    return held(BOARD[0] * across, BOARDS)


def plan_section(v: PotVariants, spec: VesselSpec, joints: tuple[float, ...] = ()) -> Section:
    """The wall has points at the heights `joints`, where a handle meets it."""
    seeded, form, made = seeded_by(spec), form_of(spec, v.form), made_of(spec, v)
    lo, hi = form.height or form.opening
    size = lo * (hi / lo) ** seeded("opening").share()          # as many small ones as large
    if form.soil:
        width = size
        gauge = across = max(width / seeded("length").draw(form.slender), form.least_depth)
    else:
        mouth = seeded("mouth").draw(form.mouth)
        width = across = held(size / seeded("height").draw(form.aspect) * mouth, form.opening)
        gauge = across / mouth
    t = made.wall[0] + made.wall[1] * gauge * seeded("wall thickness").draw((0.9, 1.1))
    soft = made.soft * t
    wall_r = across / 2 + t
    rim = _rim(v, seeded("rim"), across, across if form.soil else max(across, MOUTH * gauge), t, wall_r, soft, made.soft > 0.15)
    height, unit = (seeded("height").draw(form.aspect) * 2 * rim.radius, rim.radius) if form.soil else (size, gauge / 2)
    top = height - rim.tall

    shape, drawn = SHAPES[v.wall], seeded("wall curve")
    stands = max(unit, rim.radius)      # a foot is a share of the pot's widest, be it the rim
    base_r = min(drawn.draw(shape.base) * stands, wall_r if v.wall == "straight" else stands)
    belly = drawn.draw(shape.belly) * unit
    if v.wall == "straight":        # upright: what the rim stands out by is not lost at the foot
        base_r = max(base_r, 0.985 * wall_r)
    if form.soil:
        soil = height - held(seeded("soil").draw((0.07, 0.12)) * across, SOIL)
        floor = soil - BELOW
        most = min(floor - 1.6 * t, height - SQUAT * rim.radius)
    else:
        soil, floor, most = height - t, None, STEM * height
    under, start = _foot(v, seeded("foot"), gauge, height, stands, base_r, soft, most, form.pedestal)
    if floor is None:
        floor = start + seeded("base").draw(made.base)
    controls = [(b * base_r + m * belly + w * wall_r, start + (top - start) * f) for b, m, w, f in shape.through]
    line = [(p.r, p.z) for p in curve(controls, FINE)] if len(controls) > 2 else controls
    low, high = start + 2.2 * soft + 0.02 * height, top - max(1.6 * soft, 0.03 * height)

    turned = _turned(v, seeded("turned"), low, high, gauge, t, SOIL_GROOVES if form.soil else GROOVES)
    if "widest / rim" in form.spans:
        turned = _kept_in(turned, line, form.spans["widest / rim"][1] * rim.radius)
    dip = start + (top - start) * seeded("dip").draw((0.2, 0.45))
    dip = next((end for a, end in turned.runs if a <= dip <= end), dip)
    dip = next((z for z, _ in turned.rows if abs(z - dip) < SAME), dip)
    waves = low, low + (high - low) * shape.waved
    apart = 0.012 * (top - start) if form.soil else CLOSE
    if joints and dip > min(joints) - apart:    # a handle's joint is of one colour, so it changes under it
        dip = min(joints)
    rows = dict(turned.rows) | dict.fromkeys(joints, 0.0)
    if v.feature in WAVES:
        rows = _wave_rows(waves, gauge, len(controls) > 2)
    coarse = FINE_OUT, FINE_IN
    if v.feature in WAVES:
        coarse = tuple(max(FINE_IN, min(share * gauge, WAVED_CUT * t)) for share in WAVED)
    spans = (len(controls) - 1) * SPAN
    between = [start + (top - start) * i / spans for i in range(1, spans)] if len(controls) > 2 else []
    if not form.soil:           # near a flat base height alone would leave them far apart
        between = [p.z for p in _by_height([Point(*at) for at in line], waves[1], coarse[0], min(coarse[0], THROAT[0]))[1:-1]]
    for z in (dip, *between):
        if low < z < high and min((abs(z - k) for k in rows), default=1.0) > apart \
                and not any(a < z < b for a, b in turned.runs):
            rows[z] = 0.0
    rows.setdefault(dip, 0.0)
    wall = [Point(radius_at(line, z) + out, z, smooth=z not in turned.creases) for z, out in sorted(rows.items())]
    first = Point(*line[0], round=min(1.6 * soft, 0.12 * (top - start)))
    outer = [Point(0.0, under[0].z), *under[1:], first, *wall, *rim.outer(height)]

    inside = _inside(line, t, floor, top) if form.soil else _inside_down(line, t, floor, top, waves[1], coarse[1])
    corner = min(0.006, 0.2 * across)
    inner = [*rim.inner(height), *inside[:-1], replace(inside[-1], round=corner), Point(0.0, floor)]
    points = _resolved([*outer, *inner])
    split = max(range(len(points)), key=lambda k: (points[k].z, -k)) + 1
    profile = Profile(outer=tuple(points[:split]), inner=tuple(points[split:]))
    return Section(profile, across, gauge, (width - across) / 2, height, rim.radius, wall_r,
                   max(p.r for p in points if p.z < 1e-9), t, tuple(line), waves, top if rim.tall else height - 0.03 * height,
                   dip, soil, floor, start)


# ---------- the rim --------------------------------------------------------

@dataclass(frozen=True)
class _Rim:
    """The rim over the wall, its points given from its own top down."""
    radius: float
    tall: float             # from where the wall ends to the top
    out: tuple[Point, ...]
    into: tuple[Point, ...]

    def outer(self, height: float) -> list[Point]:
        return [Point(p.r, height + p.z, p.round, p.smooth) for p in self.out]

    def inner(self, height: float) -> list[Point]:
        return [Point(p.r, height + p.z, p.round, p.smooth) for p in self.into]


def _rim(v: PotVariants, rim, opening: float, across: float, t: float, wall_r: float, soft: float, worn: bool) -> _Rim:
    """Round an opening, with shares taken of `across`; its edges are `worn` or folded round, not sawn."""
    tall, out = rim.share(), rim.share()
    inner = opening / 2
    if v.rim == "collar":       # the thick band of a flowerpot
        tall, out = (0.10 + 0.07 * tall) * across, (0.022 + 0.022 * out) * across
        r, soft = wall_r + out, min(1.2 * soft, 0.4 * (out + t))
        return _Rim(r, tall, (Point(wall_r, -tall, round=0.3 * out), Point(r - 0.12 * out, -tall + 0.15 * out, round=0.45 * out),
                              Point(r, 0.0, round=soft)), (Point(inner, 0.0, round=soft),))
    if v.rim == "lip":          # a flat band turned out over the wall
        if v.feature in CLADDING:       # the cap that the boards end under
            out = board_of(across) + (0.004 if v.posts else 0.008 + 0.012 * out)
            tall = 0.016 + 0.05 * across * (0.6 + 0.4 * tall)
        else:
            tall, out = max(t, (0.026 + 0.022 * tall) * across), (0.03 + 0.045 * out) * across
        r, edge = wall_r + out, min(0.38 * tall, 0.4 * out) if worn else min(0.003, 0.2 * tall)
        return _Rim(r, tall, (Point(wall_r, -tall, round=0.5 * edge), Point(r, -tall, round=edge), Point(r, 0.0, round=edge)),
                    (Point(inner, 0.0, round=edge),))
    if v.rim == "rolled":       # a bead, the wall's middle under its own
        bead = max(0.72 * t, (0.014 + 0.010 * out) * across)
        half = math.acos(t / 2 / bead)
        centre, steps = wall_r - t / 2, 14
        arc = [Point(centre + bead * math.cos(a), bead * (math.sin(a) - 1), smooth=0 < k < steps) for k, a in
               ((k, -half + (math.pi + 2 * half) * k / steps) for k in range(steps + 1))]
        return _Rim(centre + bead, bead * (1 + math.sin(half)), tuple(arc[:steps // 2 + 1]), tuple(arc[steps // 2 + 1:]))
    soft = min(0.45 * t, 1.3 * soft) if v.rim == "plain" else max(0.0012, 0.12 * t)
    return _Rim(wall_r, 0.0, (Point(wall_r, 0.0, round=soft),), (Point(inner, 0.0, round=soft),))


# ---------- the foot -------------------------------------------------------

def _foot(v: PotVariants, foot, across: float, height: float, rim_r: float, base_r: float, soft: float,
          most: float, pedestal: tuple[float, float]) -> tuple[list[Point], float]:
    """The outer points before the wall, and the height it starts at: a pedestal's is `most` at most, its
    foot a share between `pedestal` of the rim."""
    one, two, three, four = (foot.share() for _ in range(4))
    if v.foot == "ring":
        inset, tall = (0.015 + 0.02 * one) * across, (0.02 + 0.02 * two) * across
    elif v.foot == "plinth":        # set back, so that the pot stands on its own shadow
        inset, tall = (0.025 + 0.025 * one) * across, (0.03 + 0.03 * two) * across
    elif v.foot == "pedestal":
        r, stem = rim_r * (pedestal[0] + (pedestal[1] - pedestal[0]) * one), rim_r * (0.20 + 0.06 * two)
        tall = min(height * (0.26 + 0.10 * three), most - 0.012 * height)
        edge = min((0.022 + 0.02 * four) * across, 0.4 * tall)
        stem = min(stem, 0.8 * base_r)
        line = curve(((0.92 * r, 1.1 * edge), (0.46 * r + 0.54 * stem, edge + 0.16 * (tall - edge)), (0.1 * r + 0.9 * stem, edge + 0.42 * (tall - edge)),
                      (stem, edge + 0.70 * (tall - edge)), (max(1.25 * stem, 0.86 * base_r), tall)), 5)
        return [Point(0.0, 0.0), Point(r, 0.0, round=0.35 * edge), Point(r, edge, round=0.45 * edge), *line], tall + 0.012 * height
    else:
        return [Point(0.0, 0.0)], 0.0
    r = base_r - inset
    return [Point(0.0, 0.0), Point(r, 0.0, round=0.12 * tall), Point(r, tall, round=0.15 * tall)], tall


# ---------- the wall -------------------------------------------------------

@dataclass(frozen=True)
class _Turned:
    """Rows of points with how far out each stands, the runs they fill, and those that shade hard."""
    rows: tuple[tuple[float, float], ...] = ()
    runs: tuple[tuple[float, float], ...] = ()
    creases: frozenset[float] = frozenset()


def _turned(v: PotVariants, turned, low: float, high: float, across: float, t: float, limit: int) -> _Turned:
    """One to three raised hoops, or grooves: a few or a whole wall of them, `limit` at most."""
    many, place, wide, deep, apart = (turned.share() for _ in range(5))
    tall = high - low
    if v.feature == "bands":
        count, width = 1 + int(3 * many), (0.025 + 0.025 * wide) * across
        out, gap = width * (0.26 + 0.12 * deep), (1.5 + 1.6 * apart) * width
        width = min(width, 0.8 * tall / (1 + (count - 1) * 1.5))
        gap = min(gap, (tall - width) / max(1, count - 1))
        first = low + width / 2 + (tall - width - gap * (count - 1)) * (0.15 + 0.8 * place)
    elif v.feature == "grooves":
        width, out = (0.012 + 0.012 * wide) * across, -min(0.35 * t, (0.006 + 0.006 * deep) * across)
        gap = (2.2 + 5.0 * apart * apart) * width
        gap = max(gap, (tall - width) / (limit - 0.5))
        most = max(1, int((tall - width) / gap) + 1)
        count = most if many > 0.55 else min(most, 2 + int(many * 6))
        first = low + width / 2 + (tall - width - gap * (count - 1)) * (0.5 if count == most else place)
    else:
        return _Turned()
    shares = (-1.0, -0.85, -0.45, 0.0, 0.45, 0.85, 1.0) if out > 0 else (-1.0, -0.5, 0.0, 0.5, 1.0)
    rows, runs, creases = [], [], set()
    for k in range(count):
        at = first + gap * k
        rows += [(at + s * width / 2, out * math.sqrt(1 - s * s) if out > 0 else out * (1 - s * s)) for s in shares]
        runs.append((rows[-len(shares)][0], rows[-1][0]))
        creases |= set(runs[-1])
    return _Turned(tuple(rows), tuple(runs), frozenset(creases))


def _kept_in(turned: _Turned, line: Sequence[RZ], most: float) -> _Turned:
    """`turned` with its hoops flat enough to stand no farther out than `most`, where one is on the pot's widest."""
    share = min([1.0, *((most - 1e-6 - radius_at(line, z)) / out for z, out in turned.rows if out > 0)])
    return turned if share == 1.0 else replace(turned, rows=tuple((z, share * out) for z, out in turned.rows))


def _wave_rows(waves: tuple[float, float], across: float, curved: bool) -> dict[float, float]:
    """Rows for the round ends of flutes or ribs, and a few between on a curved wall."""
    low, high = waves
    end = wave_end(waves, across)
    marks = [end * s for s in (0.0, 0.06, 0.25, 0.6, 1.0)]
    rows = {low + m: 0.0 for m in marks} | {high - m: 0.0 for m in marks}
    if curved:
        rows |= {low + end + (high - low - 2 * end) * i / 9: 0.0 for i in range(1, 9)}
    return rows


def wave_end(waves: tuple[float, float], across: float) -> float:
    """The height in which a flute or a rib comes to nothing."""
    return min(0.05 * across, 0.2 * (waves[1] - waves[0]))


# ---------- the inside -----------------------------------------------------

def _inside(line: Sequence[RZ], t: float, floor: float, top: float) -> list[Point]:
    """The inside from under the rim to the floor: the wall's line moved in by its thickness."""
    moved = []
    for (r0, z0), (r1, z1) in zip(line, line[1:]):
        n = math.hypot(r1 - r0, z1 - z0)
        for r, z in ((r0, z0), (r1, z1)):
            moved.append((r - (z1 - z0) / n * t, z + (r1 - r0) / n * t))
    moved = sorted(moved, key=lambda p: p[1])
    end = radius_at(moved, floor)
    if floor > top - 1.5 * t:       # closed in the rim, or just under it
        return [Point(min(end, line[-1][0] - t), floor)]
    high = max(top - 0.5 * t, floor + 0.4 * (top - floor))
    if len(line) == 2:
        return [Point(radius_at(moved, high), high, smooth=True), Point(end, floor)]
    steps = 5
    zs = [high + (floor - high) * i / steps for i in range(steps)]
    return [*(Point(radius_at(moved, z), z, smooth=True) for z in zs), Point(end, floor)]


def _inside_down(line: Sequence[RZ], t: float, floor: float, top: float, high: float, coarse: float) -> list[Point]:
    """The inside of a pot without soil, from under the rim to its base, true to `coarse` metres up to `high` and to THROAT's over it,
    where the throat turns."""
    moved = offset(line, [t] * len(line))
    down = [Point(r, z, smooth=True) for r, z in reversed(moved) if floor + 0.3 * t < z < top - 0.7 * t]
    end = Point(radius_at(moved, floor), floor)
    return [*_by_height([end, *reversed(down)], high, coarse, min(coarse, THROAT[1]))[:0:-1], end]


def _by_height(points: list[Point], high: float, coarse: float, fine: float) -> list[Point]:
    """Points from the foot up, thinned to `coarse` metres up to the height `high` and to `fine` over it."""
    k = next((k for k, p in enumerate(points) if p.z >= high), len(points) - 1)
    return [*thinned(points[:k + 1], coarse)[:-1], *thinned(points[k:], fine)]


# ---------- rounds ---------------------------------------------------------

def _resolved(points: Sequence[Point]) -> list[Point]:
    """`points` with every round made into points here, not by the `Profile`, so that a straight run
    beside one gets a point where it is flat again: smooth shading would bend all of it otherwise."""
    groups: list[list[Point]] = []
    for i, p in enumerate(points):
        if not p.round:
            groups.append([p])
            continue
        a, c = points[i - 1], points[i + 1]
        rooms = [math.dist((p.r, p.z), (q.r, q.z)) * (0.46 if q.round else 0.85) for q in (a, c)]
        arc = fillet((a.r, a.z), (p.r, p.z), (c.r, c.z), p.round, *rooms, ARC_STEP)
        groups.append([Point(r, max(z, 0.0), smooth=True) for r, z in arc])
    out = list(groups[0])
    for before, after in zip(groups, groups[1:]):
        one, two = before[-1], after[0]
        run = math.dist((one.r, one.z), (two.r, two.z))
        for group, share in ((before, 0.0), (after, 1.0)):
            if len(group) > 1:
                turn = math.dist((group[0].r, group[0].z), (group[-1].r, group[-1].z))
                near = FOLLOW * turn / run
                if near < 0.3:
                    f = near if share == 0.0 else 1.0 - near
                    out.append(Point(one.r + (two.r - one.r) * f, one.z + (two.z - one.z) * f, smooth=True))
        out += after
    return out
