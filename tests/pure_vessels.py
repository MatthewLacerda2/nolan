"""Tests for the vessels family, without Blender: its plans, sidecar and seed sweep. Run
with plain Python:

    make test-pure T=tests/pure_vessels.py

What needs a built mesh is in tests/test_vessels.py.
"""
import argparse
import json
import math
import os
import sys
import time
import types
import unittest
from dataclasses import replace
from unittest import mock

from core.mesh import Detail, dot, face_area, face_normal, norm, scale, signed_volume, sub
from families import vessels
from families.vessels.handle import BEND, FLARE, tightest_bend
from families.vessels.body import radius_at
from families.vessels.kinds import FEATURES, FORMS, KINDS, MATERIALS, Form
from families.vessels.plan import SAUCER_CLEARANCE, clearance, plan_to_dict, plan_vessel, zones_of
from families.vessels.profile import SEGMENTS
from families.vessels.ratios import SPANS, ratio_problem, ratios
from families.vessels.relief import CUTS
from families.vessels.rules import rim_measured, size_ranges, vessel_problem
from families.vessels.spec import VesselSpec
from families.vessels.structure import pick_variants
from tests.sweep import sweep_problems

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SEEDS = range(40)
OVERRIDE_SEEDS = 100        # per form and forced option, in the sweep


def handled() -> list[tuple[str, str]]:
    """Every (form, handle shape) a form takes."""
    return [(f, h) for f, form in FORMS.items() for h in sorted(set(form.handles)) if h != "none"]


def _problem(kwargs: dict) -> str | None:
    """What is wrong with one plan of the sweep."""
    try:
        plan = plan_vessel(VesselSpec(**kwargs))
    except ValueError as e:
        return f"does not plan: {e}"
    problem = vessel_problem(plan)
    if problem:
        return str(problem)
    lo, hi = size_ranges(plan)[2]
    if not lo <= plan.dims.height + plan.rest_height <= hi or plan.dims.width > size_ranges(plan)[0][1]:
        return f"outside its size ranges: {plan.dims}"
    return None


def _open_edges(mesh) -> int:
    """Edges that are not run along once each way: 0 for a closed mesh wound one way."""
    runs = {}
    for f in mesh.faces:
        for a, b in zip(f, (*f[1:], f[0])):
            runs[a, b] = runs.get((a, b), 0) + 1
    return sum(n != 1 or runs.get((b, a)) != 1 for (a, b), n in runs.items())


def _mesh_problem(kwargs: dict) -> str | None:
    """What is wrong with the mesh of one plan."""
    plan = plan_vessel(VesselSpec(**kwargs))
    mesh = plan.mesh()
    if _open_edges(mesh):
        return f"{_open_edges(mesh)} open edges"
    if signed_volume(mesh) <= 0:
        return "inside out"
    if min(v[2] for v in mesh.verts) < -1e-9:
        return "below the ground"
    small = min(face_area(mesh, f) for f in mesh.faces)
    if small < 1e-10:
        return f"a face of {small * 1e6:.6f} mm2"
    if any(len(c) != len(f) for c, f in zip(mesh.uvs, mesh.faces)) or len(mesh.uvs) != len(mesh.faces):
        return "a face without its UVs"
    if _lip_waves(plan, mesh) > 1e-6:
        return f"its rim's edge goes up and down {_lip_waves(plan, mesh) * 1000:.2f} mm"
    if _band_breaks(mesh):
        return f"{_band_breaks(mesh)} faces break its painted band"
    used = {i for f in mesh.faces for i in f}
    return None if len(used) == len(mesh.verts) else "points no face uses"


def _lip_waves(plan, mesh) -> float:
    """How much the outside of the rim, from where its round starts, strays from level and round."""
    outline, top = plan.profile.outline, plan.profile.top
    n = plan.cut.segments if plan.cut else SEGMENTS
    waves = 0.0
    for k in range(1, top + 1):
        if outline[k].z > plan.dims.height - 1.1 * plan.dims.rim_thickness:
            row = [v for v in mesh.verts if abs(math.hypot(v[0], v[1]) - outline[k].r) < 1e-3
                   and abs(v[2] - outline[k].z) < 1e-3] if plan.handle else mesh.verts[1 + (k - 1) * n:1 + k * n]
            if plan.handle:     # the join leaves points out, so they are found by place
                exact = [v for v in row if abs(v[2] - outline[k].z) < 1e-9]
                waves = max(waves, 1.0 if len(exact) < n else 0.0)
            else:
                waves = max(waves, max(max(abs(v[2] - outline[k].z), abs(math.hypot(v[0], v[1]) - outline[k].r))
                                       for v in row))
    return waves


def _band_breaks(mesh) -> int:
    """How many faces painted as the outside lie over the lower edge of the rim's paint."""
    rim = []
    for f, role in zip(mesh.faces, mesh.roles):
        (x, y, _), (nx, ny, _) = mesh.verts[f[0]], face_normal(mesh, f)
        if role == "rim" and x * nx + y * ny > 0:
            rim.append(min(mesh.verts[i][2] for i in f))
    return sum(max(mesh.verts[i][2] for i in f) > min(rim) + 1e-6
               for f, role in zip(mesh.faces, mesh.roles) if role == "outer") if rim else 0


class PlanTests(unittest.TestCase):
    def test_every_seed_plans_and_no_part_meets_another(self):
        """The sweep: seeds 0-1999 of every form at the default spec, OVERRIDE_SEEDS of
        every form with each material, handle, feature and saucer forced, and a few huge seeds.
        Each plans without raising and keeps the family's rules: it holds its capacity, has the
        proportions of real ones, stays at z >= 0, its handle neither pinches nor meets the
        saucer or the body. A seed that cannot plan is a range to fix, never one to skip."""
        start = time.time()
        runs = []
        for name, form in FORMS.items():
            overrides = ([{"material": m} for m in form.materials]
                         + [{"handle": h} for h in sorted(set(form.handles))]
                         + [{"feature": f} for f in form.features]
                         + ([{"saucer": s, "handle": h} for s in (True, False) for h in sorted(set(form.handles))]
                            if form.saucer else []))
            runs += [{"form": name, "seed": seed} for seed in [*range(2000), 10 ** 9, 2 ** 31 - 1]]
            runs += [{"form": name, "seed": seed, **o} for o in overrides for seed in range(OVERRIDE_SEEDS)]
        found = sweep_problems(_problem, runs, chunk=64)
        self.assertFalse(found, f"{len(found)} of {len(runs)}: " + "\n".join(map(str, found[:8])))
        print(f"sweep: {len(runs)} plans in {time.time() - start:.1f} s", file=sys.stderr)

    def test_every_seed_builds_one_closed_mesh(self):
        """The body with its handle joined and its cut taken out, over seeds and every handle and
        feature: closed, outward, no face without area, each with its UVs."""
        runs = [{"form": f, "seed": s} for f in FORMS for s in range(40)]
        runs += [{"form": f, "handle": h, "seed": s} for f, h in handled() for s in range(24)]
        runs += [{"form": n, "feature": f, "seed": s} for n, form in FORMS.items() for f in form.features
                 for s in range(60 if f in CUTS else 12)]
        runs += [{"seed": 401}, {"seed": 454}, {"form": "beaker", "feature": "facets", "seed": 37}]
        runs += [r for r in ({"form": f, "seed": s} for f in ("mug", "teacup", "espresso") for s in range(40, 400))
                 if pick_variants(VesselSpec(**r)).colors == "rim_band"]
        found = sweep_problems(_mesh_problem, runs)
        self.assertFalse(found, "\n".join(map(str, found[:8])))

    def test_the_mesh_check_flags_an_open_one(self):
        mesh = plan_vessel(VesselSpec(form="mug", seed=3)).mesh()
        self.assertEqual(_open_edges(mesh), 0)
        self.assertGreater(_open_edges(replace(mesh, faces=mesh.faces[1:])), 0)

    def test_the_mesh_check_flags_a_wavy_rim_and_a_broken_band(self):
        plan = plan_vessel(VesselSpec(form="beaker", feature="facets", seed=37))
        self.assertLess(_lip_waves(plan, plan.mesh()), 1e-9)
        high = replace(plan, cut=replace(plan.cut, hi=plan.dims.height - 0.01, room=0.01, arch=0.008))
        self.assertGreater(_lip_waves(high, high.mesh()), 0.0005)
        plan = plan_vessel(VesselSpec(seed=401))
        self.assertEqual(plan.variants.colors, "rim_band")
        self.assertEqual(_band_breaks(plan.mesh()), 0)
        wide = replace(plan, zones=zones_of(plan.profile, plan.dims.height, 0.012, 0.0))
        self.assertGreater(_band_breaks(wide.mesh()), 0)

    def test_a_steep_wall_does_not_fold_a_handles_end(self):
        """The two teacups whose lower end once turned back on itself, and the rule that says so."""
        for seed in (177, 2055):
            plan = plan_vessel(VesselSpec(form="teacup", seed=seed))
            self.assertEqual(plan.variants.wall, "tulip")
            self.assertIsNone(vessel_problem(plan))
            self.assertGreater(plan.handle.least_step(), 0.1)
            with mock.patch("families.vessels.handle.SETTLE", 0.0):     # the wall's lean taken up at once
                self.assertIn("folds where it joins", vessel_problem(plan).rule)

    def test_a_cut_starts_at_the_ground_and_has_its_own_foot(self):
        for form in ("tumbler", "beaker"):
            for shape in CUTS:
                for seed in range(30):
                    plan = plan_vessel(VesselSpec(form=form, feature=shape, seed=seed))
                    self.assertNotEqual(plan.variants.foot, "heavy")
                    self.assertEqual(plan.cut.reach(0.0), 1.0)
                    self.assertGreaterEqual(plan.cut.segments, 90)

    def test_bands_go_round_unbroken_behind_a_handle(self):
        """No band of the made outline is at a height a handle's end takes, but on the low
        cups whose handle leaves no room."""
        for form in ("mug", "teacup", "espresso"):
            met = 0
            for seed in range(100):
                plan = plan_vessel(VesselSpec(form=form, feature="bands", seed=seed))
                handle, outline = plan.handle, plan.profile.outline[1:plan.profile.top]
                low, high = handle.wall[1][1], handle.wall[-2][1]
                out = [p.z for p in outline if low <= p.z <= high and p.r - radius_at(handle.wall, p.z) > 3e-4]
                self.assertTrue(out, (form, seed))
                met += any(end[0] < z < end[1] for z in out for end in handle.joints())
            self.assertLessEqual(met, {"mug": 0, "teacup": 2, "espresso": 20}[form], form)

    def test_proportions_outside_the_measured_span_are_flagged(self):
        for form, name in (("mug", "foot / rim"), ("goblet", "height / rim"), ("tumbler", "foot / rim")):
            plan = plan_vessel(VesselSpec(form=form, seed=3))
            self.assertIsNone(ratio_problem(plan))
            wide = replace(plan, dims=replace(plan.dims, rim_diameter=plan.dims.rim_diameter * 2.5))
            self.assertIn("out of proportion", str(ratio_problem(wide)), name)
            self.assertIn(name, ratios(plan))
        plan = plan_vessel(VesselSpec(form="teacup", seed=3, handle="ear", saucer=True))
        far = replace(plan, handle=replace(plan.handle, reach=plan.handle.reach + 0.02))
        self.assertEqual(ratio_problem(far).part, "handle")
        wide = replace(plan, saucer=replace(plan.saucer, diameter=0.3))
        self.assertEqual(ratio_problem(wide).part, "saucer")
        self.assertEqual(set(SPANS), set(FORMS))

    def test_mug_feet_centre_near_the_measured_ones(self):
        feet = sorted(ratios(plan_vessel(VesselSpec(form="mug", seed=s)))["foot / rim"] for s in range(300))
        self.assertAlmostEqual(feet[150], 0.70, delta=0.05)

    def test_a_handle_keeps_its_section_through_its_bends(self):
        """Away from the wall, the area of the handle cut square to its line is the same at
        every ring, however the line bends there."""
        for form, shape in handled():
            for seed in range(12):
                h = plan_vessel(VesselSpec(form=form, seed=seed, handle=shape)).handle
                walk = [0.0]
                for p, q in zip(h.path, h.path[1:]):
                    walk.append(walk[-1] + math.dist(p, q))
                spread = FLARE * h.section[0] / 2
                areas = []
                for i, ring in enumerate(h.rings()[1:-1]):
                    if spread < walk[i] < walk[-1] - spread:
                        centre = scale(tuple(map(sum, zip(*ring))), 1 / len(ring))
                        (x0, z0), (x1, z1) = h.path[i], h.path[i + 1]
                        along, area = norm((x1 - x0, 0.0, z1 - z0)), 0.0
                        for p, q in zip(ring, (*ring[1:], ring[0])):
                            u, w = sub(p, centre), sub(q, centre)
                            area += abs(dot((u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2],
                                             u[0] * w[1] - u[1] * w[0]), along)) / 2
                        areas.append(area)
                self.assertGreater(len(areas), 3, (form, shape, seed))
                self.assertLess(max(areas) / min(areas), 1.05, (form, shape, seed))
                self.assertGreater(tightest_bend(h.path), BEND * h.section[0] / 2)

    def test_a_handle_spreads_into_the_wall_more_at_the_top(self):
        for form, shape in handled():
            for seed in range(12):
                h = plan_vessel(VesselSpec(form=form, seed=seed, handle=shape)).handle
                rings = h.rings()
                top, bottom = (max(p[2] for p in r) - min(p[2] for p in r) for r in (rings[1], rings[-2]))
                self.assertGreater(top, bottom, (form, shape, seed))
                self.assertGreater(bottom, 1.4 * h.section[0], (form, shape, seed))

    def test_plain_forms_carry_a_feature(self):
        for form in ("tumbler", "beaker"):
            seen = {plan_vessel(VesselSpec(form=form, seed=s)).variants.feature for s in range(200)}
            self.assertEqual(seen, set(FEATURES) - {"none"}, form)

    def test_glass_is_thin_at_the_rim_and_thick_at_the_base(self):
        for form in ("tumbler", "goblet", "mug"):
            for seed in range(60):
                d = plan_vessel(VesselSpec(form=form, seed=seed, material="glass")).dims
                self.assertTrue(0.001 <= d.rim_thickness <= 0.0015, (form, seed, d))
                self.assertGreater(d.floor_z, 3 * d.rim_thickness)
        for feature in FORMS["tumbler"].features:
            for seed in range(40):      # and so is the rim that is made
                plan = plan_vessel(VesselSpec(form="tumbler", seed=seed, material="glass", feature=feature))
                self.assertTrue(0.0009 <= rim_measured(plan) <= 0.0019, (feature, seed, rim_measured(plan)))

    def test_a_cut_moves_the_outside_alone(self):
        """The same cup with and without its cut: the points up to the rim differ, those inside
        keep their distance from the axis."""
        for shape in CUTS:
            plan = plan_vessel(VesselSpec(form="tumbler", seed=2, feature=shape))
            cut, plain = plan.mesh(), replace(plan, cut=replace(plan.cut, depth=0.0, shape="flutes")).mesh()
            inside = 1 + plan.profile.top * plan.cut.segments
            r = [[math.hypot(x, y) for x, y, _ in m.verts] for m in (cut, plain)]
            self.assertGreater(max(abs(a - b) for a, b in zip(r[0][:inside], r[1])), 0.0005, shape)
            self.assertLess(max(abs(a - b) for a, b in zip(r[0][inside:], r[1][inside:])), 1e-9, shape)

    def test_a_coarser_mesh_is_the_same_cup(self):
        for form, shape in (("mug", "ear"), ("tumbler", None), ("goblet", None)):
            plan = plan_vessel(VesselSpec(form=form, seed=2, handle=shape))
            full, half = plan.mesh(), plan.mesh(Detail(0.5))
            self.assertLess(len(half.faces), 0.7 * len(full.faces))
            self.assertEqual(_open_edges(half), 0, form)
            self.assertAlmostEqual(signed_volume(half) / signed_volume(full), 1.0, delta=0.08)

    def test_the_rules_catch_what_they_are_for(self):
        """Each rule fails on a plan broken in its own way, and names the part."""
        plan = plan_vessel(VesselSpec(form="teacup", seed=3, handle="ear", saucer=True))
        self.assertIsNone(vessel_problem(plan))
        mug = plan_vessel(VesselSpec(form="mug", seed=3, handle="d"))
        cut = plan_vessel(VesselSpec(form="tumbler", seed=2, feature="flutes"))
        h = plan.handle

        def sunk(profile, by):
            return types.SimpleNamespace(top=profile.top, outline=tuple(replace(p, z=p.z - by) for p in profile.outline))

        def bent(of, k, dx):
            path = list(of.handle.path)
            path[k] = path[k][0] + dx, path[k][1]
            return replace(of, handle=replace(of.handle, path=tuple(path)))

        def handle(of, dx, dz):
            return replace(of, handle=replace(of.handle, path=tuple((x + dx, z + dz) for x, z in of.handle.path)))

        def flat(of, share):
            x0 = of.handle.path[0][0]
            return replace(of, handle=replace(of.handle, path=tuple(
                (x0 + (x - x0) * share if x > x0 else x, z) for x, z in of.handle.path)))
        thin = plan_vessel(VesselSpec(form="mug", seed=3, feature="grooves"))
        pared = replace(thin.profile, outer=thin.profile.outer, inner=tuple(
            replace(p, r=p.r + 0.0025) if p.r and p.z > thin.dims.floor_z + 0.004 else p for p in thin.profile.inner))
        glass = plan_vessel(VesselSpec(form="tumbler", seed=21, feature="facets", material="glass"))
        lip = replace(glass, profile=replace(glass.profile, inner=tuple(
            replace(q, r=q.r - 0.0012) if q.r and q.z > glass.dims.floor_z + 0.01 else q for q in glass.profile.inner)))
        for broken, part, words in (
                (bent(plan, len(h.path) // 2, h.path[0][0] - max(x for x, _ in h.path)), "handle", "goes into the body"),
                (replace(thin, profile=pared), "body", "cut too thin"),
                (lip, "body", "rim is not as thick"),
                (replace(plan, capacity_ml=9000.0), "body", "too much"),
                (replace(plan, profile=sunk(plan.profile, 0.01)), "body", "below the ground"),
                (replace(plan, saucer=replace(plan.saucer, profile=sunk(plan.saucer.profile, 0.01))),
                 "saucer", "below the ground"),
                (replace(plan, rest_height=0.0), "body", "goes into the saucer"),
                (replace(plan, rest_height=plan.rest_height + 0.05), "body", "floats over the saucer"),
                (handle(mug, 0.01, 0.0), "handle", "floats off the body"),
                (bent(mug, 0, 0.01), "handle", "floats off the body"),
                (bent(mug, -1, 0.01), "handle", "floats off the body"),
                (handle(plan, 0.02, -h.bottom_z), "handle", "too near the saucer"),
                (handle(mug, 0.0, -mug.handle.bottom_z), "handle", "below the ground"),
                (bent(plan, len(h.path) // 2, -0.006), "handle", "pinched in a bend"),
                (flat(mug, 0.5), "handle", "too small for the fingers"),
                (replace(cut, cut=replace(cut.cut, depth=0.2)), "body", "cut too thin")):
            found = vessel_problem(broken)
            self.assertIsNotNone(found, words)
            self.assertEqual(found.part, part)
            self.assertIn(words, found.rule)

    def test_the_size_ranges_hold_the_plan(self):
        for name in FORMS:
            for seed in SEEDS:
                plan = plan_vessel(VesselSpec(form=name, seed=seed))
                for (lo, hi) in size_ranges(plan):
                    self.assertLess(0.0, lo)
                    self.assertLess(lo, hi)
                self.assertLess(plan.dims.width, size_ranges(plan)[0][1], (name, seed))

    def test_forcing_what_the_seed_picked_changes_nothing(self):
        """Each part draws from its own stream: forcing the material, handle or saucer
        the seed would have picked gives the identical plan."""
        for name in FORMS:
            for seed in SEEDS:
                plan = plan_vessel(VesselSpec(form=name, seed=seed))
                v = plan.variants
                for kwargs in ({"material": v.material}, {"handle": v.handle},
                               {"saucer": v.saucer}, {"feature": v.feature}):
                    forced = plan_vessel(VesselSpec(form=name, seed=seed, **kwargs))
                    self.assertEqual(replace(forced, spec=plan.spec), plan, (name, seed, kwargs))

    def test_plan_is_deterministic(self):
        spec = VesselSpec(seed=7)
        a, b = plan_vessel(spec), plan_vessel(spec)
        self.assertEqual(a, b)
        self.assertEqual(plan_to_dict(a), plan_to_dict(b))

    def test_capacity_matches_a_cylinder(self):
        """A straight cup's cavity, against pi r^2 h of its inner radius and depth."""
        for seed in range(60):
            plan = plan_vessel(VesselSpec(form="tumbler", seed=seed, feature="bands"))
            v = plan.variants
            if v.wall != "straight":
                continue
            outline = plan.profile.outline
            inner_r = min(p.r for p in outline if p.z > plan.dims.floor_z + 0.01)
            depth = plan.dims.height - plan.dims.floor_z
            expected = math.pi * inner_r ** 2 * depth * 1e6
            self.assertAlmostEqual(plan.capacity_ml / expected, 1.0, delta=0.06)
            return
        self.fail("no straight tumbler in 60 seeds")

    def test_rim_never_thinner_than_its_material_holds(self):
        for form in FORMS:
            for seed in SEEDS:
                plan = plan_vessel(VesselSpec(form=form, seed=seed))
                self.assertGreaterEqual(plan.dims.rim_thickness + 1e-12,
                                        MATERIALS[plan.variants.material].min_rim)

    def test_a_form_too_thin_for_its_material_is_refused(self):
        mug = FORMS["mug"]
        with self.assertRaises(ValueError):
            replace(mug, materials={"metal": (1.0, (0.0003, 0.0008))})
        with self.assertRaises(ValueError):
            replace(mug, handles=("ear", "trumpet"))
        with self.assertRaisesRegex(ValueError, "none of its features can be made in"):
            replace(FORMS["beaker"], features={"facets": 1.0})
        self.assertIsInstance(replace(mug, materials={"metal": (1.0, (0.0008, 0.001))}), Form)

    def test_spec_refuses_what_a_form_does_not_take(self):
        for kwargs in ({"kind": "vase"}, {"seed": -1}, {"form": "bowl"},
                       {"form": "tumbler", "handle": "ear"}, {"form": "mug", "saucer": True},
                       {"form": "teacup", "material": "glass"},
                       {"form": "tumbler", "feature": "none"}, {"feature": "lid"},
                       {"form": "beaker", "material": "metal", "feature": "facets"}, {"material": "stone"},
                       {"handle": "d", "saucer": True, "material": "glass"}):
            with self.assertRaises(ValueError, msg=kwargs):
                VesselSpec(**kwargs)

    def test_overrides_pick_among_the_forms_that_fit(self):
        for seed in SEEDS:
            v = pick_variants(VesselSpec(seed=seed, handle="d"))
            self.assertEqual(v.handle, "d")
            self.assertEqual(v.form, "mug")
            v = pick_variants(VesselSpec(seed=seed, material="glass"))
            self.assertEqual(v.material, "glass")
            self.assertIn(v.form, ("mug", "tumbler", "goblet"))
            self.assertTrue(pick_variants(VesselSpec(seed=seed, saucer=True)).saucer)

    def test_color_seed_changes_colours_only(self):
        for seed in range(10):
            a = plan_vessel(VesselSpec(seed=seed))
            b = plan_vessel(VesselSpec(seed=seed, color_seed=seed + 1000))
            self.assertEqual(replace(a.variants, colors=""), replace(b.variants, colors=""))
            self.assertEqual(a.profile, b.profile)
            self.assertEqual(a.handle, b.handle)

    def test_variety_is_structural(self):
        """A sheet of 24 cups holds many structures, and so does a sheet of one form."""
        def structure(v):
            return (v.form, v.wall, v.feature, v.foot, v.rim, v.handle, v.saucer, v.stem)
        cups = {structure(pick_variants(VesselSpec(seed=s))) for s in range(24)}
        self.assertGreaterEqual(len(cups), 18, cups)
        self.assertGreaterEqual(len({v[0] for v in cups}), 5)
        for form in FORMS:
            one = {structure(pick_variants(VesselSpec(form=form, seed=s))) for s in range(24)}
            self.assertGreaterEqual(len(one), 8, (form, one))

    def test_handle_is_on_plus_x(self):
        for form, shape in handled():
            for seed in range(12):
                plan = plan_vessel(VesselSpec(form=form, seed=seed, handle=shape))
                h = plan.handle
                self.assertTrue(all(x > 0 for x, _ in h.path), (form, shape, seed))
                self.assertTrue(all(abs(y) <= 1.3 * h.section[1] for ring in h.rings() for _, y, _ in ring))
                self.assertLess(h.top_z, plan.dims.height)

    def test_every_handle_shape_comes_thin_and_thick(self):
        """The handle's section is drawn apart from its shape: every shape reaches the
        thin and the thick third of its section range."""
        for name, form in FORMS.items():
            for shape in sorted(set(form.handles) - {"none"}):
                thirds = set()
                for seed in range(300):
                    plan = plan_vessel(VesselSpec(form=name, seed=seed, handle=shape,
                                                  saucer=False if form.saucer else None))
                    mat = MATERIALS[plan.variants.material]
                    lo, hi = form.handle_half
                    a = plan.handle.section[0] / 2 / mat.handle_section
                    thirds.add(max(0, min(int(3 * (a - lo) / (hi - lo)), 2)))
                self.assertEqual(thirds, {0, 1, 2}, (name, shape))

    def test_a_rounded_bottom_is_not_read_as_capped(self):
        """A teacup's ear handle is raised over its saucer, never shrunk: it clears one at
        full size, whatever its bottom rounds to."""
        for seed in range(300):
            bare, over = (plan_vessel(VesselSpec(form="teacup", seed=seed, handle="ear", saucer=s))
                          for s in (False, True))
            self.assertEqual(over.handle.section, bare.handle.section, seed)

    def test_a_handle_too_big_for_the_saucer_is_raised_or_shrunk(self):
        """An angular espresso handle on a saucer: fitted, not left in the dish."""
        for seed in range(200):
            plan = plan_vessel(VesselSpec(form="espresso", seed=seed, handle="angular",
                                          saucer=True))
            self.assertGreaterEqual(clearance(plan.handle, plan.saucer),
                                    SAUCER_CLEARANCE - 1e-9, seed)

    def test_sidecar(self):
        plan = plan_vessel(VesselSpec(form="teacup", seed=3, saucer=True))
        doc = json.loads(json.dumps(plan_to_dict(plan)))
        self.assertEqual((doc["family"], doc["kind"], doc["form"]), ("vessels", "cup", "teacup"))
        self.assertEqual(doc["variants"]["form"], "teacup")
        self.assertEqual(doc["handle"]["side"], "+x")
        self.assertEqual(doc["parts"], ["body", "handle", "saucer"])
        self.assertAlmostEqual(doc["rest_height"], doc["saucer"]["rest_height"])
        self.assertGreater(doc["capacity_ml"], 100)
        for key in ("height", "rim_diameter", "max_diameter", "resting_radius", "width"):
            self.assertGreater(doc["dimensions"][key], 0, key)
        tumbler = plan_to_dict(plan_vessel(VesselSpec(form="tumbler", seed=1)))
        self.assertIsNone(tumbler["handle"])
        self.assertIsNone(tumbler["saucer"])
        self.assertEqual(tumbler["parts"], ["body"])

    def test_pure_modules_import_without_blender(self):
        import subprocess
        code = ("import sys; import families.vessels.plan, families.vessels.spec, "
                "families.vessels.kinds, families.vessels.path; "
                "sys.exit('bpy' in sys.modules)")
        result = subprocess.run([sys.executable, "-c", code], cwd=ROOT)
        self.assertEqual(result.returncode, 0)

    def test_every_kind_declares_its_triangle_counts(self):
        parser = argparse.ArgumentParser()
        vessels.add_arguments(parser)
        for name, kind in KINDS.items():
            self.assertLess(0, kind.triangle_suggestion, name)
            self.assertLess(kind.triangle_suggestion, kind.triangle_ceiling, name)
            self.assertEqual(vessels.triangle_targets(parser.parse_args(["--kind", name])),
                             (kind.triangle_suggestion, kind.triangle_ceiling))
