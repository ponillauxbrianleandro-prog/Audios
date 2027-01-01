"""Rutas de datos del usuario. Todo lo que el usuario crea vive en KERNEL_HOME (por defecto ~/.kernel),
separado del código: actualizar Kernel nunca toca esta carpeta (ver schema.py para las migraciones)."""
from __future__ import annotations

import os
from pathlib import Path

SUBDIRS = ("capsules", "datasets", "runs", "projects", "cache", "logs", "backups", "models", "characters", "profiles", "academia", "academia_referencias", "cerebro", "sistema", "produccion", "juegos")


def home() -> Path:
    p = Path(os.environ.get("KERNEL_HOME") or (Path.home() / ".kernel"))
    p.mkdir(parents=True, exist_ok=True)
    return p


def sub(name: str) -> Path:
    if name not in SUBDIRS:
        raise ValueError(f"subcarpeta desconocida: {name}")
    p = home() / name
    p.mkdir(parents=True, exist_ok=True)
    return p


def db_path() -> Path:
    return home() / "kernel.sqlite"


def safe_name(name: str) -> str:
    """Nombre de archivo seguro (sin rutas ni caracteres raros)."""
    out = "".join(c if (c.isalnum() or c in "-_.") else "_" for c in str(name)).strip("._")
    return out[:80] or "sin_nombre"
