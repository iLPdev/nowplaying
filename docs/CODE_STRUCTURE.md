# CODE_STRUCTURE — Per-File Organization Standard (Mudlet Packages)

The canonical per-file structure standard for every Mudlet package in this
ecosystem: **nowplaying**, **nfs**, and any package created in the future.
It is codified from the conventions every module already follows (verified
2026-12-28) and is enforced mechanically by `tests/test_code_structure.py`
inside the `./scripts/verify.sh` gate — a new module missing the header,
guard, or manifest registration fails the build.

Mudlet has no module system: package scripts concatenate into one profile,
`require` is unreliable in the sandbox, and hot-reload re-executes files.
The single-namespace global plus numbered load order **is** the module system,
so this document treats those as structural requirements, not style.

## Canonical file skeleton

```lua
-- =============================================================================
-- <Package> :: <NN>_<module> — <Title> (Spec NNN)
-- Author: <author> | <repo URL>
-- Responsibility: <one line — what this file owns>
-- =============================================================================
-- <Design notes: prose block. What this module owns, ownership boundaries with
-- sibling modules, key design decisions and WHY, cross-module contracts,
-- known gotchas. Explain reasoning, not code.>

-- Idempotency guard (first code line — safe under hot-reload, any load order)
PKG = PKG or {}
PKG.<module> = PKG.<module> or {}   -- only when this module owns a sub-namespace

local <ALIAS> = PKG.<module>        -- module-local alias for call-site brevity

-- === Section 1: <name> ===
...

-- === Section N: <name> ===
```

NowPlaying examples: `src/scripts/00_init.lua:1-5` (banner),
`src/scripts/03_listenbrainz.lua:19-20` (root + sub-namespace guards).

## Rules

1. **Header banner** — two `-- ===...===` rule lines, title line
   `-- <Package> :: <module> — <Title>` with the spec reference when the
   module implements one, and an `Author:` line. All within the first 10
   lines (`Author:` within 40).
2. **Design notes** — prose block after the banner. Owns the *why*:
   responsibilities, boundaries with sibling modules, decisions, gotchas
   (`01_lastfm.lua:5-15` is the reference example — HTTP contract notes,
   defensive-arg parsing rationale).
3. **Idempotency guards** — every script file opens with `NP = NP or {}` as
   its first code line. A module that owns a sub-namespace (`NP.<mod>`)
   guards it too: `NP.<mod> = NP.<mod> or {}`. This is what makes
   hot-reloads and any load order safe.
4. **Reload-safe identifiers** — named functions, triggers, and timers over
   anonymous closures, so a reload replaces state instead of stacking it.
5. **Numbered load order** — `NN_name.lua` filenames are the dependency
   order; `scripts.json` registration order must match. `00_init.lua` owns
   the package version string and bootstrap.
6. **Section banners** — files over ~300 lines use numbered
   `-- === Section N: <name> ===` banners.
7. **Pure test seams** — where a module parses or normalizes data, keep the
   logic in pure string-level functions and document them in the header for
   headless unit tests (cf. `NP.lastfm.parse`, `NP.lastfm._text`).
8. **Manifest completeness** — every `src/scripts/*.lua` is registered in
   `scripts.json`; every `src/aliases/*.json` entry has a matching
   `<name>.lua` handler (embedded as the alias script at build time; alias
   scripts read matches via the global `matches` table).
9. **Lint authority** — `.luacheckrc` at repo root stays authoritative; no
   per-file lint disables without a spec note.

## Enforcement

`tests/test_code_structure.py` asserts rules 1, 3, and 8 for every module at
gate time. Rules 2, 4–7 are review-time conventions; the header/design-notes
pattern makes them discoverable.

## Versioning

This file is documentation — changes to it need no version bump (non-
user-facing). Adding a module that *implements* this standard is a normal
`feat:` change under the repo's SemVer rules.