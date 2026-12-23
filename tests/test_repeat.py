"""The same family, options and seed give the same files in another Blender process.

    blender -b --factory-startup -P tests/test_repeat.py

Every family that `tools/generate.py` finds is generated here and in a second Blender run
beside this one, then every GLB, sidecar and manifest is compared byte by byte. Two builds in
one process are not enough: what depends on memory addresses can agree there and differ in
the next run. Exit code 0 means every test passed.
"""
import filecmp
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import bpy  # noqa: E402

from tools import contract, generate  # noqa: E402

COUNT = 6           # assets per family, from seed 0: enough for seeds to pick most parts
INTO = "--into"     # how the second process is told to generate instead of test


def generate_all(folder: str) -> None:
    """A batch of COUNT assets of every family, its other options left at their defaults."""
    for name in sorted(contract.families()):
        generate.main([name, "--count", str(COUNT), "--no-sheet",
                       "--out-dir", os.path.join(folder, name)])


def differing(a: str, b: str) -> list[str]:
    """The files that two folders do not hold alike, by name; one missing counts."""
    names = sorted(set(os.listdir(a)) | set(os.listdir(b)))
    _, mismatch, missing = filecmp.cmpfiles(a, b, names, shallow=False)
    return sorted(mismatch + missing)


class RepeatTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="nolan_repeat_")
        self.here, self.there = (os.path.join(self.tmp, d) for d in ("here", "there"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_every_family_repeats_in_another_process(self):
        log_path = os.path.join(self.tmp, "there.log")
        with open(log_path, "w") as log:
            other = subprocess.Popen(
                [bpy.app.binary_path, "-b", "--factory-startup", "--python-exit-code", "1",
                 "-P", os.path.abspath(__file__), "--", INTO, self.there],
                stdout=log, stderr=subprocess.STDOUT)
            try:
                generate_all(self.here)
            finally:
                status = other.wait()
        with open(log_path) as log:
            self.assertEqual(status, 0, "the second Blender failed:\n" + log.read()[-3000:])
        for name in sorted(contract.families()):
            with self.subTest(family=name):
                a, b = os.path.join(self.here, name), os.path.join(self.there, name)
                self.assertEqual(len(os.listdir(a)), 2 * COUNT + 1)
                self.assertEqual(differing(a, b), [], (
                    f"{name}: the same seed wrote different files in two Blender processes. "
                    f"Find the first build step whose mesh data changes between runs (hash it "
                    f"after each step) and make that step's result independent of order: a "
                    f"set, a hash or a Blender operator that averages in memory order "
                    f"(families.vessels.build._bevel_seam is one)"))

    def test_one_changed_byte_or_a_missing_file_is_flagged(self):
        for folder, files in ((self.here, {"same": b"ab", "byte": b"ab", "gone": b"ab"}),
                              (self.there, {"same": b"ab", "byte": b"ac"})):
            os.mkdir(folder)
            for name, data in files.items():
                with open(os.path.join(folder, name), "wb") as f:
                    f.write(data)
        self.assertEqual(differing(self.here, self.there), ["byte", "gone"])


if __name__ == "__main__":
    if INTO in sys.argv:
        generate_all(sys.argv[sys.argv.index(INTO) + 1])
        sys.exit(0)
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
