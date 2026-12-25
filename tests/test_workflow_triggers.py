"""Regression guard: no workflow may use the pull_request_target trigger.

GitHub blocks pull_request_target by default in public repositories since
2026-12-02 (changelog: "pull_request_target blocked by default December 2"):
runs die at startup with zero jobs and no logs, before any job-level `if:`
guard is evaluated. This repo is public, so the trigger is banned outright.
Dependabot automation uses `pull_request` instead — Dependabot branches are
same-repo, so the event still receives a write-capable GITHUB_TOKEN.
"""

import os
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORKFLOWS = os.path.join(REPO, ".github", "workflows")


class TestNoPullRequestTarget(unittest.TestCase):
    def test_no_workflow_uses_pull_request_target(self):
        offenders = []
        for name in sorted(os.listdir(WORKFLOWS)):
            if not name.endswith((".yml", ".yaml")):
                continue
            with open(os.path.join(WORKFLOWS, name), "r", encoding="utf-8") as fh:
                for lineno, line in enumerate(fh, 1):
                    s = line.strip()
                    if not s or s.startswith("#"):
                        continue
                    if "pull_request_target" in s:
                        offenders.append("%s:%d" % (name, lineno))
        self.assertEqual(
            offenders,
            [],
            "pull_request_target is blocked by default in public repos since "
            "2026-12-02; use pull_request (same-repo branches keep a "
            "write-capable token). Offenders: " + ", ".join(offenders),
        )


if __name__ == "__main__":
    unittest.main()