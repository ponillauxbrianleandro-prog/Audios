"""Entradas y salidas de las dos redes incluidas. U²-Netp: dónde está el protagonista. MoveNet: puntos del cuerpo (ojos, hombros, codos…).
Las dos solo MIDEN; ninguna genera ni modifica imágenes."""
from __future__ import annotations

import numpy as np
from PIL import Image

from . import onnxlite

_MEAN = np.array([0.485, 0.456, 0.406], np.float32)
_STD = np.array([0.229, 0.224, 0.225], np.float32)
COCO17 = ("nose", "eye_l", "eye_r", "ear_l", "ear_r", "shoulder_l", "shoulder_r", "elbow_l", "elbow_r", "wrist_l", "wrist_r",
          "hip_l", "hip_r", "knee_l", "knee_r", "ankle_l", "ankle_r")          # l/r = izquierda/derecha DE LA PERSONA


def saliency_u2net(rgb: np.ndarray, size: int = 320, check=None) -> np.ndarray | None:
    """rgb float32 HxWx3 [0,1] -> mapa [0,1] HxW de «protagonista», o None si el modelo no está."""
    if not onnxlite.available("u2netp"):
        return None
    h, w = rgb.shape[:2]
    im = Image.fromarray((np.clip(rgb, 0, 1) * 255 + 0.5).astype(np.uint8)).resize((size, size), Image.LANCZOS)
    x = np.asarray(im, np.float32)
    x = x / max(float(x.max()), 1e-6)
    x = (x - _MEAN) / _STD
    m = onnxlite.load("u2netp")
    out = m.run({m.inputs[0]: np.transpose(x, (2, 0, 1))[None].astype(np.float32)}, check)[m.outputs[0]][0, 0]
    lo, hi = float(out.min()), float(out.max())
    # un mapa casi plano (nada destaca) no se estira: estirarlo inventaría un protagonista en un paisaje
    if hi - lo > 0.35:
        out = (out - lo) / (hi - lo)
    return np.asarray(Image.fromarray(np.clip(out, 0, 1).astype(np.float32)).resize((w, h), Image.BILINEAR), np.float32)


def movenet(rgb: np.ndarray, box: tuple[int, int, int, int] | None = None, check=None) -> dict | None:
    """Puntos del cuerpo dentro de `box` (x0, y0, x1, y1 en píxeles) -> {nombre: (x, y, confianza)} en píxeles de `rgb`, o None."""
    if not onnxlite.available("movenet_lightning"):
        return None
    h, w = rgb.shape[:2]
    x0, y0, x1, y1 = box or (0, 0, w, h)
    side = max(x1 - x0, y1 - y0) * 1.1
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    ox, oy = cx - side / 2, cy - side / 2
    im = Image.fromarray((np.clip(rgb, 0, 1) * 255 + 0.5).astype(np.uint8))
    # recorte cuadrado con relleno gris fuera de la imagen (lo que espera el modelo)
    sq = im.transform((192, 192), Image.AFFINE, (side / 192, 0, ox, 0, side / 192, oy), resample=Image.BILINEAR, fillcolor=(128, 128, 128))
    m = onnxlite.load("movenet_lightning")
    out = m.run({m.inputs[0]: np.asarray(sq, np.int32)[None]}, check)[m.outputs[0]][0, 0]
    return {name: (float(ox + out[i, 1] * side), float(oy + out[i, 0] * side), float(out[i, 2])) for i, name in enumerate(COCO17)}
