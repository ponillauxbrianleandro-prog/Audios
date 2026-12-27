"""Plano animado sobre la escena 3D: el personaje respira, gira la cabeza y parpadea; la cámara recorre un arco; la luz principal cambia.
Cada cuadro se renderiza aparte (se puede rehacer uno solo) y se revisa: nada salta, las manos siguen juntas y la identidad no cambia."""
from __future__ import annotations

import copy
import math
import shutil
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image

from ..character import hojas
from . import realista as R

PARPADOS = ("orbicularis03.L", "orbicularis03.R")


def _suave(t: float) -> float:
    return t * t * (3 - 2 * t)


def cuadro(escena: dict, t: float) -> tuple[dict, dict]:
    """t en 0..1 -> (escena de ese instante, pose añadida)."""
    s = copy.deepcopy(escena)
    s["orbita_grados"] = round(-14.0 + 34.0 * _suave(t), 4)
    luz = s["luz"]
    luz["principal"] = luz["principal"] * (1.0 - 0.45 * _suave(t))
    luz["contra"] = luz["contra"] * (1.0 + 0.9 * _suave(t))
    respira = math.sin(2 * math.pi * 1.5 * t)
    giro = math.sin(math.pi * _suave(t))
    pose = {"spine01": [0.012 * respira, 0.0, 0.0], "clavicle.L": [0.0, 0.0, 0.01 * respira], "clavicle.R": [0.0, 0.0, -0.01 * respira],
            "neck01": [0.02 * giro, 0.10 * giro, 0.0], "head": [0.04 * giro, 0.22 * giro, 0.02 * giro]}
    cierre = max(0.0, 1.0 - abs(t - 0.62) / 0.06)                       # parpadeo
    base = s.get("expresion") or {}
    for k in PARPADOS:
        v = np.asarray(base.get(k, (0.0, 0.0, 0.0)), float)
        base[k] = (v + np.array([0.38 * cierre, 0.0, 0.0])).tolist()
    s["expresion"] = base
    return s, pose


def renderizar_plano(escena: dict, carpeta, *, cuadros: int = 48, fps: int = 12, muestras: int = 24, escala: float = 1.0, ajuste: dict | None = None, aviso=None) -> dict:
    """-> {cuadros: [rutas], video: ruta | None, revision: {...}}. El video pide ffmpeg."""
    carpeta = Path(carpeta)
    (carpeta / "cuadros").mkdir(parents=True, exist_ok=True)
    ajuste = ajuste or R.preparar(escena)[2]
    rutas, manos = [], []
    for i in range(cuadros):
        s, pose = cuadro(escena, i / max(1, cuadros - 1))
        datos, s2, _ = R.preparar(s, ajuste=ajuste, pose_extra=pose)
        s2["muestras"], s2["escala"] = muestras, escala
        rutas.append(R.renderizar(datos, s2, carpeta / "cuadros" / f"{i:04d}.png"))
        manos.append(float(np.linalg.norm(datos["muneca_l"] - datos["muneca_r"])))
        if aviso:
            aviso(i + 1, cuadros)
    video = None
    if shutil.which("ffmpeg"):
        video = carpeta / "plano.mp4"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "image2", "-framerate", str(fps), "-i", str(carpeta / "cuadros" / "%04d.png"),
                        "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2:out_color_matrix=bt709,format=yuv420p", "-c:v", "libx264", "-crf", "18",
                        "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", str(video)], check=True)
    paso = max(1, len(rutas) // 12)
    muestra = []
    for f in rutas[::paso]:
        with Image.open(f) as im:
            muestra.append(im.convert("RGB"))
    hojas.exportar(muestra, carpeta, "plano")
    return {"cuadros": rutas, "video": video, "revision": revisar(rutas, manos)}


def revisar(rutas: list, manos: list) -> dict:
    """Cuadros vacíos o repetidos, saltos entre cuadros seguidos y manos que se separan."""
    previos, difs, vacios = None, [], []
    for i, f in enumerate(rutas):
        with Image.open(f) as im:
            a = np.asarray(im.convert("RGB").resize((im.width // 4, im.height // 4)), np.float32)
        if a.std() < 5:
            vacios.append(i)
        if previos is not None:
            difs.append(float(np.abs(a - previos).mean()))
        previos = a
    mediana = float(np.median(difs)) if difs else 0.0
    return {"cuadros": len(rutas), "vacios": vacios, "repetidos": [i + 1 for i, d in enumerate(difs) if d < 1e-3],
            "saltos": [i + 1 for i, d in enumerate(difs) if d > max(4.0, 3.5 * mediana)],
            "cambio_medio": round(mediana, 3), "variacion_manos_dm": round(float(np.ptp(manos)) if manos else 0.0, 4)}
