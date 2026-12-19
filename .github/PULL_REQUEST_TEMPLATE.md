<!-- Thanks for the PR! Keep it focused: one concern per PR. -->

## What & why

<!-- One paragraph: what changes and why. -->

## Invariants checklist (see AGENTS.md)

- [ ] `./scripts/verify.sh` passes green
- [ ] No auto-announce on track change, no timer polling, no background MUD traffic introduced
- [ ] No credentials or secrets anywhere in `src/` (settings stay profile-local)
- [ ] New aliases have a matching `src/aliases/<name>.lua` handler
- [ ] HTTP handlers owner-gated via `NP.http.owner` (if touched)
- [ ] `CHANGELOG.md` updated per Keep a Changelog format
- [ ] If the version changed: `mfile`, `NP.version` (`src/scripts/00_init.lua`), README badge, and `CHANGELOG.md` updated in the same commit (Zero-Lag Rule)