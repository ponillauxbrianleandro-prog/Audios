"""Textura y «ADN de pincelada» medibles: orientación y coherencia (tensor de estructura), espectro de escalas (LoG),
grano, planitud, dureza de bordes y tamaño/forma de regiones de color."""
from __future__ import annotations

import numpy as np
from scipy import ndimage as ndi

from . import color
from .imageio import fit_side, resize_mask

N_BINS = 18


def _prep(rgb, mask, side=320):
    img = fit_side(rgb, side)
    L = color.rgb_to_oklab(img)[..., 0]
    h, w = L.shape
    if mask is None:
        m = np.ones((h, w), bool)
    else:
        mm = np.asarray(mask, np.float32)
        m = (resize_mask(mm, (w, h)) if mm.shape != (h, w) else mm) > 0.5
        if m.sum() < 64:
            m = np.ones((h, w), bool)
    return img, L, m


def orientation_field(L, sigma_grad=1.0, sigma_int=4.0):
    Ls = ndi.gaussian_filter(L, sigma_grad)
    gy, gx = np.gradient(Ls)
    jxx = ndi.gaussian_filter(gx * gx, sigma_int)
    jyy = ndi.gaussian_filter(gy * gy, sigma_int)
    jxy = ndi.gaussian_filter(gx * gy, sigma_int)
    theta = 0.5 * np.arctan2(2 * jxy, jxx - jyy)          # orientación del gradiente
    tr = jxx + jyy
    det = np.sqrt((jxx - jyy) ** 2 + 4 * jxy ** 2)
    coh = np.where(tr > 1e-9, det / (tr + 1e-12), 0.0)
    return theta, coh, np.sqrt(np.maximum(tr, 0))


def analyze(rgb, mask=None, side=320):
    img, L, m = _prep(rgb, mask, side)
    h, w = L.shape
    inner = ndi.binary_erosion(m, iterations=2) if m.sum() > 200 else m
    theta, coh, energy = orientation_field(L)
    stroke_dir = (theta + np.pi / 2)                       # la pincelada va perpendicular al gradiente
    wts = (coh * energy)[inner]
    hist, _ = np.histogram(np.degrees(stroke_dir[inner]) % 180, bins=N_BINS, range=(0, 180), weights=wts)
    hist = hist / (hist.sum() + 1e-12)
    ent = float(-(hist * np.log(hist + 1e-12)).sum() / np.log(N_BINS))
    ang = np.radians(np.arange(N_BINS) * (180 / N_BINS) + 90 / N_BINS) * 2
    R = float(np.hypot((hist * np.cos(ang)).sum(), (hist * np.sin(ang)).sum()))
    dom = float((np.degrees(np.arctan2((hist * np.sin(ang)).sum(), (hist * np.cos(ang)).sum())) / 2) % 180)
    # espectro de escalas (LoG normalizado)
    sigmas = [1.0, 2.0, 4.0, 8.0, 16.0]
    en = []
    for s in sigmas:
        log = ndi.gaussian_laplace(L, s) * s * s
        en.append(float(np.abs(log[inner]).mean()))
    en = np.array(en)
    spec = en / (en.sum() + 1e-12)
    # grano: ruido de alta frecuencia en zonas planas
    hp = L - ndi.gaussian_filter(L, 1.5)
    gy, gx = np.gradient(ndi.gaussian_filter(L, 1.0))
    mag = np.hypot(gx, gy)
    flat = inner & (mag <= np.percentile(mag[inner], 40))          # «≤»: en imágenes perfectamente planas el percentil es 0 y «<» no elegía nada (grano None)
    grain = float(hp[flat].std()) if flat.sum() > 50 else None
    flat_fraction = float((mag[inner] < 0.004).mean())
    # dureza de bordes: razón entre percentiles de gradiente
    p90, p99 = np.percentile(mag[inner], [90, 99.5])
    hardness = float(np.clip(p99 / 0.12, 0, 1))
    # regiones de color: cuantiza L y rotula componentes (aprox. de «pinceladas/regiones»)
    reg = _regions(img, inner)
    return {
        "available": True, "kind": "measured",
        "stroke_orientation_hist": [float(x) for x in hist], "orientation_entropy": ent,
        "orientation_coherence": R, "dominant_stroke_deg": dom,
        "scale_spectrum": {str(s): float(v) for s, v in zip(sigmas, spec)}, "dominant_scale_px": float(sigmas[int(np.argmax(spec))]),
        "grain": grain, "flat_fraction": flat_fraction, "edge_hardness": hardness,
        "mean_edge_energy": float(mag[inner].mean()),
        "regions": reg, "analysis_size": [w, h],
    }


def _regions(img, inner, levels=10):
    lab = color.rgb_to_oklab(img)
    # cuantización gruesa en OKLab -> componentes conexas
    q = np.floor(lab[..., 0] * levels) * 1000 + np.floor((lab[..., 1] + 0.4) * 12) * 30 + np.floor((lab[..., 2] + 0.4) * 12)
    ids = np.unique(q[inner])
    if len(ids) > 400:
        return {"n_regions": None}
    widths, lengths, areas = [], [], []
    for v in ids:
        lbl, n = ndi.label((q == v) & inner)
        for i in range(1, n + 1):
            c = lbl == i
            a = int(c.sum())
            if a < 12:
                continue
            ys, xs = np.nonzero(c)
            cv = np.cov(np.stack([xs, ys]))
            ev = np.sort(np.linalg.eigvalsh(cv))
            widths.append(4 * np.sqrt(max(ev[0], 1e-6)))
            lengths.append(4 * np.sqrt(max(ev[1], 1e-6)))
            areas.append(a)
    if not areas:
        return {"n_regions": 0}
    a = np.array(areas, float); wd = np.array(widths); ln = np.array(lengths)
    wa = a / a.sum()
    side = np.sqrt(inner.sum())
    return {"n_regions": int(len(a)), "median_width_rel": float(np.median(wd) / side), "median_length_rel": float(np.median(ln) / side),
            "area_weighted_width_rel": float((wd * wa).sum() / side), "area_weighted_length_rel": float((ln * wa).sum() / side),
            "aspect_median": float(np.median(ln / np.maximum(wd, 1e-3)))}
