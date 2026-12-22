"""Paleta: k-means en OKLab con semilla fija, fusión de colores casi iguales, roles (dominante/sombra/luz/acento)
y descriptores de armonía (valor, saturación, distribución de tonos)."""
from __future__ import annotations

import numpy as np

from ..core.rng import rng
from . import color


def kmeans(points, k, weights=None, iters=25, seed=0):
    """k-means++ ponderado. points (N,D). Devuelve (centros (k,D), etiquetas (N,), inercia)."""
    pts = np.asarray(points, np.float32)
    n = len(pts)
    k = max(1, min(int(k), n))
    w = np.ones(n, np.float32) if weights is None else np.asarray(weights, np.float32)
    r = rng(seed, "kmeans")
    cent = np.empty((k, pts.shape[1]), np.float32)
    cent[0] = pts[r.choice(n, p=w / w.sum())]
    d2 = ((pts - cent[0]) ** 2).sum(1)
    for i in range(1, k):
        p = w * d2
        s = p.sum()
        cent[i] = pts[r.choice(n, p=p / s)] if s > 0 else pts[r.integers(n)]
        d2 = np.minimum(d2, ((pts - cent[i]) ** 2).sum(1))
    lab = np.zeros(n, np.int32)
    for _ in range(iters):
        d = ((pts[:, None, :] - cent[None]) ** 2).sum(2)
        new = d.argmin(1).astype(np.int32)
        if _ > 0 and np.array_equal(new, lab):
            break
        lab = new
        for j in range(k):
            m = lab == j
            if m.any():
                ws = float(w[m].sum())
                cent[j] = (pts[m] * w[m, None]).sum(0) / ws if ws > 0 else pts[m].mean(0)     # peso total 0 (p. ej. mezcla con peso 0): promedio simple
            else:                       # centro vacío: lo llevo al punto peor representado
                cent[j] = pts[d.min(1).argmax()]
    d = ((pts - cent[lab]) ** 2).sum(1)
    return cent, lab, float((d * w).sum())


def sample_pixels(rgb, mask=None, n=20000, seed=0):
    h, w = rgb.shape[:2]
    flat = rgb.reshape(-1, 3)
    idx = np.flatnonzero(mask.reshape(-1) > 0.5) if mask is not None else np.arange(h * w)
    if len(idx) == 0:
        idx = np.arange(h * w)
    if len(idx) > n:
        idx = rng(seed, "px").choice(idx, n, replace=False)
    return flat[idx]


def extract(rgb, k=8, mask=None, merge_de=3.0, seed=0, min_weight=0.004):
    """Paleta dominante. Devuelve lista ordenada por peso: [{"hex","oklab","weight","L","C","h"}…].
    merge_de: colores a menos de ese ΔE (OKLab×100) se fusionan; min_weight descarta motas."""
    px = sample_pixels(rgb, mask, seed=seed)
    lab = color.rgb_to_oklab(px)
    cent, lbl, _ = kmeans(lab, min(k * 2, len(lab)), seed=seed)       # sobre-segmenta y luego fusiona
    wts = np.bincount(lbl, minlength=len(cent)).astype(np.float32)
    wts /= wts.sum()
    order = np.argsort(-wts)
    cent, wts = cent[order], wts[order]
    keep: list[list] = []
    for c, wt in zip(cent, wts):
        for kc in keep:
            if color.delta_e(c, kc[0]) < merge_de:
                tot = kc[1] + wt
                kc[0] = (kc[0] * kc[1] + c * wt) / tot
                kc[1] = tot
                break
        else:
            keep.append([c.copy(), float(wt)])
    keep = [kc for kc in keep if kc[1] >= min_weight] or keep[:1]
    keep.sort(key=lambda t: -t[1])
    keep = keep[:k]
    tot = sum(kc[1] for kc in keep)
    out = []
    for c, wt in keep:
        lch = color.to_oklch(c)
        out.append({"hex": color.rgb_to_hex(color.oklab_to_rgb(c)), "oklab": [float(x) for x in c],
                    "weight": float(wt / tot), "L": float(lch[0]), "C": float(lch[1]), "h": float(lch[2])})
    return out


def describe(pal):
    """Rasgos de armonía/valor de una paleta (medidos sobre los colores extraídos)."""
    if not pal:
        return {}
    L = np.array([p["L"] for p in pal]); C = np.array([p["C"] for p in pal]); h = np.array([p["h"] for p in pal])
    w = np.array([p["weight"] for p in pal])
    chroma_mask = C > 0.04                        # los casi-grises no tienen tono fiable
    hue_info = {"n_chromatic": int(chroma_mask.sum())}
    if chroma_mask.sum() >= 2:
        hw = w[chroma_mask]
        ang = np.radians(h[chroma_mask])
        R = np.hypot((hw * np.cos(ang)).sum(), (hw * np.sin(ang)).sum()) / hw.sum()   # concentración circular (1 = un solo tono)
        hue_info["hue_concentration"] = float(R)
        hs = np.sort(h[chroma_mask])
        gaps = np.diff(np.r_[hs, hs[0] + 360])
        hue_info["max_hue_gap"] = float(gaps.max())
        hue_info["scheme"] = ("monocromática" if R > 0.93 else "análoga" if R > 0.75 else
                              "complementaria" if _has_complement(hs) else "variada")
    elif chroma_mask.sum() == 1:
        hue_info.update(hue_concentration=1.0, scheme="monocromática")
    else:
        hue_info.update(hue_concentration=None, scheme="acromática")
    return {
        "n_colors": len(pal),
        "value_range": [float(L.min()), float(L.max())],
        "value_contrast": float(L.max() - L.min()),
        "mean_lightness": float((L * w).sum()),
        "mean_chroma": float((C * w).sum()),
        "max_chroma": float(C.max()),
        "saturation_class": saturation_label(float((C * w).sum())),
        "key": key_label(float((L * w).sum())),
        **hue_info,
    }


def key_label(mean_lightness: float) -> str:
    """Clave tonal a partir de la luminosidad media (OKLab L, 0–1)."""
    return "clave alta" if mean_lightness > 0.7 else "clave baja" if mean_lightness < 0.4 else "clave media"


def saturation_label(mean_chroma: float) -> str:
    """Clase de saturación a partir del croma medio (OKLab C)."""
    return "muy saturada" if mean_chroma > 0.14 else "saturada" if mean_chroma > 0.09 else "apagada" if mean_chroma > 0.04 else "casi gris"


def _has_complement(hs):
    for a in hs:
        for b in hs:
            d = abs(a - b) % 360
            if 150 <= min(d, 360 - d) <= 210:
                return True
    return False


def roles(pal):
    """Asigna roles a los colores: dominante, sombra (más oscuro), luz (más claro), acento (croma alto y poco peso)."""
    if not pal:
        return {}
    out = {"dominant": pal[0]["hex"]}
    out["shadow"] = min(pal, key=lambda p: p["L"])["hex"]
    out["light"] = max(pal, key=lambda p: p["L"])["hex"]
    rare = [p for p in pal if p["weight"] < 0.15 and p["C"] > 0.08]
    if rare:
        out["accent"] = max(rare, key=lambda p: p["C"])["hex"]
    return out


def snap_to_palette(rgb, pal_rgb):
    """Reemplaza cada píxel por el color más cercano de la paleta (en OKLab)."""
    lab = color.rgb_to_oklab(rgb)
    pl = color.rgb_to_oklab(np.asarray(pal_rgb, np.float32))
    h, w = lab.shape[:2]
    d = ((lab.reshape(-1, 1, 3) - pl[None]) ** 2).sum(2)
    idx = d.argmin(1)
    return np.asarray(pal_rgb, np.float32)[idx].reshape(h, w, 3), idx.reshape(h, w)
