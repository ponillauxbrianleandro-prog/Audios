"""Silueta de una imagen pintada: boceto geométrico (cápsulas, elipses, polígonos: es el ÚNICO uso de formas básicas) → contorno medido con los colores de la propia imagen.
El boceto da lo seguro (adentro / afuera) y la banda de duda se decide por color (modelos de primer plano y fondo) y por los bordes de la imagen (filtro guiado)."""
from __future__ import annotations

import numpy as np
from scipy import ndimage as ndi
from scipy.cluster.vq import kmeans2

from . import seer


def sketch_mask(sketch: dict, size) -> np.ndarray:
    """Boceto {"capsules":[[x0,y0,x1,y1,r],...], "ellipses":[[cx,cy,rx,ry],...], "polygons":[[[x,y],...],...]} → máscara bool H×W (se rellena con el mismo par-impar del modelo)."""
    W, H = size
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    m = np.zeros((H, W), bool)
    for x0, y0, x1, y1, r in sketch.get("capsules", []):
        vx, vy = x1 - x0, y1 - y0
        L2 = max(vx * vx + vy * vy, 1e-6)
        t = np.clip(((xx - x0) * vx + (yy - y0) * vy) / L2, 0, 1)
        m |= (xx - (x0 + t * vx)) ** 2 + (yy - (y0 + t * vy)) ** 2 <= r * r
    for cx, cy, rx, ry in sketch.get("ellipses", []):
        m |= ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2 <= 1.0
    for poly in sketch.get("polygons", []):
        P = np.asarray(poly, np.float32)
        inside = np.zeros((H, W), bool)
        n = len(P)
        for i in range(n):
            (ax, ay), (bx, by) = P[i], P[(i + 1) % n]
            if ay == by:
                continue
            cond = ((ay <= yy) & (yy < by)) | ((by <= yy) & (yy < ay))
            xcross = ax + (yy - ay) * (bx - ax) / (by - ay)
            inside ^= cond & (xx < xcross)
        m |= inside
    return m


def _model(lab, mask, k=8, seed=0):
    pts = lab[mask]
    if len(pts) > 6000:
        pts = pts[np.random.default_rng(seed).choice(len(pts), 6000, replace=False)]
    cen, _ = kmeans2(pts.astype(np.float64), k, minit="++", seed=seed)
    return cen.astype(np.float32)


def _dist_to(lab, cen):
    d = np.full(lab.shape[:2], 1e9, np.float32)
    for c in cen:
        d = np.minimum(d, np.linalg.norm(lab - c, axis=2))
    return d


def refine(u8: np.ndarray, sketch: dict, *, inner: int = 6, outer: int = 9, rounds: int = 4) -> tuple:
    """-> (máscara bool, informe). `inner`/`outer`: cuántos píxeles adentro/afuera del boceto son seguros."""
    H, W = u8.shape[:2]
    sk = sketch_mask(sketch, (W, H))
    forced = sketch_mask(sketch.get("seguro", {}), (W, H)) if sketch.get("seguro") else np.zeros_like(sk)
    sure_bg_extra = ndi.binary_dilation(forced, iterations=2) if forced.any() else forced
    sk_all = sk | forced
    sure_fg = (ndi.binary_erosion(sk, iterations=inner) if inner else sk) | forced
    sure_bg = ~(ndi.binary_dilation(sk, iterations=outer) | sure_bg_extra)
    sk = sk_all
    lab = seer.to_lab100(u8)
    mask = sk.copy()
    for _ in range(rounds):
        fg = _model(lab, sure_fg | (mask & ndi.binary_erosion(mask, iterations=3)), seed=1)
        bgm = sure_bg | (~mask & ~ndi.binary_dilation(mask, iterations=3))
        bg = _model(lab, bgm, seed=2)
        d_fg, d_bg = _dist_to(lab, fg), _dist_to(lab, bg)
        score = (d_bg - d_fg) / (d_bg + d_fg + 1e-3)                  # >0: más parecido al personaje
        # el vecindario decide: promedio local del puntaje (bordes respetados por el guiado de color)
        from ..cutout import guided_filter
        s = guided_filter(u8.astype(np.float32) / 255.0, score.astype(np.float32), 3, 1e-3)
        new = s > 0.0
        new[sure_fg] = True
        new |= forced
        new[sure_bg] = False
        new = ndi.binary_opening(new, iterations=1) | sure_fg
        lab_c, n = ndi.label(new)
        if n > 1:
            keep = np.argmax(ndi.sum(new, lab_c, range(1, n + 1))) + 1
            new = lab_c == keep
        new = ndi.binary_fill_holes(new)
        if (new ^ mask).sum() == 0:
            mask = new
            break
        mask = new
    iou = float((mask & sk).sum() / max(1, (mask | sk).sum()))
    return mask, {"area": int(mask.sum()), "iou_con_boceto": round(iou, 4)}
