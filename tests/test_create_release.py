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
        # dispatch fallback must pass the tag through to the script
        self.assertIn("workflow_dispatch", workflow)
        self.assertIn("RELEASE_TAG", workflow)


class TestTagVersionResolution(unittest.TestCase):
    """RELEASE_TAG (dispatch input) wins; tag-push runs use the ref name."""

    def _with_env(self, env, fn):
        keys = ("RELEASE_TAG", "GITHUB_REF_NAME")
        old = {k: os.environ.get(k) for k in keys}
        for k, v in env.items():
            os.environ[k] = v
        try:
            return fn()
        finally:
            for k, v in old.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v

    def test_dispatch_tag_wins_and_strips_v(self):
        tag, version = self._with_env(
            {"RELEASE_TAG": "v1.2.3-beta", "GITHUB_REF_NAME": "main"},
            CR.resolve_tag_version)
        self.assertEqual((tag, version), ("v1.2.3-beta", "1.2.3-beta"))

    def test_ref_name_fallback_without_dispatch(self):
        tag, version = self._with_env(
            {"RELEASE_TAG": "", "GITHUB_REF_NAME": "v9.9.9"},
            CR.resolve_tag_version)
        self.assertEqual((tag, version), ("v9.9.9", "9.9.9"))

    def test_missing_tag_exits(self):
        with self.assertRaises(SystemExit):
            self._with_env({"RELEASE_TAG": "", "GITHUB_REF_NAME": ""},
                           CR.resolve_tag_version)


if __name__ == "__main__":
    unittest.main()