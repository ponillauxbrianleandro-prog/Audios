"""El «3D» con luz física (Blender Cycles) y la corrección de texturas «de memoria»: se renderiza, se compara con EL DIBUJO del alumno y se corrige el
color de cada texel hasta que la luz no cambie lo que se ve desde la cámara de la referencia. La referencia nunca entra."""
from __future__ import annotations

import copy
import json
import math
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

from ...core.errors import UserError
from ...pro3d import blender
from . import raster as R

GUION = Path(__file__).with_name("pbr.bpy")
RUGOSIDAD = {"sombrero": 0.75, "casco": 0.35, "calzado": 0.55, "cinturon": 0.55, "bolso": 0.6, "accesorio": 0.4, "objeto": 0.4, "cara": 0.6,
             "mano": 0.6, "pelo": 0.55}
METALES = {"casco": 0.6, "objeto": 0.4}


def luz_estimada(luz_ojos: dict | None, *, sombras: bool = False) -> dict:
    """Dirección hacia la luz a partir del sombreado observado (0° = derecha, 90° = arriba), siempre algo de frente."""
    d = (-0.45, 0.65, 0.9)
    if luz_ojos and luz_ojos.get("available") and luz_ojos.get("azimuth_coherence", 0) > 0.12:
        az = math.radians(float(luz_ojos["azimuth_deg"]))
        d = (0.8 * math.cos(az), 0.8 * math.sin(az), 0.9)
    # sin sombras propias duras: las que el personaje tenía ya están en sus colores (y una sombra nueva movería la silueta que se ve)
    return {"direccion": [float(v) for v in d], "sol": 2.2, "ambiente": 0.55, "color": [1.0, 0.97, 0.93], "sombras": sombras, "angulo": 40.0,
            "oclusion_corta": 0.1}                                   # la oclusión solo en el contacto: en la referencia no hay recovecos negros


def _lin(c):
    c = c / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def _srgb(x):
    x = np.clip(x, 0.0, 1.0)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * x ** (1 / 2.4) - 0.055) * 255.0


def renderizar(mallas: list, camaras: list, luz: dict, carpeta: Path, *, muestras: int = 48, exe: str | None = None, cuadros: list | None = None) -> list:
    """Una imagen por cámara. Con `cuadros` (una lista de mallas por cámara, con la misma topología) anima: la cámara k ve las mallas del cuadro k."""
    exe = exe or blender.find()
    if not exe:
        raise UserError(blender.MISSING)
    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    datos, meta = {}, []
    for i, m in enumerate(mallas):
        datos[f"V{i}"], datos[f"F{i}"], datos[f"UV{i}"] = m.V, m.F, m.UV
        if cuadros and any(c[i].V.shape != m.V.shape or not np.array_equal(c[i].V, m.V) for c in cuadros):
            for k, c in enumerate(cuadros):
                datos[f"V{i}_c{k}"] = c[i].V
        Image.fromarray(m.tex, "RGBA").save(carpeta / f"tex_{i}.png")            # con la transparencia (el anillo prestado)
        clase = m.extra.get("clase", "")
        meta.append({"nombre": m.nombre, "clase": clase, "rugosidad": RUGOSIDAD.get(clase, 0.85), "metal": METALES.get(clase, 0.0)})
    np.savez(carpeta / "escena.npz", **datos)
    cams = [c.a_dict() for c in camaras]
    (carpeta / "meta.json").write_text(json.dumps({"mallas": meta, "camaras": cams, "luz": luz, "muestras": muestras}), encoding="utf-8")
    r = subprocess.run([exe, "--background", "--factory-startup", "--python-exit-code", "1", "--python", str(GUION), "--", str(carpeta)],
                       capture_output=True, text=True, timeout=3600)
    if r.returncode != 0:
        errores = [x for x in (r.stdout + r.stderr).splitlines() if "Error" in x or "error" in x]
        raise UserError("Blender no pudo renderizar: " + " | ".join(errores[-4:])[:600])
    out = []
    for k in range(len(cams)):
        with Image.open(carpeta / f"render_{k}.png") as im:
            out.append(np.asarray(im.convert("RGB")))
    return out


def corregir_texturas(mallas: list, cam: R.Camara, objetivo: np.ndarray, render: np.ndarray, *, ss: int = 3, originales: list | None = None) -> list:
    """Cada texel visible desde la cámara se multiplica por lo que le falta (en luz lineal) para verse como en el dibujo.
    Acotado respecto de la textura original (0,4× a 2,5×): una cara casi de canto no se quema por más vueltas que pasen."""
    _, b = R.dibujar(mallas, cam, ss=ss, buffers=True)
    pieza, uv = b["pieza"], b["uv"]
    ratio = np.clip((_lin(objetivo.astype(np.float64)) + 0.002) / (_lin(render.astype(np.float64)) + 0.002), 0.33, 3.0)
    out = []
    for i, m in enumerate(mallas):
        if m.extra.get("clase") == "fondo":
            out.append(m)
            continue
        sel = pieza == i
        if not sel.any():
            out.append(m)
            continue
        h, w = m.tex.shape[:2]
        x = np.clip(uv[sel][:, 0] * w - 0.5, 0, w - 1.001)
        y = np.clip(uv[sel][:, 1] * h - 0.5, 0, h - 1.001)
        x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
        acum, peso = np.zeros((h, w, 3)), np.zeros((h, w))
        for dy in (0, 1):
            for dx in (0, 1):
                wx = (x - x0) if dx else (1 - (x - x0))
                wy = (y - y0) if dy else (1 - (y - y0))
                p = wx * wy
                np.add.at(acum, (y0 + dy, x0 + dx), ratio[sel] * p[:, None])
                np.add.at(peso, (y0 + dy, x0 + dx), p)
        tocado = peso > 0.05
        k = np.ones((h, w, 3))
        k[tocado] = acum[tocado] / peso[tocado][:, None]
        # lo que no se ve (espalda, costados) se corrige con el promedio de la pieza: la misma luz, sin rasgos
        k[~tocado] = np.median(k[tocado], axis=0) if tocado.any() else 1.0
        lineal = _lin(m.tex[..., :3].astype(np.float64)) * k
        if originales is not None:
            base = _lin(originales[i].tex[..., :3].astype(np.float64))
            lineal = np.clip(lineal, base * 0.4, base * 2.5 + 0.02)
        rgb = _srgb(lineal)
        tex = m.tex.copy()
        tex[..., :3] = np.clip(np.rint(rgb), 0, 255).astype(np.uint8)
        out.append(R.Malla(m.V, m.F, m.UV, tex, m.nombre, m.extra))
    return out


def afinar_3d(escena, objetivo: np.ndarray, luz: dict, carpeta: Path, *, vueltas: int = 9, muestras: int = 128, aviso=None) -> dict:
    """-> {"mallas": con albedo corregido, "render": vista de la referencia, "error": por vuelta}."""
    mallas = [copy.copy(m) for m in escena.mallas]
    errores, render = [], None
    for v in range(vueltas):
        render = renderizar(mallas, [escena.cam], luz, Path(carpeta) / f"vuelta_{v}", muestras=muestras)[0]
        err = float(np.abs(render.astype(float) - objetivo.astype(float)).mean())
        errores.append(round(err, 3))
        if aviso:
            aviso(f"luz física: vuelta {v + 1}, diferencia media {err:.2f}")
        estancada = v >= 3 and errores[-2] - err < 0.03                 # ya no mejora (un color por región a 2,0005 es falla)
        if v == vueltas - 1 or err < 0.5 or estancada:
            break
        mallas = corregir_texturas(mallas, escena.cam, objetivo, render, originales=escena.mallas)
    return {"mallas": mallas, "render": render, "error": errores, "luz": luz}
