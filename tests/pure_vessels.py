"""Tests for the vessels family, without Blender: its plans, sidecar and seed sweep. Run
with the system's Python:

    make test-pure T=tests/pure_vessels.py

What needs a built mesh is in tests/test_vessels.py.
"""
import argparse
import json
import math
import os
import sys
import time
import unittest
from dataclasses import replace

from families import vessels
from families.vessels import plan as plan_module
from families.vessels.kinds import FORMS, KINDS, MATERIALS, Form
from families.vessels.plan import (SAUCER_CLEARANCE, clearance, pick_variants, plan_to_dict,
                                   plan_vessel, radius_at, surface_height)
from families.vessels.spec import VesselSpec

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SEEDS = range(40)
OVERRIDE_SEEDS = 100        # per form and forced option, in the sweep


def _meets(plan) -> str | None:
    """What part of the plan meets another, or lies below the ground, or None."""
    form = FORMS[plan.variants.form]
    if not form.capacity[0] <= plan.capacity_ml <= form.capacity[1]:
        return f"capacity {plan.capacity_ml:.0f} ml outside {form.capacity}"
    outline = plan.profile.outline
    if min(p.z for p in outline) < -1e-12:
        return "below the ground"
    top = max(range(len(outline)), key=lambda i: (outline[i].z, -i))
    if plan.saucer:
        if min(p.z for p in plan.saucer.profile.outline) < -1e-12:
            return "saucer below the ground"
        for p in outline[1:top]:
            if plan.rest_height + p.z < surface_height(plan.saucer.profile, p.r) - 1e-6:
                return f"cup meets the saucer at r={p.r:.4f}"
    h = plan.handle
    if h:
        if plan.saucer and clearance(h, plan.saucer) < SAUCER_CLEARANCE - 1e-9:
            return f"handle {clearance(h, plan.saucer) * 1000:.2f} mm from the saucer"
        a = h.section[0] / 2
        if plan.rest_height + min(z for _, z in h.path) - a * 1.3 < 0:
            return "handle below the ground"
        outer = [(p.r, p.z) for p in outline[1:top + 1]]
        for x, z in h.path:
            if min(abs(z - h.top_z), abs(z - h.bottom_z)) < 3 * a:
                continue        # where it joins the wall
            if outer[0][1] <= z <= outer[-1][1] and x - a < radius_at(outer, z) - 1e-4:
                return f"handle meets the body at z={z:.4f}"
    return None


def handled() -> list[tuple[str, str]]:
    """Every (form, handle shape) a form takes."""
    return [(f, h) for f, form in FORMS.items() for h in sorted(set(form.handles)) if h != "none"]


class PlanTests(unittest.TestCase):
    def test_every_seed_plans_and_no_part_meets_another(self):
        """The sweep: seeds 0-1999 of every form at the default spec, OVERRIDE_SEEDS of
        every form with each material, handle and saucer forced, and a few huge seeds.
        Each plans without raising, holds its capacity, stays at z >= 0, and no part
        meets another: the handle clears the saucer and the body, the cup clears the
        saucer's dish. A seed that cannot plan is a range to fix, never one to skip."""
        start = time.time()
        count = 0
        for name, form in FORMS.items():
            overrides = ([{"material": m} for m in form.materials]
                         + [{"handle": h} for h in sorted(set(form.handles))]
                         + ([{"saucer": True}, {"saucer": False}] if form.saucer else []))
            runs = [({}, seed) for seed in [*range(2000), 10 ** 9, 2 ** 31 - 1]]
            runs += [(o, seed) for o in overrides for seed in range(OVERRIDE_SEEDS)]
            for kwargs, seed in runs:
                spec = VesselSpec(form=name, seed=seed, **kwargs)
                try:
                    plan = plan_vessel(spec)
                except ValueError as e:
                    self.fail(f"{spec} does not plan: {e}")
                self.assertEqual(_meets(plan), None, spec)
                count += 1
        print(f"sweep: {count} plans in {time.time() - start:.1f} s", file=sys.stderr)

    def test_forcing_what_the_seed_picked_changes_nothing(self):
        """Each part draws from its own stream: forcing the material, handle or saucer
        the seed would have picked gives the identical plan."""
        for name in FORMS:
            for seed in SEEDS:
                plan = plan_vessel(VesselSpec(form=name, seed=seed))
                v = plan.variants
                for kwargs in ({"material": v.material}, {"handle": v.handle},
                               {"saucer": v.saucer}):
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
            plan = plan_vessel(VesselSpec(form="tumbler", seed=seed))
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
        self.assertIsInstance(replace(mug, materials={"metal": (1.0, (0.0008, 0.001))}), Form)

    def test_spec_refuses_what_a_form_does_not_take(self):
        for kwargs in ({"kind": "vase"}, {"seed": -1}, {"form": "bowl"},
                       {"form": "tumbler", "handle": "ear"}, {"form": "mug", "saucer": True},
                       {"form": "teacup", "material": "glass"}, {"material": "stone"},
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
            return (v.form, v.wall, v.foot, v.rim, v.handle, v.saucer, v.stem)
        cups = {structure(pick_variants(VesselSpec(seed=s))) for s in range(24)}
        self.assertGreaterEqual(len(cups), 18, cups)
        self.assertGreaterEqual(len({v[0] for v in cups}), 5)
        for form in FORMS:
            one = {structure(pick_variants(VesselSpec(form=form, seed=s))) for s in range(24)}
            self.assertGreaterEqual(len(one), 5 if form != "tumbler" else 3, (form, one))

    def test_handle_is_on_plus_x(self):
        for form, shape in handled():
            for seed in range(12):
                plan = plan_vessel(VesselSpec(form=form, seed=seed, handle=shape))
                h = plan.handle
                self.assertTrue(all(x > 0 for x, _ in h.path), (form, shape, seed))
                self.assertTrue(all(abs(y) <= h.section[1] for _, y, _ in h.mesh().verts))
                self.assertLess(h.top_z, plan.dims.height)

    def test_each_stream_serves_one_concern(self):
        """No two draws of different concerns open the same (seed, name) stream: every
        name `_stream` is opened with while planning a cup comes from one place."""
        opened = {}
        real = plan_module._stream

        def spy(spec, concern, seed=None):
            where = sys._getframe(1).f_code.co_name
            opened.setdefault(concern, set()).add(where)
            return real(spec, concern, seed)

        plan_module._stream = spy
        try:
            for name in FORMS:
                for seed in range(20):
                    plan_vessel(VesselSpec(form=name, seed=seed))
        finally:
            plan_module._stream = real
        shared = {c: w for c, w in opened.items() if len(w) > 1}
        self.assertEqual(shared, {}, "give each concern a stream name of its own")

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
                    a = plan.handle.section[0] / 2 \
                        / (max(form.handle_scale, 0.62) * mat.handle_section)
                    thirds.add(min(int((a - 0.004) / 0.0004), 2))
                self.assertEqual(thirds, {0, 1, 2}, (name, shape))

    def test_a_rounded_bottom_is_not_read_as_capped(self):
        """A teacup ear handle that clears the saucer at full size keeps that size."""
        plan = plan_vessel(VesselSpec(form="teacup", seed=2112, handle="ear", saucer=True))
        self.assertAlmostEqual(plan.handle.section[0], 0.00706, places=5)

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
                "families.vessels.kinds, families.vessels.tube; "
                "sys.exit('bpy' in sys.modules)")
        result = subprocess.run(["python3", "-c", code], cwd=ROOT)
        self.assertEqual(result.returncode, 0)

    def test_every_kind_declares_its_triangle_counts(self):
        parser = argparse.ArgumentParser()
        vessels.add_arguments(parser)
        for name, kind in KINDS.items():
            self.assertLess(0, kind.triangle_suggestion, name)
            self.assertLess(kind.triangle_suggestion, kind.triangle_ceiling, name)
            self.assertEqual(vessels.triangle_targets(parser.parse_args(["--kind", name])),
                             (kind.triangle_suggestion, kind.triangle_ceiling))
