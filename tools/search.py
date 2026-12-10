#!/usr/bin/env python
"""One search tool for every channel the research protocol needs. Every hit keeps its URL; the run is saved to cache/search/<slug>/sources.json.

  python tools/search.py web "gta vice city little known detail" [-n 8]        # DuckDuckGo-style web search (ddgs)
  python tools/search.py reddit "gta 5 glitch" [--sub gtaglitches] [-n 8]       # Reddit JSON search
  python tools/search.py forum "vice city bug" [-n 8]                           # gtaforums.com (site search via the web channel)
  python tools/search.py youtube "gta iv niko gameplay" [-n 8]                  # yt-dlp search listing (no download)
  python tools/search.py images "orange tabby cat fluffy" [-n 8]                # Openverse (CC-licensed images, license + creator kept)
  python tools/search.py archive "private life of a cat" [-n 8]                 # archive.org collection search
  python tools/search.py fetch <url> [--chars 4000]                             # readable text of a page (trafilatura)

Rules (see CLAUDE.md): no bypass of blocks; a facts claim needs >= 2 independent sources; reference images stay in git-ignored caches.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path
from urllib.parse import quote_plus

import requests

ROOT = Path(__file__).resolve().parent.parent
UA = {"User-Agent": "Mozilla/5.0 (research-bot; contact: none)"}


def _save(channel: str, query: str, hits: list[dict]) -> Path:
    slug = re.sub(r"[^a-z0-9]+", "-", f"{channel}-{query.lower()}")[:60].strip("-")
    d = ROOT / "cache" / "search" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / "sources.json").write_text(json.dumps(dict(channel=channel, query=query, when=time.strftime("%Y-%m-%d %H:%M"), hits=hits), indent=1, ensure_ascii=False))
    return d / "sources.json"


def web(q, n):
    """ddgs with a few backends; keeps only hits that carry a direct http(s) URL (some backends return tracking redirects)."""
    from ddgs import DDGS
    for backend in ("auto", "bing", "brave", "duckduckgo", "yahoo"):
        try:
            res = DDGS().text(q, max_results=n, backend=backend)
        except Exception:
            continue
        out = [dict(title=r.get("title"), url=r.get("href"), snippet=r.get("body")) for r in res if str(r.get("href", "")).startswith("http")]
        if out:
            return out
    return []


def reddit(q, n, sub=None):
    """Reddit's own JSON endpoint is blocked by the proxy from this IP (403) -> do not evade; fall back to the web channel restricted to reddit.com."""
    try:
        base = f"https://www.reddit.com/r/{sub}/search.json" if sub else "https://www.reddit.com/search.json"
        r = requests.get(base, params=dict(q=q, limit=n, sort="relevance", restrict_sr=1 if sub else 0), headers=UA, timeout=25)
        r.raise_for_status()
        out = []
        for c in r.json()["data"]["children"]:
            d = c["data"]
            out.append(dict(title=d["title"], url="https://www.reddit.com" + d["permalink"], snippet=(d.get("selftext") or "")[:300], sub=d["subreddit"], score=d["score"],
                            created=time.strftime("%Y-%m-%d", time.gmtime(d["created_utc"])), outbound=d.get("url")))
        return out
    except Exception:
        return web(f"site:reddit.com{'/r/' + sub if sub else ''} {q}", n)


def forum(q, n):
    return web(f"site:gtaforums.com {q}", n)


def youtube(q, n):
    import yt_dlp
    with yt_dlp.YoutubeDL(dict(quiet=True, extract_flat=True, skip_download=True)) as y:
        info = y.extract_info(f"ytsearch{n}:{q}", download=False)
    return [dict(title=e.get("title"), url=e.get("url") or f"https://www.youtube.com/watch?v={e.get('id')}", channel=e.get("channel"), duration=e.get("duration"), views=e.get("view_count"))
            for e in info.get("entries", [])]


def images(q, n):
    for attempt in range(3):
        r = requests.get("https://api.openverse.org/v1/images/", params=dict(q=q, page_size=n), headers=UA, timeout=25)
        if r.status_code != 429:
            break
        time.sleep(6 * (attempt + 1))                 # polite backoff on the shared IP's rate limit
    r.raise_for_status()
    return [dict(title=x.get("title"), url=x.get("foreign_landing_url"), image=x.get("url"), thumb=x.get("thumbnail"), license=f"{x.get('license')} {x.get('license_version')}",
                 creator=x.get("creator"), source=x.get("source")) for x in r.json().get("results", [])]


def archive(q, n):
    r = requests.get("https://archive.org/advancedsearch.php", params={"q": f'title:({q}) OR description:({q})', "fl[]": ["identifier", "title", "mediatype", "downloads", "year"], "rows": n, "output": "json", "sort[]": "downloads desc"}, headers=UA, timeout=25)
    r.raise_for_status()
    return [dict(title=d.get("title"), url="https://archive.org/details/" + d["identifier"], mediatype=d.get("mediatype"), downloads=d.get("downloads"), year=d.get("year"))
            for d in r.json()["response"]["docs"]]


def fetch(url, chars=4000):
    import trafilatura
    html = requests.get(url, headers=UA, timeout=30).text
    txt = trafilatura.extract(html, include_comments=False, include_tables=False) or ""
    return txt[:chars]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("channel", choices=["web", "reddit", "forum", "youtube", "images", "archive", "fetch"])
    ap.add_argument("query")
    ap.add_argument("-n", type=int, default=8)
    ap.add_argument("--sub")
    ap.add_argument("--chars", type=int, default=4000)
    a = ap.parse_args()
    if a.channel == "fetch":
        print(fetch(a.query, a.chars))
        return
    fn = dict(web=web, reddit=lambda q, n: reddit(q, n, a.sub), forum=forum, youtube=youtube, images=images, archive=archive)[a.channel]
    try:
        hits = fn(a.query, a.n)
    except Exception as e:           # report, never evade a block
        print(f"[{a.channel}] failed: {type(e).__name__}: {str(e)[:200]}", file=sys.stderr)
        sys.exit(2)
    p = _save(a.channel, a.query, hits)
    for h in hits:
        print("-", h.get("title"), "|", h.get("url"))
    print(f"[{a.channel}] {len(hits)} hits -> {p.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
