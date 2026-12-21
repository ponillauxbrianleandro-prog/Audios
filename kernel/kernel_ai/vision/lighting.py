"""Estimación de iluminación a partir de UNA imagen. Es una estimación (no hay geometría conocida): se informa como tal.
Mide: dirección azimutal dominante de la luz, contraste luz/sombra, suavidad, número de bandas tonales (cel-shading),
desplazamiento de tono en sombras y luz de borde (rim)."""
from __future__ import annotations

import numpy as np
from scipy import ndimage as ndi

from . import color
from .imageio import fit_side


def estimate(rgb, mask=None):
    img = fit_side(rgb, 256)
    L = color.rgb_to_oklab(img)[..., 0]
    h, w = L.shape
    if mask is None:
        m = np.ones((h, w), bool)
    else:
        mm = np.asarray(mask, np.float32)
        if mm.shape != (h, w):
            from .imageio import resize_mask
            mm = resize_mask(mm, (w, h))
        m = mm > 0.5
    if m.sum() < 64:
        return {"available": False, "reason": "máscara vacía"}
    lab = color.rgb_to_oklab(img)
    inner = ndi.binary_erosion(m, iterations=max(2, int(0.02 * min(h, w))))
    if inner.sum() < 64:
        inner = m
    Ls = ndi.gaussian_filter(L, 2.0)
    gy, gx = np.gradient(Ls)
    mag = np.hypot(gx, gy)
    # Solo gradientes suaves interiores (los bordes duros son contornos, no sombreado)
    soft = inner & (mag < np.percentile(mag[inner], 85))
    if soft.sum() < 32:
        soft = inner
    wgt = mag[soft]
    vx, vy = (gx[soft] * 1.0), (gy[soft] * 1.0)
    # la luz viene del lado claro: dirección del gradiente ascendente de luminancia
    sx, sy = float(vx.sum()), float(vy.sum())
    n = float(np.hypot(sx, sy) + 1e-9)
    coherence = float(n / (np.abs(vx) + np.abs(vy)).sum()) if wgt.sum() > 0 else 0.0
    az = float(np.degrees(np.arctan2(-sy, sx)) % 360)   # 0° = luz desde la derecha, 90° = desde arriba (y de imagen invertido)
    Lm = L[inner]
    lo, hi = np.percentile(Lm, [5, 95])
    # bandas tonales: picos del histograma de L en el interior
    hist, edges = np.histogram(Lm, bins=48, range=(0, 1))
    hs = ndi.gaussian_filter1d(hist.astype(np.float32), 0.8)
    peaks = [i for i in range(1, len(hs) - 1) if hs[i] > hs[i - 1] and hs[i] >= hs[i + 1] and hs[i] > 0.05 * hs.max()]
    # cuánto del interior es "plano" (gradiente casi nulo): cel-shading y vectoriales tienen mucho
    flat_frac = float((mag[inner] < 0.004).mean())
    # tono de sombras vs luces
    dark = inner & (L < np.percentile(Lm, 25))
    light = inner & (L > np.percentile(Lm, 75))
    shift = None
    if dark.sum() > 16 and light.sum() > 16:
        ld = color.to_oklch(lab[dark].mean(0)); ll = color.to_oklch(lab[light].mean(0))
        if ld[1] > 0.02 and ll[1] > 0.02:
            shift = float(((ld[2] - ll[2] + 180) % 360) - 180)
    # luz de borde: anillo exterior del objeto más claro que su interior inmediato
    ring = m & ~ndi.binary_erosion(m, iterations=max(2, int(0.025 * min(h, w))))
    rim = None
    if ring.sum() > 16:
        rim = float(L[ring].mean() - L[inner].mean())
    soft_idx = float(np.clip(1 - (np.percentile(mag[inner], 90) / (hi - lo + 1e-6)) * 8, 0, 1))
    style = ("cel/plano" if (len(peaks) <= 4 and flat_frac > 0.65) else "suave" if flat_frac < 0.35 else "mixto")
    return {
        "available": True, "kind": "estimated",
        "azimuth_deg": az, "azimuth_coherence": coherence,
        "direction": _direction_name(az) if coherence > 0.12 else "indeterminada",
        "contrast": float(hi - lo), "L_lit": float(hi), "L_shadow": float(lo),
        "softness": soft_idx, "tonal_bands": len(peaks), "flat_fraction": flat_frac, "shading_style": style,
        "shadow_hue_shift_deg": shift, "rim_light": rim,
    }


def _direction_name(az):
    names = ["derecha", "arriba-derecha", "arriba", "arriba-izquierda", "izquierda", "abajo-izquierda", "abajo", "abajo-derecha"]
    return names[int(((az + 22.5) % 360) // 45)]
