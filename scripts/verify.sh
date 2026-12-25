#!/usr/bin/env bash
# =============================================================================
# NowPlaying :: Automated Verification Gate
# Author: iLPdev (Stack) | https://github.com/iLPdev/nowplaying
# Single-command verification runner: tests + package build validation
# =============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(dirname "$SCRIPT_DIR")"

echo "==> [NP GATE] Step 1: Running Automated Test Suite..."
TEST_LOG="$(mktemp)"
python3 -m unittest discover -s "$REPO_ROOT/tests" -p "test_*.py" -v 2>&1 | tee "$TEST_LOG"
if grep -qE "skipped=[1-9]" "$TEST_LOG"; then
    echo "ERROR: Test suite silently skipped tests — silent skips are forbidden (a missing dependency once hid 17 NFS mapper tests behind a green gate)." >&2
    echo "       Declare test dependencies in requirements-dev.txt, install them, and re-run." >&2
    rm -f "$TEST_LOG"
    exit 1
fi
rm -f "$TEST_LOG"

echo "==> [NP GATE] Step 2: Compiling .mpackage archive..."
python3 "$REPO_ROOT/build.py"

echo "==> [NP GATE] Step 3: Verifying package archive structure..."
MPACKAGE="$REPO_ROOT/build/nowplaying.mpackage"
if [ ! -f "$MPACKAGE" ]; then
    echo "ERROR: Package archive $MPACKAGE was not created."
    exit 1
fi

unzip -l "$MPACKAGE" | grep -q "config.lua" || (echo "ERROR: Missing config.lua in package" && exit 1)
unzip -l "$MPACKAGE" | grep -q "nowplaying.xml" || (echo "ERROR: Missing nowplaying.xml in package" && exit 1)
unzip -l "$MPACKAGE" | grep -q ".mudlet/Icon/nowplaying.png" || (echo "ERROR: Missing package icon (.mudlet/Icon/nowplaying.png) in archive" && exit 1)

if command -v luacheck >/dev/null 2>&1; then
    echo "==> [NP GATE] Step 4: Lua style gate (luacheck)..."
    (cd "$REPO_ROOT" && luacheck src/)
else
    echo "==> [NP GATE] Step 4: luacheck not installed — skipped."
fi

echo "==> [NP GATE] ALL CHECKS PASSED (GREEN)"