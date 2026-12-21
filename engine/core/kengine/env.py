"""Entorno común del motor: rutas, ejecución de procesos y envoltorio de pantalla virtual (xvfb)."""
from __future__ import annotations

import os
import re
import subprocess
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


def run(cmd, *, timeout: int = 600, cwd=None, env: dict | None = None, check: bool = False):
    cmd = [str(c) for c in cmd]
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=cwd, env=env or tool_env())
    if check and p.returncode != 0:
        raise RuntimeError(f"{cmd[0]} falló ({p.returncode}): {clean(p.stdout + p.stderr)[-800:]}")
    return p


def with_xvfb(cmd, size: str = "1280x720") -> list[str]:
    """Antepone xvfb-run si no hay pantalla real (contenedores y CI)."""
    cmd = [str(c) for c in cmd]
    if os.environ.get("DISPLAY"):
        return cmd
    return ["xvfb-run", "-a", "-s", f"-screen 0 {size}x24", *cmd]


def which(name: str) -> str | None:
    import shutil
    return shutil.which(name, path=tool_env()["PATH"])
