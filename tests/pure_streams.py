"""Tests for the seeded streams (core/streams.py), without Blender: what a stream gives, and
that in every family each part and each choice draws from one of its own. Run with the
system's Python:

    make test-pure T=tests/pure_streams.py

The rule is held on the draws themselves, not on the meshes: `Record` notes every number a
plan takes, by the stream and the place in the code that took it. Then a few streams at a
time are moved on by a number, as if their parts had started to draw one more, and every
other stream must decide the same things with the same numbers.
"""
import sys
import unittest
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from unittest import mock

from core import streams as module
from core.streams import Stream, streams
from families.buildings.plan import plan_building
from families.buildings.spec import BuildingSpec
from families.buildings.styles import STYLES
from families.cars.kinds import KINDS as CARS
from families.cars.plan import plan_car
from families.cars.spec import CarSpec
from families.vessels.kinds import FORMS
from families.vessels.plan import plan_vessel
from families.vessels.spec import VesselSpec
from tools import contract

SEEDS = 24          # per kind; what one seed's choices never reach, another's do
SHARE = 8           # a seed moves one in so many of its streams, so each is moved a few times
PROCESSES = 4


def _car(kind, seed):
    plan_car(CarSpec(kind, seed))


def _building(kind, seed):
    tower = STYLES[kind].layout != "row"
    plan_building(BuildingSpec(kind, *((24, 28, 16) if tower else (12, 18, 5)), seed))


def _vessel(form, seed):
    plan_vessel(VesselSpec(form=form, seed=seed))


# family: (what plans one seed of a kind, its kinds)
FAMILIES = {"cars": (_car, CARS), "buildings": (_building, STYLES), "vessels": (_vessel, FORMS)}


def _caller():
    """The nearest place in the code outside core/streams.py: its function, and where in it."""
    frame = sys._getframe(2)
    while frame.f_code.co_filename == module.__file__:
        frame = frame.f_back
    code = frame.f_code
    return f"{code.co_filename}:{code.co_qualname.split('.<locals>')[0]}", (code.co_firstlineno, frame.f_lasti)


class Record:
    """What a plan draws. The streams in `moved` are first moved on by one number, in
    every place they repeat."""

    def __init__(self, plan, moved=()):
        self.draws = {}                     # (stream, place in the code, nth there) -> (nth draw, number)
        self.functions = defaultdict(set)   # name less its place in the asset -> who uses it
        self.openings = defaultdict(set)    # stream -> the places in the code that open it
        self.problems = []
        real_init, real_share, record = Stream.__init__, Stream.share, self

        def opened(stream, family, kind, name, seed):
            real_init(stream, family, kind, name, seed)
            stream.taken, stream.places = 0, Counter()
            record.openings[f"{name} (seed {seed})"].add(_caller())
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

        with mock.patch.object(Stream, "__init__", opened), mock.patch.object(Stream, "share", share):
            plan()
        self.problems += [f"{name} is opened in {len(at)} places of one plan, so two things take the same "
                          f"numbers: {sorted(at)}" for name, at in self.openings.items() if len(at) > 1]
        self.problems += [f"{name!r} serves more than one part: {sorted(who)} draw from it"
                          for name, who in self.functions.items() if len(who) > 1]


def _base(name):
    return name.partition(":")[0]


def _changed(before, after, moved):
    """The streams not in `moved` of which some draw is not the number it was."""
    return sorted({key[0] for key, drawn in after.draws.items()
                   if _base(key[0]) not in moved and before.draws.get(key, drawn) != drawn})


def stream_problems(plan):
    """What in `plan(seed)` keeps a part from having a stream of its own. Each seed moves those
    of its streams that were moved least."""
    problems, times, order = [], Counter(), {}
    for seed in range(SEEDS):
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
    return stream_problems(lambda seed: FAMILIES[family][0](kind, seed))


class FamilyTests(unittest.TestCase):
    def test_every_part_draws_from_its_own_stream(self):
        self.assertEqual(sorted(FAMILIES), sorted(contract.families()),
                         "add the new family to FAMILIES: what plans one seed of a kind, and its kinds")
        jobs = [(family, kind) for family, (_, kinds) in FAMILIES.items() for kind in kinds]
        with ProcessPoolExecutor(PROCESSES) as pool:
            for job, problems in zip(jobs, pool.map(_kind_problems, jobs)):
                with self.subTest(kind=job):
                    self.assertFalse(problems, "\n".join(problems[:9]))

    def test_a_new_storey_leaves_the_windows_below_alone(self):
        """A window's blind hangs on its place, not on how many are drawn before it."""
        dressed = 0
        for kind in ("tenement", "storefront", "brownstone"):
            for seed in range(12):
                low, high = (plan_building(BuildingSpec(kind, 12, 18, floors, seed)) for floors in (4, 5))
                above = {(o.face, round(o.u0, 4), round(o.z0, 4)): o for o in high.openings}
                for o in low.openings:
                    same = above.get((o.face, round(o.u0, 4), round(o.z0, 4)))
                    if o.kind == "window" and same:
                        self.assertEqual(o.blind, same.blind, (low.spec, o))
                        dressed += o.blind > 0
        self.assertGreater(dressed, 100)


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
        self.assertIn("opened in 2 places", stream_problems(_plan(body))[0])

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
