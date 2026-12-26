"""Toolchain de Roblox sin Studio: Rojo (construye .rbxl/.rbxlx), Lune (lee el lugar y ejecuta pruebas Luau con simulación),
StyLua (formato) y selene (lint con un estándar mínimo de Roblox).

Roblox Studio no existe en Linux: esto verifica que el proyecto se construye, que su árbol y sus scripts son los esperados,
que la lógica pura y los scripts de servidor pasan sus pruebas contra una SIMULACIÓN del runtime, y que el código cumple formato y lint.
No sustituye una prueba dentro de Studio.
"""
from __future__ import annotations

import json
import re
import shutil
import tempfile
from pathlib import Path

from . import env, install

TEMPLATE = env.ENGINE / "project-templates" / "roblox"


def _bin(name: str) -> str:
    p = env.which(name)
    if not p and name in install.CARGO_TOOLS:
        try:
            install.ensure_step("roblox")     # los binarios ya compilados que vienen en la rama (engine/vendor/roblox-tools): ≈1 s
        except install.InstallError:
            pass                              # otra plataforma, glibc vieja o archivo ausente: queda compilar
        p = env.which(name)
        if not p:
            install.ensure_step("cargo")      # respaldo, paso diferido (compila rojo/lune/stylua/selene, ≈9–17 min): espera la instalación en curso o la hace ahora
            p = env.which(name)
    if not p:
        raise FileNotFoundError(f"{name} no está instalado (engine/bootstrap.sh --all)")
    return p


def build(project, out, *, xml: bool = False) -> dict:
    project, out = Path(project), Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    pj = project / "default.project.json" if project.is_dir() else project
    r = env.run([_bin("rojo"), "build", pj, "-o", out], timeout=300)
    ok = r.returncode == 0 and out.exists() and out.stat().st_size > 0
    magic = out.read_bytes()[:8] if ok else b""
    return {"ok": ok, "file": str(out), "bytes": out.stat().st_size if ok else 0,
            "format": "rbxlx(xml)" if magic.startswith(b"<roblox ") else ("rbxl(binario)" if magic.startswith(b"<roblox!") else "?"), "log": env.clean(r.stdout + r.stderr)[-600:]}


def inspect_place(project, place) -> dict:
    """Lee el lugar construido con Lune (roblox.deserializePlace) y devuelve su árbol: clase, ruta, fuente de scripts, propiedades clave."""
    r = env.run([_bin("lune"), "run", "tests/inspect_place", place], cwd=project, timeout=120)
    if r.returncode != 0:
        return {"ok": False, "log": env.clean(r.stdout + r.stderr)[-600:]}
    data = json.loads(r.stdout.strip().splitlines()[-1])
    data["ok"] = True
    return data


def run_tests(project) -> dict:
    """Ejecuta `lune run tests/run`; devuelve pasadas/falladas leídas de la línea RESULT y el código de salida."""
    r = env.run([_bin("lune"), "run", "tests/run"], cwd=project, timeout=300)
    out = r.stdout + r.stderr
    m = re.search(r"RESULT passed=(\d+) failed=(\d+)", out)
    return {"ok": r.returncode == 0 and bool(m) and int(m.group(2)) == 0, "exit": r.returncode,
            "passed": int(m.group(1)) if m else None, "failed": int(m.group(2)) if m else None,
            "failures": [ln for ln in out.splitlines() if ln.startswith("FAIL")][:10], "log": env.clean(out)[-800:]}


def format_check(project) -> dict:
    r = env.run([_bin("stylua"), "--check", "."], cwd=project, timeout=120)
    return {"ok": r.returncode == 0, "log": env.clean(r.stdout + r.stderr)[-800:]}


def lint(project) -> dict:
    r = env.run([_bin("selene"), "."], cwd=project, timeout=120)
    out = re.sub(r"\x1b\[[0-9;]*m", "", r.stdout + r.stderr)
    m = re.search(r"(\d+) errors\n(\d+) warnings\n(\d+) parse errors", out)
    counts = tuple(int(x) for x in m.groups()) if m else None
    return {"ok": r.returncode == 0 and counts == (0, 0, 0), "errors_warnings_parse": counts, "log": out[-800:]}


def verify_project(project, workdir=None) -> dict:
    """Construye (.rbxl y .rbxlx), inspecciona, prueba, comprueba formato y lint. Devuelve un informe por etapa."""
    project = Path(project)
    work = Path(workdir) if workdir else Path(tempfile.mkdtemp(prefix="krbx_"))
    rep = {"project": str(project), "build_rbxl": build(project, work / "game.rbxl"), "build_rbxlx": build(project, work / "game.rbxlx", xml=True)}
    rep["place"] = inspect_place(project, work / "game.rbxl") if rep["build_rbxl"]["ok"] else {"ok": False}
    rep["tests"] = run_tests(project)
    rep["format"] = format_check(project)
    rep["lint"] = lint(project)
    rep["ok"] = all(rep[k]["ok"] for k in ("build_rbxl", "build_rbxlx", "place", "tests", "format", "lint"))
    return rep


def copy_template(dest) -> Path:
    """Copia la plantilla Roblox (sin artefactos) a `dest` para empezar un proyecto nuevo."""
    dest = Path(dest)
    shutil.copytree(TEMPLATE, dest, ignore=shutil.ignore_patterns("*.rbxl", "*.rbxlx", "sourcemap.json"), dirs_exist_ok=True)
    return dest
