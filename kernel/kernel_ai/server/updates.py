"""Actualizaciones: qué versión es ésta y qué hay publicado en la página de descargas (`kernel-latest`, del repositorio en GitHub).
Solo sale a internet cuando la persona aprieta «Buscar actualización»: pide un archivo público chico y no manda ningún dato suyo."""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from pathlib import Path

from .. import __version__

REPO = "ponillauxbrianleandro-prog/Audios"
TAG = "kernel-latest"
INFO_URL = f"https://github.com/{REPO}/releases/download/{TAG}/kernel-latest.json"
PAGE_URL = f"https://github.com/{REPO}/releases/tag/{TAG}"
MAX_BYTES = 256 * 1024
STAMP = Path(__file__).resolve().parents[1] / "data" / "build.json"       # lo escribe packaging/stamp_build.py al armar cada paquete
_COMMIT = re.compile(r"^[0-9a-f]{7,40}$")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")


class UpdateError(Exception):
    """No se pudo saber si hay una versión nueva (el mensaje es para la persona)."""


def local() -> dict:
    """La versión que está corriendo. `commit` y `date` vienen del sello que pone la compilación; desde el código fuente no hay sello."""
    out = {"version": __version__, "commit": None, "date": None}
    try:
        stamp = json.loads(STAMP.read_text(encoding="utf-8"))
        if _COMMIT.match(str(stamp.get("commit", ""))):
            out["commit"] = stamp["commit"]
        if _DATE.match(str(stamp.get("date", ""))):
            out["date"] = stamp["date"]
    except (OSError, ValueError, AttributeError):
        pass
    return out


def download(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "kernel-update-check", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=15) as r:
        data = r.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise UpdateError("la página de descargas contestó algo demasiado grande")
    return data


def parse(data: bytes) -> dict:
    """De `kernel-latest.json` (lo arma la publicación) se toma solo lo que se usa, con el formato verificado."""
    try:
        info = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise UpdateError("la página de descargas contestó algo que no entiendo") from None
    if not isinstance(info, dict) or info.get("schema") != 1 or not _COMMIT.match(str(info.get("commit", ""))):
        raise UpdateError("la página de descargas contestó algo que no entiendo")
    date = str(info.get("date", ""))
    return {"version": str(info.get("version", ""))[:40], "commit": info["commit"], "date": date if _DATE.match(date) else None}


def newer(current: dict, latest: dict) -> bool | None:
    """¿Lo publicado es más nuevo que lo que corre? None si no se puede saber (corriendo desde el código fuente, sin sello)."""
    if not current.get("commit"):
        return None
    a, b = current["commit"], latest["commit"]
    if a.startswith(b) or b.startswith(a):
        return False
    return not (current.get("date") and latest.get("date") and latest["date"] <= current["date"])


def check(fetch=None) -> dict:
    current = local()
    try:
        raw = (fetch or download)(INFO_URL)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise UpdateError("todavía no hay una versión publicada con datos de actualización") from None
        raise UpdateError(f"la página de descargas contestó con un error (HTTP {e.code})") from None
    except OSError as e:
        raise UpdateError(f"no pude conectarme para buscar actualizaciones: revisá tu conexión ({e.__class__.__name__})") from None
    latest = parse(raw)
    return {"current": current, "latest": latest, "available": newer(current, latest), "page": PAGE_URL}
