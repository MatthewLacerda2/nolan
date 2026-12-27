"""Tests for the tables family, without Blender: its plans, rules, meshes, places, sidecar and seed sweep. Run with
plain Python:

    make test-pure T=tests/pure_tables.py

What needs Blender is in tests/test_tables.py.
"""
import functools
import json
import math
import unittest
from collections import Counter
from dataclasses import replace
from unittest import mock

from core.furniture import styles
from core.furniture.lines import reach_at
from core.furniture.parts import Bar, Shape, Slab, meet, surface_problem
from core.mesh import Detail, Vec3, bounds, face_area, signed_volume, triangles
from core.streams import Stream
from families.seats.plan import plan_seat
from families.seats.spec import SeatSpec
from families.seats.upholstered.plan import plan_sofa
from families.seats.upholstered.spec import SofaSpec
from families.tables.bases import BASES, CLOSED, EDGES, FITTINGS, FRAMES, MAKES, METALS, SHAPES, SOLID, STRETCHERS, TOPS, forms_for, offered
from families.tables.kinds import KINDS
from families.tables.measured import SPANS, ratios
from families.tables.places import ANKLE, LAP, SHINS, apart, lies
from families.tables.plan import Plan, plan_table, plan_to_dict
from families.tables.rules import _edge_problem, _nest_problem, size_ranges, table_problem
from families.tables.spec import TableSpec
from families.tables.structure import pick_variants
from tests.measured import span_problem
from tests.sweep import pooled, sweep_problems
from tests.tables_told import told_problem

SWEPT, FORCED, EDGED = 300, 8, 80     # seeds of a kind as they come, of each option forced, and with every size at an end
HUGE = (10 ** 6, 10 ** 9 + 7, 2 ** 31, 2 ** 63)
ENDS = {"low": lambda stream, span: span[0], "high": lambda stream, span: span[1],
        "either": lambda stream, span: span[int(stream.share() * 2)]}      # every size at an end of its range
OPTIONS = {"base": BASES, "shape": SHAPES, "top": MAKES, "surface": TOPS, "style": styles.STYLES, "place": styles.PLACES, "fitting": FITTINGS}
ROUND = tuple(k for k, row in KINDS.items() if row.persons[1] > 1)      # the kinds that people sit round
MORE = tuple(k for k, row in KINDS.items() if row.fittings)        # and a desk and a coffee table
LEAST = 0.20            # the least room between two things that stand at one side of a table, m
SEATED = (*ROUND, "desk")
SETS = 50               # seeds of each kind whose chairs are drawn up


@functools.lru_cache(maxsize=None)
def planned(seed: int, **options) -> Plan:
    return plan_table(TableSpec(seed=seed, **options))


def made(kind: str, **options) -> bool:
    try:
        return bool(TableSpec(kind=kind, **options))
    except ValueError:
        return False


def _variant_problem(plan: Plan) -> str | None:
    """A variant that names what the table does not have, or not what it has."""
    v, names, of = plan.variants, [p.name for p in plan.parts], plan.finishes
    boards = [n for n in names if n.startswith("board")]
    under = sum(not f["name"].startswith(("front stack", "front pigeonhole")) for f in plan_to_dict(plan)["fronts"]) if plan.kind.fittings else 0
    has = {"top": ("top" in names) == (v.top == "slab") and bool(boards) == (v.top != "slab"),
           "run": (v.run == "none") == (v.top == "slab"),
           "band": ("band" in names) == (v.edge == "band") == (v.band != "none") and v.band == (of["band"].surface if "band" in of else "none"),
           "surface": of["top"].surface == v.surface, "frame": "frame" not in of or of["frame"].surface == v.frame,
           **{role: role not in of or of[role].surface == told for role, told in (("body", v.body), ("front", v.front_of), ("handle", v.handle_of))},
           "h": ("stretcher middle" in names) == (v.stretchers == "h"), "beam": ("beam" in names) == (v.stretchers == "beam"),
           "rod": ("rod" in names) == (v.stretchers == "rod"),
           "drawers": any(n.startswith("front ") for n in names) == bool(plan.made.fronts) == (v.front != "none"),
           "how many drawers": under == (0 if v.drawers == "niche" else FITTINGS["drawers"].index(v.drawers)),
           "one material": not BASES[v.base].of_top or of["body"].surface == of["top"].surface == v.frame == v.body,
           "stack": any(n.startswith("front stack") for n in names) == (v.stack != "none"), "panel": ("panel rear" in names) == (v.panel != "none"),
           "hole": len(plan.holes) == ("none", "one", "two").index(v.hole), "pigeonholes": ("pigeonhole lid" in names) == (v.pigeonholes != "none"),
           "shelf": ("shelf" in names) == (v.shelf != "none"), "nest": any(n.startswith(("low top", "low board")) for n in names) == (v.nest != "none") == bool(plan.low),
           "ends": BASES[v.base].recipe != "legs" or ("stretcher left" in names) == (v.stretchers in ("h", "ends"))}
    wrong = [name for name, right in has.items() if not right]
    return f"its variants say otherwise of its {wrong}: {v}" if wrong else None


SIDES = {"width": (0.0, -1.0), "end_width": (1.0, 0.0)}


def _within(points: list[Vec3], axis: int, least: float) -> list[Vec3]:
    """What of a flat outline without hollows lies past a value of one coordinate."""
    out = []
    for p, q in zip(points, (*points[1:], points[0])):
        one, two = p[axis] - least, q[axis] - least
        if one >= 0:
            out.append(p)
        if one * two < 0:
            out.append(tuple(a + (b - a) * one / (one - two) for a, b in zip(p, q)))
    return out


def _between(plan: Plan, out: tuple[float, float], slack: float) -> float:
    """The widest gap between the faces that stand where shins go, between the ankle and the seat and near the edge of a side;
    `slack` metres more of the room are looked at."""
    (ox, oy), sitter, there = out, plan.kind.sitter, []
    edge = reach_at([(x * ox + y * oy, y * ox - x * oy) for x, y in plan.outline], 0.0)
    for mesh in (m for p in plan.parts if p.role not in ("top", "band") and not lies(p) for m in plan.solids[p.name]):
        seen = [(x * ox + y * oy, y * ox - x * oy, -z) for x, y, z in mesh.verts]
        if max(w for w, _, _ in seen) <= edge - SHINS - slack:
            continue
        for face in mesh.faces:
            points = _within([seen[i] for i in face], 0, edge - SHINS - slack)
            points = [(w, u, -z) for w, u, z in _within(points, 2, -sitter.seat_height[1])] if points else []
            across = [u for _, u, _ in _within(points, 2, ANKLE - slack)] if points else []
            if across:
                there.append((min(across), max(across)))
    if not there:
        return math.inf
    widest, (_, far) = 0.0, min(there)
    for low, high in sorted(there):
        widest, far = max(widest, low - far), max(far, high)
    return widest


def _room_problem(plan: Plan) -> str | None:
    """A width of the sidecar's `room_under` that is not what the meshes leave, or that is almost none, or less than who sits
    there takes."""
    doc = plan_to_dict(plan)
    if not plan.kind.persons[1]:
        return None if not doc["places"] and "room_under" not in doc else "a place at a table nobody sits at"
    told = doc["room_under"]
    for name, out in SIDES.items():
        if name not in told:
            continue
        value = math.inf if told[name] is None else told[name]
        low, high = (_between(plan, out, slack) for slack in (0.004, -0.004))
        if not low - 0.025 <= value <= high + 0.025:       # the parts are sampled, the meshes are not
            return f"its {name} is {value}, and its meshes leave {low:.3f} to {high:.3f}"
        if value < LEAST:
            return f"its {name} is {value}: almost none"
        if value < 2 * LAP - 1e-3 and any(p.out == out for p in plan.places):
            return f"its {name} is {value}, and someone sits there"
    return None


def _problem(run: tuple[dict, str | None]) -> str | None:
    """What is wrong with one plan of the sweep: its options, and the end its sizes are at."""
    options, end = run
    with mock.patch.object(Stream, "draw", ENDS[end] if end else Stream.draw):
        plan = plan_table(TableSpec(**options))
    problem = table_problem(plan) or _variant_problem(plan) or _room_problem(plan) or plan.kind.fittings and told_problem(plan, plan_to_dict(plan))
    if problem:
        return str(problem)
    for name, value in options.items():
        if name == "fitting" and getattr(plan.variants, value) == "none":
            return f"it has no {value}, which was asked for"
        if name not in ("seed", "kind", "fitting") and getattr(plan.variants, name) != value:
            return f"{name} is {getattr(plan.variants, name)}, not the {value} asked for"
    for axis, value, (lo, hi) in zip("XYZ", plan.size, size_ranges(plan)):
        if not lo - 1e-3 <= value <= hi + 1e-3:
            return f"{value:.3f} m along {axis}, outside {lo} to {hi}"
    count = sum(triangles(m) for some in plan.solids.values() for m in some)
    if count > plan.kind.triangle_ceiling:
        return f"{count} triangles, over the ceiling"
    soft = [r for r, f in plan.finishes.items() if f.surface not in styles.WEATHERPROOF]
    if plan.variants.place == "outdoor" and soft:
        return f"its {soft} do not stand rain"
    if not all(apart(p, q, plan.kind.sitter) for n, p in enumerate(plan.places) for q in plan.places[n + 1:]):
        return "two of its places meet"
    return span_problem(SPANS[plan.spec.kind], ratios(plan))


class SweepTests(unittest.TestCase):
    """The sweep, in parts that CI can share out."""

    def _sweep(self, runs: list) -> None:
        found = sweep_problems(_problem, runs)
        self.assertFalse(found, f"{len(found)} of {len(runs)}: {found[:5]}")

    def test_every_seed_keeps_the_rules_and_the_measured_sizes(self):
        self._sweep([({"kind": kind, "seed": s}, None) for kind in ROUND for s in (*range(SWEPT), *HUGE)])

    def test_every_seed_of_a_desk_and_a_coffee_table_keeps_them_too(self):
        self._sweep([({"kind": kind, "seed": s}, None) for kind in MORE for s in (*range(SWEPT), *HUGE)])

    def test_every_seed_keeps_them_with_its_sizes_at_their_ends(self):
        self._sweep([({"kind": kind, "seed": s}, end) for kind in ROUND for end in ENDS for s in range(EDGED)])

    def test_every_seed_of_the_two_keeps_them_with_its_sizes_at_their_ends(self):
        self._sweep([({"kind": kind, "seed": s}, end) for kind in MORE for end in ENDS for s in range(EDGED)])

    def test_every_seed_keeps_them_with_each_option_forced(self):
        self._forced(ROUND)

    def test_every_seed_of_a_desk_keeps_them_with_each_option_forced(self):
        self._forced(("desk",))

    def test_every_seed_of_a_coffee_table_keeps_them_with_each_option_forced(self):
        self._forced(("coffee",))

    def test_every_seed_of_a_nest_keeps_them_with_its_sizes_at_their_ends(self):
        """The two tables of a nest on each base that has one; and a pair of blocks as near as they come to the edge of an oval."""
        self._sweep([({"kind": "coffee", "seed": s, "base": base, "fitting": "nest"}, end) for base, row in BASES.items() if "nest" in row.takes
                     for end in (None, *ENDS) for s in range(8000, 8004)] + [({"kind": "coffee", "seed": 6237}, None)])

    def _forced(self, kinds) -> None:
        ends = (None, *ENDS)
        self._sweep([({"kind": kind, "seed": s, name: value}, ends[s % 4]) for kind in kinds for name, values in OPTIONS.items()
                     for value in values if made(kind, **{name: value}) for s in range(5000, 5000 + FORCED)])

    def test_every_seed_keeps_them_on_each_base_under_each_top(self):
        self._sweep([({"kind": kind, "seed": s, "base": base, "shape": shape, "top": top}, "either" if s % 2 else None)
                     for kind in ROUND for base in BASES for shape in SHAPES for top in MAKES
                     if made(kind, base=base, shape=shape, top=top) for s in range(7000, 7004)])

    def test_every_seed_of_the_two_keeps_them_on_each_base_with_each_fitting(self):
        """Each base under each shape of top, and each of them with each thing it can have besides."""
        self._sweep([({"kind": kind, "seed": s, "base": base, "shape": shape, **more}, "either" if s % 2 else None)
                     for kind in MORE for base in BASES for shape in SHAPES for more in ({}, *({"fitting": f} for f in FITTINGS))
                     if made(kind, base=base, shape=shape, **more) for s in (7000, 7001)])


class PlanTests(unittest.TestCase):
    def test_same_spec_same_plan(self):
        self.assertEqual(planned(3), plan_table(TableSpec(seed=3)))

    def test_a_colour_seed_changes_colours_only(self):
        differ = 0
        for kind in KINDS:
            for seed in range(8):
                plan, other = planned(seed, kind=kind), planned(seed, kind=kind, color_seed=seed + 100)
                self.assertEqual((other.variants, other.sizes, other.parts, other.weight), (plan.variants, plan.sizes, plan.parts, plan.weight))
                self.assertEqual({r: f.surface for r, f in other.finishes.items()}, {r: f.surface for r, f in plan.finishes.items()})
                differ += other.finishes != plan.finishes
        self.assertGreater(differ, 12)

    def test_a_table_matches_its_chairs(self):
        """One style, place and colour seed give a table and a chair one colour in every surface both have."""
        shared = 0
        for style in styles.STYLES:
            for place in styles.PLACES:
                seats = {f.surface: f.colours[0] for s in range(6)
                         for f in plan_seat(SeatSpec(seed=s, style=style, place=place, color_seed=7)).finishes.values()}
                for kind in KINDS:
                    for seed in range(3) if made(kind, style=style, place=place) else ():
                        for f in planned(seed, kind=kind, style=style, place=place, color_seed=7).finishes.values():
                            shared += f.surface in seats
                            self.assertEqual(seats.get(f.surface, f.colour), f.colour, (style, place, f.surface))
        self.assertGreater(shared, 80)

    def test_seeds_differ_in_structure(self):
        for name, kind in KINDS.items():
            picked = [pick_variants(TableSpec(kind=name, seed=s))[0] for s in range(1500)]
            bases = {b for d in kind.designs for b in d.bases}
            tops, places = {t[0] for d in kind.designs for t in d.tops}, {p for d in kind.designs for p in d.places}
            more = [(f, {t for b in bases for t in (set(BASES[b].takes.get(f, ())) & set(odds) or {"none"})}) for f, odds in kind.fittings.items()]
            for option, every in (("base", bases), ("shape", kind.sizes), ("top", tops), ("edge", EDGES), ("style", styles.STYLES),
                                  ("place", places), *more):
                seen = Counter(getattr(v, option) for v in picked)
                self.assertEqual(set(seen), set(every), (name, option))
                if option not in kind.fittings and len(set(every)) > 1 and (name, option) not in (("desk", "top"), ("desk", "shape"), ("coffee", "top")):     # most have one slab
                    self.assertLess(max(seen.values()), 0.75 * len(picked), (name, option))
            shapes = Counter((v.base, v.form, v.shape, v.top, v.edge, v.stretchers, *(getattr(v, f) for f in kind.fittings)) for v in picked[:48])
            self.assertGreater(len(shapes), 28, name)           # of a sheet of 48

    def test_few_tables_of_a_sheet_are_built_alike(self):
        """Of the outdoor dining and bar tables of seeds 0 to 47 at most three share a structure, and of the café tables that are round,
        slatted and folding too. Of 48 others more may."""
        for name in ("dining", "bar", "cafe"):
            picked = [pick_variants(TableSpec(kind=name, place="outdoor", seed=s))[0] for s in range(48)]
            alike = Counter((v.base, v.form, v.shape, v.top, v.stretchers) for v in picked
                            if name != "cafe" or (v.base, v.shape, v.top) == ("folding", "round", "slats"))
            self.assertLessEqual(max(alike.values()), 3, (name, alike.most_common(3)))

    def test_a_base_is_of_what_it_can_be_made_of(self):
        """In every row of every kind, whatever is picked: a plate, a cast foot, a tulip and a sled are of metal."""
        for form in BASES["sled"].forms:
            self.assertFalse(set(BASES["sled"].forms[form].of) - set(METALS), form)
        cast = {("disc", "plain"), ("cast", "plain"), ("tulip", "plain"), ("twin", "cast"), *((b, f) for b in ("sled", "loop", "lift", "posts") for f in BASES[b].forms), ("pegs", "hairpin"), ("drum", "waisted")}
        for name, kind in KINDS.items():
            for d in kind.designs:
                self.assertLessEqual(set(d.frames), set(FRAMES if name in ROUND else SOLID))
                used = set()
                for base, shape, (make, _) in TableSpec(kind=name).choices(d):
                    frames = {f: forms_for(base, f, shape, make) for f in d.frames}
                    used |= {f for f, forms in frames.items() if forms}
                    self.assertTrue(any(frames.values()), (name, d, base))
                    for frame, forms in frames.items():
                        for form in forms:
                            self.assertTrue(frame in METALS or (base, form) not in cast, (name, d.style, base, form, frame))
                self.assertEqual(used, set(d.frames), (name, d))
            for seed in range(1500):
                v = pick_variants(TableSpec(kind=name, seed=seed))[0]
                self.assertTrue(v.frame in METALS or (v.base, v.form) not in cast, (name, seed, v))

    def test_every_design_can_be_made(self):
        """What a design names exists, and none of its bases, shapes and tops is one that no other of its row goes with."""
        for name, kind in KINDS.items():
            for d in kind.designs:
                choices = TableSpec(kind=name).choices(d)
                for n, row in enumerate((d.bases, d.shapes, d.tops)):
                    self.assertEqual({c[n] for c in choices}, set(row), (name, d))
                self.assertLessEqual(set(d.stretchers), set(STRETCHERS))
                self.assertLessEqual(set(d.edges), set(EDGES))
                for place in d.places:
                    self.assertGreater(styles.STYLES[d.style].places[place], 0)
                    for surface in {*d.frames, *d.bands, *(top[1] for top in d.tops)}:
                        self.assertTrue(styles.colours(d.style, place, surface), d)

    def test_a_bad_spec_raises(self):
        for bad in ({"kind": "altar"}, {"seed": -1}, {"color_seed": -1}, {"style": "baroque"}, {"place": "moon"}, {"base": "none"},
                    {"shape": "star"}, {"top": "none"}, {"surface": "mud"}, {"kind": "cafe", "shape": "oval"},
                    {"kind": "dining", "base": "folding"}, {"base": "turned", "shape": "round"}, {"base": "tulip", "top": "boards"}):
            with self.assertRaises(ValueError, msg=bad):
                TableSpec(**bad)

    def test_a_cast_foot_is_solid(self):
        """A café table's base of cast iron weighs what a real one does, 11 to 25 kg."""
        found = []
        for seed in range(20):
            plan = planned(seed, base="cast", place="indoor", style="bistro")
            foot = replace(plan, parts=tuple(p for p in plan.parts if p.role == "frame"))
            found.append(foot.weight[0])
        self.assertTrue(9.0 < min(found) and max(found) < 27.0, found)

    def test_a_pair_of_pedestals_are_alike(self):
        """Each part of the left one has its twin on the right."""
        for seed in range(12):
            plan = planned(seed, kind="dining", base="twin")
            parts = {p.name: p for p in plan.parts}
            lefts = [n for n in parts if n.endswith(" left")]
            self.assertGreater(len(lefts), 5)
            for name in lefts:
                (lo, hi), (lo2, hi2) = parts[name].box, parts[name.replace(" left", " right")].box
                for k in range(3):
                    self.assertAlmostEqual(hi[k] - lo[k], hi2[k] - lo2[k], places=9, msg=(seed, name))

    def test_sidecar(self):
        for kind in KINDS:
            for seed in range(16):
                plan = planned(seed, kind=kind)
                doc = json.loads(json.dumps(plan_to_dict(plan)))
                self.assertEqual((doc["family"], doc["kind"]), ("tables", kind))
                top = max(v[2] for p in plan.parts if p.role == "top" for m in plan.solids[p.name] for v in m.verts)
                self.assertAlmostEqual(doc["top"]["height"], top, delta=1e-3)
                if plan.kind.persons[1]:
                    self.assertLess(doc["room_under"]["height"], doc["top"]["height"])
                self.assertEqual((doc["seats"], doc["folds"]), (len(doc["places"]), plan.variants.base == "folding"))
                self.assertEqual({r.capitalize() for r in doc["materials"]}, {r.capitalize() for r in plan.finishes})
                for place in doc["places"] if plan.variants.shape != "corner" else ():      # its front is under the top, and who sits there looks at the table
                    x, y = place["seat_front"]
                    turn = math.radians(place["yaw_degrees"])
                    self.assertGreater(-x * math.sin(turn) + y * math.cos(turn), 0.0)
                    self.assertGreater(math.hypot(*place["seat_front_with_arms"]), math.hypot(x, y) - 1e-9)


def put(part: Shape, yaw: float, to: tuple[float, float]) -> Shape:
    """A part of a chair, turned and moved with it."""
    c, s = math.cos(yaw), math.sin(yaw)

    def turned(p: Vec3) -> Vec3:
        return c * p[0] - s * p[1], s * p[0] + c * p[1], p[2]

    def there(p: Vec3) -> Vec3:
        x, y, z = turned(p)
        return x + to[0], y + to[1], z
    if isinstance(part, Bar):
        return replace(part, path=tuple(map(there, part.path)), up=part.up and turned(part.up), ups=tuple(map(turned, part.ups)))
    return replace(part, origin=there(part.origin), x=turned(part.x), y=turned(part.y))


def drawn_up(table: Plan, chair, closer: float = 0.0) -> list[list[Shape]]:
    """The chair's parts at each place, as the sidecar says: its arms at the edge where they do not go under."""
    size, doc = chair.dims, plan_to_dict(table)
    at = "seat_front" if size.arm_height is None or size.arm_height <= doc["arms_under"] else "seat_front_with_arms"
    out = []
    for place in doc["places"]:
        turn, back = math.radians(place["yaw_degrees"]), size.seat_depth / 2 - closer
        x, y = place[at]
        out.append([put(p, turn, (x - back * math.sin(turn), y + back * math.cos(turn))) for p in chair.parts])
    return out


def seat_of(kind: str, **options):
    """A chair, or a bar stool for a bar table."""
    return plan_seat(SeatSpec(kind="stool", height="bar", **options) if kind == "bar" else SeatSpec(**options))


def _run_in(ones: list[Shape], others: list[Shape]) -> str | None:
    for a in ones:
        for b in others:
            if meet(a.box, b.box) and max(surface_problem(a, b)[0], surface_problem(b, a)[0]) > 0.0:
                return f"{a.name} runs into the {b.name}"
    return None


def _set_problem(run: tuple[str, int, float]) -> str | None:
    """What a table's chairs run into, or a seat that does not go under."""
    kind, seed, closer = run
    table = plan_table(TableSpec(kind=kind, seed=seed))
    v = table.variants
    chair = seat_of(kind, seed=seed + 7, style=v.style, place=v.place)
    seats = drawn_up(table, chair, closer)
    for n, seat in enumerate(seats):
        problem = _run_in(seat, list(table.parts)) or _run_in(seat, [p for other in seats[n + 1:] for p in other])
        if problem:
            return problem
    size, sitter = chair.dims, table.kind.sitter
    if size.seat_height + sitter.thigh > table.knee_room + 1e-3:
        return f"no room for the knees over a seat at {size.seat_height:.3f}"
    edge = max(x for x, _ in table.outline), max(y for _, y in table.outline)
    if any(p.front > math.hypot(p.out[0] * edge[0], p.out[1] * edge[1]) - sitter.under + 1e-6 for p in table.places):
        return "a seat that does not go under"
    return None


class SetTests(unittest.TestCase):
    """Chairs, and stools, of a table's style at its places: the only test that knows both families."""

    def test_every_chair_goes_under_and_none_stands_in_another(self):
        found = sweep_problems(_set_problem, [(kind, seed, 0.0) for kind in SEATED for seed in range(SETS)])
        self.assertFalse(found, found[:5])

    def test_a_chair_pushed_too_far_is_seen(self):
        found = sweep_problems(_set_problem, [(kind, seed, 0.30) for kind in ROUND for seed in range(12)])
        self.assertGreater(len(found), 18)

    def test_the_room_kept_for_a_chair_is_a_chairs(self):
        """What a `Sitter` says is the most that a chair or a bar stool of `families/seats` takes: how far ahead of its
        seat its feet and its arms reach, how wide it is, and how high its seat."""
        for kind, seed in ((kind, seed) for kind in ("cafe", "bar", "desk") for seed in range(100)):
            chair, s = seat_of(kind, seed=seed), KINDS[kind].sitter
            front = -chair.dims.seat_depth / 2
            self.assertLessEqual(chair.dims.seat_height, s.seat_height[1])
            for part in chair.parts:
                for x, y, z in (p for m in chair.solids[part.name] for p in m.verts):
                    ahead = front - y
                    most = s.arms if part.name.startswith("arm") else s.middle if abs(x) < s.core else s.sides
                    self.assertLessEqual(ahead, most + 1e-3, (seed, part.name))
                    self.assertLessEqual(-ahead, s.behind + 1e-3, (seed, part.name))
                    self.assertLessEqual(abs(x), s.half + 1e-3, (seed, part.name))


class DeskTests(unittest.TestCase):
    def test_one_sits_at_the_front_between_the_drawers(self):
        for seed in range(60):
            plan = planned(seed, kind="desk")
            doc = plan_to_dict(plan)
            (place,), room = doc["places"], doc["room_under"]
            self.assertEqual(place["yaw_degrees"], 180.0)
            self.assertGreater(room["depth"], 0.43 - 1e-3)
            x = place["seat_front"][0]
            for front in plan.made.fronts:
                if front.cell.startswith("stack"):
                    self.assertFalse(front.rect[0] < x + 0.3 and x - 0.3 < front.rect[1], (seed, front.name))

    def test_an_office_chairs_arms_stop_at_the_edge(self):
        """Arms at 65 cm do not go under a desk with drawers, and its place says where the seat is then."""
        stopped = 0
        for seed in range(40):
            doc = plan_to_dict(planned(seed, kind="desk"))
            if doc["arms_under"] < 0.65:
                stopped += 1
                near, far = (-doc["places"][0][k][1] for k in ("seat_front", "seat_front_with_arms"))
                self.assertGreater(far, near + 0.05)
        self.assertGreater(stopped, 10)

    def test_a_panel_before_the_knees_is_refused(self):
        plan = next(p for p in (planned(s, kind="desk", base="panels", shape="rectangular") for s in range(20)) if p.variants.drawers == "none")
        self.assertIsNone(table_problem(plan))
        rear = next(p for p in plan.parts if p.name == "panel rear")
        moved = replace(rear, origin=(rear.origin[0], rear.origin[1] - 0.35, rear.origin[2]))
        problem = table_problem(replace(plan, parts=tuple(moved if p is rear else p for p in plan.parts)))
        self.assertEqual(problem.rule, "no room for the knees")

    def test_the_rear_of_a_stack_is_closed(self):
        for seed in range(20):
            plan = planned(seed, kind="desk", base="cases")
            backs = [p for p in plan.parts if p.name.startswith("stack") and p.name.endswith("back")]
            self.assertEqual(len(backs), 2 if plan.variants.form == "pair" else 1)

    def test_a_sidecar_that_tells_something_else_is_seen(self):
        plan = planned(0, kind="desk", base="cases", fitting="pigeonholes")
        told = plan_to_dict(plan)
        self.assertIsNone(told_problem(plan, told))
        for change in ({"free": [{**told["free"][0], "z": 0.70}]}, {"free": [{**told["free"][0], "y": [-0.2, 0.3]}]},
                       {"fronts": [{**told["fronts"][0], "y": told["fronts"][0]["y"] - 0.02}, *told["fronts"][1:]]},
                       {"shelves": [{**told["shelves"][0], "clear_height": 1.0}]}, {"fronts": told["fronts"][1:]}):
            self.assertIsNotNone(told_problem(plan, told | change), change)


def _sofa_seat(run: tuple[str, int]) -> float:
    return plan_sofa(SofaSpec(kind="sofa", style=run[0], seed=run[1])).dims.seat_height


class CoffeeTests(unittest.TestCase):
    def test_it_is_as_high_as_the_seat_of_a_sofa(self):
        """At most 11 cm from the seat of any sofa of its style, and on the whole a little lower, as the guides say."""
        apart_ = []
        for style in styles.STYLES:
            seats_ = pooled(_sofa_seat, [(style, s) for s in range(4)], 1)
            for seed in range(12):
                height = planned(seed, kind="coffee", style=style).sizes.height
                apart_ += [height - seat for seat in seats_]
        self.assertLess(max(map(abs, apart_)), 0.11)
        self.assertTrue(-0.05 < sum(apart_) / len(apart_) < 0.0, sum(apart_) / len(apart_))

    def test_nothing_is_a_drawer_under_slats(self):
        """Through the gaps one sees that a front has no box behind it. Whatever the design says, and forced too."""
        slatted = 0
        for name in MORE:
            for d in KINDS[name].designs:
                for top in ((make, of) for make, of in d.tops if make == "slats"):
                    for base in d.bases:
                        slatted += 1
                        for fitting in CLOSED:
                            self.assertEqual(set(offered(fitting, base, "rectangular", top, KINDS[name], d)), {"none"}, (name, d.style, base))
            self.assertFalse(made(name, top="slats", fitting="drawers"))
        self.assertGreater(slatted, 5)

    def test_a_waterfall_is_of_one_material(self):
        """And of one thickness: stone, glass, wood and paint."""
        seen = set()
        for seed in range(40):
            plan = planned(seed, kind="coffee", base="waterfall")
            seen.add(plan.variants.surface)
            self.assertEqual(plan.finishes["body"], plan.finishes["top"])
            thick = {p.name: p.thick for p in plan.parts}
            self.assertAlmostEqual(thick["side left"], thick["top"])
        self.assertEqual(seen, {"stone", "glass", "wood", "paint"})

    def test_the_lower_table_of_a_nest_stands_by_itself_and_goes_under(self):
        for base in ("pegs", "disc", "drum", "square"):
            for seed in range(6):
                plan = planned(seed, kind="coffee", base=base, fitting="nest")
                (high, _), (low, _) = plan.pieces
                self.assertEqual(len(high) + len(low), len(plan.parts))
                self.assertLess(max(p.box[1][2] for p in low), next(p for p in high if p.role == "top").box[0][2], (base, seed))
                told = plan_to_dict(plan)
                self.assertTrue(0.25 <= plan.covered <= 0.75, (base, seed, plan.covered))
                self.assertGreater(told["front_edge"], -plan.sizes.depth / 2 - 0.051)

    def test_a_drum_of_boards_is_hollow(self):
        for seed in range(6):
            plan = planned(seed, kind="coffee", base="drum", surface="wood")
            if plan.variants.frame == "wood" and not plan.low:
                self.assertLess(plan.weight[0], 60.0)


class RuleTests(unittest.TestCase):
    """Each rule flags the fault it is for, made by hand in a good table."""

    def setUp(self):
        self.plan = planned(1, kind="dining", base="square", shape="rectangular", top="slab", place="indoor", style="modern")

    def _rule(self, plan: Plan, name: str, **changes) -> str | None:
        parts = tuple(replace(p, **changes) if p.name == name else p for p in plan.parts)
        self.assertNotEqual(parts, plan.parts)
        problem = table_problem(replace(plan, parts=parts))
        return problem and problem.rule

    def test_a_good_plan_passes(self):
        self.assertIsNone(table_problem(self.plan))

    def test_a_top_off_its_rails(self):
        x, y, z = next(p for p in self.plan.parts if p.name == "top").origin
        self.assertEqual(self._rule(self.plan, "top", origin=(x, y, z + 0.002)), "floats")
        self.assertEqual(self._rule(self.plan, "top", origin=(x, y, z - 0.006)), "goes too far into what holds it")

    def test_a_leg_off_the_ground(self):
        path = next(p for p in self.plan.parts if p.name == "leg front left").path
        for z, rule in ((0.002, "off the ground"), (-0.01, "below the ground")):
            self.assertEqual(self._rule(self.plan, "leg front left", path=((*path[0][:2], z), *path[1:])), rule)

    def test_what_carries_the_top_shows_past_it(self):
        """Fins with one reach for both their ends, and a hairpin's plate at the edge of a round; a handle stands out as it has to."""
        fins, pegs = (planned(3, kind="coffee", base=base, shape="free") for base in ("fins", "pegs"))
        fin = next(p for p in fins.parts if p.name == "fin 0")
        self.assertIsNone(table_problem(fins))
        self.assertEqual(self._rule(fins, "fin 0", outline=tuple((1.25 * u, w) for u, w in fin.outline), joins=()), "shows past the top")
        hair = next(p for p in (planned(s, kind="coffee", base="pegs", shape="oval") for s in range(30)) if p.variants.form == "hairpin" and not p.low)
        self.assertIsNone(table_problem(hair))
        out = {name: tuple(c + by for c, by in zip(place, (0.024 * (1 if place[0] > 0 else -1), 0.0, 0.0))) for name, place in
               ((p.name, p.origin) for p in hair.parts if p.name.startswith("plate"))}
        parts = tuple(replace(p, origin=out[p.name]) if p.name in out else p for p in hair.parts)
        self.assertEqual(_edge_problem(replace(hair, parts=parts)).rule, "shows past the top")
        drawn = next(p for p in (planned(s, kind="coffee", base="square", fitting="drawers") for s in range(30)) if p.variants.handle_of != "none")
        self.assertIsNone(table_problem(drawn))

    def test_a_base_that_reaches_past_its_top_says_so(self):
        """Without its word a round folding table is refused: its legs cross in a square."""
        plan = planned(1, base="folding", shape="round")
        self.assertIsNone(table_problem(plan))
        with mock.patch.dict(BASES, folding=replace(BASES["folding"], past={})):
            self.assertEqual(table_problem(plan).rule, "shows past the top")

    def test_a_lower_table_that_does_not_nest(self):
        """One moved out to the side, one right under the other, and one before it."""
        plan = planned(2, kind="coffee", base="drum", shape="round", fitting="nest")
        sizes, _ = plan.low
        self.assertIsNone(_nest_problem(plan))
        for at, rule in (((0.95 * plan.sizes.width, 0.0), "does not nest"), ((0.0, 0.0), "does not nest"), ((0.0, -0.45 * plan.sizes.width), "stands before the other")):
            self.assertEqual(_nest_problem(replace(plan, low=(sizes, at))).rule, rule)

    def test_a_small_foot_tips_when_someone_leans_on_the_edge(self):
        """The same table on a plate half as wide: it stands by itself, and not with arms on its edge."""
        plan = planned(4, base="disc", shape="round", surface="wood")
        self.assertIsNone(table_problem(plan))
        plate = next(p for p in plan.parts if p.name == "plate")
        small = replace(plan, parts=tuple(replace(p, outline=tuple((0.5 * x, 0.5 * y) for x, y in plate.outline)) if p is plate else p
                                          for p in plan.parts))
        problem = table_problem(small)
        self.assertEqual(problem.rule, "tips over")
        self.assertIn("with 15 kg at", problem.detail)

    def test_a_table_no_one_can_sit_at(self):
        """A rail across the front of the seats, and one in the way of the knees."""
        w, d = self.plan.sizes.width / 2, self.plan.sizes.depth / 2 - self.plan.sizes.inset - self.plan.sizes.leg / 2
        x = w - self.plan.sizes.inset - self.plan.sizes.leg / 2
        rails = {side: next(p for p in self.plan.parts if p.name == f"apron {side}") for side in ("front", "rear")}
        for z, rule in ((0.25, "no room to sit"), (0.56, "no room for the knees")):
            low = [replace(rails[side], name=f"low {side}", path=((-x, y, z), (x, y, z)), height=0.03) for side, y in (("front", -d), ("rear", d))]
            problem = table_problem(replace(self.plan, parts=(*self.plan.parts, *low)))
            self.assertEqual(problem and problem.rule, rule)

    def test_two_ends_with_nothing_between_them(self):
        for base, ties in (("trestle", ("beam", "rod")), ("sled", ("rail front", "rail rear", "beam"))):
            for seed in range(12):
                plan = planned(seed, kind="bar", base=base)
                loose = replace(plan, parts=tuple(p for p in plan.parts if p.name not in ties))
                problem = table_problem(loose)
                self.assertEqual(problem and problem.rule, "racks", plan.variants)

    def test_a_plate_on_the_floor_takes_no_room(self):
        """Feet go over it: the room under a table on a column is told as open at its edge."""
        for base in ("disc", "cast", "tulip"):
            for seed in range(8):
                room = plan_to_dict(planned(seed, base=base))["room_under"]
                self.assertEqual((room["width"], room["end_width"]), (None, None), (base, seed))

    def test_a_stretcher_across_an_end_leaves_the_width_between_its_legs(self):
        """Told as wide as without the stretchers; and beside a post in the middle, up to the upright next to it."""
        for kind, seed in (("dining", 210041), ("bar", 210011)):
            plan = planned(seed, kind=kind)
            told = plan_to_dict(plan)["room_under"]
            bare = replace(plan, parts=tuple(p for p in plan.parts if not p.name.startswith("stretcher")))
            self.assertLess(len(bare.parts), len(plan.parts))
            self.assertEqual(told, plan_to_dict(bare)["room_under"])
            legs = {p.name: p.box for p in plan.parts}
            self.assertAlmostEqual(told["end_width"], legs["leg rear right"][0][1] - legs["leg front right"][1][1], delta=2e-3)
        beside = 0
        for seed in range(60):
            plan = planned(seed, kind="bar", base="sled")
            room = plan_to_dict(plan)["room_under"]["end_width"]
            if plan.variants.form == "barred" and room is not None:         # None where its frames stand far in
                beside += 1
                post = next(p for p in plan.parts if p.name == "post right").box
                self.assertTrue(LEAST < room < plan.sizes.depth / 2 - post[1][1], (seed, room))
        self.assertGreater(beside, 3)

    def test_a_table_unlike_a_measured_one(self):
        sizes = replace(self.plan.sizes, height=0.95)
        self.assertEqual(table_problem(replace(self.plan, sizes=sizes)).rule, "unlike a measured one")


class MeshTests(unittest.TestCase):
    def _plans(self):
        for kind in KINDS:
            for base in BASES:
                if made(kind, base=base):
                    yield from (planned(seed, kind=kind, base=base) for seed in range(2))

    def test_every_part_is_a_closed_mesh_with_uvs(self):
        for plan in self._plans():
            for name, meshes in plan.solids.items():
                for mesh in meshes:
                    self.assertGreater(signed_volume(mesh), 0.0, (plan.spec, name))
                    self.assertGreater(min(face_area(mesh, f) for f in mesh.faces), 1e-10, (plan.spec, name))
                    self.assertEqual([len(f) for f in mesh.faces], [len(c) for c in mesh.uvs], (plan.spec, name))
                    edges = Counter(e for f in mesh.faces for e in zip(f, (*f[1:], f[0])))
                    self.assertEqual(set(edges.values()), {1}, (plan.spec, name))
                    self.assertTrue(all((b, a) in edges for a, b in edges), (plan.spec, name))

    def test_the_mesh_is_where_the_part_is(self):
        """The rules read the parts, the game the meshes: no point of a mesh lies outside its part."""
        for plan in self._plans():
            for part in plan.parts:
                if type(part) in (Bar, Slab):
                    out = min(part.depth(v) for m in plan.solids[part.name] for v in m.verts)
                    self.assertGreater(out, -2e-3, (plan.spec, part.name))

    def test_a_coarser_mesh_is_the_same_table(self):
        for plan in self._plans():
            fine, coarse = plan.meshes(), plan.meshes(Detail(0.5))
            self.assertLess(sum(map(triangles, coarse.values())), sum(map(triangles, fine.values())))
            for a, b in zip(bounds(list(fine.values())), bounds(list(coarse.values()))):
                self.assertLess(math.dist(a, b), 0.012, plan.spec)


if __name__ == "__main__":
    unittest.main()
