"""Tests for how the sample pictures are planned (tools/samples.py), without Blender. Run with plain Python:

    make test-pure T=tests/pure_samples.py

What is drawn needs Blender: tests/test_samples.py.
"""
import contextlib
import io
import os
import unittest
from unittest import mock

from tests.temp import temp_dir
from tools import contract, samples


class SamplesTests(unittest.TestCase):
    def test_the_operators_limits(self):
        self.assertEqual((samples.PICTURES, samples.PER_PICTURE), (4, 6))
        with contextlib.redirect_stdout(io.StringIO()) as told, self.assertRaises(SystemExit):
            samples.main(["--help"])
        options = {word.strip("[],") for word in told.getvalue().split() if word.strip("[],").startswith("--")}
        self.assertEqual(options, {"--help", "--family", "--to"})       # none that goes past them

    def test_every_kind_has_a_place_and_no_picture_more_than_it_holds(self):
        for count in range(1, 25):
            shares = samples.share_out([f"kind_{i}" for i in range(count)])
            self.assertEqual(len(shares), count)
            self.assertGreaterEqual(min(shares.values()), 1, count)
            self.assertLessEqual(max(shares.values()) - min(shares.values()), 1, count)
            drawn = samples.pictures([samples.Asset(1.0, kind, seed)
                                      for kind, wanted in shares.items() for seed in range(wanted)])
            self.assertEqual([len(p) for p in drawn], [6] * min(count, 4), count)

    def test_more_kinds_than_places_is_an_error_that_says_so(self):
        many = [f"kind_{i}" for i in range(25)]
        with self.assertRaisesRegex(ValueError, "25 kinds and room for 24"):
            samples.share_out(many)
        told, folder = io.StringIO(), os.path.join(temp_dir(self), "none")
        with mock.patch.object(samples, "kinds", lambda _family: many), contextlib.redirect_stderr(told), \
                self.assertRaises(SystemExit):
            samples.main(["--family", "cars", "--to", folder])
        self.assertIn("cars: 25 kinds", told.getvalue())
        self.assertFalse(os.path.exists(folder))

    def test_close_sizes_share_a_picture(self):
        assets = [samples.Asset(size, "cup", seed) for seed, size in enumerate((9, 1, 8, 2, 7, 3, 6, 4, 5, 10, 12, 11, 13))]
        self.assertEqual([[a.size for a in p] for p in samples.pictures(assets)],
                         [[1, 2, 3, 4, 5, 6], [7, 8, 9, 10, 11, 12], [13]])

    def test_only_the_familys_own_pictures_are_old(self):
        folder = temp_dir(self)
        for name in ("cars_1.png", "cars_12.png", "cars_new_1.png", "cars.png", "cars_1.jpg", "racecars_1.png", "notes.txt"):
            open(os.path.join(folder, name), "w").close()
        self.assertEqual(samples.old_pictures(folder, "cars"), ["cars_1.png", "cars_12.png"])

    def test_every_family_is_drawn_the_heaviest_first(self):
        found = contract.families()
        order = samples.heaviest_first(found)
        self.assertEqual(sorted(order), sorted(found))
        self.assertLess(order.index("trees"), order.index("vessels"))

    def test_a_family_that_fails_is_named_and_the_others_are_drawn(self):
        folder = temp_dir(self)
        blender = os.path.join(folder, "blender")       # it leaves a file named after its family, and fails for one
        with open(blender, "w") as f:
            f.write('#!/bin/sh\nfor last; do :; done\nshift $(($# - 2))\ntouch "$last/$1"\necho why\n[ "$1" != cars ]\n')
        os.chmod(blender, 0o755)
        told = io.StringIO()
        with mock.patch.dict(os.environ, BLENDER=blender), contextlib.redirect_stdout(told):
            self.assertEqual(samples.draw(["beds", "cars", "seats", "trees"], folder), ["cars"])
        self.assertEqual(sorted(os.listdir(folder)), ["beds", "blender", "cars", "seats", "trees"])
        self.assertEqual(told.getvalue(), "why\n")      # all that a failed one printed, nothing of the rest


if __name__ == "__main__":
    unittest.main()
