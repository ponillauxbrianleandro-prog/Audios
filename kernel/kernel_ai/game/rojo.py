"""Exportador Rojo: copia la plantilla del coleccionista, escribe los módulos generados y deja un proyecto listo para `rojo build`."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path

from . import collector, design
from .spec import GameSpec

TEMPLATE = Path(__file__).parent / "templates" / "roblox_collector"
IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", "*.rbxl", "*.rbxlx", "sourcemap.json")
TOOL_DIRS = [Path(p) for p in os.environ.get("KERNEL_TOOL_DIRS", "").split(os.pathsep) if p] + [Path("/opt/kernel-engine/cargo/bin")]


def find_tool(name: str) -> str | None:
    """Busca una herramienta (stylua, rojo, lune, selene) en el PATH y en los directorios del motor."""
    found = shutil.which(name)
    if found:
        return found
    for d in TOOL_DIRS:
        cand = d / name
        if cand.is_file() and os.access(cand, os.X_OK):
            return str(cand)
    return None


def project_json(title: str) -> dict:
    """Árbol Rojo: lógica compartida, servidor y cliente. El mundo, la iluminación y la interfaz los construyen los scripts (probados con Lune)."""
    return {"name": title, "tree": {"$className": "DataModel",
            "ReplicatedStorage": {"$className": "ReplicatedStorage", "Shared": {"$path": "src/shared"}},
            "ServerScriptService": {"$className": "ServerScriptService", "Server": {"$path": "src/server"}},
            "StarterPlayer": {"$className": "StarterPlayer", "StarterPlayerScripts": {"$className": "StarterPlayerScripts", "Client": {"$path": "src/client"}}},
            "Workspace": {"$className": "Workspace", "$properties": {"FallenPartsDestroyHeight": -200}}}}


def readme(spec: GameSpec, content: dict, with_design: bool = False) -> str:
    n_w, n_z, n_e = len(content["wisps"]), len(content["zones"]), len(content["eggs"])
    design_note = "\n`DESIGN.md` resume la investigación de juegos populares (solo mecánicas) y qué se implementó, qué no y por qué.\n" if with_design else ""
    return f"""# {content['title']}

Juego de Roblox generado por **Kernel** (arquetipo *coleccionista*: recoger → vender → mejorar → abrir huevos → fusionar → renacer).
{n_z} zonas, {n_w} compañeros, {n_e} huevos, misiones diarias, premio diario, códigos, lluvia de estrellas con baliza cooperativa y ganancias sin conexión.
{design_note}
## Abrirlo
```
rojo build -o game.rbxl      # o:  rojo serve   y conectar el plugin de Rojo desde Studio
```
Abrí `game.rbxl` en Roblox Studio. Para que el progreso se guarde: Game Settings → Security → *Enable Studio Access to API Services*
(sin eso, en Studio el progreso vive solo en memoria; en un servidor real usa DataStore con bloqueo de sesión).

## Pruebas (sin Studio)
```
lune run tests/run           # lógica, servidor simulado, interfaz simulada, contenido y equilibrio
stylua --check .             # formato
selene .                     # lint
```
La lógica (economía, huevos con garantía, fusión, renacer, misiones, códigos, eventos) está en `src/shared` y se prueba como código puro;
`src/server/Game.luau` orquesta con dependencias inyectadas; `Main.server.luau`, `World.luau` y los scripts de cliente solo cablean servicios reales
y se prueban contra una SIMULACIÓN del runtime. **Nada de esto sustituye jugar el lugar dentro de Studio.**

## Qué es de Kernel y qué no
* `src/shared/{{Content,Theme,Strings,AssetIds}}.luau` están GENERADOS (semilla {spec.seed}, paleta de {len(spec.palette_entries())} colores de la cápsula «{spec.style_name or 'sin nombre'}»). Regeneralos con Kernel, no los edites a mano.
* El resto es la plantilla del arquetipo: no depende de ninguna IA ni de Anthropic.
* Los compañeros, el mundo y la interfaz son procedurales (partes y formas de Roblox); no hay imágenes generadas por IA.

## Límites conocidos
* El equilibrio (cuánto tarda cada hito) está MODELADO con un jugador simulado; no está medido con personas.
* Los códigos canjeables y los textos son de ejemplo: cambialos antes de publicar.
* Íconos pintados (opcional): subilos con tu clave de Open Cloud y pegá los ids en `src/shared/AssetIds.luau`; sin ids el juego usa sus recursos procedurales.
"""


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def export_collector(spec: GameSpec, out_dir, *, format: bool = True, research: dict | None = None) -> dict:
    """Escribe el proyecto en `out_dir` (se crea; si existe, se pisan los archivos de la plantilla y los generados, nunca se borra otra cosa).

    `research` (opcional): resultado de `kernel_ai.research.roblox.research(...)`. Si se pasa, el proyecto lleva `DESIGN.md` y `docs/research_summary.json`
    con los patrones observados (solo cifras agregadas, sin nombres de juegos) y la decisión tomada con cada uno."""
    errs = spec.validate()
    if errs:  # antes de crear nada en disco
        raise ValueError("GameSpec no válida: " + "; ".join(errs))
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    shutil.copytree(TEMPLATE, out, ignore=IGNORE, dirs_exist_ok=True)
    mods = collector.generate(spec)
    for rel, text in mods.items():
        (out / rel).write_text(text, encoding="utf-8")
    content = collector.build_content(spec)
    (out / "default.project.json").write_text(json.dumps(project_json(content["title"]), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (out / "README.md").write_text(readme(spec, content, with_design=research is not None), encoding="utf-8")
    if research is not None:
        brief = design.brief(research)
        (out / "DESIGN.md").write_text(design.markdown(brief, content["title"], spec.lang), encoding="utf-8")
        (out / "docs").mkdir(exist_ok=True)
        (out / "docs" / "research_summary.json").write_text(json.dumps(brief, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    fmt = {"ran": False}
    stylua = find_tool("stylua") if format else None
    if stylua:
        # StyLua no siempre converge en una sola pasada (p. ej. al compactar llamadas con una tabla final): se repite hasta que `--check` pase.
        passes, ok, log = 0, False, ""
        while passes < 4 and not ok:
            passes += 1
            r = subprocess.run([stylua, "."], cwd=out, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
            chk = subprocess.run([stylua, "--check", "."], cwd=out, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
            ok, log = r.returncode == 0 and chk.returncode == 0, (r.stderr + chk.stdout + chk.stderr)[-400:]
        fmt = {"ran": True, "ok": ok, "passes": passes, "log": "" if ok else log}
    files = sorted(p for p in out.rglob("*") if p.is_file() and ".git" not in p.parts)
    meta = {"generator": "kernel_ai.game.rojo", "archetype": spec.archetype, "spec": spec.to_dict(), "generated": sorted(mods), "format": fmt,
            "files": {p.relative_to(out).as_posix(): _sha(p) for p in files if p.name != "kernel-game.json"}}
    (out / "kernel-game.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    return {"dir": str(out), "files": len(files) + 1, "generated": sorted(mods), "format": fmt, "title": content["title"]}


def verify(project_dir, progress=None) -> dict:
    """Verifica un proyecto exportado con las herramientas reales, sin depender del motor: construye (.rbxl), corre las pruebas Luau, formato y lint.
    Si falta alguna herramienta lo dice (`ok` es None: no se pudo verificar; no es un éxito)."""
    project_dir = Path(project_dir)
    say = progress or (lambda m: None)
    tools = {n: find_tool(n) for n in ("rojo", "lune", "stylua", "selene")}
    missing = [n for n, p in tools.items() if not p]
    if missing:
        return {"ok": None, "missing_tools": missing, "note": "No se pudo verificar: faltan herramientas (" + ", ".join(missing) + "). Se instalan con engine/bootstrap.sh --all (en la nube: engine ensure --wait)."}
    rep: dict = {"missing_tools": []}

    def run(cmd, timeout):
        r = subprocess.run(cmd, cwd=project_dir, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
        return r.returncode, (r.stdout + r.stderr)

    say("rojo build…")
    out = project_dir / "_verify.rbxl"
    code, log = run([tools["rojo"], "build", "default.project.json", "-o", str(out)], 300)
    rep["build"] = {"ok": code == 0 and out.exists() and out.stat().st_size > 0, "bytes": out.stat().st_size if out.exists() else 0, "log": "" if code == 0 else log[-400:]}
    out.unlink(missing_ok=True)
    say("pruebas Luau…")
    code, log = run([tools["lune"], "run", "tests/run"], 600)
    res = [ln for ln in log.splitlines() if ln.startswith("RESULT")]
    passed = failed = None
    if res:
        parts = dict(kv.split("=") for kv in res[-1].split()[1:])
        passed, failed = int(parts.get("passed", 0)), int(parts.get("failed", 0))
    rep["tests"] = {"ok": code == 0 and failed == 0 and bool(passed), "passed": passed, "failed": failed, "failures": [ln[:300] for ln in log.splitlines() if ln.startswith("FAIL")][:10]}
    say("formato y lint…")
    code, log = run([tools["stylua"], "--check", "."], 120)
    rep["format"] = {"ok": code == 0, "log": "" if code == 0 else log[-300:]}
    code, log = run([tools["selene"], "."], 120)
    rep["lint"] = {"ok": code == 0, "log": "" if code == 0 else log[-300:]}
    rep["ok"] = all(rep[k]["ok"] for k in ("build", "tests", "format", "lint"))
    return rep
