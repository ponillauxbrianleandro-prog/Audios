"""Escenas 3D en la app y en la línea de órdenes: render (Blender), Godot (PC o celular), plano animado y entrenamiento con referencia decreciente.
Lo que necesita Blender o Godot corre en la PC: si no están, se dice; no se simula."""
from __future__ import annotations

import json
import re
import shutil
import time
from pathlib import Path

from ..core import perfiles as P
from ..core.errors import UserError

EJEMPLOS = Path(__file__).resolve().parents[1] / "pro3d" / "escenas"
MODOS = ("render", "godot", "plano", "entrenar")
_RUN = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")


def herramientas() -> dict:
    from ..game import godot
    from ..pro3d import blender
    return {"blender": bool(blender.find()), "godot": bool(godot.find()), "ffmpeg": bool(shutil.which("ffmpeg"))}


def cargar(nombre: str) -> dict:
    f = EJEMPLOS / f"{nombre}.json"
    if not _RUN.match(nombre or "") or not f.is_file():
        raise UserError("Escena inexistente.")
    return json.loads(f.read_text(encoding="utf-8"))


def listar(home) -> dict:
    escenas = [{"name": f.stem, "title": json.loads(f.read_text(encoding="utf-8")).get("nota", f.stem)} for f in sorted(EJEMPLOS.glob("*.json"))]
    hechas = []
    for d in sorted((Path(home) / "runs" / "escenas").glob("*"), reverse=True)[:12]:
        hechas.append({"run": d.name, "files": sorted(f.name for f in d.iterdir() if f.suffix in (".png", ".mp4", ".json", ".glb", ".ora"))})
    return {"scenes": escenas, "tools": herramientas(), "runs": hechas, "profiles": P.listar(home)}


def archivo(home, run: str, nombre: str) -> tuple[Path, str]:
    base = Path(home) / "runs" / "escenas"
    f = (base / run / nombre).resolve()
    tipo = {".png": "image/png", ".mp4": "video/mp4", ".json": "application/json", ".glb": "model/gltf-binary", ".ora": "image/openraster"}.get(f.suffix)
    if not _RUN.match(run) or not tipo or f.parent != (base / run).resolve() or not f.is_file():
        raise UserError("Archivo inexistente.")
    return f, tipo


def correr(home, nombre: str, modo: str, *, perfil: str = "pc", referencia=None, cuadros: int = 48, muestras: int = 48, siempre: int = 320, por_tramo: int = 45,
           progreso=None, run: str | None = None) -> dict:
    """Hace el trabajo y deja todo en `<datos>/runs/escenas/<run>/`."""
    from ..pro3d import animacion, entrenar, motor, realista
    escena = cargar(nombre)
    if modo not in MODOS:
        raise UserError(f"Modo desconocido: {modo}. Hay: {', '.join(MODOS)}.")
    hay = herramientas()
    if not hay["blender"] or (modo == "godot" and not hay["godot"]):
        raise UserError("Esta escena necesita Blender" + (" y Godot" if modo == "godot" else "") + " instalados en una PC.")
    if modo == "entrenar" and referencia is None:
        raise UserError("Para entrenar hace falta la imagen de referencia.")
    if perfil not in motor.PERFILES:
        raise UserError("Perfil desconocido: pc, celular o compatibilidad.")
    run = run or f"{modo}-{time.strftime('%Y%m%d-%H%M%S')}"
    out = Path(home) / "runs" / "escenas" / run
    out.mkdir(parents=True, exist_ok=True)
    say = progreso or (lambda f, m: None)
    info: dict = {"run": run, "modo": modo, "escena": nombre}
    say(0.05, "preparando")
    if modo == "render":
        datos, s, ajuste = realista.preparar(escena)
        s["muestras"] = muestras
        realista.renderizar(datos, s, out / "render.png")
        info["ajuste_rms_px"] = ajuste["rms_px"]
    elif modo == "godot":
        glb, js = motor.exportar(escena, out, perfil=perfil)
        say(0.6, "dibujando en Godot")
        info["medidas"] = motor.dibujar(glb, js, out / f"godot_{perfil}.png", perfil=perfil)
    elif modo == "plano":
        r = animacion.renderizar_plano(escena, out, cuadros=cuadros, muestras=min(muestras, 32), aviso=lambda i, n: say(i / n * 0.95, f"cuadro {i}/{n}"))
        info["revision"] = r["revision"]
    else:
        total = siempre + 3 * por_tramo
        r = entrenar.entrenar(escena, referencia, out, siempre=siempre, por_tramo=por_tramo,
                              aviso=lambda h: say(min(0.95, h[0] / max(1, total)), f"intento {h[0]}: error {h[2]} ({h[1]} miradas)"))
        info.update({k: r[k] for k in ("error_inicial", "error_final", "consultas")})
        ref = P.referencia(referencia)
        sep = P.separar(r["escena"], nombre, escena.get("nota", nombre), [ref])
        info["perfiles"] = {t: P.guardar(home, sep[t])["version"] for t in P.TIPOS}
    (out / "informe.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
    info["files"] = sorted(f.name for f in out.iterdir() if f.suffix in (".png", ".mp4", ".json", ".glb", ".ora"))
    return info


def run_job(ctx, p):
    ref = None
    if p.get("modo") == "entrenar":
        from . import characters
        ref = characters.library(ctx.ws).ref_path(str(p.get("character", "")), int(p.get("seq", 0)))
    return correr(ctx.ws.home, str(p.get("escena", "")), str(p.get("modo", "")), perfil=str(p.get("perfil", "pc")), referencia=ref,
                  cuadros=max(2, min(240, int(p.get("cuadros", 48)))), muestras=max(4, min(512, int(p.get("muestras", 48)))),
                  siempre=max(0, min(5000, int(p.get("siempre", 320)))), por_tramo=max(0, min(500, int(p.get("por_tramo", 45)))),
                  progreso=ctx.progress, run=f"{p.get('modo')}-{ctx.id}".lower())
