# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0/).

## [0.1.0-alpha] - 2026-12-18

### Added
- **Initial package scaffold (`mfile`, `build.py`, `src/` tree):**
  standard Mudlet `.mpackage` builder (mfile-driven manifest,
  `scripts.json`/`aliases.json` source trees, profile-sandboxed resources).
- **Last.fm detection source (`src/scripts/01_lastfm.lua`):**
  on-demand `user.getRecentTracks` (limit 1) fetch via Mudlet 5.x
  event-based `getHTTP` (live-verified on 5.1.2), with `downloadFile` +
  `sysDownloadDone` fallback for older clients; defensive event-argument
  parsing, 15s watchdog, `yajl` JSON parsing, and now-playing detection via
  the `@attr nowplaying="true"` flag with last-scrobble fallback.
- **Alias-triggered announcements (`src/scripts/02_announce.lua`,
  `src/aliases/`):** `!np` / `!song` / `!nowplaying` [refresh] dispatches
  the configured template (`{artist}` `{title}` `{album}`) on the configured
  channel (`say`, any channel command such as `gossip`/`emote`, or
  `display` for local-only). **No auto-announce by design** — announcements
  only ever happen on user-typed aliases.
- **Config CLI (`!npconfig` / `!musicconfig`):** `show` (API key masked),
  `set`, `unset`, `reset`, `help`; credentials and preferences persist
  profile-locally via `yajl` JSON and are never committed.
- **Mudlet 5.x `send()` compat shim (`src/scripts/00_init.lua`):**
  one-argument `send(cmd)` defaults `showOnScreen=false` on Mudlet ≥ 5,
  guarded against hot-reload wrapper stacking.
- **Verification harness:** `scripts/verify.sh` (unittest discovery, build,
  archive-structure checks, optional luacheck), package-integrity and
  release-notes tests, `scripts/hotreload.py` live-reload bridge via the
  shared Mudlet MCP client.

### Changed
- **Last.fm Pro-wall handling (`01_lastfm.lua`):** since 2026-12-01
  Last.fm requires a Pro subscription to create API keys and for all read
  methods — including `user.getRecentTracks`; blocked calls return
  `{"error": 33, "message": "Pro Required"}`. The error path now
  recognises error 33 and surfaces the subscription requirement instead
  of the misleading "check your credentials" hint. README setup notes,
  caveats, and roadmap (ListenBrainz as a free source) updated.