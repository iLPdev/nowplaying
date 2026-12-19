#!/usr/bin/env python3
"""
NowPlaying :: Last.fm HTTP Error Surface Tests

Live-verified on Mudlet 5.1.2 (2026-12-19): Last.fm API errors arrive as
HTTP 403 + a JSON body ({"error":10,"message":"Invalid API key ..."}), but
BOTH getHTTP and downloadFile deliver 4xx via sysGetHttpError/
sysDownloadError WITHOUT the response body, and Mudlet passes the event
name itself as the first handler argument. The bodyless error path must
never echo the event name or the request URL (which embeds the API key),
and must surface an actionable message that offers the free ListenBrainz
path (source-neutral identity invariant).
"""

import os
import re
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(REPO, "src")


def _read(path):
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


class TestLastfmHttpErrorSurface(unittest.TestCase):
    def test_http_error_scan_skips_event_name_and_redacts_url(self):
        src = _read(os.path.join(SRC, "scripts", "01_lastfm.lua"))
        # Mudlet 5.x passes the event name as an argument — it must never
        # surface as the error message (it did, live: "Last.fm request
        # failed: sysGetHttpError").
        self.assertIn('s ~= "sysGetHttpError"', src,
                      "event-name skip missing in HTTP error scan")
        # Request URLs embed the API key; any echoed message must redact
        # them before they reach the MUD transcript.
        self.assertIn('gsub("https?://', src,
                      "URL redaction missing in HTTP error path "
                      "(request URLs embed the API key)")

    def test_http_401_403_branch_offers_free_path(self):
        src = _read(os.path.join(SRC, "scripts", "01_lastfm.lua"))
        m = re.search(r"status == 401 or status == 403", src)
        self.assertIsNotNone(m,
                             "HTTP 401/403 branch missing in onHttpError")
        if m:
            window = src[m.start():m.start() + 500]
            self.assertIn("!npconfig set source listenbrainz", window,
                          "403 branch must offer the free ListenBrainz path "
                          "(source-neutral identity invariant)")


if __name__ == "__main__":
    unittest.main()