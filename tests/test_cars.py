"""Tests for the cars family. Run inside Blender:

    blender -b --factory-startup -P tests/test_cars.py

Exit code 0 means every test passed. Previews land in tests/out/.
"""
import argparse
import json
import math
import os
import struct
import sys
import tempfile
import time
import unittest
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import bmesh  # noqa: E402
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402

from core.export import export_glb, triangle_counts, write_sidecar  # noqa: E402
from core.materials import COLOR_ATTR, hex_to_linear  # noqa: E402
from core.preview import render_preview  # noqa: E402
from families import cars  # noqa: E402
from families.cars.build import build_car, build_shell  # noqa: E402
from families.cars.kinds import KINDS, PALETTES  # noqa: E402
from families.cars.mesh import (RayMesh, add, bounds, cross, dot, face_area, norm,  # noqa: E402
                                scale, signed_volume, sub, triangles)
from families.cars.plan import ROLES, pick_variants, plan_car, plan_to_dict  # noqa: E402
from families.cars.spec import WHEEL_STYLES, CarSpec  # noqa: E402
from tests.glb import colors_by_material  # noqa: E402

OUT = os.path.join(ROOT, "tests", "out")
os.makedirs(OUT, exist_ok=True)
WHEELS = ("Wheel_FL", "Wheel_FR", "Wheel_RL", "Wheel_RR")
TOL = 1e-4
# the sweep's seeds per kind at the default spec: what about 30 s of planning buys;
# raise it when the planner gets faster
SWEEP_SEEDS = 200
OVERRIDE_SEEDS = 2          # per kind and forced roof or wheel style, in the sweep


def _sweep_problem(plan):
    """The first way `plan` puts a part where it cannot be, or None: a dimension outside
    the kind's range, anything below z = 0, a wheel outside the body's width or its arch
    (`plan.cutters[0]` and `[1]`, the front and rear arch cylinders), or a light off the
    body or at the wrong end."""
    kind, d = KINDS[plan.spec.kind], plan.dims
    for value, (lo, hi), what in ((d.length, kind.length, "length"), (d.width, kind.width, "width"),
                                  (d.height, kind.height, "height"),
                                  (d.wheelbase, kind.wheelbase, "wheelbase"),
                                  (2 * d.wheel_radius, kind.wheel_diameter, "wheel diameter")):
        if not lo - 1e-3 <= value <= hi + 1e-3:
            return f"{what} {value} is outside the kind's {lo}-{hi}"
    blo, bhi = bounds([plan.shell, plan.parts])
    if blo[2] < 0.0:
        return f"the body reaches {blo[2]:.4f} m below the ground"
    for w in plan.wheels:
        if abs(w.hub[0]) + w.width / 2 > d.width / 2 + 1e-6:
            return f"{w.name} stands out of the body's width"
        if abs(w.hub[2] - w.radius) > TOL:
            return f"{w.name} does not stand on the ground"
        alo, ahi = bounds([plan.cutters[0 if w.steers else 1]])
        centre = ((alo[1] + ahi[1]) / 2, (alo[2] + ahi[2]) / 2)
        inner = (ahi[1] - alo[1]) / 2 * math.cos(math.pi / 32)   # the 32-gon's apothem
        if math.dist(centre, w.hub[1:]) + w.radius > inner + 1e-6:
            return f"{w.name} does not fit inside its wheel arch"
    for light in plan.lights:
        x, y, z = light.centre
        if not (abs(x) <= d.width / 2 + 0.02 and blo[1] - 0.02 <= y <= bhi[1] + 0.02
                and 0.0 < z <= bhi[2]):
            return f"{light} is off the body"
        if (y < 0) != (light.role == "headlight"):
            return f"{light} is at the wrong end of the car"
    return None


def _near_every_triangle(tris, ua, ub, box2):
    """`RayMesh.near` the slow way, every triangle tested: the reference it must match."""
    a0, a1, b0, b1 = box2
    kept = []
    for tri in tris:
        pa, pb = [dot(p, ua) for p in tri], [dot(p, ub) for p in tri]
        if max(pa) >= a0 and min(pa) <= a1 and max(pb) >= b0 and min(pb) <= b1:
            kept.append(tri)
    return kept


def _cast_every_triangle(tris, origin, direction):
    """`RayMesh.cast` the slow way, every triangle tested in list order: the reference."""
    best, hit = 1e30, None
    for a, b, c in tris:
        e1, e2 = sub(b, a), sub(c, a)
        pv = cross(direction, e2)
        det = dot(e1, pv)
        if abs(det) < 1e-12:
            continue
        inv = 1.0 / det
        tv = sub(origin, a)
        u = dot(tv, pv) * inv
        if u < -1e-9 or u > 1 + 1e-9:
            continue
        qv = cross(tv, e1)
        v = dot(direction, qv) * inv
        if v < -1e-9 or u + v > 1 + 1e-9:
            continue
        t = dot(e2, qv) * inv
        if 1e-6 < t < best:
            best = t
            n = norm(cross(e1, e2))
            hit = (add(origin, scale(direction, t)), n if dot(n, direction) < 0 else scale(n, -1))
    return hit


def _fresh_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def _edges(faces):
    count = Counter()
    for f in faces:
        for a, b in zip(f, (*f[1:], f[0])):
            count[(min(a, b), max(a, b))] += 1
    return count


def _world_verts(obj):
    return [obj.matrix_world @ v.co for v in obj.data.vertices]


class PlanTests(unittest.TestCase):
    def test_every_seed_plans_and_every_part_sits_on_the_car(self):
        """The sweep: SWEEP_SEEDS of every kind at the default spec, OVERRIDE_SEEDS of
        every kind with each roof and wheel style it allows forced, and a few huge seeds.
        Each plans without raising and puts every part where it can be
        (`_sweep_problem`). A seed that cannot plan is a range to fix, never one to skip."""
        start = time.time()
        count = 0
        for name, kind in KINDS.items():
            overrides = ([{"roof": r} for r in sorted(set(kind.roofs))]
                         + [{"wheels": w} for w in WHEEL_STYLES])
            runs = [({}, seed) for seed in [*range(SWEEP_SEEDS), 10 ** 9, 2 ** 31 - 1]]
            runs += [(o, seed) for o in overrides for seed in range(OVERRIDE_SEEDS)]
            for kwargs, seed in runs:
                spec = CarSpec(kind=name, seed=seed, **kwargs)
                try:
                    plan = plan_car(spec)
                except Exception as e:  # noqa: BLE001 - any raise is a seed to report
                    self.fail(f"{spec} does not plan: {e!r}")
                self.assertIsNone(_sweep_problem(plan), spec)
                count += 1
        print(f"sweep: {count} plans in {time.time() - start:.1f} s", file=sys.stderr)

    def test_ray_queries_match_testing_every_triangle(self):
        """`RayMesh.near` and `cast` skip triangles for speed and must still give, float
        for float, what testing every triangle gives: the same subset in the same order,
        the same hit and normal. Rays run through shell vertices (an exact tie between
        triangles) and on a grid, along the axes the decals use and off them."""
        for kind in KINDS:
            rm = RayMesh(plan_car(CarSpec(kind, 3)).shell)
            verts = sorted({p for tri in rm.tris for p in tri})
            for d in ((0.0, -1.0, 0.0), (1.0, 0.0, 0.0), norm((-0.6, 1.0, 0.05))):
                ua = norm(cross(d, (0.0, 0.0, 1.0)))
                ub = cross(ua, d)
                for centre in verts[::max(1, len(verts) // 4)]:
                    ca, cb = dot(centre, ua), dot(centre, ub)
                    box2 = (ca - 0.3, ca + 0.3, cb - 0.2, cb + 0.2)
                    near = rm.near(ua, ub, box2)
                    self.assertEqual(near.tris, _near_every_triangle(rm.tris, ua, ub, box2))
                    origins = [sub(p, scale(d, 4.0)) for p in verts
                               if abs(dot(p, ua) - ca) < 0.25 and abs(dot(p, ub) - cb) < 0.15]
                    origins = origins[::max(1, len(origins) // 8)]
                    origins += [add(sub(centre, scale(d, 4.0)),
                                    add(scale(ua, 0.1 * i), scale(ub, 0.07 * j)))
                                for i in range(-2, 3) for j in range(-2, 3)]
                    for o in origins:
                        for direction in (d, norm(add(d, (0.0, 0.0, 0.3)))):
                            self.assertEqual(near.cast(o, direction),
                                             _cast_every_triangle(near.tris, o, direction),
                                             (kind, o, direction))
                self.assertEqual(rm.cast(origins[0], d), _cast_every_triangle(rm.tris, origins[0], d))

    def test_every_kind_plans_a_closed_outward_shell(self):
        for kind in KINDS:
            for seed in range(4):
                plan = plan_car(CarSpec(kind, seed))
                edges = _edges(plan.shell.faces)
                self.assertTrue(all(n == 2 for n in edges.values()), (kind, seed))
                self.assertGreater(signed_volume(plan.shell), 2.0, (kind, seed))
                for cutter in plan.cutters:
                    self.assertGreater(signed_volume(cutter), 0.0, (kind, seed))

    def test_shell_has_no_degenerate_faces(self):
        for kind in KINDS:
            for seed in range(4):
                shell = plan_car(CarSpec(kind, seed)).shell
                smallest = min(face_area(shell, f) for f in shell.faces)
                self.assertGreater(smallest, 1e-5, (kind, seed))

    def test_plan_is_deterministic(self):
        spec = CarSpec("pickup", 7)
        a, b = plan_car(spec), plan_car(spec)
        self.assertEqual(a, b)
        self.assertEqual(plan_to_dict(a), plan_to_dict(b))

    def test_seed_changes_geometry(self):
        for kind in KINDS:
            shells = {plan_car(CarSpec(kind, s)).shell.verts for s in range(12)}
            self.assertEqual(len(shells), 12, kind)

    def test_seed_changes_structure(self):
        """Twelve seeds of a kind must differ in structure, not just proportions."""
        for kind in KINDS:
            looks = set()
            roofs = set()
            for s in range(12):
                v = plan_car(CarSpec(kind, s)).variants
                roofs.add(v.roof)
                looks.add((v.roof, v.quarter_window, v.headlights, v.taillights, v.grille,
                           v.intake, v.bumper, v.wheels, v.options))
            self.assertGreaterEqual(len(looks), 11, kind)
            self.assertGreaterEqual(len(roofs), 2, kind)

    def test_seed_streams_differ_per_kind(self):
        def wheels(kind):
            return [pick_variants(KINDS[kind], CarSpec(kind, s)).wheels for s in range(12)]
        self.assertNotEqual(wheels("sedan"), wheels("coupe"))

    def test_color_seed_changes_paint_only(self):
        base = plan_car(CarSpec("sedan", 3))
        paints = set()
        for cs in range(10):
            other = plan_car(CarSpec("sedan", 3, color_seed=cs))
            self.assertEqual(other.shell, base.shell)
            self.assertEqual(other.parts.verts, base.parts.verts)
            self.assertEqual(other.variants, base.variants)
            paints.add(other.colors["body"])
        self.assertGreaterEqual(len(paints), 4)

    def test_paint_odds_are_realistic(self):
        neutral = {"#f2f2ef", "#e8e6df", "#d9dadb", "#0d0e10", "#1b1c1f", "#5d6166", "#44484d",
                   "#7b7f83", "#b6b9bc", "#a3a7aa"}
        picks = [plan_car(CarSpec("sedan", 0, color_seed=c)).colors["body"] for c in range(300)]
        share = sum(p in neutral for p in picks) / len(picks)
        self.assertGreater(share, 0.62)
        self.assertLess(share, 0.9)
        self.assertTrue(set(picks) <= {c for c, _ in PALETTES["car"]})

    def test_dimensions_inside_the_kind_ranges(self):
        for name, kind in KINDS.items():
            for seed in range(10):
                plan = plan_car(CarSpec(name, seed))
                d = plan.dims
                for value, (lo, hi), what in ((d.length, kind.length, "length"),
                                              (d.width, kind.width, "width"),
                                              (d.height, kind.height, "height"),
                                              (d.wheelbase, kind.wheelbase, "wheelbase"),
                                              (2 * d.wheel_radius, kind.wheel_diameter, "wheel")):
                    self.assertGreaterEqual(value, lo - 1e-3, (name, seed, what))
                    self.assertLessEqual(value, hi + 1e-3, (name, seed, what))

    def test_planned_geometry_is_symmetric(self):
        for kind in KINDS:
            plan = plan_car(CarSpec(kind, 2))
            pts = {(round(x, 5), round(y, 5), round(z, 5)) for x, y, z in plan.shell.verts}
            self.assertTrue(all((round(-x, 5), y, z) in pts for x, y, z in pts), kind)
            ex = plan.points["exhaust"]
            pts = {(round(x, 5), round(y, 5), round(z, 5)) for x, y, z in plan.parts.verts
                   if abs(abs(x) - abs(ex[0])) > 0.06 or abs(z - ex[2]) > 0.06}
            missing = [p for p in pts if (round(-p[0], 5), p[1], p[2]) not in pts]
            self.assertFalse(missing, (kind, missing[:3]))

    def test_wheels_sit_inside_the_body_and_on_the_ground(self):
        for kind in KINDS:
            for seed in range(6):
                plan = plan_car(CarSpec(kind, seed))
                half = plan.dims.width / 2
                self.assertEqual([w.name for w in plan.wheels], list(WHEELS))
                for w in plan.wheels:
                    self.assertLessEqual(abs(w.hub[0]) + w.width / 2, half + 1e-6, (kind, w))
                    self.assertAlmostEqual(w.hub[2], w.radius, places=4)
                    self.assertEqual(w.steers, w.name.startswith("Wheel_F"))
                    self.assertEqual(w.side, "left" if w.hub[0] > 0 else "right")
                lo = min(min(p[2] for p in plan.shell.verts), min(p[2] for p in plan.parts.verts))
                self.assertGreater(lo, 0.05, kind)

    def test_invalid_specs_rejected(self):
        for bad in ({"kind": "tank"}, {"seed": -1}, {"color_seed": -2},
                    {"kind": "sedan", "roof": "crew_cab"}, {"wheels": "wire"},
                    {"paint": "red"}):
            with self.assertRaises(ValueError, msg=bad):
                CarSpec(**bad)
        CarSpec("pickup", roof="crew_cab", wheels="steel", paint="#123456")

    def test_overrides_apply(self):
        plan = plan_car(CarSpec("van", 4, roof="van_windowed", wheels="spoke7", paint="#123456"))
        self.assertEqual(plan.variants.roof, "van_windowed")
        self.assertEqual(plan.variants.wheels, "spoke7")
        self.assertEqual(plan.colors["body"], "#123456")
        self.assertGreater(len(plan.layout.zones.side_windows), 2)

    def test_sidecar_content(self):
        plan = plan_car(CarSpec("suv", 5))
        path = os.path.join(tempfile.mkdtemp(prefix="cargen_"), "c.json")
        write_sidecar(path, plan_to_dict(plan))
        with open(path) as f:
            doc = json.load(f)
        self.assertEqual(doc["version"], 1)
        self.assertEqual(doc["spec"]["kind"], "suv")
        for key in ("length", "width", "height", "wheelbase", "track", "clearance",
                    "wheel_radius", "front_overhang", "rear_overhang"):
            self.assertGreater(doc["dimensions"][key], 0, key)
        self.assertGreater(doc["width_with_mirrors"], doc["dimensions"]["width"])
        self.assertEqual([w["name"] for w in doc["wheels"]], list(WHEELS))
        self.assertEqual(sum(w["steers"] for w in doc["wheels"]), 2)
        roles = {li["role"] for li in doc["lights"]}
        self.assertEqual(roles, {"headlight", "taillight"})
        sides = {d["side"] for d in doc["doors"]}
        self.assertEqual(sides, {"left", "right", "rear"})
        for d in doc["doors"]:
            self.assertGreaterEqual(len(d["outline"]), 4)
        for key in ("fuel_filler", "exhaust", "plate_front", "plate_rear", "mirror_left"):
            self.assertEqual(len(doc["points"][key]), 3, key)
        self.assertIn(doc["variants"]["roof"], KINDS["suv"].roofs)
        self.assertTrue(doc["glass"]["side"])


class GeometryTests(unittest.TestCase):
    def setUp(self):
        _fresh_scene()

    def test_every_kind_builds_its_objects(self):
        for kind in KINDS:
            for seed in range(3):
                _fresh_scene()
                plan = plan_car(CarSpec(kind, seed))
                objs = build_car(plan.spec, plan=plan)
                names = [o.name for o in objs]
                self.assertEqual(names[-4:], list(WHEELS), kind)
                for need in ("Body", "Glass", "Trim", "HeadLights", "TailLights", "Underside"):
                    self.assertIn(need, names, (kind, seed))
                for o in objs:
                    self.assertTrue(o.get("car_gen"), o.name)
                    self.assertEqual(o.get("car_gen_kind"), kind)
                    self.assertEqual(len(o.data.uv_layers), 1, o.name)
                    self.assertIn(COLOR_ATTR, o.data.color_attributes, o.name)
                for o in objs[:-4]:
                    self.assertEqual(len(o.data.materials), 1, o.name)
                    self.assertTrue(o.data.materials[0].name.startswith("CarGen_"), o.name)
                for o in objs[-4:]:
                    self.assertEqual([m.name for m in o.data.materials],
                                     ["CarGen_tyre", "CarGen_rim"])

    def test_build_is_deterministic(self):
        def fingerprint():
            _fresh_scene()
            objs = build_car(CarSpec("hatchback", 4))
            return [(o.name, len(o.data.vertices), len(o.data.polygons), tuple(o.location),
                     round(sum(v.co.x + 2 * v.co.y + 3 * v.co.z for v in o.data.vertices), 5))
                    for o in objs]
        self.assertEqual(fingerprint(), fingerprint())

    def test_cut_shell_is_closed_and_outward(self):
        for kind in KINDS:
            for seed in (0, 1, 8):    # hatchback 8 once broke a one-pass boolean
                _fresh_scene()
                plan = plan_car(CarSpec(kind, seed))
                coll = bpy.data.collections.new("t")
                bpy.context.scene.collection.children.link(coll)
                obj = build_shell(plan, coll)
                self.assertEqual(obj["skipped_cuts"], 0, (kind, seed))
                bm = bmesh.new()
                bm.from_mesh(obj.data)
                self.assertTrue(all(e.is_manifold for e in bm.edges), (kind, seed))
                self.assertGreater(bm.calc_volume(signed=True), 2.0, (kind, seed))
                smallest = min(f.calc_area() for f in bm.faces)
                self.assertGreater(smallest, 1e-7, (kind, seed))
                bm.free()

    def test_ground_wheels_and_hubs(self):
        for kind in KINDS:
            for seed in range(3):
                _fresh_scene()
                plan = plan_car(CarSpec(kind, seed))
                objs = build_car(plan.spec, plan=plan)
                by_name = {o.name: o for o in objs}
                body_half = max(abs(v.co.x) for v in by_name["Body"].data.vertices)
                for w in plan.wheels:
                    o = by_name[w.name]
                    self.assertLess((o.location - Vector(w.hub)).length, 1e-5, w.name)
                    zs = [p.z for p in _world_verts(o)]
                    self.assertAlmostEqual(min(zs), 0.0, delta=TOL, msg=(kind, w.name))
                    xs = [abs(p.x) for p in _world_verts(o)]
                    self.assertLess(max(xs), body_half, (kind, w.name))
                for o in objs[:-4]:
                    self.assertGreater(min(p.z for p in _world_verts(o)), 0.05, (kind, o.name))

    def test_dimensions_match_the_mesh(self):
        for kind in KINDS:
            _fresh_scene()
            plan = plan_car(CarSpec(kind, 1))
            objs = build_car(plan.spec, plan=plan)
            pts = [p for o in objs for p in _world_verts(o)]
            d = plan.dims
            self.assertAlmostEqual(max(p.y for p in pts) - min(p.y for p in pts), d.length,
                                   delta=1e-3, msg=kind)
            self.assertAlmostEqual(max(p.z for p in pts), d.height, delta=1e-3, msg=kind)
            coll = bpy.data.collections.new("t")
            bpy.context.scene.collection.children.link(coll)
            shell_w = 2 * max(abs(v.co.x) for v in build_shell(plan, coll).data.vertices)
            self.assertLessEqual(shell_w, d.width + 1e-3, kind)       # flares may stand out
            self.assertLessEqual(d.width, shell_w + 0.06, kind)
            self.assertAlmostEqual(max(abs(p.x) for p in pts),
                                   plan_to_dict(plan)["width_with_mirrors"] / 2, delta=0.02)

    def test_built_body_is_symmetric(self):
        for kind in KINDS:
            _fresh_scene()
            objs = build_car(CarSpec(kind, 5))
            for o in objs[:-4]:
                if o.name == "Chrome":
                    continue       # holds the one-sided exhaust
                # the boolean may triangulate the two sides differently, so compare
                # each vertex's mirror image with the surface, not with the vertices
                verts = [v.co.copy() for v in o.data.vertices]
                tree = BVHTree.FromPolygons(verts, [p.vertices[:] for p in o.data.polygons])
                worst = max(tree.find_nearest(Vector((-v.x, v.y, v.z)))[3] for v in verts)
                self.assertLess(worst, 2e-3, (kind, o.name))

    def test_every_kind_declares_its_triangle_counts(self):
        """A suggestion below a ceiling, and the CLI reads the chosen kind's."""
        parser = argparse.ArgumentParser()
        cars.add_arguments(parser)
        for name, kind in KINDS.items():
            self.assertLess(0, kind.triangle_suggestion, name)
            self.assertLess(kind.triangle_suggestion, kind.triangle_ceiling, name)
            self.assertEqual(cars.triangle_targets(parser.parse_args(["--kind", name])),
                             (kind.triangle_suggestion, kind.triangle_ceiling), name)

    def test_heaviest_spec_stays_under_the_ceiling(self):
        """Every roofline with the heaviest wheel style, over a few seeds. Reaching the
        ceiling means the car needs optimising, not a shape trimmed to fit."""
        for name, kind in KINDS.items():
            wheels = max(WHEEL_STYLES, key=lambda w: triangles(
                plan_car(CarSpec(name, 0, wheels=w)).wheel_mesh))
            for roof in sorted(set(kind.roofs)):
                for seed in range(3):
                    _fresh_scene()
                    tris = triangle_counts(build_car(CarSpec(name, seed, roof=roof, wheels=wheels)))
                    self.assertLess(sum(tris.values()), kind.triangle_ceiling,
                                    (name, roof, seed, tris))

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
            start = time.time()
            build_car(CarSpec(kind, 9))
            self.assertLess(time.time() - start, 10.0, kind)

    def test_glb_structure(self):
        objs = build_car(CarSpec("coupe", 2))
        path = os.path.join(tempfile.mkdtemp(prefix="cargen_"), "c.glb")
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
            path = os.path.join(tempfile.mkdtemp(prefix="cargen_"), "c.glb")
            export_glb(path, build_car(plan.spec, plan=plan))
            rgb = {role: tuple(round(c, 3) for c in hex_to_linear(h))
                   for role, h in plan_to_dict(plan)["colors"].items()}
            found = colors_by_material(path)
            self.assertEqual({mesh for mesh, material in found if material == "CarGen_rim"},
                             {"WheelLeft", "WheelRight"})
            for (mesh, material), rgbs in found.items():
                role = material.removeprefix("CarGen_")
                want = {rgb[role]}
                if role == "rim" and "rim_recess" in plan.wheel_mesh.roles:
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


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
