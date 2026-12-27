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

from families.buildings import measured
from families.buildings.curtain import CURTAINS
from families.buildings.outline import cut_corners, inset, points, rectangle, ring
from families.buildings.plan import plan_building, plan_to_dict
from families.buildings.rules import building_problem
from families.buildings.rules.lot import EPS
from families.buildings.rules.planes import outline_area
from families.buildings.spec import DEPTH_RANGE, WIDTH_MIN, BuildingSpec
from families.buildings.styles import STYLES
from tests.measured import span_problem
from tests.pure_buildings import LEVEL_CASES, drawn_specs, size_problem, sweep_specs
from tests.sweep import sweep_problems

SWEEP_SEEDS = 500           # at the default spec
DRAWN_SPECS = 500           # over every size and face level the tower accepts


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
        return (building_problem(plan) or size_problem(plan)
                or span_problem(measured.spans(plan), measured.ratios(plan)))
    except Exception as e:  # noqa: BLE001 - any raise is a seed to report
        return f"raises {e!r}"


def _run_problem(run):
    """`check` of one run of the sweep, (overrides of the archetype's data, spec)."""
    forced, spec = run
    with mock.patch.dict(STYLES, {"glass_tower": replace(STYLES["glass_tower"], **forced)}):
        return check(spec)


class TowerTests(unittest.TestCase):
    def test_every_seed_stands_and_keeps_to_its_walls(self):
        """The sweep: `sweep_specs`, DRAWN_SPECS `drawn_specs`, and every massing with every
        corner, top and facade. Each plans without raising and keeps `glass_problem`'s rules."""
        start = time.time()
        runs = [({}, spec) for spec in (*sweep_specs("glass_tower", SWEEP_SEEDS), *drawn_specs("glass_tower", DRAWN_SPECS))]
        runs += _forced_towers()
        problems = sweep_problems(_run_problem, runs)
        print(f"sweep: {len(runs)} plans in {time.time() - start:.1f} s",
              file=sys.stderr)
        self.assertEqual(problems[:9], [], f"{len(problems)} plans")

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
            outer, inner = (outline_area(points(inset(shape, lambda w: d))) for d in (-0.4, 0.3))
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
