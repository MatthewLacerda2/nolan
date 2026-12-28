"""Tests for the planters of the vessels family, without Blender: plans, meshes, sidecar and seed
sweep. Run with plain Python:

    make test-pure T=tests/pure_vessels_planter.py

What needs a built mesh is in tests/test_vessels_planter.py.
"""
import itertools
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
from families.vessels.profile import Line, from_segment
from families.vessels.section import _kept_in, _Turned, board_of
from families.vessels.recipes import recipe_of
from families.vessels.spec import VesselSpec
from families.vessels.vases import VASES
from tests.levels import mesh_problem
from tests.sweep import sweep_problems

OPTION_SEEDS = 150      # per form and forced option, in the sweep
EXTREME_SEEDS = 700     # per form, every size at one end of its range or the other
MESH_SEEDS = 40         # per form


def _spec(**kwargs) -> VesselSpec:
    return VesselSpec(kind="planter", **kwargs)


def plan_extreme(spec: VesselSpec):
    """The plan of `spec` with every size at the least or the most it can be; its choices stay."""
    share, pick, chance = Stream.share, Stream.pick, Stream.chance

    def chosen(real):
        def choose(stream, *args):
            with mock.patch.object(Stream, "share", share):
                return real(stream, *args)
        return choose
    with (mock.patch.object(Stream, "share", lambda stream: 0.0 if share(stream) < 0.5 else 1.0 - 1e-9),
          mock.patch.object(Stream, "pick", chosen(pick)), mock.patch.object(Stream, "chance", chosen(chance))):
        return recipe_of(spec).plan(spec)


def _made(run: dict) -> PotPlan:
    run = dict(run)
    return (plan_extreme if run.pop("extreme", False) else plan_pot)(_spec(**run))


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


def open_edges(mesh) -> int:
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
        if open_edges(mesh):
            return f"{part.name}: {open_edges(mesh)} open edges"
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


def _slice(mesh, z: float) -> list[tuple]:
    """Where a level plane cuts a mesh, as segments seen from above: what is there, however it was planned."""
    out = []
    for face in mesh.faces:
        cut = []
        for a, b in zip(face, (*face[1:], face[0])):
            (x0, y0, z0), (x1, y1, z1) = mesh.verts[a], mesh.verts[b]
            if (z0 < z) != (z1 < z):
                f = (z - z0) / (z1 - z0)
                cut.append((x0 + (x1 - x0) * f, y0 + (y1 - y0) * f))
        if len(cut) == 2:
            out.append(tuple(cut))
    return out


def clear_of_posts(plan: PotPlan, pot=None) -> float:
    """The least room between the posts of a stand and the pot in it, `pot` or the mesh of level 0, m."""
    stand, pot = plan.stand, pot or plan.parts()[0].mesh
    top = stand.legs[0][0][2] - stand.height
    return min(from_segment((x, y), *cut) - stand.thick for k in range(1, 40) for cut in _slice(pot, top * k / 40)
               for (x, y, _), _ in stand.legs)


def clear_of_saucer(plan: PotPlan, parts=None) -> float:
    """The least room between a pot and the wall of its dish, `parts` or those of level 0, across, m; negative where one is in
    the other."""
    pot, dish = (part.mesh for part in parts or plan.parts())
    high, least = plan.saucer.height - plan.rest_height, 1.0
    for k in range(1, 12):
        inner, outer = _slice(pot, high * k / 12), _slice(dish, high * k / 12 + plan.rest_height)
        for points, walls in ((inner, outer), (outer, inner)):
            for p in {p for cut in points for p in cut}:
                least = min([least, *(from_segment(p, *cut) for cut in walls if _by(p, cut) < least)])
                crossed = sum((a[1] > p[1]) != (b[1] > p[1]) and p[0] < a[0] + (p[1] - a[1]) / (b[1] - a[1]) * (b[0] - a[0]) for a, b in walls)
                if crossed % 2:         # in the dish's wall, or in the pot
                    return -max(1e-9, min(from_segment(p, *cut) for cut in walls))
    return least


def _by(p, cut) -> float:
    """At most how near a point is to a segment: how far it is off its box, along one axis."""
    (x0, y0), (x1, y1) = cut
    return max(min(x0, x1) - p[0], p[0] - max(x0, x1), min(y0, y1) - p[1], p[1] - max(y0, y1))


def _options(form: PotForm) -> list[dict]:
    """Every option that a form takes, every feature in every material that has it, and those with a saucer."""
    return ([{"material": m, "feature": f} for m in form.materials for f in form.features_in(m)]
            + [{"material": m, "feature": f, "saucer": True} for m in form.materials if form.saucer_in(m)
               for f in form.features_in(m)]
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

    def test_a_wide_pot_grooved_all_over_stays_under_the_ceiling(self):
        """Seed 500859 had 60 grooves on a pot 58 cm wide; and the widest and tallest of the form."""
        runs = [{"seed": 500859}] + [{"form": f, "feature": "grooves", "seed": s, "extreme": True} for f in ("cylinder", "classic") for s in range(40)]
        for run in runs:
            self.assertLess(pot_triangles(_made(run)), KINDS["planter"].triangle_ceiling, run)

    def test_every_choice_is_reached(self):
        seen = [pick_pot(_spec(form=f, seed=s)) for f in PLANTERS for s in range(400)]
        for field, choices in (("wall", {x for form in PLANTERS.values() for x in form.shapes}), ("foot", UNDER),
                               ("material", POT_MATERIALS)):
            self.assertEqual({getattr(v, field) for v in seen}, set(choices))
        self.assertEqual({x for table in (PLANTERS, VASES) for form in table.values() for x in form.shapes}, set(SHAPES))
        self.assertEqual({v.footprint for v in seen}, {"round", "hexagon", "octagon", "square", "long"})
        self.assertEqual({v.posts for v in seen}, {None, "ball", "pyramid", "flat"})

    def test_a_dip_that_ends_beside_a_groove_leaves_no_sliver(self):
        """This jar's was 0.4 micrometres over a groove's edge, and the tool refused it."""
        self.assertIsNone(mesh_problem(plan_pot(_spec(form="jar", seed=416)).mesh()))

    def test_a_band_on_a_belly_keeps_the_jar_as_wide_as_real_ones(self):
        """Seed 51521, whose hoop stood 0.04 mm out too far; and every hoop is flattened alike."""
        plan = plan_pot(_spec(seed=51521))
        self.assertEqual((plan.variants.wall, plan.variants.feature), ("necked", "bands"))
        self.assertIsNone(pot_problem(plan))
        self.assertAlmostEqual(ratios(plan)["widest / rim"], 1.60, delta=1e-4)
        turned = _Turned(rows=((0.1, 0.004), (0.2, 0.004)))
        line = ((0.10, 0.0), (0.10, 0.15), (0.05, 0.2))
        self.assertEqual(_kept_in(turned, line, 0.11), turned)
        flat = _kept_in(turned, line, 0.102)
        self.assertTrue(all(0.0019 < out < 0.002 for _, out in flat.rows))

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

    def test_a_post_is_kept_out_of_a_wall_between_its_points(self):
        """Seeds whose posts ran through a wall that has no point near them; and a post pushed 5 mm in."""
        for run in ({"seed": 157}, {"seed": 383}, {"seed": 762, "form": "cylinder"}, {"seed": 1088}):
            plan = plan_pot(_spec(**run))
            self.assertTrue(plan.stand and plan.stand.bar, run)
            self.assertIsNone(pot_problem(plan), run)
            self.assertGreater(clear_of_posts(plan), 0.0, run)
        for footprint in ("round", "hexagon", "octagon"):
            plan = next(p for p in (plan_pot(_spec(form="cylinder", seed=s, feature="none")) for s in range(2000))
                        if p.variants.foot == "stand" and p.variants.wall == "straight" and p.variants.footprint == footprint)
            room = clear_of_posts(plan)
            self.assertTrue(0.0 < room < 0.004, (footprint, room))
            legs = []
            for top, bottom in plan.stand.legs:
                at = math.hypot(*top[:2])
                by = (at - room - 0.005) / at
                legs.append(tuple((x * by, y * by, z) for x, y, z in (top, bottom)))
            found = pot_problem(replace(plan, stand=replace(plan.stand, legs=tuple(legs))))
            self.assertIn("goes into the pot", str(found), footprint)

    def test_a_dish_is_kept_off_a_jar_that_bulges_between_its_points(self):
        plan = plan_pot(_spec(seed=553))
        self.assertEqual((plan.variants.form, plan.variants.saucer), ("jar", True))
        self.assertIsNone(pot_problem(plan))
        room = clear_of_saucer(plan)
        self.assertGreater(room, 0.002)
        dish = plan.saucer.profile
        near = replace(dish, inner=tuple(replace(p, r=max(0.0, p.r - room - 0.005)) for p in dish.inner))
        self.assertIn("goes into the saucer", str(pot_problem(replace(plan, saucer=replace(plan.saucer, profile=near)))))

    def test_an_urn_stands_within_its_plinth(self):
        for seed in (552, *range(100)):
            plan = plan_pot(_spec(form="urn", seed=seed))
            tall = max(z for block in plan.under for _, _, z in block.mesh().verts)
            half = max(x for block in plan.under for x, _, _ in block.mesh().verts)
            foot = max(x for x, _, z in plan.mesh().verts if tall < z < tall + 0.03 * plan.section.across)
            self.assertTrue(0.002 < half - foot < 0.02, (seed, half - foot))
        small = tuple(replace(m, hi=(m.hi[0] - 0.005, *m.hi[1:])) for m in plan.under)
        self.assertIsNone(pot_problem(plan))
        self.assertIn("over its plinth", str(pot_problem(replace(plan, under=small))))

    def test_an_opening_that_is_not_the_inside_is_flagged(self):
        for form in PLANTERS:
            plan = plan_pot(_spec(form=form, seed=5))
            for name in ("width", "depth", "floor"):
                wrong = replace(plan.opening, **{name: getattr(plan.opening, name) - 0.001})
                self.assertIn(f"its {name} is", str(pot_problem(replace(plan, opening=wrong))), form)

    def test_a_line_is_read_between_its_points(self):
        line = Line(((0.10, 0.0), (0.10, 0.1), (0.14, 0.1), (0.12, 0.3)))
        self.assertAlmostEqual(line.widest(0.05), 0.10)
        self.assertAlmostEqual(line.widest(0.1), 0.14)
        self.assertAlmostEqual(line.narrowest(0.1), 0.10)
        self.assertAlmostEqual(line.widest(0.2, 0.25), 0.13)
        self.assertAlmostEqual(line.narrowest(0.2, 9.0), 0.12)
        self.assertAlmostEqual(line.widest(-1.0), 0.10)

    def test_the_mesh_check_flags_an_open_one(self):
        mesh = plan_pot(_spec(form="tub", seed=3)).mesh()
        self.assertEqual(open_edges(mesh), 0)
        self.assertGreater(open_edges(replace(mesh, faces=mesh.faces[1:])), 0)

    def test_the_opening_is_the_inside_at_the_soil(self):
        """Measured on the made mesh: between the soil's height and the floor stands the inner wall."""
        for form in PLANTERS:
            for seed in range(12):
                plan = plan_pot(_spec(form=form, seed=seed))
                o, s = plan.opening, plan.section
                flat = max(plan.section.profile.outside.points)[0]
                ring = plan.footprint.ring(s.profile.inside.widest(s.soil_z), flat)
                self.assertAlmostEqual(o.depth, 2 * max(y for _, y in ring), delta=0.0005)     # flat to flat
                self.assertAlmostEqual(o.width - o.depth, 2 * s.longer)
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

    def test_every_combination_of_options_plans_or_is_refused(self):
        """No combination passes the spec and then cannot be made."""
        features = {f for form in PLANTERS.values() for f in form.features}
        made = 0
        for form, material, feature, saucer in itertools.product((None, *PLANTERS), (None, *POT_MATERIALS),
                                                                 (None, *sorted(features)), (None, True, False)):
            options = {"form": form, "material": material, "feature": feature, "saucer": saucer}
            try:
                specs = [_spec(seed=s, **options) for s in range(3)]
            except ValueError:
                continue
            for spec in specs:
                plan = plan_pot(spec)
                self.assertIsNone(pot_problem(plan), options)
                for name, wanted in options.items():
                    self.assertIn(wanted, (None, getattr(plan.variants, name)), options)
                made += 1
        self.assertGreater(made, 900)
        with self.assertRaisesRegex(ValueError, "a trough takes no saucer with 'boards'"):
            _spec(form="trough", feature="boards", saucer=True)

    def test_a_tubs_posts_reach_little_into_its_opening(self):
        """The README gives the most: that of the widest post, in the narrowest tub that has one, whose
        wall is at its thinnest."""
        least, share = POT_MATERIALS["wood"].wall
        across = 0.075 / 0.17
        most = 0.075 - (least + 0.9 * share * across) - (1.22 * board_of(across) + 0.003)
        self.assertAlmostEqual(most, 0.028, delta=0.0005)
        deep = []
        for run in ({"form": f, "feature": c, "seed": s} for f in ("tub", "trough") for c in CLADDING for s in [*range(60), 25767]):
            for plan in (plan_pot(_spec(**run)), plan_extreme(_spec(**run))):
                j = plan.joinery
                deep.append(plan.opening.depth / 2 - (plan.section.wall_radius + j.thick + j.proud - j.post) if j.post else 0.0)
        self.assertTrue(0.026 < max(deep) <= most + 1e-9, (max(deep), most))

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
            self.assertEqual(open_edges(half), 0, form)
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

    def test_the_mouth_told_is_the_narrowest_place_over_the_soil(self):
        """Of the mesh, where the plane through the middle of its front cuts it: there every pot is flat or round."""
        closed = 0
        for form in PLANTERS:
            for seed in range(12):
                plan = plan_pot(_spec(form=form, seed=seed))
                verts, up, near = plan.mesh().verts, plan.opening.height - plan.rest_height, plan.opening.depth / 2
                for face in plan.mesh().faces:
                    for p, q in ((verts[i], verts[j]) for i, j in zip(face, (*face[1:], face[0]))):
                        if p[0] <= 0.0 < q[0]:
                            t = p[0] / (p[0] - q[0])
                            if p[2] + (q[2] - p[2]) * t > up:
                                near = min(near, abs(p[1] + (q[1] - p[1]) * t))
                self.assertAlmostEqual(2 * near, plan.opening.mouth, delta=0.006 * plan.opening.depth, msg=(form, seed))
                closed += plan.opening.mouth < 0.9 * plan.opening.depth
        self.assertGreater(closed, 1)

    def test_sidecar(self):
        for seed in range(40):
            plan = plan_pot(_spec(seed=seed))
            doc = json.loads(json.dumps(pot_to_dict(plan)))
            self.assertEqual((doc["family"], doc["kind"], doc["variants"]["form"]), ("vessels", "planter", doc["form"]))
            self.assertEqual(set(doc["opening"]), {"shape", "width", "depth", "height", "floor", "mouth"})
            self.assertGreaterEqual(doc["opening"]["height"], doc["opening"]["floor"] + 0.03)
            self.assertEqual(doc["parts"], ["body"] + ["saucer"] * bool(doc["saucer"]) + ["stand"] * bool(doc["stand"]))
            self.assertIn(doc["material"], SURFACES)
            self.assertTrue(all(math.isfinite(x) and x > 0 for x in doc["dimensions"].values()))


if __name__ == "__main__":
    unittest.main()
