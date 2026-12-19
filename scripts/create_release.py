#!/usr/bin/env python3
"""
NowPlaying :: CI Release Creator

Creates the GitHub release for a pushed tag and attaches the CI-built assets
via the REST API directly.

Why not `gh release create`: with the workflow's automatic GITHUB_TOKEN it
failed with HTTP 401 "Bad credentials" on the first API call (two runs,
2026-12-19), even though the same token authenticates for CodeQL uploads in
sibling workflows. Raw REST with the documented Bearer scheme is the most
transparent path, and this script prints the API's verdict on the token
before attempting anything else.

Env (injected by the release workflow):
  GITHUB_REPOSITORY  owner/repo
  GITHUB_REF_NAME    tag name (e.g. v0.3.1-alpha)
  GH_TOKEN           workflow token (secrets.GITHUB_TOKEN)

Usage:
  python3 scripts/create_release.py <version>   # version = tag without the 'v'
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


def main(argv):
    if len(argv) != 2:
        fail("usage: create_release.py <version>")
    version = argv[1]
    tag = os.environ["GITHUB_REF_NAME"]
    repo = os.environ["GITHUB_REPOSITORY"]
    token = os.environ["GH_TOKEN"]

    # Diagnostic: the workflow token must authenticate against its own repo.
    try:
        with call("GET", "%s/repos/%s" % (API, repo), token) as resp:
            print("token check: HTTP %d" % resp.status)
    except urllib.error.HTTPError as exc:
        fail("workflow token rejected by the API: HTTP %d: %s"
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