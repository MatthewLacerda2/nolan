"""Tests for the cabinets family, without Blender: its plans, rules, meshes, sidecar and seed sweep. Run with plain Python:

    make test-pure T=tests/pure_cabinets.py

What needs Blender is in tests/test_cabinets.py.
"""
import functools
import json
import math
import unittest
from collections import Counter
from dataclasses import asdict, replace
from unittest import mock

from core.furniture import styles
from core.furniture.parts import Bar, Slab
from core.furniture.rules import feet
from core.mesh import Detail, bounds, face_area, signed_volume, triangles
from core.streams import Stream
from families.cabinets import standing
from families.cabinets.kinds import BASES, BODIES, FITS, FRONTS, HANDLES, KINDS, LEGS, LOOKS, TOPS
from families.cabinets.layout import cells_in, parse, solve
from families.cabinets.measured import ratios, spans_of
from families.cabinets.plan import Plan, plan_cabinet, plan_to_dict
from families.cabinets.rules import cabinet_problem, size_ranges
from families.cabinets.runs import SINK_UNIT
from families.cabinets.spec import CabinetSpec
from families.cabinets.structure import pick_variants
from families.seats.plan import plan_seat
from families.seats.spec import SeatSpec
from families.tables.plan import plan_table
from families.tables.spec import TableSpec
from tests.cabinets_told import told_problem
from tests.measured import span_problem
from tests.sweep import sweep_problems

SWEPT, FORCED, EDGED = 160, 3, 40      # seeds of a kind as they come, of each option forced, and with every size at an end
HUGE = (10 ** 6, 10 ** 9 + 7, 2 ** 31, 2 ** 63)
ENDS = {"low": lambda stream, span: span[0], "high": lambda stream, span: span[1],
        "either": lambda stream, span: span[int(stream.share() * 2)]}      # every size at an end of its range
OPTIONS = {"style": styles.STYLES, "base": BASES, "top": TOPS, "front": FRONTS, "fit": FITS, "handle": HANDLES, "body": BODIES}
HOUSE = tuple(k for k in KINDS if k not in ("filing", "kitchen"))        # these two have files of their own, tests/pure_filing.py and tests/pure_kitchens.py
NARROW = 3e-5           # m
REACHED = 1500          # seeds that between them pick every layout of a kind


@functools.lru_cache(maxsize=None)
def planned(seed: int, **options) -> Plan:
    return plan_cabinet(CabinetSpec(seed=seed, **options))


def made(kind: str, **options) -> bool:
    try:
        return bool(CabinetSpec(kind=kind, **options))
    except ValueError:
        return False


def _variant_problem(plan: Plan) -> str | None:
    """A variant that names what the cabinet does not have, or not what it has."""
    v, of, fronts = plan.variants, plan.finishes, plan.made.fronts
    names, looks = [p.name for p in plan.parts], {f.look for f in fronts}
    handled = any(n.startswith("handle ") for n in names)
    if v.run:
        return _kitchen_problem(plan, looks, handled)
    channel = any(c.z1 - f.rect[3] > 0.01 for f in fronts for c in plan.made.cells if c.name == f.cell and v.fit in ("inset", "framed"))
    has = {
        "front": not fronts if v.front == "none" else v.front in looks,
        "fit": (v.fit == "none") == (not fronts) and ("stile left" in names) == (v.fit == "framed"),
        "handle": handled == (v.handle in ("knob", "bar", "cup", "bail", "ring", "recess")) and (not channel or v.handle == "channel"),
        "cup and bail": v.handle not in ("cup", "bail") or any(f.drawer for f in fronts),
        "handle_of": (v.handle_of == "none") != handled and (not handled or of["handle"].surface == v.handle_of),
        "front_of": (v.front_of == "none") == (not fronts) and ("front" not in of or of["front"].surface == v.front_of),
        "body": of["body"].surface == v.body, "top_of": of["top"].surface == v.top_of,
        "base_of": "frame" not in of or of["frame"].surface == v.base_of,
        "top": ("moulding" in names, "gallery rear" in names, any(n.startswith("cornice") for n in names)) == tuple(v.top == t for t in ("moulded", "gallery", "cornice")),
        "base": {"floor": "kick" in names or v.form == "stairs", "posts": "post front 0" in names, "sled": "sled left" in names, "hairpin": "plate front left" in names, "castors": "axle front left" in names}
        .get(v.base, "leg front left" in names if v.base in (*LEGS, "metal") else "base front" in names),
        "turning": (v.turning == "none") == (v.base != "turned"), "slats": (v.slats == "none") == ("slatted" not in looks),
        "panes": v.panes == "none" or any(" bar " in n for n in names),
        "brace": (any(n.startswith("brace") for n in names), any(n.startswith("back rail") for n in names)) == (v.brace == "cross", v.brace == "rails")}
    wrong = [name for name, right in has.items() if not right]
    return f"its variants say otherwise of its {wrong}: {v}" if wrong else None


def _kitchen_problem(plan: Plan, looks: set[str], handled: bool) -> str | None:
    v, r, of, names = plan.variants, plan.variants.run, plan.finishes, [p.name for p in plan.parts]
    low, high = v.form != "wall", v.form != "base"
    def any_(start: str) -> bool:
        return any(n.startswith(start) for n in names)
    has = {
        "front": v.front in looks or not looks - {"glass"}, "handle": not handled or v.handle in ("knob", "bar", "cup", "bail"),
        "body": "body" not in of or of["body"].surface == v.body, "upper_of": ("upper" in of) == (v.upper_of != "same" and high),
        "tones": not {"upper", "front"} <= set(of) or of["upper"] != of["front"], "sink unit": all(s.width <= SINK_UNIT[1] + 1e-9 for s in r.floor if s.what == "sink"),
        "top_of": ("top" in of) == low and (not low or of["top"].surface == v.top_of), "top": v.top == "cornice" or not any("cornice" in n for n in names),
        "tall": any_("tall ") == (r.tall != "none" and low), "sink": ("sink" in names) == (r.sink != "none" and low), "tap": ("tap" in names) == (r.tap != "none" and low),
        "bowls": ("sink divider" in names) == (r.bowls == 2 and low), "bridge": ("tap bridge" in names) == (r.tap == "bridge" and low),
        "upstand": any_("upstand") == (r.upstand != "none" and low), "ends": any_("waterfall") == (r.ends == "waterfall" and low),
        "gaps": {g.what for g in plan.made.run.gaps} == set(r.gaps) - (set() if low else {"cooker", "dishwasher"}) | ({"hood"} if high and "cooker" in r.gaps else set()),
        "base": any("kick" in n for n in names) == low == (v.base == "kick")}
    wrong = [name for name, right in has.items() if not right]
    return f"its variants say otherwise of its {wrong}: {v}" if wrong else None


def _shelf_problem(plan: Plan) -> str | None:
    """Something that stands where the sidecar says there is room to put things."""
    for h in plan.made.shelves:
        up = h.z + (h.clear if h.clear is not None else 0.10)
        lo, hi = (h.x0 + 0.004, h.y0 + 0.004, h.z + 0.004), (h.x1 - 0.004, h.y1 - 0.004, up - 0.004)
        for p in plan.parts:
            if p.role != "handle" and all(p.box[0][k] < hi[k] and lo[k] < p.box[1][k] for k in range(3)):
                if any(all(lo[k] < q[k] < hi[k] for k in range(3)) for q in p.samples):
                    return f"the {p.name} stands in the open cell {h.cell}"
    return None


def _needle_problem(plan: Plan) -> str | None:
    """A face so narrow that core/built.py would refuse it, or nearly: a rod bent tighter than it is thick has them."""
    for name, meshes in plan.solids.items():
        for m in meshes:
            for f in m.faces:
                longest = max(math.dist(m.verts[i], m.verts[j]) for i, j in zip(f, (*f[1:], f[0])))
                if 2 * face_area(m, f) < NARROW * longest:
                    return f"{name}: a face {2 * face_area(m, f) / longest:.1e} m wide"
    return None


def _problem(run: tuple[dict, str | None]) -> str | None:
    """What is wrong with one plan of the sweep: its options, and the end its sizes are at."""
    options, end = run
    with mock.patch.object(Stream, "draw", ENDS[end] if end else Stream.draw):
        plan = plan_cabinet(CabinetSpec(**options))
    problem = cabinet_problem(plan) or _variant_problem(plan) or _shelf_problem(plan) or _needle_problem(plan) or told_problem(plan, plan_to_dict(plan))
    if problem:
        return str(problem)
    for name, value in options.items():
        there = {**asdict(plan.variants), **(vars(plan.variants.run) if plan.variants.run else {}), "worktop": plan.variants.top_of, "tone": "one" if plan.variants.upper_of == "same" else "two"}
        if name not in ("seed", "kind") and there[name] != value:
            return f"{name} is {there[name]}, not the {value} asked for"
    for axis, value, (lo, hi) in zip("XYZ", plan.size, size_ranges(plan)):
        if not lo - 1e-3 <= value <= hi + 1e-3:
            return f"{value:.3f} m along {axis}, outside {lo} to {hi}"
    count = sum(triangles(m) for some in plan.solids.values() for m in some)
    if count > plan.kind.triangle_ceiling / 2:
        return f"{count} triangles, over half the ceiling"
    return span_problem(spans_of(plan), ratios(plan))


# what a sweep plans: (options, the end its sizes are at)

def as_they_come(kinds, count: int = SWEPT) -> list:
    return [({"kind": kind, "seed": s}, None) for kind in kinds for s in (*range(count), *HUGE)]


def at_their_ends(kinds, count: int = EDGED) -> list:
    return [({"kind": kind, "seed": s}, end) for kind in kinds for end in ENDS for s in range(count)]


def with_options(kinds, options, count: int = FORCED) -> list:
    ends = (None, *ENDS)
    return [({"kind": kind, "seed": s, name: value}, ends[s % 4]) for kind in kinds for name, values in options.items()
            for value in values if made(kind, **{name: value}) for s in range(5000, 5000 + count)]


def in_each_layout(kinds) -> list:
    return [({"kind": kind, "seed": s}, end) for kind in kinds for s in _seeds_of_layouts(kind) for end in ("low", "high")]


def in_each_form(kinds) -> list:
    return [({"kind": kind, "seed": 7000, "form": form, name: value}, "either") for kind in kinds for form in KINDS[kind].forms
            for name, values in (("base", BASES), ("front", FRONTS)) for value in values if made(kind, form=form, **{name: value})]


def _seeds_of_layouts(kind: str) -> list[int]:
    """A seed for each layout of each form."""
    seen = {}
    for seed in range(REACHED):
        v = pick_variants(CabinetSpec(kind=kind, seed=seed))
        seen.setdefault((v.form, v.layout), seed)
    every = {(name, y.text) for name, form in KINDS[kind].forms.items() for y in form.layouts}
    if set(seen) != every:
        raise AssertionError(f"{kind}: no seed below {REACHED} picks {sorted(every - set(seen))}")
    return list(seen.values())


def sweep(test: unittest.TestCase, runs: list) -> None:
    found = sweep_problems(_problem, runs)
    test.assertFalse(found, f"{len(found)} of {len(runs)}: {found[:5]}")


class SweepTests(unittest.TestCase):
    """The sweep, in parts that CI can share out."""

    def test_every_seed_keeps_the_rules_and_the_measured_sizes(self):
        sweep(self, as_they_come(HOUSE))

    def test_every_seed_keeps_them_with_its_sizes_at_their_ends(self):
        sweep(self, at_their_ends(HOUSE))

    def test_every_seed_keeps_them_with_each_option_forced(self):
        sweep(self, with_options(HOUSE, OPTIONS))

    def test_every_seed_keeps_them_in_each_layout_at_both_ends_of_its_sizes(self):
        sweep(self, in_each_layout(HOUSE))

    def test_every_seed_keeps_them_in_each_form_on_each_base_and_with_each_front(self):
        sweep(self, in_each_form(HOUSE))


class LayoutTests(unittest.TestCase):
    def test_a_layout_fills_its_area(self):
        cells, members = solve(parse("0.5: drawer | drawer / 2* pair | open, books"), (-0.6, 0.6, 0.1, 1.1), 0.02, 0.02, 0.3, 0.0)
        self.assertEqual([c.what for c in cells], ["drawer", "drawer", "pair", *["open"] * (len(cells) - 3)])
        self.assertAlmostEqual(cells[0].height * 2, cells[2].height, places=9)
        self.assertAlmostEqual(cells[2].width, 2 * cells[3].width, places=9)
        area = sum(c.width * c.height for c in cells) + sum((m.x1 - m.x0) * (m.z1 - m.z0) for m in members)
        self.assertAlmostEqual(area, 1.2, places=9)

    def test_a_cell_no_one_knows_is_refused(self):
        with self.assertRaises(ValueError):
            parse("drawer / window")
        self.assertEqual(cells_in("glazed // 0.4: drawer | drawer / books"), ("glazed", "drawer", "drawer", "open"))


class PlanTests(unittest.TestCase):
    def test_same_spec_same_plan(self):
        self.assertEqual(planned(3), plan_cabinet(CabinetSpec(seed=3)))

    def test_a_colour_seed_changes_colours_only(self):
        differ = 0
        for kind in KINDS:
            for seed in range(6):
                plan, other = planned(seed, kind=kind), planned(seed, kind=kind, color_seed=seed + 100)
                self.assertEqual((other.variants, other.sizes, other.parts), (plan.variants, plan.sizes, plan.parts))
                differ += other.finishes != plan.finishes
        self.assertGreater(differ, 20)

    def test_a_cabinet_matches_its_chairs_and_tables(self):
        """One style and colour seed give all of a room one colour in every surface that two of them have."""
        shared = 0
        for style in styles.STYLES:
            room = {f.surface: f.colour for s in range(4) for f in plan_table(TableSpec(seed=s, style=style, place="indoor", color_seed=7)).finishes.values()}
            room |= {f.surface: f.colours[0] for s in range(4) for f in plan_seat(SeatSpec(seed=s, style=style, place="indoor", color_seed=7)).finishes.values()}
            for kind in KINDS:
                for seed in range(3):
                    for role, f in planned(seed, kind=kind, style=style, color_seed=7).finishes.items():
                        if role not in ("inside", "upper"):          # the wall units of a two-toned kitchen
                            shared += f.surface in room
                            self.assertEqual(room.get(f.surface, f.colour), f.colour, (style, kind, role))
        self.assertGreater(shared, 80)

    def test_seeds_differ_in_structure(self):
        """At least 30 of the 48 on a sheet differ in what they are built of, sizes, colours and materials left out."""
        for kind in KINDS:
            for first in (0, 48, 96):
                picked = [pick_variants(CabinetSpec(kind=kind, seed=s)) for s in range(first, first + 48)]
                self.assertGreaterEqual(len({(v.form, v.layout, v.base, v.front, v.fit) for v in picked}), 30, kind)
                self.assertGreaterEqual(len({(v.form, v.layout) for v in picked}), 11, kind)       # the grid alone

    def test_every_choice_is_reached(self):
        """What a style's look and a form name is picked by some seed, and nothing takes over."""
        seen = {name: Counter() for name in (*OPTIONS, "form")}
        for kind in KINDS:
            for s in range(400):
                v = pick_variants(CabinetSpec(kind=kind, seed=s))
                for name in seen:
                    seen[name][(kind, v.form) if name == "form" else getattr(v, name)] += 1
        for name, values in OPTIONS.items():
            self.assertEqual(set(seen[name]), set(values), name)
        self.assertEqual(set(seen["form"]), {(k, f) for k, row in KINDS.items() for f in row.forms})
        self.assertLess(max(seen["base"].values()), 600)
        for look in LOOKS.values():
            for name, odds in (("front", look.fronts), ("fit", look.fits), ("base", look.bases), ("top", look.tops), ("handle", look.handles), ("body", look.bodies)):
                self.assertLessEqual(set(odds), set(OPTIONS[name]))

    def test_a_bad_spec_raises(self):
        for bad in ({"kind": "altar"}, {"seed": -1}, {"color_seed": -1}, {"style": "baroque"}, {"form": "frame"}, {"base": "none"}, {"front": "star"},
                    {"kind": "bookcase", "form": "stairs", "front": "flat"}, {"style": "modern", "handle": "bail"}, {"front": "slatted", "handle": "knob"},
                    {"form": "bow", "front": "raised"}):
            with self.assertRaises(ValueError, msg=bad):
                CabinetSpec(**bad)

    def test_sidecar(self):
        for kind in (*HOUSE, "filing"):
            for seed in range(16):
                plan = planned(seed, kind=kind)
                doc = json.loads(json.dumps(plan_to_dict(plan)))
                self.assertEqual((doc["family"], doc["kind"], doc["hangs"]), ("cabinets", kind, False))
                self.assertEqual(set(doc["materials"]), set(plan.finishes))
                self.assertLessEqual(doc["top"]["z"], doc["dimensions"]["height"] + 1e-3)
                closed = [c for c in plan.made.cells if c.closed]
                self.assertGreaterEqual(len(doc["fronts"]), len(closed))
                for f in doc["fronts"]:
                    self.assertEqual(f["hinge"] in ("left", "right"), f["kind"] == "door", f)
                    self.assertTrue(f["pulls"])
                    for x, _, z in f["pulls"]:
                        self.assertTrue(f["x"][0] <= x <= f["x"][1] and f["z"][0] <= z <= f["z"][1], f)
                    if f["kind"] == "door" and plan.variants.handle in ("knob", "bar", "ring"):     # on the side that opens
                        middle = sum(f["x"]) / 2
                        self.assertEqual(f["pulls"][0][0] > middle, f["hinge"] == "left", f)

    def test_a_sidecar_that_tells_what_is_not_there_is_caught(self):
        """What `told_problem` flags, in the sweep and here: each fault made by hand in a good one."""
        def fault(plan: Plan, change) -> str:
            told = json.loads(json.dumps(plan_to_dict(plan)))
            self.assertIsNone(told_problem(plan, told))
            change(told)
            return told_problem(plan, told) or ""
        crowned = planned(1, kind="wardrobe", top="cornice")
        self.assertIn("top: ", fault(crowned, lambda d: d["top"].update(z=d["top"]["z"] - sum(crowned.sizes.crown))))
        stairs = next(p for p in (planned(s, kind="bookcase", form="stairs") for s in range(40)) if p.variants.layout == "4 4 2 2")
        x0, x1 = plan_to_dict(stairs)["top"]["x"]
        self.assertGreater(x1 - x0, 0.6)                    # both of the highest columns
        self.assertIn("told 0 times", fault(stairs, lambda d: d["top"].update(x=[x0, (x0 + x1) / 2])))
        self.assertIn("told 2 times", fault(stairs, lambda d: d["shelves"].append(d["shelves"][0] | {"cell": "again"})))
        table = planned(1, kind="bedside", form="table")
        self.assertIn("told 0 times", fault(table, lambda d: d["shelves"].pop()))        # the one low between its legs
        for kind, handle in (("bookcase", "cutout"), ("bedside", "channel"), ("dresser", "bail"), ("dresser", "none")):
            plan = planned(3, kind=kind, handle=handle)
            for by in ((0.0, -0.05, 0.0), (0.0, 0.0, -0.04)) if handle != "none" else ((0.0, -0.05, 0.0),):
                if handle in ("cutout", "channel") and by[1]:
                    continue                                # a hole has no depth of its own
                self.assertIn("its pull", fault(plan, lambda d: d["fronts"][0].update(pulls=[[a + b for a, b in zip(d["fronts"][0]["pulls"][0], by)]])), handle)
        bow = planned(1, kind="dresser", form="bow")
        self.assertIn("its face", fault(bow, lambda d: d["fronts"][-1].update(y=d["fronts"][-1]["y"] + 0.01)))

    def test_a_handle_stands_off_a_bowed_front_as_off_a_flat_one(self):
        """How far before the face each pull is, where it is: what the bow falls back by is not added to it."""
        for handle in ("knob", "bar", "ring", "bail"):
            style = "traditional" if handle == "bail" else "bistro"
            for seed in range(12):
                bow, flat = (planned(seed, kind="dresser", form=form, style=style, front="flat", handle=handle) for form in ("bow", "chest"))
                off = flat.made.fronts[0].y0 - flat.made.fronts[0].pulls[0][1]
                half, reach = bow.sizes.width / 2, bow.sizes.bow
                middle = -bow.sizes.depth / 2
                for x, y, _ in (p for f in bow.made.fronts for p in f.pulls):
                    turn = math.hypot(1.0, 2 * reach * x / half ** 2)
                    self.assertAlmostEqual((middle + reach * (x / half) ** 2 - y) / turn, off, delta=0.003, msg=(handle, seed))


class RuleTests(unittest.TestCase):
    """Each rule flags the fault it is for, made by hand in a good cabinet."""

    def setUp(self):
        self.plan = planned(2, kind="dresser", form="chest", front="flat", fit="inset", handle="knob", base="plinth")

    def _rule(self, plan: Plan, name: str | None = None, **changes) -> str | None:
        if name:
            parts = tuple(replace(p, **changes) if p.name == name else p for p in plan.parts)
            self.assertNotEqual(parts, plan.parts)
            plan = replace(plan, parts=parts)
        problem = cabinet_problem(plan)
        return problem and problem.rule

    def _fronts(self, **changes) -> Plan:
        first, *rest = self.plan.made.fronts
        return replace(self.plan, made=replace(self.plan.made, fronts=(replace(first, **changes), *rest)))

    def test_a_good_plan_passes(self):
        self.assertIsNone(cabinet_problem(self.plan))

    def test_a_front_off_its_place(self):
        x0, x1, z0, z1 = self.plan.made.fronts[0].rect
        self.assertEqual(self._rule(self._fronts(rect=(x0 - 0.05, x1, z0, z1))), "a front leaves the case")
        self.assertEqual(self._rule(self._fronts(rect=(x0, x1, z0 + 0.004, z1))), "the gap round a front")
        self.assertEqual(self._rule(self._fronts(rect=(x0, x1, z1 - 0.05, z1))), "a cell too small or too large for what it holds")
        over = planned(2, kind="dresser", form="chest", front="flat", fit="overlay")
        first, second, *rest = over.made.fronts
        low = replace(first, rect=(*first.rect[:2], first.rect[2] - 0.01, first.rect[3]))
        self.assertEqual(self._rule(replace(over, made=replace(over.made, fronts=(low, second, *rest)))), "two fronts overlap")

    def test_a_back_that_is_not_at_the_rear(self):
        back = next(p for p in self.plan.parts if p.name == "back")
        x, y, z = back.origin
        self.assertEqual(self._rule(self.plan, "back", origin=(x, y - 0.1, z)), "no back behind a cell")
        self.assertEqual(self._rule(replace(self.plan, parts=tuple(p for p in self.plan.parts if p is not back))), "no back behind a cell")
        stairs = planned(1, kind="bookcase", form="stairs")
        self.assertIsNone(cabinet_problem(stairs))
        self.assertEqual(self._rule(replace(stairs, parts=tuple(p for p in stairs.parts if p.name != "back 1"))), "no back behind a cell")

    def test_what_is_let_in_comes_out_under_a_moulding(self):
        for kind in ("bedside", "dresser", "sideboard"):
            for seed in range(6):
                plan = planned(seed, kind=kind, top="moulded", fit="inset")
                low = min(v[2] for m in plan.solids["moulding"] for v in m.verts)
                self.assertLess(max(f.rect[3] for f in plan.made.fronts), low)

    def test_a_part_off_its_joint(self):
        def moved(name: str, by: tuple[float, float, float]) -> dict:
            p = next(p for p in self.plan.parts if p.name == name)
            return {"origin": tuple(a + b for a, b in zip(p.origin, by))}
        self.assertEqual(self._rule(self.plan, "top", **moved("top", (0.0, 0.0, 0.004))), "floats")
        self.assertEqual(self._rule(self.plan, "top", **moved("top", (0.0, 0.0, -0.006))), "goes too far into what holds it")

    def test_a_shelf_too_long_for_its_thickness(self):
        case = planned(1, kind="bookcase", form="tall")
        thin = tuple((name, free * 1.5, thick) for name, free, thick in case.made.spans)
        self.assertEqual(self._rule(replace(case, made=replace(case.made, spans=(*case.made.spans, *((n, 1.2, 0.02) for n, _, _ in thin[:1]))))), "a shelf that sags")

    def test_a_cabinet_that_falls_over_by_itself(self):
        """The same one on feet all at its front."""
        parts = tuple(p for p in self.plan.parts if p.name not in ("base rear", "base left", "base right"))
        self.assertEqual(self._rule(replace(self.plan, parts=parts)), "tips over")

    def test_a_cabinet_unlike_a_measured_one(self):
        self.assertEqual(self._rule(replace(self.plan, spec=CabinetSpec(kind="wardrobe"))), "unlike a measured one")


class StandingTests(unittest.TestCase):
    """How a tall piece is tried: every drawer out and full, and a pull at its head."""

    def test_the_sums(self):
        """60 kg, its middle 20 cm behind its front feet: a pull of 44 N at 1 m does not tip it, and at 40 kg on 10 cm it does."""
        self.assertIsNone(standing.tips(60.0, 0.0, -0.2, 1.0, [], []))
        self.assertIn("pull", standing.tips(40.0, 0.0, -0.1, 1.0, [], []))

    def test_full_drawers_tip_a_light_chest(self):
        """The loads of its drawers turn it by what their weight times how far they come out says."""
        plan = planned(2, kind="dresser", form="tall")
        kg, _, y = plan.weight
        toe = min(p[1] for p in feet(plan.solids))
        own = [standing.Drawer(f, 4.0, 9.0, plan.made.depths[f.cell][0], 0.42) for f in plan.made.fronts if f.drawer]
        self.assertGreater(len(own), 2)
        turn = kg * (y - toe) - sum(4.0 * 0.28 - 9.0 * (d.y0 + 0.21 - 0.28 - toe) for d in own)
        self.assertEqual(standing.tips(kg, y, toe, 0.70, own, []) is None, turn >= 0)
        self.assertIn("drawer", standing.tips(kg, y, toe, 0.70, [replace(d, load=60.0) for d in own], []))

    def test_only_a_tall_piece_that_would_tip_is_fixed(self):
        found = {kind: [planned(s, kind=kind) for s in range(40)] for kind in HOUSE}
        for plans in found.values():
            for plan in plans:
                self.assertEqual(plan.fixed, plan_to_dict(plan)["fixed_to_wall"])
                if plan.size[2] < standing.SCOPE:
                    self.assertFalse(plan.fixed)
        self.assertGreater(sum(p.fixed for p in found["bookcase"]), 4)
        self.assertLess(sum(p.fixed for p in found["sideboard"]), 8)


class MeshTests(unittest.TestCase):
    def _plans(self):
        for kind, row in KINDS.items():
            for form in row.forms:
                yield planned(1, kind=kind, form=form)
        for name, values in (("front", FRONTS), ("base", BASES), ("handle", HANDLES), ("top", TOPS)):
            for value in values:
                kind = next(k for k in ("sideboard", "wardrobe", "bookcase", "filing", "kitchen") if made(k, **{name: value}))
                yield planned(2, kind=kind, **{name: value})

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

    def test_a_coarser_mesh_is_the_same_cabinet(self):
        for plan in self._plans():
            fine, coarse = plan.meshes(), plan.meshes(Detail(0.5))
            self.assertLessEqual(sum(map(triangles, coarse.values())), sum(map(triangles, fine.values())))
            for a, b in zip(bounds(list(fine.values())), bounds(list(coarse.values()))):
                self.assertLess(math.dist(a, b), 0.012, plan.spec)

    def test_the_grain_of_a_reeded_door_runs_up_it(self):
        """V goes with the grain: along the length of a board, and up a front whose outline is its plan."""
        plan = planned(5, kind="sideboard", front="reeded")
        front = next(p for f in plan.made.fronts if f.look == "reeded" for p in f.parts)
        mesh = plan.solids[front.name][0]
        for face, uvs in zip(mesh.faces, mesh.uvs):
            zs, vs = [mesh.verts[i][2] for i in face], [v for _, v in uvs]
            if max(zs) - min(zs) > 0.2:
                self.assertAlmostEqual(max(zs) - min(zs), max(vs) - min(vs), places=3)


if __name__ == "__main__":
    unittest.main()
