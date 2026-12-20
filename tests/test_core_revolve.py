"""Tests for core/revolve.py, the profile spun into a closed solid. Run inside Blender:

    blender -b --factory-startup -P tests/test_core_revolve.py

Exit code 0 means every test passed.
"""
import math
import random
import os
import shutil
import subprocess
import sys
import unittest
from dataclasses import replace

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import bmesh  # noqa: E402
import bpy  # noqa: E402

from core.revolve import (DEFAULT_SEGMENTS, EPS, MIN_WALL, Point, Profile,  # noqa: E402
                          build_revolve, curve, mean_radius, revolve, solid_volume)

# Test profiles measured against real vessels (metres).
def _cornered(points, first_round, last_round):
    """A curve whose two ends are rounded corners, where it meets straight segments."""
    return (replace(points[0], round=first_round), *points[1:-1],
            replace(points[-1], round=last_round))


PROFILES: dict[str, Profile] = {
    # a rocks glass: 8.9 cm high, 8.3 cm across the rim, 2.5 mm walls and floor
    "tumbler": Profile(outer=(Point(0, 0), Point(0.038, 0, round=0.003),
                              Point(0.0413, 0.089, round=0.00125)), wall=0.0025),
    # a bellied vase: 23 cm high, 16 cm across the belly, a 6.8 cm mouth, 6 mm walls
    "vase": Profile(outer=(Point(0, 0), *_cornered(curve(
        ((0.052, 0), (0.07, 0.04), (0.08, 0.09), (0.064, 0.15), (0.036, 0.195), (0.03, 0.215),
         (0.034, 0.23))), 0.006, 0.003)), wall=0.006),
    # a red-wine goblet: 23 cm high, a 9 cm bowl, a 6.6 cm rim, a 7.8 cm foot, solid stem
    "goblet": Profile(outer=(Point(0, 0), Point(0.039, 0, round=0.0015),
                             Point(0.039, 0.003, round=0.0015), Point(0.02, 0.0045, round=0.01),
                             Point(0.006, 0.013, round=0.006),
                             *_cornered(curve(((0.0045, 0.085), (0.02, 0.1), (0.038, 0.12),
                                               (0.045, 0.15), (0.04, 0.2), (0.033, 0.23))),
                                        0.008, 0.0004)),
                      inner=(*_cornered(curve(((0.0322, 0.23), (0.039, 0.2), (0.0438, 0.15),
                                               (0.037, 0.123), (0.018, 0.103), (0.006, 0.096))),
                                        0.0004, 0.004), Point(0, 0.096))),
    # a shallow bowl: 16 cm across, 5 cm high, on a 7 cm foot ring, 5 mm walls
    "bowl": Profile(outer=(Point(0, 0.003), Point(0.03, 0.003, round=0.001),
                           Point(0.032, 0, round=0.001), Point(0.036, 0, round=0.001),
                           Point(0.045, 0.01, round=0.02), Point(0.08, 0.05, round=0.0025)),
                    inner=(Point(0.075, 0.05, round=0.0025), Point(0.04, 0.012, round=0.03),
                           Point(0, 0.012))),
}


def _seg_gap(a0, a1, b0, b1):
    """The distance between segments a0-a1 and b0-b1 (0 when they cross)."""
    def cross(o, p, q):
        return (p[0] - o[0]) * (q[1] - o[1]) - (p[1] - o[1]) * (q[0] - o[0])
    if cross(a0, a1, b0) * cross(a0, a1, b1) < 0 and cross(b0, b1, a0) * cross(b0, b1, a1) < 0:
        return 0.0

    def to_seg(p, a, b):
        ab = (b[0] - a[0], b[1] - a[1])
        t = max(0.0, min(1.0, ((p[0] - a[0]) * ab[0] + (p[1] - a[1]) * ab[1]) / (ab[0] ** 2 + ab[1] ** 2)))
        return math.dist(p, (a[0] + ab[0] * t, a[1] + ab[1] * t))
    return min(to_seg(a0, b0, b1), to_seg(a1, b0, b1), to_seg(b0, a0, a1), to_seg(b1, a0, a1))


def _face_area(verts, face):
    """Area of a planar-ish polygon in 3D (the norm of its vector area)."""
    sx = sy = sz = 0.0
    for i, a in enumerate(face):
        p, q = verts[a], verts[face[(i + 1) % len(face)]]
        sx += p[1] * q[2] - p[2] * q[1]
        sy += p[2] * q[0] - p[0] * q[2]
        sz += p[0] * q[1] - p[1] * q[0]
    return math.sqrt(sx * sx + sy * sy + sz * sz) / 2


def _jitter(profile, rng):
    """A profile near `profile`: points moved a few mm, and now and then made degenerate
    on purpose (a point repeated, a huge fillet, a thick wall, a point thrown far)."""
    size = max(p.r for p in profile.outline)
    spread = size * rng.choice((0.002, 0.005, 0.02, 0.05))

    grounded = rng.random() < 0.85                 # mostly nothing pushed below z = 0

    def move(points):
        out = []
        for i, p in enumerate(points):
            r = 0.0 if p.r == 0 else p.r + rng.gauss(0, spread)
            z = p.z + rng.gauss(0, spread)
            z = max(0.0, z) if grounded else z
            rnd = p.round * rng.choice((1, 1, 1, 0, 30))
            roll = rng.random()
            if roll < 0.01 and out:
                r, z = out[-1].r, out[-1].z          # a point repeated
            elif roll < 0.02:
                r, z = r + rng.uniform(-size, size), z + rng.uniform(-size, size)
            out.append(Point(r, z, rnd, p.smooth))
        if rng.random() < 0.85:                     # keep the axis discs flat, mostly
            out[0] = replace(out[0], z=max(0.0, out[0].z))
            out[1] = replace(out[1], z=out[0].z) if out[0].r == 0 else out[1]
            if out[-1].r == 0:
                out[-2] = replace(out[-2], z=out[-1].z)
        return tuple(out)

    outer = move(profile.outer)
    if profile.wall is not None:
        return dict(outer=outer, wall=profile.wall * rng.choice((1, 1, 0.1, 3, 20)))
    return dict(outer=outer, inner=move(profile.inner))


def _fresh_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def _bmesh(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    return bm


class PureTests(unittest.TestCase):
    def test_imports_without_blender(self):
        python = shutil.which("python3")
        if python is None:
            self.skipTest("no system python3")
        code = "import sys, core.revolve; assert 'bpy' not in sys.modules"
        subprocess.run([python, "-c", code], cwd=ROOT, check=True, timeout=60)

    def test_cylinder_matches_its_formula(self):
        r, h, t = 0.04, 0.09, 0.003
        cup = Profile(outer=(Point(0, 0), Point(r, 0), Point(r, h)), wall=t)
        exact = math.pi * r * r * h - math.pi * (r - t) ** 2 * (h - t)
        self.assertAlmostEqual(solid_volume(cup), exact, delta=exact * 1e-9)

    def test_deterministic(self):
        for name, profile in PROFILES.items():
            self.assertEqual(revolve(profile), revolve(profile), name)

    def test_quads_but_the_two_fans(self):
        for name, profile in PROFILES.items():
            solid = revolve(profile, 32)
            tris = [f for f in solid.faces if len(f) == 3]
            self.assertEqual(len(tris), 64, name)
            self.assertTrue(all(len(f) in (3, 4) for f in solid.faces), name)

    def test_uvs_in_range(self):
        for name, profile in PROFILES.items():
            solid = revolve(profile)
            u_max = 2 * math.pi * mean_radius(profile) + 1e-9
            pts = profile.outline
            v_max = sum(math.dist((a.r, a.z), (b.r, b.z)) for a, b in zip(pts, pts[1:])) + 1e-9
            r_max = max(p.r for p in pts) + 1e-9
            for face, uvs in zip(solid.faces, solid.uvs):
                self.assertEqual(len(face), len(uvs))
                for u, v in uvs:
                    if len(face) == 3:      # flat discs, projected from above
                        self.assertLessEqual(math.hypot(u, v), r_max, name)
                    else:
                        self.assertTrue(-1e-9 <= u <= u_max and -1e-9 <= v <= v_max, (name, u, v))

    def test_sharp_rings_only_at_sharp_corners(self):
        cup = Profile(outer=(Point(0, 0), Point(0.04, 0), Point(0.04, 0.09, round=0.0015)), wall=0.003)
        solid = revolve(cup, 16)
        # the outer and the inner base corner are sharp; the rounded rim is not
        self.assertEqual(len(solid.sharp_edges), 2 * 16)

    def test_refuses_open_or_broken_profiles(self):
        bad = {
            "crosses the axis": dict(outer=(Point(0, 0), Point(0.04, 0), Point(-0.01, 0.05)), wall=0.002),
            "wall thicker than radius": dict(outer=(Point(0, 0), Point(0.004, 0), Point(0.004, 0.05)),
                                             wall=0.006),
            "self-intersects": dict(outer=(Point(0, 0), Point(0.04, 0), Point(0.04, 0.05)),
                                    inner=(Point(0.03, 0.05), Point(0.06, 0.02), Point(0.05, 0.04),
                                           Point(0, 0.04))),
            "inner outside outer": dict(outer=(Point(0, 0), Point(0.04, 0), Point(0.04, 0.05)),
                                        inner=(Point(0.05, 0.05), Point(0.05, 0.002), Point(0, 0.002))),
            "below the ground": dict(outer=(Point(0, 0), Point(0.04, 0), Point(0.04, -0.01),
                                            Point(0.05, 0.05)), wall=0.002),
            "pointed underside": dict(outer=(Point(0, 0), Point(0.04, 0.01), Point(0.04, 0.05)),
                                      wall=0.002),
            "floor below underside": dict(outer=(Point(0, 0.01), Point(0.04, 0.01), Point(0.04, 0.05)),
                                          inner=(Point(0.03, 0.05), Point(0.03, 0.005), Point(0, 0.005))),
            "open inner end": dict(outer=(Point(0, 0), Point(0.04, 0), Point(0.04, 0.05)),
                                   inner=(Point(0.03, 0.05), Point(0.03, 0.003))),
            "wall and inner": dict(outer=(Point(0, 0), Point(0.04, 0), Point(0.04, 0.05)), wall=0.002,
                                   inner=(Point(0.03, 0.05), Point(0.03, 0.003), Point(0, 0.003))),
        }
        for why, kwargs in bad.items():
            with self.assertRaises(ValueError, msg=why):
                Profile(**kwargs)
        with self.assertRaises(ValueError):
            revolve(PROFILES["tumbler"], 2)

    def test_refuses_degenerate_profiles(self):
        outer = (Point(0, 0), Point(0.04, 0), Point(0.04, 0.05))
        bad = {
            "a rounded corner folding back": (Point(0.03, 0.05), Point(0.03, 0.02, round=0.002),
                                              Point(0.03, 0.04), Point(0, 0.04)),
            "a sharp corner folding back": (Point(0.03, 0.05), Point(0.03, 0.02), Point(0.03, 0.04),
                                            Point(0, 0.04)),
            "inner[0] is outer[-1]": (Point(0.04, 0.05), Point(0.03, 0.02), Point(0, 0.02)),
            "a point repeated": (Point(0.03, 0.05), Point(0.03, 0.02), Point(0.03, 0.02), Point(0, 0.02)),
            "walls touching": (Point(0.03, 0.05), Point(0.04, 0.02), Point(0.03, 0.01), Point(0, 0.01)),
            "a wall thinner than MIN_WALL": (Point(0.04 - 0.8 * MIN_WALL, 0.05),
                                             Point(0.04 - 0.8 * MIN_WALL, 0.02), Point(0, 0.02)),
            "a floor thinner than MIN_WALL": (Point(0.03, 0.05), Point(0.03, 0.8 * MIN_WALL),
                                              Point(0, 0.8 * MIN_WALL)),
        }
        for why, inner in bad.items():
            with self.assertRaises(ValueError, msg=why):
                Profile(outer=outer, inner=inner)
        # just thick enough is fine
        Profile(outer=outer, inner=(Point(0.04 - 1.2 * MIN_WALL, 0.05), Point(0.04 - 1.2 * MIN_WALL, 0.02),
                                    Point(0, 0.02)))

    def test_any_profile_raises_or_makes_a_sound_solid(self):
        rng = random.Random(6)
        accepted = refused = 0
        for _ in range(400):
            base = PROFILES[rng.choice(sorted(PROFILES))]
            kwargs = _jitter(base, rng)
            try:
                profile = Profile(**kwargs)
            except ValueError:
                refused += 1
                continue
            accepted += 1
            pts = [(p.r, p.z) for p in profile.outline]
            segs = list(zip(pts, pts[1:]))
            for a, b in segs:
                self.assertGreater(math.dist(a, b), EPS, kwargs)
            for i in range(len(segs)):
                for j in range(i + 2, len(segs)):
                    self.assertGreater(_seg_gap(*segs[i], *segs[j]), 1e-7, kwargs)
            solid = revolve(profile, 8)
            for face in solid.faces:
                self.assertGreater(_face_area(solid.verts, face), 1e-12, kwargs)
        self.assertGreater(accepted, 80, "too few profiles accepted to test anything")
        self.assertGreater(refused, 40, "too few degenerate profiles to test the refusals")
        print(f"revolve: random profiles: {accepted} accepted, {refused} refused")


class BuildTests(unittest.TestCase):
    def setUp(self):
        _fresh_scene()

    def test_closed_manifold_outward_and_on_the_ground(self):
        cases = [(name, profile, DEFAULT_SEGMENTS) for name, profile in PROFILES.items()]
        cases += [  # the edges: fewest and many segments, fillets clamped, the coarsest arcs
            ("goblet-3", PROFILES["goblet"], 3), ("vase-256", PROFILES["vase"], 256),
            ("clamped", Profile(outer=(Point(0, 0), Point(0.04, 0, round=1), Point(0.04, 0.09, round=1)),
                                wall=0.003), 16),
            ("coarse", Profile(outer=(Point(0, 0), Point(0.04, 0, round=0.01), Point(0.04, 0.09, round=0.0015)),
                               wall=0.003, arc_step=math.pi / 2), 8),
        ]
        for name, profile, segments in cases:
            obj = build_revolve(revolve(profile, segments), name)
            bm = _bmesh(obj)
            self.assertTrue(all(e.is_manifold for e in bm.edges), name)
            self.assertTrue(all(v.is_manifold for v in bm.verts), name)
            self.assertGreaterEqual(min(v.co.z for v in bm.verts), -1e-9, name)
            before = [f.normal.copy() for f in bm.faces]
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            flipped = sum(1 for f, n in zip(bm.faces, before) if f.normal.dot(n) < 0)
            self.assertEqual(flipped, 0, f"{name}: faces wound inward")
            self.assertGreater(bm.calc_volume(signed=True), 0, name)
            bm.free()

    def test_volume_matches_the_solid_of_revolution(self):
        for name, profile in PROFILES.items():
            obj = build_revolve(revolve(profile), name)
            bm = _bmesh(obj)
            mesh_v, exact = bm.calc_volume(signed=True), solid_volume(profile)
            bm.free()
            self.assertAlmostEqual(mesh_v / exact, 1.0, delta=0.03, msg=name)

    def test_uv_map_and_sharp_edges_reach_blender(self):
        cup = Profile(outer=(Point(0, 0), Point(0.04, 0), Point(0.04, 0.09, round=0.0015)), wall=0.003)
        solid = revolve(cup)
        obj = build_revolve(solid, "Cup")
        me = obj.data
        self.assertEqual(len(me.uv_layers), 1)
        self.assertEqual(len(me.polygons), len(solid.faces))
        layer = me.uv_layers[0].data
        for poly, uvs in zip(me.polygons, solid.uvs):
            for li, uv in zip(poly.loop_indices, uvs):
                self.assertAlmostEqual(layer[li].uv[0], uv[0], places=5)
                self.assertAlmostEqual(layer[li].uv[1], uv[1], places=5)
        sharp = me.attributes["sharp_edge"].data
        self.assertEqual(sum(1 for s in sharp if s.value), len(solid.sharp_edges))
        self.assertTrue(all(p.use_smooth for p in me.polygons))

    def test_deterministic_mesh(self):
        a = build_revolve(revolve(PROFILES["goblet"]), "A")
        b = build_revolve(revolve(PROFILES["goblet"]), "B")
        self.assertEqual([tuple(v.co) for v in a.data.vertices], [tuple(v.co) for v in b.data.vertices])

    def test_counts(self):
        # report the triangle counts at the default segments (read them in the log)
        for name, profile in PROFILES.items():
            print(f"revolve: {name}: {revolve(profile).triangles} triangles "
                  f"at {DEFAULT_SEGMENTS} segments")


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
