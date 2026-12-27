"""Tests for core/sheet.py, the contact sheets. Run inside Blender:

    blender -b --factory-startup -P tests/test_core_sheet.py

Exit code 0 means every test passed.
"""
import os
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import bpy  # noqa: E402
import numpy as np  # noqa: E402

from core import preview, sheet  # noqa: E402
from core.materials import COLOR_ATTR, paint, role_material  # noqa: E402
from core.rules import CEILING, FLOOR  # noqa: E402
from core.views import DIRECTIONS, VIEWS  # noqa: E402
from tests.temp import temp_dir  # noqa: E402


def _block(width: float, depth: float, height: float) -> list[bpy.types.Object]:
    """One asset: a block standing on z = 0 at the origin, its origin at its foot."""
    x, y = width / 2, depth / 2
    corners = [(i, j, k) for k in (0, height) for i, j in ((-x, -y), (x, -y), (x, y), (-x, y))]
    mesh = bpy.data.meshes.new("Block")
    mesh.from_pydata(corners, [], [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5),
                                   (2, 3, 7, 6), (3, 0, 4, 7)])
    mesh.materials.append(role_material("T_paint", 0.5, 0.0))
    obj = bpy.data.objects.new("Block", mesh)
    bpy.context.scene.collection.objects.link(obj)
    return [obj]


class SheetTests(unittest.TestCase):
    def setUp(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)

    def render(self, assets, labels=None, **kwargs) -> np.ndarray:
        """The sheet's brightness, rows from the top, at the cheapest settings."""
        path = os.path.join(temp_dir(self), "sheet.png")
        sheet.render_sheet(path, assets, labels or [""] * len(assets), samples=1,
                           device="CPU", plain=True, **kwargs)
        return sheet._read_pixels(path)[..., :3].mean(axis=2)

    def test_sizes_compare_across_cells(self):
        """Cubes of 1 and 2 m: the second is drawn twice as high, on the same ground line."""
        picture = self.render([_block(1, 1, 1), _block(2, 2, 2)], view="side")
        half = picture.shape[1] // 2
        spans = []
        for cell in (picture[:-1, :half - 1], picture[:-1, half:-1]):
            middle = cell[:, cell.shape[1] // 2]
            rows = np.flatnonzero(middle > middle[0] + 0.1)     # lighter than the ground
            spans.append((rows.min(), rows.max()))
        (top1, foot1), (top2, foot2) = spans
        self.assertAlmostEqual((foot2 - top2) / (foot1 - top1), 2.0, delta=0.15)

    def test_a_row_holds_columns_assets_and_the_rest_is_blank(self):
        with mock.patch.object(sheet, "CELL_MAX", (24, 24)), \
                mock.patch.object(sheet, "CELL_MIN", 8):
            picture = self.render([_block(1, 1, 1) for _ in range(sheet.COLUMNS + 1)])
        height, width = picture.shape[0] // 2, picture.shape[1] // sheet.COLUMNS
        self.assertLessEqual(picture.shape[1], 24 * sheet.COLUMNS)
        blank = np.abs(picture - sheet.BLANK) < 0.01
        self.assertTrue(blank[height:, width:].all())           # past the ninth asset
        for row, column in [(0, c) for c in range(sheet.COLUMNS)] + [(1, 0)]:
            cell = blank[row * height:(row + 1) * height, column * width:(column + 1) * width]
            self.assertFalse(cell[:-1, :-1].any(), (row, column))
            self.assertTrue(cell[-1].all() and cell[:, -1].all(), (row, column))

    def test_columns_and_cell_size_are_the_callers_where_given(self):
        picture = self.render([_block(1, 1, 1) for _ in range(4)], columns=3, cell_size=(40, 30))
        self.assertEqual(picture.shape, (60, 120))
        self.assertTrue((np.abs(picture[30:, 40:] - sheet.BLANK) < 0.01).all())      # past the fourth asset

    def test_every_cell_shows_its_label(self):
        assets = [_block(1, 1, 1), _block(1, 1, 1)]
        a, b = (self.render(assets, labels) for labels in (["7", "7"], ["7", "1048"]))
        half = a.shape[1] // 2
        corner = slice(0, sheet.LABEL_SIZE)
        self.assertGreater(a[corner, :60].max(), 0.6)           # light digits
        self.assertGreater(np.abs(a - b)[corner, half:half + 80].max(), 0.5)

    def test_every_view_renders_assets_of_very_different_sizes(self):
        assets = [_block(0.3, 0.3, 0.1), _block(2.0, 4.5, 1.5)]
        for view in VIEWS:
            with mock.patch.object(sheet, "CELL_MAX", (40, 40)), \
                    mock.patch.object(sheet, "CELL_MIN", 8):
                self.assertGreater(self.render(assets, view=view).std(), 0.01, view)

    def test_each_asset_is_over_the_ground_of_its_own_side(self):
        """A clamp beside a lamp on a foot: both on z = 0; one that hangs is over a floor of its own."""
        levels = []

        def look(path, objs, side, frame, **_):
            levels.append(preview.ground_level(side, min(c.z for c in frame.corners)))
            sheet._write_pixels(path, np.zeros((sheet.CELL_MIN, sheet.CELL_MIN, 4), dtype=np.float32))
            return preview.Renderer("cycles", "CPU")
        assets = [_block(1, 1, 1), _block(1, 1, 1), _block(1, 1, 1)]
        assets[1][0].location.z = -0.09
        with mock.patch.object(sheet, "render_preview", look), \
                mock.patch.object(sheet, "_cell_size", lambda *_: (sheet.CELL_MIN, sheet.CELL_MIN)):
            self.render(assets, sides=[FLOOR, FLOOR._replace(past=0.09), CEILING])
        self.assertEqual(levels[:2], [0.0, 0.0])
        self.assertAlmostEqual(levels[2], -0.09 - preview.HUNG_OVER, places=5)

    def test_the_scene_is_left_as_it_was(self):
        assets = [_block(1, 1, 1), _block(1, 1, 1)]
        assets[1][0].hide_render = True
        with mock.patch.object(sheet, "CELL_MAX", (24, 24)):
            self.render(assets)
        self.assertEqual([o.hide_render for objs in assets for o in objs], [False, True])
        self.assertFalse(bpy.context.scene.render.use_stamp)

    def test_objects_go_back_to_their_collections_when_a_cell_fails(self):
        assets = [_block(1, 1, 1), _block(1, 1, 1)]
        own = bpy.data.collections.new("Own")
        bpy.context.scene.collection.children.link(own)
        bpy.context.scene.collection.objects.unlink(assets[1][0])
        own.objects.link(assets[1][0])
        shown = []

        def fail_at_the_second(path, objs, **_):
            shown.append([o.name for o in bpy.context.scene.objects])
            if len(shown) == 2:
                raise RuntimeError("no memory")
            sheet._write_pixels(path, np.zeros((sheet.CELL_MIN, sheet.CELL_MIN, 4), dtype=np.float32))
            return preview.Renderer("cycles", "CPU")
        with mock.patch.object(sheet, "render_preview", fail_at_the_second), \
                mock.patch.object(sheet, "_cell_size", lambda *_: (sheet.CELL_MIN, sheet.CELL_MIN)), \
                self.assertRaises(RuntimeError):
            self.render(assets)
        self.assertEqual(shown, [["Block"], ["Block.001"]])     # one asset in the scene at a time
        self.assertEqual([o.users_collection for (o,) in assets], [(bpy.context.scene.collection,), (own,)])

    def test_a_sheet_frames_as_all_its_corners_would(self):
        """`shared_frame` keeps only the outermost ones."""
        assets = [_block(0.3, 2.0, 0.7), _block(2.0, 0.5, 1.5), _block(1.0, 1.0, 3.0)]
        bpy.context.view_layer.update()
        every = [c for objs in assets for c in preview.world_corners(objs)]
        for view in DIRECTIONS:
            kept = preview.shared_frame(assets, view)
            self.assertLess(len(kept.corners), len(every))
            self.assertEqual(sheet._cell_size(kept, view), sheet._cell_size(preview.Frame(every, 0.0), view), view)

    def test_a_kept_asset_comes_back_whole_and_shares_its_materials(self):
        paths = [os.path.join(temp_dir(self), f"{i}.blend") for i in range(2)]
        for path in paths:
            bpy.ops.wm.read_factory_settings(use_empty=True)
            objs = _block(1, 2, 3)
            paint(objs[0].data, [(0.25, 0.5, 0.75)])
            objs[0].location.x = 4.0
            sheet.save_asset(path, objs)
        bpy.ops.wm.read_factory_settings(use_empty=True)
        assets = [sheet.load_asset(path) for path in paths]
        self.assertEqual([m.name for m in bpy.data.materials], ["T_paint"])
        for (obj,) in assets:
            self.assertIs(obj.data.materials[0], bpy.data.materials["T_paint"])
            self.assertEqual(tuple(obj.location), (4.0, 0.0, 0.0))
            self.assertEqual(tuple(obj.dimensions), (1.0, 2.0, 3.0))
            self.assertEqual(tuple(obj.data.color_attributes[COLOR_ATTR].data[0].color),
                             (0.25, 0.5, 0.75, 1.0))
            self.assertIn(obj, list(bpy.context.scene.objects))

    def test_assets_and_labels_must_match(self):
        for assets, labels in (([], []), ([_block(1, 1, 1)], ["1", "2"])):
            with self.assertRaises(ValueError):
                sheet.render_sheet("never.png", assets, labels)


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
