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
        # maintainer-PAT secret is the primary credential; the automatic
        # workflow token stays wired as fallback
        self.assertIn("RELEASE_TOKEN", workflow)
        self.assertIn("secrets.RELEASE_TOKEN", workflow)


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


class TestResolveToken(unittest.TestCase):
    """RELEASE_TOKEN (maintainer PAT secret) wins over the automatic
    workflow token, which api.github.com rejects with 401 on release runs;
    missing both exits."""

    def _with_env(self, env, fn):
        keys = ("RELEASE_TOKEN", "GH_TOKEN")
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

    def test_release_token_wins(self):
        token = self._with_env(
            {"RELEASE_TOKEN": "pat-a", "GH_TOKEN": "job-b"},
            CR.resolve_token)
        self.assertEqual(token, "pat-a")

    def test_falls_back_to_workflow_token(self):
        token = self._with_env(
            {"RELEASE_TOKEN": "", "GH_TOKEN": "job-b"},
            CR.resolve_token)
        self.assertEqual(token, "job-b")

    def test_missing_token_exits(self):
        with self.assertRaises(SystemExit):
            self._with_env({"RELEASE_TOKEN": "", "GH_TOKEN": ""},
                           CR.resolve_token)


    def test_workflow_token_env_lines_are_real_expressions(self):
        """Regression guard for the release-401 root cause: the token env
        lines must be real GitHub secret expressions, never literals.
        Chat-channel redaction once replaced them with literal asterisk
        garbage, so CI sent that literal string as the Bearer token and
        every release run 401'd (six runs, 2026-12-19)."""
        path = os.path.join(REPO, ".github", "workflows", "release.yml")
        with open(path, "r", encoding="utf-8") as fh:
            content = fh.read()
        open_expr = chr(36) + chr(123) + chr(123)
        close_expr = chr(125) + chr(125)
        checked = 0
        for line in content.splitlines():
            s = line.strip()
            if s.startswith("RELEASE_TOKEN:") or s.startswith("GH_TOKEN:"):
                checked += 1
                self.assertIn(open_expr, s,
                              "env line is literal garbage, not an expression")
                self.assertTrue(s.endswith(close_expr + '"'), s)
        self.assertEqual(checked, 2, "expected exactly two token env lines")


if __name__ == "__main__":
    unittest.main()