"""Regression guards for Greptile review of Mudlet/mudlet-package-repository
PR #1026 (2026-12-25) — three non-blocking findings, all fixed in 0.3.4-alpha:

F1 -- Both `onDownloadError` handlers (01_lastfm.lua / 03_listenbrainz.lua)
ignored WHICH download failed: on builds using the downloadFile fallback,
another package's failed download landing mid-flight cancelled a pending
NowPlaying announcement. Fix: accept the event args and gate on the
download destination (NP.http.dest) before resolving, exactly as
onDownloadDone already does.

F2 -- 00_init.lua wrapped the profile-wide global `send` to work around the
Mudlet 5.x one-argument regression. That changed unrelated scripts' calls
and left the replacement installed after NowPlaying was removed. Fix: no
global wrapper; the single send site in NP.dispatch passes showOnScreen
explicitly (send(cmd, false)).

F3 -- config.lua pointed the icon at `nowplaying/resources/icon.png`, but
both the repository's reindexer and Mudlet's own package layout read icons
from `.mudlet/Icon/<name>` with a bare filename in config (verified against
Mudlet's own echo package and Chatter). The published listing got no icon.
Fix: archive ships `.mudlet/Icon/nowplaying.png`; config icon = nowplaying.png.
"""

import json
import os
import re
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(REPO, "src")


def _read(path):
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def _lua_function(src, name):
    """Return the body of top-level Lua function `name`; fail if absent."""
    m = re.search(r"function " + re.escape(name) + r"\(.*?\nend\b", src, re.DOTALL)
    if m is None:
        raise AssertionError(f"function {name} not found in source")
    return m.group(0)


class TestDownloadErrorDestGate(unittest.TestCase):
    """F1: a foreign package's failed download must never cancel our
    announcement; the handler must verify the event's destination first."""

    HANDLERS = (
        ("01_lastfm.lua", "NP.lastfm.onDownloadError"),
        ("03_listenbrainz.lua", "NP.listenbrainz.onDownloadError"),
    )

    def test_handlers_accept_event_args(self):
        for mod, fn in self.HANDLERS:
            src = _read(os.path.join(SRC, "scripts", mod))
            m = re.search(r"function " + re.escape(fn) + r"\((.*?)\)", src)
            self.assertIsNotNone(m, f"{mod}:{fn} not found")
            self.assertEqual(m.group(1).strip(), "...",
                             f"{mod}:{fn} must accept varargs so it can "
                             "inspect the event's destination (Greptile F1)")

    def test_handlers_gate_on_dest_before_resolving(self):
        for mod, fn in self.HANDLERS:
            src = _read(os.path.join(SRC, "scripts", mod))
            body = _lua_function(src, fn)
            self.assertIn("NP.http.dest", body,
                          f"{mod}:{fn} must match the event against the "
                          "download destination (Greptile F1)")
            self.assertIn("stringsOnly", body,
                          f"{mod}:{fn} must parse event args defensively "
                          "(arg positions vary by Mudlet version)")
            self.assertLess(body.index("NP.http.dest"),
                            body.index("resolve("),
                            f"{mod}:{fn} must gate BEFORE resolving — a "
                            "foreign download failure must not cancel the "
                            "announcement")

    def test_sibling_download_done_handlers_still_gate(self):
        # Sister-path check: the fix must not regress onDownloadDone.
        for mod, fn in (("01_lastfm.lua", "NP.lastfm.onDownloadDone"),
                        ("03_listenbrainz.lua", "NP.listenbrainz.onDownloadDone")):
            src = _read(os.path.join(SRC, "scripts", mod))
            body = _lua_function(src, fn)
            self.assertIn("NP.http.dest", body,
                          f"{mod}:{fn} lost its destination gate")


class TestSendShimRemoved(unittest.TestCase):
    """F2: no profile-wide send() wrapper; the explicit two-arg form at the
    single call site replaces it (Mudlet 5.x send regression)."""

    def test_init_no_longer_wraps_global_send(self):
        init = _read(os.path.join(SRC, "scripts", "00_init.lua"))
        self.assertNotRegex(init, r"send\s*=\s*function",
                            "00_init.lua must not replace the global send "
                            "(Greptile F2: it changes unrelated scripts and "
                            "survives package removal)")
        self.assertNotIn("NP._sendCompat", init,
                         "the _sendCompat shim must be gone entirely")

    def test_dispatch_passes_showonscreen_explicitly(self):
        src = _read(os.path.join(SRC, "scripts", "02_announce.lua"))
        body = _lua_function(src, "NP.dispatch")
        self.assertRegex(body, r'send\(ch \.\. " " \.\. line,\s*false\)',
                         "NP.dispatch must pass showOnScreen=false "
                         "explicitly (Mudlet 5.x throws when the second "
                         "argument is omitted)")

    def test_all_src_send_calls_pass_two_args(self):
        # Repo-wide invariant: every send() call in src passes the second
        # argument explicitly — no one-arg sends anywhere (they throw on
        # Mudlet 5.x now that the boot shim is gone).
        for root, _dirs, files in os.walk(SRC):
            for fname in files:
                if not fname.endswith(".lua"):
                    continue
                path = os.path.join(root, fname)
                for lineno, line in enumerate(_read(path).splitlines(), 1):
                    if line.lstrip().startswith("--"):
                        continue  # comments may discuss send()
                    for m in re.finditer(r"\bsend\(", line):
                        rest = line[m.end():]
                        self.assertRegex(
                            line, r"\bsend\([^)]*,\s*(false|true)\)",
                            f"{path}:{lineno} — one-arg send() throws on "
                            f"Mudlet 5.x; pass showOnScreen explicitly")


class TestIconConvention(unittest.TestCase):
    """F3: icon ships at .mudlet/Icon/<name>.png with a bare-filename
    config value — the layout Mudlet's own packages and the repository
    reindexer both use."""

    def test_mfile_icon_is_bare_filename(self):
        mfile = json.loads(_read(os.path.join(REPO, "mfile")))
        self.assertEqual(mfile["icon"], "nowplaying.png",
                         "mfile icon must be the bare filename under "
                         ".mudlet/Icon/ (Greptile F3)")

    def test_icon_source_asset_exists(self):
        # The source asset name matches the archive path and the mfile
        # icon field: .mudlet/Icon/nowplaying.png (Greptile F3).
        self.assertTrue(
            os.path.isfile(os.path.join(SRC, "resources", "nowplaying.png")),
            "src/resources/nowplaying.png must exist as the icon source asset")

    def test_archive_ships_icon_under_mudlet_icon_dir(self):
        import subprocess
        import sys
        import zipfile
        proc = subprocess.run(
            [sys.executable, os.path.join(REPO, "build.py")],
            capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        with zipfile.ZipFile(os.path.join(REPO, "build", "nowplaying.mpackage")) as zf:
            names = zf.namelist()
            self.assertIn(".mudlet/Icon/nowplaying.png", names,
                          "archive must ship the icon at .mudlet/Icon/"
                          "nowplaying.png (the path reindex.lua and Mudlet "
                          "read — Greptile F3)")
            config = zf.read("config.lua").decode("utf-8")
            self.assertIn("icon = [[nowplaying.png]]", config,
                          "config.lua icon must match the .mudlet/Icon/ "
                          "filename")


if __name__ == "__main__":
    unittest.main()