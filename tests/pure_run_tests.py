"""Tests for how test files are cut into parts (tools/run_tests.py, tools/run_test.sh), without
Blender. Run with plain Python:

    make test-pure T=tests/pure_run_tests.py
"""
import os
import re
import subprocess
import sys
import unittest
from unittest import mock

from tests.temp import temp_dir
from tools import run_tests, test_seconds

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FAKE = """import unittest
class T(unittest.TestCase):
    def test_a(self): pass
    def test_b(self): self.fail("broken on purpose")
    def test_c(self): pass
"""


class DealTests(unittest.TestCase):
    def test_the_parts_of_every_file_hold_its_tests_once(self):
        """Whatever the seconds say. The Blender files are only read, as each part reads them."""
        folder = {}
        for file, test in run_tests.tests_in("tests"):
            folder.setdefault(file, []).append(test)
        self.assertIn("pure_run_tests.py", folder)
        self.assertIn("test_repeat.py", folder)
        for file in folder:
            if file.startswith("pure_"):
                folder[file] = [run_tests.name(test) for test in run_tests.load(f"tests/{file}")]
                whole = unittest.defaultTestLoader.loadTestsFromName("tests." + file[:-3])
                self.assertEqual(len(folder[file]), whole.countTestCases(), file)
        gone = {("pure_gone.py", "GoneTests.test_gone"): 1e6}
        for took in ({}, gone, run_tests.seconds_in("tests"), {key: 5.0 for key in run_tests.tests_in("tests")[::3]}):
            with mock.patch.object(run_tests, "seconds_in", lambda _, took=took: took):
                for parts in (1, 2, 8, 20):
                    for file, names in folder.items():
                        dealt = [i for part in range(parts)
                                 for i in run_tests.share(names, f"tests/{file}", part + 1, parts)]
                        self.assertEqual(sorted(dealt), list(range(len(names))), (file, parts))

    def test_a_test_the_source_does_not_show_is_in_one_part(self):
        for parts in (1, 3, 8):
            dealt = [run_tests.share(["Made.test_by_code"], "tests/pure_run_tests.py", part + 1, parts)
                     for part in range(parts)]
            self.assertEqual(sorted(dealt), [[]] * (parts - 1) + [[0]])

    def test_the_longest_go_first_to_the_emptiest_part(self):
        took = {("pure_a.py", f"T.test_{s}"): float(s) for s in (9, 7, 6, 5, 4, 2)}
        dealt = run_tests.deal(tuple(took), took, 3)
        held = [sorted(took[key] for key in took if dealt[key] == part) for part in (1, 2, 3)]
        self.assertEqual(held, [[2, 9], [4, 7], [5, 6]])

    def test_one_inside_blender_counts_twice(self):
        took = {("test_a.py", "T.test_a"): 4.0, ("pure_a.py", "T.test_b"): 5.0, ("pure_a.py", "T.test_c"): 3.0}
        self.assertEqual(list(run_tests.deal(tuple(took), took, 2).values()), [1, 2, 2])

    def test_a_test_with_no_seconds_counts_as_the_middle_one_of_its_sort(self):
        took = {("pure_a.py", f"T.{name}"): s for name, s in (("test_every_seed_a", 50.0), ("test_a", 1.0), ("test_b", 2.0),
                                                              ("test_c", 30.0))}
        new = (("pure_new.py", "T.test_every_seed_x"), ("pure_new.py", "T.test_x"))
        known = took | {new[0]: 50.0, new[1]: 2.0}
        for parts in (2, 3, 4):
            self.assertEqual(run_tests.deal((*took, *new), took, parts), run_tests.deal((*took, *new), known, parts))


class SecondsTests(unittest.TestCase):
    """tools/test_seconds.py, from what a run prints to the file that is read back."""

    def test_the_file_is_read_back_from_what_a_run_prints(self):
        lines = ("test: tests/pure_a.py ok", "took 1.5 tests/pure_a.py T.test_a", "took 0.0 tests/test_b.py T.test_b")
        folder = temp_dir(self)
        with open(os.path.join(folder, run_tests.SECONDS), "w") as f:
            f.write(test_seconds.text_of(["".join(f"2026-01-01T00:00:00.0000000Z {line}\n" for line in lines)]))
        self.assertEqual(run_tests.seconds_in(folder), {("pure_a.py", "T.test_a"): 1.5, ("test_b.py", "T.test_b"): 0.0})
        with self.assertRaises(SystemExit):
            test_seconds.text_of(["nothing here"])

    def test_a_slow_machine_does_not_make_its_tests_long(self):
        real = {("pure_a.py", f"T.test_{i}"): 10.0 + i for i in range(12)}
        parts = []
        for run, speeds in enumerate(((1, 2, 1), (1, 1, 1.5), (0.8, 1, 1))):     # three runs, each of another deal
            for part, slow in enumerate(speeds):
                parts.append({test: s * slow for i, (test, s) in enumerate(real.items()) if (i // 3 ** run) % 3 == part})
        found = test_seconds.levelled(parts)
        for test, seconds in real.items():
            self.assertAlmostEqual(found[test], seconds, delta=0.01)

    def test_a_part_that_took_no_time_is_no_trouble(self):
        test = ("pure_a.py", "T.test_a")
        self.assertEqual(test_seconds.levelled([{test: 0.0}, {}]), {test: 0.0})

    def test_a_folder_without_the_file_has_no_seconds(self):
        self.assertEqual(run_tests.seconds_in(temp_dir(self)), {})


class PartTests(unittest.TestCase):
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
        self.log = os.path.join(folder, ".gates", "pure_fake.log")
        done = subprocess.run(["sh", os.path.join(ROOT, "tools", "run_test.sh"), "tests/pure_fake.py"], cwd=folder,
                              env=env | ({"PART": part} if part else {}), capture_output=True, text=True)
        return done.returncode, done.stdout

    def test_a_failure_turns_its_part_red_and_no_other(self):
        status, said = self.run_file(FAKE)
        self.assertEqual(status, 1)
        self.assertIn("FAIL: test_b", said)
        self.assertIn("Ran 3 tests", said)
        with open(self.log) as f:
            self.assertEqual(re.findall(r"^took \d+\.\d (.*)$", f.read(), re.MULTILINE),
                             [f"tests/pure_fake.py T.test_{x}" for x in "abc"])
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
