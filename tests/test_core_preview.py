"""Tests for core/preview.py, the preview render. Run inside Blender:

    blender -b --factory-startup -P tests/test_core_preview.py

Exit code 0 means every test passed.
"""
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

from core.preview import render_preview  # noqa: E402


def _cube(size: float) -> bpy.types.Object:
    """A cube `size` metres across, standing on z = 0."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.mesh.primitive_cube_add(size=size, location=(0, 0, size / 2))
    return bpy.context.active_object


def _camera_at_render(obj: bpy.types.Object, **kwargs) -> dict:
    """The scene camera's clip planes and position while `render_preview` renders `obj`
    (the function removes its camera afterwards), at the cheapest settings it takes."""
    seen = {}

    def grab(scene, *_):
        cam = scene.camera
        seen.update(start=cam.data.clip_start, end=cam.data.clip_end,
                    eye=cam.matrix_world.translation.copy())

    bpy.app.handlers.render_pre.append(grab)
    try:
        with tempfile.TemporaryDirectory() as tmp:
            render_preview(os.path.join(tmp, "p.png"), [obj], width=8, height=8, samples=1,
                           device="CPU", **kwargs)
    finally:
        bpy.app.handlers.render_pre.remove(grab)
    return seen


class TestClipPlanes(unittest.TestCase):
    def assert_box_inside_clip(self, size: float, **kwargs):
        obj = _cube(size)
        cam = _camera_at_render(obj, **kwargs)
        corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
        dists = [(c - cam["eye"]).length for c in corners]
        self.assertLess(cam["start"], min(dists),
                        f"{size} m box: the near plane cuts it; set clip_start from the fit")
        self.assertGreater(cam["end"], max(dists),
                           f"{size} m box: the far plane cuts it; set clip_end from the fit")

    def test_small_subject(self):
        self.assert_box_inside_clip(0.02, ground_size=1)

    def test_large_subject(self):
        self.assert_box_inside_clip(50.0)

    def test_small_subject_ortho(self):
        self.assert_box_inside_clip(0.02, ground_size=1, ortho=True)

    def test_large_subject_street_level(self):
        self.assert_box_inside_clip(50.0, eye_z=1.7)


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
