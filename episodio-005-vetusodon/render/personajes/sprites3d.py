#!/usr/bin/env python3
"""Sprites de la mascota 3D ya renderizados (assets/mascota3d/manifest.json + PNG RGBA) para componer el gag y los cameos.

  S3D.disponible(tag)                      ¿hay secuencia renderizada de ese gag/cameo?
  S3D.capa(tag, t, px_por_m)               → (rgba float32 premultiplicado HxWx4, ax, ay)  sprite ya escalado y su punto de apoyo en el suelo, o None
La vista se fija en `mascota_mapa.pose3d` (cámara a 3,1 m, focal 70 mm: 1,594 m de ancho de cuadro). El cuadro más cercano en el tiempo; 30 fps.
"""
import json
from pathlib import Path

import cv2
import numpy as np

AQUI = Path(__file__).resolve().parent
CARPETA = AQUI.parent.parent / "assets" / "mascota_proc"          # v3: mascota dibujada por código (pintura/mascota_proc.py); la de Cycles queda en assets/mascota3d
ANCHO_VISTA_M = 3.1 * 36.0 / 70.0
_MAN = None
_IMG = {}


def _man():
    global _MAN
    if _MAN is None:
        f = CARPETA / "manifest.json"
        _MAN = json.loads(f.read_text()) if f.exists() else {"tags": {}}
    return _MAN


def disponible(tag):
    return tag in _man()["tags"]


def capa(tag, t, px_por_m):
    M = _man()
    d = M["tags"].get(tag)
    if d is None:
        return None
    n = len(d["frames"])
    k = int(round(t * M["fps"] / d["paso"]))
    k = min(max(k, 0), n - 1)
    fr = d["frames"][k]
    if fr["png"] is None:
        return None
    key = (tag, k)
    if key not in _IMG:
        if len(_IMG) > 80:
            _IMG.clear()
        im = cv2.imread(str(CARPETA / fr["png"]), cv2.IMREAD_UNCHANGED)
        im = cv2.cvtColor(im, cv2.COLOR_BGRA2RGBA).astype(np.float32) / 255.0
        _IMG[key] = im
    im = _IMG[key]
    esc = px_por_m / (M["px"] / ANCHO_VISTA_M)
    a = im[..., 3:4]
    pre = np.concatenate([im[..., :3] * a, a], -1)                           # premultiplicar antes de escalar (sin halos)
    pre = cv2.resize(pre, None, fx=esc, fy=esc, interpolation=cv2.INTER_AREA if esc < 1 else cv2.INTER_CUBIC)
    return pre, fr["ax"] * esc, fr["ay"] * esc
