"""The rules of the glass tower: `glass_problem` gives the first one a plan breaks."""
from core.rules import Problem, bound, boxes_meet, depth_inside

from ..lobby import DRUM_HEIGHT
from ..tower import KERB
from .lot import EPS, SAID, extents, lot_problem, quad_problem
from .planes import edges, outline_area, plane_problem

DOOR_MIN = 0.95             # one leaf
WALL_REACH = 0.8        # a corner fin's mitred edge is this far from the wall at most


def _tower_problem(plan, found):
    """The first way a glass tower's parts come apart, or None: a tier that does not stand
    on the one below, a column that misses the ground or the slab or is in the way of the
    entrance, a line of the grid off its wall or past its tier, a parapet or a piece of
    plant that stands on no roof, or plant that overlaps."""
    lobby, slab = plan.tiers[:2]
    n = plan.spec.floors
    if not all(2 <= m <= n - 3 for m in plan.mechanical) or bool(plan.mechanical) != (n >= 20):
        return Problem("mechanical floors", "not where they should be", f"{plan.mechanical} in {n} storeys")
    below, shaft = slab, [slab]
    plant_floors = {round(plan.storeys[m][0], 6) for m in plan.mechanical}
    for t in plan.tiers:
        if t is not lobby and outline_area(t.outline) <= 0 or any(
                abs(a[0] - b[0]) + abs(a[1] - b[1]) < 0.2 for a, b in edges(t.outline)):
            return Problem("tier", "inside out or with a sliver of a wall", f"the outline {t.outline}")
    for t in plan.tiers[2:]:
        if all(abs(t.lo[2] - s.hi[2]) > EPS for s in shaft[-2:]):
            return Problem("tier", "stands on nothing", f"at {t.lo[2]}")
        if any(depth_inside(p, below.outline) < -EPS for p in t.outline):
            return Problem("tier", "overhangs the one under it", f"at {t.lo[2]}")
        shaft.append(t)
        if round(t.lo[2], 6) not in plant_floors:       # plant floors are set in from the shaft
            below = t
    parts = {}
    for piece, (_, lo, hi) in zip(plan.parts + plan.quads, found[len(plan.tiers):]):
        parts.setdefault(piece.tag, []).append((lo, hi))
    if "" in parts:
        return Problem("part", "has no tag", f"{len(parts[''])} of the plan's boxes and quads")

    soffit = lobby.hi[2]
    columns = parts.get("column", [])
    if columns:
        for lo, hi in columns:
            shoe = lo[2] == 0 and hi[2] < 0.5
            if not (shoe or hi[2] == soffit) or lo[2] > 0.5:
                return Problem("column", "does not reach from the ground to the slab",
                               f"{lo} {hi}, the slab is at {soffit}")
            if any(depth_inside(p, slab.outline) < -EPS for p in (lo[:2], hi[:2])):
                return Problem("column", "not under the slab", f"{lo} {hi}")
    shoes = [(b.lo, b.hi) for b in plan.parts if b.tag == "column"]
    if any(boxes_meet(a, b, EPS) for i, a in enumerate(shoes) for b in shoes[:i]):
        return Problem("column", "runs into another", "their shoes overlap")
    if any(level == "full" for level in plan.levels.values()) != bool(columns):
        return Problem("column", "not where a face is full",
                       f"{len(columns)} columns for the levels {plan.levels}")
    if bool(plan.entrance) != (plan.levels["front"] == "full"):
        return Problem("door", "not one in a full front",
                       f"the entrance is {plan.entrance!r}, the front {plan.levels['front']}")
    if plan.entrance:
        canopy, doors = bound(parts["canopy"]), bound(parts["door"])
        if doors[1][2] > canopy[0][2] or canopy[1][2] > soffit:
            return Problem("canopy", "not between the doors and the slab", f"{canopy}, the doors {doors}")
        for c in columns:
            if boxes_meet(c, canopy, EPS) or boxes_meet(c, doors, EPS):
                return Problem("column", "in the way of the doors", f"at {c}")
        o = plan.openings[0]
        if o.u1 - o.u0 < DOOR_MIN or abs(o.u0 + o.u1) > 1e-3:
            return Problem("door", "too narrow or off the middle of the front", f"{o}")
        if o.u0 < canopy[0][0] - EPS or o.u1 > canopy[1][0] + EPS:
            return Problem("door", "wider than the canopy", f"{o}, the canopy {canopy}")
    for lo, hi in parts.get("hall", []):
        if lo[2] < -EPS or hi[2] > soffit + EPS:
            return Problem("hall", "leaves the lobby's height", f"{lo} {hi}")

    roof = plan.storeys[-1][0] + plan.storeys[-1][1]
    seen = {}
    for q, (_, lo, hi) in zip(plan.quads, found[len(plan.tiers) + len(plan.parts):]):
        if q.tag not in ("mullion", "fin", "line", "pane", "louvre"):
            continue
        z0, z1 = lo[2], hi[2]
        if z0 >= roof - EPS and q.tag != "louvre":
            continue             # up a parapet, a screen or a wedge's side
        # a mullion's top cap lies on the plane between two tiers: either may be its own
        own = [i for i, t in enumerate(shaft) if t.lo[2] - EPS <= z0
               and (z1 <= t.hi[2] + EPS or abs(t.hi[2] - roof) < EPS)]
        off = 1e9
        for i in own:
            for p in q.pts:
                key = (i, round(p[0], 4), round(p[1], 4))
                if key not in seen:
                    seen[key] = depth_inside(p, shaft[i].outline)
            depths = [seen[i, round(p[0], 4), round(p[1], 4)] for p in q.pts]
            off = min(off, max(max(depths), -min(depths) - WALL_REACH))
        if off > 1e-4:
            return Problem(q.tag, "off the wall", f"{q.pts} is on none of the tiers it could be")
    tops = {round(t.hi[2], 5) for t in plan.tiers}
    for lo, hi in parts.get("kerb", []):
        if round(lo[2], 5) not in tops and round(lo[2] - KERB, 5) not in tops:
            return Problem("kerb", "stands on no roof", f"{lo} {hi}")
    if any(lo[2] < roof - EPS for tag in ("parapet", "crown") for lo, _ in parts.get(tag, [])):
        return Problem("parapet", "starts below the roof", f"the roof is at {roof}")
    return (_upright_problem(plan, shaft, roof) or _plant_problem(plan, parts, shaft[-1])
            or _variant_problem(plan, parts, shaft, roof))


def _plant_problem(plan, parts, top):
    """Cooling units and the mast stand on the highest roof, inside it and clear of each other."""
    units = [(b.lo, b.hi) for b in plan.parts if b.tag == "plant" and b.role == "ac"]
    pieces = parts.get("plant", []) + parts.get("mast", [])
    if not pieces:
        return None
    if top.slope or abs(bound(pieces)[0][2] - top.hi[2]) > EPS:
        return Problem("plant", "not on the roof",
                       f"it stands at {bound(pieces)[0][2]}, the roof is at {top.hi[2]}")
    if any(depth_inside(p[:2], top.outline) < 0.3 for piece in pieces for p in piece):
        return Problem("plant", "hangs over the edge of its roof", f"at {top.hi[2]}")
    solids = units + ([bound(parts["mast"])] if "mast" in parts else [])
    for i, a in enumerate(solids):
        if any(boxes_meet(a, b, EPS) for b in solids[:i]):
            return Problem("plant", "runs into another", f"at {a}")
    return None


def _touch(a, b):
    return all(max(min(p[i] for p in a), min(p[i] for p in b))
               < min(max(p[i] for p in a), max(p[i] for p in b)) for i in (0, 1))


def _upright_problem(plan, shaft, roof):
    """An upright or a post of the crown that starts in mid-air, or None: where a tier starts, each
    of its uprights goes on from one below or stands over the tier below."""
    feet = {}
    walls = [t for t in shaft if t.lo[2] < roof - EPS]
    for q in plan.quads:
        if q.tag in ("mullion", "fin") and len({p[2] for p in q.pts}) == 1:
            spot = tuple(sorted((round(p[0], 4), round(p[1], 4)) for p in q.pts))
            facing = (q.pts[1][0] - q.pts[0][0]) * (q.pts[2][1] - q.pts[1][1]) - (
                q.pts[1][1] - q.pts[0][1]) * (q.pts[2][0] - q.pts[1][0])
            if facing < 0:
                feet.setdefault(round(q.pts[0][2], 5), []).append(spot)
        elif q.tag == "crown":
            for p in q.pts:
                if depth_inside(p, walls[-1].outline) < -1e-4:
                    return Problem("crown", "out over the roof's edge", f"a post or a rib at {p}")
    below = []
    plant_floors = {round(plan.storeys[m][0], 6) for m in plan.mechanical}
    for z in sorted(feet):
        # a plant floor is set in: what stands over it hangs from its own floor
        under = [t for t in shaft if t.hi[2] < z + EPS and round(t.lo[2], 6) not in plant_floors]
        ground = max(under, key=lambda t: t.hi[2]).outline
        def out(spot):          # how far it stands out from the tier below
            return -min(depth_inside(p, ground) for p in spot)

        for spot in feet[z]:
            deep = out(spot)
            if below and deep > 1e-4 and not any(
                    _touch(b, spot) and out(b) > deep - 1e-3 for b in below):
                return Problem("mullion", "starts in mid-air", f"over {spot} at {z}")
        below = feet[z]
    return None


def _variant_problem(plan, parts, shaft, roof):
    """A name in `variants` that is not what the parts show, or None."""
    v = plan.variants
    plant_floors = {round(plan.storeys[m][0], 6) for m in plan.mechanical}
    walls = [t for t in shaft if t.lo[2] < roof - EPS and round(t.lo[2], 6) not in plant_floors]
    steps = len({(t.lo[:2], t.hi[:2]) for t in walls}) - 1
    order = ("front", "right", "back", "left")
    free = sum(plan.levels[order[i]] == plan.levels[order[i - 1]] == "full" for i in range(4))
    edges = [(b[0] - a[0], b[1] - a[1]) for a, b in edges(walls[-1].outline)]
    slants = sum(abs(x) > EPS and abs(y) > EPS for x, y in edges)
    inward = sum(a[0] * b[1] - a[1] * b[0] < 0 for a, b in edges(edges))
    cut = free - (v.massing == "notch")
    rooms = sum(t.lo[2] > roof - EPS for t in shaft)
    doors = [q for q in plan.quads if q.tag == "door"]
    drum = any(all(abs(p[2] - DRUM_HEIGHT) < EPS for p in q.pts) for q in doors)
    grid = [t for t in ("fin", "mullion", "line") if t in parts]
    crowns = {"wedge": bool(shaft[-1].slope), "frame": "crown" in parts and not shaft[-1].slope,
              "screen": any(q.tag == "parapet" and q.role == "curtain" for q in plan.quads)}
    crown = next((c for c, seen in crowns.items() if seen), ("parapet", "louvred", "stepped")[min(rooms, 2)])
    column = ("none" if "column" not in parts else "round"
              if any(q.tag == "column" for q in plan.quads) else "square")
    flush = any(depth_inside(b.lo, shaft[0].outline) < 0.02 for b in plan.parts if b.tag == "column")
    ground = "none" if column == "none" else "piers" if flush else "arcade"
    seen = {"corner": "chamfer" if slants else
            "stepped" if inward > (v.massing == "notch") + 2 * (v.massing == "slot") else "square",
            "crown": crown, "column": column, "ground": ground,
            "lobby_doors": "none" if not doors else "revolving" if drum else "swing"}
    for name, built in seen.items():
        if getattr(v, name) != built:
            return Problem(name, SAID, f"they say {getattr(v, name)}, the parts {built}")
    if steps != {"setbacks": v.setback_count, "podium": 1}.get(v.massing, 0) or (
            v.massing == "setbacks") != bool(v.setback_count):
        return Problem("massing", SAID, f"they say {v.massing} ({v.setback_count}), the shaft has {steps} steps")
    if v.corner == "square" and inward != (v.massing == "notch") + 2 * (v.massing == "slot"):
        return Problem("massing", SAID, f"they say {v.massing}, the shaft has {inward} inward corners")
    if v.corner != "square" and cut < 1 or slants and slants != cut:
        return Problem("corner", SAID, f"{slants} corners are cut, of {cut}")
    if (v.curtain == "none") != (not grid) or (v.curtain == "fins") != ("fin" in parts):
        return Problem("curtain", SAID, f"they say {v.curtain}, the parts are {grid}")
    if bool(v.mast) != ("mast" in parts):
        return Problem("mast", SAID, f"they say one of {v.mast}")
    return None


def glass_problem(plan):
    """The first rule a glass tower's plan breaks, or None."""
    return (lot_problem(plan) or _tower_problem(plan, extents(plan)) or quad_problem(plan)
            or plane_problem(plan))
