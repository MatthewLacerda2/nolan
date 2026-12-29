"""Tests for the beds family, without Blender. Run with plain Python:

    make test-pure T=tests/pure_beds.py

What the sidecar says is measured on the meshes in tests/pure_beds_measured.py. Every option with every other is in tests/pure_beds_options.py, the bedclothes by themselves in tests/pure_beds_cloth.py.
"""
import json
import unittest
from collections import Counter
from dataclasses import replace
from unittest import mock

from core.furniture import styles
from core.furniture.soft import Soft
from core.mesh import add, bounds, face_area, signed_volume, triangles
from core.streams import Stream
from families.beds import measured
from families.beds.cloth import Cloth
from families.beds.kinds import COVERS, FOOTBOARDS, FRAMES, HEADBOARDS, KINDS, LOOKS, SIZES
from families.beds.plan import plan_bed, plan_to_dict
from families.beds.rules import bed_problem, size_ranges
from families.beds.spec import BedSpec
from families.beds.structure import pick
from tests.measured import span_problem
from tests.pure_seats import ENDS, HUGE
from tests.sweep import sweep_problems

SEEDS = range(8)
SWEPT, EDGED, FORCED = 150, 25, 4       # seeds as they come, with every size at an end, and of each option forced
OPTIONS = {"style": tuple(styles.STYLES), "frame": FRAMES, "headboard": HEADBOARDS, "footboard": FOOTBOARDS, "cover": COVERS}


def _problem(run: tuple[dict, str | None]) -> str | None:
    """What is wrong with one plan of a sweep: its options, and the end its sizes are at."""
    options, end = run
    with mock.patch.object(Stream, "draw", ENDS[end] if end else Stream.draw):
        plan = plan_bed(BedSpec(**options))
    problem = bed_problem(plan)
    if problem:
        return str(problem)
    for name, value in options.items():
        if name not in ("seed", "kind") and getattr(plan.variants, name) != value:
            return f"{name} is {getattr(plan.variants, name)}, not the {value} asked for"
    lo, hi = bounds([m for some in plan.solids.values() for m in some])
    if lo[2] < -1e-6:
        return f"it goes down to {lo[2]}"
    for axis, value, (least, most) in zip("XYZ", (b - a for a, b in zip(lo, hi)), size_ranges(plan)):
        if not least <= value <= most:
            return f"{value:.3f} m along {axis}, outside {least} to {most}"
    count = sum(triangles(m) for some in plan.solids.values() for m in some)
    if count > plan.kind.triangle_ceiling:
        return f"{count} triangles, over the ceiling"
    return span_problem(plan.kind.spans, measured.ratios(plan))


class SweepTests(unittest.TestCase):
    """Every one keeps the rules and the measured sizes. In several tests, which CI shares out."""

    def _sweep(self, runs: list) -> None:
        wrong = sweep_problems(_problem, runs)
        self.assertFalse(wrong, f"{len(wrong)} of {len(runs)}: {wrong[:5]}")

    def _plain(self, kind: str, bedding: str, count: int) -> None:
        self._sweep([({"kind": kind, "seed": s, "bedding": bedding}, None) for s in (*range(count), *HUGE)])

    def _edges(self, kind: str) -> None:
        self._sweep([({"kind": kind, "seed": s, "bedding": ("made", "bare")[s % 4 == 3]}, end) for end in ENDS for s in range(EDGED)])

    def _options(self, *names: str) -> None:
        self._sweep([({"kind": tuple(KINDS)[s % 2], "seed": 5000 + s, name: value}, (None, *ENDS)[s % 4])
                     for name in names for value in OPTIONS[name] for s in range(FORCED)])

    def test_every_seed_of_a_single_bed(self):
        self._plain("single", "made", SWEPT)

    def test_every_seed_of_a_double_bed(self):
        self._plain("double", "made", SWEPT)

    def test_every_seed_of_a_bare_bed(self):
        for kind in KINDS:
            self._plain(kind, "bare", SWEPT // 2)

    def test_every_seed_of_a_single_bed_with_its_sizes_at_an_end(self):
        self._edges("single")

    def test_every_seed_of_a_double_bed_with_its_sizes_at_an_end(self):
        self._edges("double")

    def test_every_seed_of_each_frame_headboard_and_footboard(self):
        self._options("frame", "headboard", "footboard")

    def test_every_seed_of_each_style_cover_and_size(self):
        self._options("style", "cover")
        self._sweep([({"kind": kind, "seed": s, "size": size}, (None, *ENDS)[s % 4]) for kind, row in KINDS.items() for size in row.sizes for s in range(8)])


class BedTests(unittest.TestCase):
    def test_seeds_differ_in_structure(self):
        for kind in KINDS:
            picked = [pick(BedSpec(kind, s))[0] for s in range(1200)]
            for name, every in (("frame", FRAMES), ("headboard", HEADBOARDS), ("footboard", FOOTBOARDS), ("cover", COVERS), ("size", KINDS[kind].sizes)):
                self.assertEqual({getattr(v, name) for v in picked}, set(every), (kind, name))
            for start in range(0, 960, 48):         # with nothing of the bedding, the sizes or the colours in the count
                frames = {(v.frame, v.headboard, v.footboard, v.feet, v.crest, v.bays, v.wide, v.drawers, v.sprung) for v in picked[start:start + 48]}
                self.assertGreaterEqual(len(frames), 30, (kind, start))
            self.assertLessEqual(max(Counter(v.frame for v in picked).values()), 0.35 * len(picked))

    def test_every_look_is_of_its_style(self):
        for look in LOOKS:
            for surface in (*look.surfaces, *look.covers):
                self.assertTrue(styles.colours(look.style, "indoor", surface), look)
            self.assertLessEqual({*look.heads} - set(HEADBOARDS) | {*look.foots} - set(FOOTBOARDS), set())

    def test_variants_name_only_what_the_bed_has(self):
        for kind in KINDS:
            for bedding in ("made", "bare"):
                for seed in range(400):
                    v = pick(BedSpec(kind, seed, bedding=bedding))[0]
                    self.assertEqual((v.cover == "none", v.pillows == "none", v.mattress == "none"), (bedding == "bare",) * 2 + (bedding == "made",), v)
                    self.assertEqual(v.drawers > 0, v.frame == "storage")
                    self.assertEqual(v.bays > 0, v.headboard in ("panel", "cane", "shelved"))
                    self.assertFalse(v.headboard == "none" and v.pillows in ("leaning", "double"), v)

    def test_sidecar(self):
        for kind, row in KINDS.items():
            for seed in SEEDS:
                for bedding in ("made", "bare"):
                    plan = plan_bed(BedSpec(kind, seed, bedding=bedding))
                    doc = json.loads(json.dumps(plan_to_dict(plan)))
                    self.assertEqual((doc["family"], doc["kind"], doc["persons"], len(doc["lie_at"])), ("beds", kind, row.persons, row.persons))
                    size = doc["mattress"]
                    self.assertEqual((size["width"], size["length"]), SIZES[size["size"]])
                    top = max(v[2] for v in plan.solids["mattress" if plan.variants.mattress != "pillow_top" else "pillow top"][0].verts)
                    self.assertAlmostEqual(size["top_height"], top, delta=0.012)
                    for place in doc["lie_at"]:
                        self.assertLess(abs(place["position"][0]) + 0.2, size["width"] / 2)
                        self.assertGreater(place["head"][1], 0.5)
                        self.assertGreater(place["head"][2], size["top_height"] - 0.01)
                    if row.persons == 2:
                        self.assertGreater(doc["lie_at"][1]["position"][0] - doc["lie_at"][0]["position"][0], 0.6)
                    sides = [p["side"] for p in doc["get_in_from"]]
                    self.assertEqual("foot" in sides, doc["variants"]["footboard"] == "none" and doc["variants"]["frame"] not in ("sleigh", "poster"))
                    self.assertEqual("second_color" in doc["materials"].get("cover", {}), doc["variants"]["cover"] in ("folded", "blanket"))
                    self.assertGreaterEqual(doc["dimensions"]["clear_height"], 0.0)

    def test_what_breaks_a_rule_is_named(self):
        plan = plan_bed(BedSpec(seed=4, frame="slatted", headboard="slats", footboard="none", cover="duvet", style="mid_century"))
        self.assertIsNone(bed_problem(plan))

        def broken(change, name: str) -> str:
            parts = tuple(change(p) if p.name == name else p for p in plan.parts)
            return str(bed_problem(replace(plan, parts=tuple(p for p in parts if p is not None))))

        def by(x: float, y: float, z: float):
            def move(p):
                if hasattr(p, "path"):
                    return replace(p, path=tuple((a + x, b + y, c + z) for a, b, c in p.path))
                return replace(p, origin=(p.origin[0] + x, p.origin[1] + y, p.origin[2] + z))
            return move
        self.assertIn("floats", broken(by(0, 0, 0.05), "mattress"))
        self.assertIn("floats", broken(by(0, 0, 0.12), "pillow 0"))
        self.assertIn("its end is not in what holds it", broken(by(0, 0.1, 0), "side rail left"))
        gone = ("slat 6", "slat 7")
        fewer = tuple(replace(p, joins=tuple(j for j in p.joins if j.to not in gone)) if hasattr(p, "joins") else p for p in plan.parts if p.name not in gone)
        self.assertIn("is not carried", str(bed_problem(replace(plan, parts=fewer))))
        self.assertIn("off the ground", broken(by(0, 0, 0.01), "foot post left"))
        # the mattress up through its cover, with nothing asked of the joints
        lifted = tuple(by(0, 0, 0.05)(p) if p.name == "mattress" else p for p in plan.parts)
        with mock.patch("families.beds.rules.joint_problem", lambda *_: None), mock.patch("families.beds.rules.crossing_problem", lambda *_: None):
            self.assertIn("pokes through a cloth", str(bed_problem(replace(plan, parts=lifted))))
            cover = next(p for p in plan.parts if p.name == "cover")
            high = replace(cover, bed=replace(cover.bed, top=cover.bed.top + 0.08))
            self.assertIn("floats", str(bed_problem(replace(plan, parts=tuple(high if p is cover else p for p in plan.parts)))))
            into = replace(cover, ends=(*cover.ends[:3], plan.sizes.length / 2 + 0.06))
            self.assertIn("goes into what stands by it", str(bed_problem(replace(plan, parts=tuple(into if p is cover else p for p in plan.parts)))))
            with mock.patch("families.beds.rules.HEM", 0.5):
                self.assertIn("hangs on the floor", str(bed_problem(plan)))

    def test_a_cloth_that_was_laid_wrong_is_named(self):
        """Each cloth longer, higher or further off than it was made."""
        def broken(plan, name: str, **more) -> str:
            return str(bed_problem(replace(plan, parts=tuple(replace(p, **more) if p.name == name else p for p in plan.parts))))

        def longer(cloth: Cloth, *by: float) -> tuple:
            return tuple(a + b for a, b in zip(cloth.ends, by))
        blanket = plan_bed(BedSpec(seed=6, cover="blanket"))
        cover = blanket.cloths[0]
        self.assertIsNone(bed_problem(blanket))
        self.assertIn("runs past what it lies on", broken(blanket, "cover", ends=longer(cover, -0.08, 0.08, 0, 0)))
        self.assertIn("runs past what it lies on", broken(blanket, "cover", ends=longer(cover, 0, 0, 0, 0.10)))
        fold = next(p for p in blanket.parts if p.name == "corner fold left")
        self.assertIn("corner fold left: floats", broken(blanket, fold.name, origin=(fold.origin[0] - 0.10, *fold.origin[1:])))
        for name in ("duvet", "coverlet"):
            plan = next(p for p in (plan_bed(BedSpec(seed=s, cover=name)) for s in range(40)) if p.variants.extra == "throw")
            self.assertIsNone(bed_problem(plan))
            cover, throw = plan.cloths
            self.assertIn("runs past what it lies on", broken(plan, "throw", ends=longer(throw, -0.15 - throw.ends[0] + cover.ends[0], 0, 0, 0)))
            for up in (0.03, 0.10):
                self.assertIn("floats", broken(plan, "cover", bed=replace(cover.bed, top=cover.bed.top + up)))
        for up in (0.06, 0.10):
            self.assertIn("over the pillows", broken(plan, "cover", bumps=tuple(replace(b, high=b.high + up) for b in cover.bumps)))

    def test_a_fold_that_stands_out_through_the_throw_is_named(self):
        """Of the cover, under what is laid on it: a throw, a quilt, a blanket folded in layers."""
        for extra, cover in (("throw", "duvet"), ("quilt", "blanket"), ("folded", "coverlet")):
            plan = next(p for p in (plan_bed(BedSpec(seed=s, cover=cover)) for s in range(60)) if p.variants.extra == extra)
            self.assertIsNone(bed_problem(plan))
            under, over = plan.cloths[:2]
            row = min(range(len(under.lines[1])), key=lambda j: abs(under.lines[1][j] - sum(over.ends[2:]) / 2))
            place = min(range(len(under.lines[0])), key=lambda i: abs(under.lines[0][i]))
            low, high, ways = under._faces
            fold = [list(line) for line in high]
            fold[row][place] = add(high[row][place], (0.0, 0.0, 2.5 * over.thick))
            over._faces                 # it lies as it was laid
            under.__dict__["_faces"] = low, fold, ways
            self.assertIn("cover: pokes through a cloth", str(bed_problem(replace(plan))), extra)

    def test_a_quilt_ends_over_the_deck(self):
        for kind, seed in (("double", 74086), ("double", 74001), ("single", 74146)):
            plan = plan_bed(BedSpec(kind, seed, cover="blanket"))
            self.assertEqual(plan.variants.extra, "quilt")
            self.assertIsNone(bed_problem(plan))
            quilt = plan.cloths[1]
            down = replace(quilt, ends=(*plan.cloths[0].ends[:2], *quilt.ends[2:]))
            self.assertIn("goes into what stands by it", str(bed_problem(replace(plan, parts=tuple(down if p is quilt else p for p in plan.parts)))))

    def test_a_bed_belongs_with_the_chair(self):
        """One style and colour seed: the frame's colour is that of every piece of furniture, in each surface."""
        for seed in range(30):
            plan = plan_bed(BedSpec(seed=seed, color_seed=5))
            for role in ("frame", "body"):
                if role in plan.finishes:
                    own = plan.finishes[role]
                    self.assertEqual(own.colours[0], styles.finish_colours(plan.variants.style, "indoor", own.surface, 5)[0])

    def test_a_colour_seed_changes_colours_only(self):
        seen = set()
        for seed in SEEDS:
            one, two = (plan_bed(BedSpec(seed=seed, color_seed=c)) for c in (None, seed + 50))
            self.assertEqual((one.variants, one.sizes, one.parts), (two.variants, two.sizes, two.parts))
            seen.add(one.finishes == two.finishes)
        self.assertIn(False, seen)

    def test_every_part_is_a_closed_mesh_where_the_part_is(self):
        cases = [{"frame": f} for f in FRAMES] + [{"headboard": h} for h in HEADBOARDS] + [{"cover": c} for c in COVERS]
        cases += [{"bedding": "bare", "seed": s} for s in range(6)]
        for options in cases:
            plan = plan_bed(BedSpec(**{"seed": 3, **options}))
            for part in plan.parts:
                for mesh in plan.solids[part.name]:
                    at = (options, part.name)
                    self.assertGreater(signed_volume(mesh), 0.0, at)
                    self.assertGreater(min(face_area(mesh, f) for f in mesh.faces), 1e-10, at)
                    edges = Counter(e for f in mesh.faces for e in zip(f, (*f[1:], f[0])))
                    self.assertEqual(set(edges.values()), {1}, at)
                    self.assertTrue(all((b, a) in edges for a, b in edges), at)
                    self.assertEqual([len(f) for f in mesh.faces], [len(u) for u in mesh.uvs], at)

    def test_a_bed_weighs_what_one_does(self):
        weights = sorted(plan_bed(BedSpec(seed=s, size="queen", bedding="bare")).weight[0] for s in range(30))
        self.assertTrue(70.0 < weights[15] < 170.0, weights)

    def test_no_two_pillows_are_alike(self):
        for seed in SEEDS:
            cloths = [p.folds for p in plan_bed(BedSpec(seed=seed)).parts if isinstance(p, Soft) and p.role == "pillow"]
            self.assertEqual(len(set(cloths)), len(cloths))
            self.assertGreaterEqual(len(cloths), 2)

    def test_a_made_bed_is_covered_and_a_bare_one_is_not(self):
        for seed in SEEDS:
            self.assertTrue(any(isinstance(p, Cloth) for p in plan_bed(BedSpec(seed=seed)).parts))
            bare = plan_bed(BedSpec(seed=seed, bedding="bare"))
            self.assertFalse({"cover", "pillow", "sheet", "throw"} & set(bare.finishes))

    def test_a_bad_spec_raises(self):
        for bad in ({"kind": "bunk"}, {"seed": -1}, {"color_seed": -1}, {"size": "twin"}, {"kind": "single", "size": "queen"}, {"frame": "water"}, {"bedding": "bare", "cover": "duvet"},
                    {"headboard": "winged", "cover": "coverlet"}, {"frame": "sleigh", "headboard": "panel"}, {"frame": "box", "footboard": "high"}, {"style": "modern", "frame": "sleigh"},
                    {"bedding": "unmade"}):
            with self.assertRaises(ValueError, msg=bad):
                BedSpec(**bad)


if __name__ == "__main__":
    unittest.main()
