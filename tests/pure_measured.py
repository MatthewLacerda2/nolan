"""What tests/measured.py must flag and what it must pass. Run with plain Python:

    make test-pure T=tests/pure_measured.py
"""
import unittest

from tests.measured import span_problem


class SpanTests(unittest.TestCase):
    SPANS = {"wheel / height": (0.38, 0.52), "height / width": (0.73, 0.91)}

    def test_ratios_inside_their_spans_pass(self):
        for wheel, height in ((0.45, 0.8), (0.38, 0.91)):
            found = {"wheel / height": wheel, "height / width": height, "judged by eye": 9.0}
            self.assertIsNone(span_problem(self.SPANS, found))

    def test_a_ratio_outside_its_span_is_named(self):
        for wheel in (0.37, 0.53):
            found = {"wheel / height": wheel, "height / width": 0.8}
            self.assertIn("wheel / height", str(span_problem(self.SPANS, found)))

    def test_a_span_that_nothing_answers_is_flagged(self):
        self.assertIn("height / width", str(span_problem(self.SPANS, {"wheel / height": 0.45})))


if __name__ == "__main__":
    unittest.main()
