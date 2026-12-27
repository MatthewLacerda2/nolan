"""Tests for core/furniture, with no family: a plain legged piece put together from it alone, and each rule on it.
Run with plain Python:

    make test-pure T=tests/pure_furniture.py

What holds the parts and their meshes over many seeds is in tests/pure_seats.py.
"""
import unittest
from dataclasses import replace

from core.furniture.lines import oval
from core.furniture.members import SHAPES, board, leg, rail, slats_across, stretchers
from core.furniture.parts import FIRST, LAST, Bar, Shape, Slab, deepest, rests, sunk
from core.furniture.rules import (crossing_problem, feet, fold_problem, ground_problem, joint_problem, tip_problem,
                                  twist_problem)
from core.furniture.solids import joined, part_mesh
from core.furniture.stacking import shifted, stack_step, way_off
from core.furniture.weight import DENSITY, SHEET, WALL, weight
from core.mesh import bounds, face_area, signed_volume
from core.rules import Problem

HIGH, THICK, LEG = 0.74, 0.03, 0.06         # of the piece, m
OUTLINE = ((-0.6, -0.4), (0.6, -0.4), (0.6, 0.4), (-0.6, 0.4))


def piece() -> list[Shape]:
    """A board on four legs, with rails under it and stretchers between them."""
    corners = {"leg front left": (-0.5, -0.3), "leg front right": (0.5, -0.3), "leg rear left": (-0.5, 0.3),
               "leg rear right": (0.5, 0.3)}
    under = HIGH - THICK
    legs = [leg(name, (x, y, 0.0), (x, y, under), LEG, SHAPES["square"], (), True) for name, (x, y) in corners.items()]
    pairs = (("front", 0, 1), ("rear", 2, 3), ("left", 0, 2), ("right", 1, 3))
    rails = [rail(f"rail {side}", (*legs[a].path[0][:2], under - 0.04), (*legs[b].path[0][:2], under - 0.04),
                  (legs[a].name, legs[b].name), LEG, 0.022, 0.08) for side, a, b in pairs]
    top = board(OUTLINE, HIGH, THICK, tuple(rests(p.name) for p in (*legs, *rails)), 0.004, role="top", name="top")
    return [*legs, *rails, *stretchers("h", legs, 0.15, 0.03, 0.03, False), top]


def pedestal() -> list[Shape]:
    """A round top on a column, on a round plate: its frame is a bar and a slab."""
    plate, under = 0.012, HIGH - THICK
    column = Bar("column", "frame", ((0.0, 0.0, plate - 0.006), (0.0, 0.0, under + 0.01)), 0.07, 0.07, (0.0, 1.0, 0.0),
                 (sunk("base", FIRST), sunk("top", LAST)))
    return [board(oval(0.44, 0.44, 2.0), plate, plate, (), 0.004, role="frame", name="base"), column,
            board(oval(0.7, 0.7, 2.0), HIGH, THICK, (), 0.004, role="top", name="top")]


def panelled() -> list[Shape]:
    """A top on two upright panels, as a cabinet's sides are: its frame is slabs alone."""
    under = HIGH - THICK
    outline = ((-0.2, -under / 2), (0.2, -under / 2), (0.2, under / 2), (-0.2, under / 2))
    sides = [Slab(name, "frame", (x, 0.0, under / 2), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), outline, 0.02)
             for name, x in (("side left", -0.4), ("side right", 0.38))]
    top = ((-0.45, -0.22), (0.45, -0.22), (0.45, 0.22), (-0.45, 0.22))
    return [*sides, board(top, HIGH, THICK, tuple(rests(s.name) for s in sides), 0.004, role="top", name="top")]


def problem(parts: list[Shape], load: tuple[float, float] = (0.0, 0.0)) -> Problem | None:
    """The first rule that some parts break, called as a family calls them."""
    found = twist_problem(parts) or fold_problem(parts, lambda top: part_mesh(top)[0])
    if found:
        return found
    solids = {p.name: part_mesh(p) for p in parts}
    return (joint_problem(parts, "table") or crossing_problem(parts)
            or ground_problem(parts, solids) or tip_problem("table", feet(solids), load, 0.03, "its load falls"))


class PieceTests(unittest.TestCase):
    def setUp(self):
        self.parts = piece()

    def _with(self, name: str, **changes) -> Problem | None:
        return problem([replace(p, **changes) if p.name == name else p for p in self.parts])

    def test_a_good_piece_passes(self):
        self.assertIsNone(problem(self.parts))

    def test_each_rule_names_the_part(self):
        first = self.parts[0].path
        for name, changes, rule in (("top", {"origin": (0.0, 0.0, HIGH - THICK + 0.01)}, "floats"),
                                    ("top", {"origin": (0.0, 0.0, HIGH - THICK - 0.01)}, "goes too far into what holds it"),
                                    ("top", {"joins": ()}, "floats"),
                                    ("leg front left", {"path": ((*first[0][:2], 0.01), *first[1:])}, "off the ground"),
                                    ("leg front left", {"path": ((*first[0][:2], -0.01), *first[1:])}, "below the ground")):
            self.assertEqual(self._with(name, **changes)[:2], (name, rule))
        rod = Bar("rod", "frame", ((0.2, 0.2, 0.0), (0.2, 0.2, 0.9)), 0.01, 0.01, (0.0, 1.0, 0.0))
        self.assertEqual(problem([*self.parts, rod])[1], "crosses another part")

    def test_what_is_of_no_part_is_said_of_the_piece(self):
        self.assertEqual(problem([*self.parts, self.parts[0]])[:2], ("table", "two parts of one name"))
        self.assertIsNone(problem(self.parts, (0.45, 0.25)))
        self.assertEqual(str(problem(self.parts, (0.51, 0.0))), "table: tips over: its load falls 20 mm inside its feet")
        self.assertEqual(tip_problem("table", [(0.0, 0.0), (1.0, 0.0)], (0.5, 0.0), 0.03, "its load falls")[1], "tips over")

    def test_a_runner_lies_on_the_floor(self):
        """A closed bar has no end to look at: the caller names the ones that stand."""
        loop = Bar("side", "frame", ((0.0, -0.3, 0.02), (0.0, 0.3, 0.02), (0.0, 0.3, 0.5), (0.0, -0.3, 0.5)), 0.02, 0.02,
                   (1.0, 0.0, 0.0), closed=True)
        solids = {"side": part_mesh(loop)}
        self.assertIsNone(ground_problem([loop], solids))
        self.assertEqual(ground_problem([loop], solids, ["side"])[:2], ("side", "off the ground"))

    def test_slats_are_named_after_their_role(self):
        rails = {p.name: p for p in self.parts if p.name in ("rail left", "rail right")}
        slats = slats_across(rails, -0.3, 0.3, lambda y: 0.55, HIGH - THICK, 0.02, 5, 0.01, role="top")
        self.assertEqual([s.name for s in slats], [f"top slat {k}" for k in range(5)])
        self.assertTrue(all({j.to for j in s.joins} == set(rails) for s in slats))

    def test_weight(self):
        """A solid board of wood weighs its volume, and lies over its middle."""
        top = self.parts[-1]
        solids = {"top": part_mesh(top)}
        kg, x, y = weight([top], solids, {"top": "wood"})
        self.assertAlmostEqual(kg, 1.2 * 0.8 * THICK * 650.0, delta=0.1)
        self.assertAlmostEqual(x, 0.0)
        self.assertAlmostEqual(y, 0.0)

    def test_metal_of_the_frame_is_sheet_unless_it_is_a_round_bar(self):
        """Its wall over all its surface: a tube's for a round bar, a sheet's for a flat one, a plate or a panel."""
        flat = [replace(p, round=False) if isinstance(p, Bar) else p for p in pedestal()]
        for name, part, wall in (("tube", pedestal()[1], WALL), ("flat bar", flat[1], SHEET), ("plate", pedestal()[0], SHEET),
                                 ("panel", panelled()[0], SHEET)):
            with self.subTest(name):
                mesh, = solid = part_mesh(part)
                kg, _, _ = weight([part], {part.name: solid}, {"frame": "metal"})
                self.assertAlmostEqual(kg, DENSITY["metal"] * wall * sum(face_area(mesh, f) for f in mesh.faces))

    def test_solid_metal_weighs_its_volume(self):
        """A part that says so, of any role; and what turns on a frame is tube, as the frame is."""
        bar = pedestal()[1]
        solid = part_mesh(bar)
        for role in ("frame", "foot"):
            kg, _, _ = weight([replace(bar, role=role, solid=True)], {bar.name: solid}, {role: "steel"})
            self.assertAlmostEqual(kg, DENSITY["steel"] * signed_volume(solid[0]))
        turning = weight([replace(bar, role="swivel")], {bar.name: solid}, {"swivel": "metal"})
        self.assertEqual(turning, weight([bar], {bar.name: solid}, {"frame": "metal"}))

    def test_what_a_top_is_of_weighs_its_volume(self):
        """Stone, glass and concrete are solid whatever holds them up."""
        top = pedestal()[-1]
        self.assertIsInstance(top, Slab)
        solid = part_mesh(top)
        for surface, density in (("stone", 2700.0), ("glass", 2500.0), ("concrete", 2300.0)):
            kg, _, _ = weight([top], {top.name: solid}, {top.role: surface})
            self.assertAlmostEqual(kg, density * signed_volume(solid[0]))

    def test_frames_with_slabs_pass_every_rule(self):
        """What takes any part takes a bar and a slab: a pedestal table and a pair of side panels, weighed and tried."""
        for make in (pedestal, panelled):
            with self.subTest(make.__name__):
                parts = make()
                kg, x, y = weight(parts, {p.name: part_mesh(p) for p in parts}, {"frame": "metal", "top": "wood"})
                self.assertGreater(kg, 0.0)
                self.assertIsNone(problem(parts, (x, y)))
                self.assertEqual(problem(parts, (0.6, 0.0))[1], "tips over")
                self.assertEqual(problem([shifted(p, (0.0, 0.0, -0.01)) for p in parts])[1], "below the ground")
                self.assertIsNotNone(problem([shifted(p, (0.0, 0.0, 0.01)) for p in parts]))
                self.assertIsNone(stack_step(parts))
                self.assertEqual(way_off(parts, (1.0, 0.0)), 0.0)
                self.assertGreater(deepest(parts[0], parts[0]), 0.0)

    def test_joined_meshes_keep_all_they_had(self):
        meshes = [m for p in self.parts for m in part_mesh(p)]
        one = joined(meshes)
        self.assertEqual((len(one.faces), len(one.uvs)), (sum(len(m.faces) for m in meshes),) * 2)
        self.assertEqual(bounds([one]), bounds(meshes))
        self.assertAlmostEqual(signed_volume(one), sum(map(signed_volume, meshes)))


class PartTests(unittest.TestCase):
    def test_depth_of_a_bar(self):
        bar = Bar("a", "frame", ((0.0, 0.0, 0.0), (0.0, 0.0, 1.0)), 0.04, 0.04, (0.0, 1.0, 0.0))
        self.assertAlmostEqual(bar.depth((0.0, 0.0, 0.5)), 0.02)
        self.assertAlmostEqual(bar.depth((0.03, 0.0, 0.5)), -0.01)
        self.assertAlmostEqual(bar.depth((0.0, 0.0, 1.1)), -0.1)
        self.assertAlmostEqual(bar.depth((0.0, 0.0, 0.005)), 0.005)
        square = replace(bar, round=False)
        self.assertAlmostEqual(square.depth((0.019, 0.019, 0.5)), 0.001)

    def test_depth_of_a_curved_slab(self):
        outline = ((-0.2, -0.1), (0.2, -0.1), (0.2, 0.1), (-0.2, 0.1))
        slab = Slab("a", "seat", (0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), outline, 0.02, curve=(-0.03, 0.0))
        self.assertAlmostEqual(slab.depth((0.0, 0.0, -0.02)), 0.01)
        self.assertLess(slab.depth((0.0, 0.0, 0.01)), 0.0)
        self.assertAlmostEqual(slab.depth((0.15, 0.0, 0.0 - 0.03 * (1 - 0.75 ** 2) + 0.005)), 0.005)


if __name__ == "__main__":
    unittest.main()
