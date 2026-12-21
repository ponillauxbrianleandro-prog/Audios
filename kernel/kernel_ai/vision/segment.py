"""Segmentación del objeto principal SIN redes neuronales: alfa si existe; si no, modelo de fondo por bordes en OKLab
(fondos limpios: ilustración, sprites, concept art) o saliencia centro-periferia + GrabCut opcional (fotos).
Cada resultado informa método y confianza; nunca se presenta como verdad absoluta."""
from __future__ import annotations

import numpy as np
from scipy import ndimage as ndi

from . import color
from .imageio import fit_side, resize_mask
from .palette import kmeans

WORK_SIDE = 256


def otsu(values, bins=96, lo=None, hi=None):
    v = np.asarray(values, np.float32).ravel()
    lo = float(v.min()) if lo is None else lo
    hi = float(v.max()) if hi is None else hi
    if hi - lo < 1e-6:
        return hi
    hist, edges = np.histogram(v, bins=bins, range=(lo, hi))
    p = hist.astype(np.float64) / max(1, hist.sum())
    centers = (edges[:-1] + edges[1:]) / 2
    w0 = np.cumsum(p)
    m = np.cumsum(p * centers)
    mt = m[-1]
    with np.errstate(divide="ignore", invalid="ignore"):
        s = (mt * w0 - m) ** 2 / (w0 * (1 - w0))
    s[~np.isfinite(s)] = 0
    return float(centers[int(np.argmax(s))])


def saliency(rgb):
    """Saliencia centro-periferia (color+luminosidad, DoG multiescala) con prior de centro. Rango [0,1]."""
    lab = color.rgb_to_oklab(fit_side(rgb, WORK_SIDE))
    h, w = lab.shape[:2]
    s = np.zeros((h, w), np.float32)
    for sc in (2, 4, 8):
        c = np.stack([ndi.gaussian_filter(lab[..., i], sc) for i in range(3)], -1)
        sur = np.stack([ndi.gaussian_filter(lab[..., i], sc * 4) for i in range(3)], -1)
        s += np.linalg.norm(c - sur, axis=-1)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    prior = np.exp(-(((xx / w - 0.5) / 0.35) ** 2 + ((yy / h - 0.5) / 0.35) ** 2))
    s = s * (0.5 + 0.5 * prior)
    s -= s.min()
    return s / (s.max() + 1e-8)


def _clean(m, min_frac=0.004):
    m = ndi.binary_opening(m, iterations=1)
    m = ndi.binary_closing(m, iterations=2)
    m = ndi.binary_fill_holes(m)
    lbl, n = ndi.label(m)
    if n:
        areas = ndi.sum(m, lbl, range(1, n + 1))
        keep = [i + 1 for i, a in enumerate(areas) if a >= min_frac * m.size]
        m = np.isin(lbl, keep)
    return m


def _pick_main(m):
    """Elige la componente más relevante: grande, cercana al centro y sin pegarse a todos los bordes."""
    lbl, n = ndi.label(m)
    if n <= 1:
        return m, n
    h, w = m.shape
    best, best_s = 1, -1
    for i in range(1, n + 1):
        ys, xs = np.nonzero(lbl == i)
        area = len(ys) / m.size
        cy, cx = ys.mean() / h, xs.mean() / w
        centr = np.exp(-(((cx - .5) / .4) ** 2 + ((cy - .5) / .4) ** 2))
        border = (ys.min() == 0) + (ys.max() == h - 1) + (xs.min() == 0) + (xs.max() == w - 1)
        sc = area * (0.4 + centr) * (0.6 if border >= 3 else 1.0)
        if sc > best_s:
            best, best_s = i, sc
    return lbl == best, n


def _bbox(m):
    ys, xs = np.nonzero(m)
    if len(ys) == 0:
        return None
    h, w = m.shape
    return [float(xs.min() / w), float(ys.min() / h), float((xs.max() + 1) / w), float((ys.max() + 1) / h)]   # normalizado


def main_object(rgb, alpha=None, use_grabcut=True):
    """-> dict(mask HxW float32 en tamaño original, bbox normalizado, area_frac, method, confidence, bg_uniformity, n_components)."""
    H, W = rgb.shape[:2]
    if alpha is not None and alpha.min() < 0.98 and (alpha > 0.5).mean() > 0.002:
        m = alpha > 0.5
        mw, n = _pick_main(_clean(fit_mask(m, WORK_SIDE)))
        out = np.asarray(resize_mask(mw, (W, H)) > 0.5, np.float32)
        return dict(mask=out, bbox=_bbox(mw), area_frac=float(out.mean()), method="alpha", confidence=0.98,
                    bg_uniformity=1.0, n_components=int(n), kind="measured")
    small = fit_side(rgb, WORK_SIDE)
    lab = color.rgb_to_oklab(small)
    h, w = lab.shape[:2]
    r = max(2, int(round(min(h, w) * 0.03)))
    ring = np.zeros((h, w), bool)
    ring[:r], ring[-r:], ring[:, :r], ring[:, -r:] = True, True, True, True
    bpx = lab[ring]
    kc, lbl_b, _ = kmeans(bpx, 3, seed=1)
    sizes = np.bincount(lbl_b, minlength=len(kc)) / len(lbl_b)
    kc = kc[sizes > 0.08] if (sizes > 0.08).any() else kc[:1]
    spread = float(np.mean(np.linalg.norm(bpx - kc[np.argmin(((bpx[:, None] - kc[None]) ** 2).sum(2), 1)], axis=1)) * 100)
    uniformity = float(np.clip(1.0 - spread / 12.0, 0.0, 1.0))                  # 1 = fondo casi plano
    dist = 100 * np.min(np.linalg.norm(lab[:, :, None, :] - kc[None, None], axis=-1), axis=-1)
    dist = ndi.gaussian_filter(dist, 0.8)
    thr = max(4.0, 0.5 * otsu(dist, lo=0, hi=float(max(dist.max(), 8))) + 0.5 * (spread + 3.0))
    fg = dist > thr
    method = "border-background"
    conf = uniformity
    if uniformity < 0.35:                                                        # fondo complejo: foto o escena llena
        sal = saliency(rgb)
        fg = sal > max(otsu(sal), 0.25)
        method = "saliency"
        conf = 0.35 * (1 - 0.5 * (1 - uniformity))
        if use_grabcut:
            gc = _grabcut(small, fg)
            if gc is not None:
                fg, method = gc, "grabcut"
                conf = max(conf, 0.45)
    fg = _clean(fg)
    mw, n = _pick_main(fg)
    if mw.sum() < 0.003 * mw.size:
        mw = np.zeros_like(mw)
        conf = 0.0
    else:
        inside = float(dist[mw].mean())
        conf = float(np.clip(conf * (0.6 + 0.4 * np.clip(inside / 25.0, 0, 1)), 0, 0.97))
    out = np.asarray(resize_mask(mw.astype(np.float32), (W, H)) > 0.5, np.float32)
    return dict(mask=out, bbox=_bbox(mw), area_frac=float(out.mean()), method=method, confidence=conf,
                bg_uniformity=uniformity, n_components=int(n), kind="estimated")


def fit_mask(m, side):
    h, w = m.shape
    if max(h, w) <= side:
        return m
    k = side / max(h, w)
    return resize_mask(m.astype(np.float32), (max(1, round(w * k)), max(1, round(h * k)))) > 0.5


def _grabcut(small_rgb, fg_guess):
    try:
        import cv2
    except Exception:
        return None
    if fg_guess.sum() < 20:
        return None
    img = (np.clip(small_rgb, 0, 1) * 255).astype(np.uint8)[..., ::-1].copy()
    gc = np.full(fg_guess.shape, cv2.GC_PR_BGD, np.uint8)
    gc[fg_guess] = cv2.GC_PR_FGD
    er = ndi.binary_erosion(fg_guess, iterations=3)
    gc[er] = cv2.GC_FGD
    gc[:3], gc[-3:], gc[:, :3], gc[:, -3:] = cv2.GC_BGD, cv2.GC_BGD, cv2.GC_BGD, cv2.GC_BGD
    bgd, fgd = np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64)
    try:
        cv2.grabCut(img, gc, None, bgd, fgd, 4, cv2.GC_INIT_WITH_MASK)
    except cv2.error:
        return None
    return (gc == cv2.GC_FGD) | (gc == cv2.GC_PR_FGD)


def components(mask, min_frac=0.003):
    """Separa una máscara en partes conectadas (personaje principal, secundarios…), de mayor a menor."""
    m = np.asarray(mask) > 0.5
    lbl, n = ndi.label(m)
    out = []
    for i in range(1, n + 1):
        c = lbl == i
        a = c.mean()
        if a >= min_frac:
            out.append({"mask": c.astype(np.float32), "area_frac": float(a), "bbox": _bbox(c)})
    out.sort(key=lambda d: -d["area_frac"])
    return out
