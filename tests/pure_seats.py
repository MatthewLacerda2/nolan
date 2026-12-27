"""Tests for the seats family, without Blender: its plans, rules, meshes, sidecar and seed sweep. Run with
plain Python:

    make test-pure T=tests/pure_seats.py

What needs Blender is in tests/test_seats.py.
"""
import functools
import json
import math
import unittest
from collections import Counter
from dataclasses import replace
from unittest import mock

from core.mesh import Detail, bounds, dot, face_area, signed_volume, triangles
from core.streams import Stream
from families.seats import styles
from families.seats.kinds import BACKS, KINDS, LEGS, OUTLINES, SEATS, STRETCHERS
from families.seats.measured import ratios, spans
from families.seats.back import SPLATS, WEAVES
from families.seats.parts import FIRST, LAST, Bar, Joint, Rush, Slab, Weave, rests, surface_problem
from families.seats.plan import Plan, plan_seat, plan_to_dict
from families.seats.rules import seat_problem, size_ranges
from families.seats.spec import SeatSpec
from families.seats.stacking import FIT, shifted, stack_step, way_off
from families.seats.structure import pick_variants
from tests.measured import span_problem
from tests.sweep import sweep_problems

SEEDS = range(24)
SWEPT, FORCED, EDGES = 1500, 25, 200    # seeds as they come, of each option forced, and with every size at an end
SHAPED = 200                            # seeds of each back, and of each shape of a splat: a fault there takes one in ten
ONCE_REFUSED = (*({"seed": s} for s in (4805, 5703, 9546, 9574, 19701)), *({"seed": s, "back": "splat"} for s in (65, 349, 444)))
STRETCHER_PARTS = {"none": "", "ring": "lower ring", "box": "stretcher front, stretcher left, stretcher rear, stretcher right",
                   "h": "stretcher left, stretcher middle, stretcher right", "rear": "stretcher rear",
                   "pair": "stretcher front, stretcher rear", "front": "stretcher front", "beam": "stretcher beam"}
HUGE = (10 ** 6, 10 ** 9 + 7, 2 ** 31, 2 ** 63)
ENDS = {"low": lambda stream, span: span[0], "high": lambda stream, span: span[1],
        "either": lambda stream, span: span[int(stream.share() * 2)]}      # every size at an end of its range


@functools.lru_cache(maxsize=None)
def planned(seed: int, **options) -> Plan:
    return plan_seat(SeatSpec(seed=seed, **options))


def _variant_problem(plan: Plan) -> str | None:
    """A variant that names what the chair does not have, or not what it has."""
    v, names, of = plan.variants, [p.name for p in plan.parts], plan.finishes
    weaves = [{k: getattr(p, k) for k in WEAVES[v.weave]} if v.weave in WEAVES else None for p in plan.parts if type(p) is Weave]
    boards = [of[p.role].surface for p in plan.parts if p.role == "seat" and type(p) not in (Weave, Rush)]
    if v.frame in ("metal", "steel", "concrete") and v.back in ("panel", "ladder", "slats", "open"):
        boards += [of[p.role].surface for p in plan.parts if p.role == "back" and type(p) is not Weave]
    has = {"weave": all(w == WEAVES[v.weave] for w in weaves) if v.weave in WEAVES else not weaves,
           "a weave": bool(weaves) == (v.weave != "none"),
           "stretchers": STRETCHER_PARTS[v.stretchers] == ", ".join(sorted(n for n in names if "stretcher" in n or n == "lower ring")),
           "arms": v.arms == ("arm left" in names) == ("arm right" in names),
           "pad": v.pad == (of["pad"].surface if "pad" in of else "none"),
           "top": {v.top} == (set(boards) or {"none"}),
           "frame": v.frame == of["frame"].surface}
    wrong = [name for name, right in has.items() if not right]
    return f"its variants say otherwise of its {wrong}: {v}" if wrong else None


def _crowded(plan: Plan) -> str | None:
    """People who sit in an arm or against one, or more of them on one side of a middle arm: by the meshes of the arms."""
    if plan.variants.persons == 1:
        return None if math.hypot(*plan.sitting[0][:2]) < 1e-9 else f"one person sits at {plan.sitting[0]}"
    at = [x for x, _, _ in plan.sitting]
    if len(at) != plan.variants.persons or abs(sum(at)) > 1e-3:
        return f"{plan.variants.persons} sit at {at}"
    arms = [v for name in ("arm left", "arm middle", "arm right") for m in plan.solids.get(name, ()) for v in m.verts]
    near = min((abs(v[0] - x) for v in arms for x in at), default=9.0)
    return f"{near * 100:.1f} cm from someone's middle to an arm" if near < 0.23 else None


def _problem(run: tuple[dict, str | None, tuple[str, ...]]) -> str | None:
    """What is wrong with one plan of the sweep: its options, the end its sizes are at, the splats it may have."""
    options, end, splats = run
    with mock.patch.object(Stream, "draw", ENDS[end] if end else Stream.draw), mock.patch("families.seats.back.SPLATS", splats):
        plan = plan_seat(SeatSpec(**options))
    problem = seat_problem(plan)
    if problem or _variant_problem(plan) or _crowded(plan):
        return str(problem or _variant_problem(plan) or _crowded(plan))
    for name, value in options.items():
        if name not in ("seed", "kind") and getattr(plan.variants, name) != value:
            return f"{name} is {getattr(plan.variants, name)}, not the {value} asked for"
    for axis, value, (lo, hi) in zip("XYZ", (plan.dims.width, plan.dims.depth, plan.dims.height), size_ranges(plan)):
        if not lo <= value <= hi:
            return f"{value:.3f} m along {axis}, outside {lo} to {hi}"
    kind = KINDS[plan.spec.kind]
    count = sum(triangles(m) for some in plan.solids.values() for m in some)
    if count > kind.triangle_ceiling:
        return f"{count} triangles, over the ceiling"
    if plan.variants.place == "outdoor":
        soft = [r for r, f in plan.finishes.items() if f.surface not in styles.WEATHERPROOF]
        if soft:
            return f"its {soft} do not stand rain"
    absent = {name for name, there in (("arm height", plan.variants.arms), ("back angle", plan.variants.back != "none")) if not there}
    return span_problem({k: v for k, v in spans(plan).items() if k not in absent},
                        ratios(plan))


def offered(kind: str, field: str) -> set:
    """What the designs of a kind pick from: `legs`, `backs`, `seats`, `stretchers`."""
    return {value for d in KINDS[kind].designs for value in getattr(d, field)}


class SweepTests(unittest.TestCase):
    """Every chair keeps the rules and the measured sizes. In several tests, which CI shares out."""

    def _sweep(self, runs: list) -> None:
        found = sweep_problems(_problem, runs)
        self.assertFalse(found, f"{len(found)} of {len(runs)}: {found[:5]}")

    def _forced(self, name: str, values, count: int = FORCED) -> list:
        return [({"seed": s, name: value}, "either" if s % 2 else None, SPLATS)
                for value in values for s in range(5000, 5000 + count)]

    def test_every_seed_as_it_comes(self):
        self._sweep([({"seed": s}, None, SPLATS) for s in (*range(SWEPT), *HUGE)] + [(o, None, SPLATS) for o in ONCE_REFUSED])

    def test_every_seed_with_its_sizes_at_an_end(self):
        self._sweep([({"seed": s}, end, SPLATS) for end in ENDS for s in range(EDGES)])

    def test_every_seed_of_each_back(self):
        self._sweep(self._forced("back", sorted(offered("chair", "backs")), SHAPED))

    def test_every_seed_of_each_splat(self):
        self._sweep([({"seed": s, "back": "splat", "style": "traditional"}, "either" if s % 2 else None, (shape,))
                     for shape in SPLATS for s in range(SHAPED)])

    def test_every_seed_of_each_other_option(self):
        rattan = {"style": "bistro", "place": "outdoor", "legs": "bentwood"}
        runs = [({"seed": s, "arms": arms, **rattan}, end, SPLATS)
                for arms in (True, False) for end in (None, *ENDS) for s in range(FORCED)]
        for name, values in (("legs", sorted(offered("chair", "legs"))), ("seat", SEATS), ("arms", (True, False)),
                             ("style", styles.STYLES), ("place", styles.PLACES)):
            runs += self._forced(name, values)
        self._sweep(runs)


class PlanTests(unittest.TestCase):
    def test_same_spec_same_plan(self):
        self.assertEqual(planned(3), plan_seat(SeatSpec(seed=3)))

    def test_a_colour_seed_changes_colours_only(self):
        differ = padded = 0
        for seed in SEEDS:
            plan, other = planned(seed), planned(seed, color_seed=seed + 100)
            self.assertEqual((other.variants, other.sizes, other.parts), (plan.variants, plan.sizes, plan.parts))
            self.assertEqual({r: f.surface for r, f in other.finishes.items()}, {r: f.surface for r, f in plan.finishes.items()})
            self.assertEqual(other.weight, plan.weight)
            padded += "pad" in plan.finishes
            differ += other.finishes != plan.finishes
        self.assertGreater(differ, len(SEEDS) / 2)
        self.assertGreater(padded, 1)

    def test_pieces_of_one_style_place_and_colour_seed_match(self):
        """In every surface they share, whatever their seeds: another kind draws from the same streams."""
        shared = 0
        for style in styles.STYLES:
            for place in styles.PLACES:
                found = {}
                for seed in range(6):
                    for f in planned(seed, style=style, place=place, color_seed=7).finishes.values():
                        self.assertEqual(found.setdefault(f.surface, f.colours), f.colours, (style, place, seed))
                        self.assertEqual(f.colours, styles.finish_colours(style, place, f.surface, 7))
                        shared += 1
        self.assertGreater(shared, 100)

    def test_a_checked_weave_shows(self):
        """One of its two colours is the palest the style has, and the other is not."""
        for style, row in styles.STYLES.items():
            shades = styles.colours(style, "outdoor", "wicker")
            light = [sum(int(c[i:i + 2], 16) for i in (1, 3, 5)) for c in shades]
            self.assertEqual(light[0], max(light), style)
            if len(shades) > 1:
                for seed in range(20):
                    one, two = styles.finish_colours(style, "outdoor", "wicker", seed)
                    self.assertTrue(one != two and shades[0] in (one, two), (style, seed))

    def test_a_metal_chair_is_hollow(self):
        """A café chair of sheet metal weighs 4 to 7 kg; the largest, with arms, a little more."""
        found = sorted(planned(s, style="industrial", legs="tapered", seat="solid", arms=False).weight[0] for s in range(24))
        self.assertGreater(found[0], 4.0)
        self.assertLess(found[-1], 7.5)
        self.assertTrue(4.5 < found[12] < 7.0, found[12])

    def test_no_build_crowds_the_sidewalk(self):
        picked = [pick_variants(SeatSpec(seed=s, place="outdoor"))[0] for s in range(2000)]
        builds = Counter(v.build for v in picked)
        builds["sheet metal"] = sum(v.build == "joined" and v.frame in ("metal", "steel") for v in picked)
        builds["wooden"] = builds["joined"] - builds["sheet metal"]
        self.assertLess(max(builds.values()), len(picked) / 3 * 1.02, builds)
        for name in ("folding", "tube", "bentwood", "sheet metal", "wooden"):
            self.assertGreater(builds[name], len(picked) / 9, builds)

    def test_seeds_differ_in_structure(self):
        picked = [pick_variants(SeatSpec(seed=s))[0] for s in range(1500)]
        for name, every in (("build", KINDS["chair"].builds), ("legs", offered("chair", "legs")), ("back", offered("chair", "backs")),
                            ("seat", SEATS), ("arms", (True, False)), ("stretchers", offered("chair", "stretchers")),
                            ("style", styles.STYLES), ("place", styles.PLACES)):
            seen = Counter(getattr(v, name) for v in picked)
            self.assertEqual(set(seen), set(every), name)
            self.assertLess(max(seen.values()), 0.9 * len(picked), name)
        shapes = Counter((v.build, v.legs, v.back, v.seat, v.arms, v.stretchers) for v in picked[:48])
        self.assertGreater(len(shapes), 32)         # of a sheet of 48

    def test_every_design_can_be_made(self):
        """What a design names exists: its build, a thickness for each frame, and a colour for each surface."""
        for kind in KINDS.values():
            for d in kind.designs:
                build = kind.builds[d.build]
                for frame in d.frames:
                    self.assertIn(frame, build.leg, d)
                for place in d.places:
                    self.assertGreater(styles.STYLES[d.style].places[place], 0, d)
                    for surface in {*d.frames, *d.tops} - {"frame"}:
                        self.assertTrue(styles.colours(d.style, place, surface), d)
                        self.assertIn(surface, styles.SURFACES)
                if "outdoor" in d.places:
                    self.assertFalse({"pad", "rush"} & set(d.seats), d)

    def test_every_option_is_of_some_design(self):
        for field, every in (("legs", LEGS), ("backs", BACKS), ("seats", SEATS), ("stretchers", STRETCHERS), ("outlines", OUTLINES)):
            self.assertEqual(set().union(*(offered(kind, field) for kind in KINDS)), set(every), field)

    def test_a_bad_spec_raises(self):
        for bad in ({"kind": "throne"}, {"seed": -1}, {"color_seed": -1}, {"style": "baroque"}, {"place": "moon"},
                    {"legs": "none"}, {"back": "none"}, {"seat": "none"}, {"place": "outdoor", "seat": "pad"},
                    {"style": "bistro", "legs": "turned"}, {"legs": "folding", "arms": True}, {"height": "bar"}):
            with self.assertRaises(ValueError, msg=bad):
                SeatSpec(**bad)

    def test_sidecar(self):
        for seed in SEEDS:
            plan = planned(seed)
            doc = json.loads(json.dumps(plan_to_dict(plan)))
            self.assertEqual((doc["family"], doc["kind"]), ("seats", "chair"))
            self.assertEqual(doc["variants"]["back"], plan.variants.back)
            size = doc["dimensions"]
            self.assertEqual(size["arm_height"] is None, not plan.variants.arms)
            seat = [p for p in plan.parts if p.name in ("pad", "seat", "ring") or p.name.startswith("seat slat")]
            top = max(v[2] for p in seat for m in plan.solids[p.name] for v in m.verts)
            self.assertAlmostEqual(size["seat_height"], top, delta=0.011)      # a ring stands out by its rounding
            self.assertEqual(doc["folds"], plan.variants.legs == "folding")
            self.assertEqual(doc["stacks"], doc["stack_step"] is not None)
            self.assertEqual({r.capitalize() for r in doc["materials"]}, {r.capitalize() for r in plan.finishes})


class StackTests(unittest.TestCase):
    def test_a_chair_said_to_stack_clears_its_own_seat(self):
        """Lifted off the one below, none of the second's parts meets the first's; lower than that, one does."""
        found = 0
        for seed in range(10):
            plan = planned(seed, legs="four_tube", place="outdoor")
            if not plan.stack:
                continue
            found += 1
            up, back = plan.stack
            slope = way_off(plan.parts, plan.stack)

            def deepest(z: float) -> float:
                moved = [shifted(p, (0.0, back - slope * max(0.0, z - up), z)) for p in plan.parts]
                return max(max(surface_problem(a, b)[0], surface_problem(b, a)[0]) for a in moved for b in plan.parts)
            for lift in (0.0, 0.05, 0.2, 0.4):
                self.assertLess(deepest(up + lift), FIT + 1e-6, (seed, lift))
            self.assertGreater(deepest(up - 0.001), FIT, seed)        # it stands on it: no gap shows
        self.assertGreater(found, 2)

    def test_legs_under_the_seat_do_not_stack(self):
        plan = planned(5, legs="sled")
        self.assertIsNone(stack_step(plan.parts))


class RuleTests(unittest.TestCase):
    """Each rule flags the fault it is for, made by hand in a good chair."""

    def setUp(self):
        self.plan = planned(1, legs="square", back="ladder", place="indoor", style="farmhouse", seat="solid", arms=False)

    def _rule(self, name: str, **changes) -> str | None:
        parts = tuple(replace(p, **changes) if p.name == name else p for p in self.plan.parts)
        self.assertNotEqual(parts, self.plan.parts)
        problem = seat_problem(replace(self.plan, parts=parts))
        return problem and problem.rule

    def _path(self, name: str, by) -> tuple:
        return tuple(tuple(a + b for a, b in zip(p, by)) for p in next(p for p in self.plan.parts if p.name == name).path)

    def test_a_good_plan_passes(self):
        self.assertIsNone(seat_problem(self.plan))

    def test_a_part_off_what_holds_it(self):
        seat = next(p for p in self.plan.parts if p.name == "seat")
        x, y, z = seat.origin
        self.assertEqual(self._rule("seat", origin=(x, y, z + 0.002)), "floats")
        self.assertEqual(self._rule("slat 0", path=self._path("slat 0", (0.05, 0.0, 0.0))), "its end is not in what holds it")
        self.assertEqual(self._rule("seat", joins=(rests("nothing"),)), "floats")

    def test_a_part_too_deep_in_what_holds_it(self):
        x, y, z = next(p for p in self.plan.parts if p.name == "seat").origin
        self.assertEqual(self._rule("seat", origin=(x, y, z - 0.006)), "goes too far into what holds it")

    def test_a_part_that_nothing_holds(self):
        self.assertEqual(self._rule("seat", joins=()), "floats")

    def test_a_part_through_another(self):
        rod = Bar("rod", "frame", ((0.0, 0.0, 0.0), (0.0, 0.0, 0.7)), 0.01, 0.01, (0.0, 1.0, 0.0))
        problem = seat_problem(replace(self.plan, parts=(*self.plan.parts, rod)))
        self.assertEqual((problem.rule, {"rod", "seat"} >= {problem.part}), ("crosses another part", True))

    def test_a_twisted_section(self):
        slat = next(p for p in self.plan.parts if p.name == "slat 0")
        ups = tuple(slat.up if k % 2 else (0.0, 1.0, 0.0) for k in range(len(slat.path)))
        self.assertEqual(self._rule("slat 0", ups=ups), "twists")

    def test_a_leg_off_or_below_the_ground(self):
        x, y, _ = next(p for p in self.plan.parts if p.name == "leg front left").path[0]
        path = next(p for p in self.plan.parts if p.name == "leg front left").path
        for z, rule in ((0.0005, "off the ground"), (0.01, "off the ground"), (-0.01, "below the ground")):
            self.assertEqual(self._rule("leg front left", path=((x, y, z), *path[1:])), rule, z)

    def test_a_sled_with_one_runner_off_the_ground(self):
        plan = planned(5, legs="sled", place="indoor")
        parts = tuple(replace(p, path=tuple((x, y, z + 0.004 * (z < 0.2)) for x, y, z in p.path)) if p.name == "side left" else p
                      for p in plan.parts)
        self.assertEqual(seat_problem(replace(plan, parts=parts))[:2], ("side left", "off the ground"))

    def test_a_board_that_folds_over_itself(self):
        """Its edge drawn in by more than a corner is round, and faces laid toward a middle that its waist hides."""
        seat = next(p for p in self.plan.parts if p.name == "seat")
        self.assertEqual(self._rule("seat", edge=0.0095, thick=seat.thick), "folds over itself")
        plan = next(p for p in (planned(s, back="splat", place="indoor", style="traditional") for s in range(40))
                    if min(u for u, _ in next(q for q in p.parts if q.name == "splat").outline[5:9]) < 0.03)
        self.assertIsNone(seat_problem(plan))
        parts = tuple(replace(p, strips=0) if p.name == "splat" else p for p in plan.parts)
        self.assertEqual(seat_problem(replace(plan, parts=parts))[:2], ("splat", "folds over itself"))

    def test_a_chair_that_tips_over(self):
        """Its rear legs moved in under the seat's middle: a person leaning back goes over."""
        parts = []
        for p in self.plan.parts:
            if p.name.startswith("leg rear"):
                x, y, z = p.path[0]
                p = replace(p, path=((x, y - 0.33, z), *p.path[1:]))
            parts.append(p)
        with mock.patch("families.seats.rules._joint_problem", lambda plan: None), \
                mock.patch("families.seats.rules._crossing_problem", lambda plan: None):
            self.assertEqual(seat_problem(replace(self.plan, parts=tuple(parts))).rule, "tips over")

    def test_a_chair_unlike_a_measured_one(self):
        self.assertEqual(seat_problem(replace(self.plan, sizes=replace(self.plan.sizes, lean=0.6))).rule, "unlike a measured one")

    def test_a_rattan_chair_smaller_than_the_measured_ones(self):
        """It is held to sizes of its own, which the kind's spans are too wide to see."""
        sizes = next(d for d in KINDS["chair"].designs if "rattan" in d.frames).sizes
        for name, small in (("rake", (0.0, 0.0)), ("arms_wide", (0.46, 0.5)), ("arm_height", (0.17, 0.18))):
            with mock.patch.dict(sizes, {name: small}):
                plan = plan_seat(SeatSpec(seed=0, style="bistro", place="outdoor", legs="bentwood", arms=True))
            self.assertEqual(seat_problem(plan).rule, "unlike a measured one", name)


class PartTests(unittest.TestCase):
    def test_depth_of_a_bar(self):
        bar = Bar("a", "frame", ((0.0, 0.0, 0.0), (0.0, 0.0, 1.0)), 0.04, 0.04, (0.0, 1.0, 0.0))
        self.assertAlmostEqual(bar.depth((0.0, 0.0, 0.5)), 0.02)
        self.assertAlmostEqual(bar.depth((0.03, 0.0, 0.5)), -0.01)
        self.assertAlmostEqual(bar.depth((0.0, 0.0, 1.1)), -0.1)
        self.assertAlmostEqual(bar.depth((0.0, 0.0, 0.005)), 0.005)
        square = replace(bar, round=False)
        self.assertAlmostEqual(square.depth((0.019, 0.019, 0.5)), 0.001)

    def test_the_quick_look_agrees_where_it_matters(self):
        """`close` gives the depth of every point that is in a bar, and never one to a point that is not."""
        for seed in SEEDS:
            bars = [p for p in planned(seed).parts if isinstance(p, Bar)]
            for bar in bars[:12]:
                for other in bars[:12]:
                    for p in other.samples[::9]:
                        true, quick = bar.depth(p), bar.depth(p, close=True)
                        self.assertTrue(abs(true - quick) < 1e-9 if true > 0 else quick <= 1e-9, (seed, bar.name, other.name, p))

    def test_depth_of_a_curved_slab(self):
        outline = ((-0.2, -0.1), (0.2, -0.1), (0.2, 0.1), (-0.2, 0.1))
        slab = Slab("a", "seat", (0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), outline, 0.02, curve=(-0.03, 0.0))
        self.assertAlmostEqual(slab.depth((0.0, 0.0, -0.02)), 0.01)
        self.assertLess(slab.depth((0.0, 0.0, 0.01)), 0.0)
        self.assertAlmostEqual(slab.depth((0.15, 0.0, 0.0 - 0.03 * (1 - 0.75 ** 2) + 0.005)), 0.005)

    def test_joints_name_an_end(self):
        self.assertEqual({j.how for p in planned(1).parts for j in p.joins} - {FIRST, LAST, "rest"}, set())
        self.assertIsInstance(rests("seat"), Joint)


class MeshTests(unittest.TestCase):
    def test_every_part_is_a_closed_mesh_with_uvs(self):
        for seed in SEEDS:
            for name, meshes in planned(seed).solids.items():
                for mesh in meshes:
                    self.assertGreater(signed_volume(mesh), 0.0, (seed, name))
                    self.assertGreater(min(face_area(mesh, f) for f in mesh.faces), 1e-10, (seed, name))
                    self.assertEqual([len(f) for f in mesh.faces], [len(c) for c in mesh.uvs], (seed, name))
                    edges = Counter(e for f in mesh.faces for e in zip(f, (*f[1:], f[0])))
                    self.assertEqual(set(edges.values()), {1}, (seed, name))
                    self.assertTrue(all((b, a) in edges for a, b in edges), (seed, name))

    def test_the_mesh_is_where_the_part_is(self):
        """The rules read the parts, the game the meshes: no point of a mesh lies outside its part."""
        for seed in SEEDS:
            plan = planned(seed)
            for part in plan.parts:
                if type(part) in (Bar, Slab):
                    out = min(part.depth(v) for m in plan.solids[part.name] for v in m.verts)
                    self.assertGreater(out, -1.5e-3, (seed, part.name))

    def test_a_strand_ends_in_what_holds_it(self):
        """Each corner of its ends lies in the tube, the hoop or the rail round the weave, round corners too."""
        found = 0
        for options in ({"back": "woven", "place": "indoor"}, {"back": "woven", "place": "outdoor"}, {"seat": "woven"}):
            for seed in (*range(6), 28):
                plan = planned(seed, **options)
                for sheet in (p for p in plan.parts if type(p) is Weave):
                    holders = [p for p in plan.parts if any(j.to == p.name for j in sheet.joins)]
                    for strand in plan.solids[sheet.name]:
                        for corner in (*strand.verts[:6], *strand.verts[-6:]):
                            self.assertGreater(max(h.depth(corner) for h in holders), -5e-4, (seed, options, corner))
                            found += 1
        self.assertGreater(found, 5000)

    def test_a_coarser_mesh_is_the_same_chair(self):
        for seed in SEEDS:
            plan = planned(seed)
            fine, coarse = plan.meshes(), plan.meshes(Detail(0.5))
            self.assertLess(sum(map(triangles, coarse.values())), sum(map(triangles, fine.values())))
            for a, b in zip(bounds(list(fine.values())), bounds(list(coarse.values()))):
                self.assertLess(math.dist(a, b), 0.012, seed)

    def test_the_grain_runs_along_a_bar(self):
        """V grows with the length of a leg."""
        plan = planned(1, legs="square", style="farmhouse", place="indoor")
        leg = next(p for p in plan.parts if p.name == "leg rear left")
        mesh, = plan.solids["leg rear left"]
        for face, corners in zip(mesh.faces[:20], mesh.uvs):
            rise = [mesh.verts[i][2] for i in face]
            low, high = rise.index(min(rise)), rise.index(max(rise))
            self.assertGreater(corners[high][1], corners[low][1])
        self.assertAlmostEqual(dot(leg.frames[0][0], leg.frames[0][1]), 0.0)


if __name__ == "__main__":
    unittest.main()
