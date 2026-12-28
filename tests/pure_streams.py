"""Tests for the seeded streams (core/streams.py), without Blender: what a stream gives, and
that in every family each part and each choice draws from one of its own. Run with the
system's Python:

    make test-pure T=tests/pure_streams.py

The rule is held on the draws themselves, not on the meshes: `Record` notes every number a
plan takes, by the stream and the place in the code that took it. Then a few streams at a
time are moved on by a number, as if their parts had started to draw one more, and every
other stream must decide the same things with the same numbers. A choice, a `pick` or a
`chance`, must be the first number of its stream, so no two share one.

What this does not see: sizes of two parts drawn in turn (`draw` after `draw`) from one
stream in one function; a choice made by hand from a `draw` or a `share`; a place in a name
that is not the part's own, such as a running count (each repeated part has a test of its
own, `PlaceTests`); and what none of the SEEDS at the spec of FAMILIES reaches.
"""
import sys
import unittest
from collections import Counter, defaultdict
from unittest import mock

from core import streams as module
from core.streams import Stream, streams
from families.beds.kinds import KINDS as BEDS
from families.beds.plan import plan_bed
from families.beds.spec import BedSpec
from families.buildings.plan import plan_building
from families.buildings.spec import BuildingSpec
from families.buildings.styles import STYLES
from families.buildings.tower_top import UNIT_PITCH, _plant
from families.cabinets.kinds import KINDS as CABINETS
from families.cabinets.plan import plan_cabinet
from families.cabinets.spec import CabinetSpec
from families.cars.kinds import KINDS as CARS
from families.cars.plan import plan_car
from families.cars.spec import CarSpec
from families.lamps.kinds import KINDS as LAMPS
from families.lamps.plan import plan_lamp
from families.lamps.spec import LampSpec
from families.plants.kinds import KINDS as PLANTS
from families.plants.plan import plan_plant
from families.plants.spec import PlantSpec
from families.seats.makers import MAKERS as SEATS
from families.seats.makers import plan_of, spec_of
from families.seats.office import base as office_base
from families.seats.office.spec import OfficeSpec
from families.seats.office.structure import pick as pick_office
from families.seats.office.structure import plan_sizes
from families.tables.kinds import KINDS as TABLES
from families.tables.plan import plan_table
from families.tables.spec import TableSpec
from families.trees import growth
from families.trees.kinds import KINDS as TREES
from families.trees.palms.kinds import PALMS
from families.trees.palms.plan import plan_palm
from families.trees.palms.spec import PalmSpec
from families.trees.plan import plan_tree
from families.trees.spec import TreeSpec
from families.vessels.kinds import KINDS as VESSELS
from families.vessels.recipes import recipe_of
from families.vessels.spec import VesselSpec
from tests.sweep import sweep_problems
from tools import contract

SEEDS = 24          # per kind; what one seed's choices never reach, another's do
# but for the trees, whose plans take seconds, and the bushes: their species are data, so another kind reaches no other draw; and
# the seats and the lamps, whose plans are quick and whose many builds have streams that few seeds open
OWN = {"trees": 6, "plants": 8, "seats": 96, "lamps": 96}
SHARE = 3           # a seed moves one in so many of its streams, so each is moved a few times


def _cabinet(kind, seed):
    plan_cabinet(CabinetSpec(kind, seed))


def _car(kind, seed):
    plan_car(CarSpec(kind, seed))


def _building(kind, seed):
    tower = STYLES[kind].layout != "row"
    plan_building(BuildingSpec(kind, *((24, 28, 16) if tower else (12, 18, 5)), seed))


def _vessel(kind_and_form, seed):
    spec = VesselSpec(kind_and_form[0], seed, form=kind_and_form[1])
    recipe_of(spec).plan(spec)


def _tree(kind, seed):
    palm = PALMS.get(kind)
    if palm:                # one that bears fruit and has a skirt, where its kind does
        plan_palm(PalmSpec(kind, seed, fruit=True if palm.fruit else None, dead="skirt" if "skirt" in palm.dead else None))
        return
    # the thinnest: the same parts, fewer of each; in autumn, whose draws are a summer tree's and its own
    plan_tree(TreeSpec(kind, seed, dbh=TREES[kind].dbh[0], site=("street", "park")[seed % 2], season="autumn"))


def _plant_of(kind, seed):
    plan_plant(PlantSpec(kind, seed, season="autumn"))


def _seat(kind, seed):
    plan_of(spec_of(kind, seed=seed))


def _bed(kind, seed):
    plan_bed(BedSpec(kind, seed))


def _table(kind, seed):
    plan_table(TableSpec(kind, seed))


def _lamp(kind, seed):
    plan_lamp(LampSpec(kind, seed))


# family: (what plans one seed of a kind, its kinds), one family a line; each has its test in FamilyTests
FAMILIES = {
    "beds": (_bed, BEDS),
    "buildings": (_building, STYLES),
    "cabinets": (_cabinet, CABINETS),
    "cars": (_car, CARS),
    "lamps": (_lamp, LAMPS),
    "plants": (_plant_of, PLANTS),
    "seats": (_seat, SEATS),
    "tables": (_table, TABLES),
    "trees": (_tree, (*reversed(TREES), *PALMS)),   # the slowest first, the elm, so that no process is left with it at the end
    "vessels": (_vessel, [(kind, form) for kind, row in VESSELS.items() for form in row.rows]),
}


# functions that plan the same parts again by design, so each run may open its streams once more
REPLANNED = {
    "plan_body": "vessels: the same body at another scale, to bring its capacity into range",
    "plan_section": "vessels: the same section again, with rows of points where a handle meets it",
    "plan_handle": "vessels: the same handle higher up, where it would touch the saucer",
    "_reaching": "trees: the same limbs, longer, where they would make a crown much narrower than its envelope",
    "_from_roots": "plants: a climber's growth again without a root, or a step, that would run through a thick stem",
    "_stretched": "lamps: the same lamp with its arm out, to make its foot heavy enough",
    "_layout": "cars: the same layout again, once a short tail has moved the rear glass",
}


def _caller():
    """The nearest place in the code outside core/streams.py: its function, and where in it."""
    frame = sys._getframe(2)
    while frame.f_code.co_filename == module.__file__ or frame.f_code.co_name == "chosen":
        frame = frame.f_back
    code = frame.f_code
    return f"{code.co_filename}:{code.co_qualname.split('.<locals>')[0]}", (code.co_firstlineno, frame.f_lasti)


def _replan():
    """The run of a function of REPLANNED that the code is in, if it is in one."""
    frame = sys._getframe(2)
    while frame and frame.f_code.co_name not in REPLANNED:
        frame = frame.f_back
    return frame


class Record:
    """What a plan draws. The streams in `moved` are first moved on by one number, in
    every place they repeat."""

    def __init__(self, plan, moved=()):
        self.draws = {}                     # (stream, place in the code, nth there) -> (nth draw, number)
        self.functions = defaultdict(set)   # name less its place in the asset -> who uses it
        self.problems = []
        opened_in = Counter()               # (stream, run of a REPLANNED function) -> times
        real_init, real_share, record = Stream.__init__, Stream.share, self

        def opened(stream, family, kind, name, seed):
            real_init(stream, family, kind, name, seed)
            stream.taken, stream.places = 0, Counter()
            opened_in[name, seed, _replan()] += 1
            if _base(name) in moved:
                real_share(stream)

        def share(stream):
            function, place = _caller()
            number = real_share(stream)
            key = (stream.name, (function, place), stream.places[function, place])
            stream.places[function, place] += 1
            record.functions[_base(stream.name)].add(function)
            if record.draws.setdefault(key, (stream.taken, number)) != (stream.taken, number):
                record.problems.append(f"{stream.name!r} opened again draws other numbers in {function}")
            stream.taken += 1
            return number

        def first(choose):
            def chosen(stream, *args):
                if stream.taken:
                    record.problems.append(f"{stream.name!r}: a choice in {_caller()[0]} comes after another number "
                                           f"of its stream: give each choice a stream of its own")
                return choose(stream, *args)
            return chosen

        with (mock.patch.object(Stream, "__init__", opened), mock.patch.object(Stream, "share", share),
              mock.patch.object(Stream, "pick", first(Stream.pick)),
              mock.patch.object(Stream, "chance", first(Stream.chance))):
            plan()
        self.problems += [f"{name!r} (seed {seed}) is opened {n} times in one plan, for the same numbers: give a "
                          f"part that repeats its place in the name, two things two names, and list what plans the "
                          f"same part again in REPLANNED"
                          for (name, seed, _), n in opened_in.items() if n > 1]
        self.problems += [f"{name!r} serves more than one part: {sorted(who)} draw from it"
                          for name, who in self.functions.items() if len(who) > 1]


def _base(name):
    return name.partition(":")[0]


def _changed(before, after, moved):
    """The streams not in `moved` of which some draw is not the number it was."""
    return sorted({key[0] for key, drawn in after.draws.items()
                   if _base(key[0]) not in moved and before.draws.get(key, drawn) != drawn})


def stream_problems(plan, seeds=SEEDS):
    """What in `plan(seed)` keeps a part from having a stream of its own. Each seed moves those
    of its streams that were moved least."""
    problems, times, order = [], Counter(), {}
    for seed in range(seeds):
        before = Record(lambda: plan(seed))
        problems += before.problems
        for (name, place, nth), (taken, _) in before.draws.items():
            first = order.setdefault((_base(name), place, nth), taken)
            if first != taken:
                problems.append(f"{name!r}: the draw in {place[0]} is number {first + 1} of one seed and "
                                f"number {taken + 1} of seed {seed}: draw what is only sometimes needed "
                                f"last, or from a stream of its own")
        names = {_base(name) for name, _, _ in before.draws}
        times.update(dict.fromkeys(names, 0))
        moved = sorted(names, key=lambda n: (times[n], n))[:len(names) // SHARE + 1]
        times.update(moved)
        after = Record(lambda: plan(seed), moved)
        problems += after.problems
        problems += [f"one more draw of {' or '.join(map(repr, moved))} changes what {other!r} draws "
                     f"(seed {seed})" for other in _changed(before, after, moved)]
    problems += [f"{name!r} was never moved: lower SHARE" for name, n in times.items() if not n]
    return sorted(set(problems))


def _kind_problems(job):
    family, kind = job
    return stream_problems(lambda seed: FAMILIES[family][0](kind, seed), OWN.get(family, SEEDS))


class FamilyTests(unittest.TestCase):
    """Every part draws from its own stream: a test for each family, written out, so that CI deals
    them out over its parts (tools/run_tests.py)."""

    def check(self, family):
        found = sweep_problems(_kind_problems, [(family, kind) for kind in FAMILIES[family][1]], chunk=1)
        self.assertFalse(found, "\n".join(f"{job}: {p}" for job, problems in found for p in problems[:5]))

    def test_no_family_is_left_out(self):
        self.assertEqual(sorted(FAMILIES), sorted(contract.families()),
                         "add the new family to FAMILIES: what plans one seed of a kind, and its kinds")
        for family in FAMILIES:
            with mock.patch.object(self, "check") as check:
                getattr(self, f"test_streams_of_{family}", lambda: None)()
            self.assertEqual(check.mock_calls, [mock.call(family)],
                             f"add test_streams_of_{family} to FamilyTests, which calls self.check({family!r})")

    def test_streams_of_beds(self):
        self.check("beds")

    def test_streams_of_buildings(self):
        self.check("buildings")

    def test_streams_of_cabinets(self):
        self.check("cabinets")

    def test_streams_of_cars(self):
        self.check("cars")

    def test_streams_of_lamps(self):
        self.check("lamps")

    def test_streams_of_plants(self):
        self.check("plants")

    def test_streams_of_seats(self):
        self.check("seats")

    def test_streams_of_tables(self):
        self.check("tables")

    def test_streams_of_trees(self):
        self.check("trees")

    def test_streams_of_vessels(self):
        self.check("vessels")


class PlaceTests(unittest.TestCase):
    """A part that repeats hangs on its own place, not on how many are drawn before it: with
    other storeys, and the setbacks they move, each that stays decides what it did."""
    FLOORS = {"brownstone": (3, 4, 5), "deco_setback": (14, 15, 16, 17), "glass_tower": (16, 17, 18, 24)}

    def _pairs(self, kind):
        """Plans of a dozen seeds, each beside the same with more floors."""
        size = (12, 18) if STYLES[kind].layout == "row" else (24, 28)
        for seed in range(12):
            plans = [plan_building(BuildingSpec(kind, *size, floors, seed))
                     for floors in self.FLOORS.get(kind, (4, 5, 6))]
            yield from zip(plans, plans[1:])

    def test_other_storeys_leave_the_windows_that_stay_alone(self):
        for kind, style in STYLES.items():
            dressed = 0
            for low, high in self._pairs(kind):
                stays = {(o.face, round(o.u0, 4), round(o.z0, 4)): o for o in high.openings}
                for o in low.openings:
                    same = stays.get((o.face, round(o.u0, 4), round(o.z0, 4)))
                    if same:
                        self.assertEqual((o.kind, o.blind), (same.kind, same.blind), (low.spec, o))
                        dressed += o.blind > 0
                        if abs(o.z1 - same.z1) < 1e-4:      # else one may be too low for the unit
                            self.assertEqual(o.air_conditioner, same.air_conditioner, (low.spec, o))
            if style.blind_share[1] > 0:
                self.assertGreater(dressed, 40, kind)

    def test_other_storeys_leave_the_ground_floor_alone(self):
        """Its shops, and a glass tower's lobby: the service doors and the stone bays."""
        def lobby(plan):
            below = plan.storeys[0][1] - 0.36       # the hall's head; the slab is above it
            return {(q.role, q.tag, q.pts) for q in plan.quads if all(z < below for _, _, z in q.pts)}
        for kind in STYLES:
            for low, high in self._pairs(kind):
                self.assertEqual(low.shops, high.shops, low.spec)
                if kind == "glass_tower":
                    self.assertTrue(lobby(low))
                    self.assertEqual(lobby(low), lobby(high), low.spec)

    def test_other_storeys_leave_the_roof_alone(self):
        """While the building stays a walk-up: over that it has a lift and a tank."""
        for kind in ("brownstone", "tenement", "storefront"):
            for low, high in self._pairs(kind):
                self.assertTrue(low.rooftop)
                self.assertEqual(*([(p.kind, p.position[:2], p.size) for p in plan.rooftop] for plan in (low, high)),
                                 low.spec)

    def test_a_smaller_roof_leaves_the_cooling_units_that_stay_alone(self):
        def units(cols, rows, seed):
            x, y = ((n + 0.1) * UNIT_PITCH / 2 + 0.6 for n in (cols, rows))
            _, quads = _plant((-x, x, -y, y), 60.0, streams("buildings", "glass_tower", seed), 0.0)
            return {(round(sum(p[0] for p in q.pts) / len(q.pts), 3), round(sum(p[1] for p in q.pts) / len(q.pts), 3))
                    for q in quads}
        found = 0
        for seed in range(12):
            small, large = units(3, 2, seed), units(5, 4, seed)
            self.assertEqual(small, {(x, y) for x, y in large if abs(x) < 1.5 * UNIT_PITCH and abs(y) < UNIT_PITCH})
            found += len(small)
        self.assertGreater(found, 0)

    def test_a_longer_sofa_leaves_the_cloth_of_the_cushions_that_stay_alone(self):
        for seed in range(6):
            short, long = ({p.name: p.folds for p in plan_of(spec_of("sofa", seed=seed, seat="each", back="loose", place="indoor", persons=n)).parts
                            if p.role == "cushion"} for n in (2, 3))
            self.assertEqual(short, {name: long[name] for name in short})
            self.assertGreater(len(long), len(short))

    def test_a_castor_left_out_leaves_the_others_as_they_turn(self):
        def turned(count):
            with mock.patch.object(office_base, "ARMS", count):
                sizes = plan_sizes(OfficeSpec(seed=3), pick_office(OfficeSpec(seed=3)))
                parts = office_base.standing(pick_office(OfficeSpec(seed=3, headrest=False)), sizes, streams("seats", "office", 3), 0.4)
            # the way each castor's axle points
            return [tuple(round(a - b, 9) for a, b in zip(p.path[-1], p.path[0])) for p in parts if p.name.endswith("wheel 1")]
        four, five = turned(4), turned(5)
        self.assertEqual((len(four), len(five)), (4, 5))
        self.assertEqual(four, five[:4])
        self.assertEqual(len(set(five)), 5)

    def test_a_limb_cut_off_leaves_the_others_alone(self):
        """A tree's limbs, and what grows on them, hang on where each leaves its stem."""
        def lines(seed):
            return {(b.order, b.place): b.points for b in plan_tree(TreeSpec(seed=seed, season="winter")).branches if b.order}
        real = growth._limbs
        for seed in range(4):
            whole = lines(seed)
            with mock.patch.object(growth, "_limbs", lambda *args: real(*args)[1::2]):
                cut = lines(seed)
            self.assertLess(len(cut), 0.8 * len(whole))
            self.assertEqual(cut, {place: whole[place] for place in cut})


def _plan(body):
    """A plan of one seed for `stream_problems`, from a function of its streams."""
    return lambda seed: body(streams("test", "kind", seed))


def _handle(stream):
    return stream.draw((0, 1))


class CheckTests(unittest.TestCase):
    """What `stream_problems` flags, and what it passes."""

    def test_parts_with_streams_of_their_own_pass(self):
        def body(seeded):
            has_lid = seeded("lid").chance(0.5)
            rim = seeded("rim")
            rim.draw((0, 1))
            if has_lid:
                rim.draw((0, 1))        # last, so it moves nothing
            for k in range(seeded("legs").pick((2, 3, 4))):
                seeded("leg", k).draw((0, 1))
            _handle(seeded("handle"))
        self.assertEqual(stream_problems(_plan(body)), [])

    def test_a_stream_two_parts_share_is_flagged(self):
        def body(seeded):
            parts = seeded("parts")
            parts.draw((0, 1))
            _handle(parts)
        self.assertIn("'parts' serves more than one part", stream_problems(_plan(body))[0])

    def test_a_name_opened_for_two_things_is_flagged(self):
        def body(seeded):
            seeded("size").draw((0, 1))
            seeded("size").draw((0, 1))
        self.assertIn("opened 2 times", stream_problems(_plan(body))[0])

    def test_a_repeated_part_without_its_place_is_flagged(self):
        def body(seeded):
            for _ in range(3):
                seeded("leg").draw((0, 1))
        self.assertIn("'leg' (seed 0) is opened 3 times", stream_problems(_plan(body))[0])

    def test_a_second_choice_of_a_stream_is_flagged(self):
        def body(seeded):
            door = seeded("door")
            door.pick("abc")
            door.pick("de")
        self.assertIn("give each choice a stream of its own", stream_problems(_plan(body))[0])

    def test_a_part_planned_again_passes(self):
        def _layout(seeded):
            seeded("cowl").draw((0, 1))

        def body(seeded):
            _layout(seeded)
            _layout(seeded)
        self.assertEqual(stream_problems(_plan(body)), [])

    def test_an_option_that_shifts_the_draws_after_it_is_flagged(self):
        def body(seeded):
            rim = seeded("rim")
            if seeded("lid").chance(0.5):
                rim.draw((0, 1))
            rim.draw((0, 1))
        problems = stream_problems(_plan(body))
        self.assertTrue(any("changes what 'rim' draws" in p for p in problems), problems)
        self.assertTrue(any("draw what is only sometimes needed last" in p for p in problems), problems)


class StreamTests(unittest.TestCase):
    def test_same_name_and_seed_give_the_same_numbers(self):
        def numbers(family="cars", kind="sedan", seed=3, name="belt"):
            stream = streams(family, kind, seed)(name)
            return [stream.share() for _ in range(5)]
        self.assertEqual(numbers(), numbers())
        for other in ({"family": "vessels"}, {"kind": "coupe"}, {"seed": 4}, {"name": "cowl"}):
            self.assertNotEqual(numbers(), numbers(**other), other)

    def test_the_place_of_a_part_is_in_its_name(self):
        seeded = streams("buildings", "tenement", 1)
        numbers = {seeded("blind", "front", storey, bay).share() for storey in range(4) for bay in range(5)}
        self.assertEqual(len(numbers), 20)

    def test_every_call_takes_one_number(self):
        for call in (lambda s: s.draw((2, 5)), lambda s: s.chance(0.5), lambda s: s.pick("abcde"),
                     lambda s: s.pick(range(7)), lambda s: s.pick({"a": 1, "b": 2})):
            one, other = (Stream("f", "k", "n", 0) for _ in range(2))
            call(one)
            other.share()
            self.assertEqual(one.share(), other.share())

    def test_draws_keep_their_range_and_picks_their_odds(self):
        seeded = [streams("f", "k", seed)("n") for seed in range(4000)]
        drawn = [s.draw((2.0, 5.0)) for s in seeded]
        self.assertTrue(2.0 <= min(drawn) < 2.1 and 4.9 < max(drawn) < 5.0)
        for options, wanted in ((("a", "a", "b", "c"), {"a": 0.5, "b": 0.25, "c": 0.25}),
                                ({"a": 3, "b": 1.5, "c": 0, "d": 1.5}, {"a": 0.5, "b": 0.25, "c": 0.0, "d": 0.25})):
            picked = Counter(s.pick(options) for s in seeded)
            for option, share in wanted.items():
                self.assertAlmostEqual(picked[option] / len(seeded), share, delta=0.03)
        self.assertAlmostEqual(sum(s.chance(0.3) for s in seeded) / len(seeded), 0.3, delta=0.03)


if __name__ == "__main__":
    unittest.main()
