"""Tests for the cars family. Run inside Blender:

    blender -b --factory-startup -P tests/test_cars.py

The plans, sidecar and seed sweep are in tests/pure_cars.py. Exit code 0 means every test
passed. Previews land in tests/out/.
"""
import json
import math
import os
import struct
import sys
import time
import unittest
from dataclasses import replace
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import bmesh  # noqa: E402
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402
from mathutils.kdtree import KDTree  # noqa: E402

from core.built import built_problem  # noqa: E402
from core.export import export_glb  # noqa: E402
from core.materials import hex_to_linear  # noqa: E402
from core.preview import render_preview  # noqa: E402
from core.rules import Validation, box_of, boxes_meet  # noqa: E402
from families.cars import build  # noqa: E402
from families.cars.build import SMOOTH_ANGLE, build_car, build_shell  # noqa: E402
from families.cars.kinds import KINDS  # noqa: E402
from families.cars.laid import PANEL_EDGE  # noqa: E402
from core.mesh import lerp, triangles  # noqa: E402
from families.cars.plan import ROLES, plan_car, plan_to_dict  # noqa: E402
from families.cars.rules import OPEN, size_ranges  # noqa: E402
from families.cars.spec import WHEEL_STYLES, CarSpec  # noqa: E402
from tests.glb import colors_by_material  # noqa: E402
from tests.temp import temp_dir  # noqa: E402

OUT = os.path.join(ROOT, "tests", "out")
os.makedirs(OUT, exist_ok=True)
WHEELS = ("Wheel_FL", "Wheel_FR", "Wheel_RL", "Wheel_RR")
TOL = 1e-4
# (kind, design) of every row of numbers a car is made from
ROWS = [(name, design if kind.designs else None) for name, kind in KINDS.items() for design in kind.rows]


def _fresh_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def _world_verts(obj):
    return [obj.matrix_world @ v.co for v in obj.data.vertices]


def _shell_facts(shell):
    """What the tests ask of the cut shell, taken before build_car splits it by role."""
    bm = bmesh.new()
    bm.from_mesh(shell.data)
    facts = {"skipped": shell["skipped_cuts"], "closed": all(e.is_manifold for e in bm.edges),
             "volume": bm.calc_volume(signed=True),
             "smallest": min(f.calc_area() for f in bm.faces),
             "half_width": max(abs(v.co.x) for v in bm.verts),
             "tree": BVHTree.FromBMesh(bm)}
    bm.free()
    return facts


def _built(spec, plan=None):
    """The car's plan, its objects by name in build order, and the facts of its shell, the planned
    meshes among them."""
    _fresh_scene()
    plan = plan or plan_car(spec)
    seen, dissolved = [], []
    real_dissolve = build._dissolve_slivers

    def dissolve(body, thin):
        dissolved.append(real_dissolve(body, thin))
        return dissolved[-1]

    def shell_then_facts(plan, car, collection):
        shell = build_shell(plan, car, collection)
        seen.append(_shell_facts(shell) | {"dissolved": dissolved[0], "car": car})
        return shell
    with (mock.patch.object(build, "build_shell", shell_then_facts),
          mock.patch.object(build, "_dissolve_slivers", dissolve)):
        objs = build.build_car(spec, plan=plan)
    return plan, {o.name: o for o in objs}, seen[0]


class EveryKindTests(unittest.TestCase):
    """Checks that hold for any car, each run on two cars or more of every design and three of a kind without, every
    roofline among them, all on the heaviest wheel style: a build takes most of a second, so each car is built
    once. Reaching a kind's ceiling (`rule_objects`) means the car needs optimising, not a shape trimmed to fit."""

    def test_every_rule_on_every_kind(self):
        for kind, design in ROWS:
            roofs = sorted(set((KINDS[kind].rows[design] if design else KINDS[kind]).roofs))
            wheels = max(WHEEL_STYLES, key=lambda w: triangles(plan_car(CarSpec(kind, 0, wheels=w, design=design)).meshes().wheel))
            for seed in range(max(len(roofs), 2 if design else 3)):
                plan, objs, shell = _built(CarSpec(kind, seed, roof=roofs[seed % len(roofs)], wheels=wheels, design=design))
                rules = [self.rule_cut_shell_is_closed_and_outward, self.rule_shut_lines_are_cut,
                         self.rule_objects, self.rule_glass, self.rule_ground_and_wheels]
                if seed == 1:
                    rules += [self.rule_no_daylight, self.rule_dimensions]
                for rule in rules:
                    with self.subTest(rule=rule.__name__, kind=kind, design=design, seed=seed):
                        rule(plan, objs, shell)

    def test_more_bodies_are_whole(self):
        """No cut skipped and the body closed: on more sedans, which bear the most cuts, on a
        pickup whose flap takes less volume than rounding does, and where dissolving all the slivers would open it (the last six)."""
        real_dissolve, kept = build._dissolve_slivers, []

        def dissolve(body, thin):
            done = real_dissolve(body, thin)
            kept.extend([] if done else [(kind, seed)])
            return done
        for kind, seed in (*(("sedan", seed) for seed in range(9, 19)), ("pickup", 1022),
                           ("pickup", 38), ("pickup", 51), ("van", 15), ("suv", 52), ("coupe", 36),
                           ("hatchback", 47)):
            _fresh_scene()
            with mock.patch.object(build, "_dissolve_slivers", dissolve):
                plan = plan_car(CarSpec(kind, seed))
                shell = build_shell(plan, plan.meshes(), bpy.context.scene.collection)
            with self.subTest(kind=kind, seed=seed):
                facts = _shell_facts(shell)
                self.assertEqual(facts["skipped"], "")
                self.assertTrue(facts["closed"])
                self.assertGreater(facts["volume"], 2.0)
        self.assertTrue(kept, "none of these bodies keeps its slivers now: name seeds whose do")

    def test_a_small_cut_that_takes_nothing_out_is_refused(self):
        """The fuel flap's cutter is smaller than a body's rounding, and a plate's recess is all in the body's
        paint: one that is joined on, or that only splits the bent faces, is still not taken for a cut."""
        real = build._subtract

        def union(body, tool):
            mod = body.modifiers.new("cut", "BOOLEAN")
            mod.operation, mod.solver, mod.object, mod.material_mode = "UNION", "MANIFOLD", tool, "TRANSFER"
            made = bpy.data.meshes.new_from_object(body.evaluated_get(bpy.context.evaluated_depsgraph_get()))
            body.modifiers.clear()
            return made

        def split(body, tool):
            made, bm = body.data.copy(), bmesh.new()
            bm.from_mesh(made)
            bmesh.ops.triangulate(bm, faces=bm.faces[:])
            bm.to_mesh(made)
            bm.free()
            return made
        flap = plan_car(CarSpec("pickup", 1022)), "line_fuel_filler"
        plate = next(p for p in (plan_car(CarSpec("sedan", s)) for s in range(20))
                     if p.variants.rear_plate == "boot"), "plate_rear"
        for (plan, cut), fake in ((flap, real), (flap, union), (flap, split), (plate, union), (plate, split)):
            _fresh_scene()
            with self.subTest(cut=cut, fake=fake.__name__), mock.patch.object(
                    build, "_subtract",
                    lambda body, tool: (fake if tool.name == f"cut_{cut}" else real)(body, tool)):
                shell = build_shell(plan, plan.meshes(), bpy.context.scene.collection)
                self.assertEqual(shell["skipped_cuts"], "" if fake is real else cut)

    def test_the_needles_left_by_dissolving_are_closed(self):
        """Dissolving leaves each of these bodies needles; `_close_needles` takes them all, and a car that kept one could be refused."""
        def needles(body):
            bm = bmesh.new()
            bm.from_mesh(body.data)
            found = len(build._needles(bm))
            bm.free()
            return found
        close, seen = build._close_needles, []

        def counted(body):
            before = needles(body)
            close(body)
            seen.append((before, needles(body)))
        # the van's has two corners in one place at its end: drawn to a point first, then sewn
        for kind, seed in (("sedan", 25), ("coupe", 106), ("hatchback", 124), ("van", 47)):
            _fresh_scene()
            plan = plan_car(CarSpec(kind, seed))
            seen.clear()
            with self.subTest(kind=kind, seed=seed), mock.patch.object(build, "_close_needles", counted):
                self.assertIsNone(built_problem(build_car(plan.spec, plan=plan),
                                                Validation(kind, None, size_ranges(plan), OPEN),
                                                KINDS[kind].triangle_ceiling))
                self.assertGreater(seen[0][0], 0, "this body has no needle now: name a seed whose has")
                self.assertEqual(seen[0][1], 0)

    def test_glass_with_every_option_fitted(self):
        """A bright window frame and every other option of its kind at once, on each design."""
        for name, design in ROWS:
            if not design:
                continue
            kind = KINDS[name]
            options = dict.fromkeys([*kind.options, *(o for row in kind.designs.values() for o in row.options)], 1.0)
            every = replace(kind, designs={design: replace(kind.designs[design], options=options)})
            with mock.patch.dict(KINDS, {name: every}):
                plan = plan_car(CarSpec(name, 1, design=design))
            self.assertEqual("window_chrome" in options, "window_chrome" in plan.variants.options)
            with self.subTest(kind=name, design=design):
                self.rule_glass(*_built(plan.spec, plan))

    def rule_objects(self, plan, by_name, shell):
        kind, objs = plan.spec.kind, list(by_name.values())
        told = Validation(kind, None, size_ranges(plan), OPEN)
        self.assertIsNone(built_problem(objs, told, KINDS[kind].triangle_ceiling))
        names = list(by_name)
        self.assertEqual(names[-4:], list(WHEELS))
        for need in ("Body", "Glass", "Trim", "HeadLights", "TailLights", "Underside"):
            self.assertIn(need, names)
        for o in objs:
            self.assertTrue(o.get("car_gen"), o.name)
            self.assertEqual(o.get("car_gen_kind"), kind)
        for o in objs[:-4]:
            self.assertEqual(len(o.data.materials), 1, o.name)
            self.assertTrue(o.data.materials[0].name.startswith("CarGen_"), o.name)
        for o in objs[-4:]:
            self.assertEqual([m.name for m in o.data.materials], ["CarGen_tyre", "CarGen_rim"])

    def rule_cut_shell_is_closed_and_outward(self, plan, objs, shell):
        self.assertEqual(shell["skipped"], "")
        self.assertTrue(shell["closed"])
        self.assertGreater(shell["volume"], 2.0)
        if shell["dissolved"]:      # else some stay: without them the body would be open
            self.assertGreater(shell["smallest"], 1e-7)

    def rule_shut_lines_are_cut(self, plan, objs, shell):
        """All along every shut line, on both sides of the car, the body is deeper than the
        skin the line is drawn on."""
        one_sided = ("fuel_filler", "door_sliding")
        for line in plan.lines:
            for (x, y, z), n in line.path[1:-1:4]:
                for side in (1,) if line.name in one_sided else (1, -1):
                    out = Vector((side * n[0], n[1], n[2]))
                    start = Vector((side * x, y, z)) + 0.05 * out
                    depth = shell["tree"].ray_cast(start, -out)[3]
                    self.assertTrue(depth is None or depth > 0.055, (line.name, x, y, z, depth))

    def rule_glass(self, plan, objs, shell):
        """All glass lies below the body's surface and none of it is folded over; a bright
        frame, where the seed fits one, is Chrome beside the side windows."""
        tree = BVHTree.FromPolygons([Vector(v) for v in shell["car"].shell.verts],
                                    [list(f) for f in shell["car"].shell.faces])
        panes = [box_of(part.mesh.verts) for part in shell["car"].parts if "glass" in part.mesh.roles]    # a bed cap's
        for p in objs["Glass"].data.polygons:
            if p.area < 1e-5 or any(boxes_meet((p.center, p.center), box, -1e-4) for box in panes):
                continue
            near, normal, _, _ = tree.find_nearest(p.center)
            depth = (near - p.center).dot(normal)
            self.assertGreater(depth, 0.003, tuple(p.center))
            self.assertLess(depth, 0.012, tuple(p.center))
            self.assertGreater(p.normal.dot(normal), 0.7, tuple(p.center))
        if "window_chrome" in plan.variants.options:
            belt = plan.layout.belt.at(0.0)
            self.assertTrue(any(p.center.z > belt - 0.02 and abs(p.center.x) > 0.4
                                for p in objs["Chrome"].data.polygons))

    def rule_no_daylight(self, plan, objs, shell):
        """Looking along an axle through the gap beside a tyre, something stops the eye."""
        for w in plan.wheels[::2]:
            top = max(v[2] for v in shell["car"].cutters[0 if w.steers else 1][1].verts)
            gap = 0.5 * (w.radius + (top - w.radius))
            for side in (-1, 1):
                start = Vector((3.0, w.hub[1] + side * gap, w.radius))
                self.assertTrue(objs["Underside"].ray_cast(start, Vector((-1, 0, 0)))[0], w.name)

    def rule_ground_and_wheels(self, plan, objs, shell):
        body_half = max(abs(v.co.x) for v in objs["Body"].data.vertices)
        for w in plan.wheels:
            o = objs[w.name]
            self.assertLess((o.location - Vector(w.hub)).length, 1e-5, w.name)
            points = _world_verts(o)
            self.assertAlmostEqual(min(p.z for p in points), 0.0, delta=TOL, msg=w.name)
            self.assertLess(max(abs(p.x) for p in points), body_half, w.name)
        for o in list(objs.values())[:-4]:
            self.assertGreater(min(p.z for p in _world_verts(o)), 0.05, o.name)

    def rule_dimensions(self, plan, objs, shell):
        pts = [p for o in objs.values() for p in _world_verts(o)]
        d = plan.dims
        self.assertAlmostEqual(max(p.y for p in pts) - min(p.y for p in pts), d.length, delta=1e-3)
        # a sunroof's glass lies in the highest place, as far under the skin as `rule_glass` lets it
        self.assertAlmostEqual(max(p.z for p in pts), d.height, delta=0.012 if "sunroof" in plan.variants.options else 1e-3)
        shell_w = 2 * shell["half_width"]
        self.assertLessEqual(shell_w, d.width + 1e-3)       # flares may stand out
        self.assertLessEqual(d.width, shell_w + 0.06)
        self.assertAlmostEqual(max(abs(p.x) for p in pts),
                               plan_to_dict(plan)["width_with_mirrors"] / 2, delta=0.02)


class GeometryTests(unittest.TestCase):
    def setUp(self):
        _fresh_scene()

    def test_build_is_deterministic(self):
        def fingerprint():
            _fresh_scene()
            objs = build_car(CarSpec("hatchback", 4))
            return [(o.name, len(o.data.vertices), len(o.data.polygons), tuple(o.location),
                     round(sum(v.co.x + 2 * v.co.y + 3 * v.co.z for v in o.data.vertices), 5))
                    for o in objs]
        self.assertEqual(fingerprint(), fingerprint())

    def test_built_body_is_symmetric(self):
        """To 2 mm, and within 2 cm of a shut line's middle to 9 mm: where a line crosses a crease or a pressed panel the
        boolean may merge a corner on one side of the car and not on the other, off the groove itself too."""
        def tree_of(points):
            points = [Vector((sx * p[0], p[1], p[2])) for p in points for sx in (1, -1)]
            tree = KDTree(len(points))
            for i, p in enumerate(points):
                tree.insert(p, i)
            tree.balance()
            return tree
        for kind in KINDS:
            _fresh_scene()
            plan = plan_car(CarSpec(kind, 5))
            objs = build_car(plan.spec, plan=plan)
            # what is one-sided: the exhaust, the wipers, the fuel filler's line, a van's
            # sliding door
            sliding = any(line.name == "door_sliding" for line in plan.lines)
            alone_parts = ("exhaust", "wipers", "wiper_rear", *(("handle", "door_rail", "handle_rear") if sliding else ()),
                           *(("grip",) if "spare_wheel" in plan.variants.options else ()))
            alone = tree_of([p for line in plan.lines for p, _ in line.path
                             if line.name in ("fuel_filler", "door_sliding")]
                            + [p for part in plan.meshes().parts if part.name in alone_parts
                               for p in part.mesh.verts])
            grooves = tree_of([lerp(p, q, k / 5) for line in plan.lines
                               for (p, _), (q, _) in zip(line.path, line.path[1:]) for k in range(6)])
            for o in objs[:-4]:
                verts = [v.co.copy() for v in o.data.vertices]
                tree = BVHTree.FromPolygons(verts, [p.vertices[:] for p in o.data.polygons])
                for v in verts:
                    if alone.find(v)[2] > 0.2:
                        off = tree.find_nearest(Vector((-v.x, v.y, v.z)))[3]
                        self.assertLess(off, 3 * PANEL_EDGE if grooves.find(v)[2] < 0.02 else 2e-3,
                                        (kind, o.name, tuple(v)))

    def test_materials_shared_between_cars(self):
        a = build_car(CarSpec("sedan", 1))
        b = build_car(CarSpec("suv", 2))
        names = sorted(m.name for m in bpy.data.materials if m.name.startswith("CarGen_"))
        self.assertTrue(all("." not in n for n in names), names)
        self.assertEqual(len(names), len(set(names)))
        used = {m.name for o in (*a, *b) for m in o.data.materials}
        self.assertEqual(used, set(names))
        self.assertTrue(set(names) <= {f"CarGen_{r}" for r in (*ROLES, "tyre", "rim")})

    def test_time_budget(self):
        for kind in KINDS:
            _fresh_scene()
            start = time.process_time()
            build_car(CarSpec(kind, 9))
            self.assertLess(time.process_time() - start, 10.0, kind)

    def test_glb_structure(self):
        objs = build_car(CarSpec("coupe", 2))
        path = os.path.join(temp_dir(self), "c.glb")
        export_glb(path, objs)
        with open(path, "rb") as f:
            magic, version, length = struct.unpack("<4sII", f.read(12))
            chunk_len, _ = struct.unpack("<II", f.read(8))
            doc = json.loads(f.read(chunk_len))
        self.assertEqual(magic, b"glTF")
        self.assertEqual(version, 2)
        self.assertEqual(length, os.path.getsize(path))
        nodes = {n["name"]: n for n in doc["nodes"]}
        self.assertEqual(set(nodes), {o.name for o in objs})
        for w in WHEELS:
            self.assertGreater(abs(nodes[w]["translation"][0]), 0.5, w)
        self.assertTrue(all(m["name"].startswith("CarGen_") for m in doc["materials"]))
        for mesh in doc["meshes"]:
            for prim in mesh["primitives"]:
                for attr in ("POSITION", "NORMAL", "TEXCOORD_0", "COLOR_0"):
                    self.assertIn(attr, prim["attributes"], mesh["name"])
        wheel_mesh = doc["meshes"][nodes["Wheel_FL"]["mesh"]]
        self.assertEqual(len(wheel_mesh["primitives"]), 2)   # tyre and rim

    def test_glb_carries_every_role_colour(self):
        """COLOR_0 of each primitive is the sidecar's colour for its role. The rim, a second
        material slot, also holds the dark recess where the wheel style has one."""
        recessed = set()
        for i, style in enumerate(WHEEL_STYLES):
            _fresh_scene()
            plan = plan_car(CarSpec(list(KINDS)[i % len(KINDS)], 3, wheels=style))
            path = os.path.join(temp_dir(self), "c.glb")
            export_glb(path, build_car(plan.spec, plan=plan))
            rgb = {role: tuple(round(c, 3) for c in hex_to_linear(h))
                   for role, h in plan_to_dict(plan)["colors"].items()}
            found = colors_by_material(path)
            self.assertEqual({mesh for mesh, material in found if material == "CarGen_rim"},
                             {"WheelLeft", "WheelRight"})
            for (mesh, material), rgbs in found.items():
                role = material.removeprefix("CarGen_")
                want = {rgb[role]}
                if role == "rim" and "rim_recess" in plan.meshes().wheel.roles:
                    want.add(rgb["rim_recess"])
                    recessed.add(style)
                self.assertEqual(rgbs, want, (style, mesh, material))
        self.assertTrue(recessed, "no wheel style has a recess: the test lost its case")


class PreviewTests(unittest.TestCase):
    def test_every_kind_previews(self):
        for kind in KINDS:
            _fresh_scene()
            objs = build_car(CarSpec(kind, 11))
            path = os.path.join(OUT, f"car_{kind}.png")
            render_preview(path, objs, width=480, height=320, samples=16)
            self.assertTrue(os.path.exists(path), kind)


class EdgeTests(unittest.TestCase):
    def test_no_edge_of_a_cut_car_is_left_soft(self):
        """A cut hands the shell's normals on to what it makes, and Blender would look for sharp edges by those: a bed's wheel box
        shaded as a pillow. No object of a pickup with an open bed is soft past SMOOTH_ANGLE; one made so is flagged."""
        def soft_edges(obj):
            bm = bmesh.new()
            bm.from_mesh(obj.data)
            hard = [i.value for i in obj.data.attributes["sharp_edge"].data] if "sharp_edge" in obj.data.attributes else [False] * len(bm.edges)
            found = [e.index for e in bm.edges if len(e.link_faces) == 2 and not hard[e.index]
                     and e.calc_face_angle(0.0) > SMOOTH_ANGLE + math.radians(0.1)]     # rounding
            bm.free()
            return found
        spec = CarSpec("pickup", 1)
        self.assertIn("bed", {part.name for part in plan_car(spec).parts})
        objs = build_car(spec)
        for obj in objs:
            self.assertEqual(soft_edges(obj), [], obj.name)
        soft = objs[0].data.attributes["sharp_edge"].data
        for i in range(len(soft)):
            soft[i].value = False
        self.assertGreater(len(soft_edges(objs[0])), 100)


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
