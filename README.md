# 🎵 NowPlaying
### Alias-triggered now-playing announcements for MUDs

[![Version](https://img.shields.io/badge/version-0.1.0--alpha-orange.svg?style=flat-square)](https://github.com/iLPdev/nowplaying/releases)
[![Mudlet Engine](https://img.shields.io/badge/Mudlet-4.16+-blue.svg?style=flat-square)](https://www.mudlet.org)
[![License: GPL-3.0](https://img.shields.io/badge/License-GPL--3.0-green.svg?style=flat-square)](LICENSE)
[![Verification Harness](https://img.shields.io/badge/tests-passing-brightgreen.svg?style=flat-square)](tests/)

Type `!np` in Mudlet and your currently-scrobbling track gets announced on
the channel you choose. Detection is powered by **Last.fm** — it works with
whatever you play through anything that scrobbles (Spotify, Apple Music,
YouTube Music, Tidal, mpv scrobblers, …). The package is deliberately
source-neutral: it reports *what is playing*, not any one player.

**Nothing is ever announced automatically.** Announcements only happen when
you type the alias, so they never feel like spam to other players.

## Install

1. Grab `build/nowplaying.mpackage` (or a release asset once published).
2. In Mudlet: *Packages → Install* (or drag the file onto Mudlet).

## First-time setup

Get an API key at <https://www.last.fm/api/account/create>, then in-game:

> **Heads up (Dec 2026):** Last.fm now requires a **Pro subscription** to
> create API keys and to use any read method — including
> `user.getRecentTracks`, which `!np` relies on. Free-account keys can
> still scrobble, but `!np` will report error 33 ("Pro Required") until
> the key's account subscribes.

```
!npconfig set key ***
!npconfig set user <your-lastfm-username>
```

Optional tuning:

```
!npconfig set channel gossip          -- say | gossip | emote | display (local-only)
!npconfig set template {artist} — {title}   -- placeholders: {artist} {title} {album}
!npconfig show                        -- review current settings (API key masked)
```

Settings live profile-locally (`~/.config/mudlet/profiles/<profile>/nowplaying/`)
and are never part of the package.

## Aliases

| Alias | What it does |
|---|---|
| `!np`, `!song`, `!nowplaying` | Announce the current track on the configured channel |
| `!np refresh` | Force a fresh Last.fm fetch before announcing |
| `!npconfig show / set / unset / reset / help` | Configure credentials, channel, template |

## How it works

- On `!np`, the package queries Last.fm `user.getRecentTracks` (limit 1) and
  checks the `@attr nowplaying="true"` flag. If nothing is actively
  scrobbbling, it falls back to your most recent scrobble prefixed with
  `(last played)`.
- Results are cached for 2 minutes, so repeat `!np` calls are instant;
  `!np refresh` bypasses the cache.
- On-demand fetch only — no background polling, no timers, no automatic
  MUD traffic.
- HTTP uses Mudlet 5.x's event-based `getHTTP` with a `downloadFile`
  fallback for older clients.

### Requirements & caveats

- Your scrobbles must be enabled on the service you listen through.
- Last.fm API **reads require a Pro subscription** on the key's account
  (since 1 Dec 2026); free keys are scrobble-write only.
- Last.fm "now playing" can lag real playback by a few seconds.
- Music only for now (see Roadmap).

## Roadmap

- [x] **v0.1** — Last.fm music detection, alias-triggered announcements
- [ ] **ListenBrainz source** — free, open alternative now that Last.fm
  reads require a Pro subscription (Dec 2026)
- [ ] Local video/media detection (OS media API helper, filename parsing)
- [ ] Additional scrobble/last.fm-adjacent sources

## Development

```
./scripts/verify.sh     # tests + build + archive checks (the gate)
./scripts/hotreload.py  # green build -> live reinstall in your Mudlet session
python3 build.py        # build build/nowplaying.mackage only
```

See `AGENTS.md` for repo invariants and `CHANGELOG.md` for history.

## License

GPL-3.0 — see [LICENSE](LICENSE).