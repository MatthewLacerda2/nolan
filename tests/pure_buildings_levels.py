"""The levels of detail of the buildings, without Blender: the shared checks (core/levels.py, core/light.py) on what the plan's
drawings give at each, and the family's own rules: a part stands where it stood and as far out, an iron railing hides as much, and
what two objects make together holds with each of them at any level; and what was closed is not open (tests/seen.py).

    make test-pure T=tests/pure_buildings_levels.py

The walls stand here without their holes, which only the build cuts: tests/test_buildings_levels.py has the tool check whole buildings.
"""
import itertools
import math
import unittest
from collections.abc import Iterator
from dataclasses import replace
from unittest import mock

from core.levels import LEVELS, detail_at, outline_problem, shown, solid_of
from core.light import light_problem, shaded
from core.mesh import BOX_FACES, Mesh, box_corners, face_area, face_normal, loft, triangles
from core.rules import box_of
from families.buildings.detail import WHOLE, Fine, drawn, extents
from families.buildings.face import NORMAL_AXIS, U_AXIS, Box, Quad, Solid
from families.buildings.plan import Plan, plan_building
from families.buildings.rules.street import one_plane_problem
from families.buildings.spec import DEPTH_RANGE, FACE_NAMES, WIDTH_MIN, BuildingSpec
from families.buildings.spec import LEVELS as FACE_LEVELS
from families.buildings.styles import STYLES
from families.buildings.windows import FRAME, PANE_IN
from tests.seen import Hole, hole_problem
from tests.sweep import sweep_problems

ALL = range(len(LEVELS))
SEEDS = 5               # of each kind on its typical lot, and as many on small ones
ROWS = [name for name, style in STYLES.items() if style.layout == "row"]
# the choices of a style that change what is drawn, each forced on by itself
OPTIONS = ("windows", "lintels", "cornices", "stoops", "railings", "surrounds", "door_styles", "transoms", "shop_layouts", "awnings",
           "piers", "spandrels", "portals", "crowns", "curtains", "grounds", "corners", "massing", "rhythms", "courses")
CHANCES = ("escape_chance", "escape_rear_chance", "shops_chance", "shutter_chance", "tank_chance", "chimney_chance", "parapet_chance",
           "loft_triple_chance", "attic_chance")
# what a building may do without at a coarser level: teeth too fine to tell apart, and what is laid on a wall in the wall's colour
GONE = {"teeth", "relief"}
LOST = 0.12             # and a part of it that is no larger, m: a hatch's handle, a pipe's collar
Item = Box | Quad | Solid


# ---------- a plan at a level --------------------------------------------------

def faces_of(item: Item) -> Iterator[tuple[str, Mesh]]:
    """The role and the mesh of what one item draws of each."""
    if isinstance(item, Box):
        faces = tuple(BOX_FACES[k] for k in item.faces or BOX_FACES)
        yield item.role, Mesh(box_corners(item.lo, item.hi), faces, (item.role,) * len(faces))
    elif isinstance(item, Quad):
        yield item.role, Mesh(item.pts, ((0, 1, 2, 3),), (item.role,))
    else:
        for role in dict.fromkeys(item.mesh.roles):
            faces = tuple(f for f, r in zip(item.mesh.faces, item.mesh.roles) if r == role)
            yield role, Mesh(item.mesh.verts, faces, (role,) * len(faces))


def items(plan: Plan, level: int) -> list[Item]:
    return [item for some in drawn(plan, level) for item in some]


def joined(meshes: list[Mesh], more: tuple = ()) -> Mesh:
    """Several in one, and points that no face uses."""
    verts, faces = [], []
    for mesh in meshes:
        faces += [tuple(i + len(verts) for i in f) for f in mesh.faces]
        verts += mesh.verts
    return Mesh((*verts, *more), tuple(faces), ("",) * len(faces))


def by_part(plan: Plan, level: int) -> dict[tuple[str, str], Mesh]:
    """What each sort of part has of each role: a tag and a role. A tier is a closed block."""
    found: dict[tuple[str, str], list[Mesh]] = {}
    for tier in plan.tiers:
        a, b, c = tier.slope or (0.0, 0.0, tier.hi[2])
        solid = (loft([[(x, y, tier.lo[2]) for x, y in tier.outline], [(x, y, a * x + b * y + c) for x, y in tier.outline]], tier.role)
                 if tier.outline else Mesh(box_corners(tier.lo, tier.hi), tuple(BOX_FACES.values()), (tier.role,) * 6))
        found.setdefault(("tier", tier.role), []).append(solid)
    for item in items(plan, level):
        for role, mesh in faces_of(item):
            found.setdefault((item.tag or "window", role), []).append(mesh)
    return {key: joined(meshes) for key, meshes in found.items()}


# ---------- the rules -----------------------------------------------------------

def level_problem(plan: Plan) -> str | None:
    """What is wrong with the levels of a building."""
    return shared_problem(plan) or part_problem(plan) or closed_problem(plan) or window_problem(plan) or tank_problem(plan) or doubled_problem(plan)


def shared_problem(plan: Plan) -> str | None:
    """What every family owes. The light is looked at on each sort of part by itself, as an object's small pieces are judged as one."""
    levels = [by_part(plan, level) for level in ALL]
    has: dict[str, dict[int, Mesh]] = {}
    solids, counts = [], []
    for level, parts in enumerate(levels):
        objects: dict[str, list[Mesh]] = {}
        for (_, role), mesh in parts.items():
            objects.setdefault(role, []).append(mesh)
        for role, mesh in ((role, joined(meshes)) for role, meshes in objects.items()):
            if level and role not in has:
                return f"{role} is new at level {level}"
            if min(z for _, _, z in mesh.verts) < -1e-6:
                return f"{role} at level {level}: below the ground"
            thin = next((f for f in mesh.faces if face_area(mesh, f) < 1e-7), None)
            if thin:
                return f"{role} at level {level}: a face without area at {mesh.verts[thin[0]]}"
            if level and triangles(mesh) > triangles(has[role][max(has[role])]):
                return f"{role}: more triangles at level {level}"
            has.setdefault(role, {})[level] = mesh
        now = [has[role][k] for role, k in shown(has, level).items()]
        counts.append(sum(map(triangles, now)))
        solids.append(solid_of((mesh, 0.0) for mesh in now))
    if not counts[0] > counts[1] >= counts[2]:
        return f"triangles do not fall: {counts}"
    size = extents(plan)
    lit = [{" ".join(key): shaded(joined([mesh], ((0.0, 0.0, 0.0), (size[key[1]], 0.0, 0.0))), smooth=False)    # as large as its object is
            for key, mesh in parts.items() if key in levels[0]} for parts in levels]
    problem = outline_problem(solids) or light_problem(lit)
    return str(problem) if problem else None


def part_problem(plan: Plan) -> str | None:
    """Whether a sort of part is gone that should not be, or no longer reaches as far any way, to the slack and what a thin thing is
    broader by at a coarser level: a sill throws its shadow, a stoop its steps."""
    size = extents(plan)
    full, *coarser = (by_part(plan, level) for level in ALL)
    tags = {tag for tag, _ in full} - GONE
    for level, parts in enumerate(coarser, 1):
        if lost := tags - {tag for tag, _ in parts}:
            return f"level {level}: {sorted(lost)} gone"
        for tag in tags:
            slack = max(detail_at(level, size[role]).slack for own, role in full if own == tag)
            before, after = (box_of([v for (own, _), mesh in some.items() if own == tag for f in mesh.faces for v in map(mesh.verts.__getitem__, f)])
                             for some in (full, parts))
            for axis, (one, two) in enumerate(zip(zip(*before), zip(*after))):
                # what is towards the middle of the building may go: the back of a sign, a sill's end in the wall
                off = [abs(a - b) for a, b, outside in zip(one, two, (axis == 2 or one[0] < 0, axis == 2 or one[1] > 0)) if outside]
                if max(off) > max(LOST, 1.5 * slack):
                    return f"{tag} at level {level}: from {one} to {two} along {'xyz'[axis]}"
    return None


def _holes(plan: Plan) -> list[Hole]:
    """What is cut from the walls. A cut goes in from the face that it stands out of."""
    out = []
    for tier in plan.tiers:
        for cut in tier.cutters:
            back = next(f"{'+-'[end]}{'xy'[k]}" for k in (0, 1) for end in (0, 1)
                        if (cut.hi[k] > tier.hi[k] + 1e-6 if end else cut.lo[k] < tier.lo[k] - 1e-6))
            out.append(Hole(tuple(map(max, cut.lo, tier.lo)), tuple(map(min, cut.hi, tier.hi)), back))
    return out


def closed_problem(plan: Plan) -> str | None:
    """Whether something closed is open at a coarser level: a flight without its treads, a parapet's cap without its inner side, a skylight
    without its ends. A window has a rule of its own, iron is bars, seen through at every level, and close behind the frame
    of the door under a stoop is the stone of its casing."""
    size = extents(plan)
    slacks = [{role: detail_at(level, across).slack for role, across in size.items()} for level in ALL]
    return hole_problem([by_part(plan, level) for level in ALL], slacks, both_sides={"metal", "awning"},
                        holes=_holes(plan), hollowed="tier", skip=lambda tag, role: (
        tag in GONE | {"tier", "window"} or role == "metal" or (tag, role) == ("under_door", "frame")))


def window_problem(plan: Plan) -> str | None:
    """Whether the lights of a window lie in its hole, behind the bars of its full frame and before the face of a coarser one, with the frames at any level and the glass at any other,
    and as much of it is glass, and blind, as at full detail."""
    at = [_by_window(plan, level) for level in ALL]
    for k, o in enumerate(plan.openings):
        if o.kind != "window":
            continue
        wall = min(box[4] for role, box in at[0][k] if role == "frame") - 0.6 * o.recess     # its plane: a frame stands so far behind it
        area = {}
        for level in ALL:
            lights = [(role, box) for role, box in at[level].get(k, ()) if role != "frame"]
            if not lights:
                return f"level {level}: no glass in {o}"
            tuck = 2 * (FRAME - PANE_IN) if not level and o.variant == "plain" else 0.0       # its pane goes on behind its frame
            for role in ("glass", "blind"):
                area[level, role] = sum((b - a - tuck) * (d - c - tuck) for r, (a, b, c, d, _) in lights if r == role)
            whole, before = (sum(area[n, r] for r in ("glass", "blind")) for n in (level, 0))
            if not 0.8 < whole / before < 1.1 or abs(area[level, "blind"] - area[0, "blind"]) > 0.2 * before:
                return f"level {level}: glass {area[level, 'glass']:.2f} m2 and blind {area[level, 'blind']:.2f}, not {area[0, 'glass']:.2f} and {area[0, 'blind']:.2f}: {o}"
        for glass in ALL:
            lights = [box for role, box in at[glass][k] if role != "frame"]
            for a, b, c, d, near in (box for role, box in at[0][k] if role == "frame"):
                if any(min(b, q) - max(a, p) > 1e-3 and min(d, s) - max(c, r) > 1e-3 and off < near + 1e-3 for p, q, r, s, off in lights):
                    return f"levels 0 and {glass}: a light before its frame at {(a, c)}: {o}"
        for frame, glass in itertools.product(ALL[1:], ALL):
            behind = [box for role, box in at[frame][k] if role == "frame" and box[1] - box[0] > o.u1 - o.u0 - 1e-6 and box[3] - box[2] > o.z1 - o.z0 - 1e-6]
            deepest = max(box[4] for role, box in at[glass][k] if role != "frame") - wall
            if len(behind) != 1 or not deepest + 0.009 < behind[0][4] - wall < o.recess - 0.009:
                return f"levels {frame} and {glass}: its lights {deepest:.3f} m in, the face of its frame {[b[4] - wall for b in behind]}: {o}"
    return None


def _by_window(plan: Plan, level: int) -> dict[int, list[tuple[str, tuple[float, float, float, float, float]]]]:
    """The boxes in each window by its place among the openings: a role, the extent along the wall and up it, and where its front is, more being deeper."""
    spots: dict[tuple, list[int]] = {}
    for k, o in enumerate(plan.openings):
        spots.setdefault((o.face, round(o.z0, 3)), []).append(k)
    heights = {face: sorted({z for f, z in spots if f == face}) for face, _ in spots}
    out: dict[int, list] = {}
    for b in plan.parts if not level else drawn(plan, level)[0]:
        if b.role not in ("frame", "glass", "blind") or b.tag not in ("", "window") or not b.faces:
            continue
        for face in heights:
            axis, ua = NORMAL_AXIS[face], U_AXIS[face]
            low = face in ("front", "left")
            if ("-" if low else "+") + "xy"[axis] not in b.faces or ("+" if low else "-") + "xy"[axis] in b.faces:
                continue
            for z in heights[face]:
                for k in spots[face, z]:
                    o = plan.openings[k]
                    if z - 1e-3 < b.lo[2] and b.hi[2] < o.z1 + 1e-3 and o.u0 - 1e-6 < b.lo[ua] and b.hi[ua] < o.u1 + 1e-6:
                        front = b.lo[axis] if low else -b.hi[axis]
                        out.setdefault(k, []).append((b.role, (b.lo[ua], b.hi[ua], b.lo[2], b.hi[2], front)))
    return out


def tank_problem(plan: Plan) -> str | None:
    """Whether the hoops of a water tank go into its staves, the iron at one level and the wood at another."""
    if not any(p.kind == "tank" for p in plan.rooftop):
        return None
    for part in (p for p in plan.rooftop if p.kind == "tank"):
        middle, around = [], {}
        for level in ALL:
            solids = [s.mesh for s in drawn(plan, level)[2] if s.tag == "tank" and abs(s.mesh.verts[0][0] - part.position[0]) < 3 and abs(s.mesh.verts[0][1] - part.position[1]) < 3]
            staves = next(m for m in solids if m.roles[0] == "wood" and len(m.verts) > 40 and len({v[2] for v in m.verts}) == 2)
            hoops = max((m for m in solids if m.roles[0] == "metal"), key=lambda m: len(m.verts))
            middle = middle or [sum(v[k] for v in staves.verts) / len(staves.verts) for k in (0, 1)]
            around[level] = [[(math.dist(v[:2], middle), v[2]) for v in m.verts] for m in (staves, hoops)]
        for wood, iron in itertools.product(ALL, ALL):
            staves, hoops = around[wood][0], around[iron][1]
            foot, top = min(z for _, z in staves), max(z for _, z in staves)
            low, high = (max(r for r, z in staves if abs(z - at) < 1e-6) for at in (foot, top))
            for r, z in hoops:
                if r < low + (high - low) * (z - foot) / (top - foot):
                    return f"levels {wood} and {iron}: a hoop at {z:.2f} goes into the staves"
    return None


def doubled_problem(plan: Plan) -> str | None:
    """Whether two faces of a row building's front lie over each other in one plane at a coarser level."""
    for level in ALL[1:] if plan.spec.archetype in ROWS else ():
        boxes, quads, solids = drawn(plan, level)
        if problem := one_plane_problem(replace(plan, parts=boxes, quads=quads, solids=solids)):
            return f"level {level}: {problem}"
    return None


def _bar(mesh: Mesh) -> bool:
    """Whether a flat face is a skylight's bar, 6 cm wide."""
    ring = mesh.faces[0]
    return min(math.dist(mesh.verts[a], mesh.verts[b]) for a, b in zip(ring, (*ring[1:], ring[0]))) < 0.0601 and len(ring) == 4


def _ends(plan: Plan, level: int) -> list[tuple[tuple[float, ...], ...]]:
    """The corners of each upright face of frame of the skylights that is no bar: the sides of their bars, and their ends."""
    return sorted(tuple(sorted(tuple(round(c, 5) for c in mesh.verts[k]) for k in f)) for i in drawn(plan, level)[2] if i.tag == "skylight"
                  for role, whole in faces_of(i) if role == "frame" for f in whole.faces
                  for mesh in (Mesh(whole.verts, (f,), ("frame",)),) if abs(face_normal(mesh, f)[2]) < 1e-9 and not _bar(mesh))


# ---------- the sweep -----------------------------------------------------------

def _run_problem(run: dict) -> str | None:
    run = dict(run)
    options = run.pop("options", {})
    name = run["archetype"]
    with mock.patch.dict(STYLES, {name: replace(STYLES[name], **options)}):
        return level_problem(plan_building(BuildingSpec(**run)))


def _forced(name: str) -> list[dict]:
    """Each option of a style once, on a lot with room for it that is quick to draw."""
    style = STYLES[name]
    lot = {"row": (9.0, 12.0, 4), "glass": (30.0, 26.0, 21), "deco": (16.0, 18.0, 9)}[style.layout]
    options = [{table: (option,)} for table in OPTIONS for option in dict.fromkeys(getattr(style, table)) if len(set(getattr(style, table))) > 1]
    options += [{chance: 1.0} for chance in CHANCES if getattr(style, chance)]
    return [dict(archetype=name, seed=k, width=lot[0], depth=lot[1], floors=lot[2], options=option) for k, option in enumerate(options)]


def _small(name: str) -> list[dict]:
    """The smallest lots, of one storey to three. Of any two faces, nine in a row have each level of the one beside each of the other."""
    ways = [(a, b, (a + b) % 3, (a + 2 * b) % 3) for a in range(3) for b in range(3)]
    return [dict(archetype=name, seed=k, width=WIDTH_MIN + k % 2, depth=DEPTH_RANGE[0], floors=1 + k // 2 % 3,
                 **{face: FACE_LEVELS[way] for face, way in zip(FACE_NAMES, ways[k % len(ways)])}) for k in range(3 * SEEDS)]


class LevelTests(unittest.TestCase):
    def _sweep(self, runs: list[dict]) -> None:
        found = sweep_problems(_run_problem, runs, chunk=1)
        self.assertFalse(found, f"{len(found)} of {len(runs)}: " + "\n".join(map(str, found[:8])))

    def test_every_level_of_a_row_building_is_the_same_building(self):
        """Seeds of the typical lot, one tall enough for a lift and a tank, on a corner, and the narrowest."""
        self._sweep([dict(archetype=name, seed=s) for name in ROWS for s in range(SEEDS)]
                    + [dict(archetype=name, width=8.0, floors=8, seed=s, left="full") for name in ROWS for s in range(2)]
                    + [run for name in ROWS for run in _small(name)])

    def test_every_level_of_each_option_of_a_brownstone(self):
        self._sweep(_forced("brownstone"))

    def test_every_level_of_each_option_of_a_tenement(self):
        self._sweep(_forced("tenement"))

    def test_every_level_of_each_option_of_a_storefront(self):
        self._sweep(_forced("storefront"))

    def test_every_level_of_a_tower_is_the_same_building(self):
        """Typical and small ones. The largest are in tests/test_buildings_levels.py."""
        self._sweep([dict(archetype="glass_tower", seed=s) for s in range(SEEDS)] + [dict(archetype="deco_setback", seed=1)]
                    + _small("glass_tower") + _small("deco_setback"))

    def test_every_level_of_each_option_of_a_glass_tower(self):
        self._sweep(_forced("glass_tower"))

    def test_every_level_of_each_option_of_a_deco_tower(self):
        self._sweep(_forced("deco_setback"))


class PlanTests(unittest.TestCase):
    def test_the_drawings_of_a_plan_give_its_parts(self):
        """Drawn again at full detail they are the parts, quads and solids that the rules looked at, to the last bit; and a coarser level
        draws the same twice."""
        for name in STYLES:
            for seed in range(3):
                plan = plan_building(BuildingSpec(name, seed=seed) if name in ROWS else BuildingSpec(name, 20.0, 20.0, 9, seed))
                again = [[], [], []]
                for make in plan.drawings:
                    made = make(WHOLE)
                    for part in made if isinstance(made, tuple) else (made,):
                        for item in part if isinstance(part, list) else ():
                            for kind, own in zip((Box, Quad, Solid), again):
                                own += [item] if isinstance(item, kind) else []
                self.assertEqual(tuple(map(tuple, again)), (plan.parts, plan.quads, plan.solids), (name, seed))
                self.assertEqual(drawn(plan, 0), (plan.parts, plan.quads, plan.solids))
                self.assertEqual(drawn(plan, 2), drawn(plan, 2), (name, seed))

    def test_a_railing_hides_as_much_of_the_wall(self):
        """Fewer bars and slats, as much wider, but for its thinnest edges: the iron of an escape seen from the street and from below, at every level."""
        style = replace(STYLES["tenement"], escape_chance=1.0, escape_rear_chance=0.0)
        with mock.patch.dict(STYLES, {"tenement": style}):
            for seed in range(6):
                plan = plan_building(BuildingSpec("tenement", 9.0, 12.0, 5, seed))
                for axis in (1, 2):
                    seen = [sum((max(0.0, -n) if isinstance(i, Box) else abs(n)) / 2        # a box has a back too
                                for i in items(plan, level) if i.tag == "escape" for _, mesh in faces_of(i)
                                for n in (face_normal(mesh, f)[axis] for f in mesh.faces)) for level in ALL]
                    for level in (1, 2):
                        self.assertLess(abs(seen[level] / seen[0] - 1), 0.3, (seed, axis, seen))

    def test_what_closes_a_part_stays_on_the_tallest(self):
        """There a tread and the cap of a parapet are under the slack, too small for `closed_problem`."""
        for floors in (3, 8, 30):
            plan = plan_building(BuildingSpec("brownstone", seed=1, floors=floors))
            treads = [sum(face_area(m, m.faces[0]) for i in items(plan, level) if i.tag == "stoop" for role, m in faces_of(i)
                          if role == "trim" and face_normal(m, m.faces[0])[2] > 0.99 * math.hypot(*face_normal(m, m.faces[0]))) for level in ALL]
            self.assertGreater(min(treads), 0.9 * treads[0], (floors, treads))
        for floors in (12, 60):
            plan = plan_building(BuildingSpec("glass_tower", 20.0, 20.0, floors, 1))
            sides = [sum(face_area(m, m.faces[0]) for i in items(plan, level) if i.tag == "parapet" for role, m in faces_of(i)
                         if role == "trim" and abs(face_normal(m, m.faces[0])[2]) < 1e-9) for level in ALL]
            self.assertGreater(min(sides), 0.95 * sides[0], (floors, sides))        # the outer and the inner side of each cap

    def test_a_skylight_keeps_its_bars_on_every_side(self):
        """Up its high side as over its top: the fronts of its bars, 6 cm wide, are as large at every level."""
        found = 0
        for seed in range(40):
            plan = plan_building(BuildingSpec("brownstone", seed=seed))
            if not any(p.kind == "skylight" for p in plan.rooftop):
                continue
            for way in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1)):
                area = [0.0, 0.0, 0.0]
                for level in ALL:
                    for item in drawn(plan, level)[2]:
                        for role, mesh in faces_of(item) if item.tag == "skylight" else ():
                            for f in mesh.faces if role == "frame" else ():
                                sides = sorted(math.dist(mesh.verts[a], mesh.verts[b]) for a, b in zip(f, (*f[1:], f[0])))
                                if len(f) == 4 and abs(sides[0] - 0.06) < 1e-6 and sides[-1] > 0.15:
                                    area[level] += max(0.0, sum(a * b for a, b in zip(way, face_normal(mesh, f)))) / 2
                found += area[0] > 0.0
                self.assertLess(max(abs(a - area[0]) for a in area), 0.15 * area[0] + 1e-9, (seed, way, area))
        self.assertGreater(found, 20)

    def test_the_kinds_suggest_what_a_middling_seed_takes(self):
        """But for the holes in the walls, which only the build cuts: some 16 triangles each, and as many at every level."""
        for name, style in STYLES.items():
            suggested = (style.triangle_suggestion, *style.coarser_suggestions)
            plans = [plan_building(BuildingSpec(name, seed=s)) for s in range(15 if name in ROWS else 3)]
            for level in (1, 2):
                counts = sorted(sum(map(triangles, by_part(plan, level).values())) + 20 * sum(len(t.cutters) for t in plan.tiers) for plan in plans)
                self.assertLess(abs(counts[len(counts) // 2] / suggested[level] - 1), 0.25, (name, level, counts))


def _changed(plan: Plan, change) -> Plan:
    """The plan whose coarser drawings are changed item by item."""
    def again(make):
        def draw(fine):
            made = make(fine)
            return [new for part in (made if isinstance(made, tuple) else (made,)) if isinstance(part, list) for item in part
                    if isinstance(item, Item) and (new := change(item))]
        return draw
    return replace(plan, drawings=tuple(map(again, plan.drawings)))


class FlagTests(unittest.TestCase):
    """The rules above have something to say of a building that breaks them."""

    def test_a_part_that_is_gone_or_flat_on_the_wall_is_flagged(self):
        plan = plan_building(BuildingSpec("tenement", 9.0, 12.0, 4, 3))
        self.assertIsNone(level_problem(plan))

        self.assertIn("escape", part_problem(_changed(plan, lambda i: None if i.tag == "escape" else i)))

        def flat(i: Item) -> Item:
            return replace(i, lo=(i.lo[0], max(i.lo[1], -6.0), i.lo[2])) if i.tag == "dressing" else i
        self.assertIn("dressing at level 1", part_problem(_changed(plan, flat)))

        self.assertIsNone(window_problem(_changed(plan, lambda i: i)))         # and now the panes go in behind the face of their frame
        deep = _changed(plan, lambda i: replace(i, lo=(i.lo[0], i.lo[1] + 0.2, i.lo[2]), hi=(i.hi[0], i.hi[1] + 0.2, i.hi[2]))
                       if isinstance(i, Box) and i.role == "glass" and i.lo[1] < 0 else i)
        self.assertIn("the face of its frame", window_problem(deep))
        proud = _changed(plan, lambda i: replace(i, lo=(i.lo[0], i.lo[1] - 0.15, i.lo[2]), hi=(i.hi[0], i.hi[1] - 0.15, i.hi[2]))
                        if isinstance(i, Box) and i.role in ("glass", "blind") and i.lo[1] < 0 else i)
        self.assertIn("levels 0 and 1: a light before its frame", window_problem(proud))
        dark = _changed(plan, lambda i: replace(i, role="glass") if isinstance(i, Box) and i.role == "blind" else i)
        self.assertIn("and blind 0.00", window_problem(dark))

    def test_a_closed_thing_that_is_open_is_flagged(self):
        """A flight without its treads, on a middling house and a tall one, a door's frame without its sides, a tower's
        parapet without the inner side of its cap, and a skylight of each form without the faces of its ends."""
        def faces(plan: Plan, tag: str, role: str, gone) -> str:
            """What is said of the plan without the coarser faces of a part that `gone` says of, by their normal and corners."""
            def cut(i: Item) -> Item | None:
                if i.tag != tag or isinstance(i, Box):
                    return i
                mesh = next(m for r, m in faces_of(i))
                normal = face_normal(mesh, mesh.faces[0])
                size = math.hypot(*normal)
                corners = [mesh.verts[k] for k in mesh.faces[0]]
                return None if role in {r for r, _ in faces_of(i)} and len(mesh.faces) == 1 and gone([c / size for c in normal], corners) else i
            self.assertIsNone(closed_problem(plan), (tag, plan.spec))
            return closed_problem(_changed(plan, cut)) or ""

        for floors in (3, 8):
            plan = plan_building(BuildingSpec("brownstone", seed=1, floors=floors))
            self.assertIn("stoop trim +z is open", faces(plan, "stoop", "trim", lambda n, _: n[2] > 0.99))

        plan = plan_building(BuildingSpec("brownstone", seed=0))        # and a door's frame, whose glass ends beside it in a hole
        self.assertIn("door frame +z is open", faces(plan, "door", "frame", lambda n, _: n[2] > 0.99))

        plan = plan_building(BuildingSpec("glass_tower", 20.0, 20.0, 12, 1))
        middle = [(a + b) / 2 for a, b in zip(plan.tiers[-1].lo, plan.tiers[-1].hi)]
        self.assertRegex(faces(plan, "parapet", "trim", lambda n, at: n[0] * (at[0][0] - middle[0]) + n[1] * (at[0][1] - middle[1]) < -0.1),
                         "parapet trim .* inward is open")

        forms = {}
        with mock.patch.dict(STYLES, {"brownstone": replace(STYLES["brownstone"], tank_chance=0.0)}):
            for seed in range(60):
                plan = plan_building(BuildingSpec("brownstone", seed=seed))
                if len(ends := _ends(plan, 1)) == 2:
                    heights = sorted({z for _, _, z in ends[0]})
                    forms.setdefault("ridge" if len(ends[0]) == 5 else "lean" if heights[-1] - heights[-2] > 0.15 else "flat", plan)
        self.assertEqual(sorted(forms), ["flat", "lean", "ridge"])
        for form, plan in forms.items():
            self.assertIsNone(closed_problem(plan), form)
            open_ends = _changed(plan, lambda i: None if i.tag == "skylight" and any(
                r == "frame" and len(m.faces) == 1 and abs(face_normal(m, m.faces[0])[2]) < 1e-9 and not _bar(m) for r, m in faces_of(i)) else i)
            self.assertIn("skylight frame", closed_problem(open_ends) or "", form)

    def test_hoops_inside_the_staves_are_flagged(self):
        plan = next(p for s in range(20) for p in [plan_building(BuildingSpec("tenement", 9.0, 16.0, 8, s))] if any(r.kind == "tank" for r in p.rooftop))
        self.assertIsNone(tank_problem(plan))
        tank = next(r for r in plan.rooftop if r.kind == "tank")

        def narrow(make):
            def draw(fine):
                made = make(fine)
                if not fine.details or not isinstance(made, list):
                    return made
                x0, y0, _ = tank.position
                return [replace(s, mesh=replace(s.mesh, verts=tuple((x0 + 0.95 * (x - x0), y0 + 0.95 * (y - y0), z) for x, y, z in s.mesh.verts)))
                        if isinstance(s, Solid) and s.tag == "tank" and s.mesh.roles[0] == "metal" else s for s in made]
            return draw
        self.assertIn("goes into the staves", tank_problem(replace(plan, drawings=tuple(map(narrow, plan.drawings)))))


class FineTests(unittest.TestCase):
    """What a `Fine` says of a size, at its edges."""
    fine = Fine({"trim": detail_at(1, 20.0)})       # a slack of 3 cm

    def test_full_detail_changes_nothing(self):
        line = ((0.0, 0.0), (0.001, 0.001), (0.1, 0.1))
        self.assertEqual(WHOLE.line("trim", line, 0.0), line)
        self.assertEqual(WHOLE.sides("trim", ("out", "u-"), 1e-3, 1e-3, 1e-3), ("out", "u-"))
        self.assertEqual((WHOLE.together("trim", 1e-3), WHOLE.spread("trim", 1e-3), WHOLE.halved("trim", 1e-3, 8)), (1, 0.0, False))
        self.assertEqual(self.fine.line("door", line, 0.0), line)          # a role it does not name

    def test_a_block_keeps_its_front(self):
        self.assertEqual(self.fine.sides("trim", ("out", "u-", "u+", "z+"), 1.0, 1.0, 0.029), ("out",))
        self.assertEqual(self.fine.sides("trim", ("out", "u-", "z+"), 1.0, 1.0, 0.1), ("out", "u-", "z+"))
        self.assertEqual(self.fine.sides("trim", ("u-", "u+"), 1.0, 1.0, 0.01), ("u-",))      # one without a front keeps a face
        self.assertEqual(self.fine.sides("trim", ("out", "in", "u-", "z+"), 0.1, 0.1, 0.01), ("out", "in", "u-", "z+"))    # before no wall

    def test_a_moulding_keeps_its_reach_and_the_way_it_looks(self):
        line = ((0.0, 0.0), (0.2, 0.2), (0.205, 0.21), (0.2, 0.4), (0.0, 0.41))
        plain = self.fine.line("trim", line, 0.0)
        self.assertLess(len(plain), len(line))
        self.assertGreater(max(off for off, _ in plain), 0.19)
        cut = ((0.0, 0.0), (0.028, 0.0), (0.028, 0.028), (0.056, 0.028))           # a stair, not a slope
        self.assertEqual(self.fine.line("trim", cut, 0.0), cut)
        self.assertEqual(self.fine.line("trim", ((0.0, 0.0), (0.02, 0.1), (0.0, 0.2)), 0.0), ((0.02, 0.0), (0.02, 0.2)))


if __name__ == "__main__":
    unittest.main()
