"""Contornos y líneas: ¿hay delineado?, grosor relativo, color de tinta, variación de presión, dureza de borde."""
from __future__ import annotations

import numpy as np
from scipy import ndimage as ndi

from . import color
from .imageio import fit_side, resize_mask


N_SECTORS = 24


def _find_outline(L, lab, m, dt_in, edge, size):
    """Detecta tinta de contorno mirando el PERFIL DE LUMINOSIDAD EN PROFUNDIDAD (distancia al borde hacia adentro) por sectores del contorno.
    Un contorno dibujado deja un escalón nítido: franja oscura y pareja de grosor t y, a continuación, el interior más claro. Lo que
    NO es contorno no tiene ese escalón: el sombreado del borde (rampa suave), un pelo o unas botas oscuras (sin escalón dentro del alcance
    o solo en un sector). Se exige el escalón en una fracción grande del perímetro. -> (máscara de tinta, cobertura, grosor relativo,
    variación de grosor, color, croma)"""
    h, w = m.shape
    depth_max = max(8, int(round(0.15 * size)))
    ys, xs = np.nonzero(m & (dt_in < depth_max))
    if len(ys) < 32:
        return np.zeros_like(m), 0.0, None, None, None, None, None
    cy, cx = ndi.center_of_mass(m)
    sec = ((np.arctan2(ys - cy, xs - cx) + np.pi) / (2 * np.pi) * N_SECTORS).astype(int) % N_SECTORS
    dep = np.clip((dt_in[ys, xs] - 0.5).astype(int), 0, depth_max - 1)          # la EDT vale ≥ 1 dentro de la máscara: el píxel más externo es la profundidad 0
    Lv = L[ys, xs]
    ink = np.zeros_like(m)
    present_w = total_w = 0.0
    ts, levels = [], []
    ey, ex = np.nonzero(edge)
    ew = np.bincount(((np.arctan2(ey - cy, ex - cx) + np.pi) / (2 * np.pi) * N_SECTORS).astype(int) % N_SECTORS, minlength=N_SECTORS)   # largo de contorno por sector
    for k in range(N_SECTORS):
        sel = sec == k
        if ew[k] < 3 or sel.sum() < 12:
            continue
        cnt = np.bincount(dep[sel], minlength=depth_max)
        sm = np.bincount(dep[sel], weights=Lv[sel], minlength=depth_max)
        P = np.where(cnt >= 2, sm / np.maximum(cnt, 1), np.nan)
        total_w += ew[k]
        best = None
        for t in range(1, depth_max - 3):
            if np.isnan(P[: t + 3]).any():
                break
            inkL, innerL = float(P[:t].mean()), float(P[t:t + 3].mean())
            jump = innerL - inkL
            if jump < 0.12 or float(P[:t].std()) > 0.07:
                continue
            step = float(P[t + 1] - P[t - 1])                         # cuánto del salto ocurre justo en el borde de la franja
            if step < 0.7 * jump:
                continue
            if best is None or jump > best[0]:
                best = (jump, t, inkL)
        if best is not None:
            present_w += ew[k]
            ts.append(best[1])
            levels.append(best[2])
            sel_px = sel & (dep < best[1])
            ink[ys[sel_px], xs[sel_px]] = True
    if total_w == 0:
        return ink, 0.0, None, None, None, None, None
    cov = float(present_w / total_w)
    thickness = float(np.median(ts) / size) if ts else None
    var = float(np.std(ts) / (np.mean(ts) + 1e-6)) if ts else None
    ink_color = chroma = None
    if ink.sum() > 12:
        c = lab[ink].mean(0)
        ink_color = color.rgb_to_hex(color.oklab_to_rgb(c))
        chroma = float(np.hypot(c[1], c[2]))
    level_std = float(np.std(levels)) if len(levels) >= 2 else None
    return ink, cov, thickness, var, ink_color, chroma, level_std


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
    dt_in = ndi.distance_transform_edt(m)
    band_w = max(3, int(round(0.07 * size)))
    deep = m & (dt_in > band_w * 1.5)
    edge = m & ~ndi.binary_erosion(m)
    ink, covered, thickness, var, ink_color, chroma, level_std = _find_outline(L, lab, m, dt_in, edge, size)
    ink_l = ndi.label(ink)[0]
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
    # «delineado» = escalón de tinta en una buena parte del perímetro Y esa tinta es parecida en todo el contorno (mismo nivel de luminosidad
    # y grosor parejo): una prenda oscura o el pelo no cumplen lo segundo. Umbrales medidos en B0 (ver docs/B0_REPORT.md), no teóricos.
    outlined = bool(covered >= 0.35 and (level_std is None or level_std <= 0.06) and (var is None or var <= 0.40))
    return {
        "available": True, "kind": "measured",
        "outlined": bool(outlined), "outline_coverage": covered,
        "outline_thickness_rel": thickness, "thickness_variation": var,
        "ink_color": ink_color, "ink_chroma": chroma, "ink_level_std": level_std,
        "colored_outline": bool(outlined and chroma is not None and chroma > 0.03),
        "inner_line_density": inner_lines, "edge_hardness": hard,
        "ink_components": int(ink_l.max()),
    }
