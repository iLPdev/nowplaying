# Beta — Manual Criteria Checklist

Companion to `ROADMAP.md`. Run once per release candidate on a live Mudlet
5.x session, in a clean test profile. Every expected output below is quoted
from the shipped code — anything that differs is a criteria failure.

Setup: install the CI-built `nowplaying-<version>.mpackage` (GitHub release
asset, not a local build) into a **fresh test profile** via drag-and-drop or
the Package Manager (Alt+O).

> **Walk status:** running against the CI asset
> `nowplaying-0.3.1-alpha.mpackage`. Tag `v0.3.1-alpha` (ddb7874) predates
> `dd2675d` (load-time hint prefix fix), so the criterion 3 load-time-hint
> item cannot pass on this asset — it needs the next release (v0.3.2-alpha,
> tag-triggered).

## 1. Config schema frozen

Judgment criterion — no machine gate.

- [x] No `settings.json` format change or `!npconfig` breakage since the last
      release (check CHANGELOG for breaking config entries).
- [x] `!npconfig show` keys stable: user, source, key, channel, template.
- [x] A config written by the previous release loads without `!npconfig reset`
      churn.

## 2. Both sources live-verified

### Environment

- [ ] Mudlet 5.x (live-verified against 5.1.2; note the version tested).
- [x] HTTP contract holds: `getHTTP` raises `sysGetHttpDone` /
      `sysGetHttpError`; no callback form used.

### ListenBrainz (free default)

- [x] `!npconfig set user <real-username>` accepted.
- [x] `!np` announces the current/recent track (or the human-readable
      "not listening" path if the account is idle — not an error).
- [ ] Rapid double `!np` does not cross-fire responses (owner-gated
      `NP.http.owner`).

### Last.fm (Pro)

- [ ] `!npconfig set source lastfm` + `!npconfig set key ***` accepted.
- [ ] `!npconfig show` masks the key to the last 4 chars.
- [ ] `!np` announces via Last.fm.
- [ ] Bad key → HTTP 400 path surfaces Last.fm's message plus a credential
      hint ("check your credentials with '!npconfig show'"), never a raw
      stack trace.
- [ ] Pro-wall path suggests switching: `!npconfig set source listenbrainz`.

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