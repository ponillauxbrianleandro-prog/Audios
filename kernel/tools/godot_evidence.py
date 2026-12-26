#!/usr/bin/env python3
"""Evidencia de los juegos de Godot que arma Kernel (2D, 3D, híbrido), medida de verdad en esta máquina.

Construye tres juegos de muestra con los materiales de prueba (CC0: una pintura del Cleveland Museum of Art y la vista previa de Kenney Tiny Dungeon),
los verifica con el motor real (importa, pruebas unitarias, robot, calibración de color), exporta Linux/Windows/web, CORRE el ejecutable de Linux exportado,
abre la compilación web en Chromium (si hay Node con Playwright) y toma capturas del menú y del nivel 1. Guarda capturas + `evidence.json` con lo que midió.
No guarda binarios: las exportaciones quedan en una carpeta temporal que se borra al terminar.

    python tools/godot_evidence.py demo/kernel-godot [--quick] [--only cma-2d|cma-3d|kenney-hybrid]

Sin GPU: todo se dibuja por software (llvmpipe). Eso lo dice el JSON: las cifras de tiempo son una línea base de esta máquina, no requisitos."""
import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import numpy as np                                            # noqa: E402
from PIL import Image                                         # noqa: E402

from kernel_ai.artistic import capsule as C                   # noqa: E402
from kernel_ai.game import godot, godot_project as gp         # noqa: E402
from kernel_ai.game.spec import GameSpec                      # noqa: E402

FIX = ROOT / "tests" / "fixtures"
SAMPLES = {
    "cma-2d": dict(img="cma_1983.155.jpg", mode="painterly", style="cma", dimension="2d", gmode="platformer2d", exports=("linux", "windows", "web")),
    "cma-3d": dict(img="cma_1983.155.jpg", mode="painterly", style="cma", dimension="3d", gmode="explore3d", exports=("linux", "windows", "web")),
    "kenney-hybrid": dict(img="kenney_tiny_dungeon.png", mode="pixel", style="kenney", dimension="hybrid", gmode="explore3d", exports=("linux", "windows", "web")),
}


LIMITS = [
    "El robot prueba que los niveles se pueden terminar con la física real; no mide diversión, equilibrio con personas ni rendimiento en una placa de video.",
    "Color y luz calibrados y medidos con dibujo por software; nunca se vieron en una GPU real.",
    "Se corre el ejecutable de Linux y la compilación web en Chromium; Windows se exporta sin ejecutarse; macOS y Android quedan como presets (hace falta el SDK, licencias y la llave de firma de la persona).",
    "Los tiempos son una línea base de esta máquina (4 CPU, sin GPU), no requisitos.",
    "En 3D e híbrido los niveles se pueden terminar sin saltar (el salto solo ayuda a juntar gemas opcionales y a esquivar): por eso en esos modos «no_jump: won=true» es lo esperado y el control que prueba que el robot no regala la victoria es la velocidad reducida (tests/test_godot_3d.py). En 2D saltar es obligatorio y «no_jump» pierde.",
]


def _capsule(img: str, mode: str, name: str):
    arr = np.asarray(Image.open(FIX / img).convert("RGB"))
    return C.fit([arr], name, mode=mode, origin="fixture", license="CC0", note="material de prueba (tests/fixtures/SOURCES.md)")


def _shot(project: Path, png: Path, *args: str, env=None) -> bool:
    """Captura con el juego real (--shot): menú o nivel 1 tras unos segundos del robot. Necesita pantalla: usa xvfb-run si no hay DISPLAY."""
    exe = godot.find()
    base = [exe, "--path", str(project), "--rendering-driver", "opengl3", "--resolution", "960x540", "--fixed-fps", "60", "--", f"--shot={png}", "--fresh", *args]
    cmd = base if os.environ.get("DISPLAY") else [shutil.which("xvfb-run"), "-a", "-s", "-screen 0 960x540x24", *base]
    gp._run(cmd, project, 300, env or gp._engine_env())
    if png.is_file():
        Image.open(png).convert("RGB").save(png, optimize=True)
        return True
    return False


def _verify_summary(rep: dict) -> dict:
    out = {"ok": rep.get("ok"), "godot": rep.get("godot"), "steps": {}}
    for k, s in rep["steps"].items():
        d = {"status": s["status"], "seconds": s.get("seconds")}
        r = s.get("report") or {}
        if k == "unittest" and r:
            d.update(checks=r.get("n"), failed=len(r.get("failed", [])))
        if k == "selftest" and r:
            d.update(r.get("summary", {}))
            d["controls"] = {n: {"won": c.get("won")} for n, c in (r.get("controls") or {}).items()}
        if k == "probe":
            cs = s.get("checks") or []
            d.update(checks=len(cs), checks_ok=sum(1 for c in cs if c["ok"]))
        out["steps"][k] = d
    return out


def _web(build: Path, shots: Path, name: str) -> dict:
    try:
        import web_boot
    except Exception as e:                                                        # noqa: BLE001
        return {"status": "omitido", "why": f"no se pudo cargar el ayudante del navegador: {e}"}
    if web_boot.NODE is None:
        return {"status": "omitido", "why": "hace falta Node.js con Playwright (require('playwright')) para abrir la compilación web en Chromium"}
    prefix = shots / f"{name}_web"
    res = web_boot.boot(build, prefix, timeout_ms=180_000)
    try:
        web_boot.assert_game_ran(res, prefix)
        res["status"] = "pasó"
    except AssertionError as e:
        res["status"] = "falló"
        res["why"] = str(e)[:300]
    for suffix in ("_inicio.png", "_despues.png"):
        f = Path(f"{prefix}{suffix}")
        if f.is_file():
            Image.open(f).convert("RGB").save(f, optimize=True)
    return res


def run_sample(key: str, cfg: dict, out_dir: Path, work: Path, quick: bool) -> dict:
    t0 = time.time()
    cap = _capsule(cfg["img"], cfg["mode"], cfg["style"])
    spec = GameSpec(name="Jardín de Luz", seed=7, lang="es", style_name=cap.name, palette=[c["hex"] for c in cap.palette[:5]])
    proj = work / key
    print(f"[{key}] pintando el arte y escribiendo el proyecto…", flush=True)
    rep = gp.export_project(spec, cap, proj, mode=cfg["gmode"], dimension=cfg["dimension"], quick=quick)
    built = round(time.time() - t0, 1)
    print(f"[{key}] verificando con el motor…", flush=True)
    ver = gp.verify(proj)
    res = {"style": {"mode": cap.mode, "fuente": cfg["img"], "licencia": "CC0"}, "dimension": cfg["dimension"], "mode": cfg["gmode"], "quick": quick,
           "levels": rep.get("levels"), "files": rep.get("files"), "seconds_build": built, "verify": _verify_summary(ver), "builds": {}}
    exp_env = gp._engine_env()
    for target in cfg["exports"]:
        print(f"[{key}] exportando {target}…", flush=True)
        e = gp.export(proj, target, env=exp_env)
        res["builds"][target] = {"status": e["status"], "seconds": e.get("seconds"), "bytes": e.get("bytes")}
        if target == "linux" and e["status"] == "pasó":
            r = gp.selftest_build(proj, "linux", levels="1", env=exp_env)
            res["builds"][target]["run"] = {"status": r["status"], "seconds": r.get("seconds"), "levels_won": (r.get("summary") or {}).get("levels_won")}
        if target == "web" and e["status"] == "pasó":
            print(f"[{key}] abriendo la compilación web en Chromium…", flush=True)
            res["builds"][target]["browser"] = _web(proj / "build" / "web", out_dir, key)
    print(f"[{key}] capturas…", flush=True)
    res["screenshots"] = {}
    if _shot(proj, out_dir / f"{key}_menu.png", "--menu"):
        res["screenshots"]["menu"] = f"{key}_menu.png"
    if _shot(proj, out_dir / f"{key}_nivel1.png", "--level=1", "--run=0.25"):
        res["screenshots"]["nivel1"] = f"{key}_nivel1.png"
    res["seconds_total"] = round(time.time() - t0, 1)
    return res


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("out", help="carpeta donde dejar capturas y evidence.json (p. ej. demo/kernel-godot)")
    ap.add_argument("--quick", action="store_true", help="borrador (arte rápido): para probar la herramienta, no para publicar evidencia")
    ap.add_argument("--only", choices=sorted(SAMPLES), action="append", help="solo esa muestra (se puede repetir)")
    a = ap.parse_args()
    if not godot.find():
        print("No hay Godot en esta máquina (engine/bin/engine ensure --wait lo instala): no hay nada que medir.", file=sys.stderr)
        return 2
    out_dir = Path(a.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="kernel-godot-evidence-"))
    results, bad = {}, 0
    try:
        for key in (a.only or list(SAMPLES)):
            results[key] = run_sample(key, SAMPLES[key], out_dir, work, a.quick)
            v = results[key]["verify"]
            ran = results[key]["builds"].get("linux", {}).get("run", {}).get("status")
            if v["ok"] is not True or ran != "pasó":
                bad += 1
    finally:
        shutil.rmtree(work, ignore_errors=True)
    doc = {
        "generated_by": "kernel/tools/godot_evidence.py",
        "date": time.strftime("%Y-%m-%d"),
        "machine": {"os": platform.platform(), "cpus": os.cpu_count(), "gpu": "ninguna: todo se dibuja por software (Mesa llvmpipe / Vulkan lavapipe)"},
        "godot": godot.version(godot.find()),
        "samples": results,
        "limits": LIMITS,
    }
    (out_dir / "evidence.json").write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({k: {"verificado": v["verify"]["ok"], "linux_corrido": v["builds"].get("linux", {}).get("run", {}).get("status"),
                          "web_en_chromium": v["builds"].get("web", {}).get("browser", {}).get("status")} for k, v in results.items()}, ensure_ascii=False, indent=1))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
