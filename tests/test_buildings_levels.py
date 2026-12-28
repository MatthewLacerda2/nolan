"""The levels of detail of whole buildings, inside Blender: the tool makes each and holds it to every shared rule (`built_problem_of`,
tests/levels.py), with the holes cut in its walls. The sweep over seeds and options is in tests/pure_buildings_levels.py.

    make test T=tests/test_buildings_levels.py
"""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from families.buildings.build import SOLID_ROLES, build_building  # noqa: E402
from families.buildings.plan import plan_building  # noqa: E402
from families.buildings.spec import DEPTH_RANGE, WIDTH_MIN, BuildingSpec  # noqa: E402
from families.buildings.styles import STYLES  # noqa: E402
from tests.levels import built_problem_of  # noqa: E402

FULL = [word for face in ("front", "back", "left", "right") for word in (f"--{face}", "full")]


class BuiltLevelTests(unittest.TestCase):
    def _hold(self, name: str, *options: object) -> None:
        self.assertIsNone(built_problem_of("buildings", "--archetype", name, *map(str, options)), (name, options))

    def _largest(self, name: str) -> None:
        """The widest, deepest and tallest lot, every face full."""
        style = STYLES[name]
        self._hold(name, "--width", style.max_width, "--depth", DEPTH_RANGE[1], "--floors", style.max_floors, "--seed", 1, *FULL)

    def test_every_level_of_a_typical_building_is_good(self):
        for name in ("brownstone", "tenement", "storefront"):
            for seed in range(4):
                self._hold(name, "--seed", seed)
        self._hold("glass_tower", "--seed", 1)
        self._hold("deco_setback", "--seed", 1, "--floors", 12)

    def test_every_level_of_the_smallest_buildings_is_good(self):
        for name in STYLES:
            for faces in ((), FULL):
                self._hold(name, "--width", WIDTH_MIN, "--depth", DEPTH_RANGE[0], "--floors", 1, "--seed", 2, *faces)

    def test_every_level_of_the_largest_brownstone_is_good(self):
        self._largest("brownstone")

    def test_every_level_of_the_largest_tenement_is_good(self):
        self._largest("tenement")

    def test_every_level_of_the_largest_storefront_is_good(self):
        self._largest("storefront")

    def test_every_level_of_the_largest_deco_tower_is_good(self):
        self._largest("deco_setback")

    def test_every_level_of_the_largest_glass_tower_is_good(self):
        self._largest("glass_tower")

    def test_the_holes_in_a_wall_stay(self):
        """At every level, as what fills one may be shown at another than the wall."""
        plan = plan_building(BuildingSpec("tenement", 9.0, 12.0, 4, 1))
        names = [role.capitalize() for role in SOLID_ROLES]
        walls = [[[tuple(v.co) for v in o.data.vertices] for o in build_building(plan.spec, plan=plan, level=level) if o.name.partition(".")[0] in names]
                 for level in range(3)]
        self.assertGreater(len(walls[0][0]), 8 * len(plan.openings))
        self.assertEqual(walls[0], walls[1])
        self.assertEqual(walls[0], walls[2])


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
