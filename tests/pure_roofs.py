"""Tests for what stands on a roof and for the blank side walls, without Blender: every form of every part
at every size of roof, and the rules of families/buildings/rules/roof.py on plans broken one way each.

    make test-pure T=tests/pure_roofs.py

The seed sweeps of tests/pure_street.py and tests/pure_deco.py hold the same rules on every drawn building.
"""
import json
import unittest
from dataclasses import replace
from unittest import mock

from core.mesh import moved
from core.rules import box_of, boxes_meet
from families.buildings import measured
from families.buildings.plan import plan_building, plan_to_dict
from families.buildings.roof import bulkhead, chimney, light, plant, tank
from families.buildings.roof.bulkhead import landing
from families.buildings.roof.place import GAP, SMALL, WALK_UP
from families.buildings.rules import building_problem
from families.buildings.rules.roof import KINDS, roof_problem, side_wall_problem
from families.buildings.spec import DEPTH_RANGE, WIDTH_MIN, BuildingSpec
from families.buildings.styles import STYLES
from tests.measured import span_problem
from tests.pure_buildings import LEVEL_CASES, size_problem

ROW = tuple(name for name, st in STYLES.items() if st.layout == "row")
# every form a part has, and the storeys it is seen on
FORMS = ((tank, "STANDS", 9), (bulkhead, "STAIRS", 4), (chimney, "TOPS", 5), (chimney, "FLUES", 5),
         (light, "SKYLIGHTS", 3), (plant, "CAPS", 5))
SIZES = ((WIDTH_MIN, DEPTH_RANGE[0]), (WIDTH_MIN, DEPTH_RANGE[1]), (6.5, 14.0), (12.0, 9.0), (40.0, DEPTH_RANGE[0]),
         (40.0, DEPTH_RANGE[1]))
EVERYTHING = {"tank_chance": 1.0, "rooftop": tuple((kind, 1.0) for kind in SMALL), "chimney_chance": 1.0}


def problem(plan):
    return building_problem(plan) or size_problem(plan) or span_problem(measured.spans(plan), measured.ratios(plan))


def shifted(plan, kind, by, listed=True):
    """The plan with every part of a kind moved, in the sidecar too if `listed`."""
    return replace(
        plan, solids=tuple(replace(s, mesh=moved(s.mesh, by)) if s.tag == kind else s for s in plan.solids),
        rooftop=tuple(replace(p, position=tuple(a + b for a, b in zip(p.position, by))) if listed and p.kind == kind
                      else p for p in plan.rooftop))


class RoofTests(unittest.TestCase):
    def test_every_form_keeps_the_rules_on_every_size_of_roof(self):
        k = 0
        for module, table, floors in FORMS:
            for form in dict.fromkeys(getattr(module, table)):
                for size in SIZES:
                    name = (*ROW, "deco_setback")[k % 4]
                    levels = LEVEL_CASES[k // 4 % len(LEVEL_CASES)]
                    with mock.patch.object(module, table, (form,)), \
                            mock.patch.dict(STYLES, {name: replace(STYLES[name], **EVERYTHING)}):
                        plan = plan_building(BuildingSpec(name, *size, floors + k % 2, k, **levels))
                        self.assertIsNone(problem(plan), (plan.spec, table, form))
                    k += 1

    def test_the_forms_and_the_kinds_are_all_built(self):
        """Over seeds each kind of part comes, on the styles that have it, and no other on a style."""
        for name in (*ROW, "deco_setback"):
            seen = {p.kind for seed in range(24) for floors in (4, 10)
                    for p in plan_building(BuildingSpec(name, 14.0, 18.0, floors, seed)).rooftop}
            want = {"stair_bulkhead", "lift_bulkhead", "tank", *dict(STYLES[name].rooftop)}
            want |= {"chimney"} if name in ROW else set()
            want |= {"duct"} if "unit" in want else set()
            self.assertEqual(seen, want, name)
            self.assertLessEqual(seen, set(KINDS))
        self.assertFalse(plan_building(BuildingSpec("glass_tower", 30, 30, 30)).rooftop)

    def test_a_tank_stands_over_six_floors_and_a_bulkhead_on_every_walk_up(self):
        for name in ROW:
            for seed in range(30):
                for floors in (WALK_UP, WALK_UP + 1):
                    kinds = plan_building(BuildingSpec(name, 9.0, 16.0, floors, seed)).variants.rooftop
                    self.assertEqual(("tank" in kinds, "stair_bulkhead" in kinds), (floors > WALK_UP, floors <= WALK_UP))
                    self.assertGreaterEqual(len(kinds), 2)

    def test_a_dozen_neighbours_have_a_dozen_roofs(self):
        """Which parts, and where, a metre apart or more; and no two tanks are of one size."""
        for name in ROW:
            for first in (0, 12, 24):
                roofs, tanks = [], set()
                for seed in range(first, first + 12):
                    roofs.append(tuple(sorted((p.kind, round(p.position[0]), round(p.position[1])) for p in
                                              plan_building(BuildingSpec(name, 8.0, 16.0, 5, seed)).rooftop)))
                    tanks |= {p.size for p in plan_building(BuildingSpec(name, 8.0, 16.0, 8, seed)).rooftop if p.kind == "tank"}
                self.assertEqual((len(set(roofs)), len(tanks)), (12, 12), (name, first))
                self.assertGreaterEqual(len({tuple(kind for kind, *_ in roof) for roof in roofs}), 5, (name, first))

    def test_the_roof_changes_nothing_on_the_front(self):
        for name in ROW:
            bare = replace(STYLES[name], rooftop=(), chimney_chance=0.0)
            for seed in range(20):
                plans = []
                for style in (STYLES[name], bare):
                    with mock.patch.dict(STYLES, {name: style}):
                        plans.append(plan_building(BuildingSpec(name, 9.0, 16.0, 4, seed)))
                one, two = ((p.quads, p.openings, p.storeys, [b for b in p.parts if not b.tag.startswith("side_")])
                            for p in plans)
                self.assertEqual(one, two, (name, seed))

    def test_a_door_has_its_landing_on_the_narrowest_roofs(self):
        """`_landing_problem` on every bulkhead of lots 4 to 6 m wide, whose door may have to turn."""
        for name in ROW:
            for floors in (4, 8):
                for seed in range(40):
                    plan = plan_building(BuildingSpec(name, 4.0 + 0.5 * (seed % 5), 12.0 + seed % 7, floors, seed))
                    self.assertIsNone(roof_problem(plan), plan.spec)
                    self.assertTrue({"stair_bulkhead", "lift_bulkhead"} & set(plan.variants.rooftop), plan.spec)

    def test_an_old_neighbour_is_rare_and_a_shade_of_its_wall(self):
        """At most about one blank wall in eight; `side_wall_problem` has its size and its colour."""
        for name in ROW:
            found = 0
            for seed in range(300):
                plan = plan_building(BuildingSpec(name, 9.0, (14.0, 18.0, 40.0)[seed % 3], (1, 2, 5, 9)[seed % 4], seed))
                self.assertIsNone(side_wall_problem(plan), plan.spec)
                found += sum(s.tag == "old_neighbour" for s in plan.solids)
            self.assertTrue(0.03 < found / 600 < 0.14, (name, found))

    def test_the_sidecar_lists_the_parts(self):
        plan = plan_building(BuildingSpec("storefront", 12.0, 20.0, 9, 1))
        doc = json.loads(json.dumps(plan_to_dict(plan)))
        self.assertEqual({p["kind"] for p in doc["rooftop"]}, set(doc["variants"]["rooftop"]))
        self.assertTrue(all(len(p["position"]) == len(p["size"]) == 3 for p in doc["rooftop"]))

    def test_the_rules_catch_what_they_are_for(self):
        with mock.patch.dict(STYLES, {"storefront": replace(STYLES["storefront"], **EVERYTHING)}):
            low, high = (plan_building(BuildingSpec("storefront", 12.0, 20.0, floors, 1)) for floors in (5, 9))
        for plan in (low, high):
            self.assertIsNone(problem(plan))
        stack = next(p for p in low.rooftop if p.kind == "chimney")
        house = next(p for p in low.rooftop if p.kind == "stair_bulkhead")
        under = replace(low.tiers[-1], cutters=(*low.tiers[-1].cutters, replace(
            low.tiers[-1].cutters[0], lo=(-6.1, stack.position[1] - 0.5, 8.0), hi=(-5.94, stack.position[1] + 0.5, 12.0))))
        street = -8.5 - next(p for p in high.rooftop if p.kind == "tank").box[0][1]
        cases = (
            (shifted(high, "tank", (0, 0, 0.5)), "does not stand on the roof"),
            (shifted(high, "tank", (0, street, 0)), "too near the street"),
            (shifted(high, "tank", (30, 0, 0)), "does not stand on the roof"),
            (shifted(low, "hatch", (0.3, 0, 0), listed=False), "sidecar says it covers"),
            (shifted(low, "pipe", tuple(a - b for a, b in zip(house.position, next(
                p for p in low.rooftop if p.kind == "pipe").position))), "too near another"),
            (replace(low, rooftop=tuple(p for p in low.rooftop if p.kind != "pipe")), "does not list"),
            (replace(low, solids=(), rooftop=()), "is bare"),
            (replace(high, spec=replace(high.spec, floors=5)), "without a lift"),
            (replace(low, spec=replace(low.spec, floors=9)), "not the one for its height"),
            (replace(low, parts=tuple(b for b in low.parts if b.tag not in ("side_parapet", "side_coping"))), "has a gap"),
            (replace(low, parts=tuple(replace(b, hi=(*b.hi[:2], b.hi[2] - 0.3)) if b.tag == "side_coping" else b
                                      for b in low.parts)), "is too low"),
            (replace(low, tiers=(*low.tiers[:-1], under)), "stands on no breast"),
        )
        for broken, words in cases:
            found = " ".join(str(rule(broken)) for rule in (roof_problem, side_wall_problem))
            self.assertIn(words, found)
        # a hatch before the door, its own size, `GAP` from the bulkhead
        door = next(p for p in low.rooftop if p.kind == "stair_bulkhead")
        x0, x1, y0, y1 = landing([s.mesh for s in low.solids if s.tag == "stair_bulkhead"])
        lid = next(p for p in low.rooftop if p.kind == "hatch")
        reach = [GAP + lid.size[k] / 2 + door.size[k] / 2 for k in (0, 1)]
        middle = ((x0 + x1) / 2, (y0 + y1) / 2)
        k = 0 if x1 <= door.box[0][0] + 1e-3 or x0 >= door.box[1][0] - 1e-3 else 1
        at = [middle[0], middle[1]]
        at[k] = door.position[k] + (reach[k] if middle[k] > door.position[k] else -reach[k])
        only = replace(low, rooftop=(door, lid), solids=tuple(
            s for s in low.solids if s.tag == "stair_bulkhead"
            or s.tag == "hatch" and boxes_meet(box_of(s.mesh.verts), lid.box, 0.0)))
        self.assertIsNone(roof_problem(only))
        only = shifted(only, "hatch", (at[0] - lid.position[0], at[1] - lid.position[1], 0.0))
        self.assertIn("no landing before its door", str(roof_problem(only)))
        # against the inside of the front's parapet
        part = next(p for p in low.rooftop if p.kind == "hatch")
        near = shifted(low, "hatch", (0.0, -10.0 + 0.3 - part.box[0][1], 0.0))
        self.assertIn("clear of the parapet", str(roof_problem(replace(near, rooftop=tuple(
            p for p in near.rooftop if p.kind == "hatch"), solids=tuple(s for s in near.solids if s.tag == "hatch")))))

    def test_an_old_neighbour_keeps_to_the_relief_of_its_wall(self):
        plan = next(p for p in (plan_building(BuildingSpec("tenement", 9.0, 18.0, 5, s)) for s in range(100))
                    if any(s.tag == "old_neighbour" for s in p.solids))
        self.assertIsNone(side_wall_problem(plan))
        self.assertIn("out of the relief", str(side_wall_problem(shifted(plan, "old_neighbour", (0.0, 4.0, 9.0)))))
        beige = replace(plan, colors=plan.colors | {"old_wall": "#a88a6c"})
        self.assertIn("not a shade of its wall", str(side_wall_problem(beige)))
        short = replace(plan, solids=tuple(
            replace(s, mesh=replace(s.mesh, verts=tuple((x, y, 0.3 * z) for x, y, z in s.mesh.verts)))
            if s.tag == "old_neighbour" else s for s in plan.solids))
        self.assertIn("not the size of a house", str(side_wall_problem(short)))


if __name__ == "__main__":
    unittest.main()
