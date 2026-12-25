#!/usr/bin/env python3
"""Tests of api_ends.py: `python3 -I scripts/test_api_ends.py`."""

import datetime
import importlib.util
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("api_ends", HERE / "api_ends.py")
api_ends = importlib.util.module_from_spec(spec)
spec.loader.exec_module(api_ends)

END = datetime.date(2027, 10, 16)


class ApiEnds(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.write("API version ends: 2027-10-16")

    def write(self, line):
        readme = self.root / "items" / "README.md"
        readme.parent.mkdir(exist_ok=True)
        readme.write_text(f"# items\n\nText.\n\n{line}\n", encoding="utf-8")

    def found(self, days_left):
        return api_ends.problems(self.root, END - datetime.timedelta(days=days_left))

    def test_before_the_limit_passes(self):
        self.assertEqual(self.found(91), [])
        self.assertEqual(self.found(400), [])

    def test_from_the_limit_on_fails(self):
        for days_left in (90, 30, 0, -1, -400):
            with self.subTest(days_left=days_left):
                problems = self.found(days_left)
                self.assertEqual(len(problems), 1)
                self.assertIn("items: its API version ends on 2027-10-16", problems[0])

    def test_a_line_written_another_way_fails(self):
        for line in (
            "API version ends: soon",
            "API version ends: 2027-02-30",
            "api version ends: 2027-10-16",
            "- API version ends: 2027-10-16",
            "API version ends 2027-10-16",
        ):
            with self.subTest(line=line):
                self.write(line)
                problems = self.found(400)
                self.assertEqual(len(problems), 1)
                self.assertIn("write `API version ends: YYYY-MM-DD`", problems[0])

    def test_a_readme_without_the_line_passes(self):
        self.write("Nothing ends.")
        self.assertEqual(self.found(0), [])

    def test_the_lines_of_this_repository_are_dates(self):
        # Long before any of them, so that this test does not start to fail with time.
        self.assertEqual(api_ends.problems(HERE.parent, datetime.date(2000, 1, 1)), [])


if __name__ == "__main__":
    unittest.main()
