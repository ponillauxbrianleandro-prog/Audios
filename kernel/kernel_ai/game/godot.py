"""Dónde está Godot en esta máquina (para generar proyectos de Godot y, si está, verificarlos). Es OPCIONAL: sin Godot Kernel igual escribe el proyecto."""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

ENGINE_PREFIX = Path(os.environ.get("KERNEL_ENGINE_PREFIX", "/opt/kernel-engine"))
CANDIDATES = (ENGINE_PREFIX / "godot" / "current" / "godot", Path("/Applications/Godot.app/Contents/MacOS/Godot"), Path("/usr/local/bin/godot"), Path("/usr/bin/godot"),
              Path("/usr/bin/godot4"), Path("/snap/bin/godot-4"))


def find() -> str | None:
    """Ruta del ejecutable de Godot 4 o None. Orden: KERNEL_GODOT, GODOT_BIN, PATH (godot, godot4), motor de Kernel, ubicaciones habituales."""
    for var in ("KERNEL_GODOT", "GODOT_BIN"):
        p = os.environ.get(var)
        if p and Path(p).is_file() and os.access(p, os.X_OK):
            return p
    for name in ("godot", "godot4", "Godot"):
        w = shutil.which(name)
        if w:
            return w
    for c in CANDIDATES:
        if c.is_file() and os.access(c, os.X_OK):
            return str(c)
    return None


def version(exe: str | None = None) -> str | None:
    exe = exe or find()
    if not exe:
        return None
    try:
        r = subprocess.run([exe, "--version"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    out = (r.stdout or r.stderr).strip().splitlines()
    return out[-1].strip() if out and r.returncode == 0 else None
