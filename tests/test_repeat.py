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
LEVELLED = 4        # assets per kind, where each is made at every level
LIGHT = 20_000      # triangles: of a kind that is suggested more, FEW are made at every level, and of one over ..
HEAVY = 80_000      # .. this, none here: it takes a minute by itself, and its family repeats a small one (tests/test_trees.py)
FEW = 2


def generate_all(folder: str, jobs: int) -> None:
    """A batch of COUNT assets of every family, its other options left at their defaults."""
    for name in sorted(contract.families()):
        generate.main([name, "--count", str(COUNT), "--no-sheet", "--jobs", str(jobs),
                       "--out-dir", os.path.join(folder, name)])


def levelled() -> list[tuple[str, str, int, int]]:
    """(family, kind, how many levels, how many assets) of every kind that makes levels of detail, but the HEAVY ones."""
    out = []
    for name, family in sorted(contract.families().items()):
        for kind in contract.kinds(family):
            args = contract.family_parser(family).parse_args([])
            args.kind = kind
            suggestions = contract.level_suggestions(family, args)
            if len(suggestions) > 1 and suggestions[0] <= HEAVY:
                out.append((name, kind, len(suggestions), LEVELLED if suggestions[0] <= LIGHT else FEW))
    return out


def generate_levels(folder: str, jobs: int, kinds: list[tuple[str, str, int, int]]) -> None:
    """A batch of assets of each of these, with all its levels."""
    for name, kind, levels, count in kinds:
        option = next(a.option_strings[0] for a in contract.family_parser(contract.families()[name])._actions if a.dest == "kind")
        generate.main([name, option, kind, "--count", str(count), "--no-sheet", "--jobs", str(jobs), "--lod",
                       *map(str, range(levels)), "--out-dir", os.path.join(folder, f"{name}_{kind}")])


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

    def levels_repeat(self):
        """A share of the kinds, by the place of the test that runs among those of its name: one more test makes every share smaller."""
        shares = [n for n in dir(self) if n.startswith("test_every_level_repeats_")]
        kinds = levelled()[shares.index(self._testMethodName)::len(shares)]
        generate_levels(self.here, 1, kinds)
        generate_levels(self.there, 2, kinds)
        self.assertEqual(len(os.listdir(self.here)), len(kinds))
        for family, kind, _, count in kinds:
            name = f"{family}_{kind}"
            a, b = os.path.join(self.here, name), os.path.join(self.there, name)
            self.assertEqual(len(os.listdir(a)), 2 * count + 1)
            self.assertEqual(differing(a, b), [], f"{name}: a level of detail differs in two Blender processes")

    def test_every_level_repeats_1(self):
        self.levels_repeat()

    def test_every_level_repeats_2(self):
        self.levels_repeat()

    def test_every_level_repeats_3(self):
        self.levels_repeat()

    def test_every_level_repeats_4(self):
        self.levels_repeat()

    def test_every_level_repeats_5(self):
        self.levels_repeat()

    def test_every_level_repeats_6(self):
        self.levels_repeat()

    def test_every_level_repeats_7(self):
        self.levels_repeat()

    def test_every_level_repeats_8(self):
        self.levels_repeat()

    def test_every_level_repeats_9(self):
        self.levels_repeat()

    def test_every_level_repeats_10(self):
        self.levels_repeat()

    def test_one_changed_byte_or_a_missing_file_is_flagged(self):
        for folder, files in ((self.here, {"same": b"ab", "byte": b"ab", "gone": b"ab"}),
                              (self.there, {"same": b"ab", "byte": b"ac"})):
            os.mkdir(folder)
            for name, data in files.items():
                with open(os.path.join(folder, name), "wb") as f:
                    f.write(data)
        self.assertEqual(differing(self.here, self.there), ["byte", "gone"])


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
