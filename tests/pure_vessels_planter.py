"""Tests for the planters of the vessels family, without Blender: plans, meshes, sidecar and seed
sweep. Run with plain Python:

    make test-pure T=tests/pure_vessels_planter.py

What needs a built mesh is in tests/test_vessels_planter.py.
"""
import json
import math
import sys
import time
import unittest
from dataclasses import replace
from unittest import mock

from core.mesh import Detail, dot, face_normal, signed_volume, triangles
from core.streams import Stream
from families.vessels.footprint import Footprint
from families.vessels.kinds import KINDS, SURFACES
from families.vessels.pot import PotPlan, plan_pot, pot_to_dict, pot_triangles
from families.vessels.pot_rules import DEEP, pot_problem, pot_size_ranges, ratios
from families.vessels.pot_structure import pick_pot
from families.vessels.pots import CLADDING, PLANTERS, POT_MATERIALS, SHAPES, UNDER, PotForm
from families.vessels.section import radius_at
from families.vessels.spec import VesselSpec
from tests.sweep import sweep_problems

OPTION_SEEDS = 150      # per form and forced option, in the sweep
EXTREME_SEEDS = 700     # per form, every size at one end of its range or the other
MESH_SEEDS = 40         # per form


def _spec(**kwargs) -> VesselSpec:
    return VesselSpec(kind="planter", **kwargs)


def _plan_extreme(spec: VesselSpec) -> PotPlan:
    """The plan of `spec` with every size at the least or the most it can be; its choices stay."""
    share, pick, chance = Stream.share, Stream.pick, Stream.chance

    def chosen(real):
        def choose(stream, *args):
            with mock.patch.object(Stream, "share", share):
                return real(stream, *args)
        return choose
    with (mock.patch.object(Stream, "share", lambda stream: 0.0 if share(stream) < 0.5 else 1.0 - 1e-9),
          mock.patch.object(Stream, "pick", chosen(pick)), mock.patch.object(Stream, "chance", chosen(chance))):
        return plan_pot(spec)


def _made(run: dict) -> PotPlan:
    run = dict(run)
    return (_plan_extreme if run.pop("extreme", False) else plan_pot)(_spec(**run))


def _problem(run: dict) -> str | None:
    """What is wrong with one plan of the sweep."""
    try:
        plan = _made(run)
    except ValueError as e:
        return f"does not plan: {e}"
    problem = pot_problem(plan)
    if problem:
        return str(problem)
    d, o, s = plan.dims, plan.opening, plan.section
    for value, (lo, hi) in zip((d.width, d.depth, d.height), pot_size_ranges(plan)):
        if not lo <= value <= hi:
            return f"outside its size range: {value:.3f}, not {lo:.3f} to {hi:.3f}"
    lo, hi = PLANTERS[plan.variants.form].opening
    if not lo - 1e-9 <= s.across + 2 * s.longer <= hi + 1e-9:
        return f"its opening is {s.across + 2 * s.longer:.3f} m wide"
    if not 0 < o.floor < o.height < d.height or not 0 < o.depth <= o.width + 1e-9 or o.width > d.width:
        return f"an opening that is not in the pot: {o}"
    if o.height - o.floor < DEEP:
        return f"its inside is {o.height - o.floor:.3f} m deep under the soil"
    return None


def _open_edges(mesh) -> int:
    runs = [e for f in mesh.faces for e in zip(f, (*f[1:], f[0]))]
    once = set(runs)
    return len(runs) - len(once) + sum((b, a) not in once for a, b in once)


def _mesh_problem(run: dict) -> str | None:
    """What is wrong with the meshes of one plan, and how they stand to each other and the sidecar."""
    plan = _made(run)
    parts = plan.parts()
    points = [(x, y, z + part.z) for part in parts for x, y, z in part.mesh.verts]
    for part in parts:
        mesh = part.mesh
        if _open_edges(mesh):
            return f"{part.name}: {_open_edges(mesh)} open edges"
        if signed_volume(mesh) <= 0:
            return f"{part.name}: inside out"
        small = min(dot(n, n) for n in (face_normal(mesh, f) for f in mesh.faces)) ** 0.5 / 2
        if small < 1e-9:
            return f"{part.name}: a face of {small * 1e6:.6f} mm2"
        if [len(c) for c in mesh.uvs] != [len(f) for f in mesh.faces]:
            return f"{part.name}: a face without its UVs"
        if set(mesh.roles) - set(plan.colors):
            return f"{part.name}: no colour for {set(mesh.roles) - set(plan.colors)}"
    if abs(min(z for _, _, z in points)) > 1e-9:
        return f"it stands at z = {min(z for _, _, z in points):.5f}"
    size = [max(c) - min(c) for c in zip(*points)]
    for name, value, told in zip(("width", "depth", "height"), size, (plan.dims.width, plan.dims.depth, plan.dims.height)):
        within = 0.004 * told + (2 * plan.waves.depth if plan.waves else 0.0)      # chords, and a flute at the front
        if abs(value - told) > within:
            return f"its {name} is {value:.4f}, the sidecar says {told:.4f}"
    if pot_triangles(plan) > KINDS["planter"].triangle_ceiling:
        return f"{pot_triangles(plan)} triangles, over the ceiling"
    return None


def _forced_differs(run: dict) -> str | None:
    """What changes in a plan where one of its own choices is forced."""
    plan = plan_pot(_spec(**run))
    v = plan.variants
    for forced in ({"material": v.material}, {"feature": v.feature}, {"saucer": v.saucer}):
        if replace(plan_pot(_spec(**run, **forced)), spec=plan.spec) != plan:
            return f"forcing {forced}"
    return None


def _options(form: PotForm) -> list[dict]:
    """Every option that a form takes, and every feature in every material that has it."""
    return ([{"material": m, "feature": f} for m in form.materials for f in form.features_in(m)]
            + [{"material": m, "saucer": s} for m in form.materials if form.saucer_in(m) for s in (True, False)])


class PlanterTests(unittest.TestCase):
    def test_every_seed_plans_and_keeps_the_rules(self):
        """Seeds 0-1999 of every form, every option of every form over OPTION_SEEDS, a few huge
        seeds, and EXTREME_SEEDS of every form and every option with each size at an end of its range."""
        start, runs = time.time(), []
        for name, form in PLANTERS.items():
            runs += [{"form": name, "seed": s} for s in [*range(2000), 10 ** 9, 2 ** 31 - 1, 2 ** 40]]
            runs += [{"form": name, "seed": s, **o} for o in _options(form) for s in range(OPTION_SEEDS)]
            runs += [{"form": name, "seed": s, "extreme": True} for s in range(EXTREME_SEEDS)]
            runs += [{"form": name, "seed": s, "extreme": True, **o} for o in _options(form) for s in range(40)]
        found = sweep_problems(_problem, runs, chunk=64)
        self.assertFalse(found, f"{len(found)} of {len(runs)}: " + "\n".join(map(str, found[:8])))
        print(f"sweep: {len(runs)} plans in {time.time() - start:.1f} s", file=sys.stderr)

    def test_every_seed_builds_closed_meshes_of_the_size_it_says(self):
        runs = [{"form": f, "seed": s} for f in PLANTERS for s in range(MESH_SEEDS)]
        runs += [{"form": f, "seed": s, "extreme": True, **o} for f, form in PLANTERS.items() for o in _options(form)
                 for s in range(5)]
        found = sweep_problems(_mesh_problem, runs, chunk=8)
        self.assertFalse(found, f"{len(found)} of {len(runs)}: " + "\n".join(map(str, found[:8])))

    def test_every_choice_is_reached(self):
        seen = [pick_pot(_spec(form=f, seed=s)) for f in PLANTERS for s in range(400)]
        for field, choices in (("wall", SHAPES), ("foot", UNDER), ("material", POT_MATERIALS)):
            self.assertEqual({getattr(v, field) for v in seen}, set(choices))
        self.assertEqual({v.footprint for v in seen}, {"round", "hexagon", "octagon", "square", "long"})
        self.assertEqual({v.posts for v in seen}, {None, "ball", "pyramid", "flat"})

    def test_the_rules_catch_what_they_are_for(self):
        """Each rule fails on a plan broken in its own way, and names the part."""
        def first(form, wanted, **kwargs):
            plan = next(p for p in (plan_pot(_spec(form=form, seed=s, **kwargs)) for s in range(300)) if wanted(p.variants))
            self.assertIsNone(pot_problem(plan))
            return plan
        pot = first("classic", lambda v: v.saucer, saucer=True)
        fluted = first("cylinder", lambda v: v.wall == "straight", feature="flutes")
        legs, cross = (first("bowl", lambda v, foot=foot: v.foot == foot) for foot in ("legs", "stand"))

        def under(plan, **kwargs):
            return replace(plan, stand=replace(plan.stand, **kwargs))
        for broken, part, words in (
                (replace(pot, dims=replace(pot.dims, pot_height=2 * pot.dims.pot_height)), "body", "out of proportion"),
                (replace(pot, dims=replace(pot.dims, base_width=0.2 * pot.dims.base_width)), "body", "out of proportion"),
                (replace(pot, section=replace(pot.section, soil_z=pot.section.floor_z + 0.02)), "body", "too near the soil"),
                (replace(fluted, waves=replace(fluted.waves, depth=0.9 * fluted.section.wall_thickness)), "body", "cut too thin"),
                (replace(pot, rest_height=pot.rest_height + 0.01), "body", "does not stand on the saucer"),
                (replace(legs, rest_height=0.0), "body", "does not stand on its stand"),
                (under(legs, reach=0.1 * legs.stand.reach), "stand", "too narrow"),
                (under(legs, thick=3 * legs.stand.thick), "stand", "not under the pot"),
                (under(cross, thick=2 * cross.stand.thick), "stand", "goes into the pot")):
            found = pot_problem(broken)
            self.assertIsNotNone(found, words)
            self.assertEqual(found.part, part)
            self.assertIn(words, found.rule)

    def test_a_pot_too_wide_for_its_saucer_is_flagged(self):
        plan = plan_pot(_spec(form="classic", seed=3, saucer=True))
        dish = plan.saucer.profile
        near = replace(dish, inner=tuple(replace(p, r=0.8 * p.r) for p in dish.inner))
        found = pot_problem(replace(plan, saucer=replace(plan.saucer, profile=near)))
        self.assertIn("goes into the saucer", str(found))

    def test_the_mesh_check_flags_an_open_one(self):
        mesh = plan_pot(_spec(form="tub", seed=3)).mesh()
        self.assertEqual(_open_edges(mesh), 0)
        self.assertGreater(_open_edges(replace(mesh, faces=mesh.faces[1:])), 0)

    def test_the_opening_is_the_inside_at_the_soil(self):
        """Measured on the made mesh: between the soil's height and the floor stands the inner wall."""
        for form in PLANTERS:
            for seed in range(12):
                plan = plan_pot(_spec(form=form, seed=seed))
                o, s = plan.opening, plan.section
                inside = [(p.r, p.z) for p in s.profile.outline[s.profile.top:]][::-1]
                r = radius_at(inside, s.soil_z)
                self.assertAlmostEqual(o.depth, 2 * plan.footprint.reach(r)[1])
                self.assertAlmostEqual(o.width - o.depth, 2 * (plan.footprint.reach(r)[0] - plan.footprint.reach(r)[1]))
                self.assertEqual(o.shape, {"tub": "square", "trough": "long"}.get(form, "round"))
                floor = [z + plan.rest_height for x, y, z in plan.mesh().verts if x == y == 0.0]
                self.assertTrue(any(abs(z - o.floor) < 1e-9 for z in floor), (form, seed))

    def test_square_corners_are_round_and_ends_stand_farther(self):
        long = Footprint("long", longer=0.3, corner=0.02)
        spots = [long.place(s, 0.1) for s in long.stations(0.1)]
        self.assertAlmostEqual(max(x for x, _ in spots), 0.4)
        self.assertAlmostEqual(max(y for _, y in spots), 0.1)
        self.assertFalse([p for p in spots if p[0] > 0.399 and p[1] > 0.099])

    def test_flutes_are_as_wide_along_the_front_as_at_the_ends(self):
        for seed in range(20):
            plan = plan_pot(_spec(form="trough", feature="flutes", seed=seed))
            r = plan.section.wall_radius
            spots = [plan.footprint.place(s, r) for s in plan.footprint.stations(r, waves=plan.waves) if s.hard]
            front, end = ([p for p in spots if abs(p[k] - side) < 1e-9] for k, side in ((1, -r), (0, r + plan.section.longer)))
            pitches = [abs(a[k] - b[k]) for run, k in ((front, 0), (end, 1)) for a, b in zip(run, run[1:])]
            self.assertLess(max(pitches) / min(pitches), 1.6, seed)

    def test_joinery_is_wood_alone(self):
        for form in PLANTERS.values():
            for material in form.materials:
                self.assertEqual(bool(set(form.features_in(material)) & set(CLADDING)), material == "wood")
        with self.assertRaisesRegex(ValueError, "takes no 'boards'"):
            _spec(form="tub", material="concrete", feature="boards")

    def test_a_bad_row_is_refused(self):
        with self.assertRaisesRegex(ValueError, "unknown rims"):
            replace(PLANTERS["classic"], rims=("frilly",))
        with self.assertRaisesRegex(ValueError, "none of its rims"):
            replace(PLANTERS["tub"], rims=("rolled",))
        with self.assertRaisesRegex(ValueError, "none of its features"):
            replace(PLANTERS["tub"], features={"boards": 1})

    def test_spec_refuses_what_a_form_does_not_take(self):
        for kwargs in ({"form": "mug"}, {"form": "urn", "saucer": True}, {"form": "classic", "material": "wood"},
                       {"form": "trough", "material": "wood", "saucer": True}, {"feature": "facets"}, {"handle": "ear"},
                       {"material": "glass"}):
            with self.assertRaises(ValueError, msg=kwargs):
                _spec(**kwargs)
        with self.assertRaises(ValueError):
            VesselSpec(kind="cup", material="terracotta")
        self.assertTrue(pick_pot(_spec(form="trough", saucer=True)).saucer)

    def test_forcing_what_the_seed_picked_changes_nothing(self):
        self.assertFalse(sweep_problems(_forced_differs, [{"form": f, "seed": s} for f in PLANTERS for s in range(40)]))

    def test_plan_is_deterministic(self):
        self.assertEqual(plan_pot(_spec(seed=7)), plan_pot(_spec(seed=7)))

    def test_color_seed_changes_colours_only(self):
        for seed in range(30):
            a, b = plan_pot(_spec(seed=seed)), plan_pot(_spec(seed=seed, color_seed=seed + 1000))
            self.assertEqual(replace(a, spec=b.spec, colors={}, variants=replace(a.variants, colors="")),
                             replace(b, colors={}, variants=replace(b.variants, colors="")))

    def test_a_coarser_mesh_is_the_same_pot(self):
        for form, feature in (("classic", "flutes"), ("tub", "ribs"), ("trough", "none"), ("urn", "none")):
            plan = plan_pot(_spec(form=form, seed=2, feature=feature))
            full, half = plan.mesh(), plan.mesh(Detail(0.5))
            self.assertLess(triangles(half), triangles(full))
            self.assertEqual(_open_edges(half), 0, form)
            self.assertAlmostEqual(signed_volume(half) / signed_volume(full), 1.0, delta=0.05)

    def test_variety_is_structural(self):
        def structure(v):
            return replace(v, colors="", material="", stand=None)
        pots = {structure(pick_pot(_spec(seed=s))) for s in range(48)}
        self.assertGreaterEqual(len(pots), 42)
        self.assertEqual({v.form for v in pots}, set(PLANTERS))
        for form in PLANTERS:
            one = {structure(pick_pot(_spec(form=form, seed=s))) for s in range(24)}
            self.assertGreaterEqual(len(one), 9, form)

    def test_sizes_are_real_ones(self):
        """The median pot, of the ones a nursery sells: neither thimbles nor vats."""
        for form, (lo, hi) in {"classic": (0.2, 0.3), "trough": (0.6, 0.8)}.items():
            widths = sorted(plan_pot(_spec(form=form, seed=s)).opening.width for s in range(200))
            self.assertTrue(lo < widths[100] < hi, (form, widths[100]))
            self.assertIn("height / rim", ratios(plan_pot(_spec(form=form))))

    def test_sidecar(self):
        for seed in range(40):
            plan = plan_pot(_spec(seed=seed))
            doc = json.loads(json.dumps(pot_to_dict(plan)))
            self.assertEqual((doc["family"], doc["kind"], doc["variants"]["form"]), ("vessels", "planter", doc["form"]))
            self.assertEqual(set(doc["opening"]), {"shape", "width", "depth", "height", "floor"})
            self.assertGreaterEqual(doc["opening"]["height"], doc["opening"]["floor"] + 0.03)
            self.assertEqual(doc["parts"], ["body"] + ["saucer"] * bool(doc["saucer"]) + ["stand"] * bool(doc["stand"]))
            self.assertIn(doc["material"], SURFACES)
            self.assertTrue(all(math.isfinite(x) and x > 0 for x in doc["dimensions"].values()))


if __name__ == "__main__":
    unittest.main()
