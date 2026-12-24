"""The temp folder of a test: `temp_dir(self)`, for the tests that write files.

`make contract` fails a test file that makes one with `mkdtemp`, which leaves it behind.
"""
import tempfile
import unittest


def temp_dir(test: unittest.TestCase) -> str:
    """The path of a new, empty folder, removed with all in it when `test` ends, pass or fail."""
    folder = tempfile.TemporaryDirectory(prefix="nolan_")
    test.addCleanup(folder.cleanup)
    return folder.name
