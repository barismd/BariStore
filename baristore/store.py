"""The catalog: BariStore's own picks (AltStore, SideStore, LiveContainer +
SideStore, LiveContainer; stable and nightly, resolved live from each
project's GitHub releases) plus every app from the user's AltSources. An app
offered by several sources keeps one entry with one version per source, so
the user picks where it comes from. Only plain LiveContainer is recommended:
the stores and LiveContainer + SideStore stay in the list.

Shapes (as the page reads them): a source {url, name, error, identifier,
also}; a version {source, source_url, channel, version, date, url, size,
sha256, min_os, notes, warning, app_name (when its source names the app
otherwise)}; an app {key, bundle_id, name, developer, subtitle,
description, icon, tint, category, featured, recommended, screenshots,
versions}."""

import hashlib
import json
import os
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from . import VERSION, http, state
from .log import line as log

# Open-source, widely used AltSources: preloaded on first run, and offered
# again under Sources › Suggested once removed.
DEFAULT_SOURCES = [
    ("https://community-apps.sidestore.io/sidecommunity.json", "SideStore Community"),
    ("https://stikdebug.xyz/index.json", "StikDebug"),
    ("https://alt.getutm.app", "UTM"),
    ("https://provenance-emu.com/apps.json", "Provenance"),
    ("https://raw.githubusercontent.com/Aidoku/Aidoku/altstore/apps.json", "Aidoku"),
    ("https://xitrix.github.io/iTorrent/AltStore.json", "iTorrent"),
    ("https://raw.githubusercontent.com/chachillie/Flycast-iOS/main/flycast-ios.json", "Flycast"),
    # Husk, AetherPS4, Utsuro, Henge… (the source Leviidev's README names).
    ("https://raw.githubusercontent.com/Leviidev/Husk/main/altsource.json", "Leviidev"),
    # 1.3.4 (owner): the addresses their READMEs and site give.
    ("https://ios.armsx2.net/apps.json", "ARMSX2"),
    ("https://raw.githubusercontent.com/NuvioMedia/NuvioMobile/cmp-rewrite/store.json", "Nuvio"),
    ("https://github.com/luqmanfadlli/NuvioMobile-Enhanced/raw/refs/heads/enhanced/store.json", "Nuvio Enhanced"),
    # Stremio's own source is for AltStore PAL (its apps are Apple's encrypted
    # marketplace packages, which cannot be signed); this one serves Stremio's
    # own IPA from dl.strem.io.
    ("https://gorlev.github.io/stremio-altstore/stremio-ios.json", "Stremio"),
]


def source(url, name, identifier="", also=()):
    return {"url": url, "name": name, "error": "", "identifier": identifier, "also": list(also)}


def address(url):
    """A source's address as compared: the same file under another spelling
    (http or https, www., a trailing slash, the letters of a host or of a
    GitHub owner and repository, GitHub's raw, blob and refs/heads forms of
    one file) is the same source."""
    u = url.strip()
    scheme, sep, rest = u.partition("://")
    if not sep:
        rest = u
    host, _, path = rest.partition("/")
    host = host.lower().removeprefix("www.")
    path, _, query = path.partition("?")
    parts = [p for p in path.split("/") if p]
    if host == "github.com" and len(parts) > 3 and parts[2] in ("raw", "blob"):
        host, parts = "raw.githubusercontent.com", parts[:2] + parts[3:]
        query = "" if query == "raw=true" else query
    if host == "raw.githubusercontent.com" and len(parts) > 2:
        parts[:2] = [parts[0].lower(), parts[1].lower()]
        if parts[2:4] == ["refs", "heads"]:
            del parts[2:4]
    return host + "/" + "/".join(parts) + ("?" + query if query else "")


def version_key(version):
    """A version's leading numbers, to tell which is newer (1.10 > 1.9; a v
    before them and what follows them, as -beta or a tweak's own version,
    left out; 1.2 and 1.2.0 are one), or None when it starts with none."""
    m = re.match(r"\s*[vV]?(\d+(?:\.\d+)*)", version or "")
    if not m:
        return None
    parts = [int(n) for n in m.group(1).split(".")]
    while len(parts) > 1 and parts[-1] == 0:
        parts.pop()
    return tuple(parts)


def newer(a, b):
    """Whether version `a` is newer than `b` by their numbers (False when
    either has none)."""
    ka, kb = version_key(a), version_key(b)
    return ka is not None and kb is not None and ka > kb


def listed_as(listed, url):
    """The source of `listed` that `url` is (its address, or one found to be
    the same source: `also`), or None."""
    a = address(url)
    return next((s for s in listed if a == address(s["url"]) or any(a == address(u) for u in s["also"])), None)


def sources():
    """The user's sources. A default source added in a later version joins an
    existing list once (`defaults-seen` records which were offered), so one
    the user removed stays removed; one the list has under another address
    does not join."""
    try:
        with open(state.path("sources.json"), "rb") as f:
            raw = json.load(f)
        listed = [source(s["url"], _text(s, "name") or s["url"], _text(s, "identifier"),
                          [u for u in _list(s, "also") if isinstance(u, str)])
                  for s in raw if isinstance(s, dict) and isinstance(s.get("url"), str)]
    except (OSError, ValueError, TypeError):
        return [source(u, n) for u, n in DEFAULT_SOURCES]
    seen = state.read_text("defaults-seen").splitlines()
    new = [(u, n) for u, n in DEFAULT_SOURCES if u not in seen]
    if new:
        for u, n in new:
            if listed_as(listed, u) is None:
                listed.append(source(u, n))
        save_sources(listed)
    return listed


def suggested(listed):
    """Default sources the user's list does not have."""
    return [source(u, n) for u, n in DEFAULT_SOURCES if listed_as(listed, u) is None]


def default_name(url):
    return next((n for u, n in DEFAULT_SOURCES if address(u) == address(url)), None)


def save_sources(listed):
    """Errors are not kept: an error saved by an earlier run showed as soon as
    the page opened, before the new fetch had even started (owner, 1.1.0)."""
    def saved(s):
        d = {"url": s["url"], "name": s["name"]}
        d.update({k: s[k] for k in ("identifier", "also") if s.get(k)})
        return d

    try:
        state.write_private(state.path("sources.json"), json.dumps([saved(s) for s in listed], indent=2))
        # A list saved by the user has seen every current default.
        state.write_private(state.path("defaults-seen"), "\n".join(u for u, _ in DEFAULT_SOURCES))
    except OSError:
        pass


_client = None
_client_lock = threading.Lock()


def client():
    """One client for the whole store: it keeps connections for the next
    request to the same host."""
    global _client
    with _client_lock:
        if _client is None:
            _client = http.Client(timeout=30, user_agent="BariStore/" + VERSION)
        return _client


def get(c, url, accept):
    """A GET tried again (after 1 s, then 3 s) when it got no answer at all or
    a server error: a connection can get lost (back from the background
    especially), and a source that failed at once answered a moment later
    (owner, 1.1.0). A request that timed out is not tried again. Raises
    HttpError naming the cause."""
    for wait in (1, 3, None):
        try:
            r = c.get(url, headers={"Accept": accept})
            if r.status < 500 or wait is None:
                return r
            r.read()
            why = "HTTP %d" % r.status
        except http.HttpError as e:
            if e.timeout or wait is None:
                raise
            why = str(e)
        log("store: %s: %s; trying again in %d s" % (url, why, wait))
        time.sleep(wait)


def _text(v, k):
    x = v.get(k) if isinstance(v, dict) else None
    if isinstance(x, str):
        return x
    if isinstance(x, (int, float)) and not isinstance(x, bool):
        return str(x)
    return ""


def _size(v, k="size"):
    x = v.get(k) if isinstance(v, dict) else None
    return x if isinstance(x, int) and not isinstance(x, bool) and x >= 0 else 0


def _list(v, k):
    x = v.get(k) if isinstance(v, dict) else None
    return x if isinstance(x, list) else []


def screenshots(a):
    """Screenshots as AltSources give them: `screenshots` as URLs, as
    {imageURL, width, height} objects, or as {iphone: […], ipad: […]}; or
    the legacy `screenshotURLs`."""
    def url(v):
        if isinstance(v, str):
            return v
        if isinstance(v, dict) and isinstance(v.get("imageURL"), str):
            return v["imageURL"]
        return None

    def urls(v):
        return [u for u in (url(x) for x in (v if isinstance(v, list) else [])) if u]

    s = a.get("screenshots")
    out = urls(s.get("iphone")) + urls(s.get("ipad")) if isinstance(s, dict) else urls(s)
    if not out:
        out = urls(a.get("screenshotURLs"))
    return [u for u in out if u.startswith(("https://", "http://"))][:6]


def parse_source(doc, source):
    """Parses an AltSource document (versions[] or the legacy flat fields),
    with the beta tracks of SideStore's format (`releaseChannels`: a track
    name and its releases, newest first). (name, apps)."""
    name = _text(doc, "name") or source["name"]

    def version(v, channel):
        return {"source": name, "source_url": source["url"], "channel": channel, "version": _text(v, "version"),
                "date": _text(v, "date"), "url": _text(v, "downloadURL"), "size": _size(v),
                "sha256": _text(v, "sha256"), "min_os": _text(v, "minOSVersion"),
                "notes": _text(v, "localizedDescription"),
                "warning": "A beta track (%s): pre-release builds may be unstable." % channel if channel else ""}

    apps = []
    for a in _list(doc, "apps"):
        bundle_id = _text(a, "bundleIdentifier")
        if not bundle_id:
            continue
        tracks = []
        for t in _list(a, "releaseChannels"):
            track = _text(t, "track").strip().lower()
            releases = _list(t, "releases")
            if track and releases:
                tracks.append((track, releases[0]))
        versions = [version(v, "") for v in _list(a, "versions")[:1]]
        if not versions:
            versions = [version(v, "") for t, v in tracks if t == "stable"]
        if not versions and _text(a, "downloadURL"):
            versions.append({"source": name, "source_url": source["url"], "channel": "", "version": _text(a, "version"),
                             "date": _text(a, "versionDate"), "url": _text(a, "downloadURL"), "size": _size(a),
                             "sha256": "", "min_os": _text(a, "minOSVersion"),
                             "notes": _text(a, "versionDescription"), "warning": ""})
        for track, v in tracks:
            if track != "stable" and not any(x["channel"] == track for x in versions):
                versions.append(version(v, track))
        versions = [v for v in versions if v["url"]]
        if not versions:
            continue
        apps.append({"key": bundle_id, "bundle_id": bundle_id, "name": _text(a, "name"),
                     "developer": _text(a, "developerName"), "subtitle": _text(a, "subtitle"),
                     "description": _text(a, "localizedDescription"), "icon": _text(a, "iconURL"),
                     "tint": _text(a, "tintColor"), "category": _text(a, "category").lower(), "featured": False,
                     "recommended": False, "screenshots": screenshots(a), "versions": versions})
    return name, apps


# (name, bundle id, GitHub repo, asset, developer, subtitle, description,
# icon, has a nightly, recommended, category)
PICKS = [
    ("SideStore", "com.SideStore.SideStore", "SideStore/SideStore", "SideStore.ipa", "SideStore Team",
     "Sideload apps and refresh them on your device",
     "An app store that installs and refreshes apps on the device itself over LocalDevVPN. BariStore gives it the "
     "pairing file and the signing certificate.",
     "https://raw.githubusercontent.com/SideStore/SideStore/develop/AltStore/Resources/Icons.xcassets/"
     "AppIcon.appiconset/180.png", True, False, "stores", ""),
    ("LiveContainer + SideStore", "com.kdt.livecontainer", "LiveContainer/LiveContainer",
     "LiveContainer+SideStore.ipa", "LiveContainer", "Run apps inside one container, with SideStore built in",
     "LiveContainer with SideStore built in. BariStore gives the built-in SideStore the pairing file and the "
     "signing certificate.",
     "https://raw.githubusercontent.com/LiveContainer/LiveContainer/main/screenshots/AppIcon1024.png", True, False,
     "stores", ""),
    ("LiveContainer", "com.kdt.livecontainer", "LiveContainer/LiveContainer", "LiveContainer.ipa", "LiveContainer",
     "Run apps without installing them, beyond the 3-app limit",
     "Runs apps inside one app, so a free Apple ID's limit of 3 apps and 10 App IDs no longer matters. My Apps › "
     "LiveContainer › Give it the certificate turns on its JIT-less mode.",
     "https://raw.githubusercontent.com/LiveContainer/LiveContainer/main/screenshots/AppIcon1024.png", True, True,
     "utilities", ""),
    # LiveContainer's own copies, made from LiveContainer.ipa as LiveContainer makes them (it offers them only when
    # SideStore or AltStore installed it): another app runs in each at the same time, sharing LiveContainer's apps.
    ("LiveContainer2", "com.kdt.LiveContainer2", "LiveContainer/LiveContainer", "LiveContainer.ipa", "LiveContainer",
     "A second LiveContainer, to run two apps at once",
     "LiveContainer's own second copy, as LiveContainer makes it: it shares LiveContainer's apps and runs another "
     "one at the same time. Install LiveContainer first.",
     "https://raw.githubusercontent.com/LiveContainer/LiveContainer/main/screenshots/AppIcon1024.png", True, False,
     "utilities", "LiveContainer2"),
    ("LiveContainer3", "com.kdt.LiveContainer3", "LiveContainer/LiveContainer", "LiveContainer.ipa", "LiveContainer",
     "A third LiveContainer, to run three apps at once",
     "LiveContainer's own third copy, as LiveContainer makes it: it shares LiveContainer's apps and runs another one "
     "at the same time. Install LiveContainer first.",
     "https://raw.githubusercontent.com/LiveContainer/LiveContainer/main/screenshots/AppIcon1024.png", True, False,
     "utilities", "LiveContainer3"),
    ("AltStore Classic", "com.rileytestut.AltStore", "altstoreio/AltStore", ".ipa", "Riley Testut",
     "The original alternative app store",
     "The original alternative app store. BariStore gives it the pairing file and the signing certificate.",
     # AltStore 2.0's icon, at the commit that added it (the branch moved).
     "https://raw.githubusercontent.com/altstoreio/AltStore/252bea18795f8beef2e1ea5aa8ea4d36427f675c/AltStore/"
     "Resources/Assets.xcassets/AppIcon.appiconset/AltStore-180.png", False, False, "stores", ""),
]


def _release_version(rel, asset, channel, repo):
    body, title = _text(rel, "body"), _text(rel, "name")
    warning = "Nightly builds are pre-release and may be unstable." if channel == "nightly" else ""
    if "OUTDATED" in (title + "\n" + body).upper():
        warning = "The developers mark this build as outdated and recommend the nightly."
    date = _text(asset, "updated_at")[:10]
    digest = _text(asset, "digest")
    return {"source": "BariStore", "source_url": "https://github.com/%s/releases" % repo, "channel": channel,
            "version": "nightly " + date if channel == "nightly" else _text(rel, "tag_name"), "date": date,
            "url": _text(asset, "browser_download_url"), "size": _size(asset),
            "sha256": digest[len("sha256:"):] if digest.startswith("sha256:") else "", "min_os": "",
            "notes": body[:1500], "warning": warning}


def is_unusable(rel):
    text = ("%s\n%s" % (_text(rel, "name"), _text(rel, "body"))).upper()
    return "DO NOT USE" in text or "SIGN-IN IS BROKEN" in text


def stable_tag(tag):
    t = tag.lower()
    return not ("alpha" in t or "beta" in t or "rc" in t or t == "nightly")


def picks(c):
    """Stable: the newest non-pre-release whose tag is not alpha/beta/rc; if
    the developers mark it unusable, no stable is offered (no fallback to an
    older one). Nightly: the release tagged "nightly" (rolling; its asset date
    is the version shown)."""
    out, cache = [], {}
    for name, bundle_id, repo, asset, developer, subtitle, description, icon, nightly, recommended, category, copy \
            in PICKS:
        if repo not in cache:
            url = "https://api.github.com/repos/%s/releases?per_page=30" % repo
            try:
                r = get(c, url, "application/vnd.github+json")
                if r.ok:
                    listed = r.json()
                    cache[repo] = listed if isinstance(listed, list) else []
                else:
                    r.read()
                    log("store: %s: HTTP %d" % (url, r.status))
                    cache[repo] = []
            except http.HttpError as e:
                log("store: %s: %s" % (url, e))
                cache[repo] = []

        def asset_of(rel):
            for a in _list(rel, "assets"):
                n = _text(a, "name")
                if (n.endswith(asset) if asset.startswith(".") else n == asset):
                    return a
            return None

        releases = [r for r in cache[repo] if isinstance(r, dict)]
        versions = []
        stable = next((r for r in releases if r.get("draft") is not True and r.get("prerelease") is not True
                       and stable_tag(_text(r, "tag_name"))), None)
        if stable and not is_unusable(stable) and asset_of(stable):
            versions.append(_release_version(stable, asset_of(stable), "stable", repo))
        if nightly:
            rel = next((r for r in releases if _text(r, "tag_name") == "nightly"), None)
            if rel and asset_of(rel):
                versions.append(_release_version(rel, asset_of(rel), "nightly", repo))
        for v in versions:
            v["copy"] = copy          # install.Options.copy: built from the release as LiveContainer builds it
        if versions:
            out.append({"key": "%s|%s" % (bundle_id, asset), "bundle_id": bundle_id, "name": name,
                        "developer": developer, "subtitle": subtitle, "description": description, "icon": icon,
                        "tint": "", "category": category, "featured": True, "recommended": recommended,
                        "screenshots": [], "versions": versions})
    return out


def refresh():
    """Fetches everything (concurrently); falls back to the cached catalog
    for sources that do not answer. (catalog, sources)."""
    c = client()
    listed = sources()

    def fetch(s):
        try:
            r = get(c, s["url"], "application/json")
            if not r.ok:
                r.read()
                return "the source answered HTTP %d" % r.status
            doc = r.json()
            return doc if isinstance(doc, dict) else "not an AltSource"
        except http.HttpError as e:
            if "not JSON" in str(e):
                return "not an AltSource: %s" % e
            return "could not reach the source (%s)" % e

    with ThreadPoolExecutor(8) as pool:
        picked = pool.submit(picks, c)
        results = list(pool.map(fetch, listed))
        picked = picked.result()
    cached = cached_catalog()
    merged = {a["key"]: a for a in picked}
    if not any(a.get("featured") for a in merged.values()):
        merged.update({a["key"]: a for a in cached if a.get("featured")})
    kept = []
    for s, doc in zip(listed, results):
        if isinstance(doc, dict):
            s["name"], apps = parse_source(doc, s)
            s["identifier"], s["error"] = _text(doc, "identifier"), ""
        else:
            log("store: %s: %s" % (s["url"], doc))
            s["error"] = doc
            # Its own versions only, in copies: another source's cached ones
            # would keep that source's newer ones out, and two sources that
            # did not answer can share an app.
            apps = [dict(a, versions=[dict(v) for v in a["versions"] if v.get("source_url") == s["url"]])
                    for a in cached if any(v.get("source_url") == s["url"] for v in a.get("versions", []))]
        # One identifier is one source (AltStore adds a source once by it): a
        # second address of it is kept as the first's (`also`), not listed.
        same = next((k for k in kept if s["identifier"] and k["identifier"] == s["identifier"]), None)
        if same is not None:
            log("store: %s is %s (%s): left out" % (s["url"], same["url"], s["identifier"]))
            same["also"] += [s["url"]] + s["also"]
            continue
        kept.append(s)
        for app in apps:
            existing = merged.get(app["key"])
            if existing is None:
                merged[app["key"]] = app
            elif not existing.get("featured"):
                for v in app["versions"]:
                    if not any(x["source_url"] == v["source_url"] and x["channel"] == v["channel"]
                               for x in existing["versions"]):
                        # The name this source gives it, when it is another
                        # (Nuvio Enhanced has Nuvio's bundle identifier).
                        name = v.pop("app_name", None) or app["name"]
                        if name and name != existing["name"]:
                            v["app_name"] = name
                        existing["versions"].append(v)
                for k in ("icon", "screenshots", "category"):
                    if not existing.get(k):
                        existing[k] = app.get(k)
    listed = kept
    catalog = [merged[k] for k in sorted(merged)]
    try:
        state.write_private(state.path("catalog.json"), json.dumps(catalog))
    except OSError:
        pass
    save_sources(listed)
    return catalog, listed


def cached_catalog():
    try:
        with open(state.path("catalog.json"), "rb") as f:
            c = json.load(f)
        return [a for a in c if isinstance(a, dict) and "key" in a] if isinstance(c, list) else []
    except (OSError, ValueError):
        return []


def cache_path(v):
    """Where `download` keeps `v`."""
    name = hashlib.sha256(("%s|%s|%s" % (v["url"], v["version"], v["date"])).encode()).hexdigest()[:24]
    return os.path.join(state.path("ipas"), name + ".ipa")


def _le(b, at, n):
    return int.from_bytes(b[at:at + n], "little") if len(b) >= at + n else None


def zip_directory(tail):
    """("found", at, size) or ("zip64", record offset) from the end of a zip
    file, or None."""
    # The record is 22 bytes and a comment: its signature starts 22 or more
    # bytes before the end.
    end = tail.rfind(b"PK\x05\x06", 0, max(len(tail) - 18, 0))
    if end < 0:
        return None
    entries, size, at = _le(tail, end + 10, 2), _le(tail, end + 12, 4), _le(tail, end + 16, 4)
    if None in (entries, size, at):
        return None
    if entries == 0xFFFF or size == 0xFFFFFFFF or at == 0xFFFFFFFF:
        locator = end - 20
        if locator < 0 or tail[locator:locator + 4] != b"PK\x06\x07":
            return None
        return ("zip64", _le(tail, locator + 8, 8))
    return ("found", at, size)


def zip64_directory(record):
    if record[:4] != b"PK\x06\x06":
        return None
    at, size = _le(record, 48, 8), _le(record, 40, 8)
    return None if at is None or size is None else (at, size)


def directory_names(d):
    """The names of a central directory's entries."""
    names, i = [], 0
    while d[i:i + 4] == b"PK\x01\x02":
        n, extra, comment = _le(d, i + 28, 2), _le(d, i + 30, 2), _le(d, i + 32, 2)
        if None in (n, extra, comment) or len(d) < i + 46 + n:
            break
        names.append(d[i + 46:i + 46 + n].decode("utf-8", "replace"))
        i += 46 + n + extra + comment
    return names


def ipa_names(v):
    """The file names inside the IPA of `v`: from the downloaded copy when
    there is one, else from its zip directory, read with range requests (two
    or three small ones instead of the whole download)."""
    from .sign import bundle
    path = cache_path(v)
    if os.path.isfile(path):
        return bundle.names(path)
    c = client()

    def ranged(rng):
        r = c.get(v["url"], headers={"Range": rng})
        # A host that ignores ranges would send the whole IPA: stop.
        if r.status != 206:
            r.close()
            raise RuntimeError("the host does not answer range requests (HTTP %d)" % r.status)
        total = (r.headers.get("Content-Range") or "").rsplit("/", 1)[-1]
        return r.read(), int(total) if total.isdigit() else 0

    # The size first: GitHub's release storage refuses suffix ranges
    # ("bytes=-N", HTTP 501). The end record is within the last 22 bytes and
    # a comment of up to 64 KiB.
    _, total = ranged("bytes=0-0")
    if total < 22:
        raise RuntimeError("the host did not say how large the IPA is")
    tail_start = max(total - 65558, 0)
    tail, _ = ranged("bytes=%d-%d" % (tail_start, total - 1))
    found = zip_directory(tail)
    if found is None:
        raise RuntimeError("the IPA's zip directory cannot be read")
    if found[0] == "zip64":
        record = found[1]
        data = tail[record - tail_start:] if record >= tail_start else ranged("bytes=%d-%d" % (record, record + 55))[0]
        found = zip64_directory(data)
        if found is None:
            raise RuntimeError("the IPA's ZIP64 directory cannot be read")
        at, size = found
    else:
        at, size = found[1], found[2]
    if size > 64 << 20:
        raise RuntimeError("the IPA's zip directory is too large")
    if at >= tail_start:
        d = tail[at - tail_start:at - tail_start + size]
    else:
        d = ranged("bytes=%d-%d" % (at, at + size - 1))[0]
    return directory_names(d)


def file_sha256(path):
    """SHA-256 of a file in hex, read 1 MiB at a time."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for piece in iter(lambda: f.read(1 << 20), b""):
            h.update(piece)
    return h.hexdigest()


def whole_zip(path):
    """Whether the file ends as a whole zip does: its end record there, and
    its directory inside the file (a download cut short has neither)."""
    try:
        size = os.path.getsize(path)
        with open(path, "rb") as f:
            if f.read(2) != b"PK":
                return False
            f.seek(max(size - 65558, 0))
            found = zip_directory(f.read())
    except OSError:
        return False
    if found is None:
        return False
    return found[1] < size if found[0] == "zip64" else found[1] + found[2] <= size


def download(v, progress):
    """Downloads `v` into ~/.baristore/ipas/, reusing a complete earlier
    copy; streamed to disk a mebibyte at a time, never whole in memory.
    Whole when it has the length the server said (Content-Length), its
    published SHA-256 if any, and the end of a zip. A source's `size` only
    shows progress: some sources' are wrong (issue #23: 160000000 for an IPA
    of 143420947 bytes, refused as "download incomplete" by 1.3.3)."""
    d = state.path("ipas")
    os.makedirs(d, exist_ok=True)
    path = cache_path(v)
    # Only a checked download is ever put there.
    if os.path.exists(path) and (not v["sha256"] or file_sha256(path) == v["sha256"].lower()) and whole_zip(path):
        return path
    try:
        r = client().get(v["url"], timeout=1800)
    except http.HttpError as e:
        raise RuntimeError("download failed: %s" % e) from e
    if not r.ok:
        r.read()
        raise RuntimeError("download failed: HTTP %d" % r.status)
    length = r.content_length()
    total = length or v["size"]
    partial = path[:-len(".ipa")] + ".part"
    h, done = hashlib.sha256(), 0
    try:
        with open(partial, "wb", buffering=1 << 20) as f:
            while True:
                try:
                    piece = r.chunk()
                except http.HttpError as e:
                    raise RuntimeError("download broke: %s" % e) from e
                if not piece:
                    break
                h.update(piece)
                f.write(piece)
                done += len(piece)
                progress(done, total)
        if length is not None and done != length:
            raise RuntimeError("download incomplete (%d of %d bytes)" % (done, length))
        if v["sha256"] and h.hexdigest() != v["sha256"].lower():
            raise RuntimeError("the download does not match its published SHA-256")
        if not whole_zip(partial):
            raise RuntimeError("the download is not a whole IPA")
        if v["size"] and done != v["size"]:
            log("store: %s is %d bytes; its source says %d" % (v["url"], done, v["size"]))
    except BaseException:
        r.close()
        try:
            os.remove(partial)
        except OSError:
            pass
        raise
    os.replace(partial, path)
    return path
