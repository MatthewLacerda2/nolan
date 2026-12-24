"""The rules every building's plan keeps, whatever its style: it stands inside its lot, its boxes and
quads are sound, its windows glazed and its fire escapes whole."""
from core.rules import Problem, bound, box_of, boxes_meet

from ..fire_escape import BRACE_DROP, BRACKET_GAP, ESC_LADDER_STOP, ESC_RAIL, ESC_SLAB, IRON
from ..glazing import AC_OUT, glaze
from ..styles import STYLES

SAID = "variants do not say what was built"
EPS = 1e-6
_U = {"front": 0, "back": 0, "left": 1, "right": 1}


def extents(plan):
    """Every box and quad of a plan as (role, lo, hi); tier solids have role "tier", metal that is
    not a fire escape's "iron", a solid of several roles "solid"."""
    out = [("tier", t.lo, t.hi) for t in plan.tiers]
    out += [(b.role, b.lo, b.hi) for b in plan.parts]
    for q in plan.quads:
        a, b, c, d = q.pts
        role = "iron" if q.role == "metal" and q.tag != "escape" else q.role
        out.append((role, tuple(map(min, a, b, c, d)), tuple(map(max, a, b, c, d))))
    return out + [("solid", *box_of(s.mesh.verts)) for s in plan.solids]


def _role_bounds(found):
    """[(role, lo, hi)] of `extents` with one box round everything of a role: what reaches
    furthest is the same, and a sweep has far fewer of them to look at."""
    groups = {}
    for role, lo, hi in found:
        groups.setdefault(role, []).append((lo, hi))
    return [(role, tuple(map(min, zip(*(lo for lo, _ in g)))), tuple(map(max, zip(*(hi for _, hi in g)))))
            for role, g in groups.items()]


def projection(lo, hi, face, spec):
    """How far a box reaches past the plane of a face (negative = inside it)."""
    w2, d2 = spec.width / 2, spec.depth / 2
    return {"front": -d2 - lo[1], "back": hi[1] - d2, "left": -w2 - lo[0], "right": hi[0] - w2}[face]


def cross(ax, ay, az, bx, by, bz):
    return ay * bz - az * by, az * bx - ax * bz, ax * by - ay * bx


def quad_problem(plan):
    """The first box without a size or quad that is a line, folds over or crosses itself, or
    None: seen from its normal, a sound quad turns the same way at all four corners."""
    for b in plan.parts:
        if not all(lo < hi - EPS for lo, hi in zip(b.lo, b.hi)):
            return Problem(b.tag or b.role, "a box without a size", f"{b}")
    for q in plan.quads:
        a, b, c, d = q.pts
        n = cross(c[0] - a[0], c[1] - a[1], c[2] - a[2], d[0] - b[0], d[1] - b[1], d[2] - b[2])
        size = (n[0] * n[0] + n[1] * n[1] + n[2] * n[2]) ** 0.5
        sound = size > 1e-6
        if sound and max(abs(a[0] + c[0] - b[0] - d[0]), abs(a[1] + c[1] - b[1] - d[1]),
                         abs(a[2] + c[2] - b[2] - d[2])) > 1e-9:      # not a parallelogram
            for p, o, r in ((d, a, b), (a, b, c), (b, c, d), (c, d, a)):
                t = cross(o[0] - p[0], o[1] - p[1], o[2] - p[2], r[0] - o[0], r[1] - o[1], r[2] - o[2])
                sound &= t[0] * n[0] + t[1] * n[1] + t[2] * n[2] > -1e-6 * size
        if not sound:
            return Problem(q.tag or q.role, "without area or across itself", f"{q}")
    return None


def lot_problem(plan):
    """The first way `plan` breaks the lot's rules, or None: something below z = 0, a
    tier outside the lot, the wrong storey count, a box past a face that is not full or
    past a full face's allowance, or an opening that is not inside the wall of a tier."""
    spec = plan.spec
    w2, d2 = spec.width / 2, spec.depth / 2
    if len(plan.storeys) != spec.floors:
        return Problem("storeys", "not as many as asked for", f"{len(plan.storeys)} for {spec.floors} floors")
    for t in plan.tiers:
        if not (-w2 - EPS <= t.lo[0] < t.hi[0] <= w2 + EPS
                and -d2 - EPS <= t.lo[1] < t.hi[1] <= d2 + EPS and 0 <= t.lo[2] < t.hi[2]):
            return Problem("tier", "leaves the lot", f"{t.lo} {t.hi} in {spec.width} x {spec.depth}")
    found = extents(plan)
    for role, lo, hi in _role_bounds(found):
        if lo[2] < -EPS:
            return Problem(role, "below the ground", f"{lo} {hi}")
        for face, level in plan.levels.items():
            reach = projection(lo, hi, face, spec)
            limit = plan.allowance if level == "full" or (role == "metal" and level == "plain") else 0.0
            if reach > limit + EPS:
                return Problem(role, "stands too far out of its face",
                               f"{reach:.3f} m past the {level} {face}, at {lo} {hi}")
    for o in plan.openings:
        ua = _U[o.face]
        if not any(t.lo[ua] - EPS <= o.u0 < o.u1 <= t.hi[ua] + EPS
                   and t.lo[2] - EPS <= o.z0 < o.z1 <= t.hi[2] + EPS for t in plan.tiers):
            return Problem(o.kind, "not inside the wall of any tier", f"{o}")
    return _escape_problem(plan, found) or _glazing_problem(plan)


def _escape_problem(plan, found):
    """A side of the building whose metal is not within its escape's bays and heights, or None."""
    for face, side in (("front", -1), ("back", 1)):
        metal = [x for x in found if x[0] == "metal" and x[1][1] * side + x[2][1] * side > 0]
        escape = next((e for e in plan.escapes if e.face == face), None)
        if bool(metal) != bool(escape):
            return Problem("escape", "metal without one, or one without metal",
                           f"{len(metal)} parts on the {face} for {escape}")
        if metal:
            _, lo, hi = _role_bounds(metal)[0]
            foot = escape.platforms[0] - BRACE_DROP
            foot = min(foot, ESC_LADDER_STOP) if escape.ladder else foot
            if (lo[0] < escape.u0 - 1e-3 or hi[0] > escape.u1 + 1e-3 or lo[2] < foot - 1e-3
                    or hi[2] > escape.platforms[-1] + ESC_RAIL + 1e-3):
                return Problem("escape", "leaves its bays", f"metal {lo} {hi} of {escape}")
            if problem := _bracket_problem(plan, escape, side) or _dressing_problem(plan, side):
                return problem
    return None


def _dressing_problem(plan, side):
    """A bar of a fire escape through the sill or the head of a window, or None."""
    dressing = [(b.lo, b.hi) for b in plan.parts if b.tag == "dressing" and b.lo[1] * side > 0]
    if not dressing:
        return None
    around = bound(dressing)
    bars = [(b.lo, b.hi) for b in plan.parts if b.tag == "escape"]
    bars += [q.pts for q in plan.quads if q.tag == "escape"]
    for bar in bars:
        box = box_of(bar)
        if boxes_meet(box, around, EPS):
            for d in dressing:
                if boxes_meet(box, d, EPS) and (len(bar) == 2 or _cuts(bar, d)):
                    return Problem("escape", "runs through the dressing of a window", f"{box} through {d}")
    return None


def _cuts(pts, box):
    """Whether a quad goes into a box: it is clipped by each side of it."""
    for axis in range(3):
        for sign, limit in ((1, box[0][axis] + EPS), (-1, -box[1][axis] + EPS)):
            out, last = [], pts[-1]
            for p in pts:
                a, b = sign * last[axis] - limit, sign * p[axis] - limit
                if (a > 0) != (b > 0):
                    out.append(tuple(x + (y - x) * a / (a - b) for x, y in zip(last, p)))
                if b > 0:
                    out.append(p)
                last = p
            pts = out
            if not pts:
                return False
    return True


def _bracket_problem(plan, escape, side):
    """A bracket under a hatch or through a flight, or None. A bracket carries the floor,
    so every row of slats runs unbroken over its bearer, or it stands under the platform's end; and
    no sloping bar (a stair's string or handrail) passes it between the brace's foot and the floor."""
    iron = [q.pts for q in plan.quads if q.tag == "escape" and q.pts[0][1] * side > 0]
    level = [p for p in iron if len({c[2] for c in p}) == 1]
    sloping = [p for p in iron if p[0][1] == p[1][1] and p[0][2] != p[1][2]]
    wall = plan.spec.depth / 2
    bearers = [b for b in plan.parts if b.role == "metal" and b.lo[1] * side > 0
               and b.hi[2] - b.lo[2] < 0.031 and b.hi[1] - b.lo[1] > 0.8 * escape.depth
               and min(abs(b.lo[1]), abs(b.hi[1])) < wall + EPS and b.lo[2] < escape.platforms[-1]
               and any(abs(b.hi[2] + ESC_SLAB - z) < 1e-3 for z in escape.platforms)]
    if len(bearers) < 2 * len(escape.platforms):
        return Problem("escape", "too few brackets",
                       f"{len(bearers)} under the {len(escape.platforms)} platforms of {escape}")
    for z in escape.platforms:
        at = sorted(b.lo[0] for b in bearers if abs(b.hi[2] + ESC_SLAB - z) < 1e-3)
        if (gap := max(b - a for a, b in zip(at, at[1:]))) > BRACKET_GAP + 1e-3:
            return Problem("escape", "brackets too far apart", f"{gap:.2f} m under the platform at {z:.2f}")
        rows = {}
        for p in level:
            if abs(p[0][2] - (z - 0.01)) < 1e-3:
                us = [c[0] for c in p]
                rows.setdefault(round(p[0][1], 4), []).append((min(us), max(us)))
        for b in (b for b in bearers if abs(b.hi[2] + ESC_SLAB - z) < 1e-3):
            under_end = b.hi[0] < escape.u0 + IRON + 1e-3 or b.lo[0] > escape.u1 - IRON - 1e-3
            for strips in rows.values() if not under_end else ():
                if not any(s0 <= b.lo[0] and b.hi[0] <= s1 for s0, s1 in strips):
                    return Problem("escape", "a bracket under a hatch", f"{b}")
            for a, c, d, e in sloping:
                for u in (b.lo[0], b.hi[0]):
                    if min(a[0], e[0]) <= u <= c[0] or c[0] <= u <= max(a[0], e[0]):
                        low, high = (p[2] + (q[2] - p[2]) * (u - p[0]) / (q[0] - p[0])
                                     for p, q in ((a, c), (e, d)))
                        if (u - a[0]) * (c[0] - a[0]) < 0:      # its foot, cut off level on the floor
                            low = max(low, a[2])
                        if low < z - 1e-3 and high > z - BRACE_DROP:
                            return Problem("escape", "a stair passes through a bracket", f"{b}")
    return None


def _glazing_problem(plan):
    """The first modelled window with a part outside its hole, panes that overlap or leave
    under half of it glazed, or an air conditioner under a fire escape, or None."""
    st = STYLES[plan.spec.archetype]
    if not st.glazing:
        return None
    w2, d2 = plan.spec.width / 2, plan.spec.depth / 2
    lo, hi = (-w2, -d2, 0.0), (w2, d2, 1.0)
    seen = set()
    for o in plan.openings:
        if o.kind != "window" or plan.levels[o.face] != "full":
            if o.blind or o.air_conditioner:
                return Problem("window", "a blind or an air conditioner without modelled glazing", f"{o}")
            continue
        if o.air_conditioner and any(e.face == o.face and e.u0 < o.u1 and o.u0 < e.u1
                                     for e in plan.escapes):
            return Problem("ac", "inside a fire escape", f"{o}")
        # windows of one size and dressing are the same boxes moved along the wall
        shape = (o.face, round(o.u1 - o.u0, 6), round(o.z1 - o.z0, 6), o.blind, o.air_conditioner)
        if shape in seen:
            continue
        seen.add(shape)
        ua, panes = _U[o.face], []
        for b in glaze(lo, hi, o, plan.variants.window):
            if not (o.u0 - EPS <= b.lo[ua] < b.hi[ua] <= o.u1 + EPS
                    and o.z0 - EPS <= b.lo[2] < b.hi[2] <= o.z1 + EPS):
                return Problem(b.role, "outside its window", f"{b} of {o}")
            reach = projection(b.lo, b.hi, o.face, plan.spec)
            if reach > (AC_OUT if b.role == "ac" else 0.0) + EPS:
                return Problem(b.role, "stands out of its window", f"{reach:.3f} m, {b} of {o}")
            if b.hi[1 - ua] - b.lo[1 - ua] <= 0 or reach - (b.hi[1 - ua] - b.lo[1 - ua]) < -o.recess:
                return Problem(b.role, "without depth or past the back of its window", f"{b} of {o}")
            if b.role in ("glass", "blind"):
                panes.append((b.lo[ua], b.hi[ua], b.lo[2], b.hi[2]))
        for i, p in enumerate(panes):
            for q in panes[:i]:
                if (min(p[1], q[1]) - max(p[0], q[0]) > EPS
                        and min(p[3], q[3]) - max(p[2], q[2]) > EPS):
                    return Problem("window", "two panes overlap", f"{o}")
        glazed = sum((b - a) * (d - c) for a, b, c, d in panes)
        if glazed < (0.35 if o.air_conditioner else 0.5) * (o.u1 - o.u0) * (o.z1 - o.z0):
            return Problem("window", "mostly without glass", f"only {glazed:.2f} m2 of {o}")
    return None


# ---------- what was built, for the styles' own rules -----------------------

def within_opening(boxes, o):
    """(role, u0, u1, z0, z1) of the boxes in an opening, by its face."""
    axis = 0 if o.face in ("front", "back") else 1
    out = {"front": "-y", "back": "+y", "left": "-x", "right": "+x"}[o.face]
    back = {"-": "+", "+": "-"}[out[0]] + out[1]
    return {(b.role, *(round(x, 4) for x in (b.lo[axis], b.hi[axis], b.lo[2], b.hi[2]))) for b in boxes
            if out in b.faces and back not in b.faces and b.lo[axis] > o.u0 - EPS and b.hi[axis] < o.u1 + EPS
            and b.lo[2] > o.z0 - EPS and b.hi[2] < o.z1 + EPS}


def nothing(value):
    """What a field reads where the tower has no such part."""
    return tuple(map(nothing, value)) if isinstance(value, tuple) else (
        "none" if isinstance(value, str) else type(value)(0))
