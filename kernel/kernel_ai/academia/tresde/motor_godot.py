"""El GLB de la Academia dibujado en Godot (forward_plus en PC, mobile en celulares): captura de un cuadro (o de una animación) y medidas."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image

from ...core.errors import UserError
from ...game import godot as G

PROYECTO = Path(__file__).resolve().parent / "godot"
PERFILES = {"pc": ("forward_plus", "vulkan"), "celular": ("mobile", "vulkan"), "compatibilidad": ("gl_compatibility", "opengl3")}


def dibujar(glb, camara: dict, salida, *, perfil: str = "pc", animacion: str = "", cuadros: int = 8, exe: str | None = None, timeout: int = 900) -> dict:
    """-> medidas de Godot. Guarda el último cuadro en `salida` (o todos, numerados, si `salida` es una carpeta)."""
    exe = exe or G.find()
    if not exe:
        raise UserError("no encontré Godot 4 (poné KERNEL_GODOT con la ruta)")
    metodo, driver = PERFILES[perfil]
    salida = Path(salida).resolve()
    w, h = camara["size"]
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        proy = td / "proy"
        shutil.copytree(PROYECTO, proy)
        with open(proy / "project.godot", "a", encoding="utf-8") as f:
            f.write(f"\n[display]\nwindow/size/viewport_width={w}\nwindow/size/viewport_height={h}\n")
        cam = td / "camara.json"
        cam.write_text(json.dumps(camara), encoding="utf-8")
        med = td / "medidas.json"
        cmd = [exe, "--rendering-method", metodo, "--rendering-driver", driver, "--path", str(proy), "--write-movie", str(td / "f.png"),
               "--fixed-fps", "24", "--quit-after", str(max(8, cuadros + 2)), "--", str(Path(glb).resolve()), str(cam), str(med)] + ([animacion] if animacion else [])
        env = dict(os.environ)
        if not env.get("DISPLAY") and shutil.which("xvfb-run"):
            cmd = ["xvfb-run", "-a", "-s", f"-screen 0 {max(1280, w)}x{max(720, h)}x24", *cmd]
        lvp = Path("/usr/share/vulkan/icd.d/lvp_icd.json")
        if lvp.exists() and not Path("/dev/dri").exists():
            env["VK_ICD_FILENAMES"] = str(lvp)
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=env)
        hechos = sorted(td.glob("f*.png"))
        errores = [ln for ln in (r.stdout + r.stderr).splitlines() if "SCRIPT ERROR" in ln or "Parse Error" in ln]
        if not hechos or errores or not med.exists():
            raise UserError("Godot no dibujó la escena: " + " | ".join((errores or (r.stdout + r.stderr).splitlines())[-6:])[:600])
        info = json.loads(med.read_text(encoding="utf-8"))
        if salida.suffix.lower() == ".png":
            salida.parent.mkdir(parents=True, exist_ok=True)
            with Image.open(hechos[-1]) as im:
                im.convert("RGB").save(salida)
        else:
            salida.mkdir(parents=True, exist_ok=True)
            for i, p in enumerate(hechos[2:]):
                with Image.open(p) as im:
                    im.convert("RGB").save(salida / f"godot_{i:03d}.png")
    return info
