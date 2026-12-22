"""Regression guard for GitHub Actions secret expressions.

Chat-channel redaction once replaced release.yml's token env lines with
literal asterisk garbage, so CI sent that literal string as the Bearer
token and every release run 401'd (six runs, 2026-12-19 — see CHANGELOG
"Fixed"). This guard scans every workflow file for TOKEN-suffixed env keys
and asserts each value is a real expression, never a literal.
"""

import os
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORKFLOWS = os.path.join(REPO, ".github", "workflows")

# Built from char codes on purpose: this file must not itself carry the
# expression pattern in a way a redacting channel could mangle.
OPEN_EXPR = chr(36) + chr(123) + chr(123)
CLOSE_EXPR = chr(125) + chr(125)


class TestWorkflowSecretExpressions(unittest.TestCase):
    def test_token_env_lines_are_real_expressions(self):
        checked = 0
        for name in sorted(os.listdir(WORKFLOWS)):
            if not name.endswith((".yml", ".yaml")):
                continue
            path = os.path.join(WORKFLOWS, name)
            with open(path, "r", encoding="utf-8") as fh:
                for lineno, line in enumerate(fh, 1):
                    s = line.strip()
                    if not s or s.startswith("#"):
                        continue
                    key, sep, value = s.partition(":")
                    if not sep or not key.endswith("TOKEN"):
                        continue
                    checked += 1
                    where = "%s:%d" % (name, lineno)
                    self.assertIn(OPEN_EXPR, value,
                                  where + ": token env line is a literal, not an expression")
                    self.assertIn(CLOSE_EXPR, value,
                                  where + ": token env line is a literal, not an expression")
                    self.assertNotIn("*", value,
                                     where + ": token env line contains redaction garbage")
        # release.yml carries two token env lines; the auto-merge workflow
        # carries one per API-calling step.
        self.assertGreaterEqual(checked, 3,
                                "expected release + auto-merge token env lines to be scanned")


if __name__ == "__main__":
    unittest.main()