"""La misma escena en Godot: Blender exporta el GLB y Godot la dibuja con `forward_plus` (PC) o `mobile` (celulares). Mide órdenes de dibujo, primitivas, memoria y tiempo."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from PIL import Image

from ..game import godot as G
from . import realista as R

PROYECTO = Path(__file__).resolve().parent / "godot"
PERFILES = {"pc": "forward_plus", "celular": "mobile", "compatibilidad": "gl_compatibility"}


DENSIDAD_PELO = {"pc": 1.0, "celular": 0.18, "compatibilidad": 0.18}
ENERGIA = 0.6                                  # de vatios de Blender a energía de Godot (calibrado mirando el mismo plano)


def exportar(escena: dict, carpeta, *, perfil: str = "pc", ajuste: dict | None = None) -> tuple[Path, Path]:
    """-> (escena.glb, escena.json para Godot)."""
    carpeta = Path(carpeta).resolve()
    carpeta.mkdir(parents=True, exist_ok=True)
    datos, s, _ = R.preparar(escena, ajuste=ajuste)
    glb, js = carpeta / "escena.glb", carpeta / "escena_godot.json"
    R.renderizar(datos, {**s, "guardar_glb": str(glb), "sin_render": True, "densidad_pelo": DENSIDAD_PELO[perfil]}, carpeta / "sin_render.png", revelar=False)
    cam, cara, haz, zw = s["camara_mundo"], datos["eye_l_pos"], s["luz"]["haz"], s["pared_z"]

    def atras(x, y, z):
        k = (cam["dist"] - z) / cam["f"]
        return [cam["x"] + (x - cam["size"][0] / 2) * k, cam["y"] - (y - cam["size"][1] / 2) * k, z]

    s.update(energia=ENERGIA, cara=[float(v) for v in cara], haz_desde=atras(*haz["desde"], zw + haz["z"]), haz_hasta=atras(*haz["hasta"], zw),
             fondo_desde=atras(760, 30, zw + 7.0), fondo_hasta=atras(640, 180, zw))
    js.write_text(json.dumps(s, ensure_ascii=False), encoding="utf-8")
    return glb, js


def dibujar(glb: Path, js: Path, salida, *, perfil: str = "pc", exe: str | None = None, timeout: int = 900) -> dict:
    """Captura y mediciones. Sin pantalla usa xvfb; sin GPU, Vulkan por software (lavapipe): los tiempos son de esa máquina."""
    exe = exe or G.find()
    if not exe:
        raise RuntimeError("no encontré Godot 4 (poné KERNEL_GODOT con la ruta)")
    metodo = PERFILES[perfil]
    salida = Path(salida).resolve()
    salida.parent.mkdir(parents=True, exist_ok=True)
    s = json.loads(Path(js).read_text(encoding="utf-8"))
    w, h = s["size"]
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        proy = td / "proy"
        shutil.copytree(PROYECTO, proy)
        with open(proy / "project.godot", "a", encoding="utf-8") as f:
            f.write(f"\n[display]\nwindow/size/viewport_width={w * 2}\nwindow/size/viewport_height={h * 2}\n")
        med = td / "medidas.json"
        cmd = [exe, "--rendering-method", metodo, "--rendering-driver", "opengl3" if metodo == "gl_compatibility" else "vulkan", "--path", str(proy),
               "--write-movie", str(td / "f.png"), "--fixed-fps", "30", "--quit-after", "10", "--", str(Path(glb).resolve()), str(Path(js).resolve()), str(med)]
        env = dict(os.environ)
        if not env.get("DISPLAY") and shutil.which("xvfb-run"):
            cmd = ["xvfb-run", "-a", "-s", f"-screen 0 {max(1280, w * 2)}x{max(720, h * 2)}x24", *cmd]
        lvp = Path("/usr/share/vulkan/icd.d/lvp_icd.json")
        if lvp.exists() and not Path("/dev/dri").exists():
            env["VK_ICD_FILENAMES"] = str(lvp)
        t0 = time.time()
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=env)
        cuadros = sorted(td.glob("f*.png"))
        errores = [ln for ln in (r.stdout + r.stderr).splitlines() if "SCRIPT ERROR" in ln or "Parse Error" in ln]
        if not cuadros or errores or not med.exists():
            raise RuntimeError("Godot no dibujó la escena:\n" + "\n".join((errores or (r.stdout + r.stderr).splitlines())[-20:]))
        info = json.loads(med.read_text(encoding="utf-8"))
        info["segundos_10_cuadros"] = round(time.time() - t0, 2)
        with Image.open(cuadros[-1]) as im:
            out = R.graduar(im.convert("RGB").resize((w, h), Image.LANCZOS), s.get("grado"))
        out.save(salida)
    return info
