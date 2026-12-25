# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0/).

## [Unreleased]

## [0.3.4-alpha] - 2026-12-25

Fixes for the three non-blocking findings from Greptile's review of
Mudlet/mudlet-package-repository PR #1026 ("safe to merge" — merged
2026-12-25; these land in the next package release).

### Fixed
- **Foreign download failures no longer cancel announcements (Greptile F1):**
  both `onDownloadError` handlers (`01_lastfm.lua`, `03_listenbrainz.lua`)
  now accept the event arguments and gate on the recorded download
  destination (`NP.http.dest`) before resolving — `sysDownloadError` is a
  shared event, so on builds using the `downloadFile` fallback another
  package's failed download landing mid-flight used to cancel a pending
  NowPlaying announcement. Mirrors the destination gate `onDownloadDone`
  already had; builds that raise the event without a destination arg are
  left to the watchdog (same exposure as `onDownloadDone`).
- **Removed the profile-wide `send()` shim (Greptile F2):** `00_init.lua`
  no longer replaces the global `send` on Mudlet 5.x — the wrapper changed
  unrelated scripts' calls and stayed installed after NowPlaying was
  removed. `NP.dispatch` now passes `showOnScreen` explicitly
  (`send(ch .. " " .. line, false)`), and the repo-wide rule is that every
  `send()` call in `src/` passes the second argument (enforced by
  `tests/test_greptile_1026_fixes.py`). `AGENTS.md` updated accordingly.

### Changed
- **Icon layout matches Mudlet's package convention (Greptile F3):** the
  archive now ships the icon at `.mudlet/Icon/nowplaying.png` with the
  bare filename in `config.lua` (`icon = [[nowplaying.png]]`) — the
  layout Mudlet's own default packages use and the only path the
  mudlet-package-repository reindexer reads, so the published package
  listing now shows an icon. Replaces the old
  `nowplaying/resources/icon.png` path, which neither consumer resolved.

## [0.3.3-alpha] - 2026-12-25

### Added
- **CodeRabbit review auto-trigger (`.github/workflows/coderabbit-trigger.yml`):**
  CodeRabbit platform-blocks automatic reviews on public repositories with
  fewer than 10 stars (since ~2026-11-30; nowplaying has 0), so the workflow
  posts `@coderabbitai full review` on every non-bot, non-draft PR open
  (incremental `@coderabbitai review` on each push). Manual commands are
  unaffected by the star rule. The comment is posted with the
  `CODERABBIT_TRIGGER_TOKEN` repo secret (maintainer PAT) because CodeRabbit
  ignores commands from `github-actions[bot]` (live-verified on PR #28);
  the job runs with `permissions: {}`. Fork PRs get no secrets: the step
  warns and skips (manual `@coderabbitai review` then applies). Dependabot
  PRs are excluded (CodeRabbit skips bot authors by design).

### Fixed
- **Dependabot auto-merge trigger:** switched from `pull_request_target` to
  `pull_request`. GitHub blocks `pull_request_target` by default in public
  repositories since 2026-12-02, so every gate run died at startup with zero
  jobs — the Dependabot-only `if:` guard never got evaluated and every PR
  (bot or human) produced a failed run. Dependabot branches are same-repo,
  so `pull_request` still receives a write-capable `GITHUB_TOKEN` and the
  merge gate is unchanged; non-bot PRs now skip cleanly. A repo-wide test
  (`tests/test_workflow_triggers.py`) blocks the trigger from coming back.
- **HTTP response matching (Greptile P1, Mudlet repo PR #1025):** the source
  modules gate on `NP.http.owner` but never matched the event against the
  requested URL, so another package's HTTP response landing mid-flight was
  consumed and cancelled the announcement — and NowPlaying's own response
  then arrived to a cleared gate and was ignored. Both modules now record
  the request URL (`NP.http.url`) and reject URL-bearing events that don't
  match it; events carrying no URL argument are still accepted (argument
  positions vary by Mudlet version). The `downloadFile` fallback already
  matched on destination. Regression tests:
  `tests/test_http_request_matching.py`.
- **Stale track after account change (Greptile P2, PR #1025):**
  `!npconfig set/unset user|source` and `!npconfig reset` mutated settings
  but never cleared `NP.current`, so within the 120-second fresh-cache
  window `!np` announced the previous account's track. The new
  `NP.invalidateIdentityCache()` drops the cached track, any pending
  announcement, and the in-flight fetch (so the old response cannot
  repopulate the cache) on every identity change.

## [0.3.2-alpha] - 2026-12-24

### Added
- **Dependabot auto-merge workflow (`.github/workflows/dependabot-auto-merge.yml`):**
  Dependabot PRs squash-merge automatically once every CI check completes
  green (verify must pass) — the verify-gate invariant now extends to bot
  PRs. CodeRabbit is intentionally not a gate: it skips bot-authored PRs by
  design and its review seat is paywalled, so requiring a review would
  deadlock every Dependabot PR; its `skipped` check is ignored.
  `workflow_dispatch` backfills or re-runs for a given PR number.
  A repo-wide regression guard (`tests/test_workflow_expressions.py`)
  asserts every workflow token env line is a real secret expression — the
  root cause of the release-401 defect fixed in 0.3.1-alpha.
- **Manual beta criteria checklist (`docs/beta-manual-checklist.md`):**
  sign-off companion to the ROADMAP beta exit criteria — config schema
  frozen, both sources live-verified, onboarding solid — with every expected
  output quoted from the shipped code, a live walk-status log, and a
  sign-off table.

### Changed
- **Beta version de-pinned:** ROADMAP and README no longer pin `0.9.0-beta`;
  the beta number follows semver at promotion time (`0.9.0` was a placeholder,
  not a commitment). The written beta exit criteria stay in ROADMAP.

### Fixed
- **`channel say` now announces through the MUD's say command:** the
  dispatcher sent the bare track line, which MUDs parse as a command —
  live-verified 2026-12-25 on Procedural Realms ("Unknown command. Type commands for
  a list of valid commands."), so the announcement never reached the room.
  All non-display channels now uniformly send `<channel> <line>`
  (`tests/test_dispatch_say.py`).
- **ListenBrainz HTTP error path no longer leaks the raw event name:**
  live-verified on the 0.3.2-alpha test build — an unknown user (HTTP 404,
  bodyless on Mudlet 5.x) rendered `ListenBrainz request failed:
  sysGetHttpError`, the same defect class fixed in the Last.fm module. The
  scan now skips event-name arguments, extracts the status code, redacts
  embedded URLs, and a 404 branch surfaces the actionable unknown-user
  hint (`tests/test_listenbrainz_error_surface.py`).
- **Verify gate fails on silently skipped tests:** unittest discovery now
  rejects a `skipped=[1-9]` result, so a suite that skips tests can no
  longer masquerade as green.
- **Onboarding load-time hint no longer double-prefixes:** the hint text
  carried a hardcoded `[NowPlaying]` prefix on top of the printer's own, so
  the unconfigured one-liner rendered twice; it is now exactly one line.

## [0.3.1-alpha] - 2026-12-19

### Added
- **Load-time configuration hint (`04_onboard.lua`):** while the package is
  unconfigured, every script load prints one local line pointing at
  `!npconfig set user <username>` — a fresh install is never silent, and the
  hint goes quiet once configured. Local display only (alias-triggered
  invariant holds).
- **The install banner now documents the announce channel** and states that
  announcements are local-only by default.
- **Tag-triggered release workflow (`.github/workflows/release.yml`):** a
  `v*` tag push runs the verify gate, builds the `.mpackage` from the exact
  tagged commit in CI, and creates the GitHub release with `SHA256SUMS.txt`
  attached; notes are extracted from this file via `scripts/release_notes.py`.
  Hand-uploaded assets are no longer sanctioned (asset == tagged tree by
  construction). `-alpha`/`-beta`/`-rc` tags are marked prerelease.
- **Repo governance set:** issue templates (bug/feature forms encoding the
  repo invariants), PR template checklist, `CODEOWNERS`, `dependabot.yml`
  (github-actions, weekly), and repository topics for discoverability.
- **`ROADMAP.md` per the engineering-protocol documentation triad:** full
  horizon, the beta exit criteria (then pinned to `0.9.0-beta`, de-pinned in
  0.3.2-alpha), and deferred items (local video/media detection deferred
  until after alpha). The README Roadmap section now points to it.
- **`scripts/beta_status.py` — beta-readiness checker:** evaluates the
  machine-checkable subset of the beta exit criteria (CI green on
  main, clean alpha streak, external validation) against the public GitHub
  API; `--cron` mode prints only when beta-ready, and network failures
  degrade to "unknown", never to a false pass. A weekly Hermes watch runs
  it silently so promotion never passes unnoticed.

### Changed
- **Default announce channel is now `display` (local-only):** a fresh install
  no longer broadcasts via `gossip` on the first `!np` — public channels
  (`say`/`gossip`/`emote`) are opt-in via `!npconfig set channel`
  (spam-protection invariant). Existing profile settings are untouched.
- **Last.fm "not configured" hint now offers the free path:** alongside the
  API-key/Pro requirement it points end-users at ListenBrainz
  (`!npconfig set source listenbrainz`), so the paid wall is never the last
  word shown (source-neutral identity invariant).
- **License notice aligned with the NFS convention:** `LICENSE` now carries
  the `Copyleft (ɔ) 2026 iLPdev (Stack)` header line in place of the standard
  `Copyright (C)` line, and the README gains the matching Copyleft badge and
  a "License & Copyleft" section. The license itself is unchanged: GPL-3.0.

### Fixed
- **Onboarding banner no longer suppressed on reinstall:** the once-per-install
  guard lived on the `NP` table, which survives uninstall/reinstall inside one
  Mudlet runtime, so every later install (including hot reloads) printed
  nothing. The guard is now a per-load file local — exactly once per install.
- **Last.fm HTTP error surface (live-verified Mudlet 5.1.2):** 4xx responses
  (invalid key = HTTP 403 `{"error":10}`) arrive via `sysGetHttpError`
  WITHOUT the JSON body on both `getHTTP` and `downloadFile`, so the friendly
  JSON-error path is unreachable for real API errors. The bodyless error
  handler now (a) never echoes the event name Mudlet passes as arg #1 (it
  leaked live as "Last.fm request failed: sysGetHttpError"), (b) redacts the
  request URL from echoed messages (it embeds the API key), and (c) surfaces
  HTTP 401/403 with a credential hint plus the free ListenBrainz path, per
  the source-neutral identity invariant. New tests:
  `tests/test_lastfm_error_surface.py`.
- **Hot-reload preserves user settings:** `scripts/hotreload.py` stashes
  `settings.json` outside the package dir before `uninstallPackage()` (which
  wipes it on Mudlet 5.1.2) and restores it after `installPackage()`, so
  credentials and source selection survive every reload.
- **Release workflow credential (`scripts/create_release.py`):** the
  automatic workflow token is rejected by api.github.com with HTTP 401 on
  this repo's release runs (6/6, 2026-12-19 — first contact: earlier
  releases were cut locally). Release creation now authenticates with the
  maintainer PAT via the `RELEASE_TOKEN` repo secret, keeping the automatic
  token as fallback; the token check prints its verdict plus token length,
  so empty vs. rejected credentials are one log read apart.

## [0.3.0-alpha] - 2026-12-18

### Added
- **First-run onboarding (`src/scripts/04_onboard.lua`):** `sysInstallPackage`
  prints the two-step getting-started guide (`!npconfig set user <you>`, then
  `!np`) exactly once per install — display-only, never fetches, never
  announces, never emits MUD traffic (alias-triggered invariant holds).
- **CI verification gate (`.github/workflows/verify.yml`):** every push/PR
  runs the full `verify.sh` suite — unittest discovery, build, archive
  structure checks, and luacheck (Lua 5.1 via luarocks) on a GitHub runner.
- **`SECURITY.md`:** private disclosure path plus the package's credential
  handling guarantees (profile-local keys, masked display, HTTPS-only,
  owner-gated HTTP).
- **`.coderabbit.yaml`:** CodeRabbit review configuration (chill profile,
  build artifacts excluded) for the public repo.
- **GitHub Releases:** tagged releases ship `nowplaying.mpackage` as a
  release asset — one-click install from any Mudlet client.

## [0.2.2-alpha] - 2026-12-18

### Changed
- Announce lines now begin with a state-aware marker: `[Now Playing]` for a
  track that is playing right now, `[Last Played]` for the recent-track
  fallback (replacing the former `(last played)` prefix).

## [0.2.1-alpha] - 2026-12-18

### Added
- **`!np help`** — prints the full command reference (the announce aliases,
  `refresh`, and the whole `!npconfig` surface). Also accepts `!np ?`. Help is
  available even before the package is configured and never announces a track.

### Changed
- `!np help` / `!np ?` short-circuit in `NP.announceNow()` ahead of the
  configured/fetch path; previously an unrecognised `!np` argument fell through
  to a refresh-and-announce.

## [0.2.0-alpha] - 2026-12-18

### Added
- **ListenBrainz detection source (`src/scripts/03_listenbrainz.lua`)** —
  free default backend: public `playing-now` read with a most-recent-listen
  fallback (`(last played)` prefix), no API key or subscription required.
  Sends the User-Agent header MetaBrainz requires, stays well under its
  rate limit (alias-triggered only + 2-minute cache), and handles the
  `{"code":404,"error":"Cannot find user: …"}` shape with a username hint.
- **Source selection:** `!npconfig set source listenbrainz|lastfm` (default
  `listenbrainz`); `!npconfig show` reports the active source; `backend`
  accepted as an alias.
- `NP.activeSource()` router; `NP.listenbrainz` sub-namespace registered at
  boot alongside `NP.lastfm`.

### Changed
- HTTP handlers are now owner-gated via `NP.http.owner` — Last.fm and
  ListenBrainz can never cross-talk on the shared `sysGetHttp*` /
  `sysDownload*` events.
- `NP.isConfigured()` is source-aware: ListenBrainz needs a username only;
  the API key is required only for the Last.fm source.
- `!np` unconfigured/refresh messaging is source-aware ("Checking
  ListenBrainz..." etc.).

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