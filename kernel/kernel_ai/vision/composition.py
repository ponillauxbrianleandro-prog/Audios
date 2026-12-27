"""Composición: dónde está el sujeto, equilibrio, espacio negativo, regla de tercios y mapa de valores."""
from __future__ import annotations

import numpy as np

from . import color
from .imageio import fit_side, resize_mask


def analyze(rgb, mask=None, subject=None):
    img = fit_side(rgb, 256)
    L = color.rgb_to_oklab(img)[..., 0]
    h, w = L.shape
    out = {"available": True, "kind": "measured", "aspect": float(w / h)}
    if mask is not None:
        mm = np.asarray(mask, np.float32)
        m = (resize_mask(mm, (w, h)) if mm.shape != (h, w) else mm) > 0.5
        if m.sum() > 16:
            ys, xs = np.nonzero(m)
            cx, cy = xs.mean() / w, ys.mean() / h
            out["subject_centroid"] = [float(cx), float(cy)]
            out["subject_scale"] = float(np.sqrt(m.mean()))
            out["negative_space"] = float(1 - m.mean())
            powers = [(1 / 3, 1 / 3), (2 / 3, 1 / 3), (1 / 3, 2 / 3), (2 / 3, 2 / 3)]
            out["thirds_distance"] = float(min(np.hypot(cx - px, cy - py) for px, py in powers))
            out["centered"] = bool(np.hypot(cx - 0.5, cy - 0.5) < 0.08)
    gx = (np.arange(w) + 0.5) / w
    gy = (np.arange(h) + 0.5) / h
    mass = (1 - L) + 1e-3                                   # el «peso visual» crece con lo oscuro
    out["visual_balance"] = [float((mass.sum(0) * gx).sum() / mass.sum()), float((mass.sum(1) * gy).sum() / mass.sum())]
    cells = [[float(L[i * h // 3:(i + 1) * h // 3, j * w // 3:(j + 1) * w // 3].mean()) for j in range(3)] for i in range(3)]
    out["value_map_3x3"] = cells
    gyv, gxv = np.gradient(L)
    rows = np.abs(gyv).sum(1)
    r = int(rows.argmax())
    out["horizon"] = {"row": float(r / h), "strength": float(rows.max() / (rows.mean() + 1e-9))} if rows.max() > 6 * rows.mean() else None
    return out
