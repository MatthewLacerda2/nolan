"""Tests for the lamps family, without Blender: its plans, rules, meshes, lights, sidecar and seed sweep. Run with
plain Python:

    make test-pure T=tests/pure_lamps.py

What needs Blender is in tests/test_lamps.py.
"""
import functools
import json
import math
import unittest
from collections import Counter
from dataclasses import replace
from unittest import mock

from core.furniture import styles
from core.furniture.parts import Bar
from core.furniture.rules import side_problem
from core.furniture.styles import finish_colours
from core.mesh import Detail, add, bounds, dot, face_area, moved, signed_volume, sub, triangles
from core.rays import RayMesh
from core.rules import FLOOR
from core.streams import Stream
from families.lamps.finishes import SURFACES, lamp_colours
from families.lamps.kinds import BASES, DROP, KINDS, SHADES, STANDING, fits, made_of
from families.lamps.light import BULBS, Shade, head, over
from families.lamps.measured import SPANS, ratios
from families.lamps.plan import GLOWS, Plan, plan_lamp, plan_to_dict
from families.lamps.rules import lamp_problem, size_ranges
from families.lamps.shell import Shell, outline_of, shell_mesh, solid_of
from families.lamps.spec import LampSpec
from families.lamps.structure import pick_variants
from families.lamps.way import DOWN, UP, leaning
from tests.measured import span_problem
from tests.sweep import sweep_problems

SWEPT, FORCED, EDGED = 300, 6, 80     # seeds of a kind as they come, of each option forced, and with every size at an end
HUGE = (10 ** 6, 10 ** 9 + 7, 2 ** 31, 2 ** 63)
ENDS = {"low": lambda stream, span: span[0], "high": lambda stream, span: span[1],
        "either": lambda stream, span: span[int(stream.share() * 2)]}      # every size at an end of its range


@functools.lru_cache(maxsize=None)
def planned(seed: int, **options) -> Plan:
    return plan_lamp(LampSpec(seed=seed, **options))


def made(kind: str, **options) -> bool:
    try:
        return bool(LampSpec(kind=kind, **options))
    except ValueError:
        return False


def _variant_problem(plan: Plan) -> str | None:
    """A variant that names what the lamp does not have, or not what it has."""
    v, names, of = plan.variants, [p.name for p in plan.parts], plan.finishes
    shades = [n for n in names if n == "shade" or n.startswith("shade ")]
    has = {"lights": len(plan.lights) == v.lights, "shade": (v.shade in ("bare", "cage")) != bool(shades),
           "cover": ("shade" not in of) == (v.cover == "none") and ("shade" not in of or of["shade"].surface == v.cover),
           "body": ("body" in of) == (v.body != "none") and ("body" not in of or of["body"].surface == v.body),
           "hangs": any(n.startswith(("cord", "rod", "link")) for n in names) == (v.hangs != "none") or plan.spec.kind != "pendant",
           "harp": ("harp" in names) == (v.holder == "harp"), "clamp": ("clamp top" in names) == (v.form == "clamp"), "metal": of["frame"].surface == v.metal,
           "bulb": {light.bulb for light in plan.lights} == {v.bulb}}
    wrong = [name for name, right in has.items() if not right]
    return f"its variants say otherwise of its {wrong}: {v}" if wrong else None


def _light_problem(plan: Plan) -> str | None:
    """A light told of that is not in a bulb of its own, or, where a closed glass hides that, inside the glass."""
    bulbs = [p for p in plan.parts if p.role == "bulb"]
    shells = [p for p in plan.parts if isinstance(p, Shell) and p.role == "shade"]
    if bulbs and len(bulbs) != len(plan.lights):
        return f"{len(plan.lights)} lights for {len(bulbs)} bulbs"
    homes = set()
    for light in plan.lights:
        if bulbs:
            homes.add(next((p.name for p in bulbs if p.depth(light.at) > 0), None))
        else:
            homes.add(next((p.name for p in shells if _within(p, light.at)), None))
        if abs(math.hypot(*light.axis) - 1.0) > 1e-6:
            return f"an axis of length {math.hypot(*light.axis)}"
    return None if len(homes - {None}) == len(plan.lights) else f"lights outside their own bulbs: only {homes} have one"


def _within(shell: Shell, p) -> bool:
    d = sub(p, shell.origin)
    h = dot(d, shell.axis)
    return shell.line[0][0] < h < shell.line[-1][0] and shell.radius(dot(d, shell.side), dot(d, shell.across)) < shell.inside(h)


def _problem(run: tuple[dict, str | None]) -> str | None:
    """What is wrong with one plan of the sweep: its options, and the end its sizes are at."""
    options, end = run
    with mock.patch.object(Stream, "draw", ENDS[end] if end else Stream.draw):
        plan = plan_lamp(LampSpec(**options))
        problem = lamp_problem(plan) or _variant_problem(plan) or _light_problem(plan)
    if problem:
        return str(problem)
    for name, value in options.items():
        found = plan.sizes.drop if name == "drop" else getattr(plan.variants, name, value)
        if found != value:
            return f"{name} is {found}, not the {value} asked for"
    for axis, value, (lo, hi) in zip("XYZ", plan.size, size_ranges(plan)):
        if not lo - 1e-3 <= value <= hi + 1e-3:
            return f"{value:.3f} m along {axis}, outside {lo} to {hi}"
    count = sum(triangles(m) for some in plan.solids.values() for m in some)
    if count > plan.kind.triangle_ceiling:
        return f"{count} triangles, over the ceiling"
    return span_problem(SPANS[plan.spec.kind], ratios(plan))


class SweepTests(unittest.TestCase):
    """The sweep, in parts that CI can share out."""

    def _sweep(self, runs: list) -> None:
        found = sweep_problems(_problem, runs)
        self.assertFalse(found, f"{len(found)} of {len(runs)}: {found[:5]}")

    def test_every_seed_keeps_the_rules_and_the_measured_sizes(self):
        self._sweep([({"kind": kind, "seed": s}, None) for kind in KINDS for s in (*range(SWEPT), *HUGE)])

    def test_every_seed_keeps_them_with_its_sizes_at_their_ends(self):
        self._sweep([({"kind": kind, "seed": s}, end) for kind in KINDS for end in ENDS for s in range(EDGED)])

    def test_every_seed_keeps_them_with_each_base_under_each_shade(self):
        ends = (None, *ENDS)
        self._sweep([({"kind": kind, "seed": s, "base": base, "shade": shade}, ends[s % 4]) for kind in KINDS for base in BASES for shade in SHADES
                     if made(kind, base=base, shade=shade) for s in range(5000, 5000 + FORCED * (len(BASES[base].posts) * len(BASES[base].arms)))])

    def test_every_seed_keeps_them_with_each_style_number_of_lights_and_drop(self):
        ends = (None, *ENDS)
        runs = [{"kind": kind, "style": style} for kind in KINDS for style in styles.STYLES]
        runs += [{"kind": kind, "base": base, "lights": n} for kind in KINDS for base in BASES for n in BASES[base].lights if made(kind, base=base, lights=n)]
        runs += [{"kind": "pendant", "base": base, "drop": drop} for base in BASES for drop in (max(DROP[0], BASES[base].least_drop), 1.37, DROP[1]) if made("pendant", base=base)]
        self._sweep([({**run, "seed": s}, ends[s % 4]) for run in runs for s in range(7000, 7000 + FORCED)])


class PlanTests(unittest.TestCase):
    def test_same_spec_same_plan(self):
        self.assertEqual(planned(3), plan_lamp(LampSpec(seed=3)))

    def test_a_colour_seed_changes_colours_only(self):
        differ = 0
        for kind in KINDS:
            for seed in range(8):
                plan, other = planned(seed, kind=kind), planned(seed, kind=kind, color_seed=seed + 100)
                self.assertEqual((other.variants, other.sizes, other.parts, other.lights), (plan.variants, plan.sizes, plan.parts, plan.lights))
                self.assertEqual({r: f.surface for r, f in other.finishes.items()}, {r: f.surface for r, f in plan.finishes.items()})
                differ += other.finishes != plan.finishes
        self.assertGreater(differ, 20)

    def test_a_lamp_matches_the_furniture_of_its_style(self):
        """What holds it, and its wooden body, are of the colours a chair or a table has with that style and colour seed."""
        for style in styles.STYLES:
            for seed in range(6):
                for surface in ("wood", "paint", "metal", "steel", "brass", "stone", "concrete"):
                    self.assertEqual(lamp_colours(style, {"frame": surface}, seed)["frame"][0], finish_colours(style, "indoor", surface, seed)[0])

    def test_a_drop_moves_the_lamp_and_changes_nothing_else(self):
        """The same lamp hangs lower: its cord is longer by what was asked."""
        for base in ("single", "cluster", "bar", "chandelier", "hoop", "spokes"):
            short, long = (planned(4, kind="pendant", base=base, drop=drop) for drop in (0.4, 1.4))
            self.assertAlmostEqual(short.box[0][2] - long.box[0][2], 1.0, places=6, msg=base)
            self.assertEqual(short.variants, long.variants)
            for one, two in zip(short.lights, long.lights):
                self.assertLess(math.dist(one.at, (*two.at[:2], two.at[2] + 1.0)), 1e-6)

    def test_seeds_differ_in_structure(self):
        for name, kind in KINDS.items():
            picked = [pick_variants(LampSpec(kind=name, seed=s))[0] for s in range(1500)]
            bases = {b for d in kind.designs for b in d.bases}
            shades = {s for d in kind.designs for b in d.bases for s in d.shades if fits(name, b, s)}
            for option, every in (("base", bases), ("shade", shades), ("style", {d.style for d in kind.designs})):
                seen = Counter(getattr(v, option) for v in picked)
                self.assertEqual(set(seen), every, (name, option))
                self.assertLess(max(seen.values()), 0.6 * len(picked), (name, option))
            for base in bases:
                self.assertEqual({v.form for v in picked if v.base == base}, set(BASES[base].forms), (name, base))
            for base in bases:
                here = [v for v in picked if v.base == base]
                self.assertEqual(({v.post for v in here}, {v.arms for v in here}), (set(BASES[base].posts), set(BASES[base].arms)), (name, base))
            alike = Counter((v.base, v.form, v.shade, v.cut, v.outline, v.holder, v.lights, v.hangs, v.arms) for v in picked[:48])
            self.assertGreater(len(alike), 30, name)           # of a sheet of 48

    def test_few_desk_lamps_of_a_sheet_are_of_one_build(self):
        """At most 4 of the first 48, and of nearly any other 48."""
        picked = [pick_variants(LampSpec(kind="desk", seed=s))[0] for s in range(48 * 40)]
        most = [max(Counter((v.base, v.form, v.post, v.arms, v.shade) for v in picked[k:k + 48]).values()) for k in range(0, len(picked), 48)]
        self.assertLessEqual(most[0], 4)
        self.assertLessEqual(sum(n > 4 for n in most), 2, most)

    def test_every_design_can_be_made(self):
        """What a design names exists, and none of its bases, shades and materials is one that nothing else of its row goes with."""
        for name, kind in KINDS.items():
            for d in kind.designs:
                choices = LampSpec(kind=name).choices(d)
                self.assertEqual({c[0] for c in choices}, set(d.bases), (name, d))
                self.assertEqual({c[1] for c in choices}, set(d.shades), (name, d))
                self.assertEqual({m for b in d.bases for m in made_of(b, d) if BASES[b].of}, set(d.of), (name, d))
                for surface in {*d.metals, *d.of} - {"none"}:
                    self.assertIn(surface, SURFACES)
                    self.assertTrue(lamp_colours(d.style, {"body": surface}, 0))

    def test_a_bad_spec_raises(self):
        for bad in ({"kind": "torch"}, {"seed": -1}, {"color_seed": -1}, {"style": "baroque"}, {"base": "none"}, {"shade": "hat"}, {"lights": 0},
                    {"kind": "table", "lights": 3}, {"kind": "table", "drop": 1.0}, {"kind": "pendant", "drop": 0.0}, {"kind": "pendant", "drop": 9.0}, {"kind": "pendant", "base": "spokes", "drop": 0.2},
                    {"kind": "table", "base": "chandelier"}, {"kind": "desk", "shade": "drum"}, {"kind": "table", "shade": "bowl"}):
            with self.assertRaises(ValueError, msg=bad):
                LampSpec(**bad)


class SidecarTests(unittest.TestCase):
    def _docs(self, count: int = 24):
        for kind in KINDS:
            for seed in range(count):
                plan = planned(seed, kind=kind)
                yield plan, json.loads(json.dumps(plan_to_dict(plan)))

    def test_it_says_what_the_meshes_are(self):
        for plan, doc in self._docs():
            self.assertEqual((doc["family"], doc["kind"]), ("lamps", plan.spec.kind))
            lo, hi = bounds(list(plan.meshes().values()))
            for k in range(3):
                self.assertAlmostEqual(doc["box"]["low"][k], lo[k], delta=1e-3)
                self.assertAlmostEqual(doc["box"]["high"][k], hi[k], delta=1e-3)
            self.assertEqual(set(doc["materials"]), set(plan.finishes))
            self.assertEqual(len(doc["lights"]), plan.variants.lights)
            for light in doc["lights"]:
                self.assertIn(light["shines"], ("around", "up", "down", "both"))
                self.assertTrue(200 <= light["lumens"] <= 1000 and 2000 <= light["kelvin"] <= 4000)

    def test_what_glows_is_told(self):
        """The bulb and a shade that light comes through, each an object of its own; never an opaque one."""
        for plan, doc in self._docs():
            self.assertEqual("Bulb" in doc["glows"], "bulb" in plan.finishes)
            self.assertEqual("Shade" in doc["glows"], plan.variants.cover in GLOWS)
            self.assertTrue(doc["glows"], plan.spec)
            self.assertLessEqual({g.lower() for g in doc["glows"]}, set(plan.finishes))

    def test_how_it_is_placed(self):
        for plan, doc in self._docs(40):
            (_, _, low), (_, back, high), how = *plan.box, doc["placed"]["how"]
            if plan.spec.kind == "pendant":
                self.assertEqual((how, doc["placed"]["by"]), ("hangs", plan.variants.hangs))
                self.assertAlmostEqual(high, 0.0, places=6)
                self.assertAlmostEqual(doc["placed"]["lowest"], low, delta=1e-3)
            elif plan.spec.kind == "wall":
                self.assertEqual(how, "wall")
                self.assertAlmostEqual(back, 0.0, places=6)
            elif plan.variants.form == "clamp":
                self.assertEqual(how, "clamped")
                self.assertTrue(-0.09 < low < -0.05)
                edge, thick = doc["placed"]["table_edge_x"], doc["placed"]["table_top_at_most"]
                top = Bar("table", "x", ((edge + 0.0005, 0.0, -thick / 2), (0.5, 0.0, -thick / 2)), 1.0, thick - 0.0005, (0.0, 0.0, 1.0), (), False)
                inside = max(top.depth(p) for part in plan.parts for p in part.samples)
                self.assertLess(inside, 1e-3, "a table top does not go in its jaw")
            else:
                self.assertEqual(how, "stands")
                self.assertAlmostEqual(low, 0.0, places=6)

    def test_which_way_a_light_shines_is_the_way_out_of_its_shade(self):
        """From the bulb, a ray along the axis leaves an opaque shade, and one the other way does not."""
        seen = Counter()
        for plan, _ in self._docs(60):
            if plan.variants.cover != "metal" or plan.variants.shade not in ("cone", "dome", "bell", "bowl"):
                continue
            rays = RayMesh(plan.meshes()["shade"])
            for light in plan.lights:
                self.assertIn(light.shines, ("up", "down"))
                self.assertIsNone(rays.cast(light.at, light.axis), plan.spec)
                self.assertGreater(light.axis[2] if light.shines == "up" else -light.axis[2], 0.2, plan.spec)
                self.assertTrue(40 <= light.beam <= 179, (plan.spec, light.beam))
                seen[light.shines] += 1
        self.assertGreater(seen["down"], 20)


class HeadTests(unittest.TestCase):
    """The socket, the bulb, the shade and what holds that, by themselves."""

    def _heads(self):
        cloth = Shade("empire", "linen", "round", 0.36, 0.20, 0.24)
        yield "harp", cloth, UP
        yield "carrier back", cloth, UP
        for name in ("round", "square", "rectangular", "oval", "hexagonal"):
            yield "harp", replace(cloth, outline=name), UP
            yield "carrier", replace(cloth, outline=name), DOWN
        yield "carrier", replace(cloth, form="pleated", pleats=True), leaning((0.0, 0.0, 0.0), (0.3, 0.0, -1.0))
        for cut in SHADES["globe"].cuts:
            yield "gallery", Shade("globe", "clear", "round", 0.22, 0.0, 0.21, cut), DOWN
        for form in ("cone", "dome", "bell", "bowl"):
            for cut in SHADES[form].cuts:
                yield "cap", Shade(form, "metal", "round", 0.26, 0.08, 0.17, cut), leaning((0.0, 0.0, 0.0), (0.5, 0.2, -1.0))

    def test_how_far_it_goes_is_told_beforehand(self):
        for holder, shade, way in self._heads():
            parts, _ = head("", shade, "pear", way, "stem", holder)
            far = max(sum(a * b for a, b in zip(v, way.along)) for p in parts for m in solid_of(p) for v in m.verts)
            self.assertAlmostEqual(far, over(shade, "pear", holder), delta=0.004, msg=(holder, shade))

    def test_a_shade_is_seen_from_inside(self):
        """From its bulb every way meets the shade's inner face, or leaves by an opening."""
        for holder, shade, way in self._heads():
            shell = next(p for p in head("", shade, "pear", way, "stem", holder)[0] if p.name == "shade")
            mesh = shell_mesh(shell)
            self.assertGreater(signed_volume(mesh), 0.0)
            middle = tuple(a + b * 0.6 * shade.tall for a, b in zip(shell.origin, shell.axis))
            rays, hits = RayMesh(mesh), 0
            for k in range(24):
                a, b = 2.4 * k, math.acos(1 - 2 * (k + 0.5) / 24)
                d = (math.sin(b) * math.cos(a), math.sin(b) * math.sin(a), math.cos(b))
                found = [n for _, n in sorted(rays._hits(middle, d))]
                hits += bool(found)
                self.assertEqual(sum(1 if sum(x * y for x, y in zip(n, d)) > 0 else -1 for n in found), 0, (holder, shade))
                if found:
                    self.assertLess(sum(x * y for x, y in zip(found[0], d)), 0.0, (holder, shade))
            self.assertGreater(hits, 8)

    def test_the_depth_of_a_shell_is_that_of_its_mesh(self):
        for holder, shade, way in self._heads():
            shell = next(p for p in head("", shade, "pear", way, "stem", holder)[0] if p.name == "shade")
            for h, r in shell.line[1:-1]:
                if r > 0.01:
                    for inward, inside in ((0.5, True), (-0.6, False), (1.9, False)):
                        p = tuple(sum(c) / 2 for c in zip(*shell.ring(h, r)[:2]))
                        axis = tuple(a + b * h for a, b in zip(shell.origin, shell.axis))
                        out = math.dist(p, axis)
                        q = tuple(a + (b - a) * (1 - inward * shell.wall / out) for a, b in zip(axis, p))
                        if shell.outline == outline_of("round") and shade.form in ("empire",):
                            self.assertEqual(shell.depth(q) > 0, inside, (shade, h, inward))
            self.assertTrue(all(abs(shell.depth(v)) < 0.0035 for v in shell_mesh(shell).verts), (holder, shade))

    def test_every_bulb_fits_its_line(self):
        for name, bulb in BULBS.items():
            self.assertEqual((bulb.line[0][0], bulb.line[-1][0], max(r for _, r in bulb.line)), (0.0, 1.0, 1.0), name)


class RuleTests(unittest.TestCase):
    """Each rule flags the fault it is for, made by hand in a good lamp."""

    def _rule(self, plan: Plan, name: str, **changes) -> str | None:
        parts = tuple(replace(p, **changes) if p.name == name else p for p in plan.parts)
        self.assertNotEqual(parts, plan.parts)
        problem = lamp_problem(replace(plan, parts=parts))
        return problem and problem.rule

    def _part(self, plan: Plan, name: str):
        return next(p for p in plan.parts if p.name == name)

    def test_a_good_plan_passes(self):
        for kind in KINDS:
            self.assertIsNone(lamp_problem(planned(1, kind=kind)))

    def test_a_shade_off_its_ring(self):
        plan = planned(1, base="vase", shade="drum")
        x, y, z = self._part(plan, "shade").origin
        for by in (0.004, 0.02, 0.06):
            self.assertIn(self._rule(plan, "shade", origin=(x + by, y, z)), ("goes through a shade", "crosses another part"), by)
        self.assertEqual(self._rule(plan, "shade", origin=(x, y, z + 0.4)), "floats")

    def _shifted(self, plan: Plan, tag: str, by) -> str | None:
        """The rule broken with one head of several moved as a whole."""
        def there(p):
            if not p.name.endswith(tag):
                return p
            return replace(p, origin=add(p.origin, by)) if isinstance(p, Shell) else replace(p, path=tuple(add(q, by) for q in p.path))
        problem = lamp_problem(replace(plan, parts=tuple(there(p) for p in plan.parts)))
        return problem and problem.rule

    def test_a_shade_in_a_shade(self):
        """Two thin walls that cut each other: a head pushed into the next one."""
        for shade in ("dome", "cone"):
            plan = planned(1, kind="pendant", base="bar", shade=shade, lights=3)
            one, two = self._part(plan, "shade 0"), self._part(plan, "shade 1")
            gap = two.box[0][0] - one.box[1][0]
            with mock.patch("families.lamps.rules.joint_problem", lambda *_: None):      # its stub leaves the beam as well
                self.assertIsNone(self._shifted(plan, " 0", (0.5 * gap, 0.0, 0.0)), shade)
                self.assertEqual(self._shifted(plan, " 0", (gap + 0.03, 0.0, 0.0)), "goes through a shade", shade)

    def test_a_glass_off_its_gallery(self):
        plan = planned(1, kind="pendant", base="single", shade="globe")
        glass = self._part(plan, "shade")
        for by in (0.02, 0.06):
            self.assertIn(self._rule(plan, "shade", origin=add(glass.origin, (by, 0.0, 0.0))), ("goes through a shade", "crosses another part", "stands out of its shade"), by)

    def test_a_bulb_out_of_its_shade(self):
        """Past the wide rim of a bowl and of a banker's shade, past the narrow one of a candle's, and in the wall."""
        for options, by in (({"kind": "wall", "base": "plate", "shade": "bowl"}, 0.05), ({"kind": "desk", "base": "banker"}, -0.06), ({"kind": "wall", "base": "sconce", "shade": "empire", "lights": 1}, 0.04),
                            ({"kind": "wall", "base": "spot"}, 0.08)):
            plan = planned(2, **options)
            bulb = next(p for p in plan.parts if p.role == "bulb")
            with mock.patch("families.lamps.rules.joint_problem", lambda *_: None):
                self.assertIsNone(lamp_problem(plan), options)
                path = tuple(add(p, (0.0, 0.0, by)) for p in bulb.path)
                self.assertEqual(self._rule(plan, bulb.name, path=path), "stands out of its shade", options)
        plan = planned(1, base="vase", shade="drum")
        shell = self._part(plan, "shade")
        self.assertEqual(self._rule(plan, "bulb", width=2.02 * shell.inside(0.5 * shell.line[-1][0]) / max(self._part(plan, "bulb").sizes)), "stands out of its shade")

    def test_a_shade_that_shows_its_bulb_says_so(self):
        self.assertEqual({name for name, form in SHADES.items() if form.shows_bulb}, {"cage", "bare", "strip"})
        for shade in ("cage", "bare"):
            self.assertIsNone(lamp_problem(planned(1, kind="pendant", shade=shade)))

    def test_an_up_and_down_tube_has_a_light_for_each_bulb(self):
        plan = planned(0, kind="wall", base="spot")
        up, down = plan.lights
        self.assertEqual((up.shines, up.axis, down.shines, down.axis), ("up", (0.0, 0.0, 1.0), "down", (0.0, 0.0, -1.0)))
        self.assertAlmostEqual(up.at[2], -down.at[2])
        self.assertGreater(up.at[2], 0.04)
        self.assertTrue(20 <= up.beam == down.beam <= 130)

    def test_a_pendant_through_the_ceiling_and_a_sconce_in_the_wall(self):
        plan = planned(1, kind="pendant", base="single")
        path = self._part(plan, "canopy").path
        self.assertEqual(self._rule(plan, "canopy", path=tuple((x, y, z + 0.0015) for x, y, z in path)), "above the ceiling")
        self.assertEqual(self._rule(plan, "canopy", path=tuple((x, y, z - 0.0015) for x, y, z in path)), "floats")
        plan = planned(1, kind="wall", base="sconce")
        self.assertEqual(self._rule(plan, "plate", origin=(0.0, 0.0004, 0.0)), "behind the wall")

    def test_a_clamp_may_go_under_the_table_and_a_foot_may_not(self):
        for seed in range(12):
            plan = planned(seed, kind="desk", base="jointed")
            under = side_problem(plan.solids, FLOOR)
            self.assertIsNone(side_problem(plan.solids, plan.side))
            self.assertEqual(under and under.rule, "below the ground" if plan.variants.form == "clamp" else None, seed)
            lower = {name: [moved(m, (0.0, 0.0, -0.03)) for m in some] for name, some in plan.solids.items()}
            self.assertEqual(side_problem(lower, plan.side).rule, "below the ground")

    def test_a_small_foot_tips(self):
        plan = planned(2, kind="floor", base="stick")
        self.assertIsNone(lamp_problem(plan))
        foot = self._part(plan, "foot")
        self.assertEqual(self._rule(plan, "foot", width=0.35 * foot.width, height=0.35 * foot.height), "tips over")

    def test_an_arm_that_stands_folded_tips_stretched(self):
        """A desk lamp whose foot is as light as its upright pose needs falls over with its arm out."""
        plan = next(p for p in (planned(s, kind="desk", base="jointed", shade="cone") for s in range(40)) if p.variants.form == "disc")
        far, said = plan.stretched(), []
        for share in (1.0 - 0.03 * k for k in range(1, 20)):
            small, reached = (replace(q, parts=tuple(replace(p, width=share * p.width, height=share * p.height) if p.name == "foot" else p for p in q.parts))
                              for q in (plan, far))
            with mock.patch.object(Plan, "stretched", lambda _: reached):
                said.append(lamp_problem(small))
        first = next(p for p in said if p)
        self.assertEqual(first.rule, "tips over")
        self.assertIn("stretched", first.detail)
        self.assertGreater(far.lights[0].at[0], plan.lights[0].at[0] + 0.05)

    def test_a_light_outside_its_lamp(self):
        plan = planned(1)
        away = replace(plan, lights=(replace(plan.lights[0], at=(0.0, 0.0, 3.0)),))
        self.assertEqual(lamp_problem(away).rule, "is not in its lamp")

    def test_a_lamp_unlike_a_measured_one(self):
        plan = planned(1, kind="pendant")
        self.assertEqual(lamp_problem(replace(plan, sizes=replace(plan.sizes, drop=plan.sizes.drop + 1.0))).rule, "unlike a measured one")


class MeshTests(unittest.TestCase):
    def _plans(self):
        for kind in KINDS:
            for base in BASES:
                if made(kind, base=base):
                    yield from (planned(seed, kind=kind, base=base) for seed in range(3))

    def test_every_part_is_a_closed_mesh_with_uvs(self):
        for plan in self._plans():
            for name, meshes in plan.solids.items():
                for mesh in meshes:
                    self.assertGreater(signed_volume(mesh), 0.0, (plan.spec, name))
                    self.assertGreater(min(face_area(mesh, f) for f in mesh.faces), 1e-10, (plan.spec, name))
                    self.assertEqual([len(f) for f in mesh.faces], [len(c) for c in mesh.uvs], (plan.spec, name))
                    edges = Counter(e for f in mesh.faces for e in zip(f, (*f[1:], f[0])))
                    self.assertEqual(set(edges.values()), {1}, (plan.spec, name))
                    self.assertTrue(all((b, a) in edges for a, b in edges), (plan.spec, name))

    def test_the_mesh_is_where_the_part_is(self):
        """The rules read the parts, the game the meshes: no point of a mesh lies outside its part."""
        for plan in self._plans():
            for part in plan.parts:
                out = min(part.depth(v) for m in plan.solids[part.name] for v in m.verts)
                self.assertGreater(out, -2e-3, (plan.spec, part.name))

    def test_a_coarser_mesh_is_the_same_lamp(self):
        for plan in self._plans():
            fine, coarse = plan.meshes(), plan.meshes(Detail(0.5))
            self.assertLess(sum(map(triangles, coarse.values())), sum(map(triangles, fine.values())))
            for a, b in zip(bounds(list(fine.values())), bounds(list(coarse.values()))):
                self.assertLess(math.dist(a, b), 0.012, plan.spec)

    def test_every_shade_that_stands_does(self):
        """Table and floor lamps reach their height with whichever shade: the head is where its size was told to be."""
        for kind in ("table", "floor"):
            for shade in STANDING:
                if made(kind, shade=shade):
                    for seed in range(4):
                        plan = planned(seed, kind=kind, shade=shade)
                        if BASES[plan.variants.base].recipe == "column":
                            self.assertAlmostEqual(plan.size[2], plan.sizes.height, delta=0.005, msg=plan.spec)


if __name__ == "__main__":
    unittest.main()
