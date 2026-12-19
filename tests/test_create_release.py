#!/usr/bin/env python3
"""
NowPlaying :: CI Release Creator Test
scripts/create_release.py replaces `gh release create`, which 401'd with
the automatic workflow token. Covers the pure decision logic and the
workflow wiring; the network path is exercised by the real release run.
"""

import importlib.util
import json
import os
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _load_module():
    path = os.path.join(REPO, "scripts", "create_release.py")
    spec = importlib.util.spec_from_file_location("create_release", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


CR = _load_module()


class TestCreateRelease(unittest.TestCase):
    def test_prerelease_markers(self):
        self.assertTrue(CR.prerelease_for("0.3.1-alpha"))
        self.assertTrue(CR.prerelease_for("0.9.0-beta"))
        self.assertTrue(CR.prerelease_for("1.0.0-rc1"))
        self.assertFalse(CR.prerelease_for("1.0.0"))
        self.assertFalse(CR.prerelease_for("1.2.3"))

    def test_payload_shape(self):
        payload = json.loads(
            CR.build_payload("0.3.1-alpha", "v0.3.1-alpha", "notes"))
        self.assertEqual(payload["tag_name"], "v0.3.1-alpha")
        self.assertEqual(payload["name"], "v0.3.1-alpha")
        self.assertEqual(payload["body"], "notes")
        self.assertTrue(payload["prerelease"])

    def test_stable_tag_is_not_prerelease(self):
        payload = json.loads(
            CR.build_payload("1.0.0", "v1.0.0", "notes"))
        self.assertFalse(payload["prerelease"])

    def test_workflow_uses_rest_creator(self):
        path = os.path.join(REPO, ".github", "workflows", "release.yml")
        with open(path, "r", encoding="utf-8") as fh:
            lines = [ln for ln in fh.read().splitlines()
                     if not ln.strip().startswith("#")]
        workflow = "\n".join(lines)  # comments may mention gh for context
        self.assertNotIn("gh release create", workflow,
                         "gh release create 401s with the automatic token")
        self.assertIn("scripts/create_release.py", workflow)
        self.assertIn("GH_TOKEN", workflow)


if __name__ == "__main__":
    unittest.main()