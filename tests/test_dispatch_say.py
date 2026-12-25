"""Regression guard for the announce-channel dispatcher.

Live walk 2026-12-25 (Procedural Realms, Mudlet 5.1.2): `!npconfig set channel say`
then `!np` sent the BARE track line to the MUD, which parsed it as a command
— "Unknown command. Type commands for a list of valid commands." — so the
announcement never reached the room as speech. NP.dispatch must always send
"<channel> <line>" for non-display channels, so `say` goes through the MUD's
say command on every MUD.
"""

import os
import re
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(REPO, "src")


def _read(path):
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def _lua_function(src, name):
    """Return the body of top-level Lua function `name`; fail if absent."""
    m = re.search(r"function " + re.escape(name) + r"\(.*?\nend\n", src, re.DOTALL)
    if m is None:
        raise AssertionError(f"function {name} not found in source")
    return m.group(0)


class TestSayChannelDispatch(unittest.TestCase):
    def test_non_display_channels_send_channel_prefixed_line(self):
        src = _read(os.path.join(SRC, "scripts", "02_announce.lua"))
        body = _lua_function(src, "NP.dispatch")
        # Two-arg form: Mudlet 5.x throws when send()'s optional second
        # argument is omitted, and the boot-time shim was removed (Greptile
        # F2, PR #1026) — showOnScreen=false is passed explicitly.
        self.assertIn('send(ch .. " " .. line, false)', body,
                      "dispatch must send '<channel> <line>' (two-arg form) "
                      "so say reaches the room as speech (bare lines are "
                      "parsed as MUD commands)")

    def test_no_bare_line_send(self):
        src = _read(os.path.join(SRC, "scripts", "02_announce.lua"))
        body = _lua_function(src, "NP.dispatch")
        # A bare send(line) is what made Procedural Realms answer "Unknown command".
        self.assertNotRegex(body, r"send\(\s*line\s*\)",
                            "dispatch must never send the bare line (MUDs "
                            "parse bare input as commands)")

    def test_display_channel_stays_local(self):
        src = _read(os.path.join(SRC, "scripts", "02_announce.lua"))
        body = _lua_function(src, "NP.dispatch")
        self.assertIn("NP.echo(line)", body,
                      "display/local channels must echo locally, never send")


if __name__ == "__main__":
    unittest.main()