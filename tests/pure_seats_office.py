"""Tests for the office chairs of the seats family, without Blender. Run with plain Python:

    make test-pure T=tests/pure_seats_office.py
"""
import json
import math
import unittest
from collections import Counter
from dataclasses import replace
from unittest import mock

from core.furniture import styles
from core.furniture.soft import Soft
from core.mesh import bounds, face_area, signed_volume, triangles
from core.streams import Stream
from families.seats.makers import MAKERS, plan_of, spec_of
from families.seats.office.bent import read, width_at
from families.seats.office.kinds import ARMS, BACKS, BASES, FEET, LOOKS, SHAPES, SUPPORTS, TURNED, TYPES
from families.seats.office.plan import STANDS
from families.seats.office.rules import found, office_problem, spans, standing_on
from families.seats.office.spec import OfficeSpec
from families.seats.office.structure import pick
from tests.measured import span_problem
from tests.pure_seats import ENDS, HUGE
from tests.pure_seats_sofas import within
from tests.sweep import sweep_problems

SEEDS = range(12)
SWEPT, EDGED, FORCED = 400, 90, 8           # seeds as they come, with every size at an end, and of each option forced
OPTIONS = {"type": TYPES, "back": BACKS, "arms": ARMS, "base": BASES, "headrest": (True, False), "style": styles.STYLES}
OFFICE = MAKERS["office"]


def over(mesh, x: float, y: float) -> float:
    """How high a mesh reaches over a place."""
    best = -1.0
    for f in mesh.faces:
        a = mesh.verts[f[0]]
        for b, c in ((mesh.verts[i], mesh.verts[j]) for i, j in zip(f[1:-1], f[2:])):
            d = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
            if abs(d) > 1e-15:
                u = ((x - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (y - a[1])) / d
                v = ((b[0] - a[0]) * (y - a[1]) - (x - a[0]) * (b[1] - a[1])) / d
                if u >= 0 and v >= 0 and u + v <= 1:
                    best = max(best, a[2] + u * (b[2] - a[2]) + v * (c[2] - a[2]))
    return best


def _problem(run: tuple[dict, str | None]) -> str | None:
    """What is wrong with one plan of a sweep: its options, and the end its sizes are at."""
    options, end = run
    with mock.patch.object(Stream, "draw", ENDS[end] if end else Stream.draw):
        plan = plan_of(OfficeSpec(**options))
    problem = office_problem(plan)
    if problem:
        return str(problem)
    for name, value in options.items():
        if name != "seed" and getattr(plan.variants, name) != value:
            return f"{name} is {getattr(plan.variants, name)}, not the {value} asked for"
    lo, hi = bounds([m for some in plan.solids.values() for m in some])
    if abs(lo[2]) > 1e-5:
        return f"its lowest point is at {lo[2]}"
    for axis, value, (least, most) in zip("XYZ", (b - a for a, b in zip(lo, hi)), OFFICE.size_ranges(plan)):
        if not least <= value <= most:
            return f"{value:.3f} m along {axis}, outside {least} to {most}"
    count = sum(triangles(m) for some in plan.solids.values() for m in some)
    if count > OFFICE.triangles[1]:
        return f"{count} triangles, over the ceiling"
    # the shins of who sits on it hang free, measured on the meshes
    for p in ((x, -plan.sizes.depth / 2 - 0.10, z) for x in (-0.1, 0.1) for z in (0.25, 0.35)):
        if any(within(m, p) for some in plan.solids.values() for m in some):
            return f"the legs of who sits on it are in it, at {p}"
    return span_problem(spans(plan), found(plan))


class SweepTests(unittest.TestCase):
    """Every one keeps the rules and the measured sizes. In several tests, which CI shares out."""

    def _sweep(self, runs: list) -> None:
        wrong = sweep_problems(_problem, runs)
        self.assertFalse(wrong, f"{len(wrong)} of {len(runs)}: {wrong[:5]}")

    def test_every_seed_as_it_comes(self):
        self._sweep([({"seed": s}, None) for s in (*range(SWEPT), *HUGE)])

    def test_every_seed_with_its_sizes_at_an_end(self):
        self._sweep([({"seed": s}, end) for end in ENDS for s in range(EDGED)])

    def test_every_seed_of_each_option(self):
        self._sweep([({"seed": s, name: value}, (None, *ENDS)[s % 4]) for name, values in OPTIONS.items() for value in values
                     for s in range(5000, 5000 + FORCED)])

    def test_every_seed_of_each_type_and_back(self):
        pairs = {(k.type, back) for k in LOOKS for back in k.backs}
        self._sweep([({"seed": s, "type": of, "back": back}, (None, *ENDS)[s % 4]) for of, back in sorted(pairs) for s in range(6000, 6000 + FORCED)])


class OfficeTests(unittest.TestCase):
    def test_seeds_differ_in_structure(self):
        picked = [pick(OfficeSpec(seed=s)) for s in range(1500)]
        for name, every in (("type", TYPES), ("back", BACKS), ("arms", ARMS), ("base", BASES), ("support", SUPPORTS), ("shape", SHAPES), ("feet", FEET),
                            ("headrest", (True, False)), ("shroud", (0, 2, 3)), ("levers", (1, 2))):
            self.assertEqual({getattr(v, name) for v in picked}, set(every), name)
        for start in range(0, 1440, 48):
            shapes = {(v.type, v.back, v.shape, v.arms, v.base, v.headrest) for v in picked[start:start + 48]}
            self.assertGreater(len(shapes), 32, start)

    def test_variants_name_only_what_the_chair_has(self):
        for seed in range(150):
            plan = plan_of(OfficeSpec(seed=seed))
            v, names = plan.variants, set(plan.solids)
            self.assertEqual(v.type == "wooden", v.back in TURNED)
            self.assertEqual(v.shape == "none", v.back in TURNED)
            self.assertEqual(v.headrest, "headrest" in names)
            self.assertEqual(v.footring, "foot ring" in names)
            self.assertEqual(v.arms != "none", "arm left" in names)
            self.assertEqual(v.feet == "castors", "castor 4 hood" in names)
            self.assertEqual(v.levers, sum(n.startswith("lever") for n in names))
            self.assertEqual(v.cover == "none", "cushion" not in plan.finishes)
            self.assertEqual(v.board == "none", "shell" not in plan.finishes)
            self.assertEqual({"bar": "back bar", "yoke": "back yoke", "struts": "back strut left", "posts": "seat"}[v.support] in names, True)

    def test_the_sidecar_tells_what_stands_there(self):
        """Its measures, taken again from the meshes."""
        for seed in range(40):
            plan = plan_of(OfficeSpec(seed=seed))
            doc = json.loads(json.dumps(OFFICE.sidecar(plan)))
            size, (x, y, z) = doc["dimensions"], doc["sit_at"][0]
            tops = [m for p in plan.parts if p.role in ("cushion", "seat") and not p.name.startswith(("back", "headrest")) for m in plan.solids[p.name]]
            self.assertAlmostEqual(z, max(over(m, x, y) for m in tops), delta=0.001, msg=seed)
            self.assertEqual(size["seat_height"], z)
            low, high = doc["seat_height_range"]
            self.assertAlmostEqual((low + high) / 2, z, delta=0.0011)
            self.assertTrue(0.05 < high - low < 0.26)
            lo, hi = bounds([m for some in plan.solids.values() for m in some])
            for name, a, b in zip(("width", "depth", "height"), lo, hi):
                self.assertAlmostEqual(size[name], b - a, delta=0.0011)
            # what one leans on stands as far behind the seat's front as it says, at the small of the back
            back = [v for p in plan.parts if p.name.startswith(("back", "slat", "spindle", "panel", "post", "bow")) and "bar" not in p.name for m in plan.solids[p.name]
                    for v in m.verts if abs(v[0]) < 0.12 and 0.13 < v[2] - z < 0.24]
            if back:
                front = bounds(tops)[0][1]
                self.assertAlmostEqual(min(v[1] for v in back) - front, size["seat_depth"], delta=0.05, msg=seed)
            self.assertEqual(size["footrest_height"] is None, doc["variants"]["type"] != "drafting")
            self.assertEqual(doc["rolls"], doc["variants"]["feet"] == "castors")
            self.assertEqual({r.capitalize() for r in doc["materials"]}, set(doc["turns"]) | {r.capitalize() for r in STANDS})
            # its feet touch the floor on a circle as wide as it says, but for how far the castors trail
            touch = [math.hypot(*v[:2]) for some in plan.solids.values() for m in some for v in m.verts if v[2] < 1e-5]
            self.assertAlmostEqual(max(touch), size["base_width"] / 2, delta=0.05)

    def test_what_turns_is_clear_of_what_stands_all_the_way_round(self):
        """What reaches lower than the mechanism, but for the rod in it, is near the axis."""
        for seed in range(30):
            plan = plan_of(OfficeSpec(seed=seed))
            turns = [bounds(plan.solids[p.name])[0][2] for p in plan.parts if p.role not in STANDS]
            stands = [bounds(plan.solids[p.name])[1][2] for p in plan.parts if p.role in STANDS and p.name not in ("column", "rod")]
            self.assertGreater(min(turns) - plan.sizes.travel / 2, max(stands) - 0.045, seed)

    def test_the_castors_can_point_any_way(self):
        """Its feet at the worst are inside where the meshes stand, whatever way the wheels run."""
        for seed in SEEDS:
            plan = plan_of(OfficeSpec(seed=seed))
            worst = max(math.hypot(*p) for p in standing_on(plan))
            touch = [math.hypot(*v[:2]) for some in plan.solids.values() for m in some for v in m.verts if v[2] < 1e-5]
            self.assertLessEqual(worst, min(touch) + 0.03)

    def test_no_two_cushions_are_alike(self):
        for seed in SEEDS:
            plan = plan_of(OfficeSpec(seed=seed, back="rolls"))
            cloths = [p.folds for p in plan.parts if isinstance(p, Soft) and p.role == "cushion" and p.name != "back"]
            self.assertGreater(len(cloths), 2)
            self.assertEqual(len(set(cloths)), len(cloths))

    def test_a_seat_falls_away_in_front_and_a_back_stands_out_at_the_small(self):
        for seed in SEEDS:
            plan = plan_of(OfficeSpec(seed=seed, type="task"))
            seat = next(p for p in plan.parts if p.name == "cushion")
            self.assertLess(seat.carried(0.0, 0.04 - seat.half[1]), -0.012)
            self.assertAlmostEqual(seat.carried(0.0, 0.1), 0.0)
            back = next(p for p in plan.parts if p.name == "back")
            outs = [read(back.bend, v) for v, _ in back.bend]
            self.assertEqual(max(outs), outs[1])

    def test_a_line_and_a_width_have_no_jump(self):
        line = ((0.0, 0.0), (0.2, 0.03), (0.4, 0.0))
        self.assertEqual([read(line, t) for t in (-1.0, 0.2, 9.0)], [0.0, 0.03, 0.0])
        for shape in SHAPES[:-1]:
            wide = [width_at(shape, k / 200 - 0.5) for k in range(201)]
            self.assertLess(max(abs(a - b) for a, b in zip(wide, wide[1:])), 0.02, shape)
            self.assertTrue(0.6 < min(wide) and 0.97 < max(wide) <= 1.0 + 1e-9, shape)

    def test_a_colour_seed_changes_colours_only(self):
        for seed in SEEDS:
            one, two = (plan_of(OfficeSpec(seed=seed, color_seed=c)) for c in (None, seed + 50))
            self.assertEqual((one.variants, one.sizes, one.parts), (two.variants, two.sizes, two.parts))

    def test_it_belongs_with_the_chair(self):
        for style in {k.style for k in LOOKS}:
            seen = {}
            for kind in ("chair", "sofa", "office"):
                for seed in range(4):
                    for f in plan_of(spec_of(kind, seed=seed, style=style, place="indoor", color_seed=5)).finishes.values():
                        self.assertEqual(seen.setdefault(f.surface, f.colours[0]), f.colours[0], (style, kind))

    def test_every_part_is_a_closed_mesh(self):
        for options in [{"back": b} for b in BACKS] + [{"base": b} for b in BASES] + [{"arms": a} for a in ARMS] + [{"type": "drafting"}, {"headrest": True}]:
            plan = plan_of(OfficeSpec(seed=4, **options))
            for name, meshes in plan.solids.items():
                for mesh in meshes:
                    self.assertGreater(signed_volume(mesh), 0.0, (options, name))
                    self.assertGreater(min(face_area(mesh, f) for f in mesh.faces), 1e-10, (options, name))
                    edges = Counter(e for f in mesh.faces for e in zip(f, (*f[1:], f[0])))
                    self.assertEqual(set(edges.values()), {1}, (options, name))
                    self.assertTrue(all((b, a) in edges for a, b in edges), (options, name))

    def test_it_weighs_what_one_does(self):
        for of, (lo, hi) in {"task": (6.0, 14.0), "executive": (11.0, 21.0), "conference": (6.0, 18.0), "wooden": (7.0, 16.0)}.items():
            weights = sorted(plan_of(OfficeSpec(seed=s, type=of)).weight[0] for s in range(12))
            self.assertTrue(lo < weights[0] and weights[-1] < hi, (of, weights))

    def test_a_bad_spec_raises(self):
        for bad in ({"kind": "chair"}, {"seed": -1}, {"type": "throne"}, {"place": "outdoor"}, {"back": "woven"}, {"arms": "track"}, {"base": "skirt"}, {"headrest": "yes"},
                    {"type": "wooden", "back": "mesh"}, {"type": "executive", "headrest": True}, {"type": "conference", "arms": "post"}, {"type": "task", "base": "wood"}):
            with self.assertRaises(ValueError, msg=bad):
                OfficeSpec(**bad)
        for option in ({"legs": "square"}, {"persons": 2}, {"cover": "fabric"}):
            with self.assertRaises(ValueError):
                spec_of("office", **option)

    def test_every_look_can_be_made(self):
        for k in LOOKS:
            self.assertGreater(styles.STYLES[k.style].places["indoor"], 0, k)
            for surface in (*k.covers, *k.shells, *(s for _, s in k.bases)):
                self.assertTrue(styles.colours(k.style, "indoor", surface), k)


class RuleTests(unittest.TestCase):
    """Each rule flags the fault it is for, made by hand in a good chair."""

    def setUp(self):
        self.plan = plan_of(OfficeSpec(seed=8, type="task", back="padded", arms="post"))
        self.assertIsNone(office_problem(self.plan))

    def _moved(self, names: tuple[str, ...], by: tuple[float, float, float]) -> str:
        def shifted(p):
            if not p.name.startswith(names):
                return p
            if hasattr(p, "path"):
                return replace(p, path=tuple(tuple(a + b for a, b in zip(q, by)) for q in p.path))
            return replace(p, origin=tuple(a + b for a, b in zip(p.origin, by)))
        parts = tuple(shifted(p) for p in self.plan.parts)
        self.assertNotEqual(parts, self.plan.parts)
        return str(office_problem(replace(self.plan, parts=parts)))

    def test_what_floats_is_refused(self):
        self.assertIn("floats", self._moved(("cushion",), (0.0, 0.0, 0.04)))
        self.assertIn("floats", self._moved(("pan",), (0.0, 0.0, 0.01)))
        self.assertIn("castor 2 wheel 0: floats", self._moved(("castor 2 wheel 0",), (0.0, 0.0, 0.2)))

    def test_what_goes_through_another_part_is_refused(self):
        self.assertIn("arm sleeve left", self._moved(("arm sleeve left",), (0.06, 0.0, 0.0)))
        self.assertIn("lever 0", self._moved(("lever 0",), (0.0, 0.0, 0.06)))

    def test_a_foot_off_the_floor_is_refused(self):
        self.assertIn("off the ground", self._moved(("castor 1",), (0.0, 0.0, 0.004)))
        self.assertIn("below the ground", self._moved(("castor 1",), (0.0, 0.0, -0.004)))

    def test_too_small_a_base_is_refused(self):
        def tipped(reach: float) -> str:         # as the rule's own numbers allow no such chair, the first is switched off for the second
            return str(office_problem(replace(self.plan, sizes=replace(self.plan.sizes, reach=reach))))
        self.assertIn("from its axis", tipped(0.24))
        with mock.patch("families.seats.office.rules.STABLE", 0.0):
            self.assertIn("with a person", tipped(0.24))

    def test_a_seat_that_cannot_go_down_so_far_is_refused(self):
        self.assertIn("too short", str(office_problem(replace(self.plan, sizes=replace(self.plan.sizes, travel=0.6)))))

    def test_a_size_that_no_real_one_has_is_refused(self):
        with mock.patch.dict("families.seats.office.rules.SPANS", {"task": {"height": (1.5, 1.6)}}):
            self.assertIn("unlike a measured one", str(office_problem(self.plan)))


if __name__ == "__main__":
    unittest.main()
