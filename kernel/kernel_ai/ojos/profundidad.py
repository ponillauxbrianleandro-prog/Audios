"""Qué está adelante y qué atrás (Depth Anything V2 Small). La salida es profundidad RELATIVA e inversa: más grande = más cerca."""
from __future__ import annotations

import numpy as np

from . import sesion as S


def estimar(rgb, *, lado: int = 518) -> np.ndarray:
    img = S.u8(rgb)
    h, w = img.shape[:2]
    k = lado / max(h, w)
    nh = max(14, int(round(h * k / 14.0)) * 14)
    nw = max(14, int(round(w * k / 14.0)) * 14)
    x = (S.redimensionar(img, nw, nh).astype(np.float32) / 255.0 - S.IMAGENET_MEDIA) / S.IMAGENET_DESVIO
    x = np.ascontiguousarray(x.transpose(2, 0, 1))[None].astype(np.float32)
    ses = S.sesion("profundidad", "depth_anything_v2_small.onnx")
    d = ses.run(None, {"pixel_values": x})[0][0]
    import cv2
    d = cv2.resize(d, (w, h), interpolation=cv2.INTER_LINEAR).astype(np.float32)
    lo, hi = float(np.percentile(d, 0.5)), float(np.percentile(d, 99.5))
    return np.clip((d - lo) / max(hi - lo, 1e-6), 0, 1)
