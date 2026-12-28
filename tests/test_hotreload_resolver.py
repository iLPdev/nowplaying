#!/usr/bin/env python3
"""
NowPlaying :: Hot-Reload Bind-IP Resolution Regression Tests

Guards scripts/hotreload.py resolve_tailscale_ip() (Greptile P2 +
CodeRabbit, PR #40):

  - a whitespace-only NP_HOTRELOAD_IP used to be truthy, so the resolver
    returned an empty address and hot reload built 'http://:8890/...' —
    the override must be stripped BEFORE the set-check;
  - the build server has no HTTP auth, so binding a routable non-Tailscale
    address must warn loudly (CodeRabbit architecture finding).
"""

import importlib.util
import io
import os
import sys
import unittest
from unittest import mock

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

_spec = importlib.util.spec_from_file_location(
    "np_hotreload", os.path.join(REPO, "scripts", "hotreload.py"))
hotreload = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(hotreload)


class TestResolveTailscaleIP(unittest.TestCase):

    def test_whitespace_only_override_falls_through_to_tailscale(self):
        fake = mock.Mock(returncode=0, stdout="100.98.1.2\n")
        with mock.patch.dict(os.environ, {"NP_HOTRELOAD_IP": "   "}), \
             mock.patch.object(hotreload.subprocess, "run", return_value=fake):
            self.assertEqual(hotreload.resolve_tailscale_ip(), "100.98.1.2")

    def test_whitespace_only_override_without_tailscale_fails_loudly(self):
        fake = mock.Mock(returncode=1, stdout="")
        with mock.patch.dict(os.environ, {"NP_HOTRELOAD_IP": " "}), \
             mock.patch.object(hotreload.subprocess, "run", return_value=fake):
            with self.assertRaises(SystemExit):
                hotreload.resolve_tailscale_ip()

    def test_override_is_stripped(self):
        with mock.patch.dict(os.environ, {"NP_HOTRELOAD_IP": " 100.64.0.5 "}):
            self.assertEqual(hotreload.resolve_tailscale_ip(), "100.64.0.5")

    def test_non_tailscale_override_warns(self):
        # CodeRabbit architecture finding, PR #40: the override can name any
        # bindable address and the server has no auth — binding a routable
        # non-Tailscale interface must be a visible, deliberate choice.
        err = io.StringIO()
        with mock.patch.dict(os.environ, {"NP_HOTRELOAD_IP": "192.168.1.50"}), \
             mock.patch.object(sys, "stderr", err):
            ip = hotreload.resolve_tailscale_ip()
        self.assertEqual(ip, "192.168.1.50")
        self.assertIn("Warning", err.getvalue())

    def test_cgnat_and_loopback_overrides_are_silent(self):
        for good in ("100.64.0.5", "127.0.0.1"):
            err = io.StringIO()
            with mock.patch.dict(os.environ, {"NP_HOTRELOAD_IP": good}), \
                 mock.patch.object(sys, "stderr", err):
                self.assertEqual(hotreload.resolve_tailscale_ip(), good)
            self.assertEqual(err.getvalue(), "")


if __name__ == "__main__":
    unittest.main()