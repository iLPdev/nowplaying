# 🎵 NowPlaying
### Alias-triggered now-playing announcements for MUDs

[![Version](https://img.shields.io/badge/version-0.3.4--alpha-orange.svg?style=flat-square)](https://github.com/iLPdev/nowplaying/releases)
[![Mudlet Engine](https://img.shields.io/badge/Mudlet-5.x-blue.svg?style=flat-square)](https://www.mudlet.org)
[![License: GPL-3.0](https://img.shields.io/badge/License-GPL--3.0-green.svg?style=flat-square)](LICENSE)
[![Verification Harness](https://img.shields.io/badge/tests-passing-brightgreen.svg?style=flat-square)](tests/)
[![Copyleft](https://img.shields.io/badge/copyleft-%C9%94%202026%20iLPdev%20(Stack)-lightgrey.svg?style=flat-square)](https://github.com/iLPdev/nowplaying)

## Background

I've no idea if this is even remotely useful or desirable to anyone else, but I made this
package primarily as a nostalgic homage to a script I recall using on IRC to pull currently playing
tracks from WinAmp back in the late 1990s.

## Basic Functionality

Type `!np` in Mudlet and your currently-scrobbling track gets announced on
the channel you choose. Detection is powered by **ListenBrainz** (free, no
API key) or **Last.fm** (API key; reads require Pro) — it works with
whatever you play through anything that scrobbles (Spotify, Apple Music,
YouTube Music, Tidal, mpv scrobblers, …). The package is deliberately
source-neutral: it reports *what is playing*, not any one player.

**Nothing is ever announced automatically.** Announcements only happen when
you type the alias, so they never feel like spam to other players.

## Install

1. Grab `nowplaying.mpackage` from the [latest release](https://github.com/iLPdev/nowplaying/releases)
   — or build it yourself with `python3 build.py` (output: `build/nowplaying.mpackage`).
2. In Mudlet: *Packages → Install* (or drag the file onto Mudlet).

## First-time setup

On first install, NowPlaying prints the two-step getting-started guide in
your main window — set your username, then announce. Announcements are
local-only (`display`) until you pick a channel, and while the package is
unconfigured every load prints a one-line reminder of the first step.

**ListenBrainz — free, default.** No API key, no subscription. Create a free
account at <https://listenbrainz.org>, point a scrobbler at it (or use the
official Spotify integration), then in-game:

```
!npconfig set user <your-listenbrainz-username>
```

**Getting your plays there (phone-only).** If you listen on your phone rather
than a desktop, you need a scrobbler to forward plays to ListenBrainz. A
verified option on Android is **Pano Scrobbler** (Play Store, package
`com.arn.scrobble`): it watches playback on the device and forwards each play
to a service you choose — pick **ListenBrainz** and sign in with the account
you'll name above. Every player on the phone (including the Spotify app) then
scrobbles automatically. Confirm plays are landing at
`listenbrainz.org/user/<you>` before running `!np`.

**Last.fm — alternative.** Needs an API key from
<https://www.last.fm/api/account/create>:

> **Heads up (Dec 2026):** Last.fm now requires a **Pro subscription** to
> create API keys and to use any read method — including
> `user.getRecentTracks`, which `!np` relies on. Free-account keys can
> still scrobble, but `!np` will report error 33 ("Pro Required") until
> the key's account subscribes. ListenBrainz has no such wall.

```
!npconfig set source lastfm
!npconfig set key ***
!npconfig set user <your-lastfm-username>
```

Optional tuning:

```
!npconfig set source listenbrainz|lastfm   -- detection backend (default: listenbrainz)
!npconfig set channel gossip          -- say | gossip | emote | display (local-only, the default)
!npconfig set template {artist} — {title}   -- placeholders: {artist} {title} {album}
!npconfig show                        -- review current settings (API key masked)
```

Settings live profile-locally (`~/.config/mudlet/profiles/<profile>/nowplaying/`)
and are never part of the package.

## Aliases

| Alias | What it does |
|---|---|
| `!np`, `!song`, `!nowplaying` | Announce the current track on the configured channel |
| `!np refresh` | Force a fresh fetch from the active source before announcing |
| `!np help` | Show every available command |
| `!npconfig show / set / unset / reset / help` | Configure source, username, channel, template |

## How it works

- On `!np`, the package queries the active source for your recent activity:
  - **ListenBrainz** (default, free): `playing-now` first, falling back to
    your most recent listen — public reads, no key required.
  - **Last.fm**: `user.getRecentTracks` (limit 1), checking the
    `@attr nowplaying="true"` flag.
- Announce lines begin with a `[Now Playing]` or `[Last Played]` marker;
  if nothing is playing right now, the most recent track is used.
- Results are cached for 2 minutes, so repeat `!np` calls are instant;
  `!np refresh` bypasses the cache.
- On-demand fetch only — no background polling, no timers, no automatic
  MUD traffic.
- HTTP uses Mudlet 5.x's event-based `getHTTP` with a `downloadFile`
  fallback for older clients. ListenBrainz requests send the User-Agent
  header MetaBrainz requires; both sources are owner-gated so they can
  never cross-talk on shared HTTP events.

### Requirements & caveats

- Your plays must reach the active service: a scrobbler pointed at
  ListenBrainz, or Last.fm's Spotify integration (configured on the
  Last.fm side, not in Spotify).
- Last.fm API **reads require a Pro subscription** on the key's account
  (since 1 Dec 2026); ListenBrainz reads are free.
- Last.fm "now playing" can lag real playback by a few seconds.
- Music only for now (see Roadmap).

## Roadmap

See [`ROADMAP.md`](ROADMAP.md) for the full horizon, the beta exit
criteria, and deferred items. Local video/media detection is deferred until
after alpha.

**Beta status:** all three manual exit criteria (config frozen, both sources
live-verified, onboarding solid) are signed off — verified live on Mudlet
5.1.2. Last.fm's happy path is paywalled and stays unit-tested rather than
live-verified; the checklist notes which checks ran live vs. unit. See
[`docs/beta-manual-checklist.md`](docs/beta-manual-checklist.md).
The one open gate before beta promotion is external validation: at least one
non-author install, issue, or PR.

## Contributing & Feedback

This package is built in the open and genuinely wants outside eyes on it:

- **Try it.** Install from the [latest release](https://github.com/iLPdev/nowplaying/releases),
  set your ListenBrainz username, type `!np`. If it works on your MUD — or
  breaks in an interesting way — either outcome is valuable. The beta
  promotion gate is literally "at least one non-author install, issue, or
  PR," so a fresh install plus a word about how it went *is* the external
  validation this project needs.
- **Report problems.** Open an
  [issue](https://github.com/iLPdev/nowplaying/issues) with your Mudlet
  version, what you typed, and what you expected vs. what happened. Include
  any error output — NowPlaying is designed to print human-readable
  diagnostics, never stack traces.
- **Suggest features.** Feature requests are welcome as issues. Music is the
  only source today; video/media detection is deliberately deferred — the
  earliest revisit is the beta milestone (see the Roadmap).
- **Send patches.** Pull requests are welcome. Run `./scripts/verify.sh`
  first — the same gate CI enforces — and keep commits Conventional-Commit
  style; see `AGENTS.md` for repo invariants.

Bug reports, feature suggestions, and "I tried it on \<your MUD\>" all count
as external validation — and all of them move the package toward beta.

## Development

```
./scripts/verify.sh     # tests + build + archive checks (the gate)
./scripts/hotreload.py  # green build -> live reinstall in your Mudlet session
python3 build.py        # build build/nowplaying.mackage only
python3 scripts/beta_status.py  # beta readiness checklist (see ROADMAP.md)
```

See `AGENTS.md` for repo invariants and `CHANGELOG.md` for history.
Pull requests are reviewed by CodeRabbit (`.coderabbit.yaml`; draft PRs
are skipped). While the repo has fewer than 10 stars, start a review by
commenting `@coderabbitai review` on the PR; at 10+ stars reviews run
automatically.

## 📜 License & Copyleft

**Copyleft (ɔ) 2026 iLPdev (Stack)**  
Licensed under the **GNU General Public License v3.0 (GPL-3.0)**. See [LICENSE](LICENSE) for details.

*For proprietary licensing, dual-licensing terms, or commercial inquiries, contact iLPdev (Stack).*
