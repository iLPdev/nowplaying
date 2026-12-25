"""Regression guard: cross-package HTTP response matching + identity cache.

Greptile review of Mudlet/mudlet-package-repository PR #1025 (2026-12-25)
flagged two defects, both verified against source:

P1 -- the getHTTP handlers (01_lastfm.lua / 03_listenbrainz.lua) gate on
NP.http.owner but never match the event against the requested URL. If
another package's HTTP response lands while NowPlaying is inflight, the
handler consumes that reply, clears NP.http.inflight, and the announcement
dies; NowPlaying's own response then arrives to a cleared gate and is
ignored.

P2 -- NP.configCli mutates settings on set/unset/reset but never clears
NP.current. The announce path serves the cache for up to 120s
(02_announce.lua), so `!npconfig set user <other>` followed by `!np`
announces the PREVIOUS account's track.

Fixes: record the request URL (NP.http.url) and gate sysGetHttpDone /
sysGetHttpError on it (defensively -- event arg positions vary by Mudlet
version); add NP.invalidateIdentityCache(), called from the user/source
set/unset/reset branches, to drop the cache and any in-flight fetch.
"""

import os
import re
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(REPO, "src")


def _read(path):
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def _lua_function(src, name):
    """Return the body of top-level Lua function `name`; fail if absent.

    Anchors on a column-0 `end` (nested `end`s are always indented in this
    repo's style); `\\nend\\b` so a function at EOF without a trailing
    newline still extracts.
    """
    m = re.search(r"function " + re.escape(name) + r"\(.*?\nend\b", src, re.DOTALL)
    if m is None:
        raise AssertionError(f"function {name} not found in source")
    return m.group(0)


class TestHttpUrlMatching(unittest.TestCase):
    """P1: getHTTP handlers must match events against the request URL."""

    def test_lastfm_fetch_records_request_url(self):
        src = _read(os.path.join(SRC, "scripts", "01_lastfm.lua"))
        body = _lua_function(src, "NP.lastfm.fetch")
        self.assertIn("NP.http.url =", body,
                      "fetch must record the request URL so handlers can "
                      "match events against it (Greptile P1, PR #1025)")

    def test_listenbrainz_dispatch_records_request_url(self):
        src = _read(os.path.join(SRC, "scripts", "03_listenbrainz.lua"))
        body = _lua_function(src, "NP.listenbrainz.dispatch")
        self.assertIn("NP.http.url =", body,
                      "dispatch must record the request URL (Greptile P1)")

    def test_matcher_exists_and_falls_back_without_url_args(self):
        for mod in ("01_lastfm.lua", "03_listenbrainz.lua"):
            src = _read(os.path.join(SRC, "scripts", mod))
            self.assertIn("local function matchesRequestUrl", src,
                          f"{mod}: URL matcher missing")
            m = re.search(r"local function matchesRequestUrl\(.*?\nend\b",
                          src, re.DOTALL)
            self.assertIsNotNone(m, f"{mod}: matcher body not found")
            body = m.group(0)
            self.assertIn("NP.http.url", body,
                          f"{mod}: matcher must read the recorded URL")
            self.assertIn("return true", body,
                          f"{mod}: matcher must accept URL-less events "
                          "(arg positions vary by Mudlet version)")
            self.assertIn("return false", body,
                          f"{mod}: matcher must reject foreign URL events")

    def test_http_done_handlers_gate_on_url_match(self):
        for mod, fn in (("01_lastfm.lua", "NP.lastfm.onHttpDone"),
                        ("03_listenbrainz.lua", "NP.listenbrainz.onHttpDone")):
            src = _read(os.path.join(SRC, "scripts", mod))
            body = _lua_function(src, fn)
            self.assertIn("matchesRequestUrl", body,
                          f"{mod}:{fn} must gate on the request URL "
                          "(another package's reply must not cancel the "
                          "announcement)")
            self.assertLess(body.index("matchesRequestUrl"),
                            body.index("resolve("),
                            f"{mod}:{fn} must gate BEFORE resolving")

    def test_http_error_handlers_gate_on_url_match(self):
        for mod, fn in (("01_lastfm.lua", "NP.lastfm.onHttpError"),
                        ("03_listenbrainz.lua", "NP.listenbrainz.onHttpError")):
            src = _read(os.path.join(SRC, "scripts", mod))
            body = _lua_function(src, fn)
            self.assertIn("matchesRequestUrl", body,
                          f"{mod}:{fn} must gate on the request URL "
                          "(a foreign error event must not cancel the "
                          "announcement)")


class TestIdentityCacheInvalidation(unittest.TestCase):
    """P2: user/source changes must drop the cached track + inflight fetch."""

    def test_invalidate_helper_clears_cache_and_inflight(self):
        src = _read(os.path.join(SRC, "scripts", "00_init.lua"))
        body = _lua_function(src, "NP.invalidateIdentityCache")
        self.assertIn("NP.current = nil", body,
                      "identity change must clear the cached track")
        self.assertIn("NP.http.inflight = false", body,
                      "identity change must discard the in-flight fetch so "
                      "the old response cannot repopulate the cache")

    def test_config_cli_invalidates_on_user_source_change(self):
        src = _read(os.path.join(SRC, "scripts", "02_announce.lua"))
        body = _lua_function(src, "NP.configCli")
        self.assertGreaterEqual(
            body.count("NP.invalidateIdentityCache()"), 3,
            "set, unset and reset must all invalidate the identity cache "
            "(a stale track within the 120s window = Greptile P2)")


if __name__ == "__main__":
    unittest.main()