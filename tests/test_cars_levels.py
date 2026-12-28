"""The levels of detail of the cars, built: what the tool holds every level to (the outline, the light, the closed body), and
that the objects of one car still fit where each is at a level of its own. Run inside Blender:

    blender -b --factory-startup -P tests/test_cars_levels.py

What needs no built mesh is in tests/pure_cars_levels.py.
"""
import contextlib
import io
import os
import sys
import unittest
from dataclasses import replace
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402

from core.export import triangle_counts  # noqa: E402
from core.levels import LEVELS  # noqa: E402
from core.mesh import add, face_normal, lerp, norm, scale  # noqa: E402
from families import cars  # noqa: E402
from families.cars.build import build_car  # noqa: E402
from families.cars.kinds import KINDS  # noqa: E402
from families.cars.laid import Place  # noqa: E402
from families.cars.plan import plan_car  # noqa: E402
from families.cars.spec import CarSpec  # noqa: E402
from tests.levels import built_problem_of  # noqa: E402
from tests.pure_cars import drawn_runs  # noqa: E402
from tests.pure_cars_levels import LONGEST  # noqa: E402

ALL = range(len(LEVELS))
OUT_OF = 0.1            # a ray starts this far out of the body, m ..
WITHIN = 0.06           # .. and is to meet a face that looks at it no deeper than this in it
PAINT = ("Body", "Trim", "Chrome")
WHITE = 6.5e-3          # of the sides of both plates that may show, m2: 3.5 mm all round
FELL_BACK = 1           # objects of a kind's sweep that may be made with less slack, or stay as they were


def _fresh_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def _tree(objects):
    points, faces = [], []
    for o in objects:
        base = len(points)
        points += [o.matrix_basis @ v.co for v in o.data.vertices]
        faces += [tuple(i + base for i in p.vertices) for p in o.data.polygons]
    return BVHTree.FromPolygons(points, faces)


def _seen(tree, start, way, far):
    """How far along a ray the first face that looks at it is, as an engine draws no back of one, or None."""
    gone = 0.0
    while gone < far:
        at, normal, _, off = tree.ray_cast(start + way * gone, way, far - gone)
        if at is None:
            return None
        gone += off + 1e-5
        if normal.dot(way) < 0:
            return gone
    return None


class CarLevelTests(unittest.TestCase):
    """A car at all its levels takes some 4 s to build and check, so each kind has a test of its own. Every design is there: one
    as a seed makes it, the next with every option it can have at once, and every other one again with its ranges and options
    drawn over all it accepts, its sizes at an end of their range or between."""

    def _sweep(self, kind):
        rows, told = {(r[0].design, r[0].kind): r for r in drawn_runs(1, seed=141)}, io.StringIO()
        for n, (design, row) in enumerate(KINDS[kind].rows.items()):
            spec, drawn, _ = rows[design, kind]
            made = [([], replace(row, options=dict.fromkeys(row.options, 1.0)))] if n % 2 else [
                ([], None), (["--roof", spec.roof, "--wheels", spec.wheels], drawn)]
            for argv, own in made:
                designs = {design: own} if own else KINDS[kind].designs
                with mock.patch.dict(KINDS, {kind: replace(KINDS[kind], designs=designs)}):
                    cars._plan.cache_clear()
                    with contextlib.redirect_stdout(told):
                        problem = built_problem_of("cars", "--kind", kind, "--design", design, "--seed", str(spec.seed), *argv)
                cars._plan.cache_clear()
                with self.subTest(kind=kind, design=design, seed=spec.seed, argv=argv, options=own and own.options):
                    self.assertIsNone(problem)
        fell = [line for line in told.getvalue().splitlines() if ", level " in line]
        self.assertLessEqual(len(fell), FELL_BACK, "the tool mends these, but so many have a cause to find:\n" + "\n".join(fell))

    def test_every_level_of_a_sedan(self):
        self._sweep("sedan")

    def test_every_level_of_a_hatchback(self):
        self._sweep("hatchback")

    def test_every_level_of_a_coupe(self):
        self._sweep("coupe")

    def test_every_level_of_an_suv(self):
        self._sweep("suv")

    def test_every_level_of_a_pickup(self):
        self._sweep("pickup")

    def test_every_level_of_a_van(self):
        self._sweep("van")


class MixTests(unittest.TestCase):
    """rusty switches each object by its own size, so a smaller one is at the level of the body or at a coarser one."""

    def setUp(self):
        _fresh_scene()

    def _levels(self, kind, seed):
        """A car's plan, and its objects by name at each level, as the tool puts them in a file: one with no fewer triangles than at
        the level before stays as it was there."""
        plan = plan_car(CarSpec(kind, seed))
        levels = [{o.name.split(".")[0]: o for o in build_car(plan.spec, plan=plan, level=level)} for level in ALL]
        for before, now in zip(levels, levels[1:]):
            for name, one in before.items():
                if name not in now or triangle_counts([now[name]])[now[name].name] >= triangle_counts([one])[one.name]:
                    now[name] = one
        return plan, levels

    def _open_glass(self, plan, body, glass):
        """The first place at the edge of a pane, or in it, where a car with these objects can be looked into, or None."""
        shell, tree = plan.full.shell, _tree([*(body[n] for n in PAINT if n in body), glass])
        for f, role in zip(shell.faces, shell.roles):
            if role not in ("glass", "window"):
                continue
            n = norm(face_normal(shell, f))
            corners = [shell.verts[i] for i in f]
            places = [lerp(p, q, t) for p, q in zip(corners, (*corners[1:], corners[0])) for t in (0.0, 0.5)]
            for p in places:
                for aside in ((0.0, 0.0, 0.0), (0.0, 0.0, 0.6), (0.6, 0.0, 0.0), (0.0, 0.6, 0.0)):
                    out = norm(add(n, aside))
                    if _seen(tree, Vector(add(p, scale(out, OUT_OF))), -Vector(out), OUT_OF + WITHIN) is None:
                        return tuple(round(c, 3) for c in p)
        return None

    def test_glass_is_closed_at_every_mix_of_levels(self):
        for kind in KINDS:
            plan, levels = self._levels(kind, 3)
            for body in ALL:
                for glass in range(body, len(LEVELS)):
                    with self.subTest(kind=kind, body=body, glass=glass):
                        self.assertIsNone(self._open_glass(plan, levels[body], levels[glass]["Glass"]))
        glass = levels[1]["Glass"]          # a pane that is no larger than what is seen of it, and one lost
        for v in glass.data.vertices:
            v.co = v.co * 0.97
        self.assertIsNotNone(self._open_glass(plan, levels[0], glass))

    def test_a_lamp_shows_at_every_mix_of_levels(self):
        """From straight ahead of each main lamp, some of its lens is nearer than the body, whatever level that is at."""
        for kind in KINDS:
            plan, levels = self._levels(kind, 4)
            paint = [_tree([one[n] for n in PAINT if n in one]) for one in levels]
            for part, name in (("headlight", "HeadLights"), ("taillight", "TailLights")):
                at: Place = next(p.at for p in plan.parts if p.name == part)
                way = Vector(norm(at.toward))
                for lamp in ALL:
                    mesh = levels[lamp][name].data
                    front = [p for p in mesh.polygons if p.normal.dot(way) < -0.5 and p.center.x > 0]
                    whole = sum(p.area for p in front)
                    for body in range(lamp + 1):
                        shown = sum(p.area for p in front
                                    if _seen(paint[body], p.center - way * OUT_OF, way, OUT_OF - 0.0005) is None)
                        with self.subTest(kind=kind, lamp=name, level=lamp, body=body):
                            self.assertGreater(shown, 0.8 * whole)

    def _plate_fault(self, plan, body, plates):
        """A place of a number plate that the body, its holder or a bumper stands before, or a side of it that shows, white where the
        front curves away behind it; or None."""
        paint, own = _tree([body[n] for n in PAINT if n in body]), _tree([plates])
        for name, way in (("plate_front", 1.0), ("plate_rear", -1.0)):
            x, y, z = plan.points[name]
            for i, j in ((i, j) for i in range(-6, 7) for j in range(-4, 5)):
                start = Vector((x + 0.149 * i / 6, y - 0.3 * way, z + 0.072 * j / 4))
                near, other = (_seen(tree, start, Vector((0.0, way, 0.0)), 0.5) for tree in (own, paint))
                if near is None and abs(i) + abs(j) < 10 or None not in (near, other) and other < near:
                    return f"{name} is hidden at {i, j}"
        white = 0.0
        for p in plates.data.polygons:
            if abs(p.normal.y) < 0.5 and _seen(paint, p.center + p.normal * 0.3, -p.normal, 0.3 - 1e-4) is None:
                white += p.area
        return f"{white * 1e4:.0f} cm2 of its sides show" if white > WHITE else None

    def test_a_number_plate_is_whole_and_flat_at_every_mix_of_levels(self):
        """On cars whose fronts and tails curve under theirs, and on the longest of each kind, where the holder goes first; one drawn a
        little into the body is flagged, and one that is a white block without a holder round it."""
        for kind, seed in (*LONGEST.items(), ("hatchback", 3)):
            plan, levels = self._levels(kind, seed)
            for body in ALL:
                for plates in range(min(body, 1), len(LEVELS)):         # never finer than the body, but where a level left them at 1
                    with self.subTest(kind=kind, seed=seed, body=body, plates=plates):
                        self.assertIsNone(self._plate_fault(plan, levels[body], levels[plates]["Plates"]))
        plate = levels[2]["Plates"].data
        was = [v.co.copy() for v in plate.vertices]
        for v in plate.vertices:
            v.co.y *= 0.99
        self.assertIn("hidden", self._plate_fault(plan, levels[2], levels[2]["Plates"]))
        front = min(co.y for co in was)
        for v, co in zip(plate.vertices, was):
            v.co = co
            if front + 0.001 < co.y < 0.0:
                v.co.y += 0.05
        bare = {name: obj for name, obj in levels[2].items() if name != "Trim"}
        self.assertIn("sides show", self._plate_fault(plan, bare, levels[2]["Plates"]))

    def test_the_kinds_suggest_what_a_middling_car_takes(self):
        for kind, row in KINDS.items():
            suggested = (row.triangle_suggestion, *row.coarser_suggestions)
            self.assertEqual(len(suggested), len(LEVELS))
            for level in (1, 2):
                counts = []
                for seed in range(3):
                    _fresh_scene()
                    counts.append(sum(triangle_counts(build_car(CarSpec(kind, seed), level=level)).values()))
                with self.subTest(kind=kind, level=level, counts=counts):
                    self.assertLess(abs(sorted(counts)[1] / suggested[level] - 1), 0.25)


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
