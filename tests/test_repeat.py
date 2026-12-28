"""The same family, options and seed give the same files in another Blender process, and
however many processes share out a batch.

    blender -b --factory-startup -P tests/test_repeat.py

Every family that `tools/generate.py` finds is generated here, in one process, and again with
`--jobs`, in others, then every GLB, sidecar and manifest is compared byte by byte. Two builds
in one process are not enough: what depends on memory addresses can agree there and differ in
the next run. Exit code 0 means every test passed.
"""
import filecmp
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from tests.temp import temp_dir  # noqa: E402
from tools import contract, generate  # noqa: E402

COUNT = 6           # assets per family, from seed 0: enough for seeds to pick most parts
LEVELS_COUNT = 2    # and of every kind with all its levels of detail: each is built once a level


def generate_all(folder: str, jobs: int) -> None:
    """A batch of COUNT assets of every family, its other options left at their defaults."""
    for name in sorted(contract.families()):
        generate.main([name, "--count", str(COUNT), "--no-sheet", "--jobs", str(jobs),
                       "--out-dir", os.path.join(folder, name)])


def kinds_with_levels() -> list[tuple[str, str, list[str]]]:
    """Every kind of the families that make levels of detail: the family, the kind and the arguments that ask for all of these."""
    found = []
    for name, family in sorted(contract.families().items()):
        option = next((a.option_strings[0] for a in contract.family_parser(family)._actions if a.dest == "kind"), None)
        for kind in contract.kinds(family):
            args = contract.family_parser(family).parse_args([])
            args.kind = kind
            levels = len(contract.level_suggestions(family, args))
            if levels > 1:
                found.append((name, kind, [name, option, kind, "--lod", *map(str, range(levels))]))
    return found


def differing(a: str, b: str) -> list[str]:
    """The files that two folders do not hold alike, by name; one missing counts."""
    names = sorted(set(os.listdir(a)) | set(os.listdir(b)))
    _, mismatch, missing = filecmp.cmpfiles(a, b, names, shallow=False)
    return sorted(mismatch + missing)


class RepeatTests(unittest.TestCase):
    def setUp(self):
        self.tmp = temp_dir(self)
        self.here, self.there = (os.path.join(self.tmp, d) for d in ("here", "there"))

    def test_every_family_repeats_in_another_process(self):
        generate_all(self.here, jobs=1)
        generate_all(self.there, jobs=2)
        for name in sorted(contract.families()):
            with self.subTest(family=name):
                a, b = os.path.join(self.here, name), os.path.join(self.there, name)
                self.assertEqual(len(os.listdir(a)), 2 * COUNT + 1)
                self.assertEqual(differing(a, b), [], (
                    f"{name}: the same seed wrote different files in two Blender processes. "
                    f"Find the first build step whose mesh data changes between runs (hash it "
                    f"after each step) and make that step's result independent of order: a "
                    f"set, a hash or a Blender operator that averages in memory order "
                    f"(a bevel does, with UVs), or that frees faces in that order, whose "
                    f"places the next operator's faces take"))

    def levels_repeat(self, argv: list[str]) -> None:
        for folder, jobs in ((self.here, 1), (self.there, 2)):
            generate.main([*argv, "--count", str(LEVELS_COUNT), "--no-sheet", "--jobs", str(jobs), "--out-dir", folder])
        self.assertEqual(len(os.listdir(self.here)), 2 * LEVELS_COUNT + 1)
        self.assertEqual(differing(self.here, self.there), [], f"{argv}: a level of detail differs in two Blender processes")

    def test_one_changed_byte_or_a_missing_file_is_flagged(self):
        for folder, files in ((self.here, {"same": b"ab", "byte": b"ab", "gone": b"ab"}),
                              (self.there, {"same": b"ab", "byte": b"ac"})):
            os.mkdir(folder)
            for name, data in files.items():
                with open(os.path.join(folder, name), "wb") as f:
                    f.write(data)
        self.assertEqual(differing(self.here, self.there), ["byte", "gone"])


def _of_kind(argv: list[str]):
    def test(self):
        self.levels_repeat(argv)
    return test


for _name, _kind, _argv in kinds_with_levels():     # a test each, so that CI's parts can share them out
    setattr(RepeatTests, f"test_every_level_of_{_name}_{_kind}_repeats_in_another_process", _of_kind(_argv))


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
