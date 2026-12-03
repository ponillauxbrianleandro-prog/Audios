#!/usr/bin/env python3
"""Busca sonidos con licencia libre en Wikimedia Commons (CC0 / dominio público / CC-BY / CC-BY-SA) y lista candidatos.
  python3 buscar_commons.py "campfire crackling" [más términos]  → tabla: título · duración · licencia · autor · url
"""
import re
import sys

import requests

API = "https://commons.wikimedia.org/w/api.php"
UA = {"User-Agent": "documental-sfx-research/1.0 (uso educativo)"}
OK_LIC = re.compile(r"(cc0|public domain|pd|cc[- ]by(?!-nc)|cc[- ]by-sa|attribution)", re.I)
NO_LIC = re.compile(r"(nc|noncommercial|nd)\b", re.I)


def buscar(q, n=12):
    r = requests.get(API, params=dict(action="query", format="json", generator="search", gsrsearch=f"{q} filetype:audio", gsrnamespace=6, gsrlimit=n,
                                      prop="imageinfo", iiprop="url|size|mime|extmetadata|mediatype"), headers=UA, timeout=30).json()
    out = []
    for p in (r.get("query", {}).get("pages", {}) or {}).values():
        ii = (p.get("imageinfo") or [{}])[0]
        em = ii.get("extmetadata", {})
        lic = em.get("LicenseShortName", {}).get("value", "?")
        aut = re.sub("<[^>]+>", "", em.get("Artist", {}).get("value", "?"))[:40]
        dur = em.get("Duration", {}).get("value", "?") if "Duration" in em else "?"
        ok = bool(OK_LIC.search(lic)) and not NO_LIC.search(lic)
        out.append((p["title"], ii.get("size", 0), lic, aut, ii.get("url", ""), ok))
    return out


if __name__ == "__main__":
    for q in sys.argv[1:]:
        print(f"\n## {q}")
        for t, sz, lic, aut, url, ok in buscar(q):
            print(f"{'✓' if ok else '✗'} {t[:60]:60s} {sz/1024:7.0f} KB  {lic[:18]:18s} {aut:40s}")
