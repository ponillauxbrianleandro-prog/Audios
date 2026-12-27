"""Informe para pedir correcciones: un zip chico con lo necesario para entender qué pasó, SIN tus imágenes originales y SIN la clave de acceso.

Lo arma la persona con un toque («Enviar informe»); nada sale solo de la app: en el teléfono se abre la hoja de «Compartir» y vos elegís a dónde va (o no va).
Lleva: el final del registro del servidor, datos del sistema (versiones, memoria, disco), los últimos trabajos con su error, el listado de personajes (sin nombres de archivo
de tus imágenes) y, de las últimas corridas, su informe, su ficha de diseño y la obra terminada en miniatura (es lo que Kernel DIBUJÓ, no tu imagen)."""
from __future__ import annotations

import io
import json
import os
import platform
import re
import shutil
import sqlite3
import sys
import time
import zipfile
from pathlib import Path

from . import SCHEMA_VERSION, __version__
from .core import jsonio, paths

MAX_LOG = 200_000
MAX_RUNS = 4                 # corridas con su informe y miniatura
THUMB = 640


def _home() -> Path:
    return paths.home()


def _token() -> str:
    try:
        return (_home() / "token").read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def redact(text: str) -> str:
    """Saca la clave de acceso y las claves de servicios (por las dudas: nada debería tenerlas) de cualquier texto que viaje en el informe."""
    tok = _token()
    if len(tok) >= 20:
        text = text.replace(tok, "<clave>")
    text = re.sub(r"(?i)(authorization|x-kernel-token|token|api[_-]?key|secret|password)([\"'\s:=]+)([A-Za-z0-9._~+/=-]{16,})", r"\1\2<oculto>", text)
    return text


def _pkg(name: str) -> str:
    try:
        mod = __import__(name)
        return str(getattr(mod, "__version__", "instalado"))
    except Exception:    # noqa: BLE001 — opcional: no estar es un dato más
        return "no está"


def system_info(header: str = "") -> dict:
    home = _home()
    info = {"kernel": __version__, "schema_version": SCHEMA_VERSION, "python": sys.version.split()[0], "platform": platform.platform(), "machine": platform.machine(),
            "numpy": _pkg("numpy"), "scipy": _pkg("scipy"), "pillow": _pkg("PIL"), "torch": _pkg("torch"), "onnxruntime": _pkg("onnxruntime"),
            "when": time.strftime("%Y-%m-%d %H:%M:%S"), "device": (header or "").strip()[:2000]}
    try:
        du = shutil.disk_usage(home)
        info["disk_free_mb"] = round(du.free / 2 ** 20)
    except OSError:
        pass
    try:
        info["memory_mb"] = round(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2 ** 20)
    except (AttributeError, ValueError, OSError):
        pass
    try:
        info["schema_on_disk"] = int(jsonio.read_json(home / "schema.json").get("schema_version", 0))
    except Exception:    # noqa: BLE001
        info["schema_on_disk"] = None
    return info


def _log_tail() -> str:
    f = _home() / "logs" / "server.log"
    try:
        with open(f, "rb") as fh:
            fh.seek(0, os.SEEK_END)
            size = fh.tell()
            fh.seek(max(0, size - MAX_LOG))
            return fh.read().decode("utf-8", errors="replace")
    except OSError:
        return "(todavía no hay registro)"


def _jobs(limit: int = 30) -> list:
    db = paths.db_path()
    if not db.exists():
        return []
    out = []
    try:
        con = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=5)
        con.row_factory = sqlite3.Row
        try:
            for r in con.execute("SELECT id, kind, title, status, progress, message, error, created, started, finished FROM jobs ORDER BY created DESC LIMIT ?", (limit,)):
                secs = (r["finished"] - r["started"]) if r["finished"] and r["started"] else None
                out.append({"id": r["id"], "kind": r["kind"], "title": r["title"], "status": r["status"], "progress": r["progress"], "message": redact(r["message"] or "")[:300],
                            "error": redact(r["error"] or "")[:600], "seconds": round(secs, 1) if secs is not None else None,
                            "created": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(r["created"])) if r["created"] else None})
        finally:
            con.close()
    except sqlite3.Error as e:
        out.append({"error": f"no pude leer los trabajos: {e}"})
    return out


def _characters() -> tuple[list, list]:
    """-> (listado sin datos de archivos, [(cid, rid, carpeta)] de las últimas corridas)."""
    root = paths.sub("characters")
    rows, runs = [], []
    for d in sorted(root.iterdir()) if root.exists() else []:
        f = d / "character.json"
        if not f.is_file():
            continue
        try:
            m = jsonio.read_json(f)
        except Exception:    # noqa: BLE001
            continue
        r_list = m.get("runs") or []
        try:
            from .character.library import Library
            n_images = sum(1 for it in Library().refs(str(m.get("id"))).items() if it.has_pixels)
        except Exception:    # noqa: BLE001 — es un dato extra
            n_images = None
        rows.append({"id": m.get("id"), "name": str(m.get("name", ""))[:60], "kind": m.get("kind"), "type": m.get("type"), "images": n_images,
                     "runs": [{k: x.get(k) for k in ("id", "created", "quality", "type", "pct")} for x in r_list[-10:]]})
        for x in r_list[-MAX_RUNS:]:
            rd = d / "runs" / str(x.get("id"))
            if (rd / "run.json").is_file():
                runs.append((str(x.get("created") or ""), m.get("id"), x.get("id"), rd))
    runs.sort(reverse=True)
    return rows, [(c, r, p) for _, c, r, p in runs[:MAX_RUNS]]


def _thumb(path: Path) -> bytes | None:
    try:
        from PIL import Image
        with Image.open(path) as im:
            im = im.convert("RGBA" if im.mode in ("RGBA", "LA", "P") else "RGB")
            im.thumbnail((THUMB, THUMB))
            buf = io.BytesIO()
            im.save(buf, "PNG", optimize=True)
            return buf.getvalue()
    except Exception:    # noqa: BLE001 — la miniatura es un extra
        return None


LEEME = """Informe de Kernel {version} — {when}

Qué es: lo que hace falta para entender qué pasó, armado por vos con un toque. Nada se envió solo: vos elegís a dónde mandarlo (o si no).

Qué lleva
  sistema.json     versiones de Kernel, Python y bibliotecas, datos del teléfono o la PC, memoria y disco libre.
  registro.txt     el final del registro del servidor (sin la clave de acceso).
  trabajos.json    los últimos trabajos: qué eran, cómo terminaron y el error si falló.
  personajes.json  tus personajes (nombre, tipo, cuántas imágenes) y sus corridas. Sin nombres de archivo de tus imágenes.
  corridas/…       de las últimas corridas: su informe, la ficha de diseño y la obra terminada en miniatura (lo que Kernel dibujó).

Qué NO lleva: tus imágenes originales, tus capturas, tus archivos ni tu clave de acceso.
"""


def build(dest, header: str = "") -> dict:
    """Arma el zip en `dest`. -> {"path", "bytes", "entries": [nombres]}."""
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    info = system_info(header)
    chars, runs = _characters()
    entries: dict[str, bytes] = {
        "LEEME.txt": LEEME.format(version=__version__, when=info["when"]).encode("utf-8"),
        "sistema.json": json.dumps(info, ensure_ascii=False, indent=1).encode("utf-8"),
        "registro.txt": redact(f"Kernel {__version__} · {info['when']}\n{info['device']}\n\n{_log_tail()}").encode("utf-8"),
        "trabajos.json": json.dumps(_jobs(), ensure_ascii=False, indent=1).encode("utf-8"),
        "personajes.json": json.dumps(chars, ensure_ascii=False, indent=1).encode("utf-8"),
    }
    for cid, rid, folder in runs:
        base = f"corridas/{cid}/{rid}/"
        for name in ("report.json", "card.json", "card_new.json"):
            f = folder / name
            if f.is_file():
                entries[base + name] = redact(f.read_text(encoding="utf-8", errors="replace")).encode("utf-8")
        try:
            run = jsonio.read_json(folder / "run.json")
            slim = {k: v for k, v in run.items() if k not in ("sections",)}
            slim["sections"] = [{k: v for k, v in s.items() if k in ("key", "title", "audit", "metrics", "novelty", "novel", "action", "frames_count", "fps", "pose", "yaw")} for s in run.get("sections", [])]
            entries[base + "run.json"] = json.dumps(slim, ensure_ascii=False, indent=1).encode("utf-8")
        except Exception:    # noqa: BLE001
            pass
        t = _thumb(folder / "obra.png")
        if t:
            entries[base + "obra-miniatura.png"] = t
    tmp = dest.with_suffix(dest.suffix + ".part")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in entries.items():
            z.writestr(name, data)
    os.replace(tmp, dest)
    return {"path": str(dest), "bytes": dest.stat().st_size, "entries": sorted(entries)}


def build_in_reports_folder(header: str = "") -> dict:
    """El informe de la PC: queda en ~/.kernel/reports/informe-<fecha>.zip (se guardan los últimos 5)."""
    folder = _home() / "reports"
    name = "informe-" + time.strftime("%Y%m%d-%H%M%S") + ".zip"
    res = build(folder / name, header)
    old = sorted(folder.glob("informe-*.zip"))
    for f in old[:-5]:
        try:
            f.unlink()
        except OSError:
            pass
    res["name"] = name
    return res
