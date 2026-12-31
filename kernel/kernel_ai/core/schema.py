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


@migration(2)
def _runs_de_la_version_anterior(home):
    """0.3: las corridas hechas por Kernel 0.2 (el muñeco recortado de tu imagen) quedan marcadas `engine: "0.2"` en su ficha y en su `run.json`, para que la interfaz las muestre
    como «versión anterior» y no se confundan con las nuevas (que dibuja el maniquí sin mirar tu imagen). Solo AGREGA ese campo: no borra ni cambia nada más."""
    chars = home / "characters"
    if not chars.is_dir():
        return
    for d in sorted(chars.iterdir()):
        ficha = d / "character.json"
        if not ficha.is_file():
            continue
        meta = jsonio.read_json(ficha)
        cambio = False
        for r in meta.get("runs", []):
            if isinstance(r, dict) and "engine" not in r:
                r["engine"] = "0.2"
                cambio = True
            run_json = d / "runs" / str(r.get("id", "")) / "run.json" if isinstance(r, dict) else None
            if run_json is not None and run_json.is_file():
                run = jsonio.read_json(run_json)
                if "engine" not in run:
                    run["engine"] = "0.2"
                    jsonio.write_json(run_json, run)
        if cambio:
            jsonio.write_json(ficha, meta)


@migration(3)
def _replicas_de_la_version_anterior(home):
    """0.4: las réplicas hechas antes (Kernel 0.3: sin partes por celda, sin poses ni 3D) quedan marcadas `engine: "0.3"` en su `resumen.json`; las nuevas llevan `engine: "0.4"`.
    Solo AGREGA ese campo: ningún archivo se borra ni se reescribe de otra forma."""
    chars = home / "characters"
    if not chars.is_dir():
        return
    for resumen in sorted(chars.glob("*/replica/*/resumen.json")):
        try:
            data = jsonio.read_json(resumen)
        except Exception:                                   # un archivo roto no frena la migración ni se toca
            continue
        if isinstance(data, dict) and "engine" not in data:
            data["engine"] = "0.3"
            jsonio.write_json(resumen, data)


@migration(4)
def _perfiles(home):
    """0.5: aparece `profiles/` (estilo, personaje, prenda y escenario con versiones). No toca nada existente."""
    (home / "profiles").mkdir(exist_ok=True)


@migration(5)
def _proyectos_de_juego(home):
    """0.6: aparecen `juegos/` (proyectos persistentes) y, al usarse, `lengua.sqlite` y `modelos/`. No toca nada existente."""
    (home / "juegos").mkdir(exist_ok=True)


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
