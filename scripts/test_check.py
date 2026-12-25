#!/usr/bin/env python3
"""Tests of check.py: `python3 -I scripts/test_check.py`."""

import hashlib
import importlib.util
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("check", HERE / "check.py")
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)

MANIFEST = """\
api_version: clyote/v1
kind: manifest
id: items
version: 0.1.0
base_url: https://api.example.com/
"""


def write(root, manifest=MANIFEST):
    """A repository with one version of one id, its index matching the bytes."""
    path = root / "items" / "0.1.0" / "manifest.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(manifest, encoding="utf-8")
    entry = {
        "version": "0.1.0",
        "min_clyote": "0.1.0",
        "date": "2026-12-22",
        "files": [
            {
                "path": "items/0.1.0/manifest.yaml",
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            }
        ],
    }
    index = {"schema_version": 1, "sources": {"items": {"versions": [entry]}}}
    (root / "index.json").write_text(json.dumps(index, indent=2) + "\n", encoding="utf-8")
    return path


class Checks(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.manifest = write(self.root)

    def assert_problem(self, text, problems):
        self.assertTrue(any(text in problem for problem in problems), problems)

    def test_this_repository_passes(self):
        self.assertEqual(check.tree_problems(HERE.parent), [])

    def test_a_good_tree_passes(self):
        self.assertEqual(check.tree_problems(self.root), [])

    def test_stability_is_a_known_word_and_may_change(self):
        self.commit()
        path = self.root / "index.json"
        index = json.loads(path.read_text(encoding="utf-8"))
        for word, faults in (("experimental", 0), ("stable", 0), ("experimentl", 1)):
            index["sources"]["items"]["stability"] = word
            path.write_text(json.dumps(index), encoding="utf-8")
            with self.subTest(word=word):
                self.assertEqual(len(check.tree_problems(self.root)), faults)
                self.assertEqual(check.base_problems(self.root, "HEAD"), [])

    def test_changed_bytes_fail_the_sha256(self):
        self.manifest.write_text(MANIFEST + "# more\n", encoding="utf-8")
        self.assert_problem("sha256", check.tree_problems(self.root))

    def test_an_unlisted_file_fails(self):
        (self.manifest.parent / "extra.txt").write_text("x", encoding="utf-8")
        self.assert_problem("extra.txt: not listed", check.tree_problems(self.root))
        (self.root / "other").mkdir()
        self.assert_problem("other: not listed", check.tree_problems(self.root))

    def test_the_manifest_names_its_folders(self):
        write(self.root, MANIFEST.replace("version: 0.1.0", "version: 0.2.0"))
        self.assert_problem("`version` must be `0.1.0`", check.tree_problems(self.root))

    def test_flow_collections_are_found(self):
        for yaml in (
            "a: {b: 1}\n",
            "a: [b]\n",
            "- [a]\n",
            "- - [a]\n",
            "a:\n  [b]\n",
            '"a": [b]\n',
            "a: &x [b]\n",
            "a: |\n  text\nb: [c]\n",
        ):
            with self.subTest(yaml=yaml):
                self.assertEqual(len(check.flow_lines(yaml)), 1)

    def test_a_new_version_with_a_flow_collection_fails(self):
        write(self.root, MANIFEST + "streams: [a]\n")
        self.assert_problem("flow collection", check.tree_problems(self.root))

    def test_braces_inside_scalars_and_empty_collections_pass(self):
        yaml = (
            'a: "{{ config.a }}"\n'
            "b: 'it''s [x]'\n"
            "c: see {x} and [y]\n"
            "d: []\n"
            "e: {}\n"
            "f: |\n  [a]\n\n  {b}\n"
            "g:\n  - h: >-\n      [a]\n"
            "i: 'one\n  [two]'\n"
            "# j: [k]\n"
        )
        self.assertEqual(check.flow_lines(yaml), [])

    def commit(self):
        for arguments in (
            ["init", "--quiet"],
            ["add", "-A"],
            ["-c", "user.name=test", "-c", "user.email=test@example.com",
             "-c", "commit.gpgsign=false", "commit", "--quiet", "-m", "base"],
        ):
            subprocess.run(["git", "-C", str(self.root), *arguments], check=True)

    def test_a_published_version_does_not_change(self):
        self.commit()
        self.assertEqual(check.base_problems(self.root, "HEAD"), [])
        write(self.root, MANIFEST + "# more\n")
        problems = check.base_problems(self.root, "HEAD")
        self.assert_problem("index entry was changed", problems)
        self.assert_problem("changed or removed", problems)

    def test_an_unknown_base_fails_and_a_first_push_has_none(self):
        self.commit()
        self.assert_problem("not a commit", check.base_problems(self.root, "no-such-ref"))
        self.assertEqual(check.base_problems(self.root, "0" * 40), [])


if __name__ == "__main__":
    unittest.main()
