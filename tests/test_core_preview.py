"""Tests for core/preview.py, the preview render. Run inside Blender:

    blender -b --factory-startup -P tests/test_core_preview.py

Exit code 0 means every test passed.
"""
import os
import sys
import types
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import bpy  # noqa: E402
from bpy_extras.object_utils import world_to_camera_view  # noqa: E402
from mathutils import Vector  # noqa: E402

from core import preview  # noqa: E402
from core.materials import role_material  # noqa: E402
from core.preview import (EYE_HEIGHT, HUNG_OVER, Renderer, choose_renderer, close_up_aim,  # noqa: E402
                          render_preview)
from core.views import CLOSE_UP, DIRECTIONS, EYE_LEVEL, VIEWS  # noqa: E402
from core.rules import CEILING, FLOOR  # noqa: E402
from families.vessels.build import build_vessel  # noqa: E402
from families.vessels.spec import VesselSpec  # noqa: E402
from tests.temp import temp_dir  # noqa: E402


def _cube(size: float) -> bpy.types.Object:
    """A cube `size` metres across, standing on z = 0."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.mesh.primitive_cube_add(size=size, location=(0, 0, size / 2))
    return bpy.context.active_object


def _block(width: float, depth: float, height: float) -> bpy.types.Object:
    """A block standing on z = 0, its sizes in the mesh as a family builds them."""
    obj = _cube(1.0)
    for v in obj.data.vertices:
        v.co = (v.co.x * width, v.co.y * depth, (v.co.z + 0.5) * height)
    obj.location = (0, 0, 0)
    bpy.context.view_layer.update()
    return obj


def _camera_at_render(test: unittest.TestCase, obj: bpy.types.Object, width: int = 8,
                      height: int = 8, marks: tuple = (), **kwargs) -> dict:
    """The scene camera's clip planes and position while `render_preview` renders `obj`
    (the function removes its camera afterwards), where the corners of `obj` fall in the
    picture (0..1 across and up, then the distance) and whether its middle shows `obj`
    and where, and where the points `marks` fall, at the cheapest settings it takes."""
    seen = {}

    def grab(scene, *_):
        cam = scene.camera
        seen.update(start=cam.data.clip_start, end=cam.data.clip_end,
                    eye=cam.matrix_world.translation.copy())
        seen["corners"] = [world_to_camera_view(scene, cam, obj.matrix_world @ Vector(c))
                           for c in obj.bound_box]
        ahead = cam.matrix_world.to_quaternion() @ Vector((0, 0, -1))
        hit = scene.ray_cast(bpy.context.evaluated_depsgraph_get(), seen["eye"], ahead)
        seen["middle"] = hit[0] and hit[4].name == obj.name
        seen["hit"] = hit[1].copy()
        frame = cam.data.view_frame(scene=scene)
        seen["edges"] = [scene.ray_cast(bpy.context.evaluated_depsgraph_get(), cam.matrix_world @ c.lerp(
            Vector((0, 0, c.z)), 0.01) if cam.data.type == "ORTHO" else seen["eye"], ahead)[0] for c in frame]
        ground = scene.objects["PreviewGround"]
        seen["level"], seen["hidden"] = ground.location.z, ground.hide_render
        seen["marks"] = [world_to_camera_view(scene, cam, Vector(m)) for m in marks]

    bpy.app.handlers.render_pre.append(grab)
    try:
        render_preview(os.path.join(temp_dir(test), "p.png"), [obj], width=width, height=height,
                       samples=1, device="CPU", **kwargs)
    finally:
        bpy.app.handlers.render_pre.remove(grab)
    return seen


class TestClipPlanes(unittest.TestCase):
    def assert_box_inside_clip(self, size: float, **kwargs):
        obj = _cube(size)
        cam = _camera_at_render(self, obj, **kwargs)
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


class TestViews(unittest.TestCase):
    CUP, CAR = (0.08, 0.08, 0.11), (1.8, 4.6, 1.45)
    HOUSE, TOWER = (6.5, 14.0, 14.0), (34.0, 30.0, 200.0)

    def assert_framed(self, corners, where):
        """Every corner in the picture, and the asset spanning over half of it one way."""
        for c in corners:
            self.assertTrue(0 <= c.x <= 1 and 0 <= c.y <= 1 and c.z > 0, (where, c))
        spans = [max(c[i] for c in corners) - min(c[i] for c in corners) for i in (0, 1)]
        self.assertGreater(max(spans), 0.5, where)

    def each(self, sizes, views):
        """(what was asked, the camera) per size and view; a car in an upright picture too."""
        for size in sizes:
            for view in views:
                for width, height in ((12, 9), (9, 12)) if size == self.CAR else ((12, 9),):
                    yield (size, view, width), _camera_at_render(
                        self, _block(*size), width, height, view=view)

    def test_directions_frame_the_whole_asset(self):
        for where, cam in self.each((self.CUP, self.CAR, self.HOUSE, self.TOWER), DIRECTIONS):
            self.assert_framed(cam["corners"], where)

    def test_the_ground_fills_an_ortho_picture(self):
        """It is kept small there; a sheet still shows no edge of it, whatever the asset's shape."""
        lowest = min((v for v in DIRECTIONS if DIRECTIONS[v][2] > 0), key=lambda v: Vector(DIRECTIONS[v]).normalized().z)
        for size in (self.CUP, self.CAR, self.HOUSE, self.TOWER):
            cell = max(3, min(16, round(12 * size[2] / max(size[:2]))))     # about the asset's own shape
            for width, height in ((12, 12), (12, cell)):
                cam = _camera_at_render(self, _block(*size), width, height, view=lowest, ortho=True)
                self.assertEqual(cam["edges"], [True] * 4, (size, width, height))

    def test_from_below_no_ground_hides_the_asset(self):
        for size in (self.CUP, self.CAR):
            cam = _camera_at_render(self, _block(*size), 12, 9, view="below")
            self.assertLess(cam["eye"].z, 0.0)
            self.assertTrue(cam["hidden"])

    def test_the_ground_is_a_room_under_what_hangs(self):
        lamp = _block(0.4, 0.4, 1.0)
        lamp.location.z = -1.0
        bpy.context.view_layer.update()
        for view in ("front", EYE_LEVEL, CLOSE_UP):
            cam = _camera_at_render(self, lamp, 12, 9, view=view, side=CEILING)
            self.assertAlmostEqual(cam["level"], -1.0 - HUNG_OVER, places=5)
            self.assertFalse(cam["hidden"])
            self.assertTrue(cam["middle"], view)
        self.assertEqual(_camera_at_render(self, _block(*self.CUP))["level"], 0.0)

    def test_what_stands_is_on_its_ground_whatever_of_it_goes_lower(self):
        """A clamp's jaw is under the table top: the ground does not go down with it, nor does the camera."""
        lamp = _block(0.4, 0.1, 0.5)
        lamp.location.z = -0.09
        bpy.context.view_layer.update()
        for view in ("front", EYE_LEVEL):
            cam = _camera_at_render(self, lamp, 12, 9, view=view, side=FLOOR._replace(past=0.09))
            self.assertEqual(cam["level"], 0.0)
        self.assertAlmostEqual(cam["eye"].z, EYE_HEIGHT, places=5)

    def test_eye_level_frames_what_a_person_sees_whole(self):
        for where, cam in self.each((self.CUP, self.CAR), (EYE_LEVEL,)):
            self.assertAlmostEqual(cam["eye"].z, EYE_HEIGHT, places=4)
            self.assertLess(cam["eye"].length, 8.0, where)      # near it
            self.assert_framed(cam["corners"], where)

    def test_eye_level_shows_the_foot_of_a_tower(self):
        for where, cam in self.each((self.TOWER,), (EYE_LEVEL,)):
            self.assertAlmostEqual(cam["eye"].z, EYE_HEIGHT, places=4)
            self.assertTrue(cam["middle"], where)
            near = min(cam["corners"], key=lambda c: c.z)       # the nearest foot corner
            self.assertTrue(0 < near.y < 0.5, (where, near))
            self.assertGreater(max(c.y for c in cam["corners"]), 1.0, where)

    def test_close_up_fills_the_picture_with_a_part(self):
        for where, cam in self.each((self.CUP, self.CAR, self.HOUSE, self.TOWER), (CLOSE_UP,)):
            self.assertTrue(cam["middle"], where)
            spans = [max(c[i] for c in cam["corners"]) - min(c[i] for c in cam["corners"])
                     for i in (0, 1)]
            self.assertGreater(max(spans), 1.2, where)

    def test_close_up_shows_the_cup_and_not_its_saucer(self):
        saucer = _block(0.2, 0.2, 0.02)
        cup = saucer.copy()
        cup.data = saucer.data.copy()
        for v in cup.data.vertices:
            v.co = (v.co.x * 0.4, v.co.y * 0.4, v.co.z * 3.5)
        bpy.context.scene.collection.objects.link(cup)
        with bpy.context.temp_override(active_object=saucer, object=saucer,
                                       selected_editable_objects=[saucer, cup]):
            bpy.ops.object.join()
        cam = _camera_at_render(self, saucer, 12, 9, view=CLOSE_UP, marks=((0.0, -0.04, 0.07),))
        self.assertGreater(cam["hit"].z, 0.03, "the middle of the picture is not the cup")
        rim = cam["marks"][0]
        self.assertTrue(0 < rim.x < 1 and 0 < rim.y < 1, rim)

    def test_close_up_aims_at_the_rim_of_every_cup_on_a_saucer(self):
        """The low, wide teacups are the hard ones: their saucer reaches 0.41 of the height."""
        for form in ("teacup", "espresso"):
            for seed in range(20):
                bpy.ops.wm.read_factory_settings(use_empty=True)
                objs = build_vessel(VesselSpec(seed=seed, form=form, saucer=True))
                corners = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
                lo, hi = (Vector([f(c[i] for c in corners) for i in range(3)])
                          for f in (min, max))
                aim, _span = close_up_aim(objs, lo, hi)
                self.assertGreater(aim.z, 0.7 * hi.z, (form, seed))

    def test_eye_level_faces_the_front_of_a_deep_lot(self):
        for depth in (14.0, 50.0, 80.0):
            y = -depth / 2      # the facade's plane
            cam = _camera_at_render(self, _block(6.0, depth, 16.0), 12, 9, view=EYE_LEVEL,
                                    marks=((-3, y, 1.7), (3, y, 1.7), (3, -y, 1.7)))
            self.assertLess(cam["eye"].y, y - 5.0, depth)
            left, corner, back = (m.x for m in cam["marks"])
            self.assertTrue(0 <= left < corner <= 1, (depth, left, corner))
            self.assertGreater(corner - left, abs(back - corner), depth)    # over the side

    def test_a_wrong_view_is_refused(self):
        obj = _cube(1.0)
        for kwargs in ({"view": "top"}, {"view": EYE_LEVEL, "ortho": True},
                       {"view": CLOSE_UP, "eye_z": 1.7}):
            with self.assertRaises(ValueError, msg=kwargs):
                _camera_at_render(self, obj, **kwargs)
        self.assertEqual(len(VIEWS), len(set(VIEWS)))


class TestSceneIsLeftAlone(unittest.TestCase):
    def test_materials_and_world_are_put_back(self):
        obj = _cube(1.0)
        mat = role_material("T_paint", 0.3, 0.0)
        obj.data.materials.append(mat)
        world = bpy.context.scene.world = bpy.data.worlds.new("Mine")

        def state():
            sockets = mat.node_tree.nodes["Principled BSDF"].inputs
            return ([sockets[n].default_value for n in
                     ("Alpha", "Coat Weight", "Coat Roughness", "Coat IOR")],
                    sorted(o.name for o in bpy.data.objects),
                    sorted(m.name for m in bpy.data.materials),
                    sorted(w.name for w in bpy.data.worlds))
        before = state()
        during = []

        def grab(*_):
            during.append(state()[0])
        bpy.app.handlers.render_pre.append(grab)
        try:
            _camera_at_render(self, obj, see_through=("T_paint",))
        finally:
            bpy.app.handlers.render_pre.remove(grab)
        self.assertNotEqual(during[0], before[0])       # coated and faded for the render
        self.assertEqual(state(), before)
        self.assertEqual(bpy.context.scene.world, world)

    def test_plain_is_one_grey_with_darker_glass_for_the_render_alone(self):
        obj = _cube(1.0)
        paint, glass = role_material("T_paint", 0.3, 0.0), role_material("T_glass", 0.1, 0.2)

        def looks():
            out = []
            for mat in (paint, glass):
                s = mat.node_tree.nodes["Principled BSDF"].inputs
                out.append((len(s["Base Color"].links), round(s["Base Color"].default_value[0], 4),
                            round(s["Roughness"].default_value, 4), s["Coat Weight"].default_value))
            return out

        def render(materials):
            obj.data.materials.clear()
            for m in materials:
                obj.data.materials.append(m)
            before, during = looks(), []
            grab = lambda *_: during.append(looks())    # noqa: E731
            bpy.app.handlers.render_pre.append(grab)
            try:
                _camera_at_render(self, obj, plain=True)
            finally:
                bpy.app.handlers.render_pre.remove(grab)
            self.assertEqual(looks(), before)
            return during[0]

        grey, dark = ((0, tone, preview.PLAIN_ROUGHNESS, 0.0)
                      for tone in (preview.PLAIN_GREY, preview.PLAIN_GLASS))
        self.assertEqual(render((paint, glass)), [grey, dark])
        self.assertEqual(render((glass,))[1], grey)     # a tumbler: nothing to tell it from


EEVEE, GPU, CPU = Renderer("eevee", "GPU"), Renderer("cycles", "GPU"), Renderer("cycles", "CPU")


class TestRenderer(unittest.TestCase):
    def run_failing_on(self, first: Renderer, *failing: Renderer) -> tuple[Renderer, list[Renderer]]:
        scene = types.SimpleNamespace(cycles=types.SimpleNamespace(device=None))
        tried, now = [], []

        def set_up(scene, renderer, *_):
            scene.cycles.device = renderer.device
            now[:] = [renderer]

        def render(**_):
            tried.append(now[0])
            if now[0] in failing:
                raise RuntimeError("out of memory")
        ops = types.SimpleNamespace(render=types.SimpleNamespace(render=render))
        with mock.patch.object(preview, "bpy", types.SimpleNamespace(ops=ops)), \
                mock.patch.object(preview, "_set_up", set_up):
            return preview._render(scene, first, 1, 1.0), tried

    def test_a_render_that_fails_on_the_gpu_runs_on_the_cpu(self):
        for first in (EEVEE, GPU):
            self.assertEqual(self.run_failing_on(first, first), (CPU, [first, CPU]))
            self.assertEqual(self.run_failing_on(first), (first, [first]))
            with self.assertRaises(RuntimeError):
                self.run_failing_on(first, first, CPU)

    def choose(self, engine=None, device=None, problem=None, free=6000.0) -> Renderer:
        with mock.patch.object(preview, "eevee_problem", lambda: problem), \
                mock.patch.object(preview, "choose_render_device", lambda: "CPU"), \
                mock.patch.object(preview, "_gpu_load", lambda: free and (0.0, free)):
            return choose_renderer(engine, device)

    def test_eevee_draws_unless_cycles_or_the_cpu_is_asked_for(self):
        for asked, drawn in (((), EEVEE), (("eevee",), EEVEE), (("eevee", "GPU"), EEVEE),
                             ((None, "GPU"), EEVEE), ((None, "CPU"), CPU), (("cycles",), CPU),
                             (("cycles", "GPU"), GPU)):
            self.assertEqual(self.choose(*asked), drawn, asked)
        for wrong in (("eevee", "CPU"), ("workbench",)):
            with self.assertRaises(ValueError, msg=wrong):
                self.choose(*wrong)

    def test_cycles_stands_in_where_eevee_cannot_run(self):
        self.assertEqual(self.choose(problem="no card"), CPU)
        self.assertEqual(self.choose("eevee", problem="no card"), CPU)
        self.assertEqual(self.choose(None, "GPU", problem="no card"), GPU)
        self.assertEqual(self.choose(free=300.0), CPU)      # the card is full
        self.assertEqual(self.choose(free=None), EEVEE)     # not NVIDIA's: its load is unknown

    def test_a_shader_folder_that_cannot_be_made_stops_nothing(self):
        in_the_way = os.path.join(temp_dir(self), "file")
        open(in_the_way, "w").close()       # not a read-only folder: root may write to those
        name = "__GL_SHADER_DISK_CACHE_PATH"
        with mock.patch.object(preview, "SHADERS", os.path.join(in_the_way, "gl-shaders")), \
                mock.patch.dict(os.environ):
            os.environ.pop(name, None)
            self.assertEqual(self.choose(), EEVEE)
            self.assertNotIn(name, os.environ)

    def test_the_check_for_a_graphics_card(self):
        for said, words in (("noise\ngraphics: NVIDIA Some Card 9\n", None),
                            ("graphics: SOFTWARE llvmpipe (LLVM 20)\n", "only llvmpipe"),
                            ("Writing: blender.crash.txt\n", "no OpenGL")):
            done = types.SimpleNamespace(stdout=said)
            with mock.patch.object(preview.subprocess, "run", lambda *_, **__: done):
                problem = preview.eevee_problem.__wrapped__()
            if words is None:
                self.assertIsNone(problem)
            else:
                self.assertIn(words, problem)

    def test_a_picture_is_drawn_whatever_this_machine_has(self):
        """The real check and the real engine: EEVEE here, Cycles where there is no card."""
        obj = _cube(1.0)
        path = os.path.join(temp_dir(self), "p.png")
        used = render_preview(path, [obj], width=16, height=16, samples=1)
        self.assertEqual(used == EEVEE, bpy.context.scene.render.engine == "BLENDER_EEVEE")
        if preview.eevee_problem():
            self.assertEqual(used.engine, "cycles")
        self.assertTrue(os.path.isfile(path))


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
