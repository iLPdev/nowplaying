# ROADMAP — nowplaying

Horizon tracking per the engineering-protocol documentation triad
(`README.md` + this file + `CHANGELOG.md`; updated in the same commit as any
user-facing change).

## Pre-Release Lifecycle (engineering-protocol standard)

| Version | Stage |
| ------- | ----- |
| `0.1.0-alpha` | Initial foundation / prototype |
| `0.x.0-alpha` | Active feature development (MINOR bump) |
| `0.x.y-alpha` | Bug fixes, backwards-compatible maintenance (PATCH bump) |
| `0.x.y-beta` | **Feature-complete milestone: testing and polish** — version number per semver at promotion, never pre-pinned |
| `1.0.0` | First stable public production release |

Current stage: **alpha — active feature development** (`0.3.3-alpha`).

## Beta exit criteria

"Feature-complete" for nowplaying means ALL of the following:

1. **Feature set settled, config frozen.** Nothing scheduled that would break
   the `settings.json` shape or the `!npconfig` surface; no more
   "format changed — run `!npconfig reset`" releases.
2. **Both sources verified live.** ListenBrainz (free default) and Last.fm
   (Pro) each verified against the supported Mudlet version(s); HTTP contract
   (`sysGetHttpDone`/`sysGetHttpError`, owner-gated handlers, `downloadFile`
   fallback) re-verified.
3. **Onboarding solid.** Fresh install → `!npconfig set user <you>` → `!np`
   works without tribal knowledge; every error surface (bad key, Last.fm Pro
   wall, unknown ListenBrainz user) is human-readable with a credential hint.
4. **Verification gate green.** `./scripts/verify.sh` passes with tests
   covering source routing, config persistence/masking, and announce gating.
5. **Clean alpha streak.** ≥2 consecutive `-alpha` releases whose CHANGELOGs
   contain only Added/Changed/Fixed — no breaking renames, no reset churn.
6. **External validation.** At least one non-author install, issue, or PR —
   the package survives contact with someone else's Mudlet profile.

Promotion mechanics (already in place): one commit bumping `mfile`,
`NP.version` in `src/scripts/00_init.lua`, the README badge, and
`CHANGELOG.md` (Zero-Lag rule), then tag the beta version — per semver at
promotion time (the next appropriate number from the current `0.x`), never
pre-pinned. CI builds the `.mpackage`, marks the release prerelease, and
generates notes from the CHANGELOG. GA is the first suffix-less tag after
polish.

The machine-checkable subset (criteria 4–6) is evaluated by
`scripts/beta_status.py` (public GitHub API; `--cron` mode speaks only when
beta-ready, network failures degrade to "unknown"). A weekly Hermes watch
runs it, so promotion never passes unnoticed; criteria 1–3 stay manual
judgment calls.

## Deferred — not in alpha scope

- **Local video/media detection** (OS media API helper, filename parsing) —
  deferred until after alpha at the earliest; earliest revisit is the
  beta milestone. It would need a new detection sibling behind
  `NP.activeSource()`; deliberately out of scope while the scrobble-service
  path is still settling.
- **Additional scrobble/last.fm-adjacent sources** — placeholder for a third
  detection backend beyond Last.fm/ListenBrainz (e.g. another scrobbling
  service, slotted beside `NP.lastfm`/`NP.listenbrainz` per the
  source-neutral identity invariant). No concrete candidate exists; the
  ListenBrainz slot already filled the "second source" need, so this stays
  unscheduled until a real candidate emerges.
- **Mudlet 4.x compatibility** — only if needed; 5.x is the verified target.

## Completed

- [x] **v0.1** — Last.fm music detection, alias-triggered announcements
- [x] **v0.2** — ListenBrainz source (free default) beside Last.fm (Pro)
- [x] **v0.3** — first-run onboarding, CI verification, public release hygiene