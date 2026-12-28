"""Tests for the vases of the vessels family, without Blender: plans, meshes, sidecar and seed sweep.
Run with plain Python:

    make test-pure T=tests/pure_vessels_vase.py

What needs a built mesh is in tests/test_vessels_vase.py.
"""
import itertools
import json
import math
import sys
import time
import unittest
from dataclasses import replace

from core.mesh import Detail, dot, face_normal, signed_volume, triangles
from families.vessels.handle import opening as finger_room
from families.vessels.kinds import KINDS, SURFACES
from families.vessels.pot import PotPlan, plan_pot, pot_to_dict, pot_triangles
from families.vessels.pot_rules import TIPS, pot_problem, pot_size_ranges, ratios, tips_at
from families.vessels.pot_structure import pick_pot
from families.vessels.pots import WAVES, PotForm
from families.vessels.profile import Point, Profile
from families.vessels.spec import VesselSpec
from families.vessels.vases import VASE_MATERIALS, VASES
from tests.pure_vessels_planter import open_edges, plan_extreme
from tests.sweep import sweep_problems

SEEDS = 1200            # per form
OPTION_SEEDS = 60       # per form and forced option
EXTREME_SEEDS = 500     # per form, every size at one end of its range or the other
MESH_SEEDS = 40         # per form
WAVED_SEEDS = 150       # per form with flutes, ribs or grooves, for the triangles alone


def _spec(**kwargs) -> VesselSpec:
    return VesselSpec(kind="vase", **kwargs)


def _made(run: dict) -> PotPlan:
    run = dict(run)
    return (plan_extreme if run.pop("extreme", False) else plan_pot)(_spec(**run))


def _options(form: PotForm) -> list[dict]:
    """Every feature in every material that has it, with every handle."""
    return [{"material": m, "feature": f, "handle": h} for m in form.materials for f in form.features_in(m)
            for h in sorted(set(form.handles))]


def _problem(run: dict) -> str | None:
    """What is wrong with one plan of the sweep."""
    try:
        plan = _made(run)
    except ValueError as e:
        return f"does not plan: {e}"
    problem = pot_problem(plan)
    if problem:
        return str(problem)
    d, o, s, form = plan.dims, plan.opening, plan.section, VASES[plan.variants.form]
    for value, (lo, hi) in zip((d.width, d.depth, d.height), pot_size_ranges(plan)):
        if not lo <= value <= hi:
            return f"outside its size range: {value:.3f}, not {lo:.3f} to {hi:.3f}"
    if not form.height[0] - 1e-9 <= d.height <= form.height[1] + 1e-9:
        return f"it is {d.height:.3f} m tall"
    if not form.opening[0] - 1e-9 <= s.across <= form.opening[1] + 1e-9:
        return f"its mouth is {s.across:.3f} m wide"
    if not 0 < o.floor < 0.55 * o.height < o.height < d.height or o.width > d.width:
        return f"an opening that is not in the vase: {o}"
    if o.neck is not None and not (0.006 < o.neck < o.width and o.floor < o.neck_height < o.height):
        return f"a neck that is none: {o}"
    if (plan.handle is None) != (plan.variants.handle == "none"):
        return "a handle too many or too few"
    return None


def _mesh_problem(run: dict) -> str | None:
    """What is wrong with the mesh of one plan, and how it stands to the sidecar."""
    plan = _made(run)
    (part,) = plan.parts()
    mesh = part.mesh
    if open_edges(mesh):
        return f"{open_edges(mesh)} open edges"
    if signed_volume(mesh) <= 0:
        return "inside out"
    small = min(dot(n, n) for n in (face_normal(mesh, f) for f in mesh.faces)) ** 0.5 / 2
    if small < 1e-9:
        return f"a face of {small * 1e6:.6f} mm2"
    if [len(c) for c in mesh.uvs] != [len(f) for f in mesh.faces]:
        return "a face without its UVs"
    if set(mesh.roles) - set(plan.colors):
        return f"no colour for {set(mesh.roles) - set(plan.colors)}"
    size = [max(c) - min(c) for c in zip(*mesh.verts)]
    if abs(min(z for _, _, z in mesh.verts)) > 1e-9:
        return "it does not stand on the ground"
    for name, value, told in zip(("width", "depth", "height"), size, (plan.dims.width, plan.dims.depth, plan.dims.height)):
        within = 0.006 * told + (2 * plan.waves.depth if plan.waves else 0.0)      # chords, and a flute at the front
        if abs(value - told) > within:
            return f"its {name} is {value:.4f}, the sidecar says {told:.4f}"
    if pot_triangles(plan) > KINDS["vase"].triangle_ceiling:
        return f"{pot_triangles(plan)} triangles, over the ceiling"
    return None


def _body_triangles(plan: PotPlan) -> int:
    """Those of a vase without a handle, counted from its columns and rows: no mesh is made."""
    outline = plan.section.profile.outline
    return 2 * len(plan.footprint.stations(max(p.r for p in outline), waves=plan.waves)) * (len(outline) - 2)


def _too_many(run: dict) -> str | None:
    plan = _made(run)
    count, ceiling = _body_triangles(plan), KINDS["vase"].triangle_ceiling
    return f"{count} triangles, over the ceiling of {ceiling}" if count > ceiling else None


def _plain(outer: float, inner: float, height: float) -> Profile:
    """An upright pot of these radii."""
    return Profile(outer=(Point(0, 0), Point(outer, 0), Point(outer, height)),
                   inner=(Point(inner, height), Point(inner, 0.01), Point(0, 0.01)))


def _forced_differs(run: dict) -> str | None:
    """What changes in a plan where one of its own choices is forced."""
    plan = plan_pot(_spec(**run))
    v = plan.variants
    for forced in ({"material": v.material}, {"feature": v.feature}, {"handle": v.handle}):
        if replace(plan_pot(_spec(**run, **forced)), spec=plan.spec) != plan:
            return f"forcing {forced}"
    return None


class VaseTests(unittest.TestCase):
    def check(self, runs):
        start = time.time()
        found = sweep_problems(_problem, runs, chunk=64)
        self.assertFalse(found, f"{len(found)} of {len(runs)}: " + "\n".join(map(str, found[:8])))
        print(f"sweep: {len(runs)} plans in {time.time() - start:.1f} s", file=sys.stderr)

    def test_every_seed_plans_and_keeps_the_rules(self):
        """Seeds of every form, a few huge ones, and every option of every form."""
        runs = []
        for name, form in VASES.items():
            runs += [{"form": name, "seed": s} for s in [*range(SEEDS), 10 ** 9, 2 ** 31 - 1, 2 ** 40]]
            runs += [{"form": name, "seed": s, **o} for o in _options(form) for s in range(OPTION_SEEDS)]
        self.check(runs)

    def test_every_seed_keeps_them_with_its_sizes_at_an_end(self):
        """The same with each size at an end of its range."""
        runs = []
        for name, form in VASES.items():
            runs += [{"form": name, "seed": s, "extreme": True} for s in range(EXTREME_SEEDS)]
            runs += [{"form": name, "seed": s, "extreme": True, **o} for o in _options(form) for s in range(40)]
        runs += [{"form": "bellied", "feature": "bands", "seed": s, "extreme": True} for s in (201, 453)]
        runs += [{"form": "trumpet", "feature": "bands", "seed": s, "extreme": True} for s in (1026, 1213)]
        self.check(runs)

    def test_every_seed_builds_a_closed_mesh_of_the_size_it_says(self):
        runs = [{"form": f, "seed": s} for f in VASES for s in range(MESH_SEEDS)]
        runs += [{"form": f, "seed": s, "extreme": True, **o} for f, form in VASES.items() for o in _options(form) for s in range(4)]
        found = sweep_problems(_mesh_problem, runs, chunk=8)
        self.assertFalse(found, f"{len(found)} of {len(runs)}: " + "\n".join(map(str, found[:8])))

    def test_the_heaviest_options_stay_under_the_ceiling(self):
        """Flutes and ribs have many columns on every row, and grooves many rows: seeds that were over the
        ceiling, and each form that has them with its sizes as drawn and at their ends."""
        runs = [{"seed": s} for s in (13612, 39611, 22573, 46759)] + [{"form": "bellied", "feature": "ribs", "seed": 738}]
        for run in runs:
            plan = plan_pot(_spec(**run))
            self.assertEqual((plan.variants.form, plan.variants.footprint), ("bellied", "square"), run)
            self.assertEqual(_body_triangles(plan), pot_triangles(plan))
            self.assertLess(_body_triangles(plan), 45000, run)      # with room to spare
        runs += [{"form": f, "feature": w, "seed": s, "extreme": ends} for f, form in VASES.items() for w in (*WAVES, "grooves") if w in form.features
                 for s in range(WAVED_SEEDS) for ends in (False, True)]
        runs += [{"form": "cylinder", "feature": "grooves", "seed": s, "extreme": True} for s in (523, 645, 843)]
        found = sweep_problems(_too_many, runs, chunk=32)
        self.assertFalse(found, f"{len(found)} of {len(runs)}: " + "\n".join(map(str, found[:8])))
        rows = plan_pot(_spec(seed=13612))
        dense = replace(rows, footprint=replace(rows.footprint, shape="round"), waves=replace(rows.waves, count=60, across=6))
        self.assertGreater(_body_triangles(dense), KINDS["vase"].triangle_ceiling)      # the count sees too many

    def test_a_waved_vases_throat_is_as_fine_as_a_plain_ones(self):
        """Over its flutes or ribs, where it turns in and out again in a few millimetres: 401779 and 403326 had one row there."""
        for seed in (401779, 403326):
            plan = plan_pot(_spec(seed=seed))
            made = [(p.r, p.z) for p in plan.section.profile.outline[:plan.section.profile.top] if plan.waves.high < p.z < plan.section.rim_z]
            ways = [math.atan2(b[1] - a[1], b[0] - a[0]) for a, b in zip(made, made[1:])]
            self.assertLess(max(abs(b - a) for a, b in zip(ways, ways[1:])), 0.8, seed)

    def test_every_ratio_is_of_what_is_made(self):
        """Seeds whose foot was too narrow for the widest that was made, then each ratio broken by hand."""
        for run in ({"form": "footed", "seed": 18}, {"form": "trumpet", "seed": 183}, {"form": "cylinder", "seed": 276}):
            self.assertIsNone(pot_problem(plan_pot(_spec(**run))), run)
        for form in VASES:
            plan = plan_pot(_spec(form=form, seed=1))
            d = plan.dims
            widest = max(max(x, y) for x, y, _ in replace(plan, handle=None, waves=None).mesh().verts)
            told = ratios(plan)
            self.assertEqual(set(told), {"height / widest", "mouth / widest", "foot / widest"})
            if plan.footprint.shape == "round":
                self.assertAlmostEqual(told["foot / widest"], d.base_width / 2 / widest, delta=0.003)

            narrow = replace(plan, section=replace(plan.section, profile=_plain(d.max_width / 2, 0.04 * d.max_width, d.pot_height)))
            broken = {"height / widest": replace(plan, dims=replace(d, pot_height=0.4 * d.pot_height)),
                      "foot / widest": replace(plan, dims=replace(d, base_width=0.3 * d.base_width)), "mouth / widest": narrow}
            for name, vase in broken.items():
                self.assertIn(f"out of proportion: {name} is", str(pot_problem(vase)), form)
        # a rim that stands out past what was drawn makes every share less
        trumpet = plan_pot(_spec(form="trumpet", seed=183))
        wide = _plain(0.8 * trumpet.dims.max_width, 0.7 * trumpet.dims.max_width, trumpet.dims.pot_height)
        self.assertLess(ratios(replace(trumpet, section=replace(trumpet.section, profile=wide)))["foot / widest"], 0.44)

    def test_a_neck_widens_again_below(self):
        """An inside that only tapers to its base has none, like `footed` 139's; a wrong one is flagged."""
        self.assertIsNone(plan_pot(_spec(form="footed", seed=139)).opening.neck)
        found = {form: [plan_pot(_spec(form=form, seed=s)) for s in range(40)] for form in VASES}
        self.assertTrue(all(p.opening.neck is None for p in found["cylinder"] if p.variants.wall in ("straight", "leaning")))
        self.assertTrue(all(p.opening.neck for p in found["bottle"] if p.variants.wall in ("flask", "mallet", "pear")))
        for plan in (p for plans in found.values() for p in plans if p.opening.neck):
            inside, up = plan.section.profile.inside, plan.rest_height + plan.lift
            self.assertGreater(inside.widest(plan.section.floor_z, plan.opening.neck_height - up), plan.opening.neck / 2 + 0.0004)
        bare = next(p for p in found["footed"] if p.opening.neck is None and p.opening.width > 0.05)
        s = bare.section
        low = s.floor_z + 0.012
        told = replace(bare.opening, neck=2 * s.profile.inside.narrowest(low), neck_height=bare.rest_height + bare.lift + low)
        self.assertIn("does not widen under it", str(pot_problem(replace(bare, opening=told))))

    def test_every_choice_is_reached(self):
        seen = [pick_pot(_spec(form=f, seed=s)) for f in VASES for s in range(400)]
        for field in ("shapes", "under", "rims", "footprints", "materials", "handles"):
            wanted = {(f, x) for f, form in VASES.items() for x in getattr(form, field)}
            name = {"shapes": "wall", "under": "foot", "rims": "rim", "footprints": "footprint", "materials": "material",
                    "handles": "handle"}[field]
            self.assertEqual({(v.form, getattr(v, name)) for v in seen}, wanted, field)

    def test_the_rules_catch_what_they_are_for(self):
        """Each rule fails on a plan broken in its own way, and names the part."""
        vase, jug = plan_pot(_spec(form="trumpet", seed=3)), plan_pot(_spec(form="jug", seed=1))
        bottle = plan_pot(_spec(form="bottle", seed=3))
        for plan in (vase, jug, bottle):
            self.assertIsNone(pot_problem(plan))
        far = replace(jug.handle, path=tuple((x + 0.004, z) for x, z in jug.handle.path))
        grown = replace(bottle.section, base_radius=0.02 * bottle.section.height)
        for broken, part, words in (
                (replace(vase, dims=replace(vase.dims, pot_height=2 * vase.dims.pot_height)), "body", "out of proportion"),
                (replace(vase, section=replace(vase.section, base_z=-0.04)), "body", "not hollow down to its base"),
                (replace(bottle, section=grown), "body", "tips over"),
                (replace(jug, handle=far), "handle", "floats off the body"),
                (replace(bottle, opening=replace(bottle.opening, neck=None)), "opening", "not what is made"),
                (replace(bottle, opening=replace(bottle.opening, width=1.1 * bottle.opening.width)), "opening", "not what is made"),
                (replace(bottle, opening=replace(bottle.opening, floor=bottle.opening.floor + 0.002)), "opening", "not what is made")):
            found = pot_problem(broken)
            self.assertIsNotNone(found, words)
            self.assertEqual(found.part, part)
            self.assertIn(words, found.rule)

    def test_how_far_a_vase_leans_before_it_falls(self):
        """The profile's own sum against the centre of mass of the made mesh, the handle with it."""
        for form in VASES:
            for seed in range(6):
                plan = plan_pot(_spec(form=form, seed=seed, feature="none"))
                mesh, mass, at = plan.mesh(), 0.0, [0.0, 0.0, 0.0]
                for a, b, c in ((f[0], f[k], f[k + 1]) for f in mesh.faces for k in range(1, len(f) - 1)):
                    p, q, r = (mesh.verts[i] for i in (a, b, c))
                    six = (p[0] * (q[1] * r[2] - q[2] * r[1]) - p[1] * (q[0] * r[2] - q[2] * r[0]) + p[2] * (q[0] * r[1] - q[1] * r[0]))
                    mass += six
                    for k in range(3):
                        at[k] += six * (p[k] + q[k] + r[k]) / 4
                made = math.degrees(math.atan2(plan.section.base_radius - at[0] / mass, at[2] / mass))
                self.assertAlmostEqual(made, tips_at(plan), delta=0.4, msg=(form, seed))
                self.assertGreater(tips_at(plan), TIPS)
                self.assertGreater(tips_at(plan, water=0.67), TIPS)

    def test_the_inside_of_a_vase_goes_down_to_a_base_as_thick_as_its_material_says(self):
        for form, row in VASES.items():
            for material in row.materials:
                for seed in range(8):
                    s = plan_pot(_spec(form=form, material=material, seed=seed)).section
                    lo, hi = VASE_MATERIALS[material].base
                    self.assertTrue(lo - 1e-9 <= s.profile.outline[-1].z - s.base_z <= hi + 1e-9, (form, material, seed))
        self.assertGreater(VASE_MATERIALS["glass"].base[0], max(m.base[1] for k, m in VASE_MATERIALS.items() if k != "glass") - 1e-9)

    def test_the_mouth_and_the_neck_are_what_the_mesh_has(self):
        """Measured on the points of the made mesh, which know nothing of the plan's opening."""
        for form in VASES:
            for seed in range(12):
                plan = plan_pot(_spec(form=form, seed=seed))
                o, across = plan.opening, {}
                body = replace(plan, handle=None).mesh()
                rings = (len(body.verts) - 2) // (len(plan.section.profile.outline) - 2)
                for k in range(plan.section.profile.top, len(plan.section.profile.outline) - 1):
                    ring = body.verts[1 + (k - 1) * rings:1 + k * rings]
                    across[ring[0][2]] = 2 * max(y for _, y, _ in ring)
                deep = sorted((z, w) for z, w in across.items() if z <= o.height)
                necks = [w for k, (_, w) in enumerate(deep) if w < max([0.0, *(b for _, b in deep[:k])]) - 0.0015]
                self.assertGreaterEqual(min(necks, default=o.width) + 0.0015, o.neck or o.width, (form, seed))
                if o.neck:
                    self.assertLess(o.neck, o.width)
        self.assertTrue(all(plan_pot(_spec(form="bottle", seed=s, feature="none")).opening.neck for s in range(20)
                            if pick_pot(_spec(form="bottle", seed=s)).wall == "pear"))

    def test_a_handle_leaves_room_for_the_fingers_and_stands_on_the_wall(self):
        for seed in range(60):
            plan = plan_pot(_spec(form="jug", seed=seed))
            h = plan.handle
            self.assertGreaterEqual(finger_room(h), VASES["jug"].grip.room)
            for x, z in (h.path[0], h.path[-1]):
                self.assertAlmostEqual(x, plan.section.profile.outside.widest(z), delta=8e-4, msg=seed)
            self.assertGreater(h.top_z, plan.section.height * 0.6)

    def test_a_dipped_jug_changes_colour_under_its_handle(self):
        """Seed 103 of the kind, whose dip ended in the joint, and others."""
        jugs = [plan_pot(_spec(seed=103)), *(plan_pot(_spec(form="jug", seed=s)) for s in range(60))]
        self.assertEqual(jugs[0].variants.colors, "dipped")
        for plan in jugs:
            self.assertLessEqual(plan.section.dip_z, plan.handle.joints()[1][0] + 1e-9)

    def test_a_bad_row_is_refused(self):
        with self.assertRaisesRegex(ValueError, "a grip go together"):
            replace(VASES["bottle"], handles=("ear",))
        with self.assertRaisesRegex(ValueError, "joined to a round pot"):
            replace(VASES["jug"], footprints=("square",))
        for waved in WAVES:
            with self.assertRaisesRegex(ValueError, "without flutes or ribs"):
                replace(VASES["jug"], features={"none": 1, waved: 1})
        with self.assertRaisesRegex(ValueError, "unknown materials"):
            replace(VASES["jug"], materials={"terracotta": 1})

    def test_every_combination_of_options_plans_or_is_refused(self):
        """No combination passes the spec and then cannot be made."""
        features, made = sorted({f for form in VASES.values() for f in form.features}), 0
        for form, material, feature, handle in itertools.product((None, *VASES), (None, *VASE_MATERIALS), (None, *features),
                                                                 (None, "none", "ear", "d", "loop")):
            options = {"form": form, "material": material, "feature": feature, "handle": handle}
            try:
                specs = [_spec(seed=s, **options) for s in range(2)]
            except ValueError:
                continue
            for spec in specs:
                plan = plan_pot(spec)
                self.assertIsNone(pot_problem(plan), options)
                for name, wanted in options.items():
                    self.assertIn(wanted, (None, getattr(plan.variants, name)), options)
                made += 1
        self.assertGreater(made, 500)
        for kwargs in ({"form": "bottle", "handle": "ear"}, {"saucer": True}, {"material": "terracotta"}, {"form": "tub"},
                       {"form": "jug", "feature": "ribs"}):
            with self.assertRaises(ValueError, msg=kwargs):
                _spec(**kwargs)

    def test_forcing_what_the_seed_picked_changes_nothing(self):
        self.assertFalse(sweep_problems(_forced_differs, [{"form": f, "seed": s} for f in VASES for s in range(30)]))

    def test_plan_is_deterministic_and_color_seed_changes_colours_only(self):
        for seed in range(30):
            a, b = plan_pot(_spec(seed=seed)), plan_pot(_spec(seed=seed, color_seed=seed + 1000))
            self.assertEqual(a, plan_pot(_spec(seed=seed)))
            self.assertEqual(replace(a, spec=b.spec, colors={}, variants=replace(a.variants, colors="")),
                             replace(b, colors={}, variants=replace(b.variants, colors="")))

    def test_a_coarser_mesh_is_the_same_vase(self):
        for form, feature in (("bottle", "ribs"), ("cylinder", "flutes"), ("jug", "none"), ("footed", "none")):
            plan = plan_pot(_spec(form=form, seed=2, feature=feature))
            full, half = plan.mesh(), plan.mesh(Detail(0.5))
            self.assertLess(triangles(half), triangles(full))
            self.assertEqual(open_edges(half), 0, form)
            self.assertAlmostEqual(signed_volume(half) / signed_volume(full), 1.0, delta=0.05)

    def test_variety_is_structural(self):
        def structure(v):
            return replace(v, colors="", material="")
        vases = {structure(pick_pot(_spec(seed=s))) for s in range(48)}
        self.assertGreaterEqual(len(vases), 44)
        self.assertEqual({v.form for v in vases}, set(VASES))
        for form in VASES:
            one = {structure(pick_pot(_spec(form=form, seed=s))) for s in range(24)}
            self.assertGreaterEqual(len(one), 9, form)

    def test_sidecar(self):
        for seed in range(60):
            plan = plan_pot(_spec(seed=seed))
            doc = json.loads(json.dumps(pot_to_dict(plan)))
            self.assertEqual((doc["family"], doc["kind"], doc["variants"]["form"]), ("vessels", "vase", doc["form"]))
            o = doc["opening"]
            self.assertEqual(set(o), {"shape", "width", "depth", "height", "floor", "neck", "neck_height"})
            self.assertEqual(o["neck"] is None, o["neck_height"] is None)
            self.assertLess(doc["dimensions"]["height"] - o["height"], 0.01)
            self.assertEqual(doc["parts"], ["body"] + ["handle"] * bool(doc["handle"]))
            self.assertEqual(bool(doc["handle"]), doc["form"] == "jug")
            self.assertIn(doc["material"], SURFACES)
            self.assertTrue(all(math.isfinite(x) and x > 0 for x in doc["dimensions"].values()))


if __name__ == "__main__":
    unittest.main()
