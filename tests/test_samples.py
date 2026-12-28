"""Tests for the sample pictures (tools/samples.py). Run inside Blender:

    blender -b --factory-startup -P tests/test_samples.py

Exit code 0 means every test passed.
"""
import argparse
import os
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import bpy  # noqa: E402

from core import sheet  # noqa: E402
from core.preview import world_corners  # noqa: E402
from core.rules import CEILING, FLOOR, Problem  # noqa: E402
from tests.temp import temp_dir  # noqa: E402
from tools import generate, samples  # noqa: E402

FAMILY = argparse.Namespace(add_arguments=lambda p: p.add_argument("--kind", choices=("big", "hung")))


def _build(_family, args):
    """A cube on the ground, or one hung from the ceiling; every odd seed is refused."""
    if args.seed % 2:
        raise generate.Refused(args, Problem("leg", "floats", "at 3"))
    generate.empty_scene()
    bpy.ops.mesh.primitive_cube_add(size=2 if args.kind == "big" else 1)
    cube = bpy.context.object
    cube.location.z = 1 if args.kind == "big" else -3
    return [cube], {}, FLOOR if args.kind == "big" else CEILING


class SamplesTests(unittest.TestCase):
    def setUp(self):
        self.folder = temp_dir(self)
        self.shown = []

    def draw(self, build=_build) -> None:
        def fake(path, assets, labels, sides, **how):
            bpy.context.view_layer.update()
            lows = [round(min(c.z for c in world_corners(objs)), 4) for objs in assets]
            self.shown.append((labels, lows, sides, how["columns"]))
            open(path, "w").close()
            return "EEVEE"
        with mock.patch.object(samples, "families", lambda: {"blocks": FAMILY}), \
                mock.patch.object(generate, "build_asset", build), mock.patch.object(sheet, "render_sheet", fake):
            samples.draw_family("blocks", self.folder)

    def put(self, *names: str) -> None:
        for name in names:
            open(os.path.join(self.folder, name), "w").close()

    def test_a_refused_seed_is_passed_over_and_what_hangs_stands_with_the_rest(self):
        self.draw()
        seeds = range(0, 12, 2)
        self.assertEqual(self.shown, [([f"hung {s}" for s in seeds], [0.0] * 6, [CEILING] * 6, 3),
                                      ([f"big {s}" for s in seeds], [0.0] * 6, [FLOOR] * 6, 3)])

    def test_new_pictures_take_the_place_of_the_old_ones_and_nothing_else_goes(self):
        self.put("blocks_2.png", "blocks_4.png", "cars_1.png", "notes.txt")
        self.draw()
        self.assertEqual(sorted(os.listdir(self.folder)), ["blocks_1.png", "blocks_2.png", "cars_1.png", "notes.txt"])

    def test_a_kind_that_is_always_refused_ends_the_run_and_leaves_the_old_pictures(self):
        def refuse(_family, args):
            raise generate.Refused(args, Problem("leg", "floats", "at 3"))
        self.put("blocks_4.png")
        with self.assertRaisesRegex(SystemExit, "blocks big: 20 seeds refused"):
            self.draw(refuse)
        self.assertEqual(os.listdir(self.folder), ["blocks_4.png"])


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
