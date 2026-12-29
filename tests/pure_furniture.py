"""Tests for core/furniture, with no family: a plain legged piece put together from it alone, and each rule on it.
Run with plain Python:

    make test-pure T=tests/pure_furniture.py

What holds the parts and their meshes over many seeds is in tests/pure_seats.py.
"""
import math
import unittest
from collections import Counter
from dataclasses import replace

from core.furniture.lines import at_height, oval
from core.furniture.members import SHAPES, basket, board, leg, rail, slats_across, stretchers
from core.furniture.parts import FIRST, LAST, Bar, Shape, Slab, Tub, Weave, beside, deepest, rests, sunk
from core.furniture.rules import (crossing_problem, feet, fold_problem, ground_problem, joint_problem, tip_problem,
                                  twist_problem)
from core.furniture.soft import Dent, Quilt, Soft, Wrap, bowed, folds, placed, scroll, squared
from core.furniture.solids import joined, part_mesh
from core.furniture.stacking import shifted, stack_step, way_off
from core.furniture.supports import crossed, crossing, flared, glides, sawhorse, spun, star, ways
from core.furniture.weight import DENSITY, SHEET, WALL, weight
from core.levels import detail_at
from core.mesh import bounds, face_area, signed_volume, triangles
from core.rules import Problem
from core.streams import streams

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


def round_top() -> Slab:
    return board(oval(0.7, 0.7, 2.0), HIGH, THICK, (), 0.004, role="top", name="top")


def starred(count: int) -> list[Shape]:
    """A round top on a turned column, on a star of so many arms with a glide under each."""
    out, hub = ways(count, math.pi / 2), 0.08
    line = [(hub - 0.03, 0.03), (hub - 0.025, 0.05), (hub + 0.025, 0.05), *flared(hub + 0.026, 0.1, 0.03, 0.015, (1.5, 2.0), (0.2, 0.6, 1.0)),
            (HIGH - THICK + 0.01, 0.03)]
    arms = star("spoke", out, ((0.02, hub), (0.15, 0.05), (0.32, 0.022)), (0.03, 0.022), (1.0, 0.9, 0.8), sunk("column", FIRST))
    return [spun("column", line, (sunk("top", LAST),), 24), *arms, *glides(arms, out, 0.30, 0.024, 0.02), round_top()]


def trestled(make: str) -> list[Shape]:
    """A board on two ends, of crossed bars or of a sawhorse's legs, each under a bar that the board lies on."""
    under, parts = HIGH - THICK, []
    for side, x in (("left", -0.4), ("right", 0.4)):
        head = Bar(f"head {side}", "frame", ((x, -0.35, under - 0.025), (x, 0.35, under - 0.025)), 0.06, 0.05, (0.0, 0.0, 1.0), (rests("top"),), False)
        held = sunk(head.name, LAST, 0.12)
        parts += [head, *(crossed(f"leg {side}", (x - 0.012, x + 0.012), 0.33, 0.27, under - 0.025, (0.05, 0.024), (held, held), 0.003)
                          if make == "crossed" else
                          sawhorse((f"leg {side} 0", f"leg {side} 1", f"tie {side}"), (x, x), 0.33, 0.15, under - 0.025, 0.05, held, 0.2, (0.02, 0.04)))]
    return [*parts, board(OUTLINE, HIGH, THICK, (), 0.004, role="top", name="top")]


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


class SupportTests(unittest.TestCase):
    """What carries a piece from the middle or from two ends (`supports.py`)."""

    def test_a_piece_on_each_passes_every_rule(self):
        for name, parts in (*((f"star of {n}", starred(n)) for n in (3, 4, 5)), ("crossed", trestled("crossed")), ("sawhorse", trestled("sawhorse"))):
            with self.subTest(name):
                self.assertIsNone(problem(parts))

    def test_a_star_points_evenly_and_starts_where_it_is_told(self):
        for count in (3, 4, 5):
            out = ways(count, math.pi / 2)
            self.assertAlmostEqual(math.dist(out[0], (0.0, 1.0)), 0.0)
            for a, b in zip(out, (*out[1:], out[0])):
                self.assertAlmostEqual(math.dist(a, b), 2 * math.sin(math.pi / count))

    def test_what_is_spun_is_as_wide_as_its_line(self):
        line = ((0.0, 0.2), (0.01, 0.2), (0.1, 0.03), (0.5, 0.05))
        column = spun("column", line, (), 24)
        self.assertEqual(column.width, 0.4)
        for (z, r), p, size in zip(line, column.path, column.scales):
            self.assertEqual(p, (0.0, 0.0, z))
            self.assertAlmostEqual(size * column.width / 2, r)

    def test_a_flared_foot_ends_in_its_column(self):
        line = flared(0.01, 0.1, 0.03, 0.2, (1.5, 2.0), (0.0, 0.5, 1.0))
        self.assertEqual((line[0], line[-1]), ((0.01, 0.23), (0.11, 0.03)))
        self.assertTrue(all(a[0] < b[0] and a[1] > b[1] for a, b in zip(line, line[1:])))

    def test_crossed_bars_cross_where_it_says(self):
        """Seen from the side both are over the same place there."""
        one, two = crossed("leg", (-0.01, 0.01), 0.33, 0.27, 0.7, (0.05, 0.02), (rests("a"), rests("b")), 0.003)
        z = crossing(0.33, 0.27, 0.7)
        self.assertAlmostEqual(at_height(one.path, z)[1], 0.0)
        self.assertAlmostEqual(at_height(two.path, z)[1], 0.0)
        self.assertEqual(([j.to for j in one.joins], [j.to for j in two.joins]), (["a"], ["b", "leg 0"]))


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


def cushion(place: str = "a", **more) -> Soft:
    """A box cushion on z = 0.4, as a seat's or a mattress's is."""
    shape = bowed(0.6, 0.5, 0.035)
    some = {"edge": 0.009, "crown": (0.0, 0.045), "full": 0.012, "blind": ("under",), "piped": ("top",), "grid": squared(shape),
            "folds": folds(streams("furniture", "test", 1)("cloth", place)), **more}
    return Soft(f"cushion {place}", "cushion", (0.0, 0.0, 0.4), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), shape, 0.1, **some)


class SoftTests(unittest.TestCase):
    def closed(self, part):
        for mesh in part_mesh(part):
            edges = Counter(e for f in mesh.faces for e in zip(f, (*f[1:], f[0])))
            self.assertEqual(set(edges.values()), {1})
            self.assertTrue(all((b, a) in edges for a, b in edges))
            self.assertGreater(signed_volume(mesh), 0.0)
            self.assertGreater(min(face_area(mesh, f) for f in mesh.faces), 1e-10)
            self.assertEqual([len(f) for f in mesh.faces], [len(c) for c in mesh.uvs])

    def test_every_soft_part_is_a_closed_mesh(self):
        flat = {"x": (1.0, 0.0, 0.0), "y": (0.0, 1.0, 0.0)}
        self.closed(cushion())
        self.closed(cushion(blind=(), grid=None, crown=(0.05, 0.05), piped=("under", "top"), buttons=((0.1, 0.1),)))
        self.closed(cushion(flange=0.03))
        self.closed(cushion(fringe=0.04))
        self.closed(Soft("arm", "body", (0.06, 0.0, 0.3), outline=tuple((u - 0.05, v - 0.3) for u, v in scroll(0.11, 0.45, 0.08)), thick=0.8, edge=0.012, **flat))
        for pattern in ("tufts", "channels"):
            self.closed(Quilt("quilt", "body", (0.0, 0.0, 0.5), outline=bowed(0.9, 0.42, 0.02), thick=0.03, pattern=pattern, **flat))
        line = tuple((0.4 - 0.01 * k, 0.02 * k) for k in range(12))
        self.closed(Wrap("shell", "body", line, 0.1, (0.7,) * 12, 0.1, rake=0.1))
        self.closed(Wrap("skirt", "body", ((0.0, 0.0), (0.5, 0.0), (0.5, 0.4), (0.0, 0.4)), 0.01, (0.2,) * 4, 0.006, round=False, closed=True))

        for rows in (1, 2, 3):
            self.closed(Quilt("quilt", "body", (0.0, 0.0, 0.5), outline=bowed(0.9, 0.32, 0.02), thick=0.03, rows=rows, pitch=(0.18, 0.19), **flat))

    def test_a_basket_and_cords_are_closed_meshes_where_the_part_is(self):
        x, y = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)
        for more in ({}, {"blind": True}, {"rise": 0.12}, {"ends": (0.1, 0.0)}, {"ends": (0.0, 0.08)}):
            for size in ((2.0, 0.09, 0.6), (0.12, 0.8, 0.5), (1.4, 0.8, 0.13)):
                box = basket("box", "body", (0.3, 0.1, 0.2), x, y, size, 0.04, **more)
                self.closed(box)
                self.assertGreater(min(box.depth(v) for v in part_mesh(box)[0].verts), -0.0075, (more, size))
                self.assertGreater(min(box.depth(p) for p in box.samples), -1e-9, (more, size))
        for ways in ((0,), (1,)):
            cords = Weave("back", "back", (0.0, 0.0, 0.5), x, y, bowed(0.9, 0.4, 0.02), 0.008, pitch=0.026, strand=0.31, ways=ways)
            self.assertEqual(len(part_mesh(cords)), round((0.9, 0.4)[ways[0]] / 0.026))
            self.closed(cords)

    def test_a_board_with_a_hole_and_a_tub_in_it_are_closed_meshes_where_the_parts_are(self):
        """The hole takes its share of the board, a tub that hangs in it by its lip rests on it, and one let down floats."""
        hole = oval(0.44, 0.34, 4.0)
        top = replace(board(OUTLINE, HIGH, THICK, (), 0.004, role="top", name="top"), hole=hole)
        tub = Tub("tub", "bowl", (0.0, 0.0, HIGH - 0.2), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), oval(0.436, 0.336, 4.0), 0.2025, (rests("top"),), 0.001, fillet=0.02, lip=0.012)
        whole, cut = (signed_volume(part_mesh(p)[0]) for p in (replace(top, hole=()), top))
        area = abs(sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(hole, (*hole[1:], hole[0])))) / 2
        self.assertAlmostEqual(whole - cut, area * THICK, delta=0.02 * area * THICK)
        for part in (top, tub):
            for detail in (detail_at(level, 1.2) for level in (0, 1, 2)):
                mesh, = part_mesh(part, detail)
                self.assertGreater(signed_volume(mesh), 0.0)
                self.assertGreater(min(face_area(mesh, f) for f in mesh.faces), 0.0)
                edges = Counter(e for f in mesh.faces for e in zip(f, (*f[1:], f[0])))
                self.assertTrue(set(edges.values()) == {1} and all((b, a) in edges for a, b in edges), part.name)
        self.assertLess(top.depth((0.0, 0.0, HIGH - THICK / 2)), 0.0)
        self.assertLess(tub.depth((0.0, 0.0, HIGH - 0.1)), 0.0)              # the room in it is not of it
        self.assertGreater(tub.depth((0.0, 0.0, HIGH - 0.1985)), 0.0)
        self.assertIsNone(fold_problem([top, tub], lambda p: part_mesh(p)[0]))
        self.assertEqual(joint_problem([top, replace(tub, origin=(0.0, 0.0, HIGH - 0.21))], "piece").rule, "goes too far into what holds it")
        self.assertEqual(joint_problem([top, replace(tub, origin=(0.0, 0.0, HIGH - 0.199))], "piece").rule, "floats")

    def test_a_part_clear_of_what_holds_it_is_named_without_a_made_up_distance(self):
        under = replace(cushion("under"), name="under")
        for up, said in ((0.001, ""), (0.05, "more than 2 mm")):
            over = replace(cushion("over", blind=("under",)), name="over", origin=(0.0, 0.0, under.box[1][2] + up), joins=(rests("under", 0.02),))
            problem = str(joint_problem((under, over), "piece"))
            self.assertIn("floats", problem)
            self.assertNotIn("9000", problem)
            if up > 0.01:
                self.assertIn(said, problem)

    def test_a_cushion_is_fuller_in_the_middle_and_falls_to_its_corners(self):
        soft = cushion(folds=folds(streams("furniture", "test", 1)("flat"), 0.0))
        (_, middle), (_, side), (_, corner) = (soft.faces_at(*p) for p in ((0.0, 0.0), (0.27, 0.0), (0.27, 0.22)))
        self.assertAlmostEqual(middle, 0.145)
        self.assertTrue(0.1 < corner < side < middle)

    def test_no_two_are_alike_and_one_is_always_itself(self):
        self.assertEqual(part_mesh(cushion("a")), part_mesh(cushion("a")))
        one, two = (part_mesh(cushion(k))[0] for k in "ab")
        self.assertGreater(max(abs(p[2] - q[2]) for p, q in zip(one.verts, two.verts)), 0.004)

    def test_a_dent_and_a_neighbour_press_it_in(self):
        dent = cushion(dents=(Dent(0.0, 0.2, 0.5, 0.1, 0.02),))
        self.assertAlmostEqual(cushion().faces_at(0.0, 0.2)[1] - dent.faces_at(0.0, 0.2)[1], 0.02)
        held = cushion(pressed=((1.0, 0.0),))
        self.assertEqual((held.bulge((1.0, 0.0), 0.5), held.bulge((-1.0, 0.0), 0.5)), (0.0, 0.012))

    def test_what_lies_on_a_floor_is_flat_on_it(self):
        lying = cushion(crown=(0.06, 0.06), blind=(), floor=0.36)
        low = min(v[2] for m in part_mesh(lying) for v in m.verts)
        self.assertAlmostEqual(low, 0.36, places=9)

    def test_less_detail_is_the_same_cushion_with_fewer_triangles(self):
        some = [cushion(grid=None), cushion(piped=("under", "top"))]
        for part in some:
            full, less = (joined(part_mesh(part, detail_at(level, 2.0))) for level in (0, 1))
            self.assertLess(sum(triangles(m) for m in [less]), triangles(full))
            for a, b in zip(bounds([full]), bounds([less])):
                self.assertTrue(all(abs(p - q) < 0.012 for p, q in zip(a, b)))

    def test_a_soft_part_may_sink_in_by_what_its_joint_says_and_no_more(self):
        table = board(OUTLINE, 0.4, 0.03, (), 0.004, role="frame", name="deck")
        for deep, rule in ((0.01, None), (0.05, "goes too far into what holds it"), (-0.02, "floats")):
            soft = replace(cushion(joins=(rests("deck", 0.03),)), origin=(0.0, 0.0, 0.4 - deep))
            ground = Bar("post", "frame", ((0.0, 0.0, 0.0), (0.0, 0.0, 0.385)), 0.05, 0.05, joins=(sunk("deck", LAST),))
            found = joint_problem([ground, table, soft], "table")
            self.assertEqual(found and found.rule, rule, deep)

    def test_neighbours_may_press_but_do_not_hold(self):
        one, two = cushion("a"), replace(cushion("b", joins=(beside("cushion a", 0.03),)), origin=(0.59, 0.0, 0.4))
        self.assertEqual(joint_problem([replace(one, origin=(0.0, 0.0, 0.0)), replace(two, origin=(0.59, 0.0, 0.0))], "sofa"), None)
        self.assertEqual(crossing_problem([one, two]), None)
        self.assertEqual(crossing_problem([one, replace(two, joins=())]).rule, "crosses another part")
        near = replace(two, origin=(0.5, 0.0, 0.4))
        self.assertEqual(joint_problem([one, near], "sofa").rule, "goes too far into what holds it")
        lifted = [replace(one, origin=(0.0, 0.0, -0.01)), two]
        self.assertEqual(joint_problem(lifted, "sofa").rule, "floats")

    def test_a_cushion_turned_over_is_named(self):
        soft = cushion()
        mesh = part_mesh(soft)[0]
        self.assertIsNone(fold_problem([soft], lambda _: mesh))
        self.assertEqual(fold_problem([soft], lambda _: replace(mesh, faces=tuple(f[::-1] for f in mesh.faces))).rule, "folds over itself")

    def test_a_part_placed_keeps_its_shape(self):
        for quarter in range(4):
            soft = placed(cushion(), quarter, (1.0, 2.0, 0.0), "return ")
            self.assertEqual(soft.name, "return cushion a")
            self.assertAlmostEqual(signed_volume(part_mesh(soft)[0]), signed_volume(part_mesh(cushion())[0]))


if __name__ == "__main__":
    unittest.main()
