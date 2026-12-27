"""Runs the tests of one file, or one part of them (tools/run_test.sh calls it, in plain Python
or inside Blender):

    python3 tools/run_tests.py -- tests/pure_cars.py          # all of them
    python3 tools/run_tests.py -- tests/pure_cars.py 2/8      # the second of eight parts
    blender -b -P tools/run_tests.py -- tests/test_cars.py 2/8

CI runs each part on a machine of its own (`make gates PART=2/8`). `share` is the rule that cuts
a file: its tests are dealt out in turn like cards, so a new test or a new file needs no entry
in any list, and the parts together hold every test once.
"""
import importlib
import os
import re
import sys
import unittest
import zlib


def read_part(text: str) -> tuple[int, int]:
    """(2, 8) of "2/8"."""
    match = re.fullmatch(r"(\d+)/(\d+)", text)
    part, parts = map(int, match.groups()) if match else (0, 0)
    if not 1 <= part <= parts:
        raise SystemExit(f"run_tests: PART={text} is no part; write 2/8 for the second of eight")
    return part, parts


def share(tests: list, file: str, part: int, parts: int) -> list:
    """The tests of `file` that belong to a part. The file's name says which part is dealt the
    first one, or the first parts would get every short file."""
    first = zlib.crc32(os.path.basename(file).encode())
    return [test for i, test in enumerate(tests) if (first + i) % parts == part - 1]


def load(file: str) -> list[unittest.TestCase]:
    """Every test of a file, in unittest's own order. The path is relative to the current folder."""
    name = os.path.relpath(file).removesuffix(".py").replace(os.sep, ".")
    tests, suites = [], [unittest.defaultTestLoader.loadTestsFromModule(importlib.import_module(name))]
    while suites:
        item = suites.pop()
        if isinstance(item, unittest.TestSuite):
            suites.extend(reversed(list(item)))
        else:
            tests.append(item)
    return tests


def main(file: str, part: str = "1/1") -> int:
    part, parts = read_part(part)
    tests = load(file)
    if not tests:
        raise SystemExit(f"run_tests: {file} has no tests")
    mine = share(tests, file, part, parts)
    if not mine:        # a file with fewer tests than there are parts; unittest calls this a failure
        print("Ran 0 tests in 0.000s\n\nOK")
        return 0
    result = unittest.TextTestRunner(verbosity=2, durations=5).run(unittest.TestSuite(mine))
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.path.insert(0, os.getcwd())
    at = sys.argv.index("--")
    options = sys.argv[at + 1:]
    del sys.argv[at:]       # they are this tool's, not the tests'
    sys.exit(main(*options))
