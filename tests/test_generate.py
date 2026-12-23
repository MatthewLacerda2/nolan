"""Tests for the command line (tools/generate.py) and the family contract
(tools/contract.py). Run inside Blender:

    blender -b --factory-startup -P tests/test_generate.py

Exit code 0 means every test passed.
"""
import filecmp
import json
import os
import shutil
import struct
import sys
import tempfile
import types
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from tools import contract, generate  # noqa: E402

CARS = ["cars", "--kind", "hatchback"]
BUILDINGS = ["buildings", "--archetype", "storefront", "--floors", "4", "--width", "8"]
VESSELS = ["vessels", "--kind", "cup"]


class BatchTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="nolan_generate_")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_tool(self, *argv: str) -> None:
        generate.main(list(argv))

    def batch(self, name: str, family: list[str], seed: int, count: int) -> str:
        out = os.path.join(self.tmp, name)
        self.run_tool(*family, "--count", str(count), "--seed", str(seed),
                      "--out-dir", out, "--no-sheet")
        return out

    def test_manifest_describes_the_batch(self):
        out = self.batch("b", CARS, 4, 3)
        with open(os.path.join(out, "manifest.json")) as f:
            manifest = json.load(f)
        self.assertEqual(manifest["family"], "cars")
        self.assertEqual(manifest["argv"], [*CARS, "--count", "3", "--seed", "4",
                                            "--no-sheet"])
        self.assertEqual([a["seed"] for a in manifest["assets"]], [4, 5, 6])
        for asset in manifest["assets"]:
            self.assertEqual(asset["glb"], f"hatchback_{asset['seed']}.glb")
            self.assertEqual(asset["sidecar"], f"hatchback_{asset['seed']}.json")
            self.assertTrue(os.path.isfile(os.path.join(out, asset["glb"])))
            with open(os.path.join(out, asset["sidecar"])) as f:
                sidecar = json.load(f)
            self.assertEqual(asset["variants"], sidecar["variants"])
            self.assertGreater(asset["triangles"], 1000)
        self.assertEqual(sorted(os.listdir(out)), sorted(
            ["manifest.json"] + [a[k] for a in manifest["assets"] for k in ("glb", "sidecar")]))
        self.assertNotIn(self.tmp, json.dumps(manifest))   # no machine path

    def test_two_runs_give_identical_files(self):
        a, b = self.batch("a", BUILDINGS, 0, 3), self.batch("b", BUILDINGS, 0, 3)
        names = sorted(os.listdir(a))
        self.assertEqual(names, sorted(os.listdir(b)))
        _, mismatch, errors = filecmp.cmpfiles(a, b, names, shallow=False)
        self.assertEqual((mismatch, errors), ([], []))

    def test_batch_asset_equals_the_same_asset_built_alone(self):
        """One Blender process for a batch must not rename an asset's objects."""
        for family, kind in ((CARS, "hatchback"), (BUILDINGS, "storefront"), (VESSELS, "cup")):
            out = self.batch(kind, family, 10, 3)
            single = os.path.join(self.tmp, f"{kind}_alone.glb")
            self.run_tool(*family, "--seed", "11", "--out", single)
            stem = os.path.join(out, f"{kind}_11")
            self.assertTrue(filecmp.cmp(stem + ".glb", single, shallow=False), kind)
            self.assertTrue(filecmp.cmp(stem + ".json", single[:-4] + ".json",
                                        shallow=False), kind)

    def test_single_and_batch_options_are_refused_together(self):
        out = os.path.join(self.tmp, "x")
        for argv in (["--count", "2", "--out-dir", out, "--out", out + ".glb"],
                     ["--count", "2", "--out-dir", out, "--preview", out + ".png"],
                     ["--count", "2", "--out-dir", out, "--view", "side"],
                     ["--view", "side"], ["--preview", out + ".png", "--view", "top"],
                     ["--count", "2"], ["--count", "0", "--out-dir", out],
                     ["--out-dir", out]):
            with self.assertRaises(SystemExit, msg=argv):
                self.run_tool(*CARS, *argv)
        self.assertFalse(os.path.exists(out))

    def test_view_reaches_the_preview(self):
        asked = []
        with mock.patch.object(generate, "render_preview",
                               lambda *_, **kw: asked.append(kw["view"]) or "CPU"):
            for argv in ([], ["--view", "close-up"]):
                self.run_tool(*VESSELS, "--preview", os.path.join(self.tmp, "p.png"), *argv)
        self.assertEqual(asked, ["front", "close-up"])

    def test_abbreviated_options_are_refused(self):
        """`--out-d` must not pass for `--out-dir` and leak its path into the manifest."""
        out = os.path.join(self.tmp, "abbrev")
        for argv in (["--count", "2", "--out-d", out, "--no-sheet"],
                     ["--count", "2", "--out-dir", out, "--no-sh"], ["--ki", "sedan"]):
            with self.assertRaises(SystemExit, msg=argv):
                self.run_tool("cars", *argv)
        self.assertFalse(os.path.exists(out))

    def test_sheets_wrap_past_one_page(self):
        self.assertEqual(generate.sheet_chunks(list(range(5, 29))),
                         [("sheet.png", list(range(5, 29)))])
        chunks = generate.sheet_chunks(list(range(100)))
        self.assertEqual([n for n, _ in chunks], [f"sheet_0{i}.png" for i in range(1, 6)])
        self.assertEqual([len(c) for _, c in chunks], [24, 24, 24, 24, 4])

    def test_small_batch_renders_one_sheet(self):
        out = os.path.join(self.tmp, "sheet")
        self.run_tool(*CARS, "--count", "2", "--out-dir", out, "--preview-device", "CPU")
        with open(os.path.join(out, "sheet.png"), "rb") as f:
            head = f.read(24)
        self.assertEqual(head[:8], b"\x89PNG\r\n\x1a\n")
        width, height = struct.unpack(">II", head[16:24])
        self.assertTrue(width == 1280 and height < 720 or height == 720 and width <= 1280,
                        (width, height))    # within the render cap, shaped like the grid
        self.assertGreater(width, height)   # two cars side by side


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

    def test_every_family_sidecar_names_family_kind_and_variants(self):
        parser = generate._parser(contract.families())
        for name, family in contract.families().items():
            _objs, doc = generate._build(family, parser.parse_args([name]))
            self.assertEqual(contract.check_sidecar(name, doc), [], name)
            self.assertEqual(doc["family"], name)

    def test_a_sidecar_missing_a_key_is_flagged(self):
        problems = contract.check_sidecar("fake", {"family": "fake", "variants": {}})
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("'kind'", problems[0])
        self.assertIn("families/fake", problems[0])
        fake = _family(generate=lambda args: ([], {"family": "fake"}))
        with self.assertRaises(SystemExit):
            generate._build(fake, types.SimpleNamespace(family="fake"))

    def test_every_family_has_a_seed_sweep(self):
        for name in contract.families():
            self.assertEqual(contract.check_sweep(name), [], name)

    def test_a_family_without_a_seed_sweep_is_flagged(self):
        tmp = tempfile.mkdtemp(prefix="nolan_contract_")
        try:
            path = os.path.join(tmp, "test_fake.py")
            with open(path, "w") as f:
                f.write("import bpy\nclass T:\n    def test_every_kind_plans(self): pass\n")
            problems = contract.check_sweep("fake", path)
            self.assertEqual(len(problems), 1, problems)
            self.assertIn("test_every_seed_", problems[0])
            self.assertIn("test_vessels.py", problems[0])
            with open(path, "a") as f:
                f.write("    def test_every_seed_plans(self): pass\n")
            self.assertEqual(contract.check_sweep("fake", path), [])
            self.assertEqual(len(contract.check_sweep("fake", os.path.join(tmp, "none.py"))), 1)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_tool_owns_its_options(self):
        self.assertLessEqual({"--seed", "--out", "--out-dir", "--count", "--preview",
                              "--view", "--blend"}, contract.tool_options())


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
