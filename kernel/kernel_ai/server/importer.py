"""Traer estilos (cápsulas) de una carpeta o de una rama de un repositorio de git.

Un estilo viaja como un archivo de texto `NOMBRE.kernel-style.txt` (lo que baja el botón «Descargar» de la app y escribe `kernel capsule export --out`).
Este módulo busca esos archivos y los importa de a uno. Reglas que no se negocian:
  · Solo se LEE texto y se interpreta como JSON/bloque de estilo: no se ejecuta, no se compila ni se instala nada de lo que traiga la carpeta o la rama.
  · De un repositorio de git solo se leen los blobs con nombre de estilo (`git cat-file`): nunca se hace `checkout`, así que no corre ningún gancho (hook), no se crean enlaces
    simbólicos ni archivos en el disco, y los nombres raros (con «:» o «..») no pueden escribir fuera de ningún lado.
  · Tope de archivos, de tamaño y de profundidad; los errores de un archivo no frenan a los demás y quedan listados.
  · Dirección del repositorio: solo `https://`, sin usuario ni clave, solo el puerto 443 y nada de máquinas locales o privadas (la app no tiene que servir de puente a tu red).
"""
from __future__ import annotations

import ipaddress
import json
import os
import re
import shutil
import socket
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import urlsplit

from ..artistic.capsule import StyleCapsule
from ..core import paths
from .workspace import Workspace, WorkspaceError

FILE_RX = re.compile(r"\.kernel-?style(\.(txt|json))?$", re.I)
MAX_FILE_BYTES = 12 * 1024 * 1024
MAX_FILES = 200
MAX_DEPTH = 4
GIT_TIMEOUT = 180
_REF_RX = re.compile(r"[A-Za-z0-9._][A-Za-z0-9._/-]{0,99}")
_PATH_RX = re.compile(r"[A-Za-z0-9._][A-Za-z0-9._/-]{0,119}")
_URL_PATH_RX = re.compile(r"/[A-Za-z0-9._~%+/-]{1,200}")
_HOST_RX = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9.-]{0,251}[A-Za-z0-9])?")
_TLD_RX = re.compile(r"[a-z]{2,63}|xn--[a-z0-9-]{1,59}")
_LOCAL_SUFFIXES = (".local", ".localhost", ".internal", ".lan", ".home", ".corp", ".intranet")


def parse_capsule_text(text: str) -> StyleCapsule:
    """Bloque pegado o contenido de un archivo (JSON o bloque «BEGIN KERNEL STYLE»). Nada se ejecuta: solo se lee JSON."""
    if not isinstance(text, str) or not text.strip():
        raise WorkspaceError("pegá el bloque de estilo o elegí un archivo")
    if len(text) > MAX_FILE_BYTES:
        raise WorkspaceError("el bloque de estilo es demasiado grande")
    t = text.strip()
    try:
        return StyleCapsule.from_dict(json.loads(t)) if t.startswith("{") else StyleCapsule.from_text(t)
    except (ValueError, KeyError, TypeError) as e:
        raise WorkspaceError(f"no es un estilo válido de Kernel: {e}") from e


def _result(**extra) -> dict:
    return {**extra, "imported": [], "skipped": [], "errors": []}


def _import_one(ws: Workspace, label: str, data: bytes, res: dict) -> None:
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        res["errors"].append({"file": label, "error": "no es un archivo de texto (UTF-8)"})
        return
    try:
        cap = parse_capsule_text(text)
        new = not ws.capsule_path(cap.id).exists()
        cid = ws.capsule_put(cap)
    except WorkspaceError as e:
        res["errors"].append({"file": label, "error": str(e)})
        return
    res["imported"].append({"file": label, "id": cid, "name": cap.name, "new": new})


# ----------------------------------------------------------------------------------------------------- carpeta
def import_folder(ws: Workspace, folder, *, max_files: int = MAX_FILES) -> dict:
    """Importa todos los `*.kernel-style.txt|json` de una carpeta (hasta 4 niveles; carpetas ocultas como .git no se recorren; los enlaces simbólicos se saltean)."""
    root = Path(folder).expanduser()
    if not root.is_dir():
        raise WorkspaceError(f"no existe la carpeta {folder}")
    res = _result(source=str(root))
    seen = 0
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        depth = len(Path(dirpath).relative_to(root).parts)
        dirnames[:] = sorted(d for d in dirnames if not d.startswith(".") and depth < MAX_DEPTH and not (Path(dirpath) / d).is_symlink())
        for name in sorted(filenames):
            if not FILE_RX.search(name):
                continue
            f = Path(dirpath) / name
            rel = f.relative_to(root).as_posix()      # igual que en una rama de git: con «/» en cualquier sistema
            if f.is_symlink() or not f.is_file():
                res["skipped"].append({"file": rel, "why": "es un enlace simbólico"})
                continue
            if seen >= max_files:
                res["skipped"].append({"file": rel, "why": f"más de {max_files} archivos de estilo"})
                continue
            seen += 1
            if f.stat().st_size > MAX_FILE_BYTES:
                res["skipped"].append({"file": rel, "why": "pesa más de 12 MB"})
                continue
            _import_one(ws, rel, f.read_bytes(), res)
    return res


# ----------------------------------------------------------------------------------------------------- dirección y nombres
def _public_host(host: str) -> None:
    """Rechaza máquinas locales o privadas. Es una defensa razonable, no absoluta (un DNS malicioso podría cambiar de respuesta entre esta mirada y la de git)."""
    h = host.lower().rstrip(".")
    es_ip = _is_ip(h)
    # Un nombre de servidor termina en una etiqueta de letras (com, org, ar…) o en punycode (xn--…). Así se descartan de entrada las formas numéricas que algunos sistemas
    # leen como direcciones locales (127.1, 2130706433, 0x7f.0.0.1, 0177.0.0.1) sin depender de qué DNS haya.
    if h == "localhost" or h.endswith(_LOCAL_SUFFIXES) or (not es_ip and not _TLD_RX.fullmatch(h.rsplit(".", 1)[-1] if "." in h else "")):
        raise WorkspaceError("esa dirección es de una máquina local o privada (o no es un nombre de servidor): usá la de un repositorio público (https://github.com/usuario/repo)")
    addrs: list[str] = []
    if es_ip:
        addrs = [h]
    else:
        try:
            addrs = sorted({ai[4][0] for ai in socket.getaddrinfo(h, 443, proto=socket.IPPROTO_TCP)})
        except (socket.gaierror, OSError):
            addrs = []            # sin DNS propio (p. ej. detrás de un proxy): decide git; si no llega, git lo dice
    for a in addrs:
        ip = ipaddress.ip_address(a.split("%")[0])
        if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:     # ::ffff:127.0.0.1 es la 127.0.0.1 (no depender de cómo la clasifica cada versión de Python)
            ip = ip.ipv4_mapped
        if not ip.is_global:
            raise WorkspaceError("esa dirección apunta a una máquina local o privada: usá la de un repositorio público")


def _is_ip(s: str) -> bool:
    try:
        ipaddress.ip_address(s.strip("[]"))
        return True
    except ValueError:
        return False


def check_git_url(url, allow_local: bool = False) -> str:
    if not isinstance(url, str) or not url.strip() or len(url) > 300 or re.search(r"[\s\x00-\x1f\\'\"`$;|&<>(){}]", url):
        raise WorkspaceError("la dirección del repositorio no es válida")
    url = url.strip()
    parts = urlsplit(url)
    if allow_local and parts.scheme == "file":                           # solo lo usan las pruebas, con un repositorio hecho a propósito
        return url
    if parts.scheme != "https":
        raise WorkspaceError("la dirección tiene que empezar con https:// (por ejemplo https://github.com/usuario/repositorio)")
    if "@" in parts.netloc or parts.username or parts.password:
        raise WorkspaceError("la dirección no puede llevar usuario ni clave: Kernel solo lee repositorios públicos")
    try:
        port = parts.port
    except ValueError:
        port = -1
    if port not in (None, 443):
        raise WorkspaceError("solo se acepta el puerto 443 de https")
    if parts.query or parts.fragment or not parts.hostname or not _HOST_RX.fullmatch(parts.hostname):
        raise WorkspaceError("la dirección no es válida: https://servidor/usuario/repositorio (sin parámetros)")
    if not _URL_PATH_RX.fullmatch(parts.path) or ".." in parts.path or "//" in parts.path:
        raise WorkspaceError("la ruta del repositorio no es válida")
    _public_host(parts.hostname)
    return url


def check_ref(ref) -> str:
    ref = (ref or "HEAD").strip() or "HEAD"
    if not _REF_RX.fullmatch(ref) or ".." in ref or ref.endswith(("/", ".lock", ".")) or "//" in ref or "@{" in ref:
        raise WorkspaceError("el nombre de la rama no es válido")
    return ref


def check_subpath(path) -> str:
    p = (path or "").strip().strip("/")
    if not p:
        return ""
    if not _PATH_RX.fullmatch(p) or ".." in p.split("/") or "//" in p:
        raise WorkspaceError("la carpeta dentro del repositorio no es válida (ejemplo: kernel/styles)")
    return p


# ----------------------------------------------------------------------------------------------------- repositorio de git
def _git(git: str, repo: Path, scheme: str, args: list[str], timeout: int, env: dict) -> bytes:
    cmd = [git, "-c", "protocol.allow=never", "-c", f"protocol.{scheme}.allow=always", "-c", "http.followRedirects=false", "-c", f"core.hooksPath={os.devnull}",
           "-c", "core.fsmonitor=false", "-C", str(repo), *args]
    try:
        p = subprocess.run(cmd, capture_output=True, timeout=timeout, env=env, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        raise WorkspaceError(f"git tardó más de {timeout} s: probá de nuevo o con otra conexión") from None
    if p.returncode != 0:
        msg = (p.stderr or b"").decode("utf-8", "replace").strip().splitlines()
        raise WorkspaceError("git no pudo traer el repositorio: " + (msg[-1][:300] if msg else f"código {p.returncode}"))
    return p.stdout


def import_git(ws: Workspace, url, ref=None, path="", *, allow_local: bool = False, timeout: int = GIT_TIMEOUT, progress=None) -> dict:
    """Trae SOLO los archivos de estilo de una rama de un repositorio público (sin descargar el historial ni hacer checkout) y los importa."""
    url, ref, sub = check_git_url(url, allow_local), check_ref(ref), check_subpath(path)
    git = shutil.which("git")
    if not git:
        raise WorkspaceError("en esta máquina no está instalado git: instalalo o bajá los archivos del estilo y usá «Importar archivo»")
    scheme = urlsplit(url).scheme
    say = progress or (lambda *_: None)
    _barrer_restos_viejos()
    tmp = Path(tempfile.mkdtemp(prefix="git-import-", dir=paths.sub("cache")))
    env = {k: v for k, v in os.environ.items() if k not in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_NAMESPACE")}
    env.update(GIT_TERMINAL_PROMPT="0", GIT_LFS_SKIP_SMUDGE="1")
    try:
        say(0.05, "Conectando con el repositorio…")
        _git(git, tmp, scheme, ["init", "-q", "--bare"], 30, env)
        _git(git, tmp, scheme, ["fetch", "-q", "--depth", "1", "--no-tags", "--", url, ref], timeout, env)
        commit = _git(git, tmp, scheme, ["rev-parse", "FETCH_HEAD"], 30, env).decode().strip()
        say(0.45, "Buscando archivos de estilo…")
        listing = _git(git, tmp, scheme, ["ls-tree", "-r", "-z", "-l", "FETCH_HEAD", *(["--", sub] if sub else [])], 60, env)
        res = _result(source=url, ref=ref, path=sub, commit=commit)
        found = []
        for entry in listing.split(b"\0"):
            if not entry:
                continue
            meta, _, rawname = entry.partition(b"\t")
            fields = meta.decode("ascii", "replace").split()
            name = rawname.decode("utf-8", "replace")
            if len(fields) < 4 or not FILE_RX.search(name.rsplit("/", 1)[-1]):
                continue
            mode, kind, obj, size = fields[0], fields[1], fields[2], fields[3]
            if kind != "blob" or mode not in ("100644", "100755"):
                res["skipped"].append({"file": name, "why": "no es un archivo común (enlace simbólico o submódulo)"})
            elif not size.isdigit() or int(size) > MAX_FILE_BYTES:
                res["skipped"].append({"file": name, "why": "pesa más de 12 MB"})
            elif len(found) >= MAX_FILES:
                res["skipped"].append({"file": name, "why": f"más de {MAX_FILES} archivos de estilo"})
            else:
                found.append((name, obj))
        if not found and not res["skipped"]:
            raise WorkspaceError("no encontré archivos de estilo (*.kernel-style.txt) en esa rama" + (f" dentro de «{sub}»" if sub else "") + ". Se crean con «Exportar» en Entrenamiento.")
        for i, (name, obj) in enumerate(found, 1):
            say(0.5 + 0.5 * (i - 1) / max(len(found), 1), f"Importando {name}")
            _import_one(ws, name, _git(git, tmp, scheme, ["cat-file", "blob", obj], 60, env), res)
        return res
    finally:
        rmtree_forzado(tmp)


def rmtree_forzado(path: Path) -> None:
    """Borra una carpeta aunque tenga archivos de solo lectura. Git deja sus objetos (`.pack`, `.idx`, sueltos) sin permiso de escritura y en
    Windows eso impide borrarlos: con `ignore_errors=True` la carpeta temporal quedaba para siempre en la caché del usuario. Se le da permiso
    de escritura al archivo que se resiste y se reintenta; lo que aun así no se pueda borrar (un antivirus que lo tiene abierto) se deja y lo barre
    la próxima importación."""
    def reintentar(func, ruta, _err):
        try:
            os.chmod(ruta, stat.S_IWRITE | stat.S_IREAD)
            func(ruta)
        except OSError:
            pass
    if sys.version_info >= (3, 12):
        shutil.rmtree(path, onexc=reintentar)
    else:
        shutil.rmtree(path, onerror=reintentar)


RESTO_VIEJO_S = 3600


def _barrer_restos_viejos() -> None:
    """Quita carpetas `git-import-*` de importaciones que quedaron a medias (ventana cerrada, corte de luz). Las de la última hora no se tocan: pueden ser de otra importación en curso."""
    cache = paths.sub("cache")
    ahora = time.time()
    for d in cache.glob("git-import-*"):
        try:
            if d.is_dir() and ahora - d.stat().st_mtime > RESTO_VIEJO_S:
                rmtree_forzado(d)
        except OSError:
            continue


def summary_lines(res: dict) -> list[str]:
    """Texto para la consola: qué entró, qué se salteó y qué falló."""
    out = []
    for it in res["imported"]:
        out.append(f"  ✔ {it['name']} · id {it['id']} · {'nuevo' if it['new'] else 'ya estaba (se actualizó)'}  ← {it['file']}")
    out += [f"  ○ {s['file']}: {s['why']}" for s in res["skipped"]]
    out += [f"  ✘ {e['file']}: {e['error']}" for e in res["errors"]]
    return out
