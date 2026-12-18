#!/usr/bin/env python3
"""
NowPlaying :: Release Notes Convention Test
CHANGELOG.md must exist, follow Keep a Changelog, and carry the current
mfile version (Zero-Lag Rule: docs ship with every version bump).
"""

import json
import os
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestReleaseNotes(unittest.TestCase):
    def setUp(self):
        with open(os.path.join(REPO, "mfile"), "r", encoding="utf-8") as f:
            self.mfile = json.load(f)
        changelog_path = os.path.join(REPO, "CHANGELOG.md")
        self.assertTrue(os.path.isfile(changelog_path), "CHANGELOG.md missing")
        with open(changelog_path, "r", encoding="utf-8") as f:
            self.changelog = f.read()

    def test_changelog_names_convention(self):
        self.assertIn("Keep a Changelog", self.changelog,
                      "CHANGELOG.md must name the Keep a Changelog convention")
        self.assertIn("Semantic Versioning", self.changelog)

    def test_current_version_in_changelog(self):
        self.assertIn(self.mfile["version"], self.changelog,
                      f"current version {self.mfile['version']} not in CHANGELOG.md")


if __name__ == "__main__":
    unittest.main()