#!/usr/bin/env python3
"""Busca efectos de sonido CC0 en OpenGameArt y lista sus archivos.
  python3 buscar_oga.py "campfire" "chewing" ...   → por cada página: título · licencia · archivos de audio
Solo se aceptan páginas cuya licencia declarada incluya CC0 (o dominio público)."""
import html
import re
import sys
import time

import requests

UA = {"User-Agent": "Mozilla/5.0 (documental-sfx-research)"}
S = requests.Session()
S.headers.update(UA)


def pagina(url):
    return S.get(url, timeout=40).text


def buscar(q, lic=4, tipo=12, max_paginas=8):
    h = S.get("https://opengameart.org/art-search-advanced", params={"keys": q, "field_art_type_tid[]": tipo, "field_art_licenses_tid[]": lic,
                                                                    "sort_by": "count", "sort_order": "DESC"}, timeout=40).text
    links = []
    for l in re.findall(r'href="(/content/[a-z0-9\-]+)"', h):
        if l not in links and l not in ("/content/faq", "/content/art-license", "/content/submit-art"):
            links.append(l)
    out = []
    for l in links[:max_paginas]:
        try:
            p = pagina("https://opengameart.org" + l)
        except Exception:                                                        # noqa: BLE001
            continue
        titulo = html.unescape(re.sub(r"\s+", " ", (re.search(r"<title>(.*?)\|", p, re.S) or [0, "?"])[1]).strip())
        lic_ok = bool(re.search(r"CC0", p))
        files = sorted(set(re.findall(r'(https?://opengameart\.org/sites/default/files/[^"\' ]+\.(?:ogg|wav|mp3|flac))', p)))
        out.append((titulo, "CC0" if lic_ok else "?", "https://opengameart.org" + l, files))
        time.sleep(0.6)
    return out


if __name__ == "__main__":
    for q in sys.argv[1:]:
        print(f"\n## {q}")
        for t, lic, u, files in buscar(q):
            print(f"  [{lic}] {t[:60]:60s} {len(files):2d} archivos  {u}")
            for f in files[:3]:
                print("        ", f.split("/")[-1])
