"""Every option of a bed with every other: what is asked for is what the bed has, or it is refused; and every combination that
a look allows is a good bed. Without Blender:

    make test-pure T=tests/pure_beds_options.py
"""
import itertools
import unittest

from core.furniture import styles
from families.beds import OPTIONS
from families.beds.kinds import BEDDINGS, COVERS, FOOTBOARDS, FRAMES, HEADBOARDS, KINDS, LOOKS, SIZES
from families.beds.plan import plan_bed
from families.beds.rules import bed_problem
from families.beds.spec import BedSpec
from families.beds.structure import pick
from tests.sweep import sweep_problems

VALUES = {"style": tuple(styles.STYLES), "size": tuple(SIZES), "frame": FRAMES, "headboard": HEADBOARDS, "footboard": FOOTBOARDS, "bedding": BEDDINGS, "cover": COVERS}
PARTS = 4           # tests that the combinations are shared out over


def _problem(options: dict) -> str | None:
    problem = bed_problem(plan_bed(BedSpec(**options)))
    return str(problem) if problem else None


class OptionTests(unittest.TestCase):
    def test_every_option_is_tried(self):
        self.assertEqual(set(VALUES), set(OPTIONS))

    def test_an_option_is_honoured_or_refused(self):
        made, refused = 0, 0
        for kind in KINDS:
            for one, two in itertools.combinations(VALUES, 2):
                for asked in ({one: a, two: b} for a in VALUES[one] for b in VALUES[two]):
                    for seed in range(5):
                        try:
                            spec = BedSpec(kind, seed, **asked)
                        except ValueError:
                            refused += 1
                            break
                        made += 1
                        v = pick(spec)[0]
                        self.assertEqual({name: getattr(v, name) for name in asked}, asked, (kind, seed))
        self.assertGreater(made, 500)
        self.assertGreater(refused, 100)

    def _combinations(self, part: int) -> None:
        """Each headboard, footboard and cover of each look, by turns on a single and a double bed."""
        runs = []
        for look in LOOKS:
            for head, foot, cover in itertools.product(look.heads, look.foots, (*COVERS, None)):
                options = {"style": look.style, "frame": look.frame, "headboard": head, "footboard": foot, **({"cover": cover} if cover else {"bedding": "bare"})}
                try:
                    BedSpec(**options)
                except ValueError:
                    continue
                runs.append({"kind": tuple(KINDS)[len(runs) % 2], "seed": 900 + len(runs), **options})
        wrong = sweep_problems(_problem, runs[part::PARTS])
        self.assertFalse(wrong, wrong[:5])

    def test_every_combination_of_a_look_1(self):
        self._combinations(0)

    def test_every_combination_of_a_look_2(self):
        self._combinations(1)

    def test_every_combination_of_a_look_3(self):
        self._combinations(2)

    def test_every_combination_of_a_look_4(self):
        self._combinations(3)


if __name__ == "__main__":
    unittest.main()
