#!/usr/bin/env python3
"""
NowPlaying :: CI Release Creator

Creates the GitHub release for a pushed tag and attaches the CI-built assets
via the REST API directly.

Why not the automatic workflow token: api.github.com answered HTTP 401
"Bad credentials" on the first API call of every release run (6/6 runs,
2026-12-19, both tag-push and dispatch). The repo is public, so
actions/checkout succeeding proved nothing about the token — releases cut
before this script were created locally with a maintainer PAT. The workflow
therefore prefers that PAT (RELEASE_TOKEN repo secret) and keeps the
automatic token only as a fallback. Raw REST with the documented Bearer
scheme prints the API's verdict plus the token length before attempting
anything else, so an empty vs. rejected credential is one log read apart.

Env (injected by the release workflow):
  GITHUB_REPOSITORY  owner/repo
  RELEASE_TAG        workflow_dispatch tag input (dispatch runs only)
  GITHUB_REF_NAME    tag name on tag-push runs (e.g. v0.3.1-alpha)
  RELEASE_TOKEN      maintainer PAT (repo secret; preferred credential)
  GH_TOKEN           automatic workflow token (fallback credential)

Usage:
  python3 scripts/create_release.py   # env-driven, no arguments
"""

import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.github.com"
ASSETS = ("nowplaying-{version}.mpackage", "SHA256SUMS.txt")


def prerelease_for(version):
    """-alpha/-beta/-rc tags publish as prereleases (AGENTS.md, Release)."""
    return any(marker in version for marker in ("-alpha", "-beta", "-rc"))


def build_payload(version, tag, notes):
    """JSON body for POST /repos/{owner}/{repo}/releases."""
    return json.dumps({
        "tag_name": tag,
        "name": tag,
        "body": notes,
        "prerelease": prerelease_for(version),
    }).encode("utf-8")


def call(method, url, token, data=None, ctype="application/json"):
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Authorization", "Bearer " + token)
    req.add_header("Accept", "application/vnd.github+json")
    if data is not None:
        req.add_header("Content-Type", ctype)
    return urllib.request.urlopen(req, timeout=120)


def fail(msg):
    sys.exit("FATAL: " + msg)


def resolve_tag_version():
    """Return (tag, version). RELEASE_TAG (workflow_dispatch input) wins over
    GITHUB_REF_NAME, which is the tag itself only on tag-push runs."""
    tag = (os.environ.get("RELEASE_TAG") or os.environ.get("GITHUB_REF_NAME") or "").strip()
    if not tag or any(c.isspace() for c in tag):
        fail("no usable RELEASE_TAG/GITHUB_REF_NAME in environment")
    version = tag[1:] if tag.startswith("v") else tag
    return tag, version


def resolve_token(env=None):
    """Return the API credential. RELEASE_TOKEN (maintainer PAT, stored as
    a repo secret) wins over the automatic workflow token, which
    api.github.com has rejected with 401 on this repo's release runs
    (6/6, 2026-12-19); the automatic token stays as the fallback."""
    env = os.environ if env is None else env
    token = (env.get("RELEASE_TOKEN") or env.get("GH_TOKEN") or "").strip()
    if not token:
        fail("no RELEASE_TOKEN or GH_TOKEN in environment")
    return token


def main(argv):
    tag, version = resolve_tag_version()
    repo = os.environ["GITHUB_REPOSITORY"]
    token = resolve_token()

    # Diagnostic: the credential must authenticate against its own repo.
    # Length only (never the token): empty vs. rejected is one read apart.
    try:
        with call("GET", "%s/repos/%s" % (API, repo), token) as resp:
            print("token check: HTTP %d (token length %d)"
                  % (resp.status, len(token)))
    except urllib.error.HTTPError as exc:
        fail("credential rejected by the API: HTTP %d: %s"
             % (exc.code, exc.read().decode("utf-8", "replace")[:200]))

    with open("release_notes.md", "r", encoding="utf-8") as fh:
        notes = fh.read()

    try:
        with call("POST", "%s/repos/%s/releases" % (API, repo), token,
                  build_payload(version, tag, notes)) as resp:
            release = json.load(resp)
    except urllib.error.HTTPError as exc:
        fail("release creation failed: HTTP %d: %s"
             % (exc.code, exc.read().decode("utf-8", "replace")[:300]))
    print("release:", release["html_url"])

    upload_base = release["upload_url"].split("{?", 1)[0]
    for template in ASSETS:
        name = template.format(version=version)
        with open(os.path.join("build", name), "rb") as fh:
            data = fh.read()
        url = "%s?name=%s" % (upload_base, urllib.parse.quote(name))
        try:
            with call("POST", url, token, data,
                      "application/octet-stream") as resp:
                print("uploaded: %s -> HTTP %d" % (name, resp.status))
        except urllib.error.HTTPError as exc:
            fail("upload of %s failed: HTTP %d: %s"
                 % (name, exc.code, exc.read().decode("utf-8", "replace")[:300]))


if __name__ == "__main__":
    main(sys.argv)