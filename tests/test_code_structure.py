#!/usr/bin/env python3
"""
NowPlaying :: Code Structure Integrity Tests

Enforces docs/CODE_STRUCTURE.md (the per-file organization standard shared
with nfs and future Mudlet packages) at gate time:

  1. Header banner — two `-- ===` rule lines with the `-- NowPlaying` title
     BETWEEN them, within the first 10 lines of every script.
  2. Author line — within the first 40 lines.
  3. Idempotency guard — the package-root guard (`NP = NP or {}`) must be
     the FIRST code line of every script (comments and blank lines skipped;
     a guard buried after code or inside a comment does not count), and a
     module writing into a sub-namespace (`NP.<mod>.<field>`) must guard
     `NP.<mod>` before its first such write.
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

# Trailing whitespace is allowed on rule lines (CodeRabbit, PR #38):
# '-- ==== ' is still a compliant closing rule.
RULE_RE = re.compile(r"^-- =+\s*$")
TITLE_RE = re.compile(r"^-- NowPlaying\b")
AUTHOR_RE = re.compile(r"^-- Author:")
ROOT_GUARD_RE = re.compile(r"^NP = NP or \{\}\s*$")
# Prefix form: 'NP.http = NP.http or { inflight = false }' (00_init.lua) is
# a valid guard even when it seeds extra fields.
SUB_GUARD_RE = re.compile(r"^NP\.(\w+) = NP\.\1 or \{")
SUB_WRITE_RE = re.compile(r"^NP\.(\w+)\.")


def _read(path):
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def _lua_files():
    return sorted(
        f for f in os.listdir(SCRIPTS)
        if f.endswith(".lua")
    )


def _code_lines(lines):
    """Yield (lineno, line) for executable code lines, skipping Lua line
    comments (`-- ...`), block comments (`--[[ ... ]]`), and blank lines
    (Greptile P2, PR #38: text-presence checks passed a guard hidden in a
    comment or after the first namespace access)."""
    in_block = False
    for i, line in enumerate(lines):
        stripped = line.strip()
        if in_block:
            if "]]" in stripped:
                in_block = False
            continue
        if not stripped:
            continue
        if stripped.startswith("--[["):
            if "]]" not in stripped[4:]:
                in_block = True
            continue
        if stripped.startswith("--"):
            continue
        yield i, stripped


class TestCodeStructure(unittest.TestCase):

    def test_every_script_has_header_banner(self):
        """Rules 1+2: rule lines with the title BETWEEN them, Author in head."""
        for name in _lua_files():
            with self.subTest(script=name):
                lines = _read(os.path.join(SCRIPTS, name)).splitlines()
                head = lines[:40]
                rule_idx = [i for i, l in enumerate(lines[:10]) if RULE_RE.match(l)]
                self.assertGreaterEqual(
                    len(rule_idx), 2,
                    f"{name}: needs two '-- ===' banner rule lines in first 10 lines")
                # CodeRabbit (PR #38): the title must fall between the first
                # and last rule lines, not merely anywhere in the head.
                title_idx = [i for i, l in enumerate(lines[:10]) if TITLE_RE.match(l)]
                self.assertTrue(
                    title_idx,
                    f"{name}: needs a '-- NowPlaying ...' title line in first 10 lines")
                self.assertTrue(
                    any(rule_idx[0] < t < rule_idx[-1] for t in title_idx),
                    f"{name}: title line must sit BETWEEN the banner rule lines")
                self.assertTrue(
                    any(AUTHOR_RE.match(l) for l in head),
                    f"{name}: needs a '-- Author:' line in first 40 lines")

    def test_every_script_opens_with_root_guard(self):
        """Rule 3: `NP = NP or {}` as the FIRST code line (Greptile P2 +
        CodeRabbit, PR #38 — a guard anywhere in the file, or inside a
        comment, passed the old text-presence check)."""
        for name in _lua_files():
            with self.subTest(script=name):
                lines = _read(os.path.join(SCRIPTS, name)).splitlines()
                code = list(_code_lines(lines))
                self.assertTrue(
                    code, f"{name}: no code lines at all")
                self.assertRegex(
                    code[0][1],
                    r"^NP = NP or \{\}",
                    f"{name}: first code line must be the 'NP = NP or {{}}' "
                    f"root guard (see docs/CODE_STRUCTURE.md rule 3); got "
                    f"{code[0][1]!r}")

    def test_sub_namespace_guard_precedes_first_write(self):
        """Rule 3 (sub-namespace half): a write to `NP.<mod>.<field>` must be
        covered by a guard — locally before the write, or inherited from an
        earlier-loaded file per the numbered load order (CodeRabbit, PR #38:
        the owned-guard half was unenforced; Greptile/CodeRabbit PR #40:
        shared namespaces like NP.http are owned by 00_init.lua)."""
        guarded_by_earlier_files = set()
        for name in _lua_files():
            with self.subTest(script=name):
                lines = _read(os.path.join(SCRIPTS, name)).splitlines()
                code = list(_code_lines(lines))
                local_guard_at = {}
                for lineno, c in code:
                    sub = SUB_GUARD_RE.match(c)
                    if sub:
                        local_guard_at.setdefault(sub.group(1), lineno)
                for lineno, c in code:
                    write = SUB_WRITE_RE.match(c)
                    if not write:
                        continue
                    mod = write.group(1)
                    gline = local_guard_at.get(mod)
                    covered = (mod in guarded_by_earlier_files
                               or (gline is not None and gline < lineno))
                    self.assertTrue(
                        covered,
                        f"{name}: writes NP.{mod}.<field> at line {lineno + 1} "
                        f"with no 'NP.{mod} = NP.{mod} or {{ ... }}' guard "
                        f"before it, locally or in an earlier-loaded file "
                        f"(docs/CODE_STRUCTURE.md rule 3)")
                guarded_by_earlier_files.update(local_guard_at)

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