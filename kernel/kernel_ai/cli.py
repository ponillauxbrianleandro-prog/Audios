"""Línea de comandos de Kernel: `kernel <orden>`.

Usa las MISMAS operaciones que la interfaz web y el servidor MCP (server/ops.py): lo que se hace acá se ve allá y al revés.
Códigos de salida: 0 bien · 1 no se pudo (el mensaje dice por qué) · 2 falta una dependencia o el uso es incorrecto · 130 cancelado."""
from __future__ import annotations

import argparse
import http.client
import json
import os
import shutil
import signal
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

from . import SCHEMA_VERSION, __version__
from .core import jsonio, paths
from .core.errors import UserError

EXIT_OK, EXIT_FAIL, EXIT_USAGE, EXIT_CANCEL = 0, 1, 2, 130


def _utf8_streams():
    """Los mensajes llevan tildes, «», ·, →… Con la página de códigos local de la consola de Windows (cp1252, cp850) o con la salida redirigida a un archivo, algunos
    no se pueden escribir y el programa se caía al imprimirlos: se fuerza UTF-8 (lo que no se puede escribir sale como «?», nunca como un error)."""
    for s in (sys.stdout, sys.stderr):
        try:
            if s is not None and (getattr(s, "encoding", None) or "").lower().replace("-", "") != "utf8":
                s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:        # noqa: BLE001  (un flujo que no se puede reconfigurar se deja como está)
            pass


def say(msg: str = ""):
    print(msg, flush=True)


def warn(msg: str):
    print(msg, file=sys.stderr, flush=True)


def dump(obj) -> str:
    return json.dumps(json.loads(jsonio.dumps(obj)), indent=1, ensure_ascii=False)


# ======================================================================================= contexto de trabajo en consola
class ConsoleContext:
    """Hace de `ctx` de un trabajo (como el de la cola) pero en la consola: muestra el avance y Ctrl-C cancela con orden."""

    def __init__(self, ws, quiet: bool = False):
        self.ws, self.id, self.quiet = ws, "cli", quiet
        self.cancelled = False
        self._last = None

    def check(self):
        if self.cancelled:
            from .server.jobs import Cancelled
            raise Cancelled()

    def progress(self, frac=None, message=None):
        self.check()
        if message and message != self._last and not self.quiet:
            self._last = message
            pct = f"{int(round(100 * frac)):3d}%" if frac is not None else "  ··"
            warn(f"{pct}  {message}")


def run_job(ws, kind: str, params: dict, quiet: bool = False):
    """Corre un trabajo de ops.RUNNERS en este proceso. -> resultado (dict). Lanza UserError / Cancelled / lo que falle."""
    from .server import ops
    ctx = ConsoleContext(ws, quiet)
    old = signal.signal(signal.SIGINT, lambda *_: (setattr(ctx, "cancelled", True), warn("\nCancelando en el próximo punto de control…")))
    try:
        return ops.RUNNERS[kind](ctx, params)
    finally:
        signal.signal(signal.SIGINT, old)


def _workspace():
    from .server.workspace import Workspace
    return Workspace()


# ======================================================================================= servidor
def _info_path() -> Path:
    return paths.home() / "server.json"


def _read_info() -> dict | None:
    try:
        return jsonio.read_json(_info_path())
    except (OSError, ValueError):
        return None


def _call(info: dict, method: str, path: str, body: dict | None = None, timeout: float = 5.0):
    """Pedido al servidor propio (127.0.0.1). -> (status, json|None). Con red local manda la clave."""
    headers = {"X-Kernel": "1"}
    if info.get("lan"):
        headers["Authorization"] = "Bearer " + _workspace().token()
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    c = http.client.HTTPConnection("127.0.0.1", int(info["port"]), timeout=timeout)
    try:
        c.request(method, path, body=data, headers=headers)
        r = c.getresponse()
        raw = r.read()
        try:
            return r.status, json.loads(raw.decode("utf-8"))
        except ValueError:
            return r.status, None
    finally:
        c.close()


def _alive(info: dict | None) -> bool:
    if not info:
        return False
    try:
        st, js = _call(info, "GET", "/api/status", timeout=3)
        return st == 200 and bool(js) and js.get("app") == "kernel"
    except (OSError, http.client.HTTPException):
        return False


def _lan_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))     # no manda nada: solo elige la interfaz de salida
            return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"


def _urls(host: str, port: int, lan: bool) -> dict:
    local = f"http://127.0.0.1:{port}/"
    out = {"local": local}
    if lan:
        out["lan"] = f"http://{_lan_ip()}:{port}/?token={_workspace().token()}"
    return out


def cmd_serve(a) -> int:
    try:
        import starlette  # noqa: F401
        import uvicorn  # noqa: F401
    except ImportError:
        warn("Falta el servidor web. Instalalo con:  pip install 'kernel-ai[server]'   (starlette y uvicorn)")
        return EXIT_USAGE
    ws = _workspace()
    s = ws.settings()
    lan = bool(a.lan or s["lan"])
    port = int(a.port or s["port"])
    host = a.host or ("0.0.0.0" if lan else "127.0.0.1")
    info = _read_info()
    if _alive(info):
        url = _urls(host, info["port"], info.get("lan"))["local"]
        say(f"Kernel ya está corriendo: {url}")
        if a.open:                                                   # doble clic con la aplicación ya abierta: solo vuelve a mostrar la ventana del navegador
            import webbrowser
            webbrowser.open(url)
        return EXIT_OK
    if a.daemon:
        return _daemonize(a, host, port, lan)
    from .server import app as app_mod

    def started(h, p):
        _info_path().write_text(json.dumps({"pid": os.getpid(), "port": p, "host": h, "lan": lan, "version": __version__, "started": time.time()}), encoding="utf-8")
        urls = _urls(h, p, lan)
        say(f"Kernel {__version__} listo en {urls['local']}" + (f"\nDesde otro dispositivo de tu red (guardá este enlace, lleva la clave): {urls['lan']}" if lan else ""))
        say("Para cerrar Kernel: cerrá esta ventana o apretá Ctrl+C (tus datos quedan guardados).")
        if a.open:
            import webbrowser
            webbrowser.open(urls["local"])
    try:
        app_mod.serve(host, port, lan=lan, ws=ws, on_start=started)
    except OSError as e:
        warn(f"No se pudo abrir el puerto {port}: {e}. Probá otro con --port.")
        return EXIT_FAIL
    finally:
        info = _read_info()
        if info and info.get("pid") == os.getpid():
            _info_path().unlink(missing_ok=True)
    return EXIT_OK


def _daemonize(a, host: str, port: int, lan: bool) -> int:
    from . import service
    cmd = service.command(lan=lan, port=port, host=host if host not in ("0.0.0.0", "127.0.0.1") else None)
    log = paths.sub("logs") / "server.out"
    kw = {"stdin": subprocess.DEVNULL, "close_fds": True}
    if os.name == "nt":
        kw["creationflags"] = 0x00000008 | 0x00000200       # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
    else:
        kw["start_new_session"] = True
    with open(log, "ab") as out:
        proc = subprocess.Popen(cmd, stdout=out, stderr=subprocess.STDOUT, **kw)
    end = time.monotonic() + 25
    while time.monotonic() < end:
        info = _read_info()
        if info and info.get("pid") == proc.pid and _alive(info):
            urls = _urls(host, info["port"], lan)
            say(f"Kernel quedó trabajando en segundo plano (pid {proc.pid}): {urls['local']}")
            if lan:
                say(f"Desde otro dispositivo de tu red: {urls['lan']}")
            say("Para cerrarlo: kernel stop")
            return EXIT_OK
        if proc.poll() is not None:
            break
        time.sleep(0.2)
    tail = ""
    try:
        tail = "\n".join(Path(log).read_text(encoding="utf-8", errors="replace").splitlines()[-8:])
    except OSError:
        pass
    warn(f"El servidor no llegó a arrancar.\n{tail}")
    return EXIT_FAIL


def cmd_stop(a) -> int:
    info = _read_info()
    if not info:
        say("Kernel no está corriendo en segundo plano.")
        return EXIT_OK
    if not _alive(info):
        _info_path().unlink(missing_ok=True)
        say("Kernel no respondía (quedaba un registro viejo); lo limpié.")
        return EXIT_OK
    try:
        st, js = _call(info, "POST", "/api/shutdown")
    except (OSError, http.client.HTTPException) as e:
        warn(f"No se pudo pedir el cierre: {e}")
        return EXIT_FAIL
    end = time.monotonic() + 20
    while time.monotonic() < end and _alive(info):
        time.sleep(0.2)
    if _alive(info):
        warn("Kernel no se cerró en 20 s. Si hay un trabajo largo en curso, esperá a que llegue a un punto de control y probá de nuevo.")
        return EXIT_FAIL
    _info_path().unlink(missing_ok=True)
    say("Kernel se cerró. Los trabajos que estaban en espera siguen en la cola para la próxima vez.")
    return EXIT_OK


def cmd_status(a) -> int:
    info = _read_info()
    if not _alive(info):
        say("Kernel no está corriendo (arrancalo con: kernel serve  ·  o en segundo plano: kernel serve --daemon).")
        if info:
            _info_path().unlink(missing_ok=True)
        return EXIT_FAIL if a.strict else EXIT_OK
    st, js = _call(info, "GET", "/api/status")
    say(f"Kernel {js['version']} corriendo (pid {info['pid']}) en http://127.0.0.1:{info['port']}/ · trabajos en marcha: {js['jobs_running']} · datos v{js['schema_version']}")
    return EXIT_OK


# ======================================================================================= diagnóstico, datos y actualización
def cmd_doctor(a) -> int:
    from .server import ops
    ws = _workspace()
    d = ops.doctor(ws)
    if a.json:
        say(dump(d))
        return EXIT_OK
    say(f"Kernel {d['kernel']} · Python {d['python']} · {d['platform']}")
    hw = d.get("hardware") or {}
    if hw:
        g = hw.get("gpu", {})
        gpu = g.get("nvidia_smi") or ("sí (CUDA)" if g.get("torch_cuda") else ("sí (DRI)" if g.get("dri_devices") else "ninguna detectada"))
        say(f"Máquina: {hw.get('cpu', {}).get('model', '?')} · {hw.get('cpu', {}).get('logical_cores', '?')} hilos · RAM {hw.get('memory', {}).get('total_gb', '?')} GB · GPU: {gpu} · nivel «{hw.get('tier', '?')}»")
    say("Módulos: " + ", ".join(f"{m} {'✔' if ok else '✘'}" for m, ok in d["modules"].items()))
    say("Herramientas de Roblox: " + ", ".join(f"{m} {'✔' if ok else '✘'}" for m, ok in d["tools"].items()) + f" · Godot {'✔' if d['godot'] else '✘'}")
    say("Qué puede hacer acá: " + ", ".join(f"{k}{'' if v else ' (no)'}" for k, v in d["capabilities"].items()))
    say(f"Datos: {ws.home} (versión de datos {SCHEMA_VERSION})")
    return EXIT_OK


def cmd_capabilities(a) -> int:
    from .server import ops
    ws = _workspace()
    d = ops.capabilities(ws)
    if a.json:
        say(dump(d))
        return EXIT_OK
    mark = {"ready": "✔", "limited": "~", "unavailable": "✘", "untested": "?", "not_yet": "·"}
    for ar in d["areas"]:
        rows = [c for c in d["capabilities"] if c["area"] == ar["id"]]
        if not rows:
            continue
        say(f"\n{ar['title']}")
        for c in rows:
            say(f"  {mark.get(c['state'], '?')} {c['title']} — {c['state_label']}" + (f" ({c['why']})" if c["why"] and c["state"] != "ready" else ""))
    sm = d["summary"]
    say(f"\n{sm['ready']} andan · {sm['limited']} en mejora · {sm['unavailable']} no disponibles acá · {sm['untested']} sin probar · {sm['not_yet']} aprendiendo.")
    say("Leyenda: ✔ anda · ~ en mejora · ✘ no disponible acá · ? sin probar · · aprendiendo. «kernel research-probe» prueba las fuentes de búsqueda ahora.")
    return EXIT_OK


def cmd_research_probe(a) -> int:
    ws = _workspace()
    res = run_job(ws, "research_probe", {"sources": a.sources.split(",")} if a.sources else {}, a.quiet)
    if a.json:
        say(dump(res))
        return EXIT_OK
    for src, v in res["sources"].items():
        say(f"{src}: {v['label']}" + (f" — {v['detail']}" if v.get("detail") else "") + f" ({v['results']} resultados)")
    return EXIT_OK


def cmd_aprender(a) -> int:
    ws = _workspace()
    res = run_job(ws, "learn", {"text": a.texto}, a.quiet)
    if a.json:
        say(dump(res))
        return EXIT_OK
    say(f"Términos: {', '.join(res['terminos']) or 'ninguno del glosario'} · consultas: {', '.join(res['consultas'])}")
    for f in res["nuevas"]:
        say(f"  [{f['fuente']}] {f['titulo']} — {f['licencia']} — {f['url']}")
    say(f"Nuevas: {len(res['nuevas'])} · copias descartadas: {res['copias_descartadas']} · en la libreta: {res['en_la_libreta']}")
    for k, v in res["errores"].items():
        say(f"  {k}: {v}")
    return EXIT_OK


def cmd_tecnicas(a) -> int:
    res = run_job(_workspace(), "techniques", {"text": a.buscar, "only_effect": a.con_efecto, "n": a.n}, True)
    if a.json:
        say(dump(res))
        return EXIT_OK
    for d in res["terms"]:
        efecto = "; ".join(f"{k}={v}" for k, v in (d["efecto"] or {}).items())
        say(f"{d['es']} ({d['en']}) · {d['area']}" + (f" — {d['que']}" if d["que"] else "") + (f" [cambia: {efecto}]" if efecto else "") + (f" {d['fuente']}" if d["fuente"] else ""))
    say(f"{res['found']} encontrados · {res['total']} en el recetario · {res['with_effect']} cambian el dibujo")
    return EXIT_OK


def cmd_sitios(a) -> int:
    from .research import confiables
    ws = _workspace()
    if a.accion == "agregar":
        say(f"Agregado: {confiables.agregar(ws.home, a.direccion, a.modo)} ({a.modo})")
    elif a.accion == "revisar":
        r = confiables.revisar(a.direccion, ws.home)
        say(("SE ABRE" if r["ok"] else "NO SE ABRE") + f": {r['motivo']}" + (f" ({r['modo']})" if r["ok"] else ""))
        return EXIT_OK if r["ok"] else EXIT_FAIL
    else:
        for d, (modo, categoria, que) in sorted(confiables.sitios(ws.home).items(), key=lambda x: (x[1][1], x[0])):
            say(f"{categoria:<18} {modo:<6} {d:<34} {que}")
    return EXIT_OK


def cmd_token(a) -> int:
    ws = _workspace()
    say(ws.rotate_token() if a.rotate else ws.token())
    if a.rotate:
        warn("La clave anterior ya no sirve: los otros dispositivos tienen que usar la nueva.")
    return EXIT_OK


def _backup_files(home: Path):
    skip_dirs = {"cache", "backups", "logs"}
    for f in sorted(home.rglob("*")):
        rel = f.relative_to(home)
        if not f.is_file() or rel.parts[0] in skip_dirs or rel.name in ("token", "server.json") or "checkpoints" in rel.parts or rel.name.endswith(("-wal", "-shm")):
            continue
        if rel.parts[0] == "characters" and len(rel.parts) > 2 and rel.parts[2] == "cache":      # el análisis se vuelve a hacer solo
            continue
        yield f, rel


def make_backup(out: Path | None = None) -> Path:
    """Zip de tus datos (referencias, estilos, personajes, proyectos, modelos, ajustes). No incluye la clave de red local, la caché ni los registros."""
    home = paths.home()
    out = out or (paths.sub("backups") / f"kernel-datos-{time.strftime('%Y%m%d-%H%M%S')}.zip")
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f, rel in _backup_files(home):
            if f.resolve() == out.resolve():
                continue
            if f.suffix == ".sqlite":                  # copia coherente: lo último puede estar todavía en el archivo -wal
                with tempfile.TemporaryDirectory() as tmp:
                    copy = Path(tmp) / f.name
                    src, dst = sqlite3.connect(f), sqlite3.connect(copy)
                    try:
                        src.backup(dst)
                    finally:
                        dst.close()
                        src.close()
                    z.write(copy, rel.as_posix())
                continue
            z.write(f, rel.as_posix())
        z.writestr("BACKUP.json", json.dumps({"kernel": __version__, "schema_version": SCHEMA_VERSION, "created": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}))
    return out


def restore_backup(src: Path) -> dict:
    """Vuelca un backup en tus datos SIN pisar nada: lo que ya existe se conserva y se informa."""
    home = paths.home()
    restored, kept = [], []
    with zipfile.ZipFile(src) as z:
        try:
            meta = json.loads(z.read("BACKUP.json"))
        except KeyError as e:
            raise UserError("Ese zip no es un backup de Kernel (falta BACKUP.json).") from e
        if int(meta.get("schema_version", 0)) > SCHEMA_VERSION:
            raise UserError(f"El backup es de datos más nuevos (v{meta['schema_version']}) que este Kernel (v{SCHEMA_VERSION}). Actualizá Kernel primero.")
        for name in z.namelist():
            if name == "BACKUP.json" or name.endswith("/"):
                continue
            dest = (home / name).resolve()
            if home.resolve() not in dest.parents:
                raise UserError(f"El backup trae una ruta no permitida: {name}")
            if dest.exists():
                kept.append(name)
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            with z.open(name) as fi, open(dest, "wb") as fo:
                shutil.copyfileobj(fi, fo)
            restored.append(name)
    return {"restored": len(restored), "kept_existing": kept, "from_version": meta.get("kernel")}


def cmd_backup(a) -> int:
    f = make_backup(Path(a.out) if a.out else None)
    say(f"Copia de tus datos: {f} ({f.stat().st_size / 1e6:.1f} MB). No incluye la clave de red local.")
    return EXIT_OK


def cmd_restore(a) -> int:
    r = restore_backup(Path(a.file))
    say(f"Restaurados {r['restored']} archivos." + (f" Ya existían y se conservaron {len(r['kept_existing'])}." if r["kept_existing"] else ""))
    return EXIT_OK


def cmd_migrate(a) -> int:
    from .core import schema
    info = schema.ensure()
    say(f"Datos en la versión {info['to']}" + (f" (venían de la {info['from']}; copia previa en {info['backup']})" if info["from"] != info["to"] else " (ya estaban al día)."))
    return EXIT_OK


def _repo_root() -> Path | None:
    here = Path(__file__).resolve()
    for p in here.parents:
        if (p / ".git").exists() and (p / "kernel" / "pyproject.toml").exists():
            return p
    return None


def cmd_update(a) -> int:
    """Actualizar el CÓDIGO sin tocar los datos: copia previa → `git pull --ff-only` → migraciones de datos. Si algo falla, nada queda a medias."""
    root = _repo_root()
    say(f"Kernel {__version__} · datos v{SCHEMA_VERSION} en {paths.home()}")
    if root is None:
        say("Esta instalación no es un clon de git (¿empaquetada o instalada con pip?). Para actualizarla instalá la versión nueva encima; tus datos en "
            f"{paths.home()} no se tocan y se migran solos al abrir Kernel.")
        return EXIT_OK
    git = shutil.which("git")
    if not git:
        warn("No encuentro git.")
        return EXIT_USAGE
    run = lambda *args: subprocess.run([git, "-C", str(root), *args], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    branch = run("rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    head = run("rev-parse", "--short", "HEAD").stdout.strip()
    dirty = bool(run("status", "--porcelain", "--untracked-files=no").stdout.strip())
    say(f"Código: {root} · rama {branch} · {head}" + (" · con cambios sin guardar" if dirty else ""))
    if not a.pull:
        say("Para traer lo último de la rama:  kernel update --pull   (hace una copia de tus datos primero).")
        return EXIT_OK
    if dirty:
        warn("Hay cambios locales sin guardar en el código: guardalos (commit) o descartalos antes de actualizar. No se tocó nada.")
        return EXIT_FAIL
    bk = make_backup()
    say(f"Copia previa de tus datos: {bk}")
    r = run("pull", "--ff-only")
    if r.returncode != 0:
        warn(f"No se pudo actualizar el código (nada cambió):\n{(r.stderr or r.stdout).strip()[-600:]}")
        return EXIT_FAIL
    say((r.stdout.strip().splitlines() or ["Código al día."])[-1])
    # las migraciones corren con el código NUEVO, en un proceso nuevo
    m = subprocess.run([sys.executable, "-m", "kernel_ai.cli", "migrate"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    say((m.stdout or m.stderr).strip())
    return EXIT_OK if m.returncode == 0 else EXIT_FAIL


def cmd_service(a) -> int:
    from . import service
    if a.action == "uninstall":
        r = service.uninstall(a.target)
        say(f"Arranque automático ({r['target']}): " + ("quitado." if r["removed"] or r["commands"] else "no había nada instalado."))
        return EXIT_OK
    r = service.install(a.target, lan=a.lan, port=a.port, enable=a.enable, dry_run=a.action == "print")
    if a.action == "print":
        say(f"# {r['target']} — {r['verified']}\n# archivo: {r['file'] or '(se registra con un comando)'}\n{r['text']}")
        return EXIT_OK
    say(f"Escrito: {r['file']}" if r["written"] else f"Para {r['target']} se registra con este comando:\n  {r['text']}")
    say(f"Estado de verificación: {r['verified']}.")
    if not a.enable:
        say("Para activarlo ahora agregá --enable (cambia la configuración de tu sistema).")
    for c in r["commands"]:
        say(f"  {'✔' if c['ok'] else '✘'} {' '.join(c['cmd'])} {c['note']}")
    return EXIT_OK if (not a.enable or r["enabled"]) else EXIT_FAIL


# ======================================================================================= referencias y estilos
def cmd_add(a) -> int:
    from .server import ops
    if not (a.images or a.url or a.examples):
        raise UserError("Indicá qué agregar: archivos (kernel add FOTO.png), enlaces (kernel add --url https://…) o --examples para las imágenes de ejemplo.")
    ws = _workspace()
    code = EXIT_OK
    if a.examples:
        r = ops.add_examples(ws, a.dataset)
        for o in r["items"]:
            say(f"{o['item']['label']}  ←  {o['title']} ({o['kind']}, {o['item']['license']})" + ("" if o["new"] else "  (ya estaba: conserva su número)"))
    for u in a.url or []:
        try:
            r = ops.add_reference_from_url(ws, a.dataset, u, license=a.license if a.license != "propia" else "sin verificar", note=a.note, tags=a.tag or [])
            say(f"{r['item']['label']}  ←  {u}" + (f"  (imagen principal de la página)" if r["source"]["via"] == "page" else "") + ("" if r["new"] else "  (ya estaba: conserva su número)"))
        except (OSError, UserError) as e:
            warn(f"{u}: {e}")
            code = EXIT_FAIL
    for f in a.images:
        p = Path(f)
        try:
            r = ops.add_reference(ws, a.dataset, p.read_bytes(), filename=p.name, license=a.license, origin=a.origin, note=a.note or p.name, tags=a.tag or [])
            say(f"{r['item']['label']}  ←  {p.name}" + ("" if r["new"] else "  (ya estaba: conserva su número)"))
        except (OSError, UserError) as e:
            warn(f"{p.name}: {e}")
            code = EXIT_FAIL
    return code


def cmd_items(a) -> int:
    ws = _workspace()
    items = ws.dataset(a.dataset).items()
    if a.json:
        say(dump([i.to_dict() for i in items]))
        return EXIT_OK
    if not items:
        say(f"El conjunto «{a.dataset}» está vacío. Agregá imágenes con: kernel add FOTO.png")
    for i in items:
        say(f"{i.label:<10} {i.width}×{i.height:<5} {i.license or 'sin licencia':<14} {i.origin:<9} {i.note[:40]}")
    return EXIT_OK


def _seqs(text: str | None):
    if not text:
        return None
    try:
        return [int(x) for x in text.replace(" ", "").split(",") if x]
    except ValueError as e:
        raise UserError("--seqs: números de imagen separados por coma, p. ej. 1,2,5") from e


def cmd_fit(a) -> int:
    ws = _workspace()
    res = run_job(ws, "fit", {"dataset": a.dataset, "seqs": _seqs(a.seqs), "name": a.name, "mode": a.mode, "refine": a.refine}, a.quiet)
    c = res["capsule"]
    say(f"Estilo «{c['name']}» ({c['mode']}) aprendido de {res['n_images']} imagen(es) · id {c['id']}")
    say(c["summary"])
    say("Paleta: " + " ".join(c["palette"][:8]))
    return EXIT_OK


def _output_path(ws, project, name):
    return (ws.output_dir(project) if project else paths.sub("cache")) / name


def _deliver(ws, res: dict, out: str | None, key: str = "file") -> Path:
    src = _output_path(ws, res.get("project"), res[key])
    if out:
        dst = Path(out)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        return dst
    return src


def cmd_paint(a) -> int:
    ws = _workspace()
    params = {"text": a.text, "dataset": a.dataset, "size": a.size, "seed": a.seed}
    for k in ("capsule", "project"):
        if getattr(a, k):
            params[k] = getattr(a, k)
    res = run_job(ws, "paint", params, a.quiet)
    f = _deliver(ws, res, a.out)
    say(f"Pintado con el estilo «{res['style']['name']}» ({res['style']['mode']}): {f}")
    return EXIT_OK


def cmd_repaint(a) -> int:
    ws = _workspace()
    params = {"seq": a.seq, "dataset": a.dataset, "size": a.size, "seconds": a.seconds}
    for k in ("capsule", "project"):
        if getattr(a, k):
            params[k] = getattr(a, k)
    res = run_job(ws, "repaint", params, a.quiet)
    f = _deliver(ws, res, a.out)
    m = res["metrics"]
    say(f"Original | repintada (con el estilo «{res['style']['name']}», {res['strokes']} trazos): {f}")
    say("Medidas: " + ", ".join(f"{k} {v:.3f}" if isinstance(v, float) else f"{k} {v}" for k, v in m.items() if isinstance(v, (int, float))))
    return EXIT_OK


def cmd_capsule(a) -> int:
    from .server import ops
    ws = _workspace()
    if a.action == "list":
        caps = ws.capsules()
        if a.json:
            say(dump(caps))
            return EXIT_OK
        for c in caps:
            say(f"{c['id']}  {c['name']:<28} {c['mode']:<9} {c.get('n_sources', '?')} fuente(s)  {' '.join(c['palette'][:5])}")
        if not caps:
            say("Todavía no aprendiste ningún estilo: kernel fit")
        return EXIT_OK
    if a.action == "show":
        say(dump(ops.capsule_detail(ws, a.arg[0])))
    elif a.action == "export":
        text = ops.capsule_export_text(ws, a.arg[0])
        if a.out:
            Path(a.out).write_text(text, encoding="utf-8")
            say(f"Estilo guardado en {a.out}")
        else:
            say(text)
    elif a.action == "import":
        from .server import importer
        if a.git:                                                 # una rama de un repositorio público de git (solo se leen los archivos de estilo)
            res = run_job(ws, "capsule_import_git", {"url": a.git, "ref": a.ref, "path": a.path}, a.quiet)
        elif Path(a.arg[0]).is_dir():                             # una carpeta con archivos *.kernel-style.txt (p. ej. kernel/styles de un clon del repositorio)
            res = ops.capsule_import_folder(ws, a.arg[0])
        else:
            src = a.arg[0]
            text = sys.stdin.read() if src == "-" else Path(src).read_text(encoding="utf-8")
            h = ops.capsule_import_text(ws, text)
            say(f"Estilo «{h['name']}» importado · id {h['id']}")
            return EXIT_OK
        for line in importer.summary_lines(res):
            say(line)
        n = len(res["imported"])
        say(f"{n} estilo(s) importado(s)" + (f", {len(res['errors'])} con error" if res["errors"] else "") + (f", {len(res['skipped'])} salteado(s)" if res["skipped"] else "") + ".")
        return EXIT_FAIL if (res["errors"] and not n) else EXIT_OK
    elif a.action == "blend":
        parts = []
        for tok in a.arg:
            cid, _, w = tok.partition(":")
            try:
                parts.append({"id": cid, "weight": float(w) if w else 1.0})
            except ValueError as e:
                raise UserError(f"peso inválido en «{tok}» (usá id o id:peso)") from e
        h = ops.capsule_blend(ws, parts, a.name)
        say(f"Mezcla «{h['name']}» creada · id {h['id']}")
    elif a.action == "delete":
        say("Estilo borrado (queda una copia en backups/capsulas-borradas)." if ws.capsule_delete(a.arg[0]) else "No existe ese estilo.")
    return EXIT_OK


def cmd_project(a) -> int:
    ws = _workspace()
    if a.action == "list":
        ps = ws.projects()
        if a.json:
            say(dump(ps))
            return EXIT_OK
        for p in ps:
            say(f"{p['id']}  {p['name']:<30} estilo {p.get('capsule') or '—'}  plataforma {p.get('platform') or '—'}")
        if not ps:
            say("Sin proyectos: kernel project new NOMBRE --capsule ID")
    elif a.action == "new":
        fields = {k: v for k, v in (("capsule", a.capsule), ("brief", a.brief), ("dataset", a.dataset)) if v}
        if a.platform:
            fields["platform"] = {"platform": a.platform, "lang": a.lang}
        p = ws.project_create(a.arg, **fields)
        say(f"Proyecto «{p['name']}» creado · id {p['id']}")
    elif a.action == "show":
        p = ws.project_get(a.arg)
        p["outputs"] = ws.project_outputs(a.arg)
        say(dump(p))
    elif a.action == "delete":
        say("Proyecto borrado (queda una copia en backups/)." if ws.project_delete(a.arg) else "No existe ese proyecto.")
    return EXIT_OK


# ======================================================================================= juegos, investigación, plan
def cmd_game(a) -> int:
    ws = _workspace()
    pid = a.project
    platform = a.platform or ((ws.project_get(pid).get("platform") or {}).get("platform") if pid else None) or "roblox"
    if platform != "roblox":
        return _cmd_godot_game(a, ws, platform)
    if not pid:
        fields = {"platform": {"platform": "roblox", "lang": a.lang}, "spec": {"seed": a.seed}}
        if a.capsule:
            ws.capsule_get(a.capsule)               # un estilo que no existe se dice ANTES de crear el proyecto (si no, el juego saldría con el estilo por defecto sin avisar)
            fields["capsule"] = a.capsule
        pid = ws.project_create(a.name or "Mi juego", **fields)["id"]
    res = run_job(ws, "roblox_game", {"project": pid, "verify": not a.no_verify, "with_research": not a.no_research}, a.quiet)
    z = _deliver(ws, {"project": pid, "zip": res["zip"]}, a.out, "zip")
    fmt = res["format"] or {}
    say(f"Juego «{res['title']}» ({res['files']} archivos, código {'formateado con StyLua' if fmt.get('ok') else 'sin formatear'}) → {z}")
    v = res["verification"]
    if v is None:
        say("Sin verificar (pediste --no-verify).")
    elif v.get("ok") is None:
        say("Sin verificar: " + (v.get("note") or "faltan herramientas (rojo, lune, stylua, selene)."))
    else:
        t = v["tests"]
        say(f"Verificación: {'✔ todo bien' if v['ok'] else '✘ FALLÓ'} · construye {'✔' if v['build']['ok'] else '✘'} · pruebas {t['passed']}/{t['passed'] + t['failed']} · formato {'✔' if v['format']['ok'] else '✘'} · lint {'✔' if v['lint']['ok'] else '✘'}")
        if not v["ok"]:
            return EXIT_FAIL
    say("Descomprimí el zip y abrí la carpeta con Rojo (rojo serve) o construí el .rbxl (rojo build -o juego.rbxl). Roblox Studio no se probó acá.")
    return EXIT_OK


def _cmd_godot_game(a, ws, platform: str) -> int:
    """Juego de Godot (2D, 3D o híbrido) para Steam, Play Store u otra plataforma: proyecto + verificación con el motor + ejecutables."""
    from .server import ops
    pid = a.project
    plat = (ws.project_get(pid).get("platform") or {}) if pid else {}
    dimension = a.dimension or plat.get("dimension")
    if not dimension:
        raise UserError("Falta elegir 2D, 3D o híbrido: --dimension 2d|3d|hybrid")
    if not pid:
        answers = {"platform": platform, "dimension": dimension, "lang": a.lang}
        if a.target:
            answers["target"] = a.target
        if platform == "other" and not a.target:
            raise UserError("Para «otra» plataforma falta el formato de entrega: --target web|desktop|itch")
        fields = {"platform": answers, "spec": {"seed": a.seed}}
        if a.capsule:
            ws.capsule_get(a.capsule)               # idem: antes de crear nada
            fields["capsule"] = a.capsule
        pid = ws.project_create(a.name or "Mi juego", **fields)["id"]
        plat = answers
    spec = (a.exports or "auto").strip().lower()
    exports = ops.godot_auto_exports(plat) if spec == "auto" else [] if spec in ("none", "ninguno", "") else [x for x in spec.split(",") if x]
    params = {"project": pid, "dimension": dimension, "verify": not a.no_verify, "with_research": not a.no_research, "quick": a.quick, "exports": exports}
    res = run_job(ws, "godot_game", params, a.quiet)
    z = _deliver(ws, {"project": pid, "zip": res["zip"]}, a.out, "zip")
    say(f"Juego «{res['title']}» ({ {'2d': '2D', '3d': '3D', 'hybrid': 'híbrido'}[res['dimension']] }, {res['levels']} niveles, {res['files']} archivos) → {z}")
    v = res["verification"]
    bad = False
    if v is None:
        say("Sin verificar (pediste --no-verify).")
    elif v.get("ok") is None:
        say("Sin verificar: " + (v["steps"].get("godot", {}).get("why") or "no hay Godot en esta máquina (abrí el proyecto con Godot 4.8)."))
    else:
        names = {"import": "importa", "unittest": "pruebas unitarias", "selftest": "el robot juega", "probe": "color y luz"}
        marks = " · ".join(f"{names.get(k, k)} {'✔' if st['status'] == 'pasó' else '✘' if st['status'] == 'falló' else '·'}" for k, st in v["steps"].items())
        say(f"Verificación con Godot {v.get('godot') or ''}: {'✔ todo bien' if v['ok'] else '✘ FALLÓ'} · {marks}")
        sm = ((v["steps"].get("selftest") or {}).get("report") or {}).get("summary")
        if sm:
            say(f"  El robot ganó {sm['levels_won']}/{sm['levels']} niveles con la física real del motor.")
        for k, st in v["steps"].items():
            if st["status"] == "falló":
                warn(f"  {k}: {st.get('tail') or st.get('why') or st.get('errors') or ''}"[:600])
        bad = not v["ok"]
    for b in res["builds"]:
        if b["status"] != "pasó":
            warn(f"  {b['label']}: no se pudo exportar. {b.get('tail', '')[:300]}")
            bad = True
            continue
        run = (b.get("run") or {}).get("status")
        say(f"  {b['label']}: exportado ({(b.get('bytes') or 0) / 1e6:.0f} MB)" + (" y probado: el ejecutable corrió y el robot ganó" if run == "pasó" else " — sin ejecutar acá" if run in (None, "omitido") else " — ✘ el ejecutable NO pasó la prueba"))
        if run == "falló":
            bad = True
        say(f"     {_output_path(ws, pid, b['zip'])}")
    say("Abrí la carpeta del proyecto con Godot 4.8 (o usá los ejecutables). No se probó en una placa de video real: el dibujo se probó por software.")
    return EXIT_FAIL if bad else EXIT_OK


def cmd_research(a) -> int:
    ws = _workspace()
    if a.what == "roblox":
        res = run_job(ws, "research_roblox", {"n": a.n}, a.quiet)
        b = res["brief"]
        say(f"Juegos analizados: {res['n']} (solo mecánicas agregadas; no se copia ningún juego)")
        for fam in b.get("families", [])[:8]:
            say(f"  {fam['share'] * 100:5.1f} %  {fam['family']}")
        say(f"Cobertura de lo que Kernel sabe construir: {b.get('coverage', 0) * 100:.0f} %")
    else:
        res = run_job(ws, "research_images", {"query": a.query, "n": a.n, "sources": a.sources.split(","), "store_in": a.store_in}, a.quiet)
        for r in res["results"]:
            say(f"· {r['title'][:60]}  [{r.get('license', '?')}]  {r.get('style_guess', r.get('error', ''))}  {' '.join(r.get('palette', [])[:4])}")
        for k, v in (res.get("errors") or {}).items():
            warn(f"  {k}: {v}")
    return EXIT_OK


def cmd_plan(a) -> int:
    from .server import ops
    answers = {k: v for k, v in (("platform", a.platform), ("dimension", a.dimension), ("target", a.target), ("lang", a.lang), ("has_account", a.has_account)) if v}
    p = ops.platform_plan(answers, a.lang or "es")
    if a.json:
        say(dump(p))
        return EXIT_OK
    say(f"Plataforma: {p['platform']}" + (f" · {p['dimension']}" if p.get("dimension") else "") + f" · idioma {p['lang']}")
    say(f"Exportador: {p['exporter']} — {p['exporter_status']}. {p.get('exporter_note', '')}")
    if p.get("targets"):
        say("Formatos: " + ", ".join(p["targets"]))
    for key, title in (("kernel_does", "Kernel hace"), ("you_do", "Te toca a vos"), ("limits", "Qué falta / próxima mejora")):
        say(f"{title}:")
        for x in p.get(key, []):
            say(f"  · {x}")
    say("Listo para generar ahora: " + ("sí" if p.get("ready") else "todavía no (ver el estado del exportador)"))
    return EXIT_OK


def cmd_replica_extra(a) -> int:
    """Lo que se hace con una réplica: «nuevo» (mismo cuerpo, equipo y silueta nuevos), «poses» (ciclo de animación) o «solido» (cuerpo → ropa → pincel en 3D)."""
    import tempfile
    from pathlib import Path as _P
    out = _P(a.out or (_P(a.image).parent / (_P(a.image).stem + "_" + a.modo)))
    if not _P(a.image).is_file():
        say(f"No encuentro {a.image}")
        return EXIT_USAGE
    with tempfile.TemporaryDirectory(prefix="kernel-extra-") as tmp:
        if a.modo == "nuevo":
            from .style import resultado2
            r = resultado2.vestir_imagen(a.image, out, tmp)
            if not r["hecho"]:
                say("No se pudo vestir: " + r["motivo"])
                return EXIT_USAGE
            from .style import resultado2_filas
            say(resultado2_filas.resumen_de_lo_nuevo(r))                       # (el informe tiene dos formas, según el armario que vistió)
        elif a.modo == "poses":
            from .character.replica import extras
            if not a.model:
                say("Falta --model (el .replica.json o .replica.json.gz de la réplica)")
                return EXIT_USAGE
            r = extras.poses(a.model, out)
            say(f"{r['cuadros']} cuadros {r['tipo']} · pose cero idéntica {'✓' if r['pose_cero_identica'] else '✗'}")
        else:
            from .character.replica import extras
            r = extras.solido(a.image, out, tmp, blender=a.blender)
            if not r["hecho"]:
                say("No se pudo: " + r["motivo"])
                return EXIT_USAGE
            say(f"3D: IoU de frente contra la imagen {r['iou_frente_vs_2d']:.4f} · choques {({k: v['atraviesa'] for k, v in r['choques'].items()})}")
    say(f"Guardado en {out}")
    if a.json:
        say(dump(r))
    return EXIT_OK


def cmd_replica(a) -> int:
    """Réplica de una imagen: pixel art (polígonos sobre la cuadrícula) o pintada (pinceladas), verificada sin la imagen."""
    import json as _json
    from pathlib import Path as _P
    from .character.replica import report
    src = _P(a.image)
    if not src.is_file():
        say(f"No encuentro {src}")
        return EXIT_USAGE
    out = _P(a.out or (src.parent / (src.stem + "_replica")))
    if a.sketch:
        r = report.replicate_painted(src, a.sketch, out, name=a.name or src.stem, do_verify=not a.no_verify)
        say(f"Réplica pintada: {r['pinceladas']} pinceladas · personaje SSIM {r['final']['personaje']['ssim']} · ΔE {r['final']['personaje']['de_mean']} · textura {r['final']['personaje']['textura']}")
        say("Metas: " + ", ".join(f"{k} {'✓' if v else '✗'}" for k, v in r["metas_cumplidas"].items()))
        say(f"Pinceladas de < 3 px de ancho: {r['visible'].get('ancho_lt3', 0) * 100:.1f} % de lo visible del personaje")
    else:
        r = report.replicate(src, out, name=a.name or src.stem)
        f = r["final"]
        say(f"Réplica pixel: {r['strokes']} polígonos · ΔE<5 contra la imagen {f['raw_de5_pct']} % · silueta {f.get('silhouette_iou')} · trazos de una celda {f['one_cell_ratio'] * 100:.1f} %")
        say("Puertas: " + ", ".join(f"{k} {'✓' if v else '✗'}" for k, v in r["gates"].items()))
    from .character import replica_research
    inv = replica_research.investigar(src, r, kind="painted" if a.sketch else "pixel", por_nombre=a.por_nombre)
    try:
        med = out / f"{a.name or src.stem}_medidas.json"
        d = _json.loads(med.read_text(encoding="utf-8")); d["investigar"] = inv; med.write_text(_json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    except (OSError, ValueError):
        pass
    say("Investigar: " + (inv["lines"][0] if inv.get("lines") else inv["status"]))
    for l in (inv.get("lines") or [])[1:6]:
        say(f"  · {l}")
    say(f"Guardado en {out}")
    if a.json:
        say(dump({k: v for k, v in r.items() if k not in ("history", "historial")}))
    return EXIT_OK


def cmd_b0(a) -> int:
    from .evaluation import b0
    return b0.main(a.rest)


def cmd_escena(a) -> int:
    from .core import paths
    from .server import escenas
    if a.accion == "listar":
        d = escenas.listar(paths.home())
        print("Herramientas:", ", ".join(f"{k}={'sí' if v else 'no'}" for k, v in d["tools"].items()))
        for s in d["scenes"]:
            print(f"  {s['name']:<20} {s['title']}")
        for pr in d["profiles"]:
            print(f"  perfil {pr['tipo']:<10} {pr['id']} v{pr['version']} ({pr['atributos']} datos)")
        return 0
    r = escenas.correr(paths.home(), a.escena, a.accion, perfil=a.perfil, referencia=a.referencia, cuadros=a.cuadros, muestras=a.muestras, siempre=a.siempre,
                       por_tramo=a.por_tramo, progreso=lambda f, m: print(f"{(f or 0) * 100:3.0f} % {m}", flush=True))
    print(json.dumps(r, ensure_ascii=False, indent=1))
    print("En:", paths.home() / "runs" / "escenas" / r["run"])
    return 0


def cmd_sistema(a) -> int:
    from . import sistema
    if a.accion == "listar":
        res = sistema.listar()
    elif not a.objetivo:
        raise UserError("decime qué: kernel sistema buscar \"Celeste\"  ·  kernel sistema analizar notas.txt")
    elif a.accion == "buscar":
        res = sistema.buscar(a.objetivo)
    else:
        f = Path(a.objetivo)
        res = sistema.analizar(f.read_text(encoding="utf-8", errors="replace")[:sistema.MAX_TEXTO] if f.is_file() else a.objetivo)
    print(json.dumps(res, ensure_ascii=False, indent=None if a.json else 1))
    return 0


def cmd_mcp(a) -> int:
    from .mcp.server import main as mcp_main
    return mcp_main()


# ======================================================================================= análisis de argumentos
def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="kernel", description="Kernel: IA local que aprende estilos de arte y los recrea con pinceles, píxeles y 3D (sin modelos generativos de imagen).")
    ap.add_argument("--version", action="version", version=f"kernel {__version__} (datos v{SCHEMA_VERSION})")
    sub = ap.add_subparsers(dest="cmd", required=True, metavar="orden")

    def add(name, fn, help_, **kw):
        p = sub.add_parser(name, help=help_, **kw)
        p.set_defaults(fn=fn)
        return p

    p = add("serve", cmd_serve, "arranca la aplicación (servidor local + interfaz web)")
    p.add_argument("--host"); p.add_argument("--port", type=int)
    p.add_argument("--lan", action="store_true", help="aceptar otros dispositivos de tu red (pide clave)")
    p.add_argument("--daemon", action="store_true", help="dejarlo trabajando en segundo plano")
    p.add_argument("--open", action="store_true", help="abrir el navegador")
    add("stop", cmd_stop, "cierra Kernel si está en segundo plano")
    p = add("status", cmd_status, "dice si Kernel está corriendo"); p.add_argument("--strict", action="store_true")
    p = add("doctor", cmd_doctor, "qué hay disponible en esta máquina"); p.add_argument("--json", action="store_true")
    p = add("capabilities", cmd_capabilities, "qué sabe hacer Kernel en esta máquina (cada cosa con su estado real)"); p.add_argument("--json", action="store_true")
    p = add("research-probe", cmd_research_probe, "probar el buscador: consulta de verdad cada fuente abierta y anota qué pasó"); p.add_argument("--sources", default="", help="lista separada por comas (por defecto todas)")
    p.add_argument("--json", action="store_true"); p.add_argument("--quiet", action="store_true")
    p = add("aprender-tecnica", cmd_aprender, "buscar y anotar referencias y herramientas de una técnica (solo sitios seguros)"); p.add_argument("texto")
    p.add_argument("--json", action="store_true"); p.add_argument("--quiet", action="store_true")
    p = add("tecnicas", cmd_tecnicas, "consultar el recetario técnico (2D, 3D, 3D con 2D, animación, juegos, cine…)"); p.add_argument("buscar", nargs="?", default="")
    p.add_argument("--con-efecto", action="store_true", help="solo las que cambian el dibujo"); p.add_argument("-n", type=int, default=60); p.add_argument("--json", action="store_true")
    p = add("sitios", cmd_sitios, "las páginas en las que Kernel confía: listar, revisar una dirección o agregar un sitio")
    p.add_argument("accion", nargs="?", default="listar", choices=["listar", "revisar", "agregar"]); p.add_argument("direccion", nargs="?", default="")
    p.add_argument("--modo", default="visor", choices=["api", "visor"])
    p = add("token", cmd_token, "clave del acceso por red local"); p.add_argument("--rotate", action="store_true")
    p = add("backup", cmd_backup, "copia de tus datos (zip)"); p.add_argument("--out")
    p = add("restore", cmd_restore, "vuelca un backup sin pisar nada"); p.add_argument("file")
    add("migrate", cmd_migrate, "deja tus datos en la versión de este Kernel (con copia previa)")
    p = add("update", cmd_update, "actualiza el código sin tocar tus datos"); p.add_argument("--pull", action="store_true", help="traer lo último (git pull --ff-only)")
    p = add("service", cmd_service, "arranque automático del sistema (segundo plano permanente)")
    p.add_argument("action", choices=["print", "install", "uninstall"]); p.add_argument("--target", choices=["linux", "macos", "windows", "termux"])
    p.add_argument("--lan", action="store_true"); p.add_argument("--port", type=int); p.add_argument("--enable", action="store_true", help="además activarlo ahora")

    p = add("escena", cmd_escena, "escenas 3D: render, Godot (PC o celular), plano animado y entrenamiento con referencia decreciente")
    p.add_argument("accion", choices=["listar", "render", "godot", "plano", "entrenar"]); p.add_argument("escena", nargs="?", default="bano_realista")
    p.add_argument("--perfil", choices=["pc", "celular", "compatibilidad"], default="pc"); p.add_argument("--referencia", help="imagen contra la que entrenar")
    p.add_argument("--cuadros", type=int, default=48); p.add_argument("--muestras", type=int, default=48)
    p.add_argument("--siempre", type=int, default=320); p.add_argument("--por-tramo", type=int, default=45)

    p = add("add", cmd_add, "agrega imágenes de referencia (se numeran por orden de llegada)")
    p.add_argument("images", nargs="*", help="archivos de imagen"); p.add_argument("--dataset", default="default"); p.add_argument("--license", default="propia"); p.add_argument("--origin", default="user")
    p.add_argument("--note", default=""); p.add_argument("--tag", action="append")
    p.add_argument("--url", action="append", help="enlace a una imagen (o a una página con su imagen principal); se puede repetir. La licencia queda «sin verificar» si no usás --license")
    p.add_argument("--examples", action="store_true", help="agrega las imágenes de ejemplo (CC0) que trae Kernel")
    p = add("items", cmd_items, "lista las referencias"); p.add_argument("--dataset", default="default"); p.add_argument("--json", action="store_true")
    p = add("fit", cmd_fit, "aprende un estilo de tus referencias")
    p.add_argument("--dataset", default="default"); p.add_argument("--seqs", help="números de imagen, p. ej. 1,2,5 (por defecto, todas)"); p.add_argument("--name", default="estilo")
    p.add_argument("--mode", choices=["painterly", "smooth", "flat", "cel", "line", "pixel"]); p.add_argument("--refine", action="store_true", help="afinar el pincel contra las imágenes (más lento)")
    p.add_argument("--quiet", action="store_true")
    p = add("paint", cmd_paint, "pinta lo que describas con un estilo aprendido"); p.add_argument("text")
    p.add_argument("--capsule"); p.add_argument("--project"); p.add_argument("--dataset", default="default"); p.add_argument("--size", type=int, default=384); p.add_argument("--seed", type=int, default=0)
    p.add_argument("--out", help="dónde guardar el PNG"); p.add_argument("--quiet", action="store_true")
    p = add("repaint", cmd_repaint, "repinta una de tus referencias con un estilo y la compara con la original"); p.add_argument("seq", type=int)
    p.add_argument("--capsule"); p.add_argument("--project"); p.add_argument("--dataset", default="default"); p.add_argument("--size", type=int, default=320); p.add_argument("--seconds", type=int, default=120)
    p.add_argument("--out"); p.add_argument("--quiet", action="store_true")
    p = add("capsule", cmd_capsule, "estilos: list · show · export · import · blend · delete")
    p.add_argument("action", choices=["list", "show", "export", "import", "blend", "delete"]); p.add_argument("arg", nargs="*"); p.add_argument("--out"); p.add_argument("--name"); p.add_argument("--json", action="store_true")
    p.add_argument("--git", metavar="URL", help="import: traer los estilos de un repositorio público (https://github.com/usuario/repo)"); p.add_argument("--ref", help="import --git: la rama (por defecto la principal)")
    p.add_argument("--path", default="", help="import --git: carpeta del repositorio donde buscar (p. ej. kernel/styles)"); p.add_argument("--quiet", action="store_true")
    p = add("project", cmd_project, "proyectos: list · new · show · delete")
    p.add_argument("action", choices=["list", "new", "show", "delete"]); p.add_argument("arg", nargs="?"); p.add_argument("--capsule"); p.add_argument("--brief"); p.add_argument("--dataset")
    p.add_argument("--platform", choices=["roblox", "steam", "play_store", "other"]); p.add_argument("--lang", default="es", choices=["es", "en"]); p.add_argument("--json", action="store_true")
    p = add("game", cmd_game, "genera el juego (Roblox: proyecto Rojo; Steam/Play Store/otra: proyecto de Godot 2D, 3D o híbrido) y lo verifica")
    p.add_argument("--project"); p.add_argument("--name"); p.add_argument("--capsule"); p.add_argument("--seed", type=int, default=7); p.add_argument("--lang", default="es", choices=["es", "en"])
    p.add_argument("--platform", choices=["roblox", "steam", "play_store", "other"], help="por defecto, la del proyecto (o Roblox)")
    p.add_argument("--dimension", choices=["2d", "3d", "hybrid"], help="Godot: 2D, 3D o híbrido"); p.add_argument("--target", choices=["web", "desktop", "itch"], help="solo «other»: formato de entrega")
    p.add_argument("--exports", help="Godot: formatos a exportar (linux,windows,macos,web,android-apk,android-aab), «auto» (según la plataforma, por defecto) o «none»")
    p.add_argument("--quick", action="store_true", help="Godot: arte rápido, de borrador")
    p.add_argument("--out", help="dónde guardar el zip"); p.add_argument("--no-verify", action="store_true"); p.add_argument("--no-research", action="store_true"); p.add_argument("--quiet", action="store_true")
    p = add("research", cmd_research, "investigación en línea (sin descargar nada que no se analice en memoria)")
    p.add_argument("what", choices=["roblox", "images"]); p.add_argument("query", nargs="?"); p.add_argument("--n", type=int, default=0); p.add_argument("--sources", default="cleveland,artic")
    p.add_argument("--store-in"); p.add_argument("--quiet", action="store_true")
    p = add("plan", cmd_plan, "cuestionario de plataforma: qué hace Kernel y qué te toca a vos")
    p.add_argument("--platform", choices=["roblox", "steam", "play_store", "other"], required=True); p.add_argument("--dimension", choices=["2d", "3d", "hybrid"]); p.add_argument("--target", choices=["web", "desktop", "itch"])
    p.add_argument("--lang", choices=["es", "en"]); p.add_argument("--has-account", dest="has_account", choices=["yes", "no"]); p.add_argument("--json", action="store_true")
    p = add("replica", cmd_replica, "réplica de una imagen (pixel art o pintada), repetida sin ver la imagen")
    p.add_argument("image"); p.add_argument("--sketch", help="boceto de silueta (JSON) para imágenes pintadas"); p.add_argument("--out"); p.add_argument("--name")
    p.add_argument("--no-verify", action="store_true"); p.add_argument("--json", action="store_true")
    p.add_argument("--por-nombre", action="store_true", help="permitir buscar también por el nombre del archivo (por defecto solo con lo medido)")
    p = add("replica-extra", cmd_replica_extra, "con una réplica: personaje nuevo (nuevo), poses y animación (poses) o 3D en capas (solido)")
    p.add_argument("modo", choices=["nuevo", "poses", "solido"]); p.add_argument("image"); p.add_argument("--model", help="réplica (.replica.json[.gz]) para «poses»"); p.add_argument("--out")
    p.add_argument("--blender", action="store_true", help="en «solido»: también renderiza con Blender"); p.add_argument("--json", action="store_true")
    p = add("b0", cmd_b0, "benchmark B0 (10 comprobaciones)"); p.add_argument("rest", nargs=argparse.REMAINDER)
    from .academia import ordenes
    ordenes.registrar(add)
    from .dibujo import ordenes as dibujo_ordenes
    dibujo_ordenes.registrar(add)
    from .lengua import ordenes as lengua_ordenes
    lengua_ordenes.registrar(add)
    p = add("sistema", cmd_sistema, "entender mecánicas de juegos, prompts o código (se leen, no se ejecutan)")
    p.add_argument("accion", choices=["buscar", "analizar", "listar"]); p.add_argument("objetivo", nargs="?"); p.add_argument("--json", action="store_true")
    add("mcp", cmd_mcp, "servidor MCP por stdio (para que Claude se conecte)")
    return ap


def main(argv=None) -> int:
    _utf8_streams()
    argv = sys.argv[1:] if argv is None else [str(x) for x in argv]
    if not argv:
        argv = ["serve", "--open"]            # sin órdenes (doble clic en el ejecutable, o `kernel` a secas): arranca la aplicación y abre el navegador
    ap = build_parser()
    a = ap.parse_args(argv)
    if a.cmd == "research":                           # valores por defecto según lo que se investiga
        if a.what == "images" and not a.query:
            ap.error("research images necesita una consulta, p. ej.: kernel research images 'paisaje al óleo'")
        a.n = a.n or (40 if a.what == "roblox" else 4)
    if a.cmd == "capsule":
        if (a.ref or a.path) and not a.git:
            ap.error("--ref y --path van con --git: kernel capsule import --git https://github.com/usuario/repo --ref rama --path carpeta")
        if a.git and a.action != "import":
            ap.error("--git es solo para: kernel capsule import --git URL")
        need = 0 if (a.git and a.action == "import") else {"show": 1, "export": 1, "import": 1, "delete": 1}.get(a.action)
        if need is not None and len(a.arg) != need:
            ap.error("capsule import --git no lleva archivo: la dirección va en --git" if need == 0 else
                     f"capsule {a.action} necesita {'el id del estilo' if a.action != 'import' else 'un archivo, una carpeta (o - para leer de la entrada)'}")
        if a.action == "blend" and len(a.arg) < 2:
            ap.error("capsule blend necesita al menos dos estilos: kernel capsule blend ID1:2 ID2:1 --name Mezcla")
    if a.cmd == "project" and a.action in ("new", "show", "delete") and not a.arg:
        ap.error(f"project {a.action} necesita {'un nombre' if a.action == 'new' else 'un id'}")
    try:
        return a.fn(a)
    except UserError as e:
        warn(str(e))
        return EXIT_FAIL
    except KeyError as e:
        warn(str(e).strip("'\""))
        return EXIT_FAIL
    except OSError as e:
        warn(f"{e.strerror or e}: {e.filename}" if e.filename else str(e))
        return EXIT_FAIL
    except KeyboardInterrupt:
        return EXIT_CANCEL
    except Exception as e:   # noqa: BLE001
        from .server.jobs import Cancelled
        if isinstance(e, Cancelled):
            warn("Cancelado.")
            return EXIT_CANCEL
        if os.environ.get("KERNEL_DEBUG"):
            raise
        warn(f"Falló: {type(e).__name__}: {e}  (con KERNEL_DEBUG=1 se ve el detalle)")
        return EXIT_FAIL


if __name__ == "__main__":
    sys.exit(main())
