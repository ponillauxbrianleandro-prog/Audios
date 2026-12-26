"""Registro de comprobaciones (checks) del motor. Cada módulo checks_*.py registra las suyas con @check."""
from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from . import env

CHECKS: dict[str, list] = {}
SMOKE = env.ENGINE / "project-templates" / "smoke"
VIEWER = env.ENGINE / "project-templates" / "viewer"


def check(tool: str, name: str, quick: bool = True):
    """@check("tool_id", "nombre", quick=True) -> fn() devuelve (ok: bool, nota: str, evidencia: list[Path])."""
    def deco(fn):
        CHECKS.setdefault(tool, []).append((name, fn, quick))
        return fn
    return deco


def ev(tool: str) -> Path:
    d = env.EVIDENCE / tool
    d.mkdir(parents=True, exist_ok=True)
    return d


def tmp_copy(src: Path) -> Path:
    d = Path(tempfile.mkdtemp(prefix="kverify_")) / src.name
    shutil.copytree(src, d, ignore=shutil.ignore_patterns(".godot", "reports", "addons", "override.cfg"))
    return d


def ffprobe_frames(path: Path) -> int:
    r = env.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries", "stream=nb_read_frames",
                 "-of", "default=nw=1:nk=1", path], timeout=60)
    return int(r.stdout.strip() or 0)
