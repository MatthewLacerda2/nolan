"""Tests for the family contract (tools/contract.py), without Blender: what each check flags
and passes. Run with the system's Python:

    make test-pure T=tests/pure_contract.py

A sidecar's keys need a built asset: tests/test_generate.py.
"""
import os
import shutil
import tempfile
import types
import unittest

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
                       triangle_targets=print)
        problems = contract.check_family("fake", fake)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("--seed", problems[0])

    def test_a_family_missing_a_name_is_flagged(self):
        fake = _family(DESCRIPTION="x", add_arguments=lambda p: None, generate=print)
        problems = contract.check_family("fake", fake)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("triangle_targets", problems[0])

    def test_every_family_has_a_seed_sweep(self):
        for name in contract.families():
            self.assertEqual(contract.check_sweep(name), [], name)

    def test_a_family_without_a_seed_sweep_is_flagged(self):
        tmp = tempfile.mkdtemp(prefix="nolan_contract_")
        try:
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
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_no_module_draws_outside_the_streams(self):
        self.assertEqual(contract.check_modules(), [])

    def test_a_module_that_uses_random_is_flagged(self):
        for line in ("import random", "from random import Random", "import numpy.random as r",
                     "from numpy import random", "x = np.random.default_rng(1)", "import secrets",
                     "import random  # random:"):
            problems = contract.check_random(f"import math\n{line}\n", "families/fake/plan.py")
            self.assertEqual(len(problems), 1, line)
            self.assertIn("families/fake/plan.py line 2", problems[0])

    def test_streams_and_an_excused_line_pass(self):
        for source in ('"""Random numbers: random.random()."""\nfrom core.streams import streams\n',
                       "x = 'random'  # random.choice\n",
                       "import random  # random: names a scratch file, never an asset\n"):
            self.assertEqual(contract.check_random(source, "core/fake.py"), [], source)

    def test_tool_owns_its_options(self):
        self.assertLessEqual({"--seed", "--out", "--out-dir", "--count", "--preview",
                              "--view", "--blend"}, contract.tool_options())
