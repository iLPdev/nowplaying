# Beta — Manual Criteria Checklist

Companion to `ROADMAP.md`. Run once per release candidate on a live Mudlet
5.x session, in a clean test profile. Every expected output below is quoted
from the shipped code — anything that differs is a criteria failure.

Setup: install the CI-built `nowplaying-<version>.mpackage` (GitHub release
asset, not a local build) into a **fresh test profile** via drag-and-drop or
the Package Manager (Alt+O).

> **Walk status:** criteria 1 and 3 fully verified and signed off (see the
> sign-off table). Criterion 2 is partial: the ListenBrainz path was
> live-verified on `0.3.1-alpha`; on the rebuilt `0.3.2-alpha` artifact
> (`adc412e`) the fake-user path re-tested clean — the bodyless-404 defect
> it exposed was fixed pre-tag with a regression test (PR #25). The
> owner-gated double `!np` then verified clean on the same artifact
> (second call suppressed, no cross-fire). The Last.fm key paths verified
> clean next: source switch, key save, masked display, and the bodyless
> HTTP 403 garbage-key error (friendly message + hints, no stack, no event
> name). The `channel say` walk then surfaced a dispatcher defect — the
> bare track line was sent as MUD input and Procedural Realms answered "Unknown
> command" — fixed on main (PR #32) and re-verified the same day on a clean
> Procedural Realms profile: the MUD said the track via `say`
> (`You say, '[Last Played] Dirtbag Dan - Lord Knows'`), and the switch-back
> to `display` stayed local with zero MUD traffic. **Criterion 2 complete —
> all three criteria pass.** Next: cut the `v0.3.2-alpha` tag (maintainer
> go-ahead); the official CI asset follows the tag and the Mudlet Package
> Repository submission.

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
- [x] Rapid double `!np` does not cross-fire responses (owner-gated
      `NP.http.owner`) — verified: second call suppressed with
      "Already fetching from ListenBrainz...", single response.

### Last.fm (Pro)

> Since 2026-12-01 Last.fm requires a Pro subscription for API-key creation
> and for all read methods; blocked calls arrive as `{"error": 33,
> "message": "Pro Required"}`. A non-Pro key cannot be obtained, so the
> happy path is not live-verifiable — it stays covered by the unit tests.
> The live checks below need no subscription.

- [x] `!npconfig set source lastfm` + `!npconfig set key ***` accepted —
      live-verified on `0.3.2-alpha`.
- [x] `!npconfig show` masks the key — `NP.maskSecret` keeps the last 4
      chars for longer keys and fully masks keys ≤4 chars (the 3-char test
      key displayed as `****`, never leaked); live-verified.
- [x] Garbage key → HTTP 401/403 bodyless path — live-verified on
      `0.3.2-alpha`: HTTP 403 surfaced as "the API key is invalid, or read
      access needs a Pro subscription" + the `'!npconfig show'` credential
      hint + the free ListenBrainz switch hint; no stack trace, no Mudlet
      event name.
- [ ] ~~Old free (non-Pro) key → error 33 path~~ — N/A live (non-Pro keys
      cannot be created since 2026-12-01); unit-tested.
- [ ] ~~`!np` announces via Last.fm~~ — N/A live (paywalled); unit-tested.

### Announce channels

- [x] Default channel is `display`: `!np` output stays local, zero MUD
      traffic.
- [x] `!npconfig set channel say` (test in a controlled MUD) routes the
      announcement through `say` — verified 2026-12-25 on Procedural
      Realms (Mudlet 5.1.2, clean profile, rebuilt `0.3.2-alpha`
      artifact): `!np` → the MUD said `You say, '[Last Played] Dirtbag Dan -
      Lord Knows'` (last-played fallback — account idle, by design). The
      first walk had surfaced a dispatcher defect (bare line sent as MUD
      input → "Unknown command"); fixed in PR #32 (uniform `<channel>
      <line>` dispatch + `tests/test_dispatch_say.py`). Switch-back to
      `display` verified same session: local echo only, zero MUD traffic.
- [x] `!npconfig reset` returns to defaults; settings file is
      profile-local (`getMudletHomeDir()/nowplaying/settings.json`) — reset
      live-verified; path enforced at `00_init.lua:70-71`.

## 3. Onboarding solid

Zero tribal knowledge: a first-time user follows only printed hints.

- [x] Fresh install prints the onboarding banner: thanks + two-step guide
      (`!npconfig set user <username>` then `!np`) + channel note +
      `!np help` / `!npconfig show` pointers.
- [x] While unconfigured, each script load prints one line:
      `[NowPlaying] Not configured yet — start with: !npconfig set user <username>`
      and nothing else (no MUD traffic).
- [x] `!np` while unconfigured → human-readable prompts covering: set user,
      set key, or `!npconfig set source listenbrainz`.
- [x] `!np help` lists: show, set, unset, reset; plus the first-time pointer.
- [x] Unknown user → error hints `'!npconfig set user <name>'`, no stack —
      re-tested clean on the rebuilt `0.3.2-alpha` artifact (`adc412e`).
- [x] Reinstall in the same Mudlet runtime does not stack duplicate banners
      (per-install guard) and reinstall still shows the banner once —
      verified on the same profile, same runtime.

## Sign-off

| Criterion | Pass | Mudlet version | Date | Notes |
|---|---|---|---|---|
| 1. Config schema frozen | ✓ | 5.1.2 | 2026-12-24 | Verified during the walk (0.3.1 → 0.3.2-alpha) |
| 2. Both sources live-verified | ✓ | 5.1.2 | 2026-12-25 | Complete — ListenBrainz happy path (last-played fallback) + unknown user, owner gate, Last.fm key paths (masking, bodyless 403), `channel say` (PR #32 fix) + `display` switch-back; error-33 + Last.fm happy path N/A live (paywalled; unit-tested) |
| 3. Onboarding solid | ✓ | 5.1.2 | 2026-12-24 | Verified on rebuilt `0.3.2-alpha` (`adc412e`); bodyless-404 defect fixed pre-tag (PR #25) |

All three pass → the beta release is cut (version per semver at promotion,
CI builds the prerelease). External-validation criterion stays open until real
users arrive — the Mudlet Package Repository submission
(https://packages.mudlet.org/upload) is the planned route.