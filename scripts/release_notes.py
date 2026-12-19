#!/usr/bin/env python3
"""
NowPlaying :: Release Notes Extractor
Author: iLPdev (Stack) | https://github.com/iLPdev/nowplaying
Extracts the CHANGELOG.md section for a version as GitHub release notes.
Usage: python3 scripts/release_notes.py <version>
Exits non-zero (loudly) when the section is missing — a release must never
ship notes that diverge from the Keep a Changelog ledger.
"""

import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHANGELOG = os.path.join(REPO, "CHANGELOG.md")


def extract(version):
    with open(CHANGELOG, "r", encoding="utf-8") as f:
        text = f.read()
    pattern = rf"^## \[{re.escape(version)}\][^\n]*\n(.*?)(?=^## \[|\Z)"
    m = re.search(pattern, text, re.M | re.S)
    if not m:
        sys.exit(
            f"ERROR: no CHANGELOG.md section for [{version}] — refusing to "
            f"ship release notes that diverge from the Keep a Changelog ledger"
        )
    return m.group(1).strip()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python3 scripts/release_notes.py <version>")
    print(extract(sys.argv[1]))