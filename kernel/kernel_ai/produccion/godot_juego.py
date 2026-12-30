"""Entrega a Godot (documento 1, §4.8, §6.7 y §7): proyecto de prueba con el GLB animado y la hoja de sprites, revisado con GdUnit4.

El proyecto queda guardado (se abre tal cual en el editor de Godot). Si no hay GdUnit4 o Godot, se dice que no se probó: nunca se da por bueno."""
from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

import numpy as np

from ..core.jsonio import write_json
from ..game import godot as G

SUITE = Path(__file__).resolve().parent / "godot_prueba" / "test_personaje.gd"


def gdunit() -> Path | None:
    """El addon de GdUnit4: `KERNEL_GDUNIT` o el que trae el motor del repositorio."""
    for c in (os.environ.get("KERNEL_GDUNIT"), Path(__file__).resolve().parents[3] / "engine" / "vendor" / "gdUnit4" / "addons" / "gdUnit4"):
        if c and (Path(c) / "bin" / "GdUnitCmdTool.gd").is_file():
            return Path(c)
    return None


def datos_para_godot(esc, fisica: dict, animaciones: list, hoja_2d: dict | None = None) -> dict:
    """Lo que la batería espera encontrar, en metros."""
    from ..academia.tresde.glb import ESCALA
    cuerpo = np.concatenate([m.V for m in esc.mallas if "bi" in m.extra])
    torso = next((c["radio"] for c in fisica["capsulas"] if c["tramo"] == "torso"), 2.0)
    m = lambda v: [round(float(x) * ESCALA, 5) for x in v]                                   # noqa: E731
    r = int(np.nonzero(np.asarray(esc.huesos["padre"]) < 0)[0][0])
    anims = []
    for a in animaciones:
        raiz = np.asarray(a["raiz"], float)
        anims.append({"nombre": a["nombre"], "fps": a["fps"], "cuadros": int(len(a["giros"])), "avance": round(float(raiz[-1, 2] - raiz[0, 2]) * ESCALA, 4)})
    d = {"huesos": [str(n) for n in esc.huesos["nombres"]], "raiz": str(esc.huesos["nombres"][r]), "animaciones": anims,
         "piso": round(float(np.percentile(cuerpo[:, 1], 0.2)) * ESCALA, 4), "altura": round(float(fisica["altura"]) * ESCALA, 4),
         "radio_cuerpo": round(float(torso) * ESCALA * 0.8, 4), "estados": fisica["estados"],
         "capsulas": [{**c, "a": m(c["a"]), "b": m(c["b"]), "radio": round(c["radio"] * ESCALA, 5)} for c in fisica["capsulas"]],
         "enchufes": [{**e, "posicion": m(e["posicion"])} for e in fisica["enchufes"]]}
    if hoja_2d:
        d["hoja_2d"] = hoja_2d
    return d


def proyecto(carpeta, glb, datos: dict, *, hoja_png=None) -> Path:
    """Arma el proyecto de Godot con el personaje y la batería (y el addon si está)."""
    carpeta = Path(carpeta)
    if carpeta.exists():
        shutil.rmtree(carpeta)
    (carpeta / "test").mkdir(parents=True)
    shutil.copy(glb, carpeta / "personaje.glb")
    if hoja_png:
        shutil.copy(hoja_png, carpeta / datos["hoja_2d"]["archivo"])
    write_json(carpeta / "personaje.json", datos)
    (carpeta / "project.godot").write_text('config_version=5\n\n[application]\nconfig/name="PersonajeKernel"\nconfig/features=PackedStringArray("4.8")\n\n'
                                           '[rendering]\nrenderer/rendering_method="forward_plus"\nrenderer/rendering_method.mobile="mobile"\n'
                                           'textures/vram_compression/import_etc2_astc=true\n', encoding="utf-8")
    shutil.copy(SUITE, carpeta / "test" / SUITE.name)
    addon = gdunit()
    if addon:
        shutil.copytree(addon, carpeta / "addons" / "gdUnit4")
    return carpeta


def probar(carpeta, *, exe: str | None = None, timeout: int = 900) -> dict:
    """Corre la batería GdUnit4 -> {"ok", "tests", "fallas", "errores", "registro"} o {"probado": False, "motivo"}."""
    carpeta = Path(carpeta)
    exe = exe or G.find()
    if not exe:
        return {"probado": False, "motivo": "no hay Godot 4 (KERNEL_GODOT)"}
    if not (carpeta / "addons" / "gdUnit4").is_dir():
        return {"probado": False, "motivo": "no está el addon GdUnit4 (KERNEL_GDUNIT)"}
    base = [exe, "--headless", "--path", str(carpeta)]
    subprocess.run([*base, "--import"], capture_output=True, text=True, timeout=timeout)
    r = subprocess.run([*base, "-s", "-d", "--remote-debug", "tcp://127.0.0.1:0", "res://addons/gdUnit4/bin/GdUnitCmdTool.gd", "-a", "res://test", "-c",
                        "--ignoreHeadlessMode"], capture_output=True, text=True, timeout=timeout)
    informes = sorted((carpeta / "reports").glob("report_*/results.xml"), key=lambda x: x.stat().st_mtime) if (carpeta / "reports").is_dir() else []
    salida = re.sub(r"\x1b\[[0-9;]*m", "", r.stdout + r.stderr)
    res = {"probado": True, "ok": False, "tests": None, "fallas": None, "errores": None, "registro": salida[-4000:]}
    if informes:
        xml = informes[-1].read_text(errors="ignore")
        cab = xml[:2000]
        for clave, etiqueta in (("tests", "tests"), ("fallas", "failures"), ("errores", "errors")):
            m = re.search(rf'{etiqueta}="(\d+)"', cab)
            res[clave] = int(m.group(1)) if m else None
        res["fallaron"] = re.findall(r'<testcase name="([^"]+)"[^>]*>\s*<(?:failure|error)', xml)
        res["junit"] = str(informes[-1])
        res["ok"] = bool(res["tests"]) and res["fallas"] == 0 and res["errores"] == 0 and r.returncode == 0
    return res
