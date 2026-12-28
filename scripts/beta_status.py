#!/usr/bin/env python3
"""
NowPlaying :: Beta-Readiness Checker
Author: iLPdev (Stack) | https://github.com/iLPdev/nowplaying

Evaluates the machine-checkable subset of the beta exit criteria
(see ROADMAP.md) and prints a PASS/FAIL/MANUAL checklist.

GitHub reads use the unauthenticated public API (the repo is public);
network failures degrade to "unknown", never to a false pass.

Usage:
    python3 scripts/beta_status.py            # full checklist (exit 0 iff all machine criteria pass)
    python3 scripts/beta_status.py --cron     # print ONLY when beta-ready; silent otherwise
"""

import json
import os
import re
import subprocess
import sys
import urllib.request

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO_ROOT, "scripts"))
from release_notes import extract as changelog_section  # noqa: E402

GH_REPO = "iLPdev/nowplaying"
OWNER = "ilpdev"
# Bots (dependabot[bot], github-actions[bot], ...) are not external
# validation — the criterion is contact with a real person's profile.
BOT_SUFFIX = "[bot]"
# Keep a Changelog maintenance-only sections; Removed/Deprecated/anything
# else in a release section means the config/schema churned -> streak break.
MAINTENANCE_SECTIONS = {"Added", "Changed", "Fixed"}
STREAK_LEN = 3


def git(*args):
    return subprocess.run(
        ["git", *args], capture_output=True, text=True, cwd=REPO_ROOT
    ).stdout.strip()


def gh_get(path):
    req = urllib.request.Request(
        "https://api.github.com" + path,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "nowplaying-beta-status",
        },
    )
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.load(r)


def alpha_tags():
    """Local -alpha tags, newest first by semver."""
    def key(t):
        m = re.match(r"v(\d+)\.(\d+)\.(\d+)", t)
        return tuple(int(x) for x in m.groups()) if m else (0, 0, 0)

    tags = [t for t in git("tag", "-l", "v*-alpha").splitlines() if t.endswith("-alpha")]
    return sorted(tags, key=key, reverse=True)


def check_ci_gate():
    """Machine: latest GitHub Actions run on main completed successfully."""
    try:
        runs = gh_get(f"/repos/{GH_REPO}/actions/runs?branch=main&per_page=1")
    except Exception as exc:  # network/rate-limit: unknown, never a false pass
        return None, f"GitHub API unavailable ({exc})"
    wl = runs.get("workflow_runs") or []
    if not wl:
        return False, "no workflow runs on main yet"
    run = wl[0]
    date = (run.get("updated_at") or "")[:10]
    if run.get("status") == "completed" and run.get("conclusion") == "success":
        return True, f"latest main run succeeded ({run.get('name')}, {date})"
    return False, f"latest main run: {run.get('name')} -> {run.get('conclusion') or run.get('status')} ({date})"


def check_alpha_streak():
    """Machine: >=2 recent -alpha releases, CHANGELOG sections maintenance-only."""
    tags = alpha_tags()
    if len(tags) < 2:
        found = ", ".join(tags) if tags else "none"
        return False, f"need >=2 -alpha releases, found {len(tags)} ({found}); run 'git fetch --tags' if stale"
    problems = []
    for tag in tags[:STREAK_LEN]:
        version = tag.lstrip("v")
        try:
            section = changelog_section(version)
        except SystemExit:
            problems.append(f"{tag}: no CHANGELOG section")
            continue
        heads = set(re.findall(r"^### (.+)$", section, re.M))
        bad = heads - MAINTENANCE_SECTIONS
        if bad:
            problems.append(f"{tag}: non-maintenance sections {sorted(bad)}")
    if problems:
        return False, "; ".join(problems)
    return True, f"last {min(len(tags), STREAK_LEN)} alpha releases maintenance-only ({', '.join(tags[:STREAK_LEN])})"


def check_external_validation():
    """Machine: >=1 non-owner contributor or non-owner issue/PR."""
    try:
        contribs = gh_get(f"/repos/{GH_REPO}/contributors?per_page=100")
        repo = gh_get(f"/repos/{GH_REPO}")
        issues = gh_get(f"/repos/{GH_REPO}/issues?state=all&per_page=50")
    except Exception as exc:
        return None, f"GitHub API unavailable ({exc})"
    external_people = [
        c for c in contribs
        if isinstance(c, dict)
        and str(c.get("login", "")).lower() != OWNER
        and not str(c.get("login", "")).lower().endswith(BOT_SUFFIX)
    ]
    # The issues endpoint also lists PRs; ROADMAP criterion 6 counts
    # "install, issue, or PR", so external PRs count here too
    # (CodeRabbit, PR #35 — the checker used to silently exclude them).
    external_activity = [
        i for i in issues
        if isinstance(i, dict)
        and str(i.get("user", {}).get("login", "")).lower() != OWNER
        and not str(i.get("user", {}).get("login", "")).lower().endswith(BOT_SUFFIX)
    ]
    stars = repo.get("stargazers_count", "?") if isinstance(repo, dict) else "?"
    if external_people or external_activity:
        who = ", ".join(c["login"] for c in external_people[:5]) or "issues/PRs only"
        return True, f"external activity: {who} ({len(external_activity)} external issue/PR(s), {stars} stars)"
    return False, f"no external contributors/issues/PRs yet ({stars} stars)"


MANUAL_ITEMS = [
    ("Config schema frozen",
     "no settings.json / !npconfig breakage since the last release (no 'run !npconfig reset' churn)"),
    ("Both sources live-verified",
     "ListenBrainz + Last.fm each verified on the supported Mudlet version(s); HTTP contract re-checked"),
    ("Onboarding solid",
     "fresh install -> !npconfig set user <you> -> !np works with zero tribal knowledge; all error surfaces human-readable"),
]


def main():
    cron_mode = "--cron" in sys.argv[1:]
    machine = [
        ("Verification gate green on main", check_ci_gate()),
        ("Clean alpha streak (>=2)", check_alpha_streak()),
        ("External validation", check_external_validation()),
    ]
    passed = sum(1 for _, (ok, _) in machine if ok is True)
    unknown = sum(1 for _, (ok, _) in machine if ok is None)

    if cron_mode:
        if passed == len(machine) and unknown == 0:
            print(
                "nowplaying is BETA-READY: all machine-checkable beta criteria are green "
                f"({'; '.join(detail for _, (_, detail) in machine)}).\n"
                "Manual items to confirm before tagging (ROADMAP.md): config schema frozen, "
                "both sources live-verified, onboarding solid.\n"
                "Promotion: one commit bumping mfile + NP.version + README badge + CHANGELOG, "
                "then tag the next beta version per semver (CI builds and marks it prerelease)."
            )
        # silent otherwise: the weekly watch only speaks when it is time
        return 0

    print("nowplaying — beta readiness (criteria: ROADMAP.md)\n")
    for name, (ok, detail) in machine:
        mark = "[x]" if ok is True else ("[?]" if ok is None else "[ ]")
        print(f"  {mark} {name:<36} {detail}")
    for name, hint in MANUAL_ITEMS:
        print(f"  [?] {name:<36} MANUAL — {hint}")
    print()
    if passed == len(machine) and unknown == 0:
        print("All machine-checkable criteria met — review the MANUAL items, then promote.")
        return 0
    print(f"{passed}/{len(machine)} machine-checkable criteria met"
          + (f" ({unknown} unknown — GitHub API unreachable)" if unknown else "")
          + " — not beta-ready yet.")
    return 1


if __name__ == "__main__":
    sys.exit(main())