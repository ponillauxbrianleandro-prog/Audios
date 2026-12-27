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


def _cluster_notes(lab, idx, n, min_share, merge_de, saliency, seed):
    """Agrupa los píxeles `idx` y devuelve hasta `n` centros (centro OKLab, parte real de los píxeles), los de mayor `peso × saliencia` primero; los parecidos (< merge_de) se fusionan."""
    if n <= 0 or len(idx) < 8:
        return []
    cent, lbl, _ = kmeans(lab[idx], min(2 * n, len(idx)), seed=seed)
    wts = np.bincount(lbl, minlength=len(cent)).astype(np.float32) / len(lab)
    keep: list[list] = []
    for i in np.argsort(-wts * saliency(cent)):
        if wts[i] < min_share:
            continue
        for kc in keep:
            if color.delta_e(cent[i], kc[0]) < merge_de:
                tot = kc[1] + wts[i]
                kc[0] = (kc[0] * kc[1] + cent[i] * wts[i]) / tot
                kc[1] = float(tot)
                break
        else:
            keep.append([cent[i].copy(), float(wts[i])])
    return keep[:n]


def find_accents(lab, centers, n=4, min_de=9.0, min_chroma=0.05, value_gap=0.08, min_share=0.003, merge_de=7.0, seed=0):
    """Colores que el k-means por ÁREA deja afuera y que sin embargo definen un estilo: dos tipos de «acento».
    · vivos: croma alto y poco peso (flores en un prado, un vestido, un farol);
    · de valor: más claros o más oscuros que todo lo que quedó en la paleta (el cielo, la luz más alta, la sombra más honda), sin los que ya son vivos.
    Un acento es un color a más de `min_de` (OKLab×100) de TODA la paleta, y a más del doble del ruido típico de la imagen (percentil 75 de la distancia de un píxel a su color
    más cercano: así el grano, la textura o la compresión no fabrican «acentos» en los extremos). `lab`: píxeles en OKLab (N,3); `centers`: la paleta ya extraída (K,3).
    Reparte `n` entre los dos tipos (los vivos primero) y devuelve entradas con `weight` = parte real de los píxeles que ocupan y `accent`: "vivid" | "value"."""
    lab = np.asarray(lab, np.float32)
    centers = np.asarray(centers, np.float32)
    if len(lab) == 0 or len(centers) == 0 or n <= 0:
        return []
    d = 100.0 * np.sqrt(((lab[:, None, :] - centers[None]) ** 2).sum(-1)).min(1)
    chroma = np.hypot(lab[:, 1], lab[:, 2])
    lo, hi = float(centers[:, 0].min()), float(centers[:, 0].max())
    far = d > max(min_de, 2.0 * float(np.percentile(d, 75)))
    vivid = far & (chroma > min_chroma)
    extreme = far & ~vivid & ((lab[:, 0] > hi + value_gap) | (lab[:, 0] < lo - value_gap))
    n_vivid = (n + 1) // 2
    found = [(c, w, "vivid") for c, w in _cluster_notes(lab, np.flatnonzero(vivid), n_vivid, min_share, merge_de, lambda c: np.hypot(c[:, 1], c[:, 2]), seed)]
    excursion = lambda c: np.maximum(0.0, np.maximum(c[:, 0] - hi, lo - c[:, 0])) + 0.02
    found += [(c, w, "value") for c, w in _cluster_notes(lab, np.flatnonzero(extreme), n - len(found), min_share, merge_de, excursion, seed + 1)]
    if len(found) < n:                                       # sobraron lugares: más vivos si los hay
        more = [(c, w, "vivid") for c, w in _cluster_notes(lab, np.flatnonzero(vivid), n, min_share, merge_de, lambda c: np.hypot(c[:, 1], c[:, 2]), seed)]
        for c, w, kind in more:
            if len(found) >= n:
                break
            if all(color.delta_e(c, f[0]) >= merge_de for f in found):
                found.append((c, w, kind))
    out = []
    for c, wt, kind in found[:n]:
        lch = color.to_oklch(c)
        out.append({"hex": color.rgb_to_hex(color.oklab_to_rgb(c)), "oklab": [float(x) for x in c], "weight": float(wt), "L": float(lch[0]), "C": float(lch[1]), "h": float(lch[2]), "accent": kind})
    return out


def extract(rgb, k=8, mask=None, merge_de=3.0, seed=0, min_weight=0.004, accents=0):
    """Paleta dominante. Devuelve lista ordenada por peso: [{"hex","oklab","weight","L","C","h"}…].
    merge_de: colores a menos de ese ΔE (OKLab×100) se fusionan; min_weight descarta motas.
    accents: hasta cuántos colores de acento agregar al final (vivos y de valor, ver `find_accents`; marcados `"accent": "vivid" | "value"`); los pesos siguen sumando 1."""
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
    if accents > 0:
        acc = find_accents(lab, [o["oklab"] for o in out], n=accents, seed=seed)
        if acc:
            share = min(0.5, sum(a["weight"] for a in acc))
            scale = 1.0 - share
            for o in out:
                o["weight"] *= scale
            for a in acc:
                a["weight"] *= share / max(1e-9, sum(x["weight"] for x in acc))
            out += acc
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
    base = [p for p in pal if not p.get("accent")] or pal          # sombra y luz salen de los colores de fondo: un acento chico no define el papel ni el contraste
    out = {"dominant": base[0]["hex"]}
    out["shadow"] = min(base, key=lambda p: p["L"])["hex"]
    out["light"] = max(base, key=lambda p: p["L"])["hex"]
    rare = [p for p in pal if (p.get("accent") or p["weight"] < 0.15) and p["C"] > 0.08]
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
