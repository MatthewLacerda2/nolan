"""Tests for the seats family. Run inside Blender:

    blender -b --factory-startup -P tests/test_seats.py

The plans, rules, sidecar and seed sweeps are in tests/pure_seats*.py. Exit code 0 means every test
passed. Previews land in tests/out/.
"""
import math
import os
import sys
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import bpy  # noqa: E402
from mathutils import Matrix  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402

from core.built import built_problem  # noqa: E402
from core.export import export_glb  # noqa: E402
from core.materials import COLOR_ATTR, hex_to_linear  # noqa: E402
from core.preview import render_preview  # noqa: E402
from core.rules import Validation  # noqa: E402
from families.seats.build import build_seat  # noqa: E402
from families.seats.kinds import KINDS  # noqa: E402
from families.seats.makers import MAKERS, plan_of, spec_of  # noqa: E402
from families.seats.office import kinds as desk  # noqa: E402
from families.seats.plan import plan_seat  # noqa: E402
from families.seats.rules import size_ranges  # noqa: E402
from families.seats.spec import SeatSpec  # noqa: E402
from families.seats.upholstered.kinds import SOFT_KINDS  # noqa: E402
from families.seats.upholstered.spec import SofaSpec  # noqa: E402
from families.seats.upholstered.structure import pick  # noqa: E402
from tests.glb import read_glb  # noqa: E402
from tests.temp import temp_dir  # noqa: E402

OUT = os.path.join(ROOT, "tests", "out")


def _fresh_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


class BuildTests(unittest.TestCase):
    def setUp(self):
        _fresh_scene()

    def test_every_option_keeps_the_rules_of_every_asset(self):
        """Closed, painted, on the ground, sized as told and under the ceiling, whatever it is made with. A woven
        seat and back is the heaviest there is: at the ceiling it is to be optimised, never trimmed."""
        cases = [{"kind": kind, name: value} for kind, row in KINDS.items()
                 for name, field in (("legs", "legs"), ("back", "backs"), ("seat", "seats"))
                 for value in sorted({value for d in row.designs for value in getattr(d, field)})]
        cases += [{"back": "woven", "seat": "woven", "arms": True}, {"legs": "turned", "seat": "rush"}]
        for options in cases:
            for seed in range(2 if options.get("kind", "chair") == "chair" else 1):
                _fresh_scene()
                plan = plan_seat(SeatSpec(seed=seed, **options))
                told = Validation(plan.spec.kind, None, size_ranges(plan))
                self.assertIsNone(built_problem(build_seat(plan.spec, plan), told, KINDS[plan.spec.kind].triangle_ceiling),
                                  (seed, options))

    def test_every_soft_thing_keeps_the_rules_of_every_asset(self):
        cases = [*({"kind": "sofa", "back": b} for b in ("loose", "tight", "tufted", "channelled", "camel")),
                 *({"kind": "sofa", "corner": "left", "persons": 5, "arms": "track"}, {"kind": "sofa", "corner": "left", "place": "outdoor"}, {"kind": "sofa", "base": "skirt"}),
                 *({"kind": "armchair", "back": "wing"}, {"kind": "armchair", "arms": "shell", "back": "channelled"}, {"kind": "armchair", "arms": "open"}),
                 *({"kind": "pillow", "edge": e, "pose": p} for e in ("plain", "piped", "flanged", "fringed") for p in ("lying", "leaning")),
                 *({"kind": "pillow", "shape": s} for s in ("round", "bolster")), {"kind": "pillow", "cover": "leather"}]
        cases += [{"kind": "office", "back": b} for b in desk.BACKS] + [{"kind": "office", "base": b} for b in desk.BASES]
        cases += [{"kind": "office", "arms": a} for a in desk.ARMS] + [{"kind": "office", "type": "drafting"}, {"kind": "office", "headrest": True}]
        # and the first seed of each outdoor frame
        for kind, row in SOFT_KINDS.items():
            first = {}
            for seed in range(200):
                first.setdefault(pick(SofaSpec(kind, seed, place="outdoor"))[0].build, seed)
            self.assertEqual(set(first), set(row.bodies) - {"padded", "tub"})
            cases += [{"kind": kind, "place": "outdoor", "seed": seed} for seed in first.values()]
        for options in cases:
            _fresh_scene()
            maker, plan = MAKERS[options["kind"]], plan_of(spec_of(**{"seed": 3, **options}))
            told = Validation(plan.spec.kind, None, maker.size_ranges(plan))
            self.assertIsNone(built_problem(build_seat(plan.spec, plan), told, maker.triangles[1]), options)

    def test_objects_and_materials(self):
        plan = plan_seat(SeatSpec(seed=2, style="bistro", place="outdoor", legs="four_tube"))
        objects = build_seat(plan.spec, plan)
        self.assertEqual([o.name for o in objects], [r.capitalize() for r in plan.finishes])
        for obj, (role, finish) in zip(objects, plan.finishes.items()):
            self.assertEqual([m.name for m in obj.data.materials], [f"Seat_{role}_{finish.surface}"])
            self.assertEqual(tuple(obj.location), (0.0, 0.0, 0.0))
            self.assertEqual((obj["seat_gen_kind"], obj["seat_gen_seed"]), ("chair", 2))

    def test_a_stool_that_turns_has_what_turns_in_its_own_objects(self):
        plan = next(p for p in (plan_seat(SeatSpec("stool", s, style="modern", legs="pedestal", back="open")) for s in range(20))
                    if p.variants.swivels)
        names = {o.name for o in build_seat(plan.spec, plan)}
        self.assertEqual(names, {"Frame", "Seat", "Pad", "Back", "Swivel"})

    def test_what_turns_on_an_office_chair_is_in_its_own_objects(self):
        """The sidecar names them, and each has its origin on the column's axis."""
        for kind in desk.TYPES:
            _fresh_scene()
            plan = plan_of(spec_of("office", seed=1, type=kind))
            objects = {o.name: o for o in build_seat(plan.spec, plan)}
            turns = set(MAKERS["office"].sidecar(plan)["turns"])
            self.assertEqual(set(objects) - turns, {"Frame", "Column", "Feet"} | ({"Ring"} if kind == "drafting" else set()), kind)
            self.assertIn("Swivel", turns)
            self.assertTrue(all(tuple(o.location) == (0.0, 0.0, 0.0) for o in objects.values()))

    def test_an_office_chair_goes_up_and_down_and_round(self):
        """The finished meshes, with the seat at its lowest and its highest and turned all the way round: nothing that moves meets anything that stands."""
        def tree(obj, by=Matrix()):
            return BVHTree.FromPolygons([by @ v.co for v in obj.data.vertices], [tuple(p.vertices) for p in obj.data.polygons])
        for options in ({"type": "task"}, {"type": "executive", "base": "wood"}, {"type": "conference"}, {"type": "drafting"}, {"type": "drafting", "arms": "loop"}, {"type": "wooden"}):
            _fresh_scene()
            plan = plan_of(spec_of("office", seed=5, **options))
            doc, objects = MAKERS["office"].sidecar(plan), {o.name: o for o in build_seat(plan.spec, plan)}
            stands = {name: tree(o) for name, o in objects.items() if name not in doc["rises"]}
            low, high = doc["seat_height_range"]
            for up in ((low - high) / 2, (high - low) / 2):
                for turn in range(0, 360, 12):
                    by = Matrix.Translation((0, 0, up)) @ Matrix.Rotation(math.radians(turn), 4, "Z")
                    for name in doc["turns"]:
                        # the rod goes through the closed ends of its column, and of the hub and the collar round that:
                        # tests/pure_seats_office.py measures that it is in the column wherever it is not over it
                        for other in set(stands) - ({"Column", "Frame", "Ring"} if name == "Rod" else set()):
                            self.assertFalse(tree(objects[name], by).overlap(stands[other]), (options, name, other, up, turn))

    def test_a_checked_weave_has_two_colours(self):
        plans = (plan_seat(SeatSpec(seed=s, seat="woven", place="outdoor")) for s in range(50))
        plan = next(p for p in plans if p.variants.weave == "checked")
        seat = next(o for o in build_seat(plan.spec, plan) if o.name == "Seat")
        found = {tuple(round(c, 3) for c in corner.color[:3]) for corner in seat.data.color_attributes[COLOR_ATTR].data}
        self.assertEqual(found, {tuple(round(c, 3) for c in hex_to_linear(h)) for h in plan.finishes["seat"].colours})

    def test_the_build_keeps_the_plans_faces(self):
        plan = plan_seat(SeatSpec(seed=1))
        for obj, mesh in zip(build_seat(plan.spec, plan), plan.meshes().values()):
            self.assertEqual([tuple(p.vertices) for p in obj.data.polygons], list(mesh.faces))

    def test_time_budget(self):
        start = time.time()
        build_seat(SeatSpec(seed=3))
        self.assertLess(time.time() - start, 15.0)

    def test_glb_structure(self):
        path = os.path.join(temp_dir(self), "s.glb")
        plan = plan_seat(SeatSpec(seed=0))
        export_glb(path, build_seat(plan.spec, plan))
        doc = read_glb(path)[0]
        self.assertEqual({n["name"] for n in doc["nodes"]}, {r.capitalize() for r in plan.finishes})
        for mesh in doc["meshes"]:
            for prim in mesh["primitives"]:
                for attr in ("POSITION", "NORMAL", "TEXCOORD_0", "COLOR_0"):
                    self.assertIn(attr, prim["attributes"], mesh["name"])


class PreviewTests(unittest.TestCase):
    def test_each_kind_previews(self):
        for kind in MAKERS:
            _fresh_scene()
            path = os.path.join(OUT, f"seat_{kind}.png")
            render_preview(path, build_seat(spec_of(kind, seed=3)), width=320, height=240, samples=8)
            self.assertTrue(os.path.exists(path))


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
