#!/usr/bin/env python3
"""Makes apps.json, BariStore's AltSource, from config.json: each app's
newest stable release on GitHub and its nightly where its project makes one,
or, for Stremio, its own IPA as Stremio's source names it. The store reads
this file instead of GitHub's API, which refused it past its rate limit.

.github/workflows/altsource.yml runs it every hour and when this branch
changes. What could not be asked keeps what the last apps.json had; a file
that would not change is not written again.

    GITHUB_TOKEN=... python3 build.py"""

import hashlib
import json
import os
import re
import sys
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "apps.json")
AGENT = "BariStore-source"
NIGHTLY = "Nightly builds are pre-release and may be unstable."
OUTDATED = "The developers mark this build as outdated and recommend the nightly."
STREMIO = "https://dl.strem.io/apple/altstore/source.json"


def fetch(url, accept="application/json", method="GET"):
    headers = {"User-Agent": AGENT, "Accept": accept}
    token = os.environ.get("GITHUB_TOKEN")
    if token and url.startswith("https://api.github.com/"):
        headers.update({"Authorization": "Bearer " + token, "X-GitHub-Api-Version": "2022-11-28"})
    return urllib.request.urlopen(urllib.request.Request(url, headers=headers, method=method), timeout=60)


def get_json(url, accept="application/json"):
    with fetch(url, accept) as r:
        return json.load(r)


def text(d, k):
    v = d.get(k) if isinstance(d, dict) else None
    return v if isinstance(v, str) else ""


def stable_tag(tag):
    t = tag.lower()
    return not ("alpha" in t or "beta" in t or "rc" in t or t == "nightly")


def unusable(rel):
    t = ("%s\n%s" % (text(rel, "name"), text(rel, "body"))).upper()
    return "DO NOT USE" in t or "SIGN-IN IS BROKEN" in t


def version(rel, asset, nightly):
    """A release's asset as an AltSource version, named as BariStore 1.4.2
    named it (the tag; "nightly" and the asset's date), so an app it
    installed sees no update that is none."""
    date = text(asset, "updated_at")[:10]
    digest = text(asset, "digest")
    v = {"version": "nightly " + date if nightly else text(rel, "tag_name"), "date": date,
         "localizedDescription": text(rel, "body")[:1500], "downloadURL": text(asset, "browser_download_url"),
         "size": asset.get("size") if isinstance(asset.get("size"), int) else 0}
    if digest.startswith("sha256:"):
        v["sha256"] = digest[len("sha256:"):]
    warning = NIGHTLY if nightly else ""
    if "OUTDATED" in (text(rel, "name") + "\n" + text(rel, "body")).upper():
        warning = OUTDATED
    if warning:
        v["baristore"] = {"warning": warning}
    return v


def from_github(spec, cache):
    """(stable, nightly) of the spec's repository: the newest release that is
    neither a draft nor a pre-release and whose tag is no alpha, beta or rc
    (none when its developers mark it unusable), and the release tagged
    "nightly"; each with the asset the spec names."""
    repo = spec["repo"]
    if repo not in cache:
        cache[repo] = get_json("https://api.github.com/repos/%s/releases?per_page=30" % repo,
                               "application/vnd.github+json")
    releases = [r for r in cache[repo] if isinstance(r, dict)]
    pattern = re.compile(spec["asset"])

    def asset_of(rel):
        return next((a for a in rel.get("assets") or [] if pattern.search(text(a, "name"))), None)

    stable = next((r for r in releases if r.get("draft") is not True and r.get("prerelease") is not True
                   and stable_tag(text(r, "tag_name"))), None)
    out = [None, None]
    if stable and not unusable(stable) and asset_of(stable):
        out[0] = version(stable, asset_of(stable), False)
    if spec.get("nightly"):
        rel = next((r for r in releases if text(r, "tag_name") == "nightly"), None)
        if rel and asset_of(rel):
            out[1] = version(rel, asset_of(rel), True)
    return out


def from_stremio(app, previous):
    """Stremio's source is for AltStore PAL (Apple's encrypted packages); its
    plain IPA of each version is on the same server."""
    doc = get_json(STREMIO)
    src = next(a for a in doc["apps"] if text(a, "bundleIdentifier") == app["bundleIdentifier"])
    newest = src["versions"][0]
    url = "https://dl.strem.io/apple/%sb%s/ios/stremio_iOS.ipa" % (text(newest, "version"), text(newest, "buildVersion"))
    with fetch(url, "*/*", "HEAD") as r:
        size = int(r.headers.get("Content-Length") or 0)
    old = next((v for v in (previous or {}).get("versions", []) if v.get("downloadURL") == url), None)
    sha = old.get("sha256") if old else None
    if not sha:
        h = hashlib.sha256()
        with fetch(url, "*/*") as r:
            for piece in iter(lambda: r.read(1 << 20), b""):
                h.update(piece)
        sha = h.hexdigest()
    for k in ("subtitle", "localizedDescription", "iconURL", "tintColor", "category", "screenshots"):
        if src.get(k) and not app.get(k):
            app[k] = src[k]
    v = {"version": text(newest, "version"), "buildVersion": text(newest, "buildVersion"),
         "date": text(newest, "date")[:10], "localizedDescription": text(newest, "localizedDescription")[:1500],
         "downloadURL": url, "size": size, "sha256": sha}
    if text(newest, "minOSVersion"):
        v["minOSVersion"] = text(newest, "minOSVersion")
    return [v, None]


def build(config, previous, log=print):
    before = {text(a, "bundleIdentifier"): a for a in (previous or {}).get("apps", []) if isinstance(a, dict)}
    cache, apps = {}, []
    for spec in config["apps"]:
        app = {k: v for k, v in spec.items() if k not in ("github", "stremio", "minOSVersion")}
        bid = app["bundleIdentifier"]
        try:
            stable, nightly = from_stremio(app, before.get(bid)) if spec.get("stremio") else \
                from_github(spec["github"], cache)
        except (OSError, ValueError, KeyError, StopIteration, IndexError, TypeError) as e:
            log("%s: %s; kept as it was" % (app["name"], e))
            if bid in before:
                apps.append(before[bid])
            continue
        for v in (stable, nightly):
            if v and spec.get("minOSVersion") and "minOSVersion" not in v:
                v["minOSVersion"] = spec["minOSVersion"]
        if not stable and not nightly:
            log("%s: no release to offer" % app["name"])
            continue
        # AltStore offers `versions`; SideStore and BariStore read the tracks too.
        app["versions"] = [stable or nightly]
        tracks = ([{"track": "stable", "releases": [stable]}] if stable else []) + \
            ([{"track": "nightly", "releases": [nightly]}] if nightly else [])
        if nightly:
            app["releaseChannels"] = tracks
        app.setdefault("appPermissions", {"entitlements": [], "privacy": {}})
        apps.append(app)
    out = dict(config["source"])
    out["apps"] = apps
    out["news"] = config.get("news", [])
    return out


def main():
    with open(os.path.join(HERE, "config.json"), encoding="utf-8") as f:
        config = json.load(f)
    try:
        with open(OUT, encoding="utf-8") as f:
            previous = json.load(f)
    except (OSError, ValueError):
        previous = None
    made = json.dumps(build(config, previous, lambda m: print(m, file=sys.stderr)), indent=1, ensure_ascii=False) + "\n"
    if previous is None or made != json.dumps(previous, indent=1, ensure_ascii=False) + "\n":
        with open(OUT, "w", encoding="utf-8") as f:
            f.write(made)
        print("apps.json written")
    else:
        print("apps.json unchanged")


if __name__ == "__main__":
    main()
