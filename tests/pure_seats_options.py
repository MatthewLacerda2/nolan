"""Every option of every kind of the seats family, each with every other: what is asked for is what the piece has, or it is
refused; nothing is put in its place. Without Blender:

    make test-pure T=tests/pure_seats_options.py
"""
import itertools
import unittest

from core.furniture import styles
from families.seats import OPTIONS
from families.seats.kinds import BACKS, KINDS, LEGS, SEATS
from families.seats.makers import MAKERS, plan_of, spec_of
from families.seats.structure import pick_variants
from families.seats.office import kinds as desk
from families.seats.office.structure import pick as pick_office
from families.seats.upholstered import kinds as soft
from families.seats.upholstered import pillow
from families.seats.upholstered.structure import pick

VALUES = {"style": tuple(styles.STYLES), "place": styles.PLACES, "legs": LEGS, "back": tuple(dict.fromkeys((*BACKS, *soft.BACKS, *desk.BACKS))),
          "seat": (*SEATS, *soft.SEATS), "arms": (True, False, *soft.ARMS, *(a for a in desk.ARMS if a != "none")), "height": tuple(sorted({h for k in KINDS.values() for h in k.heights})),
          "base": (*soft.BASES, *desk.BASES), "persons": (2, 3, 4, 5), "corner": soft.CORNERS, "cover": tuple(pillow.COVERS), "shape": pillow.SHAPES,
          "edge": pillow.EDGES, "pose": pillow.POSES, "lean": (12.0,), "type": desk.TYPES, "headrest": (True, False)}
TRIED = 3           # seeds of each pair


def _had(kind: str, spec, name: str):
    """What a spec's piece has for an option, in the words it is asked for with."""
    if name == "lean":
        return round(plan_of(spec).sizes.lean * 57.29578, 6)
    v = pick_variants(spec)[0] if kind in KINDS else pick(spec)[0] if kind in soft.SOFT_KINDS else pick_office(spec) if kind == "office" else plan_of(spec).variants
    return getattr(v, name)


class PairTests(unittest.TestCase):
    def test_every_option_is_tried(self):
        self.assertEqual(set(VALUES), set(OPTIONS))

    def test_an_option_is_honoured_or_refused(self):
        for kind in MAKERS:
            made, refused = 0, 0
            for one, two in itertools.combinations(VALUES, 2):
                for asked in ({one: a, two: b} for a in VALUES[one] for b in VALUES[two]):
                    for seed in range(TRIED):
                        try:
                            spec = spec_of(kind, seed=seed, **asked)
                        except ValueError:
                            refused += 1
                            break
                        made += 1
                        for name, value in asked.items():
                            had = _had(kind, spec, name)
                            if name == "arms" and kind in (*soft.SOFT_KINDS, "office") and isinstance(value, bool):
                                had = had != "none"
                            self.assertEqual(had, value, (kind, seed, asked, name))
            self.assertGreater(made, 100, kind)
            self.assertGreater(refused, 100, kind)


if __name__ == "__main__":
    unittest.main()
