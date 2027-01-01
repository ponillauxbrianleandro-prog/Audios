"""Kernel dentro de la app de Android (Chaquopy): arranca el servidor local y lo deja en manos de Java.

La app nativa (`kernel/android/`) hace tres cosas y todas pasan por acá:
  · KernelService (servicio en primer plano) llama a `run(carpeta_de_datos)` en un hilo propio. `run` BLOQUEA hasta que el servidor se cierra.
  · Cualquier hilo puede preguntar `status()` (texto JSON: estado, puerto, clave, trabajos en curso) o pedir `stop()`.
  · El menú de la app usa `backup()`, `restore()` y `log_text()` (los mismos respaldos que `kernel backup` / `kernel restore`).

Seguridad: el servidor escucha SOLO en 127.0.0.1, pero en un teléfono otras apps también llegan a 127.0.0.1, así que la clave es OBLIGATORIA en todos los pedidos
(`require_token`, mismo mecanismo que el modo de red local: cabecera, cookie o `?token=` la primera vez). La clave vive en la carpeta privada de la app (`token`, modo 0600).

Este módulo no importa nada de Android: se puede probar en cualquier computadora (tests/test_android_entry.py)."""
from __future__ import annotations

import contextlib
import json
import logging
import os
import socket
import sys
import tempfile
import threading
import time
from pathlib import Path

from . import __version__

log = logging.getLogger("kernel.android")

# Estados: idle (nunca arrancó) → starting → ready → stopping → stopped; failed si no pudo arrancar.
_lock = threading.RLock()
_S: dict = {"state": "idle", "port": 0, "error": None, "home": None, "started": None, "token": None, "server": None, "app": None, "ws": None}
_stop_requested = threading.Event()   # un `stop()` que llega antes de que el servidor exista se cumple apenas exista
PORT_FILE = "android-port"            # el puerto se conserva entre aperturas: así la interfaz (localStorage, tema, idioma) no «cambia de sitio» cada vez
GRACEFUL_SECONDS = 3                  # un flujo de eventos abierto no puede dejar el cierre colgado


def _free(port: int) -> bool:
    """¿Se puede abrir este puerto ahora? Igual que uvicorn en POSIX: con SO_REUSEADDR. Sin eso, el puerto de un servidor que se acaba de cerrar parece ocupado
    mientras quedan sus conexiones en TIME_WAIT (la interfaz las mantiene abiertas) y el puerto cambiaba en cada cierre: la prueba t99 en un emulador lo mostró."""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        if os.name != "nt":          # en Windows SO_REUSEADDR deja abrir un puerto que YA está en uso: ahí no se usa (uvicorn tampoco)
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind(("127.0.0.1", port))
        return True
    except OSError:
        return False
    finally:
        s.close()


def _wanted_port(home: Path, port: int) -> int:
    """El puerto pedido; si no, el de la vez anterior (si sigue libre); si no, 0 (lo elige el sistema)."""
    if port:
        return port
    try:
        saved = int((home / PORT_FILE).read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return 0
    return saved if 1024 <= saved <= 65535 and _free(saved) else 0


def _prepare_env(home: Path) -> None:
    """Ajustes que hacen falta antes de importar NumPy/SciPy en un teléfono."""
    os.environ["KERNEL_HOME"] = str(home)
    os.environ.setdefault("OPENBLAS_NUM_THREADS", str(max(1, min(4, os.cpu_count() or 1))))     # 8 núcleos con cores chicos y grandes: más de 4 hilos de BLAS no ayudan
    try:                                                                                       # Python debería usar la caché de la app; si /tmp no existe ni se puede escribir, se la damos
        probe = Path(tempfile.gettempdir())
        if not (probe.is_dir() and os.access(probe, os.W_OK)):
            raise OSError
    except OSError:
        cache = home / "cache" / "tmp"
        cache.mkdir(parents=True, exist_ok=True)
        tempfile.tempdir = str(cache)
        os.environ["TMPDIR"] = str(cache)


def _set(**kw) -> None:
    with _lock:
        _S.update(kw)


def page_size() -> int:
    try:
        return int(os.sysconf("SC_PAGE_SIZE"))
    except (AttributeError, ValueError, OSError):
        return 0


def status() -> str:
    """Estado actual como texto JSON (así Java no tiene que convertir tipos de Python)."""
    with _lock:
        s = dict(_S)
    busy = 0
    app = s.get("app")
    if s["state"] == "ready" and app is not None:
        try:
            busy = len(app.state.jobs.list(5, "running"))
        except Exception:   # noqa: BLE001 — un trabajo en curso es un dato de cortesía: nunca puede romper la consulta de estado
            busy = 0
    return json.dumps({"state": s["state"], "port": s["port"], "error": s["error"], "version": __version__, "home": s["home"], "token": s["token"] if s["state"] == "ready" else None,
                       "busy": busy, "python": sys.version.split()[0], "page_size": page_size(), "started": s["started"]}, ensure_ascii=False)


def run(data_dir: str, port: int = 0) -> str:
    """Arranca el servidor y espera a que se cierre (se llama desde un hilo de Java). Devuelve el estado final (JSON).

    Datos del usuario: `data_dir` (en Android, la carpeta privada de la app). Las migraciones de datos corren al abrir el espacio de trabajo, con copia previa."""
    with _lock:
        if _S["state"] in ("starting", "ready", "stopping"):
            return status()
        _S.update(state="starting", port=0, error=None, home=str(data_dir), started=None, token=None, server=None, app=None, ws=None)
        _stop_requested.clear()
    home = Path(data_dir)
    try:
        home.mkdir(parents=True, exist_ok=True)
        _prepare_env(home)
        import uvicorn

        from .server import app as app_mod
        from .server.workspace import Workspace
        from .core import paths
        ws = Workspace()
        logging.basicConfig(filename=str(paths.sub("logs") / "server.log"), level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
        log.info("Kernel %s arrancando en Android (Python %s, páginas de %s bytes)", __version__, sys.version.split()[0], page_size())
        token = ws.token()
        _set(ws=ws, token=token)
        want = _wanted_port(ws.home, port)
        for intento in (0, 1):
            app = app_mod.create_app(ws, lan=False, require_token=True)
            server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=want, log_level="warning", lifespan="on", timeout_graceful_shutdown=GRACEFUL_SECONDS))
            app.state.server = server                          # lo usa /api/shutdown («Cerrar Kernel»)
            _no_signals(server)
            _set(server=server, app=app)
            if _stop_requested.is_set():
                break
            threading.Thread(target=_watch_started, args=(server, ws), daemon=True, name="kernel-android-ready").start()
            try:
                server.run()
            except SystemExit as e:                            # uvicorn termina así cuando no puede abrir el puerto
                if intento == 0 and not server.started:
                    log.warning("no se pudo abrir el puerto %s (%s): pruebo con uno que elija el sistema", want, e)
                    want = 0
                    continue
                raise OSError(f"el servidor se cerró con el código {e.code}") from e
            break
        with _lock:
            if _S["state"] != "failed":
                _S["state"] = "stopped"
    except BaseException as e:   # noqa: BLE001 — Java tiene que enterarse de cualquier causa, incluida SystemExit/KeyboardInterrupt
        log.exception("Kernel no pudo arrancar")
        _set(state="failed", error=f"{type(e).__name__}: {e}")
    finally:
        with _lock:
            ws, app = _S.get("ws"), _S.get("app")
            _S["server"], _S["app"], _S["ws"] = None, None, None
            _S["token"] = None
        for cerrar in (lambda: app.state.jobs.close(), lambda: ws.close()):
            try:
                cerrar()
            except Exception:   # noqa: BLE001 — cerrar una cosa no puede impedir cerrar la otra
                pass
    return status()


def _no_signals(server) -> None:
    """En Android el sistema maneja las señales: uvicorn no tiene que tocarlas (solo se puede en el hilo principal, y a veces el hilo que arrancó Python lo es)."""
    if hasattr(server, "capture_signals"):
        server.capture_signals = contextlib.nullcontext
    if hasattr(server, "install_signal_handlers"):
        server.install_signal_handlers = lambda: None


def _watch_started(server, ws) -> None:
    from .server.app import bound_port
    while not server.started and not server.should_exit:
        time.sleep(0.05)
    if not server.started:
        return
    if _stop_requested.is_set():
        server.should_exit = True
    port = bound_port(server)
    try:
        (ws.home / PORT_FILE).write_text(str(port) + "\n", encoding="utf-8")
    except OSError:
        pass
    with _lock:
        if _S["state"] == "starting":
            _S.update(state="ready", port=port, started=time.time())
        else:
            _S.update(port=port)


def stop() -> bool:
    """Cierre ordenado (los trabajos en curso quedan «interrumpidos» y se retoman al volver). True si había algo que cerrar."""
    with _lock:
        if _S["state"] not in ("starting", "ready"):
            return False
        _S["state"] = "stopping"
        server = _S.get("server")
    _stop_requested.set()
    if server is not None:
        server.should_exit = True
    return True


def wait_stopped(timeout: float = 10.0) -> bool:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        with _lock:
            if _S["state"] in ("idle", "stopped", "failed"):
                return True
        time.sleep(0.05)
    return False


# ======================================================================================= respaldo, restauración y registro
def backup(dest_dir: str) -> str:
    """Zip con tus datos (referencias, estilos, proyectos, modelos, ajustes) dentro de `dest_dir`. Devuelve JSON {path, name, size}. No incluye la clave, la caché ni los registros."""
    from .cli import make_backup
    out = make_backup(Path(dest_dir) / f"kernel-datos-{time.strftime('%Y%m%d-%H%M%S')}.zip")
    return json.dumps({"path": str(out), "name": out.name, "size": out.stat().st_size})


def restore(zip_path: str) -> str:
    """Vuelca un respaldo en tus datos SIN pisar nada (lo que ya existe se conserva). Devuelve JSON {restored, kept_existing, from_version}; si no es un respaldo, {error}."""
    from .cli import restore_backup
    from .core.errors import UserError
    try:
        r = restore_backup(Path(zip_path))
    except UserError as e:
        return json.dumps({"error": str(e).replace("backup", "respaldo")}, ensure_ascii=False)       # el CLI dice «backup»; en la app se dice «respaldo»
    except (OSError, ValueError) as e:       # zip roto, ilegible o vacío
        return json.dumps({"error": f"No se pudo leer el archivo: {type(e).__name__}"}, ensure_ascii=False)
    except Exception as e:   # noqa: BLE001 — zipfile.BadZipFile y similares: se cuentan en palabras, no como un error interno
        return json.dumps({"error": f"Ese archivo no es un respaldo de Kernel ({type(e).__name__})."}, ensure_ascii=False)
    return json.dumps({"restored": r["restored"], "kept_existing": len(r["kept_existing"]), "from_version": r["from_version"]}, ensure_ascii=False)


def report_zip(dest: str, header: str = "") -> str:
    """Arma el informe (zip) en `dest` para compartirlo desde la app. Devuelve "" si salió bien o el motivo del error. Nunca lleva tus imágenes ni la clave."""
    try:
        from . import report
        report.build(dest, header)
        return ""
    except Exception as e:    # noqa: BLE001 — se lo mostramos a la persona
        return f"{type(e).__name__}: {e}"[:300]


def log_text(header: str = "", max_bytes: int = 200_000) -> str:
    """El final del registro del servidor, con un encabezado de datos del teléfono (para pedir correcciones). Nunca incluye la clave."""
    home = Path(os.environ.get("KERNEL_HOME") or _S.get("home") or ".")
    lines = [f"Kernel {__version__} · Python {sys.version.split()[0]} · páginas de {page_size()} bytes · {time.strftime('%Y-%m-%d %H:%M:%S')}"]
    if header:
        lines.append(header.strip()[:2000])
    lines.append("")
    f = home / "logs" / "server.log"
    try:
        with open(f, "rb") as fh:
            fh.seek(0, os.SEEK_END)
            size = fh.tell()
            fh.seek(max(0, size - max_bytes))
            lines.append(fh.read().decode("utf-8", errors="replace"))
    except OSError:
        lines.append("(todavía no hay registro)")
    text = "\n".join(lines)
    try:
        tok = (home / "token").read_text(encoding="utf-8").strip()
    except OSError:
        tok = ""
    return text.replace(tok, "<clave>") if len(tok) >= 20 else text


# ======================================================================================= visor de video (VisorActivity)
def sitio_permitido(url: str) -> bool:
    """¿Se puede abrir esta dirección en el visor? La misma lista de sitios seguros que usa el buscador."""
    from .research import visor
    return visor.permitido(str(url), _S.get("home") or os.environ.get("KERNEL_HOME"))


def visor_cuadro(url: str, imagen) -> str:
    """Un cuadro tomado de la pantalla del visor: se miden sus rasgos y se descarta. Devuelve JSON {nueva, motivo} o {error}."""
    from .research import visor
    try:
        r = visor.anotar(_S.get("home") or os.environ.get("KERNEL_HOME"), str(url), bytes(imagen))
    except Exception as e:      # noqa: BLE001 — se le muestra a la persona
        return json.dumps({"error": f"{e}"[:200]}, ensure_ascii=False)
    return json.dumps({"nueva": r["nueva"], "motivo": r["motivo"]}, ensure_ascii=False)
