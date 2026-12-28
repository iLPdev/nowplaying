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
3. **Idempotency guards** — every script file's first code line is its
   package-root guard: `<Root> = <Root> or {}` (in NowPlaying,
   `NP = NP or {}`). The rule is package-neutral on purpose: this standard
   is shared with nfs and future packages, and each carries its own root
   namespace. A module that writes into a sub-namespace
   (`<Root>.<mod>.<field>`) guards that sub-namespace before its first
   write: `<Root>.<mod> = <Root>.<mod> or {}`. The guards keep namespace
   tables alive across hot-reloads and make table creation safe under any
   load order; they do NOT preserve transient runtime state (e.g. an
   in-flight-fetch flag or a pending announcement set before a reload of
   `00_init.lua`) — modules own that state explicitly.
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

## In-Code Documentation

The file skeleton above is only half the standard. Comments inside the code
carry the rest, in order of value:

1. **External-contract comments** — the MUD server and external services are
   undocumented or version-unstable APIs. Record payload shapes,
   version-dependent behavior, and stale-state quirks at the point where they
   are handled: `01_lastfm.lua:11-16` documents the Mudlet 5.x HTTP contract
   (`getHTTP` raises `sysGetHttpDone`/`sysGetHttpError`; no callback form on
   5.x; event argument positions are version-dependent, so handlers parse
   their arguments defensively). These are load-bearing documentation, not
   decoration.
2. **Traceability references** — non-obvious decisions point at their source
   of truth: a `Spec NNN` in spec-driven repos (nfs), or the live verification
   or constraint that forced the design here (`HTTP contract (live-verified on
   Mudlet 5.1.2)`, `01_lastfm.lua:11`; the stale-track fresh-cache-window
   rationale, `00_init.lua:20-23`).
3. **Contract doc-comments** — `---` comments on functions state the contract
   callers can rely on: return values, nil behavior, ordering guarantees
   (`--- Drop cached state and any in-flight fetch when the listening
   identity changes: a stale track must never be announced for the previous
   account...`, `00_init.lua:20-23`; `--- True when the active source has
   everything it needs...`, `:99-100`). Document guarantees and edge cases,
   not mechanics.
4. **Boundary/invariant comments at the point of risk** — the comment sits
   where the mistake would happen: `this module never sends anything to the
   MUD and never polls on a timer` (`01_lastfm.lua:7`) pins the module's
   boundary against future "helpful" polling.

Conventions:

- **Why, never what.** A comment restating code is noise; a comment explaining
  a constraint or a decision is gold.
- **Zero-lag applies to comments.** A comment that contradicts the code is
  worse than no comment — update or delete it in the same commit that changes
  the behavior.
- **No commented-out dead code.** Git history owns that.
- **Deferred work is `TODO(<ref>): <what>`** — grep-able and traceable
  (`grep -rn "TODO(" src/`), where the ref is a spec, issue, or upstream
  constraint. The repo currently carries zero TODOs; when you defer something,
  name what will resolve it.
- **Documentation lives in version-controlled `src/`.** Comments typed inside
  Mudlet's script editor are build artifacts of the repo, never the source of
  truth — nothing docs-only ships that isn't in git.

## Enforcement

`tests/test_code_structure.py` asserts rules 1, 3, and 8 for every module at
gate time. Rules 2, 4–7 are review-time conventions; the header/design-notes
pattern makes them discoverable.

## Versioning

This file is documentation — changes to it need no version bump (non-
user-facing). Adding a module that *implements* this standard is a normal
`feat:` change under the repo's SemVer rules.