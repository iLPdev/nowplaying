# Beta — Manual Criteria Checklist

Companion to `ROADMAP.md`. Run once per release candidate on a live Mudlet
5.x session, in a clean test profile. Every expected output below is quoted
from the shipped code — anything that differs is a criteria failure.

Setup: install the CI-built `nowplaying-<version>.mpackage` (GitHub release
asset, not a local build) into a **fresh test profile** via drag-and-drop or
the Package Manager (Alt+O).

> **Walk status:** criterion 1 fully verified and criterion 2's ListenBrainz
> path live-verified on the CI asset `nowplaying-0.3.1-alpha.mpackage`
> (Mudlet 5.1.2). The walk on the local `0.3.2-alpha` build verified the
> criterion 3 load-time hint (exactly one line) and `!np help`, and found
> one defect: the ListenBrainz bodyless-404 path leaked the raw event name
> (`sysGetHttpError`) for an unknown user — fixed pre-tag with a 404
> unknown-user branch and a regression test. Re-test the fake-user path on
> the rebuilt artifact; official CI asset follows the `v0.3.2-alpha` tag.

## 1. Config schema frozen

Judgment criterion — no machine gate.

- [x] No `settings.json` format change or `!npconfig` breakage since the last
      release (check CHANGELOG for breaking config entries).
- [x] `!npconfig show` keys stable: user, source, key, channel, template.
- [x] A config written by the previous release loads without `!npconfig reset`
      churn.

## 2. Both sources live-verified

### Environment

- [x] Mudlet 5.x — tested on 5.1.2 (Ubuntu 26.04.1, Qt 6.11.3).
- [x] HTTP contract holds: `getHTTP` raises `sysGetHttpDone` /
      `sysGetHttpError`; no callback form used.

### ListenBrainz (free default)

- [x] `!npconfig set user <real-username>` accepted.
- [x] `!np` announces the current/recent track (or the human-readable
      "not listening" path if the account is idle — not an error).
- [ ] Rapid double `!np` does not cross-fire responses (owner-gated
      `NP.http.owner`).

### Last.fm (Pro)

> Since 2026-12-01 Last.fm requires a Pro subscription for API-key creation
> and for all read methods; blocked calls arrive as `{"error": 33,
> "message": "Pro Required"}`. A non-Pro key cannot be obtained, so the
> happy path is not live-verifiable — it stays covered by the unit tests.
> The live checks below need no subscription.

- [ ] `!npconfig set source lastfm` + `!npconfig set key ***` accepted.
- [ ] `!npconfig show` masks the key to the last 4 chars.
- [ ] Garbage key → HTTP 401/403 bodyless path: "the API key is invalid, or
      read access needs a Pro subscription" + the free ListenBrainz switch
      hint; never a raw stack trace or the Mudlet event name.
- [ ] Old free (non-Pro) key → error 33 path: "Last.fm now requires a Pro
      subscription for API read" + README pointer, credentials flagged fine.
- [ ] ~~`!np` announces via Last.fm~~ — N/A live (paywalled); unit-tested.

### Announce channels

- [x] Default channel is `display`: `!np` output stays local, zero MUD
      traffic.
- [ ] `!npconfig set channel say` (test in a controlled MUD) routes the
      announcement through `say`.
- [ ] `!npconfig reset` returns to defaults; settings file is
      profile-local (`getMudletHomeDir()/nowplaying/settings.json`).

## 3. Onboarding solid

Zero tribal knowledge: a first-time user follows only printed hints.

- [ ] Fresh install prints the onboarding banner: thanks + two-step guide
      (`!npconfig set user <username>` then `!np`) + channel note +
      `!np help` / `!npconfig show` pointers.
- [ ] While unconfigured, each script load prints one line:
      `[NowPlaying] Not configured yet — start with: !npconfig set user <username>`
      and nothing else (no MUD traffic).
- [ ] `!np` while unconfigured → human-readable prompts covering: set user,
      set key, or `!npconfig set source listenbrainz`.
- [x] `!np help` lists: show, set, unset, reset; plus the first-time pointer.
- [ ] Unknown user → error hints `'!npconfig set user <name>'`, no stack.
- [ ] Reinstall in the same Mudlet runtime does not stack duplicate banners
      (per-install guard) and reinstall still shows the banner once.

## Sign-off

| Criterion | Pass | Mudlet version | Date | Notes |
|---|---|---|---|---|
| 1. Config schema frozen | | | | |
| 2. Both sources live-verified | | | | |
| 3. Onboarding solid | | | | |

All three pass → the beta release is cut (version per semver at promotion,
CI builds the prerelease). External-validation criterion stays open until real
users arrive — the Mudlet Package Repository submission
(https://packages.mudlet.org/upload) is the planned route.