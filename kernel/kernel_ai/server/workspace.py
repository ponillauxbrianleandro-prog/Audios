"""Espacio de trabajo del usuario: todo lo que la aplicación guarda en KERNEL_HOME (~/.kernel por defecto).

  datasets/<nombre>/   referencias numeradas por orden de llegada (ver dataset/store.py)
  capsules/<id>.json   estilos aprendidos («cápsulas»)
  projects/<id>/       proyectos de producción: project.json + outputs/
  settings.json        ajustes (idioma, red local, puerto…)
  token                clave para el modo red local (permisos 0600)
  kernel.sqlite        cola de trabajos
  backups/             copia completa antes de cada migración

Actualizar Kernel NUNCA toca esta carpeta salvo por las migraciones de `core/schema.py`, que hacen copia previa y solo agregan."""
from __future__ import annotations

import json
import os
import re
import secrets
import shutil
import threading
import time
from pathlib import Path

from .. import SCHEMA_VERSION, __version__
from ..artistic.capsule import StyleCapsule
from ..core import jsonio, paths, schema
from ..core.errors import UserError
from ..dataset.store import Store

RESERVADOS_WINDOWS = re.compile(r"^(con|prn|aux|nul|com[0-9]|lpt[0-9])$", re.IGNORECASE)


class _NombreValido:
    """Nombre de un conjunto de referencias = nombre de una carpeta: letras, números, - y _ (hasta 40) y que no sea un nombre de dispositivo de Windows (con, nul, aux, prn, com1…lpt9),
    que ahí no se puede crear como carpeta ni como archivo (aunque lleve extensión)."""
    _rx = re.compile(r"^[A-Za-z0-9_-]{1,40}$")

    def match(self, s):
        m = self._rx.match(s) if isinstance(s, str) else None
        return m if m and not RESERVADOS_WINDOWS.match(s) else None


NAME_RX = _NombreValido()
ID_RX = re.compile(r"^[a-z0-9_]{3,40}$")
DEFAULT_SETTINGS = {"lang": "es", "theme": "auto", "lan": False, "port": 8765, "background": False, "max_upload_mb": 25}
SETTING_TYPES = {"lang": ("es", "en"), "theme": ("auto", "light", "dark"), "lan": bool, "port": int, "background": bool, "max_upload_mb": int}


class WorkspaceError(UserError):
    """Pedido inválido (nombre mal formado, objeto inexistente…): se informa al usuario tal cual."""


def _atomic_write(path: Path, text: str, mode: int | None = None):
    tmp = path.with_name(path.name + f".tmp{os.getpid()}")
    tmp.write_text(text, encoding="utf-8")
    if mode is not None:
        os.chmod(tmp, mode)
    os.replace(tmp, path)


class Workspace:
    def __init__(self, home: str | os.PathLike | None = None):
        if home is not None:
            os.environ["KERNEL_HOME"] = str(home)
        self.home = paths.home()
        self.migration = schema.ensure()
        self._lock = threading.RLock()
        self._stores: dict[str, Store] = {}
        for name in ("projects", "capsules", "datasets"):
            paths.sub(name)

    # ------------------------------------------------------------------ ajustes
    def settings(self) -> dict:
        f = self.home / "settings.json"
        data = dict(DEFAULT_SETTINGS)
        if f.exists():
            try:
                data.update({k: v for k, v in jsonio.read_json(f).items() if k in DEFAULT_SETTINGS})
            except (ValueError, OSError):
                pass   # un archivo roto no impide arrancar: se usan los valores de fábrica y el siguiente guardado lo arregla
        return data

    def update_settings(self, patch: dict) -> dict:
        if not isinstance(patch, dict):
            raise WorkspaceError("los ajustes tienen que ser un objeto {nombre: valor}")
        cur = self.settings()
        for k, v in patch.items():
            if k not in SETTING_TYPES:
                raise WorkspaceError(f"ajuste desconocido: {k}")
            kind = SETTING_TYPES[k]
            if isinstance(kind, tuple):
                if v not in kind:
                    raise WorkspaceError(f"{k}: tiene que ser uno de {', '.join(kind)}")
            elif kind is bool:
                if not isinstance(v, bool):
                    raise WorkspaceError(f"{k}: tiene que ser verdadero o falso")
            elif kind is int:
                if isinstance(v, bool) or not isinstance(v, int):
                    raise WorkspaceError(f"{k}: tiene que ser un número entero")
                lo, hi = {"port": (1024, 65535), "max_upload_mb": (1, 200)}[k]
                if not lo <= v <= hi:
                    raise WorkspaceError(f"{k}: tiene que estar entre {lo} y {hi}")
            cur[k] = v
        with self._lock:
            _atomic_write(self.home / "settings.json", json.dumps(cur, indent=1, ensure_ascii=False) + "\n")
        return cur

    def token(self) -> str:
        """Clave del modo red local. Se crea la primera vez que hace falta y queda en un archivo solo legible por el usuario."""
        f = self.home / "token"
        with self._lock:
            if f.exists():
                t = f.read_text(encoding="utf-8").strip()
                if len(t) >= 20:
                    return t
            t = secrets.token_urlsafe(24)
            _atomic_write(f, t + "\n", 0o600)
            return t

    def rotate_token(self) -> str:
        """Cambia la clave del modo red local (los dispositivos que la tenían quedan afuera)."""
        with self._lock:
            (self.home / "token").unlink(missing_ok=True)
        return self.token()

    # ------------------------------------------------------------------ conjuntos de referencias
    def dataset(self, name: str = "default") -> Store:
        if not isinstance(name, str) or not NAME_RX.match(name):
            raise WorkspaceError("nombre de conjunto inválido (letras, números, - y _; hasta 40 caracteres; no «con», «nul», «aux», «prn», «com1»…)")
        with self._lock:
            if name not in self._stores:
                self._stores[name] = Store(name)
            return self._stores[name]

    def datasets(self) -> list[dict]:
        out = []
        root = paths.sub("datasets")
        for d in sorted(root.iterdir()):
            if d.is_dir() and (d / "dataset.sqlite").exists() and NAME_RX.match(d.name):
                out.append({"name": d.name, "count": len(self.dataset(d.name))})
        if not any(x["name"] == "default" for x in out):
            out.insert(0, {"name": "default", "count": 0})
        return out

    # ------------------------------------------------------------------ estilos (cápsulas)
    def capsule_path(self, cid: str) -> Path:
        if not isinstance(cid, str) or not ID_RX.match(cid):
            raise WorkspaceError("identificador de estilo inválido")
        return paths.sub("capsules") / f"{cid}.json"

    def capsule_put(self, cap: StyleCapsule) -> str:
        cid = cap.id
        _atomic_write(self.capsule_path(cid), jsonio.dumps(cap.to_dict(), indent=1) + "\n")
        return cid

    def capsule_get(self, cid: str) -> StyleCapsule:
        f = self.capsule_path(cid)
        if not f.exists():
            raise WorkspaceError(f"no existe el estilo {cid}")
        return StyleCapsule.load(f)

    def capsule_header(self, cap: StyleCapsule) -> dict:
        return {"id": cap.id, "name": cap.name, "mode": cap.mode, "created": cap.created, "palette": [p["hex"] for p in cap.palette][:12],
                "summary": cap.summary_es(), "n_sources": len(cap.sources), "has_model": bool(cap.model)}

    def capsules(self) -> list[dict]:
        out = []
        for f in sorted(paths.sub("capsules").glob("*.json")):
            try:
                out.append(self.capsule_header(StyleCapsule.load(f)))
            except (ValueError, KeyError, OSError):
                out.append({"id": f.stem, "name": f.stem, "mode": "?", "created": "", "palette": [], "summary": "No se pudo leer este archivo (¿formato de otra versión?).",
                            "n_sources": 0, "has_model": False, "broken": True})
        return sorted(out, key=lambda c: c["created"], reverse=True)

    def capsule_delete(self, cid: str) -> bool:
        f = self.capsule_path(cid)
        if not f.exists():
            return False
        dst = paths.sub("backups") / "capsulas-borradas"
        dst.mkdir(parents=True, exist_ok=True)
        shutil.move(str(f), str(dst / f"{cid}-{time.strftime('%Y%m%d-%H%M%S')}.json"))   # nada se borra para siempre: queda en backups/
        return True

    # ------------------------------------------------------------------ proyectos
    def project_dir(self, pid: str) -> Path:
        if not isinstance(pid, str) or not ID_RX.match(pid):
            raise WorkspaceError("identificador de proyecto inválido")
        return paths.sub("projects") / pid

    def project_create(self, name: str, **fields) -> dict:
        name = (name or "").strip()
        if not name or len(name) > 60:
            raise WorkspaceError("el proyecto necesita un nombre de hasta 60 caracteres")
        pid = "p_" + secrets.token_hex(4)
        p = {"id": pid, "name": name, "created": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "dataset": "default", "capsule": None, "blend": [],
             "brief": "", "platform": {}, "spec": {}, "outputs": []}
        p.update(self._clean_project_fields(fields))
        d = self.project_dir(pid)
        (d / "outputs").mkdir(parents=True, exist_ok=True)
        self._project_write(p)
        return p

    @staticmethod
    def _clean_project_fields(fields: dict) -> dict:
        out = {}
        for k, v in fields.items():
            if k == "name":
                if not isinstance(v, str) or not v.strip() or len(v) > 60:
                    raise WorkspaceError("el proyecto necesita un nombre de hasta 60 caracteres")
                out[k] = v.strip()
            elif k == "brief":
                if not isinstance(v, str) or len(v) > 20000:
                    raise WorkspaceError("la descripción tiene que ser texto de hasta 20000 caracteres")
                out[k] = v
            elif k == "dataset":
                if not isinstance(v, str) or not NAME_RX.match(v):
                    raise WorkspaceError("nombre de conjunto inválido")
                out[k] = v
            elif k == "capsule":
                if v is not None and (not isinstance(v, str) or not ID_RX.match(v)):
                    raise WorkspaceError("identificador de estilo inválido")
                out[k] = v
            elif k == "blend":
                if not isinstance(v, list) or len(v) > 8 or not all(isinstance(b, dict) and ID_RX.match(str(b.get("id", ""))) and isinstance(b.get("weight", 1), (int, float)) for b in v):
                    raise WorkspaceError("la mezcla de estilos es una lista de hasta 8 {id, weight}")
                out[k] = [{"id": b["id"], "weight": float(b.get("weight", 1))} for b in v]
            elif k in ("platform", "spec"):
                if not isinstance(v, dict) or len(json.dumps(v)) > 50000:
                    raise WorkspaceError(f"{k}: tiene que ser un objeto de tamaño razonable")
                out[k] = v
            else:
                raise WorkspaceError(f"campo de proyecto desconocido: {k}")
        return out

    def _project_write(self, p: dict):
        d = self.project_dir(p["id"])
        d.mkdir(parents=True, exist_ok=True)
        _atomic_write(d / "project.json", json.dumps(p, indent=1, ensure_ascii=False) + "\n")

    def project_get(self, pid: str) -> dict:
        f = self.project_dir(pid) / "project.json"
        if not f.exists():
            raise WorkspaceError(f"no existe el proyecto {pid}")
        p = jsonio.read_json(f)
        p["outputs"] = self.project_outputs(pid)
        return p

    def project_update(self, pid: str, fields: dict) -> dict:
        with self._lock:
            p = self.project_get(pid)
            p.update(self._clean_project_fields(fields))
            p.pop("outputs", None)
            self._project_write(p)
        return self.project_get(pid)

    def projects(self) -> list[dict]:
        out = []
        for d in sorted(paths.sub("projects").iterdir()):
            f = d / "project.json"
            if d.is_dir() and ID_RX.match(d.name) and f.exists():
                try:
                    p = jsonio.read_json(f)
                    out.append({"id": p["id"], "name": p["name"], "created": p.get("created", ""), "dataset": p.get("dataset", "default"), "capsule": p.get("capsule"),
                                "platform": (p.get("platform") or {}).get("platform")})
                except (ValueError, KeyError, OSError):
                    continue
        return sorted(out, key=lambda p: p["created"], reverse=True)

    def project_delete(self, pid: str) -> bool:
        d = self.project_dir(pid)
        if not d.exists():
            return False
        dst = paths.sub("backups") / "proyectos-borrados"
        dst.mkdir(parents=True, exist_ok=True)
        shutil.move(str(d), str(dst / f"{pid}-{time.strftime('%Y%m%d-%H%M%S')}"))
        return True

    def output_dir(self, pid: str) -> Path:
        d = self.project_dir(pid) / "outputs"
        d.mkdir(parents=True, exist_ok=True)
        return d

    def project_outputs(self, pid: str) -> list[dict]:
        d = self.output_dir(pid)
        return [{"name": f.name, "bytes": f.stat().st_size, "modified": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(f.stat().st_mtime))}
                for f in sorted(d.iterdir(), key=lambda f: f.stat().st_mtime, reverse=True) if f.is_file()]

    def output_file(self, pid: str, name: str) -> Path:
        """Archivo de salida por nombre (sin rutas): lo único que el cliente puede pedir descargar."""
        if not isinstance(name, str) or name != Path(name).name or name.startswith("."):
            raise WorkspaceError("nombre de archivo inválido")
        f = self.output_dir(pid) / name
        if not f.is_file():
            raise WorkspaceError(f"no existe la salida {name}")
        return f

    # ------------------------------------------------------------------ estado
    def info(self) -> dict:
        return {"version": __version__, "schema_version": SCHEMA_VERSION, "home": str(self.home), "migration": self.migration}

    def close(self):
        with self._lock:
            stores = list(self._stores.values())
            characters = getattr(self, "_characters", None)          # la biblioteca de personajes (ver server/characters.py)
            if characters is not None:
                stores.append(characters)
            for s in stores:
                try:
                    s.close()
                except Exception:   # noqa: BLE001 — cerrar no puede impedir cerrar el resto
                    pass
            self._stores.clear()
            self._characters = None
