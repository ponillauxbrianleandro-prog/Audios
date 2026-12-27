"""Métricas de comparación. Nunca se resume en un único puntaje: cada función mide un aspecto distinto y se reportan todas.
Las imágenes son float32 RGB [0,1]; si los tamaños difieren, B se reescala al de A (se informa en `notes`)."""
from __future__ import annotations

import numpy as np
from scipy import ndimage as ndi
from scipy.optimize import linear_sum_assignment

from ..vision import color
from ..vision.imageio import resize


def _match(a, b):
    notes = []
    if a.shape[:2] != b.shape[:2]:
        b = resize(b, (a.shape[1], a.shape[0]))
        notes.append(f"B reescalada a {a.shape[1]}x{a.shape[0]}")
    return a, b, notes


def psnr(a, b):
    mse = float(np.mean((a - b) ** 2))
    return float(10 * np.log10(1.0 / mse)) if mse > 1e-12 else 99.0


def ssim(a, b, sigma=1.5):
    """SSIM (Wang et al. 2004) sobre luminancia OKLab, ventana gaussiana. Devuelve la media del mapa."""
    x = color.rgb_to_oklab(a)[..., 0]
    y = color.rgb_to_oklab(b)[..., 0]
    c1, c2 = 0.01 ** 2, 0.03 ** 2
    g = lambda z: ndi.gaussian_filter(z, sigma, truncate=3.5)  # noqa: E731
    mx, my = g(x), g(y)
    sxx, syy, sxy = g(x * x) - mx * mx, g(y * y) - my * my, g(x * y) - mx * my
    m = ((2 * mx * my + c1) * (2 * sxy + c2)) / ((mx * mx + my * my + c1) * (sxx + syy + c2))
    return float(m.mean())


def delta_e_stats(a, b):
    d = color.delta_e(color.rgb_to_oklab(a), color.rgb_to_oklab(b))
    return {"mean": float(d.mean()), "p95": float(np.percentile(d, 95)), "max": float(d.max())}


def mask_iou(ma, mb):
    a, b = np.asarray(ma) > 0.5, np.asarray(mb) > 0.5
    u = (a | b).sum()
    return float((a & b).sum() / u) if u else 1.0


def mask_dice(ma, mb):
    a, b = np.asarray(ma) > 0.5, np.asarray(mb) > 0.5
    s = a.sum() + b.sum()
    return float(2 * (a & b).sum() / s) if s else 1.0


def boundary_f1(ma, mb, tol=2):
    a, b = np.asarray(ma) > 0.5, np.asarray(mb) > 0.5
    ea, eb = a & ~ndi.binary_erosion(a), b & ~ndi.binary_erosion(b)
    if ea.sum() == 0 and eb.sum() == 0:
        return 1.0
    if ea.sum() == 0 or eb.sum() == 0:
        return 0.0
    da, db = ndi.distance_transform_edt(~ea), ndi.distance_transform_edt(~eb)
    p = (db[ea] <= tol).mean()     # precisión: bordes de A cerca de B
    r = (da[eb] <= tol).mean()
    return float(2 * p * r / (p + r)) if p + r else 0.0


def edge_f1(a, b, tol=2, sigma=1.0, q=88):
    def edges(img):
        L = ndi.gaussian_filter(color.rgb_to_oklab(img)[..., 0], sigma)
        gy, gx = np.gradient(L)
        mag = np.hypot(gx, gy)
        return mag > np.percentile(mag, q)
    ea, eb = edges(a), edges(b)
    da, db = ndi.distance_transform_edt(~ea), ndi.distance_transform_edt(~eb)
    p = (db[ea] <= tol).mean()
    r = (da[eb] <= tol).mean()
    return float(2 * p * r / (p + r)) if p + r else 0.0


def palette_distance(pal_a, pal_b):
    """Distancia entre paletas con asignación óptima ponderada (ΔE medio ponderado por peso). Cada paleta: lista de {"oklab","weight"}."""
    A = np.array([p["oklab"] for p in pal_a], np.float32)
    B = np.array([p["oklab"] for p in pal_b], np.float32)
    wa = np.array([p["weight"] for p in pal_a], np.float64); wa /= wa.sum()
    wb = np.array([p["weight"] for p in pal_b], np.float64); wb /= wb.sum()
    D = 100 * np.linalg.norm(A[:, None] - B[None], axis=-1)
    # transporte aproximado: repetimos cada color según su peso (resolución 1/100) y asignamos con húngaro
    n = 100
    ia = np.repeat(np.arange(len(A)), np.maximum(1, np.round(wa * n).astype(int)))
    ib = np.repeat(np.arange(len(B)), np.maximum(1, np.round(wb * n).astype(int)))
    m = min(len(ia), len(ib))
    ia, ib = ia[:m], ib[:m]
    cost = D[np.ix_(ia, ib)]
    r, c = linear_sum_assignment(cost)
    return float(cost[r, c].mean())


def circular_hist_distance(ha, hb):
    """EMD circular 1-D entre histogramas de orientación (ciclo de 180°). 0 = iguales, 0.5 = opuestos."""
    a, b = np.asarray(ha, np.float64), np.asarray(hb, np.float64)
    a, b = a / (a.sum() + 1e-12), b / (b.sum() + 1e-12)
    c = np.cumsum(a - b)
    return float(np.abs(c - np.median(c)).sum() / len(a))


def color_hist_distance(a, b, bins=8):
    """1 - intersección de histogramas 3D en OKLab."""
    def h(img):
        lab = color.rgb_to_oklab(img).reshape(-1, 3)
        rng = [(0, 1), (-0.4, 0.4), (-0.4, 0.4)]
        H, _ = np.histogramdd(lab, bins=bins, range=rng)
        return H / H.sum()
    return float(1 - np.minimum(h(a), h(b)).sum())


def orientation_hist(img, mask=None, bins=18):
    L = color.rgb_to_oklab(img)[..., 0]
    gy, gx = np.gradient(ndi.gaussian_filter(L, 1.0))
    mag = np.hypot(gx, gy)
    ang = np.degrees(np.arctan2(gy, gx)) % 180
    w = mag if mask is None else mag * (np.asarray(mask) > 0.5)
    h, _ = np.histogram(ang, bins=bins, range=(0, 180), weights=w)
    return h / (h.sum() + 1e-12)


def compare_images(a, b, mask_a=None, mask_b=None):
    """Informe completo A (referencia) vs B (resultado). Cada clave mide una cosa distinta."""
    a, b, notes = _match(a, b)
    rep = {"psnr_db": psnr(a, b), "ssim": ssim(a, b), "delta_e": delta_e_stats(a, b), "edge_f1": edge_f1(a, b),
           "color_hist_distance": color_hist_distance(a, b),
           "orientation_hist_distance": circular_hist_distance(orientation_hist(a), orientation_hist(b))}
    if mask_a is not None and mask_b is not None:
        rep["silhouette_iou"] = mask_iou(mask_a, mask_b)
        rep["silhouette_boundary_f1"] = boundary_f1(mask_a, mask_b)
    if notes:
        rep["notes"] = notes
    return rep
