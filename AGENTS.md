# AGENTS.md — nowplaying

Repo-specific invariants for the NowPlaying Mudlet package. This package is
fully independent: it targets the general Mudlet end-user public, carries no
dependency on, code from, or namespacing shared with any other package.
Global engineering invariants live in the engineering-protocol skill; this
file governs this repo only.

## Build & Manifest
- Python-driven build: `python3 build.py`; output is `build/nowplaying.mpackage`.
- Manifest is `mfile` (JSON): package `nowplaying`, version `0.x.y-alpha`.
- Aliases: `src/aliases/aliases.json` entries MUST have a matching
  `src/aliases/<name>.lua` handler (embedded as the alias script at build
  time). Alias scripts read matches via the global
  `matches` table (`matches[2]` = first capture group).
- Lua style gate: `.luacheckrc` at repo root; keep it authoritative.
- Per-file organization standard: `docs/CODE_STRUCTURE.md` (shared with nfs
  and future Mudlet packages); enforced by `tests/test_code_structure.py`
  at gate time — header banner, `NP = NP or {}` guard, scripts.json
  registration. New modules must follow the canonical skeleton.

## Verification Gate
- `./scripts/verify.sh` is the single command gate: unittest discovery over
  `tests/`, `build.py` compile, `.mpackage` archive structure checks,
  luacheck when installed.
- Nothing ships or commits until verify.sh is fully green. After a green
  build, run `./scripts/hotreload.py` to push into the live Mudlet session.

## Release (tag-triggered, CI-built)
- Pushing a `v*` tag runs `.github/workflows/release.yml`: verify gate →
  build → stage `nowplaying-<version>.mpackage` + `SHA256SUMS.txt` →
  `gh release create` (marked prerelease for `-alpha`/`-beta`/`-rc` tags).
- Release notes come from `CHANGELOG.md` via `scripts/release_notes.py
  <version>` — never hand-written, never divergent.
- Release tags MUST be SSH-signed annotated tags. Build-host config (verified
  2026-12-28): `gpg.format ssh`, `user.signingkey ~/.ssh/id_ed25519.pub`,
  `gpg.ssh.allowedSignersFile ~/.ssh/allowed_signers`, `tag.gpgSign true`.
  Before pushing, confirm the tag object carries an SSH signature block
  (`git cat-file tag <tag> | grep "BEGIN SSH SIGNATURE"`) and verifies
  (`git tag -v <tag>`; note `-v` alone also accepts OpenPGP, and the "for
  <email>" line comes from allowed_signers, not the tagger identity).
  Unsigned or lightweight tags make the CI-built release show an **Unverified**
  badge. Repair procedure: `github-auth` skill, Step 7.
- Never hand-build or hand-upload release assets. The CI-built asset is the
  only sanctioned artifact: it is byte-identical to the tagged tree by
  construction.
- Stage promotion follows the engineering-protocol Pre-Release Lifecycle
  standard: the beta stage is the feature-complete milestone (testing/polish),
  `1.0.0` the first stable tag. The beta version number is per semver at
  promotion time — never pre-pinned (`0.9.0` was a placeholder, not a
  commitment). The written beta exit criteria live in
  `ROADMAP.md` (the horizon document; the README points to it).

## CI Automation (Dependabot)
- `.github/workflows/dependabot-auto-merge.yml` squash-merges Dependabot PRs
  once every CI check completes with no failures (verify must pass) — the
  verification-gate invariant extended to bot PRs. It never merges while any
  check is pending or failed.
- Its trigger is `pull_request`, never `pull_request_target`: GitHub blocks
  the latter by default in public repos since 2026-12-02 (runs die with
  `startup_failure`, zero jobs). Dependabot branches are same-repo, so
  `pull_request` still gets a write-capable token.
  `tests/test_workflow_triggers.py` enforces this repo-wide.
- CodeRabbit is intentionally not a gate for bot PRs: it skips them by design
  ("Bot user detected") and seat assignment is paywalled, so a review
  requirement would deadlock every Dependabot PR. Its `skipped` check is
  ignored by the gate (neither failed nor pending).
- CodeRabbit *auto*-review is platform-blocked on this repo: since ~2026-11-30
  CodeRabbit skips automatic reviews on public repositories with fewer than
  10 stars (nowplaying: 0 stars); `.coderabbit.yaml`'s `auto_review.enabled`
  cannot override that. Manual commands are NOT blocked, so
  `.github/workflows/coderabbit-trigger.yml` posts `@coderabbitai full review`
  on every non-bot, non-draft PR open (incremental `@coderabbitai review` on
  each push). The comment is posted with the `CODERABBIT_TRIGGER_TOKEN` repo
  secret (maintainer PAT), because CodeRabbit ignores commands from
  github-actions[bot] (live-verified on PR #28); the job runs with
  `permissions: {}`. Bot PRs are excluded (CodeRabbit skips bot authors;
  seats are paywalled).
- Review-visibility fallback: fork PRs get no secrets, so the trigger warns
  and skips there — if a PR shows no CodeRabbit review ~10 minutes after
  opening, comment `@coderabbitai review` (or tick "Trigger review" in
  CodeRabbit's status comment). CodeRabbit's review comments notify the PR
  author via GitHub; that notification is the standing "review landed"
  signal.
- `workflow_dispatch` (with a PR number) backfills or re-runs the gate for a
  given PR.

## Runtime Invariants (non-negotiable)
- **Alias-triggered only.** Never auto-announce on track change, never poll
  on a timer, never send MUD traffic from a background path. Spam protection
  is a feature, not a toggle.
- **Source-neutral identity.** The package reports "whatever is playing"
  (ListenBrainz free default + Last.fm for Pro users today). Future media
  sources slot in beside `NP.lastfm` / `NP.listenbrainz` as sibling modules
  behind `NP.activeSource()`; shared `sysGetHttp*` handlers must be
  owner-gated via `NP.http.owner`; never rename or fragment the package.
- **HTTP contract (live-verified Mudlet 5.1.2):** `getHTTP(url, headers)`
  raises `sysGetHttpDone` / `sysGetHttpError` — there is NO callback form on
  5.x (a function as arg #2 throws). `downloadFile(dest, url)` +
  `sysDownloadDone` / `sysDownloadError` is the fallback path. `openHttps`
  and `query` do not exist. Event argument positions vary by version:
  always parse handler args defensively (scan strings, pick the JSON body).
- **JSON:** Mudlet bundles lua-yajl — use `yajl.to_value` / `yajl.to_string`.
  No vendored parser.
- **Last.fm errors** arrive as HTTP 400 + `{"error":…,"message":…}` JSON for
  bad keys; surface the message plus a credential hint, never a raw stack.
- **Credentials are profile-local:** `getMudletHomeDir()/nowplaying/settings.json`.
  Never in the repo, never in defaults, never echoed unmasked (mask to last
  4 chars).
- **Mudlet 5.x `send()` — explicit second argument, never a global
  wrapper:** `send(command, showOnScreen)` throws when the second argument
  is omitted, so every `send()` call in `src/` passes `false` explicitly
  (`send(cmd, false)`; tests enforce repo-wide). Never replace the
  profile-wide `send` from a package — that changes unrelated scripts'
  calls and survives package removal (Greptile F2, PR #1026; the old
  `NP._sendCompat` boot shim was removed in 0.3.4-alpha).

## Versioning & Docs (Zero-Lag Rule)
- SemVer synchronous pre-release: `0.x.y-alpha`. Every version change updates
  in the same commit: `mfile`, `src/scripts/00_init.lua` (`NP.version`),
  `README.md` badge, and `CHANGELOG.md` (Keep a Changelog format).
- Conventional Commits; `git push` in the same turn when a remote exists.