"""Tests for the family contract (tools/contract.py), without Blender: what each check flags
and passes. Run with plain Python:

    make test-pure T=tests/pure_contract.py

A sidecar's keys need a built asset: tests/test_generate.py.
"""
import argparse
import os
import types
import unittest

from core.rules import Problem, Validation
from tests.temp import temp_dir
from tools import contract


def _family(**names) -> types.ModuleType:
    module = types.ModuleType("fake")
    module.__dict__.update(names)
    return module


class ContractTests(unittest.TestCase):
    def test_every_family_keeps_the_contract(self):
        for name, family in contract.families().items():
            self.assertEqual(contract.check_family(name, family), [], name)

    def test_a_family_declaring_the_seed_is_flagged(self):
        def add_arguments(parser):
            parser.add_argument("--kind")
            parser.add_argument("--seed", type=int)
        fake = _family(DESCRIPTION="x", add_arguments=add_arguments, generate=print,
                       triangle_targets=print, validate=print)
        problems = contract.check_family("fake", fake)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("--seed", problems[0])

    def test_a_family_missing_a_name_is_flagged(self):
        fake = _family(DESCRIPTION="x", add_arguments=lambda p: None, generate=print, validate=print)
        problems = contract.check_family("fake", fake)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("triangle_targets", problems[0])

    def test_a_cycles_view_that_is_no_view_is_flagged(self):
        for views, problems in ((("close-up",), 0), (("top", "close-up"), 1)):
            found = contract.check_family("fake", _family(
                DESCRIPTION="x", add_arguments=lambda p: None, generate=print, triangle_targets=print,
                validate=print, PREVIEW_CYCLES=views))
            self.assertEqual(len(found), problems, found)

    def test_every_family_validates_each_kind_by_its_defaults_without_blender(self):
        for name, family in contract.families().items():
            self.assertEqual(contract.check_validate(name, family), [], name)

    def test_a_family_that_does_not_validate_is_flagged(self):
        size = ((0.0, 1.0),) * 3

        def needs_blender(args):
            import bpy_missing  # noqa: F401
        for validate, words in ((needs_blender, "without Blender"), (lambda args: True, "not a Validation"),
                                (lambda args: Validation("x", Problem("leg", "floats", "at 3"), size),
                                 "leg: floats")):
            fake = _family(add_arguments=lambda p: p.set_defaults(kind="x"), validate=validate)
            problems = contract.check_validate("fake", fake)
            self.assertEqual(len(problems), 1, problems)
            self.assertIn(words, problems[0])
        fake = _family(add_arguments=lambda p: p.set_defaults(kind="x"),
                       validate=lambda args: Validation("x", None, size))
        self.assertEqual(contract.check_validate("fake", fake), [])
        fake.add_arguments = lambda p: None
        self.assertIn("args.kind", contract.check_validate("fake", fake)[0])

    def test_every_family_lists_its_kinds(self):
        for name, family in contract.families().items():
            self.assertEqual(contract.check_kinds(name, family), [], name)

    def test_a_family_that_does_not_list_its_kinds_is_flagged(self):
        fake = _family(add_arguments=lambda p: p.add_argument("--species", dest="kind", choices=("oak", "elm")))
        self.assertEqual((contract.kinds(fake), contract.check_kinds("fake", fake)), (["oak", "elm"], []))
        for silent in (lambda p: p.add_argument("--kind"), lambda p: p.set_defaults(kind="oak")):
            problems = contract.check_kinds("fake", _family(add_arguments=silent))
            self.assertEqual(len(problems), 1, problems)
            self.assertIn("has no choices", problems[0])

    def test_a_family_of_more_kinds_than_its_samples_hold_is_flagged(self):
        for count, problems in ((24, []), (25, ["fake: 25 kinds and room for 24"])):
            many = [f"kind_{i}" for i in range(count)]
            found = contract.check_kinds("fake", _family(add_arguments=lambda p: p.add_argument("--kind", choices=many)))
            self.assertEqual([p[:len(problems[0])] for p in found], problems)

    def test_a_kind_that_the_defaults_do_not_make_is_flagged(self):
        def add_arguments(p):
            p.add_argument("--kind", default="oak", choices=("oak", "hedge"))
            p.add_argument("--length", type=float)

        def validate(args):
            if args.kind == "hedge" and args.length is None:
                raise ValueError("a hedge needs a length")
            return Validation(args.kind, None, ((0.0, 1.0),) * 3)
        fake = _family(add_arguments=add_arguments, validate=validate)
        problems = contract.check_validate("fake", fake)
        self.assertEqual(len(problems), 1, problems)
        for words in ("a hedge needs a length", "the default hedge", "default=None in add_arguments"):
            self.assertIn(words, problems[0])
        fake.validate = lambda args: validate(argparse.Namespace(kind=args.kind, length=args.length or 2.0))
        self.assertEqual(contract.check_validate("fake", fake), [])

    def test_every_family_has_a_seed_sweep(self):
        for name in contract.families():
            self.assertEqual(contract.check_sweep(name), [], name)

    def test_a_family_without_a_seed_sweep_is_flagged(self):
        tmp = temp_dir(self)
        path = os.path.join(tmp, "pure_fake.py")
        with open(path, "w") as f:
            f.write("class T:\n    def test_every_kind_plans(self): pass\n")
        problems = contract.check_sweep("fake", path)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("test_every_seed_", problems[0])
        self.assertIn("pure_vessels.py", problems[0])
        with open(path, "a") as f:
            f.write("    def test_every_seed_plans(self): pass\n")
        self.assertEqual(contract.check_sweep("fake", path), [])
        self.assertEqual(len(contract.check_sweep("fake", os.path.join(tmp, "none.py"))), 1)

    def test_every_family_that_makes_levels_keeps_their_contract(self):
        for name, family in contract.families().items():
            self.assertEqual(contract.check_levels(name, family), [], name)
        self.assertTrue(hasattr(contract.families()["vessels"], "level_triangles"))

    def test_levels_that_do_not_fall_or_have_no_sweep_are_flagged(self):
        def fake(levels):
            return _family(add_arguments=lambda p: p.add_argument("--kind", choices=("oak", "elm")),
                           triangle_targets=lambda args: (900, 9000),
                           level_triangles=lambda args: levels if args.kind == "oak" else (900, 300))
        tmp = temp_dir(self)
        path = os.path.join(tmp, "pure_fake_levels.py")
        with open(path, "w") as f:
            f.write("def test_every_level_holds(self): pass\n")
        self.assertEqual(contract.check_levels("fake", fake((900, 300, 90)), tmp), [])
        for levels in ((900,), (900, 900), (900, 1000), (800, 300), (900, 0), (900, 300, 90, 30)):
            problems = contract.check_levels("fake", fake(levels), tmp)
            self.assertEqual(len(problems), 1, levels)
            self.assertIn("for oak", problems[0])
        for eases, wrong in (((0.5, 0.25), 0), ((), 0), ((0.25, 0.5), 1), ((1.0,), 1), ((0.5, 0.0), 1)):
            family = fake((900, 300, 90))
            family.LEVEL_EASES = eases
            self.assertEqual(len(contract.check_levels("fake", family, tmp)), wrong, eases)
        os.remove(path)
        problems = contract.check_levels("fake", fake((900, 300, 90)), tmp)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("test_every_level_", problems[0])

    def test_a_family_that_makes_one_level_owes_nothing(self):
        plain = _family(triangle_targets=lambda args: (900, 9000))
        self.assertEqual(contract.check_levels("fake", plain), [])
        self.assertEqual(contract.level_suggestions(plain, argparse.Namespace()), (900,))

    def test_a_temp_folder_left_behind_is_flagged(self):
        for source in ("import tempfile\npath = tempfile.mkdtemp()",
                       "import tempfile\npath = tempfile.mkstemp()[1]",
                       "import tempfile as t\nmake = t.mkdtemp",
                       "\nfrom tempfile import mkdtemp as new",
                       "import tempfile\nf = tempfile.NamedTemporaryFile(delete=False)",
                       "from tempfile import TemporaryDirectory\nd = TemporaryDirectory(delete=False)",
                       "import tempfile\ntempfile.mkdtemp()    # temp-ok:"):     # no reason given
            problems = contract.check_temp(source, "tests/test_fake.py")
            self.assertEqual(len(problems), 1, source)
            self.assertIn("tests/test_fake.py, line 2", problems[0])
            self.assertIn("temp_dir(self) of tests/temp.py", problems[0])

    def test_a_temp_folder_that_is_removed_passes(self):
        for source in ("from tests.temp import temp_dir\npath = temp_dir(self)",
                       "import tempfile\nwith tempfile.TemporaryDirectory() as tmp: pass",
                       "import tempfile\nf = tempfile.NamedTemporaryFile(suffix='.glb', delete=True)",
                       "'a string that says tempfile.mkdtemp()'",
                       "import tempfile\ntempfile.mkdtemp()    # temp-ok: another process removes it"):
            self.assertEqual(contract.check_temp(source, "tests/test_fake.py"), [], source)

    def test_the_temp_folder_goes_when_its_test_ends(self):
        made = []

        class Inner(unittest.TestCase):
            def test_passes(self):
                made.append(temp_dir(self))
                with open(os.path.join(made[-1], "f"), "w") as f:
                    f.write("x")

            def test_fails(self):
                self.test_passes()
                self.fail()

        result = unittest.TestResult()
        unittest.defaultTestLoader.loadTestsFromTestCase(Inner).run(result)
        self.assertEqual((result.testsRun, len(result.failures), len(result.errors)), (2, 1, 0))
        self.assertEqual([p for p in made if os.path.exists(p)], [])
        self.assertEqual(len(set(made)), 2)

    def test_no_module_draws_outside_the_streams(self):
        self.assertEqual(contract.check_modules(), [])

    def test_a_module_that_uses_random_is_flagged(self):
        for line in ("import random", "from random import Random", "import numpy.random as r",
                     "from numpy import random", "x = np.random.default_rng(1)", "import secrets",
                     "import random  # random-ok:"):
            problems = contract.check_random(f"import math\n{line}\n", "families/fake/plan.py")
            self.assertEqual(len(problems), 1, line)
            self.assertIn("families/fake/plan.py line 2", problems[0])

    def test_streams_and_an_excused_line_pass(self):
        for source in ('"""Random numbers: random.random()."""\nfrom core.streams import streams\n',
                       "x = 'random'  # random.choice\n",
                       "import random  # random-ok: names a scratch file, never an asset\n"):
            self.assertEqual(contract.check_random(source, "core/fake.py"), [], source)

    def test_tool_owns_its_options(self):
        self.assertLessEqual({"--seed", "--out", "--out-dir", "--count", "--preview",
                              "--view", "--blend"}, contract.tool_options())
