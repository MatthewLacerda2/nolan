"""Tests for the command line (tools/generate.py) and the sidecar keys it reads; the rest of
the family contract is in tests/pure_contract.py. Run inside Blender:

    blender -b --factory-startup -P tests/test_generate.py

Exit code 0 means every test passed.
"""
import contextlib
import filecmp
import functools
import io
import json
import os
import signal
import struct
import subprocess
import sys
import time
import types
import unittest
from dataclasses import replace
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import bmesh  # noqa: E402
import bpy  # noqa: E402

from core.objects import stamp  # noqa: E402
from core.rules import FLOOR, Problem, Validation  # noqa: E402
from core.sheet import CELL_MAX  # noqa: E402
from tests.glb import read_glb  # noqa: E402
from tests.levels import built_problem_of  # noqa: E402
from tests.temp import temp_dir  # noqa: E402
from tools import contract, generate  # noqa: E402

CARS = ["cars", "--kind", "hatchback"]
BUILDINGS = ["buildings", "--archetype", "storefront", "--floors", "4", "--width", "8"]
VESSELS = ["vessels", "--kind", "cup"]


class BatchTests(unittest.TestCase):
    def setUp(self):
        self.tmp = temp_dir(self)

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
                     ["--count", "2", "--out-dir", out, "--no-sheet", "--view", "side"],
                     ["--count", "2", "--out-dir", out, "--no-sheet", "--plain"],
                     ["--view", "side"], ["--plain"], ["--preview", out + ".png", "--view", "top"],
                     ["--preview", out + ".png", "--view"], ["--engine", "cycles"],
                     ["--count", "2", "--out-dir", out, "--no-sheet", "--engine", "cycles"],
                     ["--preview", out + ".png", "--engine", "eevee", "--preview-device", "CPU"],
                     ["--jobs", "2"], ["--sheet-only"],
                     ["--count", "2", "--out-dir", out, "--jobs", "0"],
                     ["--count", "2", "--out-dir", out, "--no-sheet", "--sheet-only"],
                     ["--count", "2"], ["--count", "0", "--out-dir", out],
                     ["--out-dir", out]):
            with self.assertRaises(SystemExit, msg=argv):
                self.run_tool(*CARS, *argv)
        self.assertFalse(os.path.exists(out))

    def test_view_and_plain_reach_the_preview(self):
        asked = []
        with mock.patch.object(generate, "render_preview",
                               lambda *_, **kw: asked.append((kw["view"], kw["plain"]))
                               or "CPU"):
            for argv in ([], ["--view", "close-up", "--plain"]):
                self.run_tool(*VESSELS, "--preview", os.path.join(self.tmp, "p.png"), *argv)
        self.assertEqual(asked, [("front", False), ("close-up", True)])

    def test_several_views_write_a_picture_each_from_one_build(self):
        drawn, built = [], []
        real = generate.build_asset

        def counted(family, args):
            built.append(args.seed)
            return real(family, args)

        def fake(path, assets, *_, **kw):
            drawn.append((os.path.basename(path), kw["view"], kw["plain"], kw["engine"]))
            return "EEVEE"
        with mock.patch.object(generate, "build_asset", counted), \
                mock.patch.object(generate, "render_sheet", fake), \
                mock.patch.object(generate, "render_preview", fake):
            self.run_tool(*VESSELS, "--count", "2", "--plain", "--out-dir", self.tmp,
                          "--view", "rear", "close-up", "rear")
            self.run_tool(*VESSELS, "--preview", os.path.join(self.tmp, "p.png"),
                          "--view", "side", "close-up", "--engine", "eevee")
        # a cup's close-up is one that its family has Cycles draw, unless told otherwise
        self.assertEqual(drawn, [
            ("sheet_rear.png", "rear", False, None), ("sheet_rear_plain.png", "rear", True, None),
            ("sheet_close-up.png", "close-up", False, "cycles"),
            ("sheet_close-up_plain.png", "close-up", True, "cycles"),
            ("p_side.png", "side", False, "eevee"), ("p_close-up.png", "close-up", False, "eevee")])
        self.assertEqual(built, [0, 1, 0])

    def test_view_and_plain_reach_the_sheets(self):
        asked = []

        def fake(path, assets, labels, **kw):
            asked.append((os.path.basename(path), len(assets), labels, kw["view"], kw["plain"]))
            return "CPU"
        with mock.patch.object(generate, "render_sheet", fake):
            for argv in ([], ["--view", "eye-level", "--plain"]):
                self.run_tool(*VESSELS, "--count", "2", "--seed", "7",
                              "--out-dir", os.path.join(self.tmp, "s"), *argv)
        self.assertEqual(asked, [("sheet.png", 2, ["7", "8"], "front", False),
                                 ("sheet.png", 2, ["7", "8"], "eye-level", False),
                                 ("sheet_plain.png", 2, ["7", "8"], "eye-level", True)])

    def test_sheet_only_writes_the_pictures_alone(self):
        out = os.path.join(self.tmp, "looks")
        self.run_tool(*VESSELS, "--count", "2", "--out-dir", out, "--sheet-only", "--plain",
                      "--preview-device", "CPU")
        self.assertEqual(sorted(os.listdir(out)), ["sheet.png", "sheet_plain.png"])

    def test_a_sheet_builds_each_asset_once(self):
        built = []
        real = generate.build_asset

        def counted(family, args):
            built.append(args.seed)
            return real(family, args)
        with mock.patch.object(generate, "build_asset", counted), \
                mock.patch.object(generate, "render_sheet", lambda *_, **__: "CPU"):
            self.run_tool(*VESSELS, "--count", "3", "--plain", "--out-dir",
                          os.path.join(self.tmp, "once"))
        self.assertEqual(built, [0, 1, 2])

    def test_abbreviated_options_are_refused(self):
        """`--out-d` must not pass for `--out-dir` and leak its path into the manifest."""
        out = os.path.join(self.tmp, "abbrev")
        for argv in (["--count", "2", "--out-d", out, "--no-sheet"],
                     ["--count", "2", "--out-dir", out, "--no-sh"], ["--ki", "sedan"]):
            with self.assertRaises(SystemExit, msg=argv):
                self.run_tool("cars", *argv)
        self.assertFalse(os.path.exists(out))

    def test_sheets_wrap_past_one_page(self):
        self.assertEqual(generate.sheet_chunks(list(range(5, 53))),
                         [("sheet.png", list(range(5, 53)))])
        chunks = generate.sheet_chunks(list(range(100)))
        self.assertEqual([n for n, _ in chunks], [f"sheet_0{i}.png" for i in range(1, 4)])
        self.assertEqual([len(c) for _, c in chunks], [48, 48, 4])

    def test_small_batch_renders_one_sheet(self):
        out = os.path.join(self.tmp, "sheet")
        self.run_tool(*CARS, "--count", "2", "--out-dir", out, "--preview-device", "CPU")
        with open(os.path.join(out, "sheet.png"), "rb") as f:
            head = f.read(24)
        self.assertEqual(head[:8], b"\x89PNG\r\n\x1a\n")
        width, height = struct.unpack(">II", head[16:24])
        self.assertEqual(width, 2 * CELL_MAX[0])    # two cars side by side
        self.assertTrue(100 < height <= CELL_MAX[1], height)


class LevelTests(unittest.TestCase):
    """--lod: the levels of detail of an asset in one file."""

    def setUp(self):
        self.tmp = temp_dir(self)
        self.vessels = contract.families()["vessels"]

    def made(self, name: str, *argv: str) -> tuple[dict, bytes, dict]:
        """The GLB's document and bytes, and the sidecar, of a teacup on its saucer."""
        path = os.path.join(self.tmp, name + ".glb")
        generate.main([*VESSELS, "--seed", "2", "--out", path, *argv])
        with open(path[:-4] + ".json") as f:
            return *read_glb(path), json.load(f)

    def test_the_file_holds_each_object_at_each_level_from_one_origin(self):
        doc, _, sidecar = self.made("all", "--lod", "0", "1", "2")
        nodes = {n["name"]: n.get("translation") for n in doc["nodes"]}
        self.assertEqual(set(nodes), {f"{part}_LOD{n}" for part in ("Cup", "Saucer") for n in range(3)})
        for part in ("Cup", "Saucer"):
            self.assertEqual(len({str(nodes[f"{part}_LOD{n}"]) for n in range(3)}), 1)
        self.assertEqual({doc["meshes"][n["mesh"]]["name"] for n in doc["nodes"]}, set(nodes))
        self.assertEqual(len(doc["materials"]), 1)
        plain_doc, _, plain = self.made("plain")
        self.assertEqual({k: v for k, v in sidecar.items() if k != "lod"}, plain)
        self.assertEqual({n["name"] for n in plain_doc["nodes"]}, {"Cup", "Saucer"})
        lod = sidecar["lod"]
        self.assertAlmostEqual(lod["size"], plain["saucer"]["diameter"], delta=0.02)
        self.assertEqual([entry["level"] for entry in lod["levels"]], [0, 1, 2])

        def count(names, of):
            return sum(of["accessors"][p["indices"]]["count"] // 3 for m in of["meshes"] if m["name"] in names
                       for p in m["primitives"])
        for entry in lod["levels"]:
            self.assertEqual(entry["triangles"], count({f"{p}_LOD{entry['level']}" for p in ("Cup", "Saucer")}, doc))
        self.assertEqual(lod["levels"][0]["triangles"], count({"Cup", "Saucer"}, plain_doc))

    def test_only_the_levels_asked_for_are_in_the_file(self):
        doc, _, sidecar = self.made("one", "--lod", "2")
        self.assertEqual({n["name"] for n in doc["nodes"]}, {"Cup_LOD2", "Saucer_LOD2"})
        self.assertEqual([entry["level"] for entry in sidecar["lod"]["levels"]], [2])

    def test_levels_that_are_not_made_are_refused(self):
        def refused(*levels):
            with self.assertRaises(SystemExit, msg=levels):
                generate.main([*VESSELS, "--out", os.path.join(self.tmp, "x.glb"), "--lod", *levels])
        for levels in (["3"], ["1", "0"], ["0", "0"], ["-1"], []):
            refused(*levels)
        with mock.patch.object(self.vessels, "level_triangles"):
            del self.vessels.level_triangles        # as a family that makes none is, until the patch ends
            refused("0")
            refused("0", "1")
        self.assertEqual(os.listdir(self.tmp), [])

    def build(self, change) -> tuple[list, dict]:
        """The asset with what `change` does to its objects and sidecar at each level."""
        real = self.vessels.generate

        def changed(args):
            objs, doc = real(args)
            return change(args.level, objs, dict(doc))
        args = generate._parser(contract.families()).parse_args([*VESSELS, "--seed", "2", "--lod", "0", "1", "2"])
        with mock.patch.object(self.vessels, "generate", changed):
            objs, doc, _ = generate.build_asset(self.vessels, args)
        return objs, doc

    def test_an_object_with_nothing_left_stays_at_its_last_level(self):
        objs, doc = self.build(lambda level, objs, doc: (objs[:1] if level == 2 else objs, doc))
        self.assertEqual({o.name for o in objs}, {"Cup_LOD0", "Cup_LOD1", "Cup_LOD2", "Saucer_LOD0", "Saucer_LOD1"})
        counts = {o.name: len(o.data.loop_triangles) for o in objs}
        self.assertEqual(doc["lod"]["levels"][2]["triangles"], counts["Cup_LOD2"] + counts["Saucer_LOD1"])

    def test_a_level_that_is_not_the_asset_is_refused(self):
        def lost(level, objs, doc):
            if level == 2:
                for v in objs[1].data.vertices:         # a saucer smaller by a tenth
                    v.co *= 0.9
            return objs, doc

        def renamed(level, objs, doc):
            objs[1].name = "Saucer" if level < 1 else "Dish"
            return objs, doc

        def sunk(level, objs, doc):
            for v in objs[1].data.vertices:
                v.co.z -= 0.01 * level
            return objs, doc

        def turning_elsewhere(level, objs, doc):        # each point is where it was, but not what the object turns about
            objs[1].location.x += 0.01 * level
            for v in objs[1].data.vertices:
                v.co.x -= 0.01 * level
            return objs, doc

        def tipped(level, objs, doc):
            objs[1].rotation_euler.z = 0.1 * level
            return objs, doc

        def bent(level, objs, doc):
            if level == 2:
                mesh = objs[1].data
                mesh.normals_split_custom_set([(0.6, 0.0, 0.8)] * len(mesh.loops))
            return objs, doc
        for change, words in ((lost, "outline: lost at a coarser level"), (renamed, "Dish: not in level 0"),
                              (sunk, "level 1, Saucer_LOD1: below the ground"),
                              (turning_elsewhere, "Saucer: another origin at a coarser level"),
                              (tipped, "Saucer: another origin at a coarser level"),
                              (bent, "Saucer: lit another way at a coarser level"),
                              (lambda level, objs, doc: (objs, {**doc, "parts": level}), "sidecar: changes with the level: parts")):
            with self.assertRaisesRegex(generate.Refused, words):
                self.build(change)

    def test_an_object_that_fails_is_eased_and_at_last_stays_where_its_family_asks(self):
        """A saucer whose light is wrong until it has no more than so much of its slack: made again with that, or left at the level before;
        a cup beside it is as it was, the same twice. What no finer mesh mends is refused all the same."""
        def asked(least):
            def bent(level, objs, doc, eased):
                if level == 2 and eased.get("Saucer", 1.0) > least:
                    objs[1].data.normals_split_custom_set([(0.6, 0.0, 0.8)] * len(objs[1].data.loops))
                return objs, doc
            real, seen = self.vessels.generate, []

            def changed(args):
                seen.append((args.level, dict(args.eased)))
                return bent(args.level, *real(args), args.eased)
            args = generate._parser(contract.families()).parse_args([*VESSELS, "--seed", "2", "--lod", "0", "1", "2"])
            told = io.StringIO()
            with (mock.patch.object(self.vessels, "generate", changed), mock.patch.object(self.vessels, "LEVEL_EASES", (0.5, 0.25), create=True),
                  contextlib.redirect_stdout(told)):
                objs, _, _ = generate.build_asset(self.vessels, args)
            return {o.name for o in objs}, seen, [line for line in told.getvalue().splitlines() if ", level " in line]
        every = {f"{name}_LOD{n}" for name in ("Cup", "Saucer") for n in range(3)}
        plain = [(0, {}), (1, {}), (2, {})]
        self.assertEqual(asked(1.0), (every, plain, []))
        names, seen, told = asked(0.25)
        self.assertEqual((names, seen), (every, [*plain, (2, {"Saucer": 0.5}), (2, {"Saucer": 0.25})]))
        self.assertEqual(len(told), 1)
        self.assertIn("seed 2, level 2: Saucer is made with 0.25 of its slack (Saucer: lit another way", told[0])
        names, _, told = asked(0.0)
        self.assertEqual(names, every - {"Saucer_LOD2"})
        self.assertIn("Saucer stays as it is at level 1", told[0])
        self.assertEqual(asked(0.0), asked(0.0))

        def finer(level, objs, doc):        # as a cut may split the few faces of a coarser mesh in more
            if level == 2:
                mesh = bmesh.new()
                mesh.from_mesh(objs[1].data)
                bmesh.ops.subdivide_edges(mesh, edges=mesh.edges[:], cuts=2, use_grid_fill=True)
                mesh.to_mesh(objs[1].data)
                mesh.free()
            return objs, doc
        with self.assertRaisesRegex(generate.Refused, "Saucer: more triangles at a coarser level"):
            self.build(finer)
        told = io.StringIO()
        with mock.patch.object(self.vessels, "LEVEL_EASES", (0.5, 0.25), create=True), contextlib.redirect_stdout(told):
            self.assertEqual({o.name for o in self.build(finer)[0]}, every - {"Saucer_LOD2"})
        self.assertIn("Saucer stays as it is at level 1 (Saucer: more triangles", told.getvalue())
        with mock.patch.object(self.vessels, "LEVEL_EASES", (0.5, 0.25), create=True), self.assertRaisesRegex(generate.Refused, "another origin"):
            def aside(level, objs, doc):
                objs[1].location.x += 0.01 * level
                return objs, doc
            self.build(aside)

    def test_an_object_that_its_family_excepts_may_be_lit_another_way(self):
        def bent(level, objs, doc):
            if level == 2:
                objs[1].data.normals_split_custom_set([(0.6, 0.0, 0.8)] * len(objs[1].data.loops))
            return objs, doc
        told = self.vessels.validate
        for name, passes in (("Saucer", True), ("Cup", False)):
            with mock.patch.object(self.vessels, "validate", lambda args: replace(told(args), light={name: "a test"})):
                if passes:
                    self.build(bent)
                else:
                    with self.assertRaisesRegex(generate.Refused, "Saucer: lit another way"):
                        self.build(bent)

    def made_at(self, *levels: int) -> tuple[list, dict]:
        """The asset of a family that makes these levels where it is asked for 0, 1 and 2."""
        real = self.vessels.generate
        args = generate._parser(contract.families()).parse_args([*VESSELS, "--seed", "2", "--lod", "0", "1", "2"])
        with mock.patch.object(self.vessels, "generate",
                               lambda args: real(types.SimpleNamespace(**{**vars(args), "level": levels[args.level]}))):
            objs, doc, _ = generate.build_asset(self.vessels, args)
        return objs, doc

    def test_a_family_that_ignores_the_level_is_refused(self):
        with self.assertRaisesRegex(generate.Refused, "no coarser than level 0: .* at level 1.*args.level.*so plain"):
            self.made_at(0, 0, 0)
        with mock.patch.object(self.vessels, "generate", functools.partial(self._at_level_0, self.vessels.generate)):
            self.assertIn("no coarser than level 0", built_problem_of(*VESSELS, "--seed", "2"))

    @staticmethod
    def _at_level_0(real, args):
        return real(types.SimpleNamespace(**{**vars(args), "level": 0}))

    def test_more_triangles_at_a_coarser_level_are_refused(self):
        with self.assertRaisesRegex(generate.Refused, "Cup: more triangles at a coarser level: .* at level 2"):
            self.made_at(0, 2, 1)

    def test_a_level_with_as_many_triangles_as_the_last_is_no_copy_of_it(self):
        objs, doc = self.made_at(0, 1, 1)
        self.assertEqual({o.name for o in objs}, {"Cup_LOD0", "Cup_LOD1", "Saucer_LOD0", "Saucer_LOD1"})
        counts = [entry["triangles"] for entry in doc["lod"]["levels"]]
        self.assertTrue(counts[0] > counts[1] == counts[2], counts)

    def test_an_asset_at_the_least_size_may_measure_a_little_less_at_a_coarser_level(self):
        """By what its outline may stray, and level 0 by nothing."""
        def narrower(share, at):
            def change(level, objs, doc):
                if level == at:
                    for v in objs[1].data.vertices:
                        v.co.x *= 1 - share
                        v.co.y *= 1 - share
                return objs, doc
            return change
        objs, _ = self.build(lambda level, objs, doc: (objs, doc))
        dish = next(o for o in objs if o.name == "Saucer_LOD0")
        told, tight = self.vessels.validate, tuple((c, 2 * c) for c in dish.dimensions)

        def at_its_least(args):
            return replace(told(args), size=(*tight[:2], told(args).size[2]))
        with mock.patch.object(self.vessels, "validate", at_its_least):
            self.build(narrower(0.015, at=2))
            for share, at in ((0.015, 0), (0.06, 2)):
                with self.assertRaisesRegex(generate.Refused, "size out of range"):
                    self.build(narrower(share, at))

    def test_pictures_show_each_level_by_itself(self):
        drawn = []

        def preview(path, objs, **_):
            seen = {o.name for o in bpy.data.objects if not o.hide_render}
            drawn.append((os.path.basename(path), {o.name for o in objs}, seen))
            return "CPU"
        with mock.patch.object(generate, "render_preview", preview):
            generate.main([*VESSELS, "--seed", "2", "--lod", "0", "2", "--preview", os.path.join(self.tmp, "p.png")])
        self.assertEqual(drawn, [(f"p_LOD{n}.png", names, names) for n in (0, 2)
                                 for names in [{f"Cup_LOD{n}", f"Saucer_LOD{n}"}]])
        shown = []

        def sheet(path, cells, labels, **kw):
            shown.append((labels, [len(cell) for cell in cells], kw["columns"]))
            return "CPU"
        with mock.patch.object(generate, "render_sheet", sheet):
            generate.main([*VESSELS, "--seed", "1", "--count", "2", "--lod", "0", "1", "2", "--sheet-only", "--out-dir", self.tmp])
        self.assertEqual(shown, [([f"{s}_LOD{n}" for s in (1, 2) for n in range(3)], [1, 1, 1, 2, 2, 2], 6)])
        self.assertEqual([len(c) for _, c in generate.sheet_chunks(range(20), 3)], [16, 4])


class RefusalTests(unittest.TestCase):
    """A bad asset: seeds 1, 2 and 3 of the vessels break a rule of the plan, of the built mesh, or raise."""

    def setUp(self):
        self.out = os.path.join(temp_dir(self), "out")
        vessels = contract.families()["vessels"]
        validate, build = vessels.validate, vessels.generate

        def told(args):
            found = validate(args)
            return replace(found, problem=Problem("handle", "floats", "at 0.1")) if args.seed == 1 else found

        def built(args):
            if args.seed == 3:
                raise RuntimeError("no such cup")
            objs, doc = build(args)
            if args.seed == 2:
                objs[0].location.z -= 0.01
            return objs, doc
        for name, fake in (("validate", told), ("generate", built)):
            patch = mock.patch.object(vessels, name, fake)
            patch.start()
            self.addCleanup(patch.stop)

    def files_of_an_earlier_run(self, *names):
        os.makedirs(self.out, exist_ok=True)
        for name in names:
            with open(os.path.join(self.out, name), "w") as f:
                f.write("an earlier run's")

    def test_a_single_run_writes_nothing_and_keeps_nothing_old(self):
        path = os.path.join(self.out, "a")
        for seed, words in (("1", "vessels cup seed 1 is refused: handle: floats: at 0.1"),
                            ("2", "vessels cup seed 2 is refused: Cup: below the ground"),
                            ("3", "vessels cup seed 3 is refused: asset: its generator raised: .*no such cup")):
            self.files_of_an_earlier_run("a.glb", "a.json", "a.png", "a.blend", "ab.glb", "manifest.json")
            with self.assertRaisesRegex(SystemExit, words):
                generate.main([*VESSELS, "--seed", seed, "--out", path + ".glb", "--preview", path + ".png",
                               "--blend", path + ".blend"])
            self.assertEqual(sorted(os.listdir(self.out)), ["ab.glb", "manifest.json"])

    def test_a_batch_goes_on_without_it(self):
        shown = []
        self.files_of_an_earlier_run(*(f"cup_{seed}{end}" for seed in (1, 2, 3) for end in (".glb", ".json")))
        with mock.patch.object(generate, "render_sheet",
                               lambda path, assets, labels, **_: shown.append((len(assets), labels)) or "CPU"), \
                self.assertRaisesRegex(SystemExit, "3 of 5 vessels refused, seeds 1, 2, 3"):
            generate.main([*VESSELS, "--count", "5", "--jobs", "1", "--out-dir", self.out])
        self.assertEqual(shown, [(2, ["0", "4"])])
        self.assertEqual(sorted(os.listdir(self.out)), ["cup_0.glb", "cup_0.json", "cup_4.glb", "cup_4.json",
                                                        "manifest.json"])
        with open(os.path.join(self.out, "manifest.json")) as f:
            manifest = json.load(f)
        self.assertEqual([a["seed"] for a in manifest["assets"]], [0, 4])
        self.assertEqual([(r["seed"], r["part"], r["rule"]) for r in manifest["rejected"]],
                         [(1, "handle", "floats"), (2, "Cup", "below the ground"),
                          (3, "asset", "its generator raised")])

    def test_a_sheet_of_refused_seeds_alone_goes(self):
        old = ["cup_1.glb", "cup_1.json", "cup_9.glb", "sheet.png", "sheet_01.png", "sheet_plain.png"]
        for argv, left in ((["--sheet-only"], ["cup_1.glb", "cup_1.json", "cup_9.glb", "sheet_01.png",
                                               "sheet_plain.png"]),
                           (["--no-sheet"], ["cup_9.glb", "manifest.json", *old[3:]]),
                           (["--plain"], ["cup_9.glb", "manifest.json", "sheet_01.png"]),
                           (["--view", "front", "rear", "--plain"],
                            ["cup_9.glb", "manifest.json", "sheet.png", "sheet_01.png", "sheet_plain.png"])):
            if "rear" in argv:
                old += ["sheet_front.png", "sheet_rear.png", "sheet_rear_plain.png"]
            self.files_of_an_earlier_run(*old)
            with self.assertRaisesRegex(SystemExit, "3 of 3 vessels refused"):
                generate.main([*VESSELS, "--seed", "1", "--count", "3", "--jobs", "1", "--out-dir", self.out, *argv])
            self.assertEqual(sorted(os.listdir(self.out)), left, argv)


class ProcessTests(unittest.TestCase):
    """A batch shared out over processes; that its files are the same is in test_repeat.py."""

    def setUp(self):
        self.out = os.path.join(temp_dir(self), "out")

    def run_tool(self, family: list[str], *argv: str, count: int = 4) -> None:
        generate.main([*family, "--count", str(count), "--out-dir", self.out, *argv])

    def test_the_sheet_shows_what_the_processes_built(self):
        shown = {}

        def fake(path, assets, labels, **kw):
            shown.update({label: sum(len(o.data.polygons) for o in objs)
                          for label, objs in zip(labels, assets)})
            return "CPU"
        with mock.patch.object(generate, "render_sheet", fake):
            self.run_tool(VESSELS, "--jobs", "2", "--sheet-only")
        parser = generate._parser(contract.families())
        alone = {}
        for seed in range(4):
            args = parser.parse_args([*VESSELS, "--seed", str(seed)])
            objs, _doc, _side = generate.build_asset(contract.families()["vessels"], args)
            alone[str(seed)] = sum(len(o.data.polygons) for o in objs)
        self.assertEqual(shown, alone)
        self.assertEqual(os.listdir(self.out), [])

    def test_a_killed_process_fails_the_run_and_names_its_seed(self):
        started = []
        real = subprocess.Popen

        def start(*args, **kwargs):
            started.append(real(*args, **kwargs))
            if len(started) == 2:
                started[1].kill()
            return started[-1]
        os.mkdir(self.out)
        with open(os.path.join(self.out, "manifest.json"), "w") as f:
            f.write("an earlier batch's")
        # seeds enough that the living process would still be building
        with mock.patch.object(subprocess, "Popen", start), \
                self.assertRaisesRegex(SystemExit, "seed 1 failed"):
            self.run_tool(CARS, "--jobs", "2", "--no-sheet", count=100)
        self.assertEqual(len(started), 2)
        self.assertTrue(all(p.returncode for p in started))     # none is left running
        # no manifest, no temporary folder, and no asset without its sidecar
        left = os.listdir(self.out)
        self.assertEqual([n for n in left if not n.startswith("hatchback_")], [])
        self.assertEqual(sorted(n[:-4] for n in left if n.endswith(".glb")),
                         sorted(n[:-5] for n in left if n.endswith(".json")))

    def test_a_build_cut_off_leaves_no_file_under_its_name(self):
        def cut_off(path, doc):
            with open(path, "w") as f:
                f.write("{")
            raise OSError("cut off")
        with mock.patch.object(generate, "write_sidecar", cut_off), \
                self.assertRaisesRegex(SystemExit, "seed 0 failed"):
            self.run_tool(VESSELS, "--no-sheet", "--jobs", "1")
        self.assertEqual(os.listdir(self.out), [])

    def test_a_terminated_run_ends_its_processes_and_cleans_up(self):
        for jobs in ("1", "2"):
            run = subprocess.Popen(
                [bpy.app.binary_path, "-b", "--factory-startup", "-P", generate.__file__, "--",
                 *CARS, "--count", "100", "--jobs", jobs, "--sheet-only", "--out-dir", self.out],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            try:
                end = time.monotonic() + 60
                while time.monotonic() < end and not any(   # until the first asset is kept
                        n.endswith(".blend") for _, _, names in os.walk(self.out) for n in names):
                    time.sleep(0.05)
                run.send_signal(signal.SIGTERM)
                self.assertNotEqual(run.wait(60), 0)
                self.assertEqual(os.listdir(self.out), [])
                with self.assertRaises(ProcessLookupError):     # nobody left in its group
                    os.killpg(run.pid, 0)
            finally:
                try:
                    os.killpg(run.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass

    def test_a_build_that_raises_is_refused_and_fails_the_command(self):
        for jobs in ("1", "2"):
            run = subprocess.run(
                [bpy.app.binary_path, "-b", "--factory-startup", "-P", generate.__file__, "--",
                 "buildings", "--width", "-1", "--count", "2", "--jobs", jobs, "--no-sheet",
                 "--out-dir", self.out],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            self.assertNotEqual(run.returncode, 0, run.stdout)
            self.assertIn("buildings brownstone seed 1 is refused: asset: its generator raised", run.stdout)
            self.assertIn("ValueError", run.stdout)             # the reason is shown
            self.assertIn("2 of 2 buildings refused, seeds 0, 1", run.stdout)
            with open(os.path.join(self.out, "manifest.json")) as f:
                manifest = json.load(f)
            self.assertEqual((manifest["assets"], [r["seed"] for r in manifest["rejected"]]), ([], [0, 1]))

    def test_small_batches_stay_in_one_process(self):
        asked = []

        def fake(args, argv, seeds, tmp, jobs):
            asked.append((len(seeds), jobs))
            return []
        with mock.patch.object(generate, "_build_in_processes", fake), \
                mock.patch.object(generate, "_batch_asset", lambda *_: {"seed": 0, "side": FLOOR}):
            for count, jobs in ((7, None), (8, None), (48, None), (2, "5"), (48, "1")):
                self.run_tool(VESSELS, "--no-sheet", *(["--jobs", jobs] if jobs else []),
                              count=count)
        self.assertEqual(asked, [(8, 2), (48, 3), (2, 2)])


class ContractTests(unittest.TestCase):
    def test_every_family_sidecar_names_family_kind_and_variants(self):
        parser = generate._parser(contract.families())
        for name, family in contract.families().items():
            _objs, doc, _side = generate.build_asset(family, parser.parse_args([name]))
            self.assertEqual(contract.check_sidecar(name, doc), [], name)
            self.assertEqual(doc["family"], name)

    def built_with(self, name: str, seed: int) -> tuple[list, dict]:
        """The seed properties of the objects that a run of a family's default asset wrote, and its sidecar."""
        out = os.path.join(temp_dir(self), "a.glb")
        generate.main([name, "--seed", str(seed), "--out", out])
        self.assertTrue(os.path.getsize(out))
        with open(out[:-4] + ".json") as f:
            doc = json.load(f)
        kept = [v for o in bpy.data.objects for k, v in o.items() if k.endswith("_gen_seed")]
        self.assertEqual(len(kept), len(bpy.data.objects), "an object without its seed")
        return kept, doc

    def test_every_family_writes_a_seed_past_blenders_integers(self):
        """The property is text there, and the sidecar has the number."""
        for name in contract.families():
            with self.subTest(name):
                kept, doc = self.built_with(name, 4294967295)
                self.assertEqual(set(kept), {"4294967295"})
                self.assertEqual(doc["spec"]["seed"], 4294967295)

    def test_every_family_keeps_a_small_seed_as_an_integer(self):
        for name in contract.families():
            with self.subTest(name):
                kept, _doc = self.built_with(name, 3)
                self.assertEqual({(type(v), v) for v in kept}, {(int, 3)})

    def test_a_stamp_turns_to_text_where_blenders_integers_end(self):
        obj = bpy.data.objects.new("stamped", None)
        for value, kept in ((2 ** 31 - 1, 2 ** 31 - 1), (2 ** 31, "2147483648"),
                            (-2 ** 31, -2 ** 31), (-2 ** 31 - 1, "-2147483649"), (True, True), ("cup", "cup")):
            stamp(obj, "some_gen", value=value)
            self.assertEqual((type(obj["some_gen_value"]), obj["some_gen_value"]), (type(kept), kept))
        self.assertIs(obj["some_gen"], True)

    def test_a_sidecar_missing_a_key_is_flagged(self):
        problems = contract.check_sidecar("fake", {"family": "fake", "variants": {}})
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("'kind'", problems[0])
        self.assertIn("families/fake", problems[0])
        fake = types.SimpleNamespace(generate=lambda args: ([], {"family": "fake"}), triangle_targets=lambda _: (1, 1),
                                     validate=lambda args: Validation("x", None, ((0.0, 1.0),) * 3))
        with mock.patch.object(generate, "built_problem", lambda *_: None), self.assertRaises(SystemExit):
            generate.build_asset(fake, types.SimpleNamespace(family="fake", kind="x"))


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
