"""Entorno común del motor: rutas, ejecución de procesos y envoltorio de pantalla virtual (xvfb)."""
from __future__ import annotations

import os
import re
import shutil
import signal
import subprocess
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
ENGINE = REPO / "engine"
HOME = Path(os.environ.get("KERNEL_ENGINE_HOME", "/opt/kernel-engine"))
GODOT = Path(os.environ.get("GODOT_BIN", HOME / "godot" / "current" / "godot"))
BLENDER = Path(os.environ.get("BLENDER_BIN", HOME / "blender" / "current" / "blender"))
VENV = HOME / "venv"
EVIDENCE = ENGINE / "QA" / "evidence"

_NOISE = re.compile(
    r"ALSA lib|drivers/alsa|servers/audio|All audio drivers failed|audio_driver|"
    r"^\s*at: initialize|^\s*at: init_output_device|Condition \"status < 0\"|"
    r"remote port number must be between|Unable to connect to host '127.0.0.1:0'|at: connect_to_host|at: create_tcp|"
    r"EGL Error \(0x3009\)"
)


_ANSI = re.compile(r"\x1b\[[0-9;]*m")


def clean(text: str) -> str:
    """Quita colores ANSI y ruido conocido e inofensivo (ALSA sin placa de sonido, puerto 0 del depurador de GdUnit)."""
    text = _ANSI.sub("", text)
    return "\n".join(l for l in text.splitlines() if l.strip() and not _NOISE.search(l))


def tool_env(extra: dict | None = None) -> dict:
    env = dict(os.environ)
    paths = [HOME / "bin", VENV / "bin", HOME / "cargo" / "bin", HOME / "go" / "bin", GODOT.parent, BLENDER.parent]
    env["PATH"] = ":".join(str(p) for p in paths if p.exists()) + ":" + env.get("PATH", "")
    env.setdefault("LIBGL_ALWAYS_SOFTWARE", "1")
    env.setdefault("BLENDER_USER_RESOURCES", str(HOME / "blender-user"))  # add-ons/extensiones de Blender contenidos en el prefijo
    env.setdefault("XDG_DATA_HOME", str(HOME / "xdg" / "data"))      # plantillas de exportación y datos de Godot contenidos
    env.setdefault("XDG_CONFIG_HOME", str(HOME / "xdg" / "config"))
    env.pop("WAYLAND_DISPLAY", None)
    env.setdefault("XDG_SESSION_TYPE", "x11")
    if extra:
        env.update(extra)
    return env


def _procs():
    """(pid, grupo de procesos, argv) de cada proceso visible en /proc. Vacío donde no hay /proc (no es Linux)."""
    try:
        names = [e.name for e in os.scandir("/proc") if e.name.isdigit()]
    except OSError:
        return
    for n in names:
        try:
            stat = Path("/proc", n, "stat").read_text(errors="replace")
            pgid = int(stat.rsplit(")", 1)[1].split()[2])           # tras «pid (nombre)»: estado, ppid, grupo
            argv = [a.decode(errors="replace") for a in Path("/proc", n, "cmdline").read_bytes().split(b"\0") if a]
        except (OSError, ValueError, IndexError):
            continue
        yield int(n), pgid, argv


def pid_alive(pid: int) -> bool:
    """¿Sigue corriendo el proceso `pid`? Un zombi (muerto que su padre todavía no recogió) cuenta como muerto: `kill(pid, 0)` lo da por vivo."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    try:
        return Path("/proc", str(pid), "stat").read_text(errors="replace").rsplit(")", 1)[1].split()[0] != "Z"
    except (OSError, IndexError):
        return True


def xvfb_servers(*, pgid: int | None = None, screen: str | None = None) -> list[tuple[int, Path | None]]:
    """Servidores Xvfb vivos como (pid, carpeta temporal de xvfb-run con su credencial). Se filtran por grupo de procesos o por un texto de su tamaño de pantalla."""
    found = []
    for pid, grp, argv in _procs():
        if not argv or Path(argv[0]).name != "Xvfb" or (pgid is not None and grp != pgid) or (screen is not None and not any(screen in a for a in argv)):
            continue
        tmp = None
        if "-auth" in argv[:-1]:
            d = Path(argv[argv.index("-auth") + 1]).parent
            tmp = d if d.name.startswith("xvfb-run.") else None
        found.append((pid, tmp))
    return found


def _group_alive(pgid: int) -> bool:
    try:
        os.killpg(pgid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:                       # existe, pero es de otro usuario
        return True
    return True


def stop_group(p: subprocess.Popen, *, grace: float = 3.0) -> None:
    """Detiene el proceso `p` y TODO su grupo (hay que haberlo lanzado con start_new_session=True): SIGTERM, `grace` s de gracia y SIGKILL; limpia la carpeta
    temporal de los Xvfb que haya matado.

    Por qué el grupo entero: `xvfb-run` arranca un servidor Xvfb aparte. Si solo se mata al envoltorio (lo que hacen subprocess.run al vencer el plazo y `terminate()`),
    el servidor queda huérfano para siempre; se midió uno perdido por cada corrida de `engine verify` (lo dejaba el cierre del servidor MCP)."""
    if os.name != "posix":
        p.kill()
        return
    pgid = p.pid
    tmpdirs = {d for _, d in xvfb_servers(pgid=pgid) if d}
    try:
        os.killpg(pgid, signal.SIGTERM)
    except ProcessLookupError:                    # ya no queda nadie en el grupo
        pass
    else:
        # La gracia espera a TODO el grupo, no solo al líder: con SIGTERM, `xvfb-run` muere al instante pero Xvfb necesita unos milisegundos para borrar su socket y su
        # candado /tmp/.X<n>-lock; un SIGKILL inmediato (como el primer intento de esta función) los dejaba huérfanos.
        deadline = time.monotonic() + grace
        while time.monotonic() < deadline:
            p.poll()                              # recoge al líder: un zombi todavía cuenta como miembro del grupo
            if not _group_alive(pgid):
                break
            time.sleep(0.05)
        try:
            os.killpg(pgid, signal.SIGKILL)       # solo lo que no hizo caso en `grace` segundos
        except ProcessLookupError:
            pass
    try:
        p.wait(timeout=5)
    except subprocess.TimeoutExpired:
        pass
    for d in tmpdirs:
        shutil.rmtree(d, ignore_errors=True)


def run(cmd, *, timeout: int = 600, cwd=None, env: dict | None = None, check: bool = False):
    """Como subprocess.run(capture_output, text), pero el programa corre en su propio grupo de procesos: al vencer el plazo (o con Ctrl+C) se detiene el grupo
    entero (stop_group), no solo el envoltorio. Al vencer el plazo lanza subprocess.TimeoutExpired, igual que antes."""
    cmd = [str(c) for c in cmd]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=cwd, env=env or tool_env(), start_new_session=True)
    try:
        out, err = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        stop_group(p)
        try:
            out, err = p.communicate(timeout=5)
        except subprocess.TimeoutExpired:         # un nieto se escapó del grupo y retiene las tuberías: no se espera más
            out, err = "", ""
        raise subprocess.TimeoutExpired(cmd, timeout, output=out, stderr=err) from None
    except BaseException:                         # Ctrl+C u otra interrupción: no se deja nada corriendo
        stop_group(p)
        raise
    r = subprocess.CompletedProcess(cmd, p.returncode, out, err)
    if check and r.returncode != 0:
        raise RuntimeError(f"{cmd[0]} falló ({r.returncode}): {clean(r.stdout + r.stderr)[-800:]}")
    return r


def with_xvfb(cmd, size: str = "1280x720") -> list[str]:
    """Antepone xvfb-run si no hay pantalla real (contenedores y CI)."""
    cmd = [str(c) for c in cmd]
    if os.environ.get("DISPLAY"):
        return cmd
    return ["xvfb-run", "-a", "-s", f"-screen 0 {size}x24", *cmd]


def which(name: str) -> str | None:
    import shutil
    return shutil.which(name, path=tool_env()["PATH"])
