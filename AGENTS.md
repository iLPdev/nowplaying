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
- Never hand-build or hand-upload release assets. The CI-built asset is the
  only sanctioned artifact: it is byte-identical to the tagged tree by
  construction.
- Stage promotion follows the engineering-protocol Pre-Release Lifecycle
  standard: `0.9.0-beta` is the feature-complete milestone (testing/polish),
  `1.0.0` the first stable tag. The written beta exit criteria live in
  `ROADMAP.md` (the horizon document; the README points to it).

## CI Automation (Dependabot)
- `.github/workflows/dependabot-auto-merge.yml` squash-merges Dependabot PRs
  only when every CI check completes with no failures (verify must pass) AND
  CodeRabbit's review check concludes `success` — the verification-gate
  invariant extended to bot PRs. It never merges on a skipped or missing
  CodeRabbit review.
- CodeRabbit skips bot-authored PRs by design ("Bot user detected"); the
  workflow re-requests a review from `coderabbitai` as the documented
  trigger. If the review still doesn't run, the workflow fails loudly with
  manual-trigger instructions; a human then checks "Trigger review" (or
  comments `@coderabbitai review`) and re-runs the workflow via
  `workflow_dispatch` with the PR number.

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
- **Mudlet 5.x `send()` shim:** keep the boot-time wrapper in `00_init.lua`
  (guarded by `NP._sendCompat`); all sends go through the one-arg form.

## Versioning & Docs (Zero-Lag Rule)
- SemVer synchronous pre-release: `0.x.y-alpha`. Every version change updates
  in the same commit: `mfile`, `src/scripts/00_init.lua` (`NP.version`),
  `README.md` badge, and `CHANGELOG.md` (Keep a Changelog format).
- Conventional Commits; `git push` in the same turn when a remote exists.