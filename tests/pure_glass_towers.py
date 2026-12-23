"""Tests for the glass tower, without Blender: its own rules and its seed sweep.

    make test-pure T=tests/pure_glass_towers.py

The lot rules every building keeps come from tests/pure_buildings.py. A wide run by hand:

    python3 -m tests.pure_glass_towers 3000     # that many drawn specs, on every core
"""
import json
import multiprocessing
import sys
import time
import unittest
from dataclasses import replace
from unittest import mock

from families.buildings.curtain import CURTAINS
from families.buildings.lobby import DRUM_HEIGHT
from families.buildings.outline import cut_corners, inset, points, rectangle, ring
from families.buildings.plan import plan_building, plan_to_dict
from families.buildings.spec import DEPTH_RANGE, WIDTH_MIN, BuildingSpec
from families.buildings.styles import STYLES
from families.buildings.tower import KERB
from tests.pure_buildings import (EPS, LEVEL_CASES, _cross, _extents, _quad_problem, _sweep_problem,
                                  drawn_specs, sweep_specs)

SWEEP_SEEDS = 500           # at the default spec
DRAWN_SPECS = 500           # over every size and face level the tower accepts
DOOR_MIN = 0.95             # one leaf


def _edges(outline):
    return list(zip(outline, outline[1:] + outline[:1]))


def _depth_inside(p, outline):
    """Metres from `p` to the nearest edge of an outline, negative outside it."""
    inside, nearest = False, 1e9
    for (ax, ay), (bx, by) in _edges(outline):
        dx, dy = bx - ax, by - ay
        t = min(1.0, max(0.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / (dx * dx + dy * dy)))
        nearest = min(nearest, ((ax + t * dx - p[0]) ** 2 + (ay + t * dy - p[1]) ** 2) ** 0.5)
        if (ay > p[1]) != (by > p[1]) and p[0] < ax + (p[1] - ay) / dy * dx:
            inside = not inside
    return nearest if inside else -nearest


def _area(outline):
    return sum(a[0] * b[1] - a[1] * b[0] for a, b in _edges(outline)) / 2


def _overlap(a, b):
    return all(a[0][k] < b[1][k] - EPS and b[0][k] < a[1][k] - EPS for k in range(3))


def _bound(boxes):
    return tuple(map(min, zip(*(lo for lo, _ in boxes)))), tuple(map(max, zip(*(hi for _, hi in boxes))))


WALL_REACH = 0.8        # a corner fin's mitred edge is this far from the wall at most


def _tower_problem(plan, extents):
    """The first way a glass tower's parts come apart, or None: a tier that does not stand
    on the one below, a column that misses the ground or the slab or is in the way of the
    entrance, a line of the grid off its wall or past its tier, a parapet or a piece of
    plant that stands on no roof, or plant that overlaps."""
    lobby, slab = plan.tiers[:2]
    n = plan.spec.floors
    if not all(2 <= m <= n - 3 for m in plan.mechanical) or bool(plan.mechanical) != (n >= 20):
        return f"mechanical floors {plan.mechanical} in {n} storeys"
    below, shaft = slab, [slab]
    plant_floors = {round(plan.storeys[m][0], 6) for m in plan.mechanical}
    for t in plan.tiers:
        if t is not lobby and _area(t.outline) <= 0 or any(
                abs(a[0] - b[0]) + abs(a[1] - b[1]) < 0.2 for a, b in _edges(t.outline)):
            return f"the outline {t.outline} is turned inside out or has a sliver of a wall"
    for t in plan.tiers[2:]:
        if all(abs(t.lo[2] - s.hi[2]) > EPS for s in shaft[-2:]):
            return f"the tier at {t.lo[2]} stands on nothing"
        if any(_depth_inside(p, below.outline) < -EPS for p in t.outline):
            return f"the tier at {t.lo[2]} overhangs the one under it"
        shaft.append(t)
        if round(t.lo[2], 6) not in plant_floors:       # plant floors are set in from the shaft
            below = t
    parts = {}
    for piece, (_, lo, hi) in zip(plan.parts + plan.quads, extents[len(plan.tiers):]):
        parts.setdefault(piece.tag, []).append((lo, hi))
    if "" in parts:
        return f"{len(parts[''])} parts have no tag"

    soffit = lobby.hi[2]
    columns = parts.get("column", [])
    if columns:
        for lo, hi in columns:
            shoe = lo[2] == 0 and hi[2] < 0.5
            if not (shoe or hi[2] == soffit) or lo[2] > 0.5:
                return f"the column {lo} {hi} does not reach from the ground to {soffit}"
            if any(_depth_inside(p, slab.outline) < -EPS for p in (lo[:2], hi[:2])):
                return f"the column {lo} {hi} is not under the slab"
    shoes = [(b.lo, b.hi) for b in plan.parts if b.tag == "column"]
    if any(_overlap(a, b) for i, a in enumerate(shoes) for b in shoes[:i]):
        return "two columns run into each other"
    if any(level == "full" for level in plan.levels.values()) != bool(columns):
        return f"{len(columns)} columns for the levels {plan.levels}"
    if bool(plan.entrance) != (plan.levels["front"] == "full"):
        return "a full front without an entrance"
    if plan.entrance:
        canopy, doors = _bound(parts["canopy"]), _bound(parts["door"])
        if doors[1][2] > canopy[0][2] or canopy[1][2] > soffit:
            return f"the canopy {canopy} is not between the doors {doors} and the slab"
        for c in columns:
            if _overlap(c, canopy) or _overlap(c, doors):
                return f"the column {c} is in the entrance"
        o = plan.openings[0]
        if o.u1 - o.u0 < DOOR_MIN or abs(o.u0 + o.u1) > 1e-3:
            return f"the doors {o} are too narrow or off the middle of the front"
        if o.u0 < canopy[0][0] - EPS or o.u1 > canopy[1][0] + EPS:
            return f"the doors {o} are wider than the canopy {canopy}"
    for lo, hi in parts.get("hall", []):
        if lo[2] < -EPS or hi[2] > soffit + EPS:
            return f"{lo} {hi} leaves the lobby's height"

    roof = plan.storeys[-1][0] + plan.storeys[-1][1]
    seen = {}
    for q, (_, lo, hi) in zip(plan.quads, extents[len(plan.tiers) + len(plan.parts):]):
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
                    seen[key] = _depth_inside(p, shaft[i].outline)
            depths = [seen[i, round(p[0], 4), round(p[1], 4)] for p in q.pts]
            off = min(off, max(max(depths), -min(depths) - WALL_REACH))
        if off > 1e-4:
            return f"a {q.tag} {q.pts} is off the wall of every tier it could be on"
    tops = {round(t.hi[2], 5) for t in plan.tiers}
    for lo, hi in parts.get("kerb", []):
        if round(lo[2], 5) not in tops and round(lo[2] - KERB, 5) not in tops:
            return f"the kerb {lo} {hi} stands on no roof"
    if any(lo[2] < roof - EPS for tag in ("parapet", "crown") for lo, _ in parts.get(tag, [])):
        return "a parapet or a crown starts below the roof"
    return (_upright_problem(plan, shaft, roof) or _plant_problem(plan, parts, shaft[-1])
            or _variant_problem(plan, parts, shaft, roof))


def _plant_problem(plan, parts, top):
    """Cooling units and the mast stand on the highest roof, inside it and clear of each other."""
    units = [(b.lo, b.hi) for b in plan.parts if b.tag == "plant" and b.role == "ac"]
    pieces = parts.get("plant", []) + parts.get("mast", [])
    if not pieces:
        return None
    if top.slope or abs(_bound(pieces)[0][2] - top.hi[2]) > EPS:
        return f"the plant stands at {_bound(pieces)[0][2]}, the roof is at {top.hi[2]}"
    if any(_depth_inside(p[:2], top.outline) < 0.3 for piece in pieces for p in piece):
        return "plant hangs over the edge of its roof"
    solids = units + ([_bound(parts["mast"])] if "mast" in parts else [])
    for i, a in enumerate(solids):
        if any(_overlap(a, b) for b in solids[:i]):
            return f"plant overlaps at {a}"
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
                if _depth_inside(p, walls[-1].outline) < -1e-4:
                    return f"a post or a rib of the crown at {p} is out over the roof's edge"
    below = []
    plant_floors = {round(plan.storeys[m][0], 6) for m in plan.mechanical}
    for z in sorted(feet):
        # a plant floor is set in: what stands over it hangs from its own floor
        under = [t for t in shaft if t.hi[2] < z + EPS and round(t.lo[2], 6) not in plant_floors]
        ground = max(under, key=lambda t: t.hi[2]).outline
        def out(spot):          # how far it stands out from the tier below
            return -min(_depth_inside(p, ground) for p in spot)

        for spot in feet[z]:
            deep = out(spot)
            if below and deep > 1e-4 and not any(
                    _touch(b, spot) and out(b) > deep - 1e-3 for b in below):
                return f"the upright over {spot} starts in mid-air at {z}"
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
    edges = [(b[0] - a[0], b[1] - a[1]) for a, b in _edges(walls[-1].outline)]
    slants = sum(abs(x) > EPS and abs(y) > EPS for x, y in edges)
    inward = sum(a[0] * b[1] - a[1] * b[0] < 0 for a, b in _edges(edges))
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
    flush = any(_depth_inside(b.lo, shaft[0].outline) < 0.02 for b in plan.parts if b.tag == "column")
    ground = "none" if column == "none" else "piers" if flush else "arcade"
    seen = {"corner": "chamfer" if slants else
            "stepped" if inward > (v.massing == "notch") + 2 * (v.massing == "slot") else "square",
            "crown": crown, "column": column, "ground": ground,
            "lobby_doors": "none" if not doors else "revolving" if drum else "swing"}
    for name, built in seen.items():
        if getattr(v, name) != built:
            return f"variants say {name} is {getattr(v, name)}, the parts say {built}"
    if steps != {"setbacks": v.setback_count, "podium": 1}.get(v.massing, 0) or (
            v.massing == "setbacks") != bool(v.setback_count):
        return f"variants say {v.massing} ({v.setback_count}), the shaft has {steps} steps"
    if v.corner == "square" and inward != (v.massing == "notch") + 2 * (v.massing == "slot"):
        return f"variants say {v.massing}, the shaft has {inward} inward corners"
    if v.corner != "square" and cut < 1 or slants and slants != cut:
        return f"{slants} corners are cut, of {cut}"
    if (v.curtain == "none") != (not grid) or (v.curtain == "fins") != ("fin" in parts):
        return f"variants say the curtain wall is {v.curtain}, the parts are {grid}"
    if bool(v.mast) != ("mast" in parts):
        return f"variants say a mast of {v.mast}"
    return None


def _faces(plan):
    """(role, normal, corners) of every face a plan builds, a tier's top as the roof."""
    for t in plan.tiers:
        for a, b in _edges(t.outline):
            yield t.role, ((*a, t.lo[2]), (*b, t.lo[2]), (*b, t.hi[2]), (*a, t.hi[2]))
        if not t.slope:
            yield "roof", tuple((*p, t.hi[2]) for p in t.outline)
        yield t.role, tuple((*p, t.lo[2]) for p in reversed(t.outline))
    corners = {"-z": (0, 3, 2, 1), "+z": (4, 5, 6, 7), "-y": (0, 1, 5, 4), "+x": (1, 2, 6, 5),
               "+y": (2, 3, 7, 6), "-x": (3, 0, 4, 7)}
    for b in plan.parts:
        (x0, y0, z0), (x1, y1, z1) = b.lo, b.hi
        pts = ((x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
               (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1))
        for f in b.faces or corners:
            yield b.role, tuple(pts[i] for i in corners[f])
    for q in plan.quads:
        yield q.role, q.pts


def _shared_area(subject, clip):
    """Area common to a polygon and a convex one, both flat and counter-clockwise."""
    for (ax, ay), (bx, by) in _edges(clip):
        out = []
        side = [(bx - ax) * (y - ay) - (by - ay) * (x - ax) for x, y in subject]
        for i, p in enumerate(subject):
            j = i - 1
            if side[i] * side[j] < 0:
                t = side[j] / (side[j] - side[i])
                q = subject[j]
                out.append((q[0] + t * (p[0] - q[0]), q[1] + t * (p[1] - q[1])))
            if side[i] >= 0:
                out.append(p)
        subject = out
        if len(subject) < 3:
            return 0.0
    return _area(subject)


def _plane_problem(plan):
    """Two faces of different materials in one plane, facing the same way, that overlap: they
    would flicker. Or None."""
    planes = {}
    for role, pts in _faces(plan):
        if len(pts) == 4:
            a, b, c, d = pts
            n = _cross(c[0] - a[0], c[1] - a[1], c[2] - a[2], d[0] - b[0], d[1] - b[1], d[2] - b[2])
        else:               # a tier's flat top or bottom
            n = (0.0, 0.0, _area([p[:2] for p in pts]))
        size = (n[0] ** 2 + n[1] ** 2 + n[2] ** 2) ** 0.5
        if size < 1e-6:
            continue
        n = [x / size for x in n]
        p = pts[0]
        key = (*(round(x, 3) + 0.0 for x in n), round(p[0] * n[0] + p[1] * n[1] + p[2] * n[2], 3))
        planes.setdefault(key, {}).setdefault(role, []).append(pts)
    for (nx, ny, nz, offset), roles in planes.items():
        if len(roles) < 2 or (nz < -0.5 and abs(offset) < EPS):      # the underside, on the ground
            continue
        k = max(range(3), key=lambda i: abs((nx, ny, nz)[i]))
        i, j = ((1, 2), (2, 0), (0, 1))[k]
        flip = (nx, ny, nz)[k] < 0
        flat = []
        for role, polygons in roles.items():
            for pts in polygons:
                f = [(p[i], p[j]) for p in (reversed(pts) if flip else pts)]
                us, vs = [p[0] for p in f], [p[1] for p in f]
                flat.append((min(us), max(us), min(vs), max(vs), role, f))
        flat.sort(key=lambda f: f[:4])
        for m, a in enumerate(flat):
            for b in flat[m + 1:]:
                if b[0] >= a[1] - 1e-4:
                    break
                if a[4] == b[4] or b[2] >= a[3] - 1e-4 or a[2] >= b[3] - 1e-4:
                    continue
                subject, clip = (a[5], b[5]) if len(a[5]) > 4 else (b[5], a[5])
                area = _shared_area(subject, clip)
                if area > 1e-4:
                    return (f"{a[4]} and {b[4]} share {area:.4f} m2 of the plane {(nx, ny, nz, offset)}, "
                            f"near {max(a[0], b[0]):.3f}, {max(a[2], b[2]):.3f}")
    return None


def tower_problem(plan):
    """The first rule a glass tower's plan breaks, or None."""
    return (_sweep_problem(plan) or _tower_problem(plan, _extents(plan)) or _quad_problem(plan)
            or _plane_problem(plan))


def _forced_towers():
    """(overrides, spec) of glass towers: every massing with every corner and every top, the
    facade, the columns and the size going round, and party walls on some."""
    sizes = ((30.0, 28.0, 34), (WIDTH_MIN, DEPTH_RANGE[0], 9), (90.0, DEPTH_RANGE[1], 60),
             (18.0, 40.0, 20), (WIDTH_MIN, DEPTH_RANGE[1], 23), (90.0, DEPTH_RANGE[0], 5),
             (24.0, 24.0, 1))
    st = STYLES["glass_tower"]
    k = 0
    for massing in dict.fromkeys(st.massing):
        for corner in dict.fromkeys(st.corners):
            for crown in st.crowns:
                for curtain in st.curtains:
                    w, d, floors = sizes[k % len(sizes)]
                    levels = LEVEL_CASES[k % len(LEVEL_CASES)] if k % 3 == 0 else {}
                    yield ({"massing": (massing,), "corners": (corner,), "crowns": (crown,),
                            "curtains": (curtain,), "grounds": (st.grounds[k // 2 % 2],)},
                           BuildingSpec("glass_tower", w, d, floors, k, **levels))
                    k += 1


def check(spec):
    """None, or how the plan or the sidecar of `spec` fails."""
    try:
        plan = plan_building(spec)
        json.dumps(plan_to_dict(plan), allow_nan=False)
        return tower_problem(plan)
    except Exception as e:  # noqa: BLE001 - any raise is a seed to report
        return f"raises {e!r}"


class TowerTests(unittest.TestCase):
    def test_every_seed_stands_and_keeps_to_its_walls(self):
        """The sweep: `sweep_specs`, DRAWN_SPECS `drawn_specs`, and every massing with every
        corner, top and facade. Each plans without raising and keeps `tower_problem`'s rules."""
        start = time.time()
        specs = [*sweep_specs("glass_tower", SWEEP_SEEDS), *drawn_specs("glass_tower", DRAWN_SPECS)]
        for spec in specs:
            self.assertIsNone(check(spec), spec)
        forced_specs = list(_forced_towers())
        for forced, spec in forced_specs:
            with mock.patch.dict(STYLES, {"glass_tower": replace(STYLES["glass_tower"], **forced)}):
                self.assertIsNone(check(spec), (spec, forced))
        print(f"sweep: {len(specs) + len(forced_specs)} plans in {time.time() - start:.1f} s",
              file=sys.stderr)

    def test_tower_massing_and_facades_vary(self):
        seen_m, seen_c, seen_t, seen_k = set(), set(), set(), set()
        for seed in range(40):
            p = plan_building(BuildingSpec("glass_tower", 30, 30, 30, seed))
            seen_m.add(p.variants.massing)
            seen_c.add(p.variants.curtain)
            seen_t.add(p.variants.crown)
            seen_k.add(p.variants.corner)
            self.assertTrue(p.modules)
        self.assertEqual(seen_m, {"slab", "podium", "setbacks", "notch", "slot"})
        self.assertEqual(seen_t, set(STYLES["glass_tower"].crowns))
        self.assertEqual(seen_k, {"square", "stepped", "chamfer"})
        self.assertEqual(seen_c, {"glass", "spandrel", "ribbon", "fins"})

    def test_forced_tower_options_are_built(self):
        """On a lot with room for it, a massing, corner, top or facade the seed asks for is
        the one it gets: nothing falls back in silence, but a wedge over a void."""
        st = STYLES["glass_tower"]
        for field, options in (("massing", st.massing), ("corner", st.corners),
                               ("crown", st.crowns), ("curtain", st.curtains), ("ground", st.grounds)):
            forced = {"massing": ("slab",), "corners": ("square",)}
            for option in options:
                name = {"massing": "massing"}.get(field, field + "s")
                with mock.patch.dict(STYLES, {"glass_tower": replace(st, **{**forced, name: (option,)})}):
                    for seed in range(6):
                        v = plan_building(BuildingSpec("glass_tower", 40, 36, 40, seed)).variants
                        self.assertEqual(getattr(v, field), option, (field, seed))

    def test_storeys_can_be_counted_on_every_facade(self):
        """Every facade has a line on the front at each floor of the shaft but the plant's."""
        st = STYLES["glass_tower"]
        for curtain in st.curtains:
            forced = replace(st, curtains=(curtain,), massing=("slab",), corners=("square",))
            with mock.patch.dict(STYLES, {"glass_tower": forced}):
                plan = plan_building(BuildingSpec("glass_tower", 30, 28, 30, 4))
            below, above, _ = CURTAINS[curtain].line
            lines = [(min(p[2] for p in q.pts), max(p[2] for p in q.pts)) for q in plan.quads
                     if q.tag == "line" and max(p[1] for p in q.pts) < -14]
            for k, (z, _) in enumerate(plan.storeys):
                if k > 0 and k not in plan.mechanical and k - 1 not in plan.mechanical:
                    self.assertTrue(any(z - below - EPS <= a and z < b <= z + above + EPS
                                        for a, b in lines), (curtain, k))

    def test_a_ring_is_closed_and_faces_out(self):
        """A closed profile swept round an outline holds exactly the volume between two
        outlines: every mitre meets, at any corner, and every quad faces out."""
        rect = rectangle((-15.0, 15.0, -12.0, 12.0), (True,) * 4, 1.5, 1.5)
        step, cut = ("stepped", 2, 3), ("chamfer", 2, 3)
        for shape in (rect, cut_corners(rect, {0: step, 2: cut}),
                      cut_corners(rect, {i: cut for i in range(4)}, (1, 9.0, 13.5, 3.0)),
                      cut_corners(rect, {i: step for i in range(4)}, (0, 12.0, 18.0, 4.5))):
            profile = (-0.3, 1.0), (0.4, 1.0), (0.4, 3.0), (-0.3, 3.0), (-0.3, 1.0)
            volume = 0.0
            for q in ring(shape, lambda w: profile, "trim", "line"):
                for a, b, c in ((q.pts[0], q.pts[1], q.pts[2]), (q.pts[0], q.pts[2], q.pts[3])):
                    volume += (a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0])
                               + a[2] * (b[0] * c[1] - b[1] * c[0])) / 6
            outer, inner = (_area(points(inset(shape, lambda w: d))) for d in (-0.4, 0.3))
            self.assertAlmostEqual(volume, 2.0 * (outer - inner), places=6)

    def test_wedge_ribs_face_out(self):
        """A wedge's ribs, five quads each, are convex: each quad faces away from the middle."""
        forced = replace(STYLES["glass_tower"], crowns=("wedge",), massing=("slab",))
        leans = set()
        with mock.patch.dict(STYLES, {"glass_tower": forced}):
            for seed in range(16):
                plan = plan_building(BuildingSpec("glass_tower", 30, 28, 30, seed))
                leans.add(plan.variants.lean)
                ribs = [q.pts for q in plan.quads if q.tag == "crown"]
                for k in range(0, len(ribs), 5):
                    corners = [p for q in ribs[k:k + 5] for p in q]
                    mid = [sum(p[i] for p in corners) / 20 for i in range(3)]
                    for a, b, c, d in ribs[k:k + 5]:
                        u, w = [b[i] - a[i] for i in range(3)], [d[i] - a[i] for i in range(3)]
                        normal = (u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2],
                                  u[0] * w[1] - u[1] * w[0])
                        self.assertGreater(sum(normal[i] * (a[i] - mid[i]) for i in range(3)), 0, seed)
        self.assertEqual(leans, {0, 1, 2, 3})

    def test_a_rib_on_the_line_of_a_stepped_corner_stays_on_the_roof(self):
        self.assertIsNone(check(BuildingSpec("glass_tower", 20, 16, 8, 13)))

    def test_tower_module_fits_whole_numbers(self):
        for seed in range(10):
            spec = BuildingSpec("glass_tower", 31.3, 22.7, 20, seed)
            p = plan_building(spec)
            for face, size in (("front", spec.width), ("left", spec.depth)):
                self.assertAlmostEqual(size / p.modules[face], round(size / p.modules[face]),
                                       delta=0.01)
            self.assertAlmostEqual(p.modules["front"], 1.5, delta=0.45)


def wide_run(count, seed):
    """`count` drawn specs, none of them the sweep's, on every core; the ones that fail."""
    specs = list(drawn_specs("glass_tower", count, seed))
    with multiprocessing.Pool() as pool:
        return [(s, p) for s, p in zip(specs, pool.imap(check, specs, 8)) if p]


if __name__ == "__main__":
    failed = wide_run(int(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 1)
    for spec, problem in failed:
        print(problem[:300], spec)
    print(f"{len(failed)} of {sys.argv[1]} specs fail")
    sys.exit(bool(failed))
