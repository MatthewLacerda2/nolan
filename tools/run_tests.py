"""Runs the tests of one file, or one part of them (tools/run_test.sh calls it, in plain Python
or inside Blender):

    python3 tools/run_tests.py -- tests/pure_cars.py          # all of them
    python3 tools/run_tests.py -- tests/pure_cars.py 2/8      # the second of eight parts
    blender -b -P tools/run_tests.py -- tests/test_cars.py 2/8

CI runs each part on a machine of its own (`make gates PART=2/8`). `share` is the rule that cuts
a file: its tests are dealt out in turn like cards, so a new test or a new file needs no entry
in any list, and the parts together hold every test once. The seed sweeps, `test_every_seed_*`,
which every family has (`make contract`) and which take most of the time, are dealt out by
themselves, one file going on where the last one stopped: no part gets a pile of them.
"""
import glob
import importlib
import os
import re
import sys
import unittest
import zlib

SWEEP = "test_every_seed_"


def read_part(text: str) -> tuple[int, int]:
    """(2, 8) of "2/8"."""
    match = re.fullmatch(r"(\d+)/(\d+)", text)
    part, parts = map(int, match.groups()) if match else (0, 0)
    if not 1 <= part <= parts:
        raise SystemExit(f"run_tests: PART={text} is no part; write 2/8 for the second of eight")
    return part, parts


def sweeps_before(file: str) -> int:
    """How many seed sweeps the files before this one in its folder hold. Read, not imported: half
    of the files need Blender."""
    count = 0
    for other in sorted(glob.glob(os.path.join(os.path.dirname(file), "*.py"))):
        if os.path.basename(other) < os.path.basename(file):
            with open(other, encoding="utf-8") as f:
                count += len(re.findall(rf"^    def {SWEEP}", f.read(), re.MULTILINE))
    return count


def share(names: list[str], file: str, part: int, parts: int) -> list[int]:
    """Which of the tests of `file` belong to a part, by their place in `names`. The two numbers a
    deal starts at only level the parts: whatever they are, every test is dealt once."""
    sweeps = [i for i, name in enumerate(names) if name.startswith(SWEEP)]
    others = [i for i, name in enumerate(names) if not name.startswith(SWEEP)]
    # from the file's name, or the first parts would get every short file
    first = zlib.crc32(os.path.basename(file).encode())
    return sorted(i for deal, start in ((sweeps, sweeps_before(file)), (others, first))
                  for turn, i in enumerate(deal, start) if turn % parts == part - 1)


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
    return test.id().rpartition(".")[2]


class Timed(unittest.TextTestResult):
    """Notes what each test took: processor seconds, its worker processes' too, and seconds by the clock."""
    took = ()

    def startTest(self, test):
        super().startTest(test)
        self.started = os.times()

    def stopTest(self, test):
        super().stopTest(test)
        now = os.times()
        self.took = (*self.took, (sum(now[:4]) - sum(self.started[:4]), now.elapsed - self.started.elapsed, test.id().partition(".")[2].partition(".")[2]))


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
    print("\n" + "\n".join(f"took {cpu:.2f} {wall:.2f} {file} {test}" for cpu, wall, test in result.took), flush=True)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.path.insert(0, os.getcwd())
    at = sys.argv.index("--")
    options = sys.argv[at + 1:]
    del sys.argv[at:]       # they are this tool's, not the tests'
    sys.exit(main(*options))
