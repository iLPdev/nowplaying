"""Regression guard: coderabbit-trigger.yml contract.

CodeRabbit platform-blocks automatic reviews on public repositories with
fewer than 10 stars (since ~2026-11-30; nowplaying has 0), so
coderabbit-trigger.yml restores AI review on human PRs by posting the
manual review commands, which work regardless of the star rule. This
guard pins the contract:

- `pull_request` trigger only (pull_request_target is banned repo-wide by
  tests/test_workflow_triggers.py).
- Covers opened + synchronize (full-review baseline, incremental re-reviews)
  plus reopened + ready_for_review.
- Excludes bot authors and draft PRs.
- Posts `@coderabbitai` commands as plain-text PR comments.
"""

import os
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORKFLOW = os.path.join(REPO, ".github", "workflows", "coderabbit-trigger.yml")


class TestCodeRabbitTrigger(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(WORKFLOW, "r", encoding="utf-8") as fh:
            cls.text = fh.read()
        cls.code_lines = [
            line.strip()
            for line in cls.text.splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]

    def test_workflow_exists_and_uses_pull_request_only(self):
        self.assertTrue(os.path.isfile(WORKFLOW), "coderabbit-trigger.yml missing")
        self.assertIn("pull_request:", self.text)
        for line in self.code_lines:
            self.assertNotIn("pull_request_target", line)

    def test_covers_open_and_push_events(self):
        types_line = next(
            (line for line in self.code_lines if line.startswith("types:")), None
        )
        self.assertIsNotNone(types_line, "pull_request types: missing")
        for event in ("opened", "synchronize", "reopened", "ready_for_review"):
            self.assertIn(event, types_line)

    def test_excludes_bots_and_drafts(self):
        self.assertIn("[bot]", self.text, "must exclude bot authors (*[bot])")
        self.assertIn("draft == false", self.text, "must skip draft PRs")

    def test_posts_coderabbit_review_commands(self):
        self.assertIn("@coderabbitai", self.text)
        self.assertIn("full review", self.text)

    def test_grant_permissions_for_gh_comment(self):
        # gh pr comment -> GraphQL addComment requires pull-requests: write;
        # issues: write alone fails with "Resource not accessible by
        # integration" (verified live on run 51725899317).
        self.assertIn("pull-requests: write", self.text)


if __name__ == "__main__":
    unittest.main()