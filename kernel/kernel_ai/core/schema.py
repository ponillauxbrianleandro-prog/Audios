"""Versión del formato de datos de usuario y migraciones.
Regla de oro: antes de migrar se hace una copia completa en backups/ y las migraciones solo AGREGAN o transforman, nunca borran
datos del usuario. Si una migración falla se restaura la copia."""
from __future__ import annotations

import shutil
import time

from .. import SCHEMA_VERSION
from . import jsonio, paths

_MIGRATIONS = {}   # {versión_destino: función(home_path)}


def migration(to_version: int):
    def deco(fn):
        _MIGRATIONS[to_version] = fn
        return fn
    return deco


def current() -> int:
    f = paths.home() / "schema.json"
    return int(jsonio.read_json(f).get("schema_version", 0)) if f.exists() else 0


def _backup() -> str:
    dst = paths.sub("backups") / time.strftime("pre-migracion-%Y%m%d-%H%M%S")
    home = paths.home()
    dst.mkdir(parents=True, exist_ok=True)
    for item in home.iterdir():
        if item.name == "backups":
            continue
        (shutil.copytree if item.is_dir() else shutil.copy2)(item, dst / item.name)
    return str(dst)


def ensure() -> dict:
    """Deja los datos de usuario en la versión actual. Idempotente."""
    have, want = current(), SCHEMA_VERSION
    info = {"from": have, "to": want, "backup": None}
    home = paths.home()
    if have > want:
        raise RuntimeError(f"Los datos en {home} son de una versión más nueva ({have}) que este Kernel ({want}). "
                           "Actualizá Kernel; no se modificó nada.")
    if have == want:
        return info
    has_data = any(p.name not in ("backups", "schema.json") for p in home.iterdir())
    if have > 0 and has_data:
        info["backup"] = _backup()
    try:
        for v in sorted(k for k in _MIGRATIONS if have < k <= want):
            _MIGRATIONS[v](home)
    except BaseException:
        if info["backup"]:
            for item in home.iterdir():
                if item.name != "backups":
                    shutil.rmtree(item) if item.is_dir() else item.unlink()
            for item in __import__("pathlib").Path(info["backup"]).iterdir():
                (shutil.copytree if item.is_dir() else shutil.copy2)(item, home / item.name)
        raise
    for name in paths.SUBDIRS:
        paths.sub(name)
    jsonio.write_json(home / "schema.json", {"schema_version": want, "updated": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
    return info
