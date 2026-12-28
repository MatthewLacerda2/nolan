"""Tests for the rules on built objects (core/built.py): what each must flag, and that assets of
every family keep them all. Run inside Blender:

    blender -b --factory-startup -P tests/test_core_built.py

Exit code 0 means every test passed.
"""
import os
import sys
import unittest
from dataclasses import replace

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import bpy  # noqa: E402

from core.built import SKIPPED, built_problem, shaded_of  # noqa: E402
from core.light import shaded  # noqa: E402
from core.materials import COLOR_ATTR, paint, role_material  # noqa: E402
from core.mesh import Mesh, box  # noqa: E402
from core.objects import mesh_object  # noqa: E402
from core.rules import CEILING, FLOOR, WALL, Validation  # noqa: E402
from core.uv import box_uvs  # noqa: E402
from families.vessels.recipes import recipe_of  # noqa: E402
from families.vessels.spec import VesselSpec  # noqa: E402
from tools import contract, generate  # noqa: E402

TOLD = Validation("cube", None, ((0.9, 1.1),) * 3)


def _object(mesh: Mesh, name: str = "Cube") -> bpy.types.Object:
    obj = mesh_object(name, mesh, bpy.context.scene.collection)
    obj.data.materials.append(role_material("Test_body", 0.5, 0.0))
    paint(obj.data, [(0.5, 0.5, 0.5)])
    box_uvs(obj.data)
    return obj


class RuleTests(unittest.TestCase):
    def setUp(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        self.cube = box((-0.5, -0.5, 0.0), (0.5, 0.5, 1.0), "body")

    def flags(self, obj, rule: str, told: Validation = TOLD, ceiling: int = 100) -> None:
        self.assertEqual(built_problem([obj], told, ceiling).rule, rule)

    def with_faces(self, faces) -> Mesh:
        return replace(self.cube, faces=tuple(faces), roles=self.cube.roles[:1] * len(faces))

    def test_a_sound_cube_passes(self):
        self.assertIsNone(built_problem([_object(self.cube)], TOLD, 12))

    def test_a_broken_surface(self):
        faces = list(self.cube.faces)
        lid_open = _object(self.with_faces(faces[1:]))
        self.flags(lid_open, "not closed")
        self.assertIsNone(built_problem([lid_open], replace(TOLD, open={"Cube": "a lid"}), 100))
        self.flags(_object(self.with_faces([faces[0][::-1], *faces[1:]])), "faces wound against each other")
        self.flags(_object(self.with_faces([f[::-1] for f in faces])), "inside out")
        # a second, turned round piece inside a sound one, far less than the volume of the whole
        small = box((-0.1, -0.1, 0.4), (0.1, 0.1, 0.6), "body")
        n = len(self.cube.verts)
        both = replace(self.cube, verts=(*self.cube.verts, *small.verts), roles=self.cube.roles * 2,
                       faces=(*faces, *(tuple(n + i for i in f[::-1]) for f in small.faces)))
        self.flags(_object(both), "inside out")

    def test_a_face_without_area(self):
        flat = box((-0.5, -0.5, 0.0), (0.5, 0.5, 1.0), "body")
        verts = list(flat.verts)
        a, b, c = flat.faces[0][:3]
        faces = (*flat.faces, (len(verts), len(verts) + 1, len(verts) + 2))
        verts += [verts[a], verts[b], verts[a]]
        sliver = replace(flat, verts=tuple(verts), faces=faces, roles=flat.roles[:1] * len(faces))
        self.flags(_object(sliver), "a face without area")

    def test_an_object_the_engine_cannot_draw(self):
        bare = _object(self.cube)
        bare.data.materials.clear()
        self.flags(bare, "no material")
        grey = _object(self.cube)
        grey.data.color_attributes.remove(grey.data.color_attributes[COLOR_ATTR])
        self.flags(grey, "no colours")
        flat = _object(self.cube)
        flat.data.uv_layers.remove(flat.data.uv_layers[0])
        self.flags(flat, "not one UV map")
        self.flags(_object(Mesh((), (), ())), "no faces")
        self.assertEqual(built_problem([], TOLD, 100).rule, "nothing was built")

    def test_where_it_stands_and_how_much_it_is(self):
        """The object's own place counts: a wheel stands where its origin is."""
        low = _object(self.cube)
        low.location.z = -0.01
        self.flags(low, "below the ground")
        self.flags(_object(self.cube), "over the triangle ceiling", ceiling=11)
        self.flags(_object(self.cube), "size out of range", replace(TOLD, size=((0.9, 1.1), (0.9, 1.1), (2.0, 3.0))))

    def test_what_hangs_or_is_on_a_wall_keeps_to_its_side(self):
        size = ((0.9, 1.1),) * 3
        for side, axis, good in ((CEILING, 2, -1.0), (WALL, 1, -0.5), (FLOOR._replace(past=0.05), 2, -0.04)):
            told, cube = replace(TOLD, size=size, side=side), _object(self.cube)
            cube.location[axis] = good
            self.assertIsNone(built_problem([cube], told, 100), side)
            cube.location[axis] = good - side.way * 0.02
            self.flags(cube, side.rule, told)

    def test_what_stands_on_the_ground_before_a_wall_keeps_to_both(self):
        told, cube = replace(TOLD, size=((0.9, 1.1),) * 3, besides=(WALL,)), _object(self.cube)
        self.flags(cube, "behind the wall", told)
        cube.location[1] = -0.5
        self.assertIsNone(built_problem([cube], told, 100))
        cube.location[2] = -0.1
        self.flags(cube, "below the ground", told)

    def test_a_skipped_cut(self):
        obj = _object(self.cube)
        obj[SKIPPED] = "arch_front"
        found = built_problem([obj], TOLD, 100)
        self.assertEqual((found.part, found.rule), ("arch_front", "a cut was skipped"))


class FamilyTests(unittest.TestCase):
    def test_a_mesh_is_shaded_as_blender_shades_it(self):
        """`corner_normals` (core/light.py) is what lets the light be tested without Blender: on a cup of flat sides, its
        coarsest level, one with a handle, and a pot on a stand; and flat."""
        made = [(kind, seed, level) for kind, seed in (("cup", 11), ("cup", 3), ("planter", 23)) for level in (0, 2)]
        for kind, seed, level in made:
            spec = VesselSpec(kind=kind, seed=seed)
            for part in recipe_of(spec).plan(spec).parts(level):
                for smooth in (True, False):
                    real = shaded_of(mesh_object(part.name, part.mesh, smooth=smooth))
                    ours = shaded(part.mesh, smooth)
                    # each as (point, normal), as the two may cut a face of four corners in two another way
                    theirs, own = ({i: [n for t, ns in zip(s.triangles, s.normals) for j, n in zip(t, ns) if j == i][:9]
                                    for i in range(0, len(s.points), 37)} for s in (real, ours))
                    for i, found in own.items():
                        for n in found:
                            least = min(sum((a - b) ** 2 for a, b in zip(n, m)) ** 0.5 for m in theirs[i])
                            self.assertLess(least, 2e-3, (kind, seed, level, part.name, smooth, i))

    def test_every_family_keeps_them(self):
        """A few seeds of every kind; the families' own tests build the rest."""
        parser = generate._parser(contract.families())
        for argv in (*(["cars", "--kind", k] for k in ("sedan", "pickup")),
                     *(["buildings", "--archetype", a, "--floors", "6"] for a in ("brownstone", "storefront")),
                     ["buildings", "--archetype", "deco_setback", "--width", "20", "--depth", "20", "--floors", "12"],
                     ["buildings", "--archetype", "glass_tower", "--width", "30", "--depth", "28", "--floors", "20"],
                     ["vessels", "--form", "mug"], ["vessels", "--form", "teacup", "--saucer", "yes"]):
            for seed in ("0", "1"):
                args = parser.parse_args([*argv, "--seed", seed])
                with self.subTest(argv=args):
                    generate.build_asset(contract.families()[args.family], args)     # raises `Refused`


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
