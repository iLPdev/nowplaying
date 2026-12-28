#!/usr/bin/env python3
"""
NowPlaying :: Build Config Embedding Regression Tests

Guards build.lua_long_string() against delimiter corruption of config.lua
(Greptile P2, PR #40): a value ending in `]` used to pass the `[[`/`]]`
check, producing `[[NowPlaying [alpha]]]` — Lua closes the long string at
the first `]]` and leaves a stray `]` outside it (invalid Lua).
"""

import importlib.util
import os
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

_spec = importlib.util.spec_from_file_location("np_build", os.path.join(REPO, "build.py"))
build = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(build)


class TestLuaLongString(unittest.TestCase):

    def test_plain_value_roundtrips(self):
        self.assertEqual(build.lua_long_string("0.3.4-alpha"), "[[0.3.4-alpha]]")

    def test_rejects_open_delimiter(self):
        with self.assertRaises(ValueError):
            build.lua_long_string("a [[ b")

    def test_rejects_close_delimiter(self):
        with self.assertRaises(ValueError):
            build.lua_long_string("a ]] b")

    def test_rejects_trailing_bracket(self):
        # Greptile P2, PR #40: the embedded string closes one bracket early
        # and leaves a stray ']' — config.lua would not parse.
        with self.assertRaises(ValueError):
            build.lua_long_string("NowPlaying [alpha]")

    def test_internal_single_brackets_are_fine(self):
        # Only the delimiter forms and a trailing ']' are dangerous.
        self.assertEqual(build.lua_long_string("[alpha] beta"), "[[[alpha] beta]]")


if __name__ == "__main__":
    unittest.main()