# Security Policy

## Supported versions

| Version        | Supported           |
| -------------- | ------------------- |
| 0.x (alpha)    | best effort         |

## Reporting a vulnerability

Please report security issues **privately** via GitHub private vulnerability
reporting: <https://github.com/iLPdev/nowplaying/security/advisories/new>.
Do not file public issues for exploitable problems.

Issues that matter most here:

- anything that could make the package emit unwanted MUD traffic (the package
  is alias-triggered-only by design — any background traffic is a bug);
- anything that could leak a user's Last.fm API key or username;
- anything that could spam other players on a MUD.

## Credential handling (design guarantees)

- Last.fm API keys live **profile-locally** at
  `getMudletHomeDir()/nowplaying/settings.json` — never in the repo, never in
  package defaults, never echoed unmasked (`!npconfig show` masks to the last
  4 characters).
- Credentials are only ever sent to the configured source's own API over
  HTTPS (Last.fm). ListenBrainz reads are public and send no credentials.
- All HTTP is owner-gated (`NP.http.owner`) and alias-triggered only: no
  polling, no timers, no background paths.

## Scope

This package runs inside Mudlet alongside your MUD session. It has no server
component and collects no analytics.