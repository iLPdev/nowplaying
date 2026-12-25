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
- Posts the command with the CODERABBIT_TRIGGER_TOKEN repo secret:
  CodeRabbit ignores commands from github-actions[bot] (live-verified on
  PR #28), so the comment must come from a user identity.
- permissions: {} — no GITHUB_TOKEN scopes are needed.
- Fork-safe: empty secret (fork runs get no secrets) warns and exits 0
  instead of failing.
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
        cls.code_text = "\n".join(cls.code_lines)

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
        # Assert the real invocation, not prose that happens to mention the
        # command in a comment: the gh call must carry the @coderabbitai
        # command as its body.
        self.assertIn("gh pr comment", self.code_text)
        self.assertIn('"@coderabbitai $CMD"', self.code_text)
        # Bind each command to its event branch: bare presence assertions
        # would still pass if the mapping were reversed (CodeRabbit review,
        # 2026-12-25 nitpick on PR #28).
        self.assertRegex(self.code_text, r'synchronize\)\s*cmd="review"')
        self.assertRegex(self.code_text, r'\*\)\s*cmd="full review"')

    def test_uses_user_identity_secret_not_workflow_token(self):
        # CodeRabbit ignores commands posted by github-actions[bot]
        # (live-verified on PR #28): the comment must come from a user
        # identity, i.e. the CODERABBIT_TRIGGER_TOKEN repo secret.
        self.assertIn("secrets.CODERABBIT_TRIGGER_TOKEN", self.code_text)
        self.assertNotIn("secrets.GITHUB_TOKEN", self.code_text)

    def test_minimal_permissions_and_fork_safe(self):
        # With the user-identity secret the job needs no GITHUB_TOKEN
        # scopes; fork runs get no secrets, so an empty token must warn
        # and exit 0 rather than fail the run.
        self.assertIn("permissions: {}", self.code_text)
        self.assertIn('if [ -z "$GH_TOKEN" ]', self.code_text)
        self.assertIn("exit 0", self.code_text)


if __name__ == "__main__":
    unittest.main()
