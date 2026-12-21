"""Contornos y líneas: ¿hay delineado?, grosor relativo, color de tinta, variación de presión, dureza de borde."""
from __future__ import annotations

import numpy as np
from scipy import ndimage as ndi

from . import color
from .imageio import fit_side, resize_mask


def analyze(rgb, mask=None):
    img = fit_side(rgb, 320)
    lab = color.rgb_to_oklab(img)
    L = lab[..., 0]
    h, w = L.shape
    if mask is None:
        m = np.ones((h, w), bool)
        m[:2], m[-2:], m[:, :2], m[:, -2:] = False, False, False, False
    else:
        mm = np.asarray(mask, np.float32)
        m = (resize_mask(mm, (w, h)) if mm.shape != (h, w) else mm) > 0.5
    if m.sum() < 64:
        return {"available": False, "reason": "sin máscara de objeto"}
    size = float(np.sqrt(m.sum()))
    # Banda interior pegada al borde del objeto
    band_w = max(3, int(round(0.07 * size)))
    dt_in = ndi.distance_transform_edt(m)
    band = m & (dt_in <= band_w)
    deep = m & (dt_in > band_w * 1.5)
    ref_L = np.median(L[deep]) if deep.sum() > 32 else np.median(L[m])
    ink = band & (L < ref_L - 0.16)
    # el borde del objeto está «delineado» si una buena parte del perímetro tiene tinta pegada
    edge = m & ~ndi.binary_erosion(m)
    covered = float((ink & ndi.binary_dilation(edge, iterations=2)).sum() / max(1, edge.sum()))
    ink_l = ndi.label(ink)[0]
    thickness = None
    var = None
    if ink.sum() > 12:
        dt = ndi.distance_transform_edt(ink)
        loc = (dt == ndi.maximum_filter(dt, size=3)) & (dt > 0)
        t = 2 * dt[loc]
        if len(t):
            thickness = float(np.median(t) / size)
            var = float(np.std(t) / (np.mean(t) + 1e-6))
    # color de la tinta
    ink_color = None
    chroma = None
    if ink.sum() > 12:
        c = lab[ink].mean(0)
        ink_color = color.rgb_to_hex(color.oklab_to_rgb(c))
        chroma = float(np.hypot(c[1], c[2]))
    # líneas internas: top-hat negro (rasgos oscuros y finos)
    r = max(2, int(0.03 * size))
    th = ndi.grey_closing(L, size=(2 * r + 1, 2 * r + 1)) - L
    inner_lines = float(((th > 0.12) & deep).sum() / max(1, deep.sum()))
    # dureza del borde: ancho (px) del cambio de L perpendicular al contorno
    gy, gx = np.gradient(ndi.gaussian_filter(L, 0.6))
    mag = np.hypot(gx, gy)
    e = ndi.binary_dilation(edge, iterations=1)
    hard = None
    if e.sum() > 16:
        p = mag[e]
        hard = float(np.clip(np.percentile(p, 75) / 0.05, 0, 1))
    outlined = covered > 0.45
    return {
        "available": True, "kind": "measured",
        "outlined": bool(outlined), "outline_coverage": covered,
        "outline_thickness_rel": thickness, "thickness_variation": var,
        "ink_color": ink_color, "ink_chroma": chroma,
        "colored_outline": bool(outlined and chroma is not None and chroma > 0.03),
        "inner_line_density": inner_lines, "edge_hardness": hard,
        "ink_components": int(ink_l.max()),
    }
