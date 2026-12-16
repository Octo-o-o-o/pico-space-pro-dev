#!/usr/bin/env python3
"""Inventory public citations offline, or explicitly check HTTP responses and version drift."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPException
import json
from pathlib import Path
import re
import time
from urllib import error, parse, request
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
HOSTS = {
    "developer.picoxr.com", "developer.android.com", "github.com", "webspatial.dev",
    "developer.mozilla.org", "learn.chatgpt.com",
    "agentskills.io", "registry.npmjs.org", "artifact.bytedance.com", "www.w3.org",
    "docs.gradle.org", "gradle.org", "services.gradle.org", "docs.unity3d.com", "docs.npmjs.com",
}
VERSIONS = {
    "https://artifact.bytedance.com/repository/Volcengine/com/pico/spatial/bom/maven-metadata.xml": "6.3.4",
    "https://registry.npmjs.org/@picoxr%2fpico-cli/latest": "1.0.0",
    "https://registry.npmjs.org/@webspatial%2freact-sdk/latest": "2.0.0",
}


def public(url):
    parsed = parse.urlsplit(url)
    # The directory can contain application-specific or account-specific URLs.
    # Only check the anonymous console landing page listed in the onboarding guide.
    if parsed.netloc == "developer-cn.picoxr.com":
        return url == "https://developer-cn.picoxr.com/newconsole/"
    return (parsed.scheme == "https" and parsed.netloc in HOSTS and not parsed.query
            and "\\" not in url and not any(ord(c) < 32 for c in url))


def sources():
    pages = {}
    for page in [*ROOT.glob("*.md"), *(ROOT / "references").glob("*.md")]:
        markdown = page.read_text(encoding="utf-8")
        for url in set(re.findall(r"\]\((https://[^\s)]+)\)", markdown)):
            link = parse.urldefrag(url).url
            if not public(link):
                raise ValueError(f"Review an unapproved destination in {page.name} before checking online.")
            pages.setdefault(link, set()).add(page.name)
    if VERSIONS.keys() - pages.keys():
        raise ValueError("A tracked package source is missing from the documentation.")
    return {url: sorted(pages[url]) for url in sorted(pages)}


class PublicRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not public(newurl):
            raise ValueError("Outside the documentation hosts")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def version(url, raw):
    if url.endswith(".xml"):
        doc = ET.fromstring(raw)
        return doc.findtext("versioning/release") or doc.findtext("versioning/latest")
    obj = json.loads(raw)
    return obj.get("version") if isinstance(obj, dict) else None


def check(url, fetch=None):
    if not public(url):
        raise ValueError("Use a reviewed public source.")
    if fetch is None:
        fetch = request.build_opener(PublicRedirect()).open
    try:
        req = request.Request(url, headers={"User-Agent": "pico-space-pro-dev documentation check"})
        with fetch(req, timeout=10) as response:
            if not public(response.url):
                return {"status": "UNKNOWN", "reason": "redirect"}
            if response.status != 200:
                return {"status": "UNKNOWN", "http": response.status}
            raw = response.read(262144 if url in VERSIONS else 8192)
            if not raw.strip():
                return {"status": "UNKNOWN", "reason": "empty"}
            if url in VERSIONS:
                found = version(url, raw)
                if not isinstance(found, str) or not re.fullmatch(r"[0-9][-.a-zA-Z0-9+]{1,63}", found):
                    return {"status": "UNKNOWN", "reason": "version_format"}
                expected = VERSIONS[url]
                return {"status": "PASS" if found == expected else "DRIFT", "found": found, "baseline": expected}
            if any(marker in raw.lower() for marker in (b"<title>404", b"<title>page not found",
                                                        b"<title>just a moment", b"<title>access denied")):
                return {"status": "UNKNOWN", "reason": "check_page"}
            return {"status": "PASS", "http": response.status}
    except error.HTTPError as exc:
        # Python 3.9 leaves the backing stream unset for a body-less HTTPError.
        if exc.fp is not None:
            exc.close()
        return {"status": "FAIL" if exc.code in (404, 410) else "UNKNOWN", "http": exc.code}
    except (ValueError, OSError, HTTPException, ET.ParseError, RecursionError) as exc:
        return {"status": "UNKNOWN", "reason": type(exc).__name__}


def probe(url):
    row = check(url)
    if row["status"] == "UNKNOWN" and row.get("http") not in (401, 403, 429):
        time.sleep(.4)
        return check(url)
    return row


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--online", action="store_true", help="GET reviewed public links with TLS verification")
    cli.add_argument("--versions-only", action="store_true", help="Check the three tracked releases only")
    args = cli.parse_args(argv)
    try:
        pages = sources()
    except ValueError as exc:
        cli.error(str(exc))
    urls = [url for url in pages if not args.versions_only or url in VERSIONS]
    if args.online:
        with ThreadPoolExecutor(max_workers=4) as pool:
            rows = list(pool.map(probe, urls))
    else:
        rows = [{"status": "NOT_RUN"} for _ in urls]
    counts = Counter(r["status"] for r in rows)
    print(json.dumps({
        "scope": "HTTP availability and package version strings only. Review page content manually.",
        "counts": counts,
        "sources": [{"url": url, "pages": pages[url], **row} for url, row in zip(urls, rows)],
    }, indent=2))
    return 1 if counts["FAIL"] or counts["DRIFT"] else (3 if counts["UNKNOWN"] else 0)


if __name__ == "__main__":
    raise SystemExit(main())
