"""Facets: the "polygonal" look of old games (GTA IV / Albion style low-poly volumes) built from a shaded sculpt.

Adaptive point cloud (dense on silhouettes, creases and colour edges, sparse on smooth areas) -> Delaunay triangulation -> every
triangle painted with the mean colour of the shaded image under it, then re-lit by its own flat normal so the facets catch light like
real polygons. Optional thin darker seams. Nothing is traced from references: the input is our own render.
"""
from __future__ import annotations

import cv2
import numpy as np
from scipy.spatial import Delaunay


def sample_points(mask: np.ndarray, rgb: np.ndarray, N: np.ndarray | None, n_target=9000, min_dist=5.0, seed=0, edge_gain=3.0):
    rng = np.random.default_rng(seed)
    h, w = mask.shape
    g = cv2.cvtColor((np.clip(rgb, 0, 1) * 255).astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32) / 255
    e = np.hypot(cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3), cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3))
    if N is not None:
        en = np.hypot(cv2.Sobel(N[..., 0], cv2.CV_32F, 1, 0, ksize=3), cv2.Sobel(N[..., 1], cv2.CV_32F, 0, 1, ksize=3))
        e = e + 0.6 * en
    e = cv2.GaussianBlur(e, (0, 0), 2.0)
    e = e / (np.percentile(e[mask > 0], 98) + 1e-6)
    m8 = (mask > 0).astype(np.uint8)
    cont, _ = cv2.findContours(m8, cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)
    pts = []
    for c in cont:
        c = c[:, 0, :].astype(np.float32)
        if len(c) < 20:
            continue
        step = max(3, int(min_dist * 1.6))
        pts.append(c[::step])
    prob = (0.25 + edge_gain * np.clip(e, 0, 1.5)) * (mask > 0)
    prob /= prob.sum()
    idx = rng.choice(h * w, size=n_target, p=prob.ravel())
    ys, xs = np.divmod(idx, w)
    cand = np.stack([xs + rng.random(n_target) - 0.5, ys + rng.random(n_target) - 0.5], 1).astype(np.float32)
    # Poisson-ish thinning with a grid hash
    cell = min_dist
    taken, out = {}, []
    for p in np.vstack(pts + [cand]) if pts else cand:
        key = (int(p[0] // cell), int(p[1] // cell))
        ok = True
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                q = taken.get((key[0] + dx, key[1] + dy))
                if q is not None and (q[0] - p[0]) ** 2 + (q[1] - p[1]) ** 2 < min_dist ** 2:
                    ok = False
                    break
            if not ok:
                break
        if ok:
            taken[key] = p
            out.append(p)
    return np.array(out, np.float32)


def facetize(rgb: np.ndarray, mask: np.ndarray, N: np.ndarray | None = None, n_target=9000, min_dist=5.0, relight=0.35, seams=0.0, key_dir=(-0.55, -0.55, 0.65), seed=0):
    """rgb: sRGB float image (h,w,3) already shaded; mask: coverage; N: view-space normals (optional, used for per-facet re-lighting).
    Returns (image float (h,w,3) with background untouched where mask==0, n_triangles)."""
    h, w = mask.shape
    pts = sample_points(mask, rgb, N, n_target, min_dist, seed)
    corners = np.array([[0, 0], [w - 1, 0], [0, h - 1], [w - 1, h - 1]], np.float32)
    tri = Delaunay(np.vstack([pts, corners]))
    P = tri.points
    S = tri.simplices
    lab = np.zeros((h, w), np.int32)
    for i, s in enumerate(S):
        cv2.fillConvexPoly(lab, np.round(P[s]).astype(np.int32), i + 1)
    cnt = np.bincount(lab.ravel(), minlength=len(S) + 1).astype(np.float32)
    m = (mask > 0).astype(np.float32)
    cm = np.bincount(lab.ravel(), weights=m.ravel(), minlength=len(S) + 1)
    colors = np.zeros((len(S) + 1, 3), np.float32)
    for c in range(3):
        colors[:, c] = np.bincount(lab.ravel(), weights=(rgb[..., c] * m).ravel(), minlength=len(S) + 1) / np.maximum(cm, 1)
    if N is not None and relight > 0:
        K = np.asarray(key_dir, np.float32); K /= np.linalg.norm(K)
        nn = np.stack([np.bincount(lab.ravel(), weights=(N[..., c] * m).ravel(), minlength=len(S) + 1) / np.maximum(cm, 1) for c in range(3)], 1)
        nn /= np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-6)
        nl = nn @ K
        # per-pixel mean of n.l inside the facet is the baseline; the flat facet gets the deviation so planes read as planes
        pn = (N @ K) * m
        base = np.bincount(lab.ravel(), weights=pn.ravel(), minlength=len(S) + 1) / np.maximum(cm, 1)
        colors *= (1 + relight * (nl - base)[:, None] * 1.4)
    out = np.clip(colors[lab], 0, 1)
    if seams > 0:
        edge = (cv2.Laplacian(lab.astype(np.float32), cv2.CV_32F) != 0).astype(np.float32)
        edge = cv2.GaussianBlur(edge, (0, 0), 0.7)[..., None]
        out = out * (1 - seams * edge)
    return np.where(mask[..., None] > 0, out, rgb), len(S)
