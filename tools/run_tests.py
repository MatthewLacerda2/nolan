"""Runs the tests of one file, or one part of them (tools/run_test.sh calls it, in plain Python
or inside Blender):

    python3 tools/run_tests.py -- tests/pure_cars.py          # all of them
    python3 tools/run_tests.py -- tests/pure_cars.py 2/8      # the second of eight parts
    blender -b -P tools/run_tests.py -- tests/test_cars.py 2/8

CI runs each part on a machine of its own (`make gates PART=2/8`). `deal` is the rule that cuts
the tests, of all the files at once: the longest first, each to the part with the least so far, by
the seconds in tests/seconds.txt. Each part works out the whole deal by itself, from the names it
reads in the files, so a new test or a new file needs no entry in any list: one that the seconds do
not know takes a default. They only level the parts: whatever they say, every test is in one part.

A run ends with a `took` line for each test, the seconds that `make seconds` renews the file from.
"""
import ast
import functools
import glob
import importlib
import os
import re
import statistics
import sys
import unittest
import zlib

SWEEP = "test_every_seed_"
SECONDS = "seconds.txt"     # beside the tests
HEAD = """# The processor seconds of each test in CI, its worker processes' too, by which tools/run_tests.py
# deals the tests out over CI's parts. `make seconds` renews it from CI's logs; no test needs a line.
"""
# A processor second inside Blender holds a machine twice as long: the Makefile runs two of those
# files at once (JOBS), and four of the others (PURE_JOBS), whose sweeps take four processes each.
IN_BLENDER = 2


def read_part(text: str) -> tuple[int, int]:
    """(2, 8) of "2/8"."""
    match = re.fullmatch(r"(\d+)/(\d+)", text)
    part, parts = map(int, match.groups()) if match else (0, 0)
    if not 1 <= part <= parts:
        raise SystemExit(f"run_tests: PART={text} is no part; write 2/8 for the second of eight")
    return part, parts


@functools.cache
def tests_in(folder: str) -> tuple[tuple[str, str], ...]:
    """(file, "Class.test") of every test in a folder. Read, not imported: half of the files need Blender."""
    found = set()
    for path in glob.glob(os.path.join(folder, "pure_*.py")) + glob.glob(os.path.join(folder, "test_*.py")):
        with open(path, encoding="utf-8") as f:
            body = ast.parse(f.read()).body
        found |= {(os.path.basename(path), f"{c.name}.{d.name}") for c in body if isinstance(c, ast.ClassDef)
                  for d in c.body if isinstance(d, ast.FunctionDef) and d.name.startswith("test")}
    return tuple(sorted(found))


def is_sweep(test: str) -> bool:
    return test.rpartition(".")[2].startswith(SWEEP)


def seconds_in(folder: str) -> dict[tuple[str, str], float]:
    """What each test took, by file and name; empty without a file."""
    path = os.path.join(folder, SECONDS)
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        lines = [line.split() for line in f if not line.startswith("#")]
    return {(os.path.basename(file), test): float(seconds) for file, test, seconds in lines}


def deal(tests: tuple[tuple[str, str], ...], took: dict[tuple[str, str], float], parts: int) -> dict[tuple[str, str], int]:
    """The part, from 1, of each (file, test). One that `took` does not know counts as long as the
    middle one of its sort: the seed sweeps, `test_every_seed_*`, take most of the time."""
    usual = {sweep: statistics.median([s for (_, test), s in took.items() if is_sweep(test) == sweep] or [1.0])
             for sweep in (True, False)}

    def cost(key: tuple[str, str]) -> float:
        return took.get(key, usual[is_sweep(key[1])]) * (IN_BLENDER if key[0].startswith("test_") else 1)

    held, dealt = [0.0] * parts, {}
    for key in sorted(tests, key=lambda key: (-cost(key), key)):
        part = held.index(min(held))
        held[part] += cost(key)
        dealt[key] = part + 1
    return dealt


def share(names: list[str], file: str, part: int, parts: int) -> list[int]:
    """Which of the tests of `file` belong to a part, by their place in `names`."""
    folder, file = os.path.split(file)
    dealt = deal(tests_in(folder), seconds_in(folder), parts)
    # a test that the source does not show (inherited, or made by code) goes by its name
    return [i for i, test in enumerate(names)
            if dealt.get((file, test), zlib.crc32(test.encode()) % parts + 1) == part]


def load(file: str) -> list[unittest.TestCase]:
    """Every test of a file, in unittest's own order. The path is relative to the current folder."""
    module = importlib.import_module(os.path.relpath(file).removesuffix(".py").replace(os.sep, "."))
    tests, suites = [], [unittest.defaultTestLoader.loadTestsFromModule(module)]
    while suites:
        item = suites.pop()
        if isinstance(item, unittest.TestSuite):
            suites.extend(reversed(list(item)))
        else:
            tests.append(item)
    return tests


def name(test: unittest.TestCase) -> str:
    """"Class.test", also of a file that failed to import."""
    return ".".join(test.id().rsplit(".", 2)[1:])


class Timed(unittest.TextTestResult):
    """Notes the processor seconds of each test, its worker processes' too. The clock's would say more
    of what ran beside it."""

    def __init__(self, *args, **options):
        super().__init__(*args, **options)
        self.took = []

    def startTest(self, test):
        super().startTest(test)
        self.before = sum(os.times()[:4])

    def stopTest(self, test):
        super().stopTest(test)
        self.took.append((name(test), sum(os.times()[:4]) - self.before))


def main(file: str, part: str = "1/1") -> int:
    part, parts = read_part(part)
    tests = load(file)
    if not tests:
        raise SystemExit(f"run_tests: {file} has no tests")
    mine = [tests[i] for i in share([name(test) for test in tests], file, part, parts)]
    if not mine:        # a file with fewer tests than there are parts; unittest calls this a failure
        print("Ran 0 tests in 0.000s\n\nOK")
        return 0
    result = unittest.TextTestRunner(verbosity=2, durations=5, resultclass=Timed).run(unittest.TestSuite(mine))
    # in one go and on lines of their own, whatever Blender has half printed
    print("\n" + "".join(f"took {seconds:.1f} {file} {test}\n" for test, seconds in result.took), flush=True)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.path.insert(0, os.getcwd())
    at = sys.argv.index("--")
    options = sys.argv[at + 1:]
    del sys.argv[at:]       # they are this tool's, not the tests'
    sys.exit(main(*options))
