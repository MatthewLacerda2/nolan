"""Tests for tests/sweep.py, the seed sweep over processes. Run with plain Python:

    make test-pure T=tests/pure_sweep.py
"""
import os
import signal
import unittest
from concurrent.futures.process import BrokenProcessPool

from tests.sweep import sweep_problems


def _odd(run):
    return f"{run} is odd" if run % 2 else None


def _killed_at_twenty(run):
    if run == 20:
        os.kill(os.getpid(), signal.SIGKILL)


class SweepTests(unittest.TestCase):
    def test_problems_come_with_their_runs_in_order(self):
        self.assertEqual(sweep_problems(_odd, list(range(40))),
                         [(n, f"{n} is odd") for n in range(1, 40, 2)])

    def test_a_killed_worker_fails_the_sweep(self):
        with self.assertRaises(BrokenProcessPool):
            sweep_problems(_killed_at_twenty, list(range(100)))
