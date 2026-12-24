#!/usr/bin/env python3
"""
NowPlaying :: ListenBrainz HTTP Error Surface Tests

Live-verified on Mudlet 5.1.2 (2026-12-24, beta walk): a request for an
unknown user arrives via sysGetHttpError WITHOUT the 404 JSON body (5.x
drops 4xx bodies on both getHTTP and downloadFile, so the JSON error
branch in resolve() never fires), and Mudlet passes the event name itself
as a handler argument. The bodyless error path must never echo the event
name or the request URL, and an HTTP 404 must surface the actionable
unknown-user hint. Mirrors tests/test_lastfm_error_surface.py — the same
defect class was fixed in the Last.fm module first.
"""

import os
import re
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(REPO, "src")


def _read(path):
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


class TestListenbrainzHttpErrorSurface(unittest.TestCase):
    def test_http_error_scan_skips_event_name_and_redacts_url(self):
        src = _read(os.path.join(SRC, "scripts", "03_listenbrainz.lua"))
        # Mudlet 5.x passes the event name as an argument — it must never
        # surface as the error message (it did, live: "ListenBrainz request
        # failed: sysGetHttpError").
        self.assertIn('s ~= "sysGetHttpError"', src,
                      "event-name skip missing in HTTP error scan")
        # The request URL embeds the username; any echoed message must
        # redact it before reaching the MUD transcript (same contract as
        # the Last.fm module).
        self.assertIn('gsub("https?://', src,
                      "URL redaction missing in HTTP error path")

    def test_http_404_branch_surfaces_unknown_user_hint(self):
        src = _read(os.path.join(SRC, "scripts", "03_listenbrainz.lua"))
        m = re.search(r"status == 404", src)
        self.assertIsNotNone(m, "HTTP 404 branch missing in onHttpError")
        if m:
            window = src[m.start():m.start() + 400]
            self.assertIn("NP.settings.user", window,
                          "404 branch must name the configured user")
            self.assertIn("!npconfig set user", window,
                          "404 branch must offer the username-check hint")


if __name__ == "__main__":
    unittest.main()