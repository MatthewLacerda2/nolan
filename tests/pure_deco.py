"""Tests for the deco tower, without Blender: its own rules and its seed sweep.

    make test-pure T=tests/pure_deco.py

The lot rules every building keeps come from tests/pure_buildings.py, the rule on two
materials in one plane from tests/pure_glass_towers.py. A wide run by hand:

    python3 -m tests.pure_deco 3000     # that many drawn specs, on every core
"""
import json
import multiprocessing
import sys
import time
import unittest
from dataclasses import fields, replace
from unittest import mock

from families.buildings.deco import STEP_STOREYS, UPPER_MIN
from families.buildings.plan import plan_building, plan_to_dict
from families.buildings.rules.deco import (STYLE, _crossing_problem, _entrance_problem, _open_problem,
                                           _standing_problem, _variant_problem, by_tag, deco_problem)
from families.buildings.rules.lot import EPS
from families.buildings.spec import DEPTH_RANGE, WIDTH_MIN, BuildingSpec
from families.buildings.styles import STYLES
from tests.pure_buildings import LEVEL_CASES, drawn_specs, size_problem, sweep_specs
from tests.sweep import sweep_problems

SWEEP_SEEDS = 200           # at the default spec
DRAWN_SPECS = 220           # over every size and face level the tower accepts


def check(spec):
    """None, or how the plan or the sidecar of `spec` fails."""
    try:
        plan = plan_building(spec)
        json.dumps(plan_to_dict(plan), allow_nan=False)
        return deco_problem(plan) or size_problem(plan)
    except Exception as e:  # noqa: BLE001 - any raise is a seed to report
        return f"raises {e!r}"


def _forced_towers():
    """(overrides, spec): every massing with every corner, crown and rhythm, the other
    choices and the size going round, and other face levels on some."""
    sizes = ((30.0, 28.0, 22), (WIDTH_MIN, DEPTH_RANGE[0], 9), (24.0, 20.0, 16), (12.0, 18.0, 9),
             (WIDTH_MIN, 40.0, 7), (40.0, DEPTH_RANGE[0], 5), (24.0, 24.0, 1), (15.0, 15.0, 2))
    st = STYLES[STYLE]
    k = 0
    for massing in dict.fromkeys(st.massing):
        for corner in st.corners:
            for crown in (*st.crowns, "tank"):
                for rhythm in dict.fromkeys(st.rhythms):
                    w, d, floors = sizes[k % len(sizes)]
                    levels = LEVEL_CASES[k % len(LEVEL_CASES)] if k % 3 == 0 else {}
                    yield ({"massing": (massing,), "corners": (corner,), "crowns": st.crowns if crown == "tank" else (crown,),
                            "tank_chance": float(crown == "tank"),
                            "rhythms": (rhythm,), "piers": (st.piers[k % 4],),
                            "spandrels": (st.spandrels[k // 2 % 4],), "portals": (st.portals[k % 3],),
                            "windows": (st.windows[k % 3],)},
                           BuildingSpec(STYLE, w, d, floors, k, **levels))
                    k += 1
    # a low tower on a broad lot, where a crown as steep as on a slim one would be out of proportion
    for crown in (*st.crowns, "tank"):
        for seed, floors in enumerate((6, 7, 10)):
            yield ({"crowns": (crown,) if crown != "tank" else st.crowns, "tank_chance": float(crown == "tank")},
                   BuildingSpec(STYLE, 40.0, 40.0, floors, seed))


def _run_problem(run):
    """`check` of one run of the sweep, (overrides of the archetype's data, spec)."""
    forced, spec = run
    with mock.patch.dict(STYLES, {STYLE: replace(STYLES[STYLE], **forced)}):
        return check(spec)


class DecoTests(unittest.TestCase):
    def test_a_tank_replaces_a_crown_and_changes_no_other(self):
        """About one tower in six ends in a tank; the rest have the crown they would have without the draw."""
        bare = replace(STYLES[STYLE], tank_chance=0.0)
        tanks = 0
        for seed in range(240):
            spec = BuildingSpec(STYLE, 20.0, 24.0, (6, 7, 12, 20)[seed % 4], seed)
            crown = plan_building(spec).variants.crown
            with mock.patch.dict(STYLES, {STYLE: bare}):
                other = plan_building(spec).variants.crown
            tanks += crown == "tank"
            self.assertNotEqual(other, "tank")
            self.assertIn(crown, (other, "tank"), spec)
            self.assertFalse(crown == "tank" and spec.floors == 6, spec)
        self.assertTrue(0.1 < tanks / 180 < 0.24, tanks)

    def test_every_seed_stands_and_keeps_to_its_walls(self):
        """The sweep: `sweep_specs`, DRAWN_SPECS `drawn_specs`, and every massing with every
        corner, crown and rhythm. Each plans without raising and keeps `deco_problem`'s rules."""
        start = time.time()
        runs = [({}, spec) for spec in (*sweep_specs(STYLE, SWEEP_SEEDS), *drawn_specs(STYLE, DRAWN_SPECS))]
        runs += _forced_towers()
        problems = sweep_problems(_run_problem, runs)
        print(f"sweep: {len(runs)} plans in {time.time() - start:.1f} s",
              file=sys.stderr)
        self.assertEqual(problems[:9], [], f"{len(problems)} plans")

    def test_forced_options_are_built(self):
        """On a lot with room for it, what the seed asks for is what it gets."""
        st = STYLES[STYLE]
        for field, name in (("massing", "massing"), ("corner", "corners"), ("crown", "crowns"),
                            ("rhythm", "rhythms"), ("pier", "piers"), ("spandrel", "spandrels"),
                            ("portal", "portals"), ("window", "windows")):
            for option in dict.fromkeys(getattr(st, name)):
                forced = {"massing": ("setbacks",), "corners": ("square",), "rhythms": ("single",)}
                with mock.patch.dict(STYLES, {STYLE: replace(st, **{**forced, name: (option,)})}):
                    for seed in range(3):
                        v = plan_building(BuildingSpec(STYLE, 34, 34, 26, seed)).variants
                        self.assertEqual(getattr(v, field), option, (field, seed))

    def test_a_shaft_without_its_low_block_is_a_setback(self):
        """A lot where only the high step of a shaft fits, and the rule on a plan that hides it."""
        st = STYLES[STYLE]
        with mock.patch.dict(STYLES, {STYLE: replace(st, massing=("shaft",))}):
            plans = [plan_building(BuildingSpec(STYLE, 9.46, 14.39, 29, seed)) for seed in range(24)]
        plan = next(p for p in plans if p.variants.massing == "setbacks")
        self.assertIsNone(deco_problem(plan))
        self.assertEqual(plan.variants.setback_count, 1)
        said = replace(plan.variants, massing="shaft", setback_shift=round(plan.variants.setback_shift + 0.02, 3))
        self.assertEqual(_variant_problem(replace(plan, variants=said), by_tag(plan)).part, "massing")

    def test_setbacks_come_at_more_than_one_height(self):
        counts = [plan_building(BuildingSpec(STYLE, 32, 28, 24, s)).variants.setback_count for s in range(40)]
        self.assertGreater(sum(c >= 2 for c in counts), 16)
        self.assertGreater(sum(c >= 1 for c in counts), 34)

    def test_piers_rise_past_the_parapet(self):
        """Each main pier of a full face is one unbroken piece from its tier's foot to past
        the parapet's coping, where no tier stands on it."""
        for seed in range(12):
            plan = plan_building(BuildingSpec(STYLE, 24, 28, 16, seed))
            roof = plan.storeys[-1][0] + plan.storeys[-1][1]
            top = [t for t in plan.tiers if t.hi[2] < roof + EPS][-1]
            coping = max(b.hi[2] for b in plan.parts if b.tag == "coping" and b.lo[2] < roof + 1.0)
            piers = [b for b in plan.parts if b.tag in ("pier", "corner") and b.faces
                     and abs(b.lo[2] - top.lo[2]) < EPS]
            self.assertGreater(sum(b.hi[2] > coping for b in piers), 7, seed)

    def test_every_window_keeps_its_opening(self):
        """As many openings in the sidecar as windows built: each has one casing, whose four
        members are the first boxes of its window."""
        plan = plan_building(BuildingSpec(STYLE, 24, 28, 12, 3))
        doc = plan_to_dict(plan)
        openings = [o for o in doc["openings"] if o["kind"] == "window"]
        spots = {(o["face"], o["uc"], o["z0"]) for o in openings}
        self.assertEqual(len(spots), len(openings))
        panes = [b for b in plan.parts if b.tag == "window" and b.role in ("glass", "blind")]
        for o in openings:
            axis = 0 if o["face"] in ("front", "back") else 1
            self.assertTrue(any(o["u0"] < b.lo[axis] and b.hi[axis] < o["u1"]
                                and o["z0"] < b.lo[2] and b.hi[2] < o["z1"] for b in panes), o)
        for b in panes:
            self.assertTrue(any(o["z0"] - EPS < b.lo[2] and b.hi[2] < o["z1"] + EPS for o in doc["openings"]), b)

    def test_steps_leave_a_tower_of_a_believable_width(self):
        for seed in range(60):
            plan = plan_building(BuildingSpec(STYLE, 20, 24, 28, seed))
            roof = plan.storeys[-1][0] + plan.storeys[-1][1]
            for t in plan.tiers[1:]:
                if t.lo[2] < roof - EPS:
                    self.assertGreater(min(t.hi[0] - t.lo[0], t.hi[1] - t.lo[1]), UPPER_MIN - 1.0, seed)
            for a, b in zip(plan.tiers, plan.tiers[1:]):
                self.assertGreater(b.lo[2] - a.lo[2], STEP_STOREYS if b.lo[2] < roof else 0, seed)

    def test_the_rules_catch_what_they_are_for(self):
        """Each rule fails on a plan broken in its own way."""
        plan = plan_building(BuildingSpec(STYLE, 24, 28, 12, 3))
        pier = next(b for b in plan.parts if b.tag == "pier" and b.lo[2] > 5)
        up = replace(pier, lo=(pier.lo[0] + 40, pier.lo[1], 30.0), hi=(pier.hi[0] + 40, pier.hi[1], 32.0))
        pane = next(b for b in plan.parts if b.tag == "window" and b.role == "glass" and "-y" in b.faces)
        wide = replace(pane, role="facade", lo=(pane.lo[0], pane.lo[1] - 0.3, pane.lo[2]), tag="slim")
        door = replace(pier, lo=(-0.2, -14.3, 0.0), hi=(0.2, -13.9, 2.0), tag="portal")
        hollow = replace(pier, faces=("-x", "+x", "-y"))
        for bad, words in ((hollow, "open at an end"), (up, "stands on nothing"), (wide, "in front of a window"),
                           (door, "in the way of the doors")):
            broken = replace(plan, parts=(*plan.parts, bad))
            parts = by_tag(broken)
            found = (_standing_problem(broken, parts) or _open_problem(parts) or _crossing_problem(parts)
                     or _entrance_problem(broken))
            self.assertIn(words, str(found), bad)
        parts = by_tag(plan)
        for f in fields(plan.variants):
            said = getattr(plan.variants, f.name)
            wrong = "wrong" if isinstance(said, str) else not said if isinstance(said, bool) else (
                (7, 7) if isinstance(said, tuple) else said + 3)
            self.assertIsNotNone(_variant_problem(
                replace(plan, variants=replace(plan.variants, **{f.name: wrong})), parts), f.name)

    def test_a_mast_fits_what_it_stands_on(self):
        """A narrow lantern: its cap is under 0.7 m wide."""
        plan = plan_building(BuildingSpec(STYLE, 24, 28, 16, 0))
        self.assertIn("mast", by_tag(plan))
        self.assertIsNone(_standing_problem(plan, by_tag(plan)))
        wide = tuple(replace(b, lo=(b.lo[0] - 0.2, *b.lo[1:]), hi=(b.hi[0] + 0.2, *b.hi[1:]))
                     if b.tag == "mast" else b for b in plan.parts)
        broken = replace(plan, parts=wide)
        self.assertEqual(_standing_problem(broken, by_tag(broken)).part, "mast")


def wide_run(count, seed):
    """`count` drawn specs, none of them the sweep's, on every core; the ones that fail."""
    specs = list(drawn_specs(STYLE, count, seed))
    with multiprocessing.Pool() as pool:
        return [(s, p) for s, p in zip(specs, pool.imap(check, specs, 8)) if p]


if __name__ == "__main__":
    failed = wide_run(int(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 1)
    for spec, problem in failed:
        print(problem[:300], spec)
    print(f"{len(failed)} of {sys.argv[1]} specs fail")
    sys.exit(bool(failed))
