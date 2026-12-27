"""Tests for how test files are cut into parts (tools/run_tests.py, tools/run_test.sh), without
Blender. Run with plain Python:

    make test-pure T=tests/pure_run_tests.py
"""
import glob
import os
import subprocess
import sys
import unittest

from tests.temp import temp_dir
from tools import run_tests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FAKE = """import unittest
class T(unittest.TestCase):
    def test_a(self): pass
    def test_b(self): self.fail("broken on purpose")
    def test_c(self): pass
"""


class ShareTests(unittest.TestCase):
    def assert_dealt(self, names, file, parts):
        """Every test is in one part, once."""
        dealt = [i for part in range(parts) for i in run_tests.share(names, file, part + 1, parts)]
        self.assertEqual(sorted(dealt), list(range(len(names))), (file, parts))

    def test_the_parts_hold_every_test_once(self):
        for count in range(40):
            for sweeps in (0, 1, count // 2, count):
                names = ["test_every_seed_x"] * sweeps + ["test_x"] * (count - sweeps)
                for parts in range(1, 21):
                    self.assert_dealt(names, f"none/pure_{count}.py", parts)

    def test_the_parts_of_every_file_hold_its_tests_once(self):
        files = sorted(glob.glob("tests/pure_*.py"))
        self.assertIn("tests/pure_run_tests.py", files)
        for file in files:
            names = [run_tests.name(test) for test in run_tests.load(file)]
            whole = unittest.defaultTestLoader.loadTestsFromName("tests." + os.path.basename(file)[:-3])
            self.assertEqual(len(names), whole.countTestCases(), file)
            for parts in (1, 2, 8, 20):
                self.assert_dealt(names, file, parts)

    def test_the_seed_sweeps_are_spread_over_the_parts(self):
        for parts in (2, 8, 11):
            held = [0] * parts
            for file in glob.glob("tests/pure_*.py"):
                names = [run_tests.name(test) for test in run_tests.load(file)]
                for part in range(parts):
                    mine = run_tests.share(names, file, part + 1, parts)
                    held[part] += sum(names[i].startswith(run_tests.SWEEP) for i in mine)
            self.assertGreater(sum(held), 0)
            self.assertLessEqual(max(held) - min(held), 1, held)

    def test_short_files_do_not_all_start_in_one_part(self):
        files = [f"tests/pure_{i}.py" for i in range(64)]
        for part in range(1, 9):
            self.assertLess(sum(len(run_tests.share(["test_x"], f, part, 8)) for f in files), 20)

    def test_a_part_that_is_none_is_refused(self):
        self.assertEqual(run_tests.read_part("2/8"), (2, 8))
        for text in ("", "2", "0/8", "9/8", "0/0", "2/8/9", "a/b", "-1/8"):
            with self.assertRaises(SystemExit, msg=text):
                run_tests.read_part(text)


class RunTests(unittest.TestCase):
    """tools/run_test.sh on a small file in a folder of its own."""

    def run_file(self, source, part=None):
        folder = temp_dir(self)
        os.mkdir(os.path.join(folder, "tests"))
        for name, text in (("__init__", ""), ("pure_fake", source)):
            with open(os.path.join(folder, "tests", f"{name}.py"), "w") as f:
                f.write(text)
        env = {k: v for k, v in os.environ.items() if k != "PART"} | {"PYTHON": sys.executable}
        done = subprocess.run(["sh", os.path.join(ROOT, "tools", "run_test.sh"), "tests/pure_fake.py"], cwd=folder,
                              env=env | ({"PART": part} if part else {}), capture_output=True, text=True)
        return done.returncode, done.stdout

    def test_a_failure_turns_its_part_red_and_no_other(self):
        status, said = self.run_file(FAKE)
        self.assertEqual(status, 1)
        self.assertIn("FAIL: test_b", said)
        self.assertIn("Ran 3 tests", said)
        results = [self.run_file(FAKE, f"{part}/5") for part in range(1, 6)]
        self.assertEqual(sorted(status for status, _ in results), [0, 0, 0, 0, 1])
        self.assertEqual(sum("Ran 1 test " in said for _, said in results), 3)
        self.assertEqual(sum("Ran 0 tests" in said for _, said in results), 2)

    def test_what_cannot_run_is_red_in_every_part(self):
        for source, words in (("import bpy", "imports Blender"), ("", "has no tests"),
                              ("import unittest\nboom", "NameError")):
            for part in (None, "1/3", "2/3", "3/3"):
                status, said = self.run_file(source, part)
                self.assertEqual(status, 1, (source, part))
                self.assertIn(words, said)

    def test_a_wrong_part_is_red(self):
        status, said = self.run_file(FAKE, "4/3")
        self.assertEqual(status, 1)
        self.assertIn("PART=4/3", said)
