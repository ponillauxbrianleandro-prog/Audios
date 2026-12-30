"""Hoja de sprites del personaje solo, con transparencia (documento 1, §6.7; documento 2, §2.2): una para todos los movimientos, recortada al cuerpo, con la
duración de cada dibujo (los dibujos sostenidos del anime no se repiten en la hoja). El píxel art se guarda a su tamaño, sin suavizar."""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from PIL import Image

from ..academia.tresde import raster as R


def recortar(mallas: list, cam, img: np.ndarray, *, ss: int = 3) -> np.ndarray:
    """El personaje de `img` en RGBA: la transparencia sale de dibujarlo sobre negro y sobre blanco; en los bordes el color es el suyo, no el del fondo."""
    cuerpo = [m for m in mallas if "bi" in m.extra]
    negro = R.dibujar(cuerpo, cam, ss=ss, fondo=(0, 0, 0)).astype(np.float64)
    blanco = R.dibujar(cuerpo, cam, ss=ss, fondo=(255, 255, 255)).astype(np.float64)
    a = np.clip(1.0 - (blanco - negro).mean(-1) / 255.0, 0.0, 1.0)
    propio = negro / np.maximum(a, 1e-3)[..., None]
    rgb = np.where((a >= 0.98)[..., None], img[..., :3].astype(np.float64), propio)
    rgb = np.where((a > 0.004)[..., None], np.clip(rgb, 0, 255), 0)
    return np.concatenate([np.rint(rgb), np.rint(a * 255)[..., None]], -1).astype(np.uint8)


def _escalar(rgba: np.ndarray, factor: float) -> np.ndarray:
    """Reducir con el color premultiplicado (si no, el borde transparente mancha)."""
    h, w = rgba.shape[:2]
    tam = (max(1, int(round(w * factor))), max(1, int(round(h * factor))))
    x = rgba.astype(np.float64)
    x[..., :3] *= x[..., 3:] / 255.0
    y = np.stack([np.asarray(Image.fromarray(x[..., c].astype(np.float32), "F").resize(tam, Image.LANCZOS)) for c in range(4)], -1)
    a = np.clip(y[..., 3:], 0, 255)
    rgb = np.where(a > 0.5, y[..., :3] * 255.0 / np.maximum(a, 0.5), 0)
    return np.rint(np.concatenate([np.clip(rgb, 0, 255), a], -1)).astype(np.uint8)


def hoja(movimientos: dict, ruta, *, fps: float, escala: float = 1.0, pixel: bool = False) -> dict:
    """`movimientos`: {nombre: [(clave, rgba)]} en el orden de reproducción; misma clave = mismo dibujo (se sostiene).
    -> datos para Godot: {"archivo", "pixel", "silueta": [x, y, ancho, alto], "animaciones": {nombre: {"fps", "cuadros": [[x, y, w, h, duración]]}}}."""
    dibujos: dict = {}
    secuencias: dict = {}
    for mov, cuadros in movimientos.items():
        sec = []
        for clave, rgba in cuadros:
            k = (mov, clave)
            dibujos.setdefault(k, rgba)
            if sec and sec[-1][0] == k:
                sec[-1][1] += 1
            else:
                sec.append([k, 1])
        secuencias[mov] = sec
    if not dibujos:
        return {}
    if escala != 1.0 and not pixel:
        dibujos = {k: _escalar(v, escala) for k, v in dibujos.items()}
    union = np.zeros(next(iter(dibujos.values())).shape[:2], bool)
    for v in dibujos.values():
        union |= v[..., 3] > 2
    if not union.any():
        return {}
    ys, xs = np.nonzero(union)
    y0, y1 = max(0, ys.min() - 1), min(union.shape[0], ys.max() + 2)
    x0, x1 = max(0, xs.min() - 1), min(union.shape[1], xs.max() + 2)
    ancho, alto = x1 - x0, y1 - y0
    n = len(dibujos)
    columnas = max(1, int(math.ceil(math.sqrt(n * alto / ancho))))
    filas = int(math.ceil(n / columnas))
    lienzo = np.zeros((filas * (alto + 2), columnas * (ancho + 2), 4), np.uint8)
    lugar = {}
    for i, (k, v) in enumerate(dibujos.items()):
        x, y = (i % columnas) * (ancho + 2) + 1, (i // columnas) * (alto + 2) + 1
        lienzo[y:y + alto, x:x + ancho] = v[y0:y1, x0:x1]
        lugar[k] = [int(x), int(y), int(ancho), int(alto)]
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(lienzo, "RGBA").save(ruta)
    primero = next(iter(dibujos.values()))[y0:y1, x0:x1, 3] > 127
    fy, fx = np.nonzero(primero)
    silueta = [int(fx.min()), int(fy.min()), int(fx.max() - fx.min() + 1), int(fy.max() - fy.min() + 1)] if len(fy) else [0, 0, int(ancho), int(alto)]
    return {"archivo": ruta.name, "pixel": bool(pixel), "silueta": silueta,
            "animaciones": {mov: {"fps": float(fps), "cuadros": [lugar[k] + [float(d)] for k, d in sec]} for mov, sec in secuencias.items()}}
