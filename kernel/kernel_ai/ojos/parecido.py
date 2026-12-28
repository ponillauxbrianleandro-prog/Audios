"""Parecido visual entre imágenes o partes (DINOv2 small). Es una señal más, nunca prueba de identidad por sí sola."""
from __future__ import annotations

import numpy as np

from . import sesion as S


def descriptor(rgb, *, lado: int = 224) -> dict:
    img = S.u8(rgb)
    h, w = img.shape[:2]
    k = lado / max(h, w)
    nh = max(14, int(round(h * k / 14.0)) * 14)
    nw = max(14, int(round(w * k / 14.0)) * 14)
    lienzo = np.full((lado, lado, 3), 0, np.uint8)
    y0, x0 = (lado - min(nh, lado)) // 2, (lado - min(nw, lado)) // 2
    chica = S.redimensionar(img, min(nw, lado), min(nh, lado))
    lienzo[y0:y0 + chica.shape[0], x0:x0 + chica.shape[1]] = chica
    x = (lienzo.astype(np.float32) / 255.0 - S.IMAGENET_MEDIA) / S.IMAGENET_DESVIO
    ses = S.sesion("parecido", "dinov2_small_q.onnx")
    out = ses.run(None, {"pixel_values": np.ascontiguousarray(x.transpose(2, 0, 1))[None].astype(np.float32)})[0][0]
    cls, parches = out[0], out[1:]
    return {"global": cls / max(float(np.linalg.norm(cls)), 1e-9), "parches": parches / np.maximum(np.linalg.norm(parches, axis=1, keepdims=True), 1e-9)}


def similitud(a, b) -> float:
    """Coseno entre los descriptores globales (1 = misma apariencia)."""
    return float(np.dot(descriptor(a)["global"], descriptor(b)["global"]))
