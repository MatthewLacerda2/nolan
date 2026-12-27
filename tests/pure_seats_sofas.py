"""Tests for the sofas, armchairs and throw pillows of the seats family, without Blender. Run with plain Python:

    make test-pure T=tests/pure_seats_sofas.py

What the soft parts keep whatever they are for is in tests/pure_furniture.py.
"""
import json
import math
import unittest
from collections import Counter
from dataclasses import replace
from unittest import mock

from core.furniture import styles
from core.furniture.soft import Quilt, Soft
from core.mesh import bounds, face_area, signed_volume, triangles
from core.streams import Stream
from families.seats.kinds import KINDS
from families.seats.makers import MAKERS, plan_of, spec_of
from families.seats.upholstered.kinds import ARMS, BACKS, BASES, CORNERS, SEATS, SOFT_KINDS
from families.seats.upholstered.pillow import COVERS, EDGE_ODDS, EDGES, MATCHES, POSES, SHAPES, PillowSpec
from families.seats.upholstered.plan import SofaPlan
from families.seats.upholstered.rules import found, sofa_problem, spans
from families.seats.upholstered.spec import SofaSpec
from families.seats.upholstered.structure import pick
from tests.measured import span_problem
from tests.pure_seats import ENDS, HUGE
from tests.sweep import sweep_problems

SEEDS = range(12)
SWEPT, EDGED, FORCED, OUTDOORS = 130, 36, 3, 90       # seeds as they come, with every size at an end, of each option forced, and outdoors
OPTIONS = {"arms": ARMS, "back": BACKS, "seat": SEATS, "base": BASES, "style": styles.STYLES, "place": styles.PLACES, "corner": CORNERS,
           "persons": (2, 3, 4, 5)}


def legs_of(place) -> list[tuple[float, float, float]]:
    """Points of the shins of someone who sits there, measured here and not by the rule that they test."""
    a = math.radians(place.facing)
    ahead, aside = (math.sin(a), -math.cos(a)), (math.cos(a), math.sin(a))
    return [(place.at[0] + 0.55 * ahead[0] + k * aside[0], place.at[1] + 0.55 * ahead[1] + k * aside[1], z) for k in (-0.08, 0.08) for z in (0.08, 0.2, 0.3)]


def within(mesh, p: tuple[float, float, float]) -> bool:
    """Whether a point is inside a closed mesh: a ray up from it leaves it once more than it enters."""
    lo, hi = bounds([mesh])
    if not all(a < c < b for a, c, b in zip(lo, p, hi)):
        return False
    crossed = 0
    for f in mesh.faces:
        a = mesh.verts[f[0]]
        for b, c in ((mesh.verts[i], mesh.verts[j]) for i, j in zip(f[1:-1], f[2:])):
            d = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
            if abs(d) < 1e-15:
                continue
            u = ((p[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (p[1] - a[1])) / d
            v = ((b[0] - a[0]) * (p[1] - a[1]) - (p[0] - a[0]) * (b[1] - a[1])) / d
            if u >= 0 and v >= 0 and u + v <= 1 and a[2] + u * (b[2] - a[2]) + v * (c[2] - a[2]) > p[2]:
                crossed += 1
    return crossed % 2 == 1


def _problem(run: tuple[dict, str | None]) -> str | None:
    """What is wrong with one plan of a sweep: its options, and the end its sizes are at."""
    options, end = run
    kind = options["kind"]
    maker = MAKERS[kind]
    with mock.patch.object(Stream, "draw", ENDS[end] if end else Stream.draw):
        plan = maker.plan(spec_of(**options))
    problem = maker.problem(plan)
    if problem:
        return str(problem)
    for name, value in options.items():
        if name not in ("seed", "kind", "lean", "color_seed") and getattr(plan.variants, name) != value:
            return f"{name} is {getattr(plan.variants, name)}, not the {value} asked for"
    lo, hi = bounds([m for some in plan.solids.values() for m in some])
    for axis, value, (least, most) in zip("XYZ", (b - a for a, b in zip(lo, hi)), maker.size_ranges(plan)):
        if not least <= value <= most:
            return f"{value:.3f} m along {axis}, outside {least} to {most}"
    count = sum(triangles(m) for some in plan.solids.values() for m in some)
    if count > maker.triangles[1]:
        return f"{count} triangles, over the ceiling"
    soft = [r for r, f in plan.finishes.items() if f.surface not in styles.WEATHERPROOF]
    if plan.variants.place == "outdoor" and soft:
        return f"its {soft} do not stand rain"
    if isinstance(plan, SofaPlan):
        for place in plan.places:
            for p in legs_of(place):
                if any(within(m, p) for some in plan.solids.values() for m in some):
                    return f"the legs of who sits at {place} are in it, at {p}"
        absent = {"arm height"} if plan.variants.arms == "none" else set()
        return span_problem({k: v for k, v in spans(plan).items() if k not in absent}, found(plan))
    return None


def options_of(kind: str, names: tuple[str, ...] = tuple(OPTIONS)) -> list[dict]:
    """Each option of a kind by itself, where some look takes it."""
    out = []
    for name, values in ((n, OPTIONS[n]) for n in names):
        for value in values:
            try:
                SofaSpec(kind, **{name: value})
            except ValueError:
                continue
            out.append({name: value})
    return out


class SweepTests(unittest.TestCase):
    """Every one keeps the rules and the measured sizes. In several tests, which CI shares out."""

    def _sweep(self, runs: list) -> None:
        wrong = sweep_problems(_problem, runs)
        self.assertFalse(wrong, f"{len(wrong)} of {len(runs)}: {wrong[:5]}")

    def test_every_seed_that_was_once_refused(self):
        self._sweep([({"kind": "armchair", "seed": s}, None) for s in (1768, 2165, 3235, 4436)]
                    + [({"kind": kind, "seed": s, "arms": "open", "style": "mid_century"}, "either") for kind, s in (("sofa", 214), ("sofa", 216), ("armchair", 205))])

    def _plain(self, kind: str, count: int = SWEPT) -> None:
        self._sweep([({"kind": kind, "seed": s}, None) for s in (*range(count), *HUGE)])

    def _edges(self, kind: str) -> None:
        self._sweep([({"kind": kind, "seed": s}, end) for end in ENDS for s in range(EDGED)])

    def _options(self, kind: str, *names: str) -> None:
        self._sweep([({"kind": kind, "seed": s, **some}, (None, *ENDS)[s % 4]) for some in options_of(kind, names) for s in range(5000, 5000 + FORCED)])

    def _outdoors(self, kind: str) -> None:
        self._sweep([({"kind": kind, "seed": s, "place": "outdoor"}, None) for s in range(7000, 7000 + OUTDOORS)])

    def _outdoor_edges(self, kind: str) -> None:
        self._sweep([({"kind": kind, "seed": s, "place": "outdoor"}, end) for end in ENDS for s in range(OUTDOORS // 3)])

    def test_every_seed_of_a_sofa_as_it_comes(self):
        self._plain("sofa")

    def test_every_seed_of_a_sofa_with_its_sizes_at_an_end(self):
        self._edges("sofa")

    def test_every_seed_of_the_arms_and_backs_of_a_sofa(self):
        self._options("sofa", "arms", "back")

    def test_every_seed_of_each_other_option_of_a_sofa(self):
        self._options("sofa", *(n for n in OPTIONS if n not in ("arms", "back")))

    def test_every_seed_of_an_outdoor_sofa(self):
        self._outdoors("sofa")

    def test_every_seed_of_an_outdoor_sofa_with_its_sizes_at_an_end(self):
        self._outdoor_edges("sofa")

    def test_every_seed_of_an_outdoor_armchair_with_its_sizes_at_an_end(self):
        self._outdoor_edges("armchair")

    def test_every_seed_of_an_outdoor_armchair(self):
        self._outdoors("armchair")

    def test_every_seed_of_an_armchair_as_it_comes(self):
        self._plain("armchair", 2 * SWEPT)

    def test_every_seed_of_an_armchair_with_its_sizes_at_an_end(self):
        self._edges("armchair")

    def test_every_seed_of_each_option_of_an_armchair(self):
        self._options("armchair", *OPTIONS)

    def test_every_seed_of_a_pillow(self):
        self._sweep([({"kind": "pillow", "seed": s}, None) for s in (*range(160), *HUGE)] + [({"kind": "pillow", "seed": s}, end) for end in ENDS for s in range(40)])

    def test_every_seed_of_each_option_of_a_pillow(self):
        runs = [({"kind": "pillow", "seed": s, "shape": shape, "edge": edge, "pose": pose}, (None, *ENDS)[s % 4])
                 for shape, edges in EDGE_ODDS.items() for edge in edges for pose in POSES for s in range(4)]
        runs += [({"kind": "pillow", "seed": s, "pose": "leaning", "lean": lean}, None) for lean in (3.0, 9.0, 27.0, 35.0) for s in range(8)]
        runs += [({"kind": "pillow", "seed": s, "cover": cover}, None) for cover in COVERS for s in range(12)]
        self._sweep(runs)


class SofaTests(unittest.TestCase):
    def test_seeds_differ_in_structure(self):
        for kind, row in SOFT_KINDS.items():
            picked = [pick(SofaSpec(kind, s))[0] for s in range(1500)]
            for name, field in (("arms", "arms"), ("back", "backs"), ("base", "bases"), ("seat", "seats")):
                self.assertEqual({getattr(v, name) for v in picked}, {o for k in row.looks for o in getattr(k, field)}, (kind, name))
            self.assertEqual({v.build for v in picked}, set(row.bodies))
            shapes = {(v.build, v.arms, v.back, v.seat, v.base, v.persons, v.corner, v.legs, v.fill) for v in picked[:48]}
            self.assertGreater(len(shapes), 32, kind)

    def test_outdoors_there_are_many_frames(self):
        """Of 48, half are of different structure at least, and no one frame is more than a quarter of the seeds."""
        for kind in SOFT_KINDS:
            picked = [pick(SofaSpec(kind, s, place="outdoor"))[0] for s in range(960)]
            for start in range(0, 960, 48):
                some = {(v.build, v.arms, v.back, v.seat, v.base, v.persons, v.corner, v.legs, v.fill) for v in picked[start:start + 48]}
                self.assertGreaterEqual(len(some), 24, (kind, start))
            self.assertLessEqual(max(Counter(v.build for v in picked).values()), 240, kind)
            self.assertLessEqual(max(Counter(v.build for v in picked[:48]).values()), 12, kind)
            self.assertLessEqual({"slats", "ladder", "cords", "lines"}, {v.fill for v in picked})
        self.assertTrue(any(v.corner != "none" for v in (pick(SofaSpec(seed=s, place="outdoor"))[0] for s in range(48))))

    def test_a_cushion_leans_on_two_slats_at_least(self):
        for kind in SOFT_KINDS:
            for seed in range(400):
                v = pick(SofaSpec(kind, seed, place="outdoor"))[0]
                if v.fill == "ladder" and v.build in ("bars", "lounge", "platform"):
                    slats = [p for p in plan_of(SofaSpec(kind, seed, place="outdoor")).parts if p.name.startswith("slat ")]
                    self.assertGreaterEqual(len(slats), 2, (kind, seed))

    def test_variants_name_only_what_the_piece_has(self):
        for kind in SOFT_KINDS:
            for seed in range(1500):
                v = pick(SofaSpec(kind, seed))[0]
                body = v.build in ("padded", "wicker")
                self.assertFalse(v.pillowy and not (body and v.back == "loose"), v)
                self.assertFalse((v.wide_back or v.whole_base) and not (body and v.arms != "none"), v)
                self.assertEqual((v.legs == "none", v.fill == "none"), (body or v.build == "tub",) * 2, v)
                self.assertTrue(v.shelf == "none" or v.build == "platform" and v.arms == "none", v)

    def test_two_over_three_is_for_three(self):
        for seed in range(40):
            v = pick(SofaSpec(seed=seed, seat="two_over_three"))[0]
            self.assertEqual((v.seat, v.persons, v.corner), ("two_over_three", 3, "none"))

    def test_a_tufted_back_has_rows_by_its_height(self):
        seen = {"rolled": set(), "track": set()}
        for arms, rows in seen.items():
            for seed in range(30):
                style = "industrial" if arms == "rolled" else "mid_century"        # whose backs are low
                plan = plan_of(SofaSpec(seed=seed, back="tufted", arms=arms, style=style))
                quilt = next(p for p in plan.parts if p.name == "quilt")
                levels = sorted({round(v, 6) for _, v in quilt.studs})
                self.assertEqual(len(levels), quilt.rows)
                at = [min(abs(u) for u, v in quilt.studs if abs(v - level) < 1e-5) for level in levels]
                self.assertTrue(all(abs(a - b) > 0.4 * quilt.pitch[0] for a, b in zip(at, at[1:])), at)      # half a step aside
                rows.add(quilt.rows)
        self.assertLessEqual(seen["rolled"], {2, 3})
        self.assertEqual(len(seen["rolled"]), 2)
        self.assertIn(1, seen["track"])

    def test_every_option_is_of_some_look(self):
        looks = [k for row in SOFT_KINDS.values() for k in row.looks]
        for field, every in (("arms", ARMS), ("backs", BACKS), ("seats", SEATS), ("bases", BASES)):
            self.assertEqual({o for k in looks for o in getattr(k, field)}, set(every), field)
        for k in looks:
            for place in k.places:
                self.assertGreater(styles.STYLES[k.style].places[place], 0, k)
                for surface in (*k.frames, *k.covers):
                    self.assertTrue(styles.colours(k.style, place, surface), k)

    def test_who_sits_where(self):
        for seed in SEEDS:
            for options in ({}, {"persons": 3}, {"corner": "left"}, {"corner": "right", "persons": 5}):
                plan = plan_of(SofaSpec(seed=seed, **options))
                doc = json.loads(json.dumps(MAKERS["sofa"].sidecar(plan)))
                self.assertEqual(len(doc["sit_at"]), doc["persons"])
                self.assertEqual(len(doc["sit_facing_degrees"]), doc["persons"])
                walls = [bounds(plan.solids[p.name]) for p in plan.parts if p.name.replace("return ", "").startswith("arm ") and "post" not in p.name]
                for (x, y, z), way in zip(doc["sit_at"], doc["sit_facing_degrees"]):
                    self.assertTrue(0.38 < z < 0.53, (seed, options))
                    for lo, hi in walls:        # 23 cm from the middle of each to an arm, at the height of a hand
                        out = max(lo[0] - x, x - hi[0], lo[1] - y, y - hi[1])
                        self.assertGreater(out, 0.22, (seed, options, way))
                for one, two in zip(doc["sit_at"], doc["sit_at"][1:]):
                    self.assertGreater(math.dist(one, two), 0.45)
                if doc["variants"]["corner"] != "none":
                    self.assertEqual(set(doc["sit_facing_degrees"]), {0.0, 45.0, 90.0} if doc["variants"]["corner"] == "left" else {0.0, -45.0, -90.0})
                    # as wide as its seat's cushions, from the arm to the back of the return
                    row = [x for p in plan.parts if p.name.startswith("cushion") for x in (p.origin[0] - p.half[0], p.origin[0] + p.half[0])]
                    self.assertAlmostEqual(doc["dimensions"]["seat_width"], max(row) - min(row), delta=0.012)
                    side = 1 if doc["variants"]["corner"] == "right" else -1
                    self.assertTrue(all(side * x > 0 for (x, _, _), way in zip(doc["sit_at"], doc["sit_facing_degrees"]) if way))

    def test_legs_that_go_into_it_are_refused(self):
        plan = plan_of(SofaSpec(seed=1, corner="right"))
        ahead = tuple(replace(p, facing=0.0) if p.facing == -45.0 else p for p in plan.places)
        self.assertIn("no room for the legs", str(sofa_problem(replace(plan, places=ahead))))
        self.assertTrue(any(within(m, p) for place in ahead for p in legs_of(place) for some in plan.solids.values() for m in some))

    def test_a_corner_to_the_left_mirrors_one_to_the_right(self):
        for seed in SEEDS:
            one, two = (plan_of(SofaSpec(seed=seed, corner=side)) for side in ("left", "right"))
            for a, b in zip(sorted(one.sitting), sorted((-x, y, z) for x, y, z in two.sitting)):
                self.assertLess(math.dist(a[:2], b[:2]), 1e-9)
            self.assertAlmostEqual(one.dims.width, two.dims.width, delta=0.03)

    def test_no_two_cushions_are_alike(self):
        for seed in SEEDS:
            for corner in ("none", "left"):
                plan = plan_of(SofaSpec(seed=seed, corner=corner))
                cloths = [p.folds for p in plan.parts if isinstance(p, Soft) and p.role == "cushion"]
                self.assertEqual(len(set(cloths)), len(cloths))

    def test_a_sofa_has_no_pillow_and_says_where_they_go(self):
        for kind in SOFT_KINDS:
            for seed in range(30):
                plan = plan_of(SofaSpec(kind, seed))
                self.assertNotIn("pillow", plan.finishes)
                self.assertEqual(len(plan.pillows), 1 if kind == "armchair" else 2)

    def test_a_pillow_neither_floats_nor_sinks_where_a_sofa_says(self):
        """Tried by the meshes: how far it is into the seat's and the back's cushions under each of its points."""
        tried = 0
        for kind in SOFT_KINDS:
            for seed in range(14):
                plan = plan_of(SofaSpec(kind, seed))
                for k, at in enumerate(MAKERS[kind].sidecar(plan)["pillow_at"]):
                    pillow = next(p for s in range(k, 400, 7)
                                  for p in [plan_of(PillowSpec(seed=s, shape=("square", "round")[s % 2], pose="leaning", lean=at["lean_degrees"]))]
                                  if p.sizes.width <= at["largest"][0] and p.sizes.height <= at["largest"][1])
                    turn, (x0, y0, z0) = math.radians(at["facing_degrees"]), at["position"]
                    c, s = math.cos(turn), math.sin(turn)
                    points = [(x0 + c * x - s * y, y0 + s * x + c * y, z0 + z) for x, y, z in pillow.solids["pillow"][0].verts]
                    down = min(z - plan.top_at(x, y) for x, y, z in points if z < z0 + 0.03)
                    self.assertTrue(-0.035 < down < 0.015, (kind, seed, k, down))
                    stands = [p for p in plan.parts if p.role in ("body", "cushion") and not p.name.replace("return ", "").startswith("cushion")]
                    deep = max(p.depth(q) for p in stands for q in points if q[2] > z0 + 0.06)
                    self.assertTrue(-0.02 < deep < 0.04, (kind, seed, k, deep))
                    tried += 1
        self.assertEqual(tried, 14 * 3)

    def test_a_tub_says_no_larger_pillow_than_goes_between_its_sides(self):
        """The largest oblong one that it takes, by its ends in the shell; and it has no place for a bolster where none is so short."""
        tubs = [plan for seed in (*range(60), 900138) for plan in [plan_of(SofaSpec("armchair", seed))] if plan.variants.build == "tub"]
        self.assertGreater(len(tubs), 5)
        rolls = set()
        for plan in tubs:
            at = MAKERS["armchair"].sidecar(plan)["pillow_at"][0]
            wide, (_, y, z), shell = at["largest"][0], at["position"], next(p for p in plan.parts if p.name == "shell")
            self.assertGreaterEqual(wide, 0.41)
            self.assertEqual(at["bolster_position"] is None, wide < 0.46)
            rolls.add(at["bolster_position"] is None)
            ends = [(x, y + up * math.tan(math.radians(at["lean_degrees"])) - 0.045, z + up) for x in (-wide / 2, wide / 2) for up in (0.12, 0.2)]
            self.assertLess(max(shell.depth(p) for p in ends), 0.026 if wide > 0.425 else 0.035, plan.spec)
        self.assertEqual(rolls, {True, False})

    def test_a_bolster_touches_the_back_where_a_sofa_says(self):
        for kind in SOFT_KINDS:
            for seed in (*range(12), 300017):
                plan = plan_of(SofaSpec(kind, seed))
                for at in MAKERS[kind].sidecar(plan)["pillow_at"]:
                    if at["bolster_position"] is None:
                        continue
                    roll = next(p for s in range(200) for p in [plan_of(PillowSpec(seed=s, shape="bolster", pose="leaning", lean=at["lean_degrees"]))]
                                if p.sizes.width <= at["largest"][0])
                    turn, (x0, y0, z0) = math.radians(at["facing_degrees"]), at["bolster_position"]
                    c, s = math.cos(turn), math.sin(turn)
                    points = [(x0 + c * x - s * y, y0 + s * x + c * y, z0 + z) for x, y, z in roll.solids["pillow"][0].verts]
                    stands = [p for p in plan.parts if p.role in ("body", "cushion") and not p.name.replace("return ", "").startswith("cushion")]
                    deep = max(p.depth(q) for p in stands for q in points if q[2] > z0 + 0.03)
                    self.assertTrue(-0.008 < deep < 0.03, (kind, seed, deep))

    def test_what_breaks_a_rule_is_named(self):
        plan = plan_of(SofaSpec(seed=8, arms="track", back="loose", corner="none", base="round"))
        self.assertIsNone(sofa_problem(plan))

        def moved(name: str, by: tuple[float, float, float]) -> str:
            parts = tuple(replace(p, origin=tuple(a + b for a, b in zip(p.origin, by))) if p.name == name else p for p in plan.parts)
            return str(sofa_problem(replace(plan, parts=parts)))
        self.assertIn("floats", moved("cushion 0", (0.0, 0.0, 0.05)))
        self.assertIn("goes too far", moved("cushion 0", (0.0, 0.0, -0.08)))
        self.assertIn("goes too far", moved("back cushion 0", (0.0, 0.09, 0.0)))
        self.assertIn("floats", moved("back", (0.0, 0.0, 0.2)))
        short = tuple(replace(p, path=tuple((x, -0.05 if y < 0 else 0.05, z) for x, y, z in p.path)) if p.name.startswith("leg") else p for p in plan.parts)
        with mock.patch("families.seats.upholstered.rules.joint_problem", lambda *_: None), \
                mock.patch("families.seats.upholstered.rules.crossing_problem", lambda *_: None):
            self.assertIn("tips over", str(sofa_problem(replace(plan, parts=short))))

    def test_a_sofa_weighs_what_one_does(self):
        weights = sorted(plan_of(SofaSpec(seed=s, persons=3, base=base)).weight[0] for base in BASES for s in range(3))
        self.assertGreater(weights[0], 18.0)
        self.assertLess(weights[-1], 100.0)
        indoor = sorted(plan_of(SofaSpec(seed=s, persons=3, place="indoor", back=back)).weight[0] for back in ("loose", "tight", "camel") for s in range(7))
        self.assertTrue(55.0 < indoor[len(indoor) // 2] < 80.0, indoor)

    def test_a_plinth_weighs_the_same_whatever_it_is_of(self):
        plan = plan_of(SofaSpec(seed=0, style="modern", place="indoor", base="plinth"))
        of = [replace(plan, finishes={**plan.finishes, "frame": replace(plan.finishes["frame"], surface=s)}).weight[0] for s in ("steel", "wood")]
        self.assertAlmostEqual(*of, places=6)

    def test_a_bad_spec_raises(self):
        for bad in ({"kind": "throne"}, {"seed": -1}, {"arms": "wide"}, {"persons": 6}, {"persons": 2, "corner": "left"}, {"seat": "two_over_three", "persons": 4}, {"seat": "two_over_three", "corner": "left"}, {"back": "camel", "corner": "left"},
                    {"kind": "armchair", "persons": 2}, {"kind": "armchair", "corner": "left"}, {"kind": "armchair", "back": "wing", "arms": "none"},
                    {"place": "outdoor", "arms": "rolled"}):
            with self.assertRaises(ValueError, msg=bad):
                SofaSpec(**bad)
        for kind, option in (("sofa", {"shape": "round"}), ("pillow", {"legs": "square"}), ("chair", {"persons": 2}), ("chair", {"arms": "rolled"}), ("bench", {"arms": "track"}), ("sofa", {"height": "bar"})):
            with self.assertRaises(ValueError):
                spec_of(kind, **option)


class PillowTests(unittest.TestCase):
    def test_seeds_differ_in_structure(self):
        picked = [plan_of(PillowSpec(seed=s)).variants for s in range(300)]
        for name, every in (("shape", SHAPES), ("edge", EDGES), ("pose", POSES), ("match", MATCHES), ("dented", (True, False))):
            self.assertEqual({getattr(v, name) for v in picked}, set(every), name)
        self.assertGreater(len({(v.shape, v.edge, v.buttons, v.dented, v.pose) for v in picked[:48]}), 22)

    def test_a_pillow_goes_with_its_sofa(self):
        """By style, place and colour seed: some of the sofa's own cloth, some of a tone of it, some of another colour."""
        for style in styles.STYLES:
            sofa = styles.finish_colours(style, "indoor", "fabric", 7)[0]
            seen = Counter()
            for seed in range(40):
                plan = plan_of(PillowSpec(seed=seed, color_seed=7, style=style))
                same = plan.finishes["pillow"].colours[0] == sofa
                self.assertEqual(same, plan.variants.match == "cloth", (style, seed))
                seen[plan.variants.match] += 1
            self.assertEqual(set(seen), set(MATCHES))
            self.assertLess(seen["cloth"], 20)

    def test_a_pillow_goes_with_a_leather_sofa(self):
        """One of its cloth is of that leather; the others are fabrics, whose colours go by the leather's."""
        for style in styles.STYLES:
            hide, seen = styles.finish_colours(style, "indoor", "leather", 7)[0], Counter()
            for seed in range(40):
                plan = plan_of(PillowSpec(seed=seed, color_seed=7, style=style, cover="leather"))
                own = plan.finishes["pillow"]
                self.assertEqual((own.surface, own.colours[0] == hide), ("leather", True) if plan.variants.match == "cloth" else ("fabric", False), (style, seed))
                seen[plan.variants.match, own.colours[0]] += 1
            self.assertEqual({m for m, _ in seen}, set(MATCHES))
            self.assertEqual(len({c for m, c in seen if m == "tone"}), 1)
        sofa = next(p for s in range(50) for p in [plan_of(SofaSpec(seed=s, style="industrial"))] if p.variants.cover == "leather")
        doc = MAKERS["sofa"].sidecar(sofa)
        pillow = next(p for s in range(50) for p in [plan_of(spec_of("pillow", seed=s, style=doc["style"], cover=doc["cover"], color_seed=sofa.spec.seed))]
                      if p.variants.match == "cloth")
        self.assertEqual(pillow.materials["pillow"]["color"], doc["materials"]["cushion"]["color"])

    def test_one_that_leans_can_be_put_to_a_plane_and_stands_on_the_floor(self):
        for seed in range(40):
            plan = plan_of(PillowSpec(seed=seed, pose="leaning"))
            verts = [v for m in plan.solids["pillow"] for v in m.verts]
            self.assertAlmostEqual(min(z for _, _, z in verts), 0.0, places=6)
            lean = plan.sizes.lean
            self.assertAlmostEqual(max(y * math.cos(lean) - z * math.sin(lean) for _, y, z in plan.solids["pillow"][0].verts), 0.006, delta=0.004)

    def test_a_bad_spec_raises(self):
        for bad in ({"kind": "sofa"}, {"seed": -1}, {"shape": "star"}, {"lean": 60.0}, {"pose": "lying", "lean": 12.0}, {"shape": "bolster", "edge": "fringed"},
                    {"cover": "leather", "place": "outdoor"}, {"cover": "canvas", "place": "indoor"}, {"cover": "silk"}):
            with self.assertRaises(ValueError, msg=bad):
                PillowSpec(**bad)


class SharedTests(unittest.TestCase):
    def test_a_sofa_belongs_with_the_chair(self):
        """One style, place and colour seed: the same colour in every surface they share."""
        shared = 0
        for style in styles.STYLES:
            for place in styles.PLACES:
                seen = {}
                for kind in (*KINDS, *SOFT_KINDS):
                    for seed in range(2):
                        for f in plan_of(spec_of(kind, seed=seed, style=style, place=place, color_seed=5)).finishes.values():
                            self.assertEqual(seen.setdefault(f.surface, f.colours[0]), f.colours[0], (style, place, kind))
                            shared += 1
        self.assertGreater(shared, 120)

    def test_a_colour_seed_changes_colours_only(self):
        for kind in ("sofa", "armchair", "pillow"):
            for seed in SEEDS:
                one, two = (plan_of(spec_of(kind, seed=seed, color_seed=c)) for c in (None, seed + 50))
                self.assertEqual((one.variants, one.sizes, one.parts), (two.variants, two.sizes, two.parts))

    def test_every_part_is_a_closed_mesh_where_the_part_is(self):
        cases = [("sofa", {}), ("armchair", {}), *(("armchair", o) for o in options_of("armchair")), *(("sofa", {"corner": c}) for c in CORNERS),
                 *(("pillow", {"shape": s, "edge": e}) for s, edges in EDGE_ODDS.items() for e in edges)]
        for kind, options in cases:
            for seed in range(4) if not options else range(1):
                plan = plan_of(spec_of(kind, seed=seed, **options))
                parts = {p.name: p for p in plan.parts}
                for name, meshes in plan.solids.items():
                    for mesh in meshes:
                        at = (kind, options, seed, name)
                        self.assertGreater(signed_volume(mesh), 0.0, at)
                        self.assertGreater(min(face_area(mesh, f) for f in mesh.faces), 1e-10, at)
                        edges = Counter(e for f in mesh.faces for e in zip(f, (*f[1:], f[0])))
                        self.assertEqual(set(edges.values()), {1}, at)
                        self.assertTrue(all((b, a) in edges for a, b in edges), at)
                    part = parts[name]
                    if type(part) in (Soft, Quilt) and part.floor is None:         # but for how far its wall swells, and what it rises at once from its seam
                        self.assertGreater(min(part.depth(v) for v in meshes[0].verts), -part.full - 0.016, (kind, options, seed, name))


if __name__ == "__main__":
    unittest.main()
