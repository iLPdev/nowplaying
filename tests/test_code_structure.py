#!/usr/bin/env python3
"""
NowPlaying :: Code Structure Integrity Tests

Enforces docs/CODE_STRUCTURE.md (the per-file organization standard shared
with nfs and future Mudlet packages) at gate time:

  1. Header banner — two `-- ===` rule lines and a `-- NowPlaying` title
     within the first 10 lines of every script.
  2. Author line — within the first 40 lines.
  3. Idempotency guard — `NP = NP or {}` present in every script.
  4. Manifest completeness — every src/scripts/*.lua registered in
     scripts.json, and no manifest entry without a file.

A new module missing any of these fails ./scripts/verify.sh.
"""

import json
import os
import re
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(REPO, "src", "scripts")

RULE_RE = re.compile(r"^-- =+$")
TITLE_RE = re.compile(r"^-- NowPlaying\b")
AUTHOR_RE = re.compile(r"^-- Author:")
GUARD_RE = re.compile(r"^NP = NP or \{\}", re.MULTILINE)


def _read(path):
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def _lua_files():
    return sorted(
        f for f in os.listdir(SCRIPTS)
        if f.endswith(".lua")
    )


class TestCodeStructure(unittest.TestCase):

    def test_every_script_has_header_banner(self):
        """Rules 1+2: rule lines, NowPlaying title, and Author within head of file."""
        for name in _lua_files():
            with self.subTest(script=name):
                lines = _read(os.path.join(SCRIPTS, name)).splitlines()
                head = lines[:40]
                rule_lines = [l for l in lines[:10] if RULE_RE.match(l)]
                self.assertGreaterEqual(
                    len(rule_lines), 2,
                    f"{name}: needs two '-- ===' banner rule lines in first 10 lines")
                self.assertTrue(
                    any(TITLE_RE.match(l) for l in lines[:10]),
                    f"{name}: needs a '-- NowPlaying ...' title line in first 10 lines")
                self.assertTrue(
                    any(AUTHOR_RE.match(l) for l in head),
                    f"{name}: needs a '-- Author:' line in first 40 lines")

    def test_every_script_has_idempotency_guard(self):
        """Rule 3: `NP = NP or {}` — hot-reload / load-order safety."""
        for name in _lua_files():
            with self.subTest(script=name):
                text = _read(os.path.join(SCRIPTS, name))
                self.assertTrue(
                    GUARD_RE.search(text),
                    f"{name}: missing 'NP = NP or {{}}' idempotency guard "
                    f"(see docs/CODE_STRUCTURE.md rule 3)")

    def test_scripts_json_registers_every_file(self):
        """Rule 8: manifest completeness, both directions."""
        manifest = json.loads(_read(os.path.join(SCRIPTS, "scripts.json")))
        registered = {entry["name"] for entry in manifest}
        on_disk = {f[:-4] for f in _lua_files()}
        self.assertEqual(
            registered, on_disk,
            f"scripts.json drift: registered-only={registered - on_disk}, "
            f"unregistered={on_disk - registered}")


if __name__ == "__main__":
    unittest.main()