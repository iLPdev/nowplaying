#!/usr/bin/env python3
"""
NowPlaying :: Package Integrity Tests
Manifest/version sync, source-tree completeness, alias regex behavior,
archive structure, and secret hygiene.
"""

import json
import os
import re
import subprocess
import sys
import unittest
import zipfile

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


class TestManifest(unittest.TestCase):
    def setUp(self):
        self.mfile = json.loads(_read(os.path.join(REPO, "mfile")))

    def test_mfile_required_keys(self):
        for key in ("package", "title", "description", "version",
                    "author", "icon", "helpURL"):
            self.assertIn(key, self.mfile, f"mfile missing key: {key}")
        self.assertEqual(self.mfile["package"], "nowplaying")

    def test_version_matches_init_lua(self):
        init = _read(os.path.join(SRC, "scripts", "00_init.lua"))
        m = re.search(r'NP\.version\s*=\s*"([^"]+)"', init)
        self.assertIsNotNone(m, "NP.version not found in 00_init.lua")
        self.assertEqual(m.group(1), self.mfile["version"],
                         "mfile version and NP.version must stay in sync")


class TestSourceTree(unittest.TestCase):
    def test_scripts_json_entries_exist(self):
        items = json.loads(_read(os.path.join(SRC, "scripts", "scripts.json")))
        self.assertTrue(items)
        for item in items:
            path = os.path.join(SRC, "scripts", item["name"] + ".lua")
            self.assertTrue(os.path.isfile(path),
                            f"scripts.json entry '{item['name']}' has no .lua file")

    def test_aliases_json_entries_exist(self):
        items = json.loads(_read(os.path.join(SRC, "aliases", "aliases.json")))
        self.assertTrue(items)
        for item in items:
            path = os.path.join(SRC, "aliases", item["name"] + ".lua")
            self.assertTrue(os.path.isfile(path),
                            f"aliases.json entry '{item['name']}' has no handler .lua")

    def test_no_lua_line_starts_with_pipe(self):
        # A line beginning with '|' is a stray-pipe typo (e.g. '|--' instead
        # of '--'); '|' is Lua's bitwise-OR operator, never a comment marker.
        for root, _dirs, files in os.walk(SRC):
            for fname in files:
                if not fname.endswith(".lua"):
                    continue
                path = os.path.join(root, fname)
                for lineno, line in enumerate(_read(path).splitlines(), 1):
                    self.assertFalse(
                        line.lstrip().startswith("|"),
                        f"{path}:{lineno} starts with '|': {line!r}")


class TestAliasRegexes(unittest.TestCase):
    def setUp(self):
        items = json.loads(_read(os.path.join(SRC, "aliases", "aliases.json")))
        self.rx = {a["name"]: a["regex"] for a in items}

    def test_all_regexes_compile(self):
        for name, pattern in self.rx.items():
            try:
                re.compile(pattern)
            except re.error as exc:
                self.fail(f"alias '{name}' regex failed to compile: {exc}")

    def test_announce_alias_matches(self):
        pattern = self.rx["nowplaying"]
        for good in ("!np", "!np refresh", "!np force", "!song",
                     "!nowplaying", "!nowplaying x"):
            self.assertRegex(good, pattern, f"'{good}' should match")
        for bad in ("np", "notnp", "!news", "!npconfig show", "x!np", "!n"):
            self.assertNotRegex(bad, pattern, f"'{bad}' must NOT match")

    def test_config_alias_matches(self):
        pattern = self.rx["nowplaying_config"]
        for good in ("!npconfig", "!npconfig show", "!npconfig set key ***",
                     "!musicconfig help"):
            self.assertRegex(good, pattern, f"'{good}' should match")
        for bad in ("!np", "!config", "!npconfigx", "musicconfig"):
            self.assertNotRegex(bad, pattern, f"'{bad}' must NOT match")

    def test_aliases_do_not_cross_match(self):
        # '!npconfig ...' must never fall through to the announce alias.
        announce = self.rx["nowplaying"]
        self.assertNotRegex("!npconfig show", announce)
        self.assertNotRegex("!musicconfig", announce)


class TestBuild(unittest.TestCase):
    def test_build_produces_valid_package(self):
        proc = subprocess.run(
            [sys.executable, os.path.join(REPO, "build.py")],
            capture_output=True, text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        mpkg = os.path.join(REPO, "build", "nowplaying.mpackage")
        self.assertTrue(os.path.isfile(mpkg))

        with zipfile.ZipFile(mpkg) as zf:
            names = zf.namelist()
            self.assertIn("config.lua", names)
            self.assertIn("nowplaying.xml", names)
            # Icon ships at .mudlet/Icon/<name>.png — the layout Mudlet's
            # own packages and the repository reindexer read (Greptile F3,
            # PR #1026). Never loose in the profile root.
            self.assertIn(".mudlet/Icon/nowplaying.png", names,
                          "package icon missing from archive "
                          "(.mudlet/Icon/nowplaying.png)")

            xml = zf.read("nowplaying.xml").decode("utf-8")
            for script in ("00_init", "01_lastfm", "02_announce",
                           "03_listenbrainz", "04_onboard"):
                self.assertIn(script, xml, f"script '{script}' not embedded")
            for alias in ("nowplaying", "nowplaying_config"):
                self.assertIn(alias, xml, f"alias '{alias}' not embedded")


class TestSecretHygiene(unittest.TestCase):
    """Last.fm API keys must never be committed — only empty defaults."""

    def test_no_api_key_literals_in_src(self):
        for root, _dirs, files in os.walk(SRC):
            for fname in files:
                if not fname.endswith((".lua", ".json")):
                    continue
                path = os.path.join(root, fname)
                text = _read(path)
                self.assertIsNone(
                    re.search(r'api[_-]?key["\']?\s*[:=]\s*["\'][0-9a-fA-F]{16,}',
                              text, re.IGNORECASE),
                    f"possible committed API key in {path}")
                self.assertIsNone(
                    re.search(r'["\'][0-9a-f]{32}["\']', text),
                    f"possible 32-hex secret literal in {path}")


class TestLastfmProWall(unittest.TestCase):
    """Since 2026-12-01 Last.fm reads require Pro; error 33 must be
    surfaced as a subscription problem, not a credentials problem."""

    def test_error_33_branch_present(self):
        src = _read(os.path.join(SRC, "scripts", "01_lastfm.lua"))
        self.assertRegex(
            src, r'tostring\(data\.error\)\s*==\s*"33"',
            "error-33 (Pro Required) branch missing in 01_lastfm.lua")
        self.assertIn("Pro subscription", src)

    def test_readme_flags_pro_requirement(self):
        readme = _read(os.path.join(REPO, "README.md"))
        self.assertNotRegex(readme, r"free API key", re.IGNORECASE)
        self.assertRegex(readme, r"Pro subscription", re.IGNORECASE)


class TestListenbrainzSource(unittest.TestCase):
    """ListenBrainz is the free default source: public reads with no key,
    owner-gated handlers so it can never cross-talk with Last.fm."""

    def test_module_registered_in_scripts_json(self):
        items = json.loads(_read(os.path.join(SRC, "scripts", "scripts.json")))
        self.assertIn("03_listenbrainz", [i["name"] for i in items])

    def test_default_source_is_listenbrainz(self):
        init = _read(os.path.join(SRC, "scripts", "00_init.lua"))
        self.assertRegex(init, r'source\s*=\s*"listenbrainz"',
                         "NP.DEFAULTS must default to the free source")

    def test_reads_need_no_api_key(self):
        src = _read(os.path.join(SRC, "scripts", "03_listenbrainz.lua"))
        self.assertNotIn("apiKey", src,
                         "ListenBrainz public reads must not use an API key")

    def test_user_agent_header_sent(self):
        src = _read(os.path.join(SRC, "scripts", "03_listenbrainz.lua"))
        self.assertIn("User-Agent", src,
                      "MetaBrainz requires a User-Agent header")

    def test_owner_gate_present(self):
        src = _read(os.path.join(SRC, "scripts", "03_listenbrainz.lua"))
        self.assertIn('NP.http.owner ~= "listenbrainz"', src)

    def test_error_shape_handles_error_field(self):
        src = _read(os.path.join(SRC, "scripts", "03_listenbrainz.lua"))
        self.assertRegex(src, r"data\.message or data\.error",
                         'LB errors arrive as {"code":n,"error":"msg"}')


class TestHelpCommand(unittest.TestCase):
    """'!np help' must list every command and never announce a track."""

    def test_show_help_defined(self):
        src = _read(os.path.join(SRC, "scripts", "02_announce.lua"))
        self.assertIn("function NP.showHelp", src,
                      "NP.showHelp() must be defined in 02_announce.lua")

    def test_announce_now_short_circuits_help(self):
        src = _read(os.path.join(SRC, "scripts", "02_announce.lua"))
        body = _lua_function(src, "NP.announceNow")
        self.assertRegex(body, r'==\s*"help"',
                         "announceNow must special-case the 'help' argument")
        self.assertIn("NP.showHelp()", body,
                      "announceNow must invoke NP.showHelp() for 'help'")

    def test_help_lists_config_commands(self):
        src = _read(os.path.join(SRC, "scripts", "02_announce.lua"))
        body = _lua_function(src, "NP.showHelp")
        for cmd in ("!np refresh", "!npconfig", "channel", "template"):
            self.assertIn(cmd, body, f"help output should mention '{cmd}'")

    def test_readme_documents_help_command(self):
        readme = _read(os.path.join(REPO, "README.md"))
        self.assertIn("!np help", readme,
                      "README must document the !np help command")


class TestAnnounceMarker(unittest.TestCase):
    """Announce lines lead with a state-aware [Now Playing]/[Last Played] marker."""

    def test_announce_current_uses_markers(self):
        src = _read(os.path.join(SRC, "scripts", "02_announce.lua"))
        body = _lua_function(src, "NP.announceCurrent")
        self.assertIn("[Now Playing]", body,
                      "now-playing announces must lead with '[Now Playing]'")
        self.assertIn("[Last Played]", body,
                      "fallback announces must lead with '[Last Played]'")

    def test_old_last_played_prefix_removed(self):
        src = _read(os.path.join(SRC, "scripts", "02_announce.lua"))
        self.assertNotIn('"(last played) "', src,
                         "the old '(last played)' prefix should be replaced")


class TestFirstRunOnboarding(unittest.TestCase):
    """sysInstallPackage onboarding: print the getting-started steps once
    per install, display-only — it must never fetch, announce, or send MUD
    traffic (alias-triggered invariant)."""

    MODULE = os.path.join(SRC, "scripts", "04_onboard.lua")

    def test_module_registered_in_scripts_json(self):
        items = json.loads(_read(os.path.join(SRC, "scripts", "scripts.json")))
        self.assertIn("04_onboard", [i["name"] for i in items])

    def test_install_hook_uses_named_handler(self):
        src = _read(self.MODULE)
        self.assertIn("sysInstallPackage", src,
                      "onboarding must hook sysInstallPackage")
        self.assertIn("registerNamedEventHandler", src,
                      "onboarding must register a named event handler")
        self.assertNotIn("registerAnonymousEventHandler", src,
                         "anonymous handlers leak on uninstall")

    def test_onboarding_points_to_first_steps(self):
        src = _read(self.MODULE)
        self.assertIn("!npconfig set user", src,
                      "onboarding must show the user-setup command")
        self.assertIn("!np", src,
                      "onboarding must show the announce command")

    def test_onboarding_is_display_only(self):
        src = _read(self.MODULE)
        for forbidden in ("announceNow", "getHTTP", "downloadFile",
                          "openTcp", "openHttps"):
            self.assertNotIn(forbidden, src,
                             f"onboarding must not trigger '{forbidden}'")
        # No MUD sends: onboarding only echoes into the local window.
        self.assertNotIn("send(", src,
                         "onboarding must never send MUD traffic")

    def test_onboarding_is_idempotent(self):
        src = _read(self.MODULE)
        self.assertIn("_onboarded", src,
                      "onboarding must guard against repeat printing")

    def test_readme_documents_first_run_guide(self):
        readme = _read(os.path.join(REPO, "README.md"))
        self.assertRegex(readme, r"prints (the )?(two-step|getting-started)",
                         re.IGNORECASE)


class TestLocalFirstDefaults(unittest.TestCase):
    """A fresh install must never broadcast to the MUD unbidden (spam-
    protection invariant): the announce channel defaults to local-only
    'display', onboarding documents it, and an unconfigured load is never
    silent."""

    def test_default_channel_is_display(self):
        init = _read(os.path.join(SRC, "scripts", "00_init.lua"))
        self.assertRegex(init, r'channel\s*=\s*"display"',
                         "NP.DEFAULTS.channel must default to local-only 'display'")

    def test_onboarding_banner_documents_channel(self):
        src = _read(os.path.join(SRC, "scripts", "04_onboard.lua"))
        self.assertRegex(src, r"!npconfig set channel",
                         "onboarding must show the channel command")

    def test_load_time_hint_when_unconfigured(self):
        src = _read(os.path.join(SRC, "scripts", "04_onboard.lua"))
        self.assertRegex(src, r"not\s+NP\.isConfigured\(\)",
                         "load-time hint must fire only while unconfigured")

    def test_onboard_guard_is_per_load_not_per_table(self):
        src = _read(os.path.join(SRC, "scripts", "04_onboard.lua"))
        self.assertRegex(src, r"local\s+_onboarded",
                         "once-per-install guard must be a per-load file local")
        self.assertNotIn("NP._onboarded", src,
                         "an NP-table guard survives reinstall and silently "
                         "suppresses the banner on every later install")

    def test_lastfm_unconfigured_hint_offers_free_listenbrainz(self):
        # The Last.fm 'not configured' path tells users reads need a key and a
        # Pro subscription; it must also point them at the free ListenBrainz
        # path so end-users are never nudged toward a paid plan by default.
        src = _read(os.path.join(SRC, "scripts", "02_announce.lua"))
        self.assertRegex(src, r"set source listenbrainz",
                         "the Last.fm not-configured hint must offer the free "
                         "ListenBrainz path to end-users")


if __name__ == "__main__":
    unittest.main()