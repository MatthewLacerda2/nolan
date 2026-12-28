"""The rules of what a pedestrian walks past on a row building: shops, awnings, doors, stoops and
cornices. `street_problem` gives the first one a plan breaks, a lot's own among them."""
import itertools
import math
from dataclasses import fields, replace

from core.rules import Problem, bound, box_of, boxes_meet, unheld

from ..cornice import PROFILES
from ..glazing import glaze
from ..plan import DOOR_BACK
from ..shopfront import AWNING_LOW, AWNINGS, GLASS_AT, SKIRT
from ..stoop import TREAD_MIN
from ..styles import STYLES
from .lot import EPS, SAID, lot_problem, nothing, quad_problem, within_opening
from .planes import plane_problem
from .roof import KINDS, roof_problem, side_wall_problem

HAIR = 0.004                # parts that go into each other by less touch, m
TOUCH = 0.012               # a part this near another is fixed to it, m
ESCAPE_GAP = 0.06           # a fire escape's ladder hangs this near the platform's edge at most, m
WALL = 0.02                 # what fills a hole reaches this far past it at most, m
RHYTHMS = ("uniform", "wide_center", "paired_outer")
CAPPED = ("cornice", "teeth", "course", "water_table", "surround", "pier", "sign", "lamp", "canopy")
# every kind of part there is on a front, and with which others it is joined: any other two must never
# run through each other. A new tag goes in here, or the sweep fails
JOINED = {
    "escape": (), "awning": ("awning_frame", "shop"), "awning_frame": ("shop",), "lamp": ("sign",),
    "sign": (), "shop": (), "pier": ("course",), "door": ("surround", "canopy", "stoop"),
    "surround": ("stoop",), "canopy": (), "stoop": ("under_door",), "under_door": (),
    "water_table": ("surround", "stoop", "door"), "course": (), "cornice": ("teeth", "parapet", "raised"),
    "teeth": ("parapet",), "parapet": ("raised", "side_parapet", "side_coping"), "raised": (),
    "side_parapet": ("side_coping", "cornice", "raised"), "side_coping": ("cornice", "raised"), "old_neighbour": (),
    **{kind: ("duct",) if kind == "unit" else () for kind in KINDS},      # roof.py holds them off each other
    "dressing": ("awning", "awning_frame", "escape"),       # the escape's bars slope: lot.py has their test
}
# what each of them hangs on or stands on: the wall (or the roof), a hole in it, its relief, the ground or another
# part. A new tag goes in here too, or the sweep fails
HELD = {
    "escape": ("wall",), "awning": ("awning_frame",), "awning_frame": ("wall",), "lamp": ("sign",),
    "sign": ("wall",), "shop": ("hole",), "pier": ("ground",), "door": ("hole",), "surround": ("hole",),
    "canopy": ("wall",), "stoop": ("ground",), "under_door": ("ground",), "water_table": ("wall",),
    "course": ("wall",), "cornice": ("wall", "parapet", "raised"), "teeth": ("cornice",),
    "parapet": ("wall",), "raised": ("parapet",), "dressing": ("hole",),
    "side_parapet": ("wall",), "side_coping": ("side_parapet",), "old_neighbour": ("relief",),
    **dict.fromkeys(KINDS, ("wall",)),
}
FILLS = ("door", "shop")    # they stand inside their holes
APART = tuple((a, b) for a, b in itertools.combinations(JOINED, 2) if b not in JOINED[a] and a not in JOINED[b])
FRAMING = ("surround", "pier", "sign", "course", "water_table")      # what may not cover a hole
MOULDINGS = ("water_table", "course")       # they run along a wall, past what stands against it
WINDOW_MIN = 0.5


def _tags(plan):
    """The street parts of a plan by tag, each as its (lo, hi) box; and the quads by tag."""
    boxes, quads = {}, {}
    for q in plan.quads:
        quads.setdefault(q.tag, []).append(q)
        boxes.setdefault(q.tag, []).append((tuple(map(min, *q.pts)), tuple(map(max, *q.pts))))
    for b in plan.parts:
        if b.tag:
            boxes.setdefault(b.tag, []).append((b.lo, b.hi))
    for s in plan.solids:
        boxes.setdefault(s.tag, []).append(box_of(s.mesh.verts))
    return boxes, quads


def _held_problem(plan, boxes):
    """A part that floats: a piece of it touches nothing that HELD names, not even through the part's
    other pieces, or it has left its hole. Or None."""
    holes = [_hole(plan, o) for o in plan.openings]
    fixed = {"wall": [(t.lo, t.hi) for t in plan.tiers], "hole": holes,
             "relief": [(c.lo, c.hi) for c in plan.tiers[-1].cutters],
             "ground": [((-1e3, -1e3, -1.0), (1e3, 1e3, 0.0))]}
    for tag, pieces in boxes.items():
        if tag not in HELD:
            return Problem(tag, "not in HELD", "the table says nowhere what holds it")
        on = [box for h in HELD[tag] for box in fixed.get(h) or boxes.get(h, ())]
        left = unheld(on, pieces, -ESCAPE_GAP if tag == "escape" else -TOUCH)
        if left:
            return Problem(tag, "is held by nothing", f"a piece at {left[0]} is off the {' and the '.join(HELD[tag])}")
        if tag in FILLS:
            for lo, hi in pieces:
                if not any(a[0] - WALL <= lo[0] and hi[0] <= b[0] + WALL and a[2] - WALL <= lo[2]
                           and hi[2] <= b[2] + WALL for a, b in holes):
                    return Problem(tag, "is held by nothing", f"a piece at {(lo, hi)} is out of its hole")
    return None


def _hole(plan, o):
    """The box an opening cuts out of the wall."""
    w2, d2, r = plan.spec.width / 2, plan.spec.depth / 2, o.recess
    lo, hi = {"front": ((o.u0, -d2), (o.u1, r - d2)), "back": ((o.u0, d2 - r), (o.u1, d2)),
              "left": ((-w2, o.u0), (r - w2, o.u1)), "right": ((w2 - r, o.u0), (w2, o.u1))}[o.face]
    return (*lo, o.z0), (*hi, o.z1)


def _apart_problem(plan, boxes):
    """Two parts that run through each other, or None."""
    bounds = {tag: bound(all_) for tag, all_ in boxes.items()}
    unknown = set(boxes) - set(JOINED)
    if unknown:
        return Problem(sorted(unknown)[0], "not in JOINED",
                       f"the parts {sorted(unknown)} say nowhere what they are joined with")
    for one, other in APART:
        if one not in boxes or other not in boxes:
            continue
        a_all, b_all = boxes[one], boxes[other]
        if "awning" in (one, other):   # its slope fills little of the box round it: what is over it is clear
            cloth, rest = (a_all, b_all) if one == "awning" else (b_all, a_all)
            rest = [b for b in rest if b[0][2] < max(hi[2] for _, hi in cloth) - 0.05]
            a_all, b_all = (a_all, rest) if one == "awning" else (rest, b_all)
        if not a_all or not b_all or not _into(bounds[one], bounds[other]):
            continue
        a_all = [a for a in a_all if _into(a, bounds[other])]
        b_all = [b for b in b_all if _into(b, bounds[one])]
        for a in a_all:
            for b in b_all:
                if _into(a, b):
                    return Problem(one, "runs through another part", f"{a} runs through the {other} {b}")
    return None


def _into(a, b):
    """Whether two boxes go into each other by more than a hair."""
    return boxes_meet(a, b, HAIR)


def _view_problem(plan, boxes):
    """A part that stands in a window, or None. A fire escape may hang in
    front of one, and an awning over it."""
    wall = -plan.spec.depth / 2
    front = [o for o in plan.openings if o.face == "front"]
    windows = [((o.u0, wall - 0.6, o.z0), (o.u1, wall - 0.001, o.z1)) for o in front if o.kind == "window"]
    holes = [((o.u0, wall - 0.6, o.z0), (o.u1, wall - 0.001, o.z1)) for o in front if o.kind != "window"]
    for tag, parts in boxes.items():
        if tag in ("escape", "awning", "awning_frame"):
            continue
        near = [b for b in parts if b[0][1] < wall - 0.001]
        if not near:
            continue
        around = bound(near)
        for what, spots in (("window", windows), ("hole", holes if tag in FRAMING else ())):
            for spot in spots:
                for b in near if _into(around, spot) else ():
                    if _into(b, spot):
                        return Problem(tag, f"in front of the {what}", f"{b} before {spot}")
    return None


def _door_problem(plan, boxes):
    """A door too small to use or with something in the way of it, or None."""
    wall = -plan.spec.depth / 2
    door = next((o for o in plan.openings if o.kind == "door"), None)
    if bool(door) != (plan.levels["front"] == "full") or bool(plan.entrance) != bool(door):
        return Problem("door", "not one in a full front", f"{door} in a {plan.levels['front']} front")
    ways = []
    if door:
        if door.u1 - door.u0 < 0.95 or door.z1 - door.z0 < 2.1:
            return Problem("door", "is too small", f"{door}")
        floor = plan.stoop.height if plan.stoop else 0.0
        if abs(door.z0 - floor) > 0.06:
            return Problem("door", "not at the top of its steps", f"{door} over {floor}")
        # clear as far as a landing goes: past it are the railings of a side flight
        out = 0.85 if plan.stoop and plan.stoop.kind == "side" else 2.4
        ways.append((door.u0 + 0.02, door.u1 - 0.02, -0.1, out, door.z0))
    for shop in plan.shops:
        if shop.layout != "shutter":
            if shop.door_u1 - shop.door_u0 < 0.85 or not shop.u0 - EPS < shop.door_u0 < shop.door_u1 < shop.u1 + 1e-4:
                return Problem("shop", "its door is too small or outside it", f"{shop}")
            ways.append((shop.door_u0 + 0.05, shop.door_u1 - 0.05, 0.12 - shop.door_depth, 2.4, 0.05))
    for a, b, off0, off1, z in ways:
        way = (a, wall - off1, z + 0.02), (b, wall - off0, z + 2.0)
        for tag, parts in boxes.items():
            for p in parts:
                if _into(p, way):
                    return Problem(tag, "in the way of the door", f"{p} at {way}")
    return None


def _stoop_problem(plan, boxes):
    """Steps too steep to climb or outside their lot, or None."""
    s = plan.stoop
    if bool(s) != bool(plan.entrance and plan.variants.base_height):
        return Problem("stoop", "not where the floor is raised", f"{s} up to {plan.variants.base_height}")
    if s:
        rise, half = s.height / s.steps, plan.spec.width / 2
        treads = {round(p[2], 4) for q in plan.quads if q.tag == "stoop" and q.role == "trim" for p in q.pts}
        if not 0.14 < rise < 0.21 or not all(
                any(abs(z - k * rise) < 1e-3 for z in treads) for k in range(1, s.steps + 1)):
            return Problem("stoop", "its steps are too high or too low", f"{rise:.3f} m, at {sorted(treads)}")
        lo, hi = bound([b for tag in ("stoop", "under_door") for b in boxes.get(tag, ())])
        seen = lo[0], hi[0], -plan.spec.depth / 2 - lo[1]
        if any(abs(a - b) > 2e-3 for a, b in zip(seen, (s.u0, s.u1, s.out))):
            return Problem("stoop", "is not what the plan says it covers", f"{s} covers {seen}")
        if s.u0 < -half - EPS or s.u1 > half + EPS or s.out > plan.allowance + EPS:
            return Problem("stoop", "leaves its lot", f"{s}")
        if (s.out if s.kind == "straight" else s.u1 - s.u0) < (s.steps - 1) * TREAD_MIN:
            return Problem("stoop", "is too steep", f"{s}")
    return None


def _width_problem(plan):
    """A window narrower than a real one, or None. An attic's are 0.8 of the others."""
    attic = plan.storeys[-1][0] if plan.variants.attic else math.inf
    for o in plan.openings:
        if o.kind == "window" and o.u1 - o.u0 < WINDOW_MIN * (0.8 if o.z0 > attic else 1.0) - EPS:
            return Problem("window", "is a slit", f"{o}")
    return None


def _awning_problem(plan):
    """An awning that a walker would hit, or None."""
    for q in plan.quads:
        if q.tag == "awning_frame" and min(p[2] for p in q.pts) < AWNING_LOW - 0.04:
            return Problem("awning_frame", "is too low", f"{q.pts}")
        if q.tag == "awning" and min(p[2] for p in q.pts) < AWNING_LOW - SKIRT - EPS:
            return Problem("awning", "is too low", f"its skirt {q.pts}")
    return None


def _end_problem(plan, quads):
    """A run of moulding open at an end, or None: the faces that look left and the ones that look
    right are as large. (Past a full side a cornice goes on round the corner.)"""
    if "full" in (plan.levels["left"], plan.levels["right"]):
        return None
    for tag in CAPPED:
        left = right = 0.0
        for q in quads.get(tag, ()):
            a, b, c, d = q.pts
            x = ((c[1] - a[1]) * (d[2] - b[2]) - (c[2] - a[2]) * (d[1] - b[1])) / 2
            if x > 0:
                right += x
            else:
                left -= x
        if abs(left - right) > 1e-3 * max(1.0, left):
            return Problem(tag, "open at an end", f"{left:.4f} m2 look left, {right:.4f} right")
    return None


def _flush_problem(plan):
    """A face of another material lying in the plane of a wall, outside the wall's holes, or None."""
    w2, d2 = plan.spec.width / 2, plan.spec.depth / 2
    top = max(t.hi[2] for t in plan.tiers)
    planes = ((1, -d2, "front"), (1, d2, "back"), (0, -w2, "left"), (0, w2, "right"))
    for q in plan.quads:
        for axis, at, face in planes:
            along, end = [p[1 - axis] for p in q.pts], d2 if axis == 0 else w2
            if (all(abs(p[axis] - at) < 5e-4 for p in q.pts) and min(p[2] for p in q.pts) < top - 1e-3
                    and max(along) > -end + 1e-3 and min(along) < end - 1e-3):
                a, b, c, d = q.pts
                u = 1 - axis
                turn = (c[u] - a[u]) * (d[2] - b[2]) - (c[2] - a[2]) * (d[u] - b[u])
                outward = turn * (1 if face in ("front", "right") else -1)
                if outward > 1e-6:
                    return Problem(q.tag, "lies in a wall", f"{q.pts} in the {face} one")
    return None


def _doubled_problem(plan):
    """A moulding with a face in the plane of another part's, one over the other, or None: they flicker though
    they are of one material, which `plane_problem` lets pass."""
    for moulding in MOULDINGS:
        own = [q for q in plan.quads if q.tag == moulding]
        if not own:
            continue
        low, high = (end(p[2] for q in own for p in q.pts) for end in (min, max))
        near = {}           # by role, what `plane_problem` tells apart
        for kind, items in (("quads", plan.quads), ("parts", plan.parts)):
            for item in items:
                zs = [p[2] for p in (item.pts if kind == "quads" else (item.lo, item.hi))]
                if item.tag not in MOULDINGS and min(zs) < high + 1e-3 and max(zs) > low - 1e-3:
                    near.setdefault(item.tag, {"quads": [], "parts": []})[kind].append(replace(item, role=item.tag))
        own = [replace(q, role=moulding) for q in own]
        for other, drawn in near.items():
            both = replace(plan, tiers=(), solids=(), parts=drawn["parts"], quads=own + drawn["quads"])
            if found := plane_problem(both):
                return Problem(other or "window", "lies in one plane with a moulding", f"the {moulding}: {found.detail}")
    return None


def _corner_problem(plan):
    """Two openings of neighbouring faces that run into each other behind the corner, or None."""
    w2 = plan.spec.width / 2
    for one in ("front", "back"):
        for other in ("left", "right"):
            end = w2 if other == "right" else -w2
            near = [o for o in plan.openings if o.face == one and min(abs(o.u0 - end), abs(o.u1 - end)) < 1.0]
            for o in near:
                for q in plan.openings:
                    if q.face == other and _into(_hole(plan, o), _hole(plan, q)):
                        return Problem(o.kind, "meets another behind the corner", f"{o} and {q}")
    return None


# ---------- what was built ---------------------------------------------------

def _near(plan, off):
    """The y of a plane `off` out from the front."""
    return round(-plan.spec.depth / 2 - off, 3)


def _facing(quads, role, y):
    """The quads of a role that face the street in the plane y, as (u0, u1, z0, z1)."""
    out = []
    for q in quads:
        if q.role == role and all(abs(p[1] - y) < 2e-3 for p in q.pts):
            us, zs = [p[0] for p in q.pts], [p[2] for p in q.pts]
            out.append((min(us), max(us), min(zs), max(zs)))
    return out


def _door_shown(plan, quads, seen):
    o = next(o for o in plan.openings if o.kind == "door")
    parts = [q for q in quads["door"] if q.tag == "door"]
    seen["entrance_side"] = int(o.uc > 1e-6)
    if "canopy" in quads:       # the towers' swing doors under their transom
        pulls = [q for q in parts if {round(p[2] - o.z0, 2) for p in q.pts} == {0.85, 1.55}
                 and max(p[0] for p in q.pts) - min(p[0] for p in q.pts) > 0.03]
        seen.update(lobby_doors="swing", door="double" if len(pulls) > 1 else "single",
                    door_style="full_glass", transom="light")
        return
    leaf = -DOOR_BACK - 0.03
    plates = [q for q in _facing(parts, "metal", _near(plan, leaf + 0.012)) if q[3] - q[2] > 0.2]
    seen["door"] = "double" if len(plates) == 2 else "single"
    rows = len({round(z, 3) for _, _, z, _ in _facing(parts, "door", _near(plan, leaf - 0.015))})
    top = max(z for *_, z in _facing(parts, "door", _near(plan, leaf)))
    glass = [q for q in quads["door"] if q.role == "glass"]
    lights = [min(p[2] for p in q.pts) for q in glass if max(p[2] for p in q.pts) < top + EPS]
    seen["door_style"] = ({3: "six_panel", 2: "four_panel"}.get(rows) if not lights
                          else "half_glass" if min(lights) - o.z0 > 0.7 else "full_glass")
    over = [q for q in glass if min(p[2] for p in q.pts) > top]
    seen["transom"] = ("none" if not over else "bars" if _facing(parts, "frame", _near(plan, leaf)) else "light")
    out = quads.get("surround")
    if out:
        far = -plan.spec.depth / 2 - min(p[1] for q in out for p in q.pts)
        sloped = any(abs(q.pts[0][2] - q.pts[1][2]) > 0.1 and q.pts[0][1] == q.pts[1][1]
                     and q.pts[0][0] != q.pts[1][0] for q in out)
        seen["surround"] = "pediment" if sloped else "hood" if far > 0.4 else "pilasters" if far > 0.2 else "architrave"


def _shops_shown(plan, quads, boxes, seen):
    layouts, signs, awnings = [], [], []
    wall = -plan.spec.depth / 2

    def within(tag, o):
        return [q for q, b in zip(quads.get(tag, ()), boxes.get(tag, ()))
                if b[0][0] > o.u0 - 0.25 and b[1][0] < o.u1 + 0.25]

    for o in (o for o in plan.openings if o.kind == "shopfront"):
        parts = within("shop", o)
        doors = [p for q in parts if q.role == "door" for p in q.pts]
        slant = any(abs((q.pts[1][0] - q.pts[0][0]) * (q.pts[1][1] - q.pts[0][1])) > 1e-3 for q in parts
                    if q.role == "glass")
        deep = bool(doors) and max(p[1] for p in doors) - wall > GLASS_AT + 0.5
        middle = bool(doors) and abs(min(p[0] for p in doors) + max(p[0] for p in doors) - o.u0 - o.u1) < 0.01
        layouts.append("shutter" if any(q.role == "shutter" for q in parts) else "no door" if not doors
                       else "splayed" if slant else "flush" if not deep else "centre" if middle else "side")
        sign = [p for q in within("sign", o) for p in q.pts]
        signs.append("lamps" if within("lamp", o) else "none" if not sign
                     else "box" if wall - min(p[1] for p in sign) > 0.2 else "board")
        cloth = within("awning", o)
        far = wall - min((p[1] for q in cloth for p in q.pts), default=wall)
        ends = any(len({round(p[0], 4) for p in q.pts}) == 1 for q in cloth)
        awnings.append("none" if not cloth else next(
            (k for k, out in AWNINGS.items() if abs(out - far) < 0.01 and (k != "open") == ends), "another"))
    seen.update(ground_shops=bool(layouts), shops=tuple(layouts), signs=tuple(signs), awnings=tuple(awnings))


def _shown(plan, boxes, quads):
    """What the parts, tiers and openings show of each field of `Variants` a row building has."""
    v, n, spec = plan.variants, plan.spec.floors, plan.spec
    full = [f for f, level in plan.levels.items() if level == "full"]
    windows = [o for o in plan.openings if o.kind == "window"]
    rows = {face: row for i, face, row in plan.bays if i == len(plan.tiers) - 1}
    top = max(t.hi[2] for t in plan.tiers)
    floor = plan.storeys[0][0]
    seen = {"massing": "slab", "ground_height": plan.storeys[0][1],
            "storey_height": plan.storeys[1][1] if n > 1 else 0.0,
            "bay_width": min(b - a for row in rows.values() for a, b in row)}
    water = [p[2] for q in quads.get("water_table", ()) for p in q.pts]
    seen["base_height"] = max(water) if water else floor
    if n >= 4:
        seen["attic"] = abs(plan.storeys[-1][1] - 0.8 * plan.storeys[-2][1]) < 2e-3
    if "door" in quads:
        _door_shown(plan, quads, seen)
    _shops_shown(plan, quads, boxes, seen)

    if "stoop" in quads:
        steps = quads["stoop"]
        lo, hi = bound(boxes["stoop"])
        door = next(o for o in plan.openings if o.kind == "door")
        seen["stoop"] = "straight" if abs(lo[0] + hi[0] - 2 * door.uc) < 0.01 else "side"
        # a baluster is a ring of six leaning faces
        turned = sum(len({round(p[0], 4) for p in q.pts}) == 4 and q.role == "trim" for q in steps)
        seen["railing"] = "iron" if any(q.role == "metal" for q in steps) else "balustrade" if turned else "solid"
        seen["under_door"] = "under_door" in quads

    # the top
    out = max((max(-spec.width / 2 - lo[0], hi[0] - spec.width / 2, -spec.depth / 2 - lo[1], hi[1] - spec.depth / 2)
               for lo, hi in boxes.get("cornice", ())), default=None)
    seen["cornice"] = "none" if "parapet" not in boxes else "parapet" if out is None else next(
        (name for name, line in PROFILES.items() if abs(max(o for o, _ in line) - out) < 2e-3), "another")
    if seen["cornice"] == "bracketed":
        axis = 0 if "front" in full or "back" in full else 1
        # the scrolls' lowest edges, by their middles
        feet = [b for b in boxes["teeth"] if abs(b[1][2] - top - 0.12) < 1e-4 and b[1][axis] - b[0][axis] > 0.1
                and b[1][axis] - b[0][axis] < 0.14]
        side = [b for b in feet if abs(b[0][1 - axis] - feet[0][0][1 - axis]) < 0.4]
        middles = sorted({round((b[0][axis] + b[1][axis]) / 2, 3) for b in side})
        seen["paired"] = min(b - a for a, b in zip(middles, middles[1:])) < 0.3
    seen["raised_parapet"] = "raised" in boxes
    seen["rooftop"] = tuple(sorted(set(boxes) & set(KINDS)))
    levels = sorted({round(z + h, 3) for z, h in plan.storeys[:-1]})
    at = {round(p[2], 3) for q in quads.get("course", ()) for p in q.pts}
    # the one over shops is lower under an escape's brackets
    placed = [k for k, z in enumerate(levels) if any(abs(z - x) < 0.021 or k == 0 and abs(z - 0.6 - x) < 1e-3
                                                     for x in at)]
    seen["courses"] = ("none" if not placed else "ground" if placed == [0] else "every" if len(placed) == n - 1
                       else "alternate" if placed == list(range(0, n - 1, 2)) else "another")
    if "pier" in quads:
        shafts = {round(-spec.depth / 2 - p[1], 3) for q in quads["pier"] for p in q.pts}
        seen["pier"] = "fluted" if 0.115 in shafts else "panelled" if 0.11 in shafts else "flat"

    # windows and bays
    row = rows["front"]
    door = next((o for o in plan.openings if o.kind == "door"), None)
    widths = [b - a for a, b in row if not (door and a - 1e-3 < door.uc < b + 1e-3)]
    if len(row) >= 3 and widths and max(widths) - min(widths) > 0.01:
        ends = [b - a for a, b in (row[0], row[-1]) if not (door and a - 1e-3 < door.uc < b + 1e-3)]
        seen["rhythm"] = "paired_outer" if max(ends) > min(widths) + 0.01 else "wide_center"
    else:       # a wide middle bay with the door in it, or outer bays with nothing between but the door
        seen["rhythm"] = v.rhythm if len(row) >= 3 and door and v.rhythm in RHYTHMS else "uniform"
    if windows:
        seen["window_width"] = min(o.u1 - o.u0 for o in windows)
        st = STYLES[spec.archetype]
        k = 1 if n > 1 else 0
        z, h = plan.storeys[k]
        z, h = (z, h) if k or st.basement else (z + v.base_height, h - v.base_height)
        spots = [o for o in windows if z < o.z0 < z + h]
        if spots:
            seen["sill"] = min(o.z0 for o in spots) - z
            taper = st.taper * k / (n - 1) if n > 1 else 0.0
            seen["head"] = z + h - max(o.z1 for o in spots) - taper
        else:       # only garden windows, whose sizes are their own
            seen["sill"], seen["head"] = v.sill, v.head
        dressed = [o for o in windows if o.face in full]
        if dressed:
            o, half = dressed[0], (spec.width / 2, spec.depth / 2)
            want = within_opening(glaze((-half[0], -half[1], 0.0), (*half, top), o, v.window), o)
            deep = 1 if o.face in ("front", "back") else 0       # a side window by the corner runs the other way
            drawn = within_opening([b for b in plan.parts if not b.tag and b.role != "trim"
                             and b.hi[deep] - b.lo[deep] < 0.4], o)
            seen["window"] = v.window if drawn == want and v.window in st.windows else "another"
            seen["lintel"] = next((o.variant for o in dressed if o.z0 > floor - EPS), "none")
        over = [o for o in windows if o.face == "front" and n > 1 and z < o.z0 < z + h]
        mid = len(row) // 2
        run = row[mid - 1 + len(row) % 2][0], row[mid][1]
        inside = [o for o in over if run[0] < o.uc < run[1]]
        seen["loft_triple"] = len(row) >= 3 and len(inside) == 1 and abs(
            inside[0].u1 - inside[0].u0 - min(run[1] - run[0] - 0.6, 4.2)) < 2e-4
        if seen["loft_triple"] and any(abs(o.u1 - o.u0 - inside[0].u1 + inside[0].u0) < 1e-3
                                       for o in over if o not in inside):
            seen["loft_triple"] = v.loft_triple      # the plain windows happen to be as wide
    for e in plan.escapes:
        side = -1 if e.face == "front" else 1
        seen["escape_front" if e.face == "front" else "escape_rear"] = True
        bays = sum(e.u0 - 1e-3 < a and b < e.u1 + 1e-3 for a, b in rows[e.face])
        seen["escape_bays"] = max(seen.get("escape_bays", 0), bays)
        ladder = [lo[0] for lo, hi in boxes["escape"] if lo[1] * side > 0 and lo[2] < 2.51 and hi[2] > lo[2] + 1.0]
        seen["escape_dir"] = int(ladder[0] < (e.u0 + e.u1) / 2) if ladder else v.escape_dir
    return seen


def _variant_problem(plan, boxes, quads):
    """A field of `variants` that is not what was built, or None. A field no part here shows must
    be empty: a new one that a row building has is added to `_shown`."""
    seen = _shown(plan, boxes, quads)
    for f in fields(plan.variants):
        said = getattr(plan.variants, f.name)
        built = seen.get(f.name, nothing(said))
        pairs = zip(said, built) if isinstance(said, tuple) and len(said) == len(built) else ((said, built),)
        if any(a != b and not (isinstance(a, float) and isinstance(b, (int, float)) and abs(a - b) < 2.1e-3)
               for a, b in pairs):
            return Problem(f.name, SAID, f"they say {said}, the parts {built}")
    return None


def street_problem(plan):
    """The first rule the street side of a row building breaks, or None."""
    boxes, quads = _tags(plan)
    if "" in quads:
        return Problem("part", "has no tag", "one of the plan's quads")
    # windows stand in planes of their own behind the wall, a storey a copy of the one below
    z = sum(plan.storeys[min(1, len(plan.storeys) - 1)])
    floors = {round(o.z0, 4) for o in plan.openings if o.kind != "window"}       # what stands on them
    bare = replace(plan, tiers=(), quads=tuple(q for q in plan.quads if q.tag != "escape" and not (
        len({round(p[2], 4) for p in q.pts} | floors) == len(floors))),
                   parts=tuple(b for b in plan.parts if b.tag not in ("", "dressing", "escape") or (
                       b.tag != "escape" and b.lo[2] < z and b.lo[1] < 0.19 - plan.spec.depth / 2)))
    return (lot_problem(plan) or quad_problem(plan) or _door_problem(plan, boxes) or _stoop_problem(plan, boxes)
            or _width_problem(plan) or _awning_problem(plan) or _held_problem(plan, boxes)
            or _apart_problem(plan, boxes) or _view_problem(plan, boxes) or _end_problem(plan, quads)
            or _flush_problem(plan) or _doubled_problem(plan) or _corner_problem(plan) or _variant_problem(plan, boxes, quads)
            or roof_problem(plan) or side_wall_problem(plan) or plane_problem(bare))
