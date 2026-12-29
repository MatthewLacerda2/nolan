"""Tests for what a pedestrian walks past on a row building, without Blender: shops, awnings, doors,
stoops and cornices, their own rules and seed sweep.

    make test-pure T=tests/pure_street.py

The rules are in families/buildings/rules/. A wide run by hand:

    python3 -m tests.pure_street 3000     # that many drawn specs of the row styles, on every core
"""
import json
import multiprocessing
import sys
import time
import unittest
from dataclasses import astuple, fields, replace
from types import SimpleNamespace
from unittest import mock

from core.mesh import box
from families.buildings import stoop as steps
from families.buildings.art import Art, run
from families.buildings.cornice import WATER_TABLE
from families.buildings.detail import WHOLE, Sketch, drawn
from families.buildings.doors import APART, HOOD_OUT
from families.buildings.face import STEP_FACES, Solid
from families.buildings.fittings import fittings
from families.buildings.plan import plan_building, plan_to_dict
from families.buildings.rules.planes import plane_problem
from families.buildings.rules.street import (HELD, JOINED, _apart_problem, _awning_problem, _corner_problem,
                                             _door_problem, _end_problem, _held_problem, _stoop_problem, _tags, _variant_problem,
                                             _view_problem, _width_problem, one_plane_problem, street_problem)
from families.buildings.rules.roof import KINDS
from families.buildings.shopfront import TRANSOM
from families.buildings.spec import WIDTH_MIN, BuildingSpec
from families.buildings.styles import STYLES
from tests.pure_buildings import LEVEL_CASES, drawn_specs, size_problem

ROW = tuple(name for name, st in STYLES.items() if st.layout == "row")
SWEEP_SEEDS = 60            # per style at the default spec
DRAWN_SPECS = 120           # per style over every size and face level


def check(spec):
    """None, or how the plan or the sidecar of `spec` fails."""
    try:
        plan = plan_building(spec)
        json.dumps(plan_to_dict(plan), allow_nan=False)
        return street_problem(plan) or size_problem(plan)
    except Exception as e:  # noqa: BLE001 - any raise is a seed to report
        return f"raises {e!r}"


OPTIONS = {"door": "doors", "door_style": "door_styles", "transom": "transoms", "surround": "surrounds",
           "stoop": "stoops", "railing": "railings", "cornice": "cornices", "pier": "piers",
           "shops": "shop_layouts", "awnings": "awnings"}


def _narrow_fronts():
    """(style name, overrides, spec): shops asked for on lots from the narrowest up, with a party wall, a
    corner or two corners."""
    for k, tenth in enumerate(range(round(WIDTH_MIN * 10), 90, 3)):
        for name in ("tenement", "storefront"):
            for sides in ({}, {"left": "full"}, {"left": "plain", "right": "full"}):
                yield (name, {"shops_chance": 1.0, "escape_chance": 1.0},
                       BuildingSpec(name, tenth / 10, 14.0, 2 + k % 3, k, **sides))


def _forced_fronts():
    """(style name, overrides, spec): each option of each choice above forced on, at the smallest and
    the largest lot and between, every face level going round."""
    sizes = ((WIDTH_MIN, 1), (6.5, 3), (9.0, 2), (14.0, 4), (WIDTH_MIN, 5), (40.0, 2), (12.0, 1))
    k = 0
    for name in ROW:
        st = STYLES[name]
        for table in OPTIONS.values():
            for option in dict.fromkeys(getattr(st, table)):
                for shut in ((0.0, 1.0) if table == "awnings" else (st.shutter_chance,)):
                    for width, floors in sizes:
                        levels = LEVEL_CASES[k % len(LEVEL_CASES)] if k % 3 == 0 else {}
                        yield (name, {table: (option,), "shutter_chance": shut,
                                      "base_heights": (st.base_heights[k % len(st.base_heights)],)},
                               BuildingSpec(name, width, 14.0, floors, k, **levels))
                        k += 1


class FittingTests(unittest.TestCase):
    """What the sidecar says stands out of the walls."""

    def test_every_part_that_stands_out_is_in_one(self):
        """Each part of a front and a back under the roof is inside boxes of its own kind, as far out as it is."""
        for archetype in ("brownstone", "tenement", "storefront"):
            for seed in range(12):
                plan = plan_building(BuildingSpec(archetype, 9.0, 12.0, 4, seed))
                roof, found = plan.tiers[-1].hi[2], {}
                for f in fittings(plan):
                    found.setdefault((f.face, f.kind), []).append(f)
                parts = [(b.tag or b.role, (b.lo, b.hi)) for b in plan.parts] + [(q.tag or q.role, q.pts) for q in plan.quads]
                parts += [(s.tag, s.mesh.verts) for s in plan.solids]
                for kind, points in parts:
                    xs, ys, zs = zip(*points)
                    for face, out in (("front", -6.0 - min(ys)), ("back", max(ys) - 6.0)):
                        if out < 1e-6 or min(zs) > roof - 1e-6:
                            continue
                        held = [f for f in found[face, kind] if f.u0 < min(xs) + 1e-3 and max(xs) < f.u1 + 1e-3 and out < f.out + 1e-3]
                        # one on top of another
                        self.assertLess(min(f.z0 for f in held), min(zs) + 1e-3, (archetype, seed, kind))
                        self.assertGreater(max(f.z1 for f in held), max(zs) - 1e-3, (archetype, seed, kind))

    def test_a_solid_that_stands_out_is_in_one(self):
        """One made with the operations of core/mesh.py, as nothing on a wall under the roof is yet."""
        plan = plan_building(BuildingSpec("tenement", 9.0, 12.0, 4, 1))
        plan = replace(plan, solids=(*plan.solids, Solid(box((1.0, -6.3, 5.0), (2.0, -6.0, 5.5), "trim"), "clock")))
        self.assertEqual([astuple(f) for f in fittings(plan) if f.kind == "clock"], [("front", "clock", 1.0, 2.0, 5.0, 5.5, 0.3)])

    def test_a_box_is_no_larger_than_what_is_in_it(self):
        """A stoop's steps are not a block as deep as the stoop, nor a ladder as wide as its escape."""
        house = fittings(plan_building(BuildingSpec("tenement", 9.0, 14.0, 5, 3)))
        ladder, platform = [f for f in house if (f.face, f.kind) == ("front", "escape")][:2]
        self.assertLess(ladder.u1 - ladder.u0, 0.5)
        self.assertGreater(platform.u1 - platform.u0, 4.0)
        steps = [f.out for f in fittings(plan_building(BuildingSpec("brownstone", 6.5, 14.0, 4, 5))) if f.kind == "stoop"]
        self.assertGreater(max(steps), 3.0 * min(steps))

    def test_only_a_row_building_has_them(self):
        self.assertIsNone(plan_to_dict(plan_building(BuildingSpec("glass_tower", 30.0, 30.0, 20, 1)))["fittings"])
        self.assertTrue(plan_to_dict(plan_building(BuildingSpec("brownstone")))["fittings"])


class StreetTests(unittest.TestCase):
    def test_every_seed_keeps_the_street_rules(self):
        """The sweep: seeds at the default spec, `drawn_specs`, and every option forced on. Each plans
        without raising and keeps `street_problem`'s rules."""
        start = time.time()
        specs = [s for name in ROW for s in (*(BuildingSpec(name, seed=k) for k in range(SWEEP_SEEDS)),
                                             *drawn_specs(name, DRAWN_SPECS, 28))]
        for spec in specs:
            self.assertIsNone(check(spec), spec)
        forced = [*_forced_fronts(), *_narrow_fronts()]
        for name, options, spec in forced:
            with mock.patch.dict(STYLES, {name: replace(STYLES[name], **options)}):
                self.assertIsNone(check(spec), (spec, options))
        print(f"sweep: {len(specs) + len(forced)} plans in {time.time() - start:.1f} s", file=sys.stderr)

    def test_forced_options_are_built(self):
        """On a lot with room for it, what the seed asks for is what it gets."""
        for name in ROW:
            st = STYLES[name]
            for field, table in OPTIONS.items():
                for option in dict.fromkeys(getattr(st, table)):
                    if option == "none":
                        continue
                    forced = {table: (option,), "shutter_chance": 0.0, "escape_chance": 0.0}
                    if name == "tenement":
                        forced |= {"base_heights": (0.55,), "shops_chance": float(field in ("shops", "awnings"))}
                    if field == "surround" and name == "tenement":
                        forced |= {"shops_chance": 1.0}      # the higher ground storey has room for a gable
                    with mock.patch.dict(STYLES, {name: replace(st, **forced)}):
                        built = [getattr(plan_building(BuildingSpec(name, 14.0, 14.0, 4, seed)).variants, field)
                                 for seed in range(4)]
                    got = any(option in b if isinstance(b, tuple) else option == b for b in built)
                    self.assertTrue(got, (name, field, option, built))

    def test_a_front_too_narrow_for_two_shops_has_one(self):
        """Every front that asks for shops, under a lobby's height, has one with a door of its own."""
        for name, options, spec in _narrow_fronts():
            with mock.patch.dict(STYLES, {name: replace(STYLES[name], **options, shutter_chance=0.0)}):
                shops = plan_building(spec).shops
            self.assertTrue(shops and all(shop.door_u1 - shop.door_u0 > 0.85 for shop in shops), spec)

    def test_neighbours_have_different_ground_floors(self):
        """Six seeds in a row: six different shop fronts, and six different ways in to a brownstone."""
        for first in (0, 6, 12, 18):
            shops, ways = set(), set()
            for seed in range(first, first + 6):
                plan = plan_building(BuildingSpec("storefront", 9.0, 14.0, 4, seed))
                shops.add(tuple((s.layout, s.riser, s.transom, s.sign, s.awning) for s in plan.shops))
                v = plan_building(BuildingSpec("brownstone", 6.5, 14.0, 4, seed)).variants
                ways.add((v.stoop, v.railing, v.base_height, v.door, v.door_style, v.transom, v.surround))
            self.assertEqual((len(shops), len(ways)), (6, 6), first)

    def test_the_rules_catch_what_they_are_for(self):
        """Each rule fails on a plan broken in its own way."""
        with mock.patch.dict(STYLES, {"storefront": replace(STYLES["storefront"], awnings=("open",),
                                                            shutter_chance=0.0, escape_chance=0.0)}):
            shop = plan_building(BuildingSpec("storefront", 9.0, 14.0, 4, 2))
        with mock.patch.dict(STYLES, {"brownstone": replace(STYLES["brownstone"], surrounds=("hood",))}):
            stoop = plan_building(BuildingSpec("brownstone", 6.5, 14.0, 4, 4))

        def moved(plan, tag, by, some=lambda q: True):
            return replace(plan, quads=tuple(
                replace(q, pts=tuple(tuple(c + d for c, d in zip(p, by)) for p in q.pts))
                if q.tag == tag and some(q) else q for q in plan.quads))

        capless = replace(shop, quads=tuple(q for q in shop.quads if not (
            q.tag == "course" and len({round(p[0], 5) for p in q.pts}) == 1 and q.pts[0][0] < 0)))
        cases = ((moved(shop, "awning", (0, 0, -0.5)), "too low"),
                 (moved(shop, "lamp", (0, -0.3, 0)) if shop.variants.signs[0] == "lamps" else
                  moved(shop, "sign", (0, -0.3, 0)), "held by nothing"),
                 (moved(shop, "course", (0, 0, -0.3)), "runs through"),
                 (moved(shop, "course", (0, 0, 1.6)), "in front of the window"),
                 (moved(shop, "sign", (0, 0, -0.5)), "in front of the hole"),
                 (moved(stoop, "stoop", (0.9, 0, 0)), "in the way of the door"),
                 (replace(shop, shops=tuple(replace(s, door_u0=0.0, door_u1=0.0) for s in shop.shops)), "too small"),
                 (replace(stoop, stoop=replace(stoop.stoop, u1=stoop.stoop.u1 - 0.1)), "covers"),
                 (replace(shop, openings=tuple(replace(o, u1=o.u0 + 0.3) for o in shop.openings)), "is a slit"),
                 (capless, "open at an end"),
                 (replace(stoop, stoop=replace(stoop.stoop, out=9.0)), "covers"))
        for broken, words in cases:
            boxes, quads = _tags(broken)
            found = (_awning_problem(broken), _stoop_problem(broken, boxes), _door_problem(broken, boxes),
                     _apart_problem(broken, boxes), _view_problem(broken, boxes), _width_problem(broken),
                     _held_problem(broken, boxes), _end_problem(broken, quads))
            self.assertIn(words, " ".join(map(str, filter(None, found))), words)
        side = plan_building(BuildingSpec("storefront", 9.0, 14.0, 3, 0, left="plain"))
        near = next(o for o in side.openings if o.face == "left" and o.u0 < -5.5)
        self.assertIn("behind the corner", str(_corner_problem(replace(side, openings=(
            *side.openings, replace(near, face="front", u0=0.1 - 4.5, u1=1.0 - 4.5))))))
        for plan in (shop, stoop):
            boxes, quads = _tags(plan)
            self.assertIsNone(street_problem(plan))
            for f in fields(plan.variants):
                said = getattr(plan.variants, f.name)
                wrong = "wrong" if isinstance(said, str) else not said if isinstance(said, bool) else (
                    (*said, 7) if isinstance(said, tuple) else said + 3)
                self.assertIsNotNone(_variant_problem(
                    replace(plan, variants=replace(plan.variants, **{f.name: wrong})), boxes, quads), f.name)


    def test_a_water_table_ends_at_the_steps(self):
        """It stops at the outer sides of a straight stoop and of a side one, on the parlor floor and over a
        lobby's; one that runs on over the landing is flagged."""
        def through(walls, line, back, role, tag, gap=None, fine=WHOLE):
            return run(walls, line, back, role, tag, fine=fine)

        for name, kind, floors in (("brownstone", "straight", 8), ("brownstone", "straight", 4), ("brownstone", "side", 4),
                                   ("tenement", "straight", 4)):
            style = replace(STYLES[name], stoops=(kind,), base_heights=(max(STYLES[name].base_heights),), shops_chance=0.0)
            with mock.patch.dict(STYLES, {name: style}):
                spec = BuildingSpec(name, seed=1, floors=floors)
                plan = plan_building(spec)
                with mock.patch("families.buildings.plan.run", through):
                    broken = plan_building(spec)
            self.assertEqual(plan.stoop.kind, kind)
            self.assertIsNone(one_plane_problem(plan), spec)
            self.assertIn("shares a plane with another face", str(found := one_plane_problem(broken)), spec)
            self.assertEqual({found.part, found.detail.split(",")[0]}, {"stoop", "water_table"}, spec)
            wall, door = -spec.depth / 2, next(o for o in plan.openings if o.kind == "door")
            pieces = {(min(xs), max(xs)) for q in plan.quads if q.tag == "water_table" for xs in [[p[0] for p in q.pts]]
                      if max(xs) - min(xs) > 1e-6}
            self.assertEqual(len(pieces), 2, spec)
            (_, left), (right, _) = sorted(pieces)
            self.assertAlmostEqual(left + right, 2 * door.uc)
            # its ends lie against stone that is there from under the moulding to its top
            low, high = plan.stoop.height + WATER_TABLE[0][1], plan.stoop.height
            for u in (left, right):
                flank = [q.pts for q in plan.quads if q.tag == "stoop" and all(abs(p[0] - u) < 1e-6 for p in q.pts)
                         and min(p[1] for p in q.pts) < wall - 0.13 and max(p[1] for p in q.pts) > wall - 1e-6]
                self.assertLess(min(p[2] for pts in flank for p in pts), low, spec)
                self.assertGreater(max(p[2] for pts in flank for p in pts), high - 1e-6, spec)

    def test_faces_of_one_material_in_one_plane_are_flagged(self):
        """A jamb that goes on down through the block at its foot has its sides in the block's."""
        with mock.patch.dict(STYLES, {"brownstone": replace(STYLES["brownstone"], surrounds=("architrave",))}):
            plan = plan_building(BuildingSpec("brownstone", seed=4))
        door = next(o for o in plan.openings if o.kind == "door")

        def lowered(q):
            zs = [p[2] for p in q.pts]
            jamb = q.tag == "surround" and abs(min(zs) - door.z0 - 0.22) < 1e-6 and max(zs) > door.z0 + 1.0
            return replace(q, pts=tuple((x, y, door.z0 if z == min(zs) else z) for x, y, z in q.pts)) if jamb else q
        self.assertIsNone(street_problem(plan))
        found = street_problem(replace(plan, quads=tuple(map(lowered, plan.quads))))
        self.assertEqual(found.part, "surround")
        self.assertIn("surround, ", found.detail)

    def test_a_surround_keeps_out_of_the_steps_planes_at_every_width(self):
        """Each centimetre over a whole bay of the narrowest bays and of the widest, with pilasters (a pediment's as well) and jambs (a
        hood's as well) beside every railing: they share no plane with the steps, nor come so near one that they flicker."""
        class Drawn(Exception):
            """The street side's first parts are there: the rest of the plan is not needed."""

        class Until(Sketch):
            def draw(self, make, *args):
                if self.quads and self.quads[-1].tag in ("stoop", "under_door"):
                    raise Drawn(self)
                return super().draw(make, *args)

        def problem(spec):
            with mock.patch("families.buildings.plan.Sketch", Until), self.assertRaises(Drawn) as stop:
                plan_building(spec)
            # what is by the wall and over the landing, where a surround is
            quads = [q for q in stop.exception.args[0].quads if q.tag in ("surround", "stoop")
                     and -spec.depth / 2 - max(p[1] for p in q.pts) < HOOD_OUT
                     and max(p[2] for p in q.pts) > max(STYLES[spec.archetype].base_heights) + 1e-6]
            tags = {q.tag for q in quads}
            if not {"surround", "stoop"} <= tags:
                return f"built only {sorted(tags)}"
            found = plane_problem(SimpleNamespace(tiers=(), parts=(), solids=(), rooftop=(), quads=quads), alike=True)
            if found:
                return str(found)
            # sides on the wall, each over the height it has: (x, foot, top)
            sides = {tag: {(round(min(xs), 5), min(zs), max(zs)) for q in quads if q.tag == tag
                           for xs, ys, zs in [list(zip(*q.pts))]
                           if max(xs) - min(xs) < 1e-6 and -spec.depth / 2 - max(ys) < 0.1} for tag in ("surround", "stoop")}
            return next((f"{abs(x - at):.4f} m between two sides at {x}" for x, a, b in sides["surround"]
                         for at, c, d in sides["stoop"] if abs(x - at) < APART - 1e-4 and min(b, d) - max(a, c) > 1e-3), None)

        def cases(name):
            return [(s, d, r) for d in dict.fromkeys(STYLES[name].doors) for s in ("pilasters", "architrave") for r in steps.NEWEL]

        def forced(name, case, kind):
            surround, door, railing = case
            return mock.patch.dict(STYLES, {name: replace(
                STYLES[name], surrounds=(surround,), doors=(door,), railings=(railing,), stoops=(kind,), shops_chance=0.0,
                base_heights=(max(STYLES[name].base_heights),))})

        for name in ("brownstone", "tenement"):
            widest = round(100 * STYLES[name].max_width)
            bay = widest // 3 if name == "brownstone" else 250
            kinds = tuple(dict.fromkeys(STYLES[name].stoops))
            for k, case in enumerate(every := cases(name)):
                # every case at each width with the narrowest bays, a case each in turn with the widest; the kinds of steps go round
                widths = (*range(round(100 * WIDTH_MIN), 640), *range(widest - bay + k, widest + 1, len(every)))
                for turn, kind in enumerate(kinds):
                    with forced(name, case, kind):
                        for cm in widths[turn::len(kinds)]:
                            self.assertIsNone(problem(BuildingSpec(name, cm / 100, seed=1)), (name, cm, case, kind))
        # and it sees a surround that takes no notice of the steps
        with mock.patch("families.buildings.plan.sides", lambda *_: ()):
            for cm, railing in ((412, "balustrade"), (416, "solid"), (618, "balustrade"), (624, "solid"), (632, "solid")):
                with forced("brownstone", ("pilasters", "single", railing), "straight"):
                    self.assertIsNotNone(problem(BuildingSpec("brownstone", cm / 100, seed=1)), cm)

    def test_the_bar_under_a_transom_meets_the_glass(self):
        """Its top and its underside end where the face of the glass over it stands: no slot between, and nothing past it."""
        for seed in range(12):
            plan = plan_building(BuildingSpec("storefront", seed=seed))
            for level in range(3):
                quads = [q for q in drawn(plan, level)[1] if q.tag == "shop"]
                for shop in plan.shops:
                    if shop.transom == "none":
                        continue
                    light = shop.head - TRANSOM
                    own = [(q.role, *zip(*q.pts)) for q in quads if all(shop.u0 - 1e-3 < p[0] < shop.u1 + 1e-3 for p in q.pts)]
                    panes = {round(max(ys), 5) for role, _, ys, zs in own if role == "glass" and min(zs) > light}
                    tops = {round(max(ys), 5) for _, _, ys, zs in own if min(zs) > light + 0.079 and max(zs) < light + 0.081}
                    under = {round(max(ys), 5) for _, _, ys, zs in own if max(zs) - min(zs) < 1e-6
                             and abs(zs[0] - light) < 1e-6 and min(ys) < min(panes) - 1e-3}
                    self.assertEqual((len(panes), tops, under), (1, panes, panes), (seed, level))

    def test_a_landings_walls_run_into_their_newels(self):
        """Each end of a landing's walls and of a flight's sides that is not at the house is closed, and one up on a landing is inside
        the shaft of a newel, at every level; one that stops short of the shaft is flagged."""
        def loose(kind, railing):
            ends, shafts, found = [], [], []
            cheek, newel = steps._cheek, steps._newel

            def seen_cheek(art, u, line, foot, railing):
                before = len(art.quads)
                cheek(art, u, line, foot, railing)
                for k in (0, -1):
                    ground = k and foot[k][1] == 0.0
                    ends.append((art.wall.at(u, line[k][0]), ground, art.quads[before:]))

            def seen_newel(art, u, off, foot, railing):
                shafts.append(art.wall.at(u, off))
                newel(art, u, off, foot, railing)

            forced = replace(STYLES["brownstone"], stoops=(kind,), railings=(railing,))
            with (mock.patch.dict(STYLES, {"brownstone": forced}), mock.patch.object(steps, "_cheek", seen_cheek),
                  mock.patch.object(steps, "_newel", seen_newel)):
                for seed in range(3):
                    plan = plan_building(BuildingSpec("brownstone", 9.0, seed=seed))
                    self.assertEqual((plan.stoop.kind, plan.stoop.railing), (kind, railing))
                    for level in range(3):
                        ends.clear(), shafts.clear()
                        if level:
                            drawn(plan, level)
                        else:
                            plan = plan_building(plan.spec)
                        self.assertEqual((len(ends), len(shafts)), (4, 2) if kind == "straight" else (6, 3))
                        for (x, y), ground, quads in ends:
                            closed = any(any(all(abs(p[k] - at) < 1e-6 for p in q.pts) and
                                             max(p[1 - k] for p in q.pts) - min(p[1 - k] for p in q.pts) > steps.STONE - 1e-6
                                             for k, at in enumerate((x, y))) for q in quads)
                            if railing == "balustrade":         # the rail over it is as wide as the shaft: closed as well
                                closed = closed and any(
                                    any(all(abs(p[k] - at) < 1e-6 for p in q.pts) and
                                        abs(max(p[1 - k] for p in q.pts) - min(p[1 - k] for p in q.pts) - 0.18) < 1e-6
                                        for k, at in enumerate((x, y))) for q in quads)
                            house = y > -plan.spec.depth / 2 - 1e-6
                            held = ground or any(
                                max(abs(x - a), abs(y - b)) < steps.SHAFT[railing] - 1e-6 for a, b in shafts)
                            if not (house or closed and held):
                                found.append((seed, level, x, y, closed, held))
            return found

        for kind in ("straight", "side"):
            for railing in steps.NEWEL:
                self.assertEqual(loose(kind, railing), [], (kind, railing))
        with mock.patch.object(steps, "INTO", -0.012):
            self.assertTrue(loose("side", "solid"))
        ramp = Art.ramp

        def open_rail(art, u0, u1, top, foot, role, keep=STEP_FACES):
            return ramp(art, u0, u1, top, foot, role, tuple(k for k in keep if k != "in" or u1 - u0 > 0.19))
        with mock.patch.object(Art, "ramp", open_rail):
            self.assertTrue(loose("side", "balustrade"))

    def test_no_part_floats(self):
        """Every kind of part, 1.3 m off what holds it, is flagged, and so is one that HELD lacks: raised,
        or, for what a flat wall holds at any height, pulled out from it."""
        plans = [plan_building(BuildingSpec(name, 9.0, 14.0, floors, seed))
                 for name in ROW for floors in (4, 9) for seed in range(20)]
        self.assertEqual(set(HELD), set(JOINED))
        raised = ("door", "shop", "pier", "stoop", "under_door", "cornice", "teeth", "parapet", "raised",
                  "side_parapet", "side_coping", *KINDS)
        for tag in HELD:
            plan = next(p for p in plans if tag in _tags(p)[0])

            out, up = (0.0, 1.3) if tag in raised else (1.3, 0.0)

            def off(p):
                if tag == "old_neighbour":      # it hangs in the relief of a side wall, as long as the wall
                    return p[0] + 1.3 if p[0] < 0 else p[0] - 1.3, p[1], p[2]
                return p[0], p[1] - out, p[2] + up
            broken = replace(
                plan, parts=tuple(replace(b, lo=off(b.lo), hi=off(b.hi)) if b.tag == tag else b for b in plan.parts),
                quads=tuple(replace(q, pts=tuple(map(off, q.pts))) if q.tag == tag else q for q in plan.quads),
                solids=tuple(replace(s, mesh=replace(s.mesh, verts=tuple(map(off, s.mesh.verts)))) if s.tag == tag else s
                             for s in plan.solids))
            self.assertIsNone(_held_problem(plan, _tags(plan)[0]), plan.spec)
            found = _held_problem(broken, _tags(broken)[0])
            self.assertIsNotNone(found, tag)
            self.assertIn("held by nothing", found.rule)
        self.assertIn("not in HELD", str(_held_problem(plan, {"flagpole": [((0, 0, 0), (1, 1, 1))]})))


def wide_run(count, seed):
    """`count` drawn specs of the row styles, none of them the sweep's, on every core; the ones
    that fail."""
    specs = [s for name in ROW for s in drawn_specs(name, -(-count // len(ROW)), seed)]
    with multiprocessing.Pool() as pool:
        return len(specs), [(s, p) for s, p in zip(specs, pool.imap(check, specs, 8)) if p]


if __name__ == "__main__":
    total, failed = wide_run(int(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 1)
    for spec, problem in failed:
        print(problem[:300], spec)
    print(f"{len(failed)} of {total} specs fail")
    sys.exit(bool(failed))
