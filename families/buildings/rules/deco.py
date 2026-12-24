"""The rules of the deco tower: `deco_problem` gives the first one a plan breaks."""
from dataclasses import fields, replace

from core.rules import Problem, boxes_meet, depth_inside

from ..deco import RHYTHMS, STEP_STOREYS
from ..deco_crown import CROWN_FLOORS
from ..deco_wall import PARAPET, RIB_OUT
from ..face import FACES
from ..glazing import glaze
from ..styles import STYLES
from .glass import DOOR_MIN
from .lot import EPS, SAID, lot_problem, nothing, quad_problem, within_opening
from .planes import edges, plane_problem

STYLE = "deco_setback"
WINDOW_MIN = 0.6            # narrowest and lowest window
STANDING = ("pier", "corner", "finial", "cap", "mast", "bulkhead", "plinth")
MASONRY = ("pier", "corner", "slim", "spandrel", "parapet", "coping", "finial")


def by_tag(plan):
    parts = {}
    for b in plan.parts:
        parts.setdefault(b.tag, []).append(b)
    return parts


def _shared(a, b):
    """The ground two boxes both cover, m2."""
    return (max(0.0, min(a.hi[0], b.hi[0]) - max(a.lo[0], b.lo[0]))
            * max(0.0, min(a.hi[1], b.hi[1]) - max(a.lo[1], b.lo[1])))


def _standing_problem(plan, parts):
    """A tier or a piece of masonry with nothing under it, or None."""
    for below, t in zip(plan.tiers, plan.tiers[1:]):
        if abs(t.lo[2] - below.hi[2]) > EPS:
            return Problem("tier", "does not start on the roof under it",
                           f"at {t.lo[2]}, the roof is at {below.hi[2]}")
        if any(depth_inside(p, below.outline) < -EPS for p in t.outline):
            return Problem("tier", "overhangs the one under it", f"at {t.lo[2]}")
    solids = [*plan.tiers, *(b for tag in (*STANDING, "slim", "parapet", "coping", "portal", "peak")
                             for b in parts.get(tag, ()))]
    at = {}         # height -> what passes it or ends there
    for tag in STANDING:
        for b in parts.get(tag, ()):
            z, area = b.lo[2], _shared(b, b)
            if z < EPS:
                continue
            if z not in at:
                at[z] = [s for s in solids if s.lo[2] < z - EPS and s.hi[2] >= z - EPS]
            least = (0.999 if tag == "mast" else 0.3) * area        # a mast is open underneath
            if not (any(_shared(b, s) >= least for s in at[z]) or tag == "pier" and any(    # a rib hangs on the
                    _shared(b, s) >= least for s in _grown(parts["pier"] + parts["corner"], b))):   # pier behind it
                return Problem(tag, "stands on nothing", f"at {b.lo} {b.hi}")
    for q in plan.quads:
        if q.tag == "spire" and any(p[2] < plan.tiers[-1].hi[2] - EPS or (
                depth_inside(p, plan.tiers[-1].outline) < -0.2) for p in q.pts):
            return Problem("spire", "off its block", f"at {q.pts}")
    return None


def _open_problem(parts):
    """A piece of masonry with no face at its top or, above the ground, at its foot, or None: one
    a little wider than what it meets there would show its hollow inside."""
    for tag in ("pier", "corner", "parapet", "finial"):
        for b in parts.get(tag, ()):
            if tag == "corner" and b.role == "base" and "-z" not in b.faces:
                continue                # the belt course lies on it
            if b.faces and ("+z" not in b.faces or "-z" not in b.faces and b.lo[2] > EPS and tag != "finial"):
                return Problem(tag, "open at an end", f"at {b.lo} {b.hi}")
    return None


def _gap_problem(plan, parts):
    """A parapet that stops short of what it should run into, or None."""
    solids = [(*b.lo, *b.hi) for tag in ("pier", "corner", "parapet") for b in parts.get(tag, ())]
    solids += [(*t.lo, *t.hi) for t in plan.tiers]
    for b in parts.get("parapet", ()):
        k = 0 if b.hi[0] - b.lo[0] > b.hi[1] - b.lo[1] else 1
        z = b.lo[2] + 0.4
        for end in (b.lo[k] - 0.02, b.hi[k] + 0.02):
            p = [(b.lo[0] + b.hi[0]) / 2, (b.lo[1] + b.hi[1]) / 2, z]
            p[k] = end
            x, y, z = p
            if any(x0 <= x <= x1 and y0 <= y <= y1 and z0 <= z <= z1 for x0, y0, z0, x1, y1, z1 in solids):
                continue
            if any(t.hi[2] >= b.lo[2] - EPS and depth_inside(p, t.outline) > 0.0
                   for t in plan.tiers if t.lo[2] < b.lo[2] - EPS):
                return Problem("parapet", "ends in the air", f"{b.lo} {b.hi} at {end:.3f}")
    return None


def _grown(boxes, rib):
    """The boxes a rib is fixed to: as high as it is, a hair wider so that they touch."""
    for b in boxes:
        if b is not rib and b.lo[2] <= rib.lo[2] + EPS and b.hi[2] >= rib.hi[2] - EPS:
            yield replace(b, lo=(b.lo[0] - 0.2, b.lo[1] - 0.2, b.lo[2]), hi=(b.hi[0] + 0.2, b.hi[1] + 0.2, b.hi[2]))


def _crossing_problem(parts):
    """Masonry in front of a pane, or two piers that run into each other, or None."""
    groups = {}
    for b in parts.get("window", ()):
        if b.role in ("glass", "blind"):
            face = b.faces[0]
            axis, front = "xy".index(face[1]), face[0] == "+"
            plane = b.hi[axis] if front else b.lo[axis]
            groups.setdefault((axis, front, round(plane, 4)), {}).setdefault(
                (round(b.lo[1 - axis], 4), round(b.hi[1 - axis], 4)), []).append((b.lo[2], b.hi[2]))
    walls = [b for tag in MASONRY for b in parts.get(tag, ())]
    for (axis, front, plane), columns in groups.items():
        near, far = (plane, plane + 0.6) if front else (plane - 0.6, plane)
        ahead = [b for b in walls if b.lo[axis] < far - 1e-3 and b.hi[axis] > near + 1e-3]
        for (u0, u1), panes in columns.items():
            for b in ahead:
                if b.lo[1 - axis] < u1 - 1e-3 and b.hi[1 - axis] > u0 + 1e-3 and any(
                        b.lo[2] < z1 - 1e-3 and b.hi[2] > z0 + 1e-3 for z0, z1 in panes):
                    return Problem(b.tag, "in front of a window", f"{b.lo} {b.hi}, a window at {u0} to {u1}")
    piers = [(b.lo, b.hi) for tag in ("pier", "corner", "slim") for b in parts.get(tag, ())]
    piers.sort()
    for i, a in enumerate(piers):
        for b in piers[i + 1:]:
            if b[0][0] >= a[1][0] - EPS:
                break
            # a corner reaches 1 cm into the one that stands on it
            if boxes_meet(a, b, EPS) and min(a[1][2], b[1][2]) - max(a[0][2], b[0][2]) > 0.011:
                return Problem("pier", "runs into another", f"at {a} and {b}")
    return None


def _entrance_problem(plan):
    doors = [o for o in plan.openings if o.kind == "door"]
    if len(doors) != (plan.levels["front"] == "full") or bool(plan.entrance) != bool(doors):
        return Problem("door", "not one in a full front", f"{len(doors)} doors in a {plan.levels['front']} front")
    for o in doors:
        if o.u1 - o.u0 < DOOR_MIN or abs(o.u0 + o.u1) > 1e-3 or o.z0 or o.z1 < 2.0:
            return Problem("door", "too small or off the middle of the front", f"{o}")
        if o.u0 < o.bay_u0 or o.u1 > o.bay_u1:
            return Problem("door", "wider than the portal", f"{o}")
        y = -plan.spec.depth / 2
        way = (o.u0, y - 3.0, 0.02), (o.u1, y - o.recess + 0.2, o.z1)
        for b in plan.parts:
            if boxes_meet(way, (b.lo, b.hi), EPS):
                return Problem(b.tag, "in the way of the doors", f"at {b.lo} {b.hi}")
    return None


def _normal(b):
    """The axis a box laid on a wall faces along: the one it shows a single end of. Or None."""
    return next((i for i in (0, 1) if ("-" + "xy"[i] in b.faces) != ("+" + "xy"[i] in b.faces)), None)


def _out(b):
    return b.hi[_normal(b)] - b.lo[_normal(b)]


def _shown(plan, parts):
    """What the parts, tiers and openings show of each field of `Variants` a deco tower has."""
    v, n, w, d = plan.variants, plan.spec.floors, plan.spec.width, plan.spec.depth
    roof = plan.storeys[-1][0] + plan.storeys[-1][1]
    shaft = [t for t in plan.tiers if t.lo[2] < roof - EPS]
    blocks = len(plan.tiers) - len(shaft)
    tags = {q.tag for q in plan.quads} | set(parts)
    full = "full" in plan.levels.values()
    windows, shops, doors = ([o for o in plan.openings if o.kind == kind]
                             for kind in ("window", "shopfront", "door"))
    rows = {(i, face): row for i, face, row in plan.bays}
    seen = {"ground_height": plan.storeys[0][1], "storey_height": plan.storeys[1][1] if n > 1 else 0.0,
            "bay_width": min(b - a for face in FACES for a, b in rows[0, face]),
            "ground_shops": bool(shops)}

    # the massing: where the tiers' plans change, not counting the foot of stepped corners
    top = shaft[-1].outline
    steps = [t for s, t in zip(shaft, shaft[1:]) if s.outline != t.outline]
    whole = [(t.lo[:2], t.hi[:2]) for t in shaft]
    shoulders = len(top) > 4 and len(steps) > 0 and v.massing == "shoulders" and len(set(whole)) == 1
    if len(top) > 4 and not shoulders:
        steps = [t for t in steps if t is not shaft[1]]
    seen["setback_count"] = len(steps)
    base = sum(z < shaft[0].hi[2] - EPS for z, _ in plan.storeys)
    # a shaft rises from a low block: one whose first step is higher up is a tower with a setback
    low = max(round((0.27 + v.setback_shift) * n), base + STEP_STOREYS)
    high = steps and v.massing == "shaft" and abs(plan.storeys[min(low, n - 1)][0] - steps[0].lo[2]) > EPS
    seen["massing"] = ("slab" if not steps else "shoulders" if shoulders else "setbacks" if high
                       else v.massing if v.massing in ("setbacks", "shaft") else "setbacks or shaft")
    ys = [(t.lo[1], t.hi[1]) for t in shaft]
    seen["rear_flat"] = ys[-1][0] > ys[0][0] + EPS and ys[-1][1] > ys[0][1] - EPS
    shares = (0.27, 0.8) if v.massing == "shaft" else [share for share, _ in STYLES[STYLE].setbacks]
    heights = [max(round((share + v.setback_shift) * n), base + STEP_STOREYS) for share in shares]
    fits = all(any(abs(plan.storeys[at][0] - t.lo[2]) < EPS for at in heights if at < n) for t in steps)
    seen["setback_shift"] = v.setback_shift if steps and fits else 0.0
    seen["corner"] = "stepped" if len(top) > 4 else "square"
    k = 0 if w <= d else 1
    ends = [min(p[k] for p in top), max(p[k] for p in top)]
    cuts = [min(abs(p[k] - end) for p in top if abs(p[1 - k] - side) < EPS)
            for end in ends for side in (min(p[1 - k] for p in top), max(p[1 - k] for p in top))]
    seen["corner_size"] = max(cuts) / min(w, d)

    # the top
    seen["crown"] = ("pyramid" if "spire" in tags else "lantern" if "cap" in tags else "parapet" if not blocks
                     else "ziggurat" if any(b.tag == "slot" and b.role == "trim" and b.lo[2] < roof + 3
                                            for b in plan.parts) else "fins")
    mast, bulkhead = parts.get("mast", ()), parts.get("bulkhead", ())
    if mast:
        seen["mast"] = (max(b.hi[2] for b in mast) - min(b.lo[2] for b in mast)) / roof
    seen["bulkhead"] = bool(bulkhead)
    if bulkhead:
        middles = [(b.lo[i] + b.hi[i]) / 2 - (row[0][0] + row[-1][1]) / 2 for b in bulkhead
                   for i, row in enumerate((rows[len(shaft) - 1, "front"], rows[len(shaft) - 1, "left"]))]
        seen["bulkhead_pos"] = (0.5, 0.5) if max(map(abs, middles)) < 0.01 else "off the middle"
    seen["raised_parapet"] = any(b.lo[2] <= roof + EPS and b.hi[2] > roof + PARAPET + EPS
                                 for b in parts.get("parapet", ()))

    # windows
    if windows:
        z, h = plan.storeys[-1]
        high = [o for o in windows if o.z0 > z]
        a_bay = {sum(o.face == face for o in high) / len(rows[len(shaft) - 1, face]) for face in FACES
                 if plan.levels[face] != "blank" and (n > 1 or plan.levels[face] == "plain")}
        seen["rhythm"] = next((name for name, r in RHYTHMS.items() if {r[0]} == a_bay), f"{a_bay} a bay")
        seen["window_width"] = min(o.u1 - o.u0 for o in windows)
        seen["sill"] = min(o.z0 for o in high) - z
        seen["head"] = z + h - max(o.z1 for o in high)
        framed = [o for o in windows if plan.levels[o.face] == "full"]
        if framed:
            o, half = framed[0], (w / 2, d / 2)
            want = within_opening(glaze((-half[0], -half[1], 0.0), (*half, roof), o, v.window), o)
            drawn = within_opening(parts["window"], o)
            seen["window"] = v.window if drawn == want and v.window in STYLES[STYLE].windows else "another"
    if shops:
        # a shop window has one piece of transom to each pane
        low = [b for b in parts["window"] if b.hi[2] < shops[0].z1 + EPS]
        seen["shopfront_panes"] = min(sum(role == "frame" and z0 > o.z0 + 0.5 and z1 < o.z1 - 0.1
                                          for role, _, _, z0, z1 in within_opening(low, o)) for o in shops)

    # stone and metal
    ribs = sorted((_normal(b), round(b.lo[_normal(b)], 4), b.lo[2], b.lo[1 - _normal(b)], b.hi[1 - _normal(b)])
                  for b in parts.get("pier", ()) if _normal(b) is not None and abs(_out(b) - RIB_OUT) < EPS)
    close = any(a[:3] == b[:3] and b[3] - a[4] < a[4] - a[3] for a, b in zip(ribs, ribs[1:]))
    seen["pier"] = ("prow" if any(q.tag == "pier" for q in plan.quads) else "fluted" if close
                    else "ribbed" if ribs else "flat" if full or blocks else "none")
    relief = {round(_out(b), 3) for b in parts.get("relief", ())}
    seen["spandrel"] = ("chevron" if any(q.tag == "relief" for q in plan.quads) else "panel" if len(relief) > 1
                        else "ribbed" if relief else "plain" if full else "none")
    if doors:
        jambs = sum(b.lo[2] == 0.0 for b in parts["portal"])
        flutes = sum(b.lo[2] == 0.5 for b in parts["portal"])
        seen["portal"] = "stepped" if jambs == 6 else "fluted" if flutes else "corbelled"
        pulls = [q for q in plan.quads if q.tag == "door" and {round(p[2], 2) for p in q.pts} == {0.85, 1.55}
                 and max(p[0] for p in q.pts) - min(p[0] for p in q.pts) > 0.03]
        seen["door"] = "double" if len(pulls) > 1 else "single"
        seen["lobby_doors"] = "swing" if pulls else "revolving"
    return seen


def _variant_problem(plan, parts):
    """A field of `variants` that is not what was built, or None. A field no part here shows
    must be empty: a new one that a deco tower has is added to `_shown`."""
    if plan.variants.crown != "parapet" and plan.spec.floors < CROWN_FLOORS:
        return Problem("crown", "on too few floors", f"a {plan.variants.crown} on {plan.spec.floors}")
    seen = _shown(plan, parts)
    for f in fields(plan.variants):
        said = getattr(plan.variants, f.name)
        built = seen.get(f.name, nothing(said))
        near = isinstance(said, float) and isinstance(built, (int, float)) and abs(said - built) < 1.1e-3
        if said != built and not near:
            return Problem(f.name, SAID, f"they say {said}, the parts {built}")
    return None


def deco_problem(plan):
    """The first rule a deco tower's plan breaks, or None."""
    parts = by_tag(plan)
    if "" in parts or any(not q.tag for q in plan.quads):
        return Problem("part", "has no tag", "one of the plan's boxes or quads")
    for t in plan.tiers:
        if any(abs(a[0] - b[0]) + abs(a[1] - b[1]) < 0.2 for a, b in edges(t.outline)):
            return Problem("tier", "a sliver of a wall", f"in the outline {t.outline}")
    for o in plan.openings:
        if min(o.u1 - o.u0, o.z1 - o.z0) < WINDOW_MIN:
            return Problem(o.kind, "is a slit", f"{o}")
    # the panes and bars of a window stand in planes of their own behind the wall: one storey
    # of them is enough, as the rest are copies
    z = sum(plan.storeys[min(1, len(plan.storeys) - 1)])
    bare = replace(plan, parts=tuple(b for b in plan.parts if b.tag != "window" or b.lo[2] < z))
    return (lot_problem(bare) or quad_problem(bare) or _standing_problem(plan, parts)
            or _open_problem(parts) or _gap_problem(plan, parts) or _crossing_problem(parts)
            or _entrance_problem(plan) or _variant_problem(plan, parts) or plane_problem(bare))
