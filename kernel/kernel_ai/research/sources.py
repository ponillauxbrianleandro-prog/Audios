"""Fuentes ABIERTAS de imágenes para investigar estilos. Cada adaptador devuelve candidatos con procedencia (autor, licencia, página);
la imagen en sí se analiza en memoria (`images.py`) y no se guarda. Un adaptador que falla (límite de pedidos, bloqueo) no tumba a los demás."""
from __future__ import annotations

import random
import re
import urllib.parse as up
from dataclasses import asdict, dataclass

from .http import FetchError, Polite

OPEN = {"cc0", "pdm", "public domain", "cc0 1.0", "cc by", "cc by-sa", "by", "by-sa", "cc by 4.0", "cc by-sa 4.0", "cc by 3.0", "cc by-sa 3.0", "cc by 2.0", "cc by-sa 2.0"}
PUBLIC_DOMAIN = {"cc0", "pdm", "public domain", "cc0 1.0"}


@dataclass
class Candidate:
    source: str
    title: str
    creator: str
    license: str
    license_url: str
    page_url: str
    image_url: str
    width: int | None = None
    height: int | None = None
    date: str = ""

    def provenance(self) -> dict:
        d = asdict(self)
        d.pop("image_url")
        return {**d, "origin": self.source}


def _clean(s) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", str(s or ""))).strip()


def _num(v) -> int | None:
    """Las APIs devuelven medidas como número o como texto («900»): siempre entero, o None si no sirve."""
    try:
        n = int(float(str(v).strip()))
    except (TypeError, ValueError):
        return None
    return n if n > 0 else None


def _get_json(client: Polite, url: str):
    return client.get(url, accept=("application/json",)).json()


def cleveland(client: Polite, query: str, n: int = 10, skip: int = 0) -> list[Candidate]:
    q = up.urlencode({"q": query, "has_image": 1, "cc0": 1, "limit": n, "skip": skip, "fields": "id,title,creators,images,url,share_license_status,creation_date"})
    out = []
    for a in _get_json(client, f"https://openaccess-api.clevelandart.org/api/artworks/?{q}").get("data", []):
        web = ((a.get("images") or {}).get("web") or {})
        if not web.get("url") or (a.get("share_license_status") or "").upper() != "CC0":
            continue
        who = "; ".join(_clean(c.get("description")) for c in (a.get("creators") or [])[:2]) or "autoría desconocida"
        out.append(Candidate("cleveland", _clean(a.get("title")), who, "CC0", "https://creativecommons.org/publicdomain/zero/1.0/", a.get("url") or "", web["url"],
                             _num(web.get("width")), _num(web.get("height")), _clean(a.get("creation_date"))))
    return out


def artic(client: Polite, query: str, n: int = 10, page: int = 1, width: int = 843) -> list[Candidate]:
    q = up.urlencode({"q": query, "query[term][is_public_domain]": "true", "limit": n, "page": page, "fields": "id,title,artist_title,image_id,is_public_domain,date_display,thumbnail"})
    d = _get_json(client, f"https://api.artic.edu/api/v1/artworks/search?{q}")
    iiif = (d.get("config") or {}).get("iiif_url") or "https://www.artic.edu/iiif/2"
    out = []
    for a in d.get("data", []):
        if not a.get("image_id") or not a.get("is_public_domain"):
            continue
        th = a.get("thumbnail") or {}
        out.append(Candidate("artic", _clean(a.get("title")), _clean(a.get("artist_title")) or "autoría desconocida", "CC0", "https://creativecommons.org/publicdomain/zero/1.0/",
                             f"https://www.artic.edu/artworks/{a['id']}", f"{iiif}/{a['image_id']}/full/{width},/0/default.jpg", _num(th.get("width")), _num(th.get("height")), _clean(a.get("date_display"))))
    return out


def openverse(client: Polite, query: str, n: int = 10, licenses=("cc0", "pdm")) -> list[Candidate]:
    q = up.urlencode({"q": query, "page_size": n, "license": ",".join(licenses), "mature": "false"})
    out = []
    for a in _get_json(client, f"https://api.openverse.org/v1/images/?{q}").get("results", []):
        if not a.get("url"):
            continue
        out.append(Candidate("openverse", _clean(a.get("title")), _clean(a.get("creator")) or "autoría desconocida", (a.get("license") or "").upper() or "desconocida",
                             a.get("license_url") or "", a.get("foreign_landing_url") or "", a.get("thumbnail") or a["url"], _num(a.get("width")), _num(a.get("height"))))
    return out


def wikimedia(client: Polite, query: str, n: int = 10, thumb_width: int = 768) -> list[Candidate]:
    q = up.urlencode({"action": "query", "generator": "search", "gsrsearch": f"{query} filetype:bitmap", "gsrnamespace": 6, "gsrlimit": n, "prop": "imageinfo",
                      "iiprop": "url|size|extmetadata", "iiurlwidth": thumb_width, "format": "json", "formatversion": 2})
    out = []
    for p in (_get_json(client, f"https://commons.wikimedia.org/w/api.php?{q}").get("query") or {}).get("pages", []):
        ii = (p.get("imageinfo") or [{}])[0]
        md = ii.get("extmetadata") or {}
        lic = _clean((md.get("LicenseShortName") or {}).get("value"))
        if not (ii.get("thumburl") or ii.get("url")):
            continue
        out.append(Candidate("wikimedia", _clean(p.get("title")).removeprefix("File:"), _clean((md.get("Artist") or {}).get("value")) or "autoría desconocida", lic or "desconocida",
                             _clean((md.get("LicenseUrl") or {}).get("value")), ii.get("descriptionurl") or "", ii.get("thumburl") or ii["url"], _num(ii.get("width")), _num(ii.get("height"))))
    return out


def met(client: Polite, query: str, n: int = 10) -> list[Candidate]:
    q = up.urlencode({"q": query, "hasImages": "true", "limit": n * 2, "offset": 0})
    base = "https://collectionapi.metmuseum.org/public/collection"
    out = []
    for oid in (_get_json(client, f"{base}/v1.1/search?{q}").get("objectIDs") or [])[:n * 2]:          # la búsqueda v1 se retiró en 2026
        if len(out) >= n:
            break
        try:
            a = _get_json(client, f"{base}/v1/objects/{int(oid)}")
        except FetchError as e:
            if e.kind != "not_found":                  # un objeto retirado no tumba la búsqueda; cualquier otro fallo sí se informa
                raise
            continue
        if not a.get("isPublicDomain") or not a.get("primaryImageSmall"):
            continue
        out.append(Candidate("met", _clean(a.get("title")), _clean(a.get("artistDisplayName")) or "autoría desconocida", "CC0", "https://creativecommons.org/publicdomain/zero/1.0/",
                             a.get("objectURL") or "", a["primaryImageSmall"], None, None, _clean(a.get("objectDate"))))
    return out


def polyhaven(client: Polite, query: str, n: int = 10) -> list[Candidate]:
    """Materiales, modelos y cielos CC0. La API lista todo: se filtra acá por las palabras de la consulta."""
    palabras = [w for w in query.lower().split() if len(w) > 2]
    puntuados = []
    for clave, a in _get_json(client, "https://api.polyhaven.com/assets?t=textures").items():
        texto = " ".join([clave, str(a.get("name", "")), *a.get("tags", []), *a.get("categories", [])]).lower()
        k = sum(w in texto for w in palabras)
        if k:
            puntuados.append((-k, -int(a.get("download_count") or 0), clave, a))
    return [Candidate("polyhaven", _clean(a.get("name") or clave), ", ".join(a.get("authors") or {}) or "Poly Haven", "CC0", "https://creativecommons.org/publicdomain/zero/1.0/",
                      f"https://polyhaven.com/a/{clave}", f"https://cdn.polyhaven.com/asset_img/thumbs/{clave}.png?height=512") for _, _, clave, a in sorted(puntuados)[:n]]


def ambientcg(client: Polite, query: str, n: int = 10) -> list[Candidate]:
    q = up.urlencode({"q": query, "limit": n, "type": "Material", "include": "imageData,displayData"})
    out = []
    for a in _get_json(client, f"https://ambientcg.com/api/v2/full_json?{q}").get("foundAssets", []):
        imgs = a.get("previewImage") or {}
        url = imgs.get("512-PNG") or imgs.get("512-JPG-FFFFFF") or next(iter(imgs.values()), "")
        if url:
            out.append(Candidate("ambientcg", _clean(a.get("displayName") or a.get("assetId")), "ambientCG", "CC0", "https://creativecommons.org/publicdomain/zero/1.0/",
                                 f"https://ambientcg.com/view?id={a.get('assetId')}", url))
    return out


LICENCIAS_DE_CODIGO = {"MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "CC0-1.0", "Unlicense", "Zlib", "ISC", "MPL-2.0"}


def repositorios(client: Polite, query: str, n: int = 10) -> list[dict]:
    """Herramientas y técnicas en GitHub. Informa la licencia declarada del CÓDIGO; no baja nada ni dice nada sobre los pesos."""
    q = up.urlencode({"q": query, "sort": "stars", "per_page": n})
    out = []
    for r in _get_json(client, f"https://api.github.com/search/repositories?{q}").get("items", []):
        lic = ((r.get("license") or {}).get("spdx_id") or "")
        out.append({"nombre": r.get("full_name", ""), "url": r.get("html_url", ""), "que": _clean(r.get("description"))[:240], "estrellas": int(r.get("stargazers_count") or 0),
                    "licencia": lic or "sin licencia declarada", "usable": lic in LICENCIAS_DE_CODIGO, "actualizado": str(r.get("pushed_at", ""))[:10],
                    "archivado": bool(r.get("archived"))})
    return out


ADAPTERS = {"cleveland": cleveland, "artic": artic, "openverse": openverse, "wikimedia": wikimedia, "met": met, "polyhaven": polyhaven, "ambientcg": ambientcg}


def is_open(c: Candidate, public_domain_only: bool = False) -> bool:
    lic = c.license.strip().lower()
    return lic in (PUBLIC_DOMAIN if public_domain_only else OPEN)


def search(client: Polite, query: str, sources=("cleveland", "artic"), n: int = 10, public_domain_only: bool = True):
    """-> (candidatos abiertos, errores {fuente: «tipo: mensaje»}). Una fuente caída o limitada solo aparece en `errores`."""
    cands, errors = [], {}
    for s in sources:
        try:
            cands += [c for c in ADAPTERS[s](client, query, n) if is_open(c, public_domain_only)]
        except FetchError as e:
            errors[s] = f"{e.kind}: {e}"
    return cands, errors


def pick(cands: list[Candidate], seed: int | str = 0) -> Candidate | None:
    """Elección reproducible (misma semilla, mismo resultado) de un candidato entre varios."""
    return random.Random(str(seed)).choice(cands) if cands else None
